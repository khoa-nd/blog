#!/usr/bin/env python3
"""
Day 23 Lab: Motion Planning Foundations — C-Space Obstacles & Collision Geometry
Synthesizing Lynch & Park, Modern Robotics (§10.1–10.2.2).

Pure Python standard-library implementation (zero external dependencies).
Demonstrates:
1. Exact 2D convex Minkowski sum C_obs = B (+) (-A_0) for a translating/rotating polygon.
2. Narrow-passage feasibility for a circular mobile robot (MR Fig. 10.4).
3. Conservative sphere-union distance d(q, B) = min_{i,j} (||r_i(q) - b_j|| - R_i - B_j)
   for a 2R planar arm, torus C-space occupancy, connected components, and swept-segment safety.
"""

from collections import deque
import math


# ---------------------------------------------------------------------------
# 1. Exact 2D Convex Minkowski Sum: C_obs = B (+) (-A_0)
# ---------------------------------------------------------------------------
def _ccw_bottom_left(poly):
    """Return vertices in CCW order starting from the lowest-y (then lowest-x) vertex."""
    pts = [(float(x), float(y)) for x, y in poly]
    n = len(pts)
    area = 0.5 * sum(
        pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1]
        for i in range(n)
    )
    if area < 0.0:
        pts.reverse()
    idx = min(range(n), key=lambda k: (pts[k][1], pts[k][0]))
    return pts[idx:] + pts[:idx]


def minkowski_sum_convex(poly_a, poly_b):
    """Exact O(n + m) Minkowski sum of two 2D convex polygons."""
    A = _ccw_bottom_left(poly_a)
    B = _ccw_bottom_left(poly_b)
    n, m = len(A), len(B)
    i = j = 0
    result = []
    while i < n or j < m:
        ax, ay = A[i % n]
        bx, by = B[j % m]
        result.append((ax + bx, ay + by))
        eax = A[(i + 1) % n][0] - ax
        eay = A[(i + 1) % n][1] - ay
        ebx = B[(j + 1) % m][0] - bx
        eby = B[(j + 1) % m][1] - by
        cross = eax * eby - eay * ebx
        if i < n and (j == m or cross > 1e-12):
            i += 1
        elif j < m and (i == n or cross < -1e-12):
            j += 1
        else:
            i += 1
            j += 1
    return result


def rotate_poly(poly, theta):
    c, s = math.cos(theta), math.sin(theta)
    return [(c * x - s * y, s * x + c * y) for x, y in poly]


def point_in_convex_poly(pt, poly, tol=1e-9):
    """True if pt lies inside or on the boundary of a CCW convex polygon."""
    px, py = pt
    n = len(poly)
    for k in range(n):
        ax, ay = poly[k]
        bx, by = poly[(k + 1) % n]
        if (bx - ax) * (py - ay) - (by - ay) * (px - ax) < -tol:
            return False
    return True


def c_obstacle_polygon(robot_local, obstacle, theta=0.0):
    """Compute exact 2D C-obstacle slice at orientation theta: B (+) (-R(theta) A_0)."""
    neg_rot = [(-x, -y) for x, y in rotate_poly(robot_local, theta)]
    return minkowski_sum_convex(obstacle, neg_rot)


# ---------------------------------------------------------------------------
# 2. Conservative Sphere-Union Signed Distance (MR §10.2.2)
# ---------------------------------------------------------------------------
def sphere_union_distance(robot_spheres, obs_spheres):
    """
    MR Eq. §10.2.2: d(q, B) = min_{i, j} (||r_i(q) - b_j|| - R_i - B_j).
    Each sphere is a tuple (x, y, radius).
    """
    return min(
        math.hypot(rx - bx, ry - by) - rr - br
        for rx, ry, rr in robot_spheres
        for bx, by, br in obs_spheres
    )


def arm_2r_spheres(theta1, theta2, L1=1.0, L2=0.85, n_per_link=5, link_radius=0.11):
    """Cover a 2R planar arm conservatively with overlapping spheres along both links."""
    p1x, p1y = L1 * math.cos(theta1), L1 * math.sin(theta1)
    p2x = p1x + L2 * math.cos(theta1 + theta2)
    p2y = p1y + L2 * math.sin(theta1 + theta2)
    spheres = []
    for k in range(1, n_per_link + 1):
        t = k / n_per_link
        spheres.append((t * p1x, t * p1y, link_radius))
    for k in range(1, n_per_link + 1):
        t = k / n_per_link
        spheres.append((p1x + t * (p2x - p1x), p1y + t * (p2y - p1y), link_radius))
    return spheres


def check_segment_grown_spheres(
    q_start, q_end, obs_spheres, L1=1.0, L2=0.85, link_radius=0.11, n_steps=24
):
    """
    Swept-volume segment check (MR §10.2.2):
    Grow each robot sphere by half the worst-case endpoint step displacement
    so discrete free samples guarantee a continuously collision-free segment.
    """
    dt1 = abs(q_end[0] - q_start[0]) / n_steps
    dt2 = abs(q_end[1] - q_start[1]) / n_steps
    growth = 0.5 * ((L1 + L2) * dt1 + L2 * dt2)
    min_d = math.inf
    for step in range(n_steps + 1):
        s = step / n_steps
        t1 = (1.0 - s) * q_start[0] + s * q_end[0]
        t2 = (1.0 - s) * q_start[1] + s * q_end[1]
        d = sphere_union_distance(
            arm_2r_spheres(t1, t2, L1=L1, L2=L2, link_radius=link_radius + growth),
            obs_spheres,
        )
        min_d = min(min_d, d)
    return (min_d > 0.0), min_d, growth


def count_torus_free_components(free_grid):
    """Count connected components of C_free on a 2D torus T^2 (periodic wrap)."""
    H, W = len(free_grid), len(free_grid[0])
    visited = [[False] * W for _ in range(H)]
    comps = 0
    for r in range(H):
        for c in range(W):
            if free_grid[r][c] and not visited[r][c]:
                comps += 1
                queue = deque([(r, c)])
                visited[r][c] = True
                while queue:
                    cr, cc = queue.popleft()
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = (cr + dr) % H, (cc + dc) % W
                        if free_grid[nr][nc] and not visited[nr][nc]:
                            visited[nr][nc] = True
                            queue.append((nr, nc))
    return comps


# ---------------------------------------------------------------------------
# Main Verification Suite
# ---------------------------------------------------------------------------
def main():
    print("=" * 68)
    print("Day 23 Lab · C-Space Obstacles, Minkowski Sum & Sphere Collision")
    print("=" * 68)

    # --- Experiment 1: Exact Minkowski Sum B (+) (-A(theta)) (MR Fig. 10.5–10.6) ---
    robot_tri = [(0.0, 0.0), (0.8, 0.25), (0.25, 0.75)]
    obstacle_rect = [(2.0, 1.0), (3.5, 1.0), (3.5, 2.2), (2.0, 2.2)]
    print("\n[1] Exact Minkowski Sum C_obs = B (+) (-A(theta)) for Rotating Triangle")
    for deg in (0, 45, 90):
        c_obs = c_obstacle_polygon(robot_tri, obstacle_rect, math.radians(deg))
        print(
            f"  theta = {deg:3d} deg | vertices = {len(c_obs)} "
            f"| hit(1.9,1.5)={point_in_convex_poly((1.9, 1.5), c_obs)} "
            f"| hit(0.8,0.5)={point_in_convex_poly((0.8, 0.5), c_obs)}"
        )

    # --- Experiment 2: Narrow Passage for Circular Mobile Robot (MR Fig. 10.4) ---
    obs_pair = [(0.0, 0.0, 0.70), (2.4, 0.0, 0.70)]  # Workspace gap = 1.00 m
    print("\n[2] Narrow Passage Check (MR Fig. 10.4) | Workspace gap = 1.00 m")
    for R_bot in (0.40, 0.50, 0.60):
        d_mid = sphere_union_distance([(1.2, 0.0, R_bot)], obs_pair)
        verdict = "PASSABLE (C_free connected)" if d_mid > 0 else "BLOCKED (C_obs fused!)"
        print(f"  Robot R = {R_bot:.2f} m (2R = {2*R_bot:.2f} m) -> d_mid = {d_mid:+.3f} m | {verdict}")

    # --- Experiment 3: 2R Arm Torus C-Space & Connected Components (MR Fig. 10.2) ---
    obs_3 = [(1.05, 0.75, 0.32), (-0.95, 0.55, 0.34), (0.25, -1.15, 0.30)]
    obs_split = [(0.0, 0.72, 0.44), (0.0, -0.72, 0.44)]
    N = 64
    for name, obs_list in (("3-Obstacle (MR 10.2)", obs_3), ("Split-Torus", obs_split)):
        free_grid = [
            [
                sphere_union_distance(
                    arm_2r_spheres(2.0 * math.pi * i / N, 2.0 * math.pi * j / N),
                    obs_list,
                ) > 0.0
                for j in range(N)
            ]
            for i in range(N)
        ]
        free_pct = 100.0 * sum(sum(row) for row in free_grid) / (N * N)
        comps = count_torus_free_components(free_grid)
        print(f"\n[3] 2R Arm Torus T^2 ({name}, {N}x{N} grid)")
        print(f"  C_free = {free_pct:.1f}% | C_obs = {100.0 - free_pct:.1f}% | Connected components = {comps}")
        if name == "Split-Torus":
            assert comps >= 2, "Expected Split-Torus obstacles to disconnect C_free!"

    # --- Experiment 4: Grown-Sphere Swept-Volume Segment Check (MR §10.2.2) ---
    safe, min_d, growth = check_segment_grown_spheres((0.0, 0.0), (0.25, -0.35), obs_3, n_steps=24)
    print("\n[4] Continuous Segment Verification via Grown Spheres (MR §10.2.2)")
    print(f"  Segment (0.0, 0.0) -> (0.25, -0.35) | growth = +{growth:.4f} m")
    print(f"  Min grown distance = {min_d:+.4f} m | Continuously safe = {safe}")
    assert safe, "Expected test motion segment to be continuously collision-free."
    print("\nAll Day 23 geometry & collision checks passed cleanly!")


if __name__ == "__main__":
    main()
