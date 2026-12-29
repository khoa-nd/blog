#!/usr/bin/env python3
"""
Day 25 Lab: Sampling-Based Planners — PRM, RRT, RRT* & Nonholonomic Bicycle RRT
Synthesizes Modern Robotics §10.5 (Algorithms 10.3 & 10.4) and RVC §5.2.4–5.2.5.
Pure Python standard library (zero external dependencies).

Run:
    python3 day-25-p05-sampling-planners-prm-rrt.py
"""
from __future__ import annotations

import heapq
import math
import random


# =============================================================================
# 1. GEOMETRY & COLLISION PRIMITIVES (2D C-SPACE)
# =============================================================================
OBSTACLES = [
    # (xmin, ymin, xmax, ymax)
    (3.2, 0.0, 4.2, 6.2),   # Lower vertical wall leaving top gap y in [6.2, 10]
    (6.2, 3.8, 7.2, 10.0),  # Upper vertical wall leaving bottom gap y in [0, 3.8]
]


def dist2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_in_free(p: tuple[float, float], obstacles=OBSTACLES, bounds=(0.0, 10.0, 0.0, 10.0)) -> bool:
    x, y = p
    if not (bounds[0] <= x <= bounds[1] and bounds[2] <= y <= bounds[3]):
        return False
    for xmin, ymin, xmax, ymax in obstacles:
        if xmin <= x <= xmax and ymin <= y <= ymax:
            return False
    return True


def segment_free(a: tuple[float, float], b: tuple[float, float], obstacles=OBSTACLES, step: float = 0.12) -> bool:
    d = dist2(a, b)
    n_steps = max(2, int(math.ceil(d / step)))
    for i in range(n_steps + 1):
        t = i / n_steps
        if not point_in_free((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), obstacles=obstacles):
            return False
    return True


# =============================================================================
# 2. EXPERIMENT 1: VORONOI BIAS (NAIVE RANDOM TREE VS. RRT)
# =============================================================================
def compare_voronoi_bias(n_nodes: int = 400, step: float = 0.45, seed: int = 7) -> dict:
    """Compare spatial exploration of a naive random tree vs. RRT in [0,10]^2."""
    rng_n = random.Random(seed)
    naive_nodes = [(5.0, 5.0)]
    for _ in range(n_nodes - 1):
        bx, by = naive_nodes[rng_n.randrange(len(naive_nodes))]
        ang = rng_n.uniform(0.0, 2.0 * math.pi)
        nx = min(10.0, max(0.0, bx + step * math.cos(ang)))
        ny = min(10.0, max(0.0, by + step * math.sin(ang)))
        naive_nodes.append((nx, ny))

    rng_r = random.Random(seed)
    rrt_nodes = [(5.0, 5.0)]
    for _ in range(n_nodes - 1):
        x_rand = (rng_r.uniform(0.0, 10.0), rng_r.uniform(0.0, 10.0))
        x_near = min(rrt_nodes, key=lambda p: (p[0] - x_rand[0]) ** 2 + (p[1] - x_rand[1]) ** 2)
        d = dist2(x_near, x_rand)
        if d <= step:
            x_new = x_rand
        else:
            x_new = (x_near[0] + (step / d) * (x_rand[0] - x_near[0]),
                     x_near[1] + (step / d) * (x_rand[1] - x_near[1]))
        rrt_nodes.append(x_new)

    def stats(nodes: list[tuple[float, float]]) -> tuple[float, float, int]:
        radii = [dist2(p, (5.0, 5.0)) for p in nodes]
        cells = {(min(9, int(p[0])), min(9, int(p[1]))) for p in nodes}
        return sum(radii) / len(radii), max(radii), len(cells)

    return {"naive": stats(naive_nodes), "rrt": stats(rrt_nodes)}


# =============================================================================
# 3. EXPERIMENT 2: RRT VS. RRT* REWIRING (MR ALGORITHM 10.3 & §10.5.1.4)
# =============================================================================
def run_rrt(
    start: tuple[float, float],
    goal: tuple[float, float],
    n_iter: int = 800,
    step: float = 0.65,
    goal_radius: float = 0.6,
    goal_bias: float = 0.08,
    rewire: bool = False,
    rewire_radius: float = 1.65,
    seed: int = 42,
) -> dict:
    rng = random.Random(seed)
    nodes = [start]
    parents = [-1]
    costs = [0.0]
    goal_nodes: list[int] = []
    first_hit_iter: int | None = None
    rewire_count = 0

    for it in range(1, n_iter + 1):
        x_rand = goal if rng.random() < goal_bias else (rng.uniform(0.0, 10.0), rng.uniform(0.0, 10.0))
        near_idx = min(range(len(nodes)), key=lambda i: (nodes[i][0] - x_rand[0]) ** 2 + (nodes[i][1] - x_rand[1]) ** 2)
        x_near = nodes[near_idx]
        d = dist2(x_near, x_rand)
        if d < 1e-9:
            continue
        x_new = x_rand if d <= step else (
            x_near[0] + (step / d) * (x_rand[0] - x_near[0]),
            x_near[1] + (step / d) * (x_rand[1] - x_near[1]),
        )
        if not segment_free(x_near, x_new):
            continue

        best_parent = near_idx
        best_cost = costs[near_idx] + dist2(x_near, x_new)
        near_ids: list[tuple[int, float]] = []

        if rewire:
            for j, pt in enumerate(nodes):
                dj = dist2(pt, x_new)
                if dj <= rewire_radius:
                    near_ids.append((j, dj))
                    cand = costs[j] + dj
                    if cand < best_cost and segment_free(pt, x_new):
                        best_parent = j
                        best_cost = cand

        new_idx = len(nodes)
        nodes.append(x_new)
        parents.append(best_parent)
        costs.append(best_cost)

        if rewire:
            for j, dj in near_ids:
                if j == best_parent:
                    continue
                cand = best_cost + dj
                if cand + 1e-9 < costs[j] and segment_free(x_new, nodes[j]):
                    parents[j] = new_idx
                    delta = costs[j] - cand
                    costs[j] = cand
                    rewire_count += 1
                    stack = [j]
                    while stack:
                        u = stack.pop()
                        for ch, p in enumerate(parents):
                            if p == u:
                                costs[ch] -= delta
                                stack.append(ch)

        if dist2(x_new, goal) <= goal_radius:
            goal_nodes.append(new_idx)
            if first_hit_iter is None:
                first_hit_iter = it
            if not rewire:
                break

    best_goal = min(goal_nodes, key=lambda idx: costs[idx]) if goal_nodes else None
    path_len = costs[best_goal] + dist2(nodes[best_goal], goal) if best_goal is not None else math.inf
    return {
        "found": best_goal is not None,
        "nodes": len(nodes),
        "first_hit_iter": first_hit_iter,
        "path_len": path_len,
        "rewires": rewire_count,
    }


# =============================================================================
# 4. EXPERIMENT 3: MULTI-QUERY PRM (MR ALGORITHM 10.4 & RVC §5.2.4)
# =============================================================================
def build_prm(n_samples: int = 140, k_neighbors: int = 8, max_dist: float = 3.2, seed: int = 12):
    rng = random.Random(seed)
    nodes: list[tuple[float, float]] = []
    while len(nodes) < n_samples:
        q = (rng.uniform(0.0, 10.0), rng.uniform(0.0, 10.0))
        if point_in_free(q):
            nodes.append(q)

    adj: list[list[tuple[int, float]]] = [[] for _ in range(n_samples)]
    edge_set: set[tuple[int, int]] = set()
    for i in range(n_samples):
        nbrs = sorted(((dist2(nodes[i], nodes[j]), j) for j in range(n_samples) if j != i))
        for d, j in nbrs[:k_neighbors]:
            if d > max_dist:
                break
            e = (min(i, j), max(i, j))
            if e not in edge_set and segment_free(nodes[i], nodes[j]):
                edge_set.add(e)
                adj[i].append((j, d))
                adj[j].append((i, d))

    visited = [False] * n_samples
    comps = 0
    for i in range(n_samples):
        if not visited[i]:
            comps += 1
            stack = [i]
            visited[i] = True
            while stack:
                u = stack.pop()
                for v, _ in adj[u]:
                    if not visited[v]:
                        visited[v] = True
                        stack.append(v)
    return nodes, adj, len(edge_set), comps


def query_prm(nodes, adj, start: tuple[float, float], goal: tuple[float, float], k_attach: int = 8):
    """Attach start & goal to PRM roadmap and run A* search."""
    n = len(nodes)
    s_id, g_id = n, n + 1
    ext_nodes = nodes + [start, goal]
    ext_adj = [list(nbrs) for nbrs in adj] + [[], []]

    for idx, pt in [(s_id, start), (g_id, goal)]:
        nbrs = sorted(((dist2(pt, nodes[j]), j) for j in range(n)))
        for d, j in nbrs[:k_attach]:
            if segment_free(pt, nodes[j]):
                ext_adj[idx].append((j, d))
                ext_adj[j].append((idx, d))

    g_cost = {s_id: 0.0}
    parent = {s_id: -1}
    closed: set[int] = set()
    pq = [(dist2(start, goal), 0.0, s_id)]
    while pq:
        _, gc, u = heapq.heappop(pq)
        if u in closed:
            continue
        closed.add(u)
        if u == g_id:
            hops = 0
            cur = g_id
            while parent[cur] != -1:
                hops += 1
                cur = parent[cur]
            return True, gc, hops
        for v, w in ext_adj[u]:
            ng = gc + w
            if ng < g_cost.get(v, math.inf):
                g_cost[v] = ng
                parent[v] = u
                heapq.heappush(pq, (ng + dist2(ext_nodes[v], goal), ng, v))
    return False, math.inf, 0


# =============================================================================
# 5. EXPERIMENT 4: NONHOLONOMIC BICYCLE RRT (RVC §5.2.5 FIG. 5.14)
# =============================================================================
def wrap_angle(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def se2_dist(a: tuple[float, float, float], b: tuple[float, float, float], w_theta: float = 0.8) -> float:
    dth = wrap_angle(a[2] - b[2])
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (w_theta * dth) ** 2)


def rollout_bicycle(
    state: tuple[float, float, float],
    v: float,
    gamma: float,
    dt: float = 0.65,
    L: float = 1.0,
    substeps: int = 8,
) -> tuple[float, float, float]:
    x, y, th = state
    h = dt / substeps
    for _ in range(substeps):
        x += v * math.cos(th) * h
        y += v * math.sin(th) * h
        th = wrap_angle(th + (v / L) * math.tan(gamma) * h)
    return (x, y, th)


def run_bicycle_rrt(start=(0.0, 0.0, 0.0), goal=(0.0, 2.0, 0.0), n_iter: int = 500, seed: int = 25) -> dict:
    """RVC §5.2.5 parallel-parking RRT: translate 2 m sideways with same heading."""
    rng = random.Random(seed)
    nodes = [start]
    parents = [-1]
    controls: list[tuple[float, float]] = [(0.0, 0.0)]

    for _ in range(n_iter):
        if rng.random() < 0.12:
            x_rand = goal
        else:
            x_rand = (
                rng.uniform(-4.5, 4.5),
                rng.uniform(-2.0, 4.5),
                rng.uniform(-math.pi, math.pi),
            )
        near_idx = min(range(len(nodes)), key=lambda i: se2_dist(nodes[i], x_rand))
        x_near = nodes[near_idx]

        best_state = x_near
        best_ctrl = (0.0, 0.0)
        best_d = math.inf
        for _ in range(10):
            v = 1.0 if rng.random() < 0.5 else -1.0
            gamma = rng.uniform(-1.0, 1.0)
            cand = rollout_bicycle(x_near, v, gamma, dt=0.65, L=1.0)
            d = se2_dist(cand, x_rand)
            if d < best_d:
                best_d = d
                best_state = cand
                best_ctrl = (v, gamma)

        nodes.append(best_state)
        parents.append(near_idx)
        controls.append(best_ctrl)

    best_idx = min(range(len(nodes)), key=lambda i: se2_dist(nodes[i], goal))
    path_ctrls = []
    cur = best_idx
    while parents[cur] != -1:
        path_ctrls.append(controls[cur])
        cur = parents[cur]
    path_ctrls.reverse()
    fwd = sum(1 for v, _ in path_ctrls if v > 0)
    rev = sum(1 for v, _ in path_ctrls if v < 0)
    return {
        "nodes": len(nodes),
        "best_pose": nodes[best_idx],
        "goal_err": se2_dist(nodes[best_idx], goal),
        "segments": len(path_ctrls),
        "forward_segs": fwd,
        "reverse_segs": rev,
    }


def main() -> None:
    print("=== Day 25 Lab: Sampling-Based Motion Planning (PRM, RRT, RRT*, Bicycle RRT) ===\n")

    vb = compare_voronoi_bias()
    print("[1] Voronoi Bias (400 nodes in [0,10]^2, start=(5,5)):")
    print(f"    Naive Random Tree : mean_r={vb['naive'][0]:.2f} m, max_r={vb['naive'][1]:.2f} m, cells={vb['naive'][2]}/100")
    print(f"    RRT (Voronoi bias): mean_r={vb['rrt'][0]:.2f} m, max_r={vb['rrt'][1]:.2f} m, cells={vb['rrt'][2]}/100\n")

    start = (1.0, 1.0)
    goal = (9.0, 9.0)
    rrt_res = run_rrt(start, goal, n_iter=800, rewire=False, seed=42)
    rrts_res = run_rrt(start, goal, n_iter=800, rewire=True, seed=42)
    pct_imp = 100.0 * (rrt_res["path_len"] - rrts_res["path_len"]) / rrt_res["path_len"]
    print("[2] RRT vs. RRT* on 2-Wall Maze (start=(1,1) -> goal=(9,9)):")
    print(f"    Basic RRT : found={rrt_res['found']}, nodes={rrt_res['nodes']} (hit@{rrt_res['first_hit_iter']}), length={rrt_res['path_len']:.2f} m")
    print(f"    RRT*      : found={rrts_res['found']}, nodes={rrts_res['nodes']}, rewires={rrts_res['rewires']}, length={rrts_res['path_len']:.2f} m (-{pct_imp:.1f}%)\n")

    prm_nodes, prm_adj, n_edges, n_comps = build_prm(n_samples=140, k_neighbors=8, max_dist=3.2, seed=12)
    print(f"[3] Multi-Query PRM Roadmap: {len(prm_nodes)} vertices, {n_edges} edges, {n_comps} connected component(s)")
    queries = [
        ("Q1 (BL->TR)", (1.0, 1.0), (9.0, 9.0)),
        ("Q2 (TL->BR)", (1.0, 9.0), (9.0, 1.0)),
        ("Q3 (Mid->TR)", (5.2, 5.0), (9.0, 8.8)),
    ]
    for label, qs, qg in queries:
        ok, dist, hops = query_prm(prm_nodes, prm_adj, qs, qg)
        print(f"    {label:12s}: found={ok}, length={dist:.2f} m, hops={hops}")

    bike = run_bicycle_rrt()
    bp = bike["best_pose"]
    print(f"\n[4] Nonholonomic Bicycle RRT Parallel Park (0,0,0) -> (0,2,0) ({bike['nodes']} nodes):")
    print(f"    Reached pose : ({bp[0]:+.2f} m, {bp[1]:+.2f} m, {math.degrees(bp[2]):+.1f} deg)")
    print(f"    SE(2) error  : {bike['goal_err']:.3f} | segments={bike['segments']} (fwd={bike['forward_segs']}, rev={bike['reverse_segs']})")


if __name__ == "__main__":
    main()
