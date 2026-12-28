#!/usr/bin/env python3
"""
Day 24 Lab: Graph & Grid Planning — A*, Wavefront/Distance Transform,
Incremental Replanning (D*-style Costmap Repair), and Obstacle Clearance (Voronoi Ridge).

Synthesizes:
  - Modern Robotics (Lynch & Park), Sections 10.2.3–10.4 (Alg. 10.1, Fig. 10.10–10.12)
  - Robotics, Vision and Control (Peter Corke), Sections 5.2.1–5.2.3 (DXform, D*, Voronoi)

Dependencies: Python standard library only (zero external packages required).
"""
from __future__ import annotations

import heapq
import math
from collections import deque
from typing import Dict, List, Optional, Tuple

Cell = Tuple[int, int]
Grid = List[List[int]]
FloatGrid = List[List[float]]

MOVES_4 = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0)]
MOVES_8 = MOVES_4 + [
    (-1, -1, math.sqrt(2)),
    (-1, 1, math.sqrt(2)),
    (1, -1, math.sqrt(2)),
    (1, 1, math.sqrt(2)),
]


def make_demo_grid(rows: int = 20, cols: int = 28) -> Grid:
    """Create a 2D occupancy grid (0 = free, 1 = obstacle) with a U-shaped wall."""
    grid = [[0] * cols for _ in range(rows)]
    for r in range(3, 15):
        for c in range(11, 13):
            grid[r][c] = 1
    for r in range(3, 5):
        for c in range(6, 12):
            grid[r][c] = 1
    for r in range(13, 15):
        for c in range(6, 12):
            grid[r][c] = 1
    for r in range(8, 18):
        for c in range(19, 21):
            grid[r][c] = 1
    return grid


def heuristic(a: Cell, b: Cell, kind: str = "octile") -> float:
    """Admissible lower-bound heuristics h(n) <= h*(n)."""
    dr, dc = abs(a[0] - b[0]), abs(a[1] - b[1])
    if kind == "zero":
        return 0.0
    if kind == "manhattan":
        return float(dr + dc)
    if kind == "euclidean":
        return math.hypot(dr, dc)
    # Exact tight lower bound for 8-connected grid (1 cardinal, sqrt(2) diagonal)
    return max(dr, dc) + (math.sqrt(2) - 1.0) * min(dr, dc)


def astar_grid(
    grid: Grid,
    start: Cell,
    goal: Cell,
    connectivity: int = 8,
    heur: str = "octile",
    eta: float = 1.0,
    costmap: Optional[FloatGrid] = None,
) -> Tuple[List[Cell], float, int]:
    """
    A* search (MR Algorithm 10.1):
      f(n) = g(n) + eta * h(n)
    - eta = 0.0 (or heur='zero') -> Dijkstra's algorithm
    - eta = 1.0 with admissible h -> Guaranteed optimal shortest path
    - eta > 1.0 -> Weighted / suboptimal A* (faster, not guaranteed optimal)
    """
    rows, cols = len(grid), len(grid[0])
    moves = MOVES_4 if connectivity == 4 else MOVES_8
    g_cost: Dict[Cell, float] = {start: 0.0}
    parent: Dict[Cell, Optional[Cell]] = {start: None}
    closed = set()
    open_pq: List[Tuple[float, float, Cell]] = [
        (eta * heuristic(start, goal, heur), 0.0, start)
    ]
    expanded = 0

    while open_pq:
        _, g_cur, cur = heapq.heappop(open_pq)
        if cur in closed:
            continue
        closed.add(cur)
        expanded += 1

        if cur == goal:
            path: List[Cell] = []
            node: Optional[Cell] = cur
            while node is not None:
                path.append(node)
                node = parent[node]
            return list(reversed(path)), g_cur, expanded

        r, c = cur
        for dr, dc, step_len in moves:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < rows and 0 <= nc < cols) or grid[nr][nc] == 1:
                continue
            # Prevent diagonal corner-cutting through adjacent obstacle cells
            if dr != 0 and dc != 0 and (grid[r + dr][c] == 1 or grid[r][c + dc] == 1):
                continue
            nbr = (nr, nc)
            if nbr in closed:
                continue
            cell_weight = 1.0 if costmap is None else costmap[nr][nc]
            tentative_g = g_cur + step_len * cell_weight
            if tentative_g < g_cost.get(nbr, math.inf):
                g_cost[nbr] = tentative_g
                parent[nbr] = cur
                f_val = tentative_g + eta * heuristic(nbr, goal, heur)
                heapq.heappush(open_pq, (f_val, tentative_g, nbr))

    return [], math.inf, expanded


def wavefront_distance_transform(grid: Grid, goal: Cell) -> FloatGrid:
    """
    4-connected Wavefront / Distance Transform (MR Fig. 10.11 & RVC §5.2.1).
    Propagates exact Manhattan distance outward from goal (score = 0).
    """
    rows, cols = len(grid), len(grid[0])
    dist = [[math.inf] * cols for _ in range(rows)]
    dist[goal[0]][goal[1]] = 0.0
    q = deque([goal])
    while q:
        r, c = q.popleft()
        d_next = dist[r][c] + 1.0
        for dr, dc, _ in MOVES_4:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == 0:
                if d_next < dist[nr][nc]:
                    dist[nr][nc] = d_next
                    q.append((nr, nc))
    return dist


def downhill_from_transform(dist: FloatGrid, start: Cell, goal: Cell) -> List[Cell]:
    """Greedy downhill descent on a goal distance transform (RVC §5.2.1)."""
    rows, cols = len(dist), len(dist[0])
    path = [start]
    cur = start
    while cur != goal:
        r, c = cur
        best = cur
        best_val = dist[r][c]
        for dr, dc, _ in MOVES_4:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and dist[nr][nc] < best_val:
                best_val = dist[nr][nc]
                best = (nr, nc)
        if best == cur:
            break
        cur = best
        path.append(cur)
    return path


class IncrementalCostmapPlanner:
    """
    D*-style reverse costmap planner (RVC §5.2.2):
    Maintains cost-to-goal h(x) and backpointers toward the goal on a traversability
    costmap c(x) > 0 (c * sqrt(2) diagonally, inf for obstacles).
    When a local region increases in traversal cost, only affected downstream cells
    are invalidated and repaired incrementally instead of recomputing the whole grid.
    """

    def __init__(self, grid: Grid, goal: Cell) -> None:
        self.grid = grid
        self.rows, self.cols = len(grid), len(grid[0])
        self.goal = goal
        self.cell_cost: FloatGrid = [
            [math.inf if grid[r][c] == 1 else 1.0 for c in range(self.cols)]
            for r in range(self.rows)
        ]
        self.h: FloatGrid = [[math.inf] * self.cols for _ in range(self.rows)]
        self.backptr: Dict[Cell, Optional[Cell]] = {goal: None}

    def _neighbors(self, cell: Cell) -> List[Tuple[Cell, float]]:
        r, c = cell
        out = []
        for dr, dc, step_len in MOVES_8:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < self.rows and 0 <= nc < self.cols):
                continue
            if self.grid[nr][nc] == 1:
                continue
            if dr != 0 and dc != 0 and (self.grid[r + dr][c] == 1 or self.grid[r][c + dc] == 1):
                continue
            out.append(((nr, nc), step_len))
        return out

    def _edge_cost(self, u: Cell, v: Cell, step_len: float) -> float:
        return step_len * 0.5 * (self.cell_cost[u[0]][u[1]] + self.cell_cost[v[0]][v[1]])

    def plan_initial(self) -> int:
        """Compute full goal-to-all cost-to-go field via reverse Dijkstra wavefront."""
        self.h = [[math.inf] * self.cols for _ in range(self.rows)]
        self.backptr = {self.goal: None}
        self.h[self.goal[0]][self.goal[1]] = 0.0
        pq: List[Tuple[float, Cell]] = [(0.0, self.goal)]
        pops = 0
        while pq:
            d, cur = heapq.heappop(pq)
            if d > self.h[cur[0]][cur[1]] + 1e-12:
                continue
            pops += 1
            for nbr, step_len in self._neighbors(cur):
                cand = d + self._edge_cost(nbr, cur, step_len)
                if cand + 1e-12 < self.h[nbr[0]][nbr[1]]:
                    self.h[nbr[0]][nbr[1]] = cand
                    self.backptr[nbr] = cur
                    heapq.heappush(pq, (cand, nbr))
        return pops

    def modify_cost_and_replan(self, cells: List[Cell], new_cost: float) -> int:
        """
        Update terrain cost on a patch and repair ONLY affected backpointer subtrees
        (the core incremental-replanning mechanism of D*).
        """
        for r, c in cells:
            if self.grid[r][c] == 0:
                self.cell_cost[r][c] = new_cost

        # Step 1: Collect cells whose current backpointer subtree passes through the modified patch
        affected = set(cells)
        changed = True
        while changed:
            changed = False
            for r in range(self.rows):
                for c in range(self.cols):
                    u = (r, c)
                    if u in affected or self.grid[r][c] == 1:
                        continue
                    if self.backptr.get(u) in affected:
                        affected.add(u)
                        changed = True

        # Step 2: Reset only affected cells and seed OPEN from unaffected boundary neighbors
        pq: List[Tuple[float, Cell]] = []
        for u in affected:
            if u != self.goal:
                self.h[u[0]][u[1]] = math.inf
                self.backptr[u] = None

        for u in affected:
            for nbr, step_len in self._neighbors(u):
                if nbr not in affected and math.isfinite(self.h[nbr[0]][nbr[1]]):
                    cand = self.h[nbr[0]][nbr[1]] + self._edge_cost(u, nbr, step_len)
                    if cand < self.h[u[0]][u[1]]:
                        self.h[u[0]][u[1]] = cand
                        self.backptr[u] = nbr
                        heapq.heappush(pq, (cand, u))

        # Step 3: Propagate updates incrementally only inside the affected wavefront
        pops = 0
        while pq:
            d, cur = heapq.heappop(pq)
            if d > self.h[cur[0]][cur[1]] + 1e-12:
                continue
            pops += 1
            for nbr, step_len in self._neighbors(cur):
                cand = d + self._edge_cost(nbr, cur, step_len)
                if cand + 1e-12 < self.h[nbr[0]][nbr[1]]:
                    self.h[nbr[0]][nbr[1]] = cand
                    self.backptr[nbr] = cur
                    heapq.heappush(pq, (cand, nbr))
        return pops

    def extract_path(self, start: Cell) -> Tuple[List[Cell], float]:
        path = [start]
        cur = start
        seen = {start}
        while cur != self.goal:
            nxt = self.backptr.get(cur)
            if nxt is None or nxt in seen:
                return [], math.inf
            path.append(nxt)
            seen.add(nxt)
            cur = nxt
        return path, self.h[start[0]][start[1]]


def obstacle_distance_transform(grid: Grid) -> FloatGrid:
    """
    Exact Euclidean distance from every free cell to the nearest obstacle or map border.
    Ridge lines of this field correspond to the Generalized Voronoi Roadmap (RVC Fig. 5.9d).
    """
    rows, cols = len(grid), len(grid[0])
    obs_coords = [
        (r, c)
        for r in range(rows)
        for c in range(cols)
        if grid[r][c] == 1 or r == 0 or r == rows - 1 or c == 0 or c == cols - 1
    ]
    d_min: FloatGrid = [[math.inf] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            d_min[r][c] = min(math.hypot(r - r0, c - c0) for r0, c0 in obs_coords)
    return d_min


def main() -> None:
    grid = make_demo_grid()
    start, goal = (9, 8), (11, 24)

    print("=== 1. A* vs Dijkstra vs Weighted A* (8-connected, MR §10.2.4) ===")
    p_dijk, c_dijk, e_dijk = astar_grid(grid, start, goal, 8, heur="zero", eta=1.0)
    p_astar, c_astar, e_astar = astar_grid(grid, start, goal, 8, heur="octile", eta=1.0)
    p_w2, c_w2, e_w2 = astar_grid(grid, start, goal, 8, heur="octile", eta=2.5)
    print(f"Dijkstra (h=0)        : cost = {c_dijk:6.2f}, expanded = {e_dijk:3d} cells, steps = {len(p_dijk)-1}")
    print(f"A* (admissible η=1.0) : cost = {c_astar:6.2f}, expanded = {e_astar:3d} cells, steps = {len(p_astar)-1}")
    print(f"Weighted A* (η=2.5)   : cost = {c_w2:6.2f}, expanded = {e_w2:3d} cells, steps = {len(p_w2)-1}")
    assert abs(c_dijk - c_astar) < 1e-9, "Admissible A* must match Dijkstra's exact optimal cost!"
    assert e_astar < e_dijk, "A* should expand fewer cells than Dijkstra!"
    print(f"-> A* saved {(1.0 - e_astar / e_dijk) * 100:.1f}% expansions with ZERO optimality loss.\n")

    print("=== 2. Wavefront / Distance Transform (4-connected, MR Fig. 10.11 & RVC §5.2.1) ===")
    wf = wavefront_distance_transform(grid, goal)
    p_wf = downhill_from_transform(wf, start, goal)
    _, c_a4, e_a4 = astar_grid(grid, start, goal, 4, heur="manhattan", eta=1.0)
    print(f"Wavefront downhill len: {len(p_wf)-1} steps (dist[start] = {wf[start[0]][start[1]]:.0f})")
    print(f"4-conn A* (Manhattan) : cost = {c_a4:.0f}, expanded = {e_a4} cells")
    assert abs((len(p_wf) - 1) - c_a4) < 1e-9 and abs(wf[start[0]][start[1]] - c_a4) < 1e-9
    print("-> Greedy downhill on the goal distance transform matches 4-conn A* exactly.\n")

    print("=== 3. Incremental Replanning on Costmap (D*-style, RVC §5.2.2) ===")
    dstar = IncrementalCostmapPlanner(grid, goal)
    init_pops = dstar.plan_initial()
    _, cost0 = dstar.extract_path(start)
    # Place high-cost mud patch across the upper corridor (rows 0..3, cols 11..15)
    mud_patch = [(r, c) for r in range(0, 4) for c in range(11, 16) if grid[r][c] == 0]
    replan_pops = dstar.modify_cost_and_replan(mud_patch, new_cost=5.0)
    _, cost1 = dstar.extract_path(start)
    # Cross-check against full reverse Dijkstra on updated costmap
    dstar_full = IncrementalCostmapPlanner(grid, goal)
    dstar_full.cell_cost = [row[:] for row in dstar.cell_cost]
    dstar_full.plan_initial()
    _, cost1_full = dstar_full.extract_path(start)
    print(f"Initial plan          : cost = {cost0:6.2f}, pops = {init_pops}")
    print(f"Incremental replan    : cost = {cost1:6.2f}, pops = {replan_pops} ({100*replan_pops/init_pops:.1f}% of full plan)")
    assert abs(cost1 - cost1_full) < 1e-9, "Incremental replan must match exact full replan!"
    print("-> Incremental repair matched exact full replan while updating only the affected wavefront.\n")

    print("=== 4. Shortest Path vs. Voronoi-Ridge Clearance (RVC §5.2.3) ===")
    clearance = obstacle_distance_transform(grid)
    voronoi_cost = [
        [1.0 + 3.0 / max(clearance[r][c], 0.5) for c in range(len(grid[0]))]
        for r in range(len(grid))
    ]
    p_vor, _, _ = astar_grid(grid, start, goal, 8, heur="octile", eta=1.0, costmap=voronoi_cost)
    min_cl_short = min(clearance[r][c] for r, c in p_astar)
    avg_cl_short = sum(clearance[r][c] for r, c in p_astar) / len(p_astar)
    min_cl_vor = min(clearance[r][c] for r, c in p_vor)
    avg_cl_vor = sum(clearance[r][c] for r, c in p_vor) / len(p_vor)
    print(f"Shortest A* path      : steps = {len(p_astar)-1:2d}, min clearance = {min_cl_short:.2f}, avg clearance = {avg_cl_short:.2f}")
    print(f"Voronoi-biased path   : steps = {len(p_vor)-1:2d}, min clearance = {min_cl_vor:.2f}, avg clearance = {avg_cl_vor:.2f}")
    assert avg_cl_vor > avg_cl_short, "Voronoi-biased path must maintain higher obstacle clearance!"
    print("-> All Day 24 assertions passed cleanly!")


if __name__ == "__main__":
    main()
