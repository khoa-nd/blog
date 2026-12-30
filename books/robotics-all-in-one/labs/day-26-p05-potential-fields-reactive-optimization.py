#!/usr/bin/env python3
"""
Day 26 Lab: Reactive Navigation, Virtual Potential Fields & Path Smoothing
Synthesizes Modern Robotics (§10.6–10.8) and Robotics, Vision and Control (§5.1).
Pure Python standard library (zero external dependencies).

Experiments included:
  1. Virtual Potential Field (MR §10.6.1): Attractive bowl + cutoff repulsive barrier,
     demonstrating both goal convergence and a classic twin-pillar local minimum trap.
  2. Nonholonomic Force Projection (MR §10.6.4): Orthogonal projection onto A(q)q_dot = 0
     for a wheeled mobile robot that cannot slide sideways.
  3. Braitenberg Vehicle Bilateral Gradient Ascent (RVC §5.1.1): Inverse-square scalar
     field with left/right sensors at ±2 lateral units, v = 2 - s_R - s_L, gamma = k(s_L - s_R).
  4. Shortcut Path Smoothing (MR §10.8): Subdivide-and-reconnect post-processing that
     shortens a jagged RRT-like path and cuts total turning angle without collision.
"""
from __future__ import annotations

import math
import random


# ---------------------------------------------------------------------------
# 1. Virtual Potential Field (MR §10.6.1)
# ---------------------------------------------------------------------------
def potential_energy_and_force(
    q: tuple[float, float],
    q_goal: tuple[float, float],
    obstacles: list[tuple[float, float, float]],
    k_att: float = 1.0,
    k_rep: float = 12.0,
    d_range: float = 2.2,
    f_max: float = 25.0,
) -> tuple[float, tuple[float, float]]:
    """Compute scalar potential U(q) and induced virtual force F(q) = -grad U(q)."""
    dx_g = q[0] - q_goal[0]
    dy_g = q[1] - q_goal[1]
    u_att = 0.5 * k_att * (dx_g * dx_g + dy_g * dy_g)
    fx, fy = -k_att * dx_g, -k_att * dy_g

    u_rep = 0.0
    for cx, cy, rad in obstacles:
        dx, dy = q[0] - cx, q[1] - cy
        norm = math.hypot(dx, dy)
        d = max(norm - rad, 1e-3)
        if d < d_range:
            term = (d_range - d) / (d_range * d)
            u_rep += 0.5 * k_rep * (term * term)
            # -d/dq [ 0.5 * k_rep * (1/d - 1/d_range)^2 ] = k_rep * (1/d - 1/d_range) / d^2 * grad(d)
            mag = min(k_rep * (1.0 / d - 1.0 / d_range) / (d * d), f_max)
            inv_n = 1.0 / max(norm, 1e-9)
            fx += mag * dx * inv_n
            fy += mag * dy * inv_n

    return u_att + u_rep, (fx, fy)


def simulate_potential_field(
    q_start: tuple[float, float],
    q_goal: tuple[float, float],
    obstacles: list[tuple[float, float, float]],
    k_rep: float = 12.0,
    d_range: float = 2.2,
    dt: float = 0.04,
    max_steps: int = 500,
) -> tuple[list[tuple[float, float]], str]:
    """Integrate kinematic velocity law q_dot = F(q) (MR Eq. 10.5)."""
    qx, qy = q_start
    traj = [(qx, qy)]
    status = "timeout"

    for step in range(max_steps):
        _, (fx, fy) = potential_energy_and_force((qx, qy), q_goal, obstacles, k_rep=k_rep, d_range=d_range)
        f_norm = math.hypot(fx, fy)
        scale = min(f_norm, 3.0) * dt / max(f_norm, 1e-9)
        nx, ny = qx + fx * scale, qy + fy * scale
        if all(math.hypot(nx - cx, ny - cy) > rad + 0.02 for cx, cy, rad in obstacles):
            qx, qy = nx, ny
        traj.append((qx, qy))

        if math.hypot(qx - q_goal[0], qy - q_goal[1]) < 0.15:
            status = "reached_goal"
            break
        if step > 25 and math.hypot(qx - traj[-15][0], qy - traj[-15][1]) < 0.02:
            status = "trapped_local_minimum"
            break

    return traj, status


# ---------------------------------------------------------------------------
# 2. Nonholonomic Velocity Projection (MR §10.6.4)
# ---------------------------------------------------------------------------
def project_rolling_constraint(f_xy: tuple[float, float], theta: float) -> tuple[float, float]:
    """Project desired velocity F onto null space of A(q)q_dot = [-sin(th), cos(th)] q_dot = 0.

    Since A = [-sin(theta), cos(theta)] is unit-norm (A A^T = 1):
      F_proj = (I - A^T A) F = (F . heading) * heading
    """
    ax, ay = -math.sin(theta), math.cos(theta)
    dot_a = ax * f_xy[0] + ay * f_xy[1]
    return (f_xy[0] - ax * dot_a, f_xy[1] - ay * dot_a)


# ---------------------------------------------------------------------------
# 3. Braitenberg Vehicle Bilateral Gradient Ascent (RVC §5.1.1)
# ---------------------------------------------------------------------------
def sensor_field(x: float, y: float, xc: float = 60.0, yc: float = 90.0) -> float:
    """RVC §5.1.1 inverse-square scalar field s(x, y) in [0, 1], peaking at (60, 90)."""
    return 200.0 / ((x - xc) ** 2 + (y - yc) ** 2 + 200.0)


def simulate_braitenberg(
    x0: float = 45.0,
    y0: float = 65.0,
    theta0: float = 0.0,
    gain_k: float = 5.0,
    wheelbase: float = 1.0,
    dt: float = 0.1,
    steps: int = 1500,
) -> list[tuple[float, float, float]]:
    """Simulate RVC §5.1.1 bicycle-model Braitenberg vehicle with lateral sensors at ±2."""
    x, y, th = x0, y0, theta0
    hist = [(x, y, th)]
    for _ in range(steps):
        # Left sensor (+2 along body +y), Right sensor (-2 along body -y)
        xl, yl = x - 2.0 * math.sin(th), y + 2.0 * math.cos(th)
        xr, yr = x + 2.0 * math.sin(th), y - 2.0 * math.cos(th)
        s_l = sensor_field(xl, yl)
        s_r = sensor_field(xr, yr)
        v = 2.0 - s_r - s_l
        # Steer toward higher sensor reading (positive gamma turns left / CCW)
        gamma = max(-0.6, min(0.6, gain_k * (s_l - s_r)))
        x += v * math.cos(th) * dt
        y += v * math.sin(th) * dt
        th += (v / wheelbase) * math.tan(gamma) * dt
        hist.append((x, y, th))
        if math.hypot(x - 60.0, y - 90.0) < 0.5:
            break
    return hist


# ---------------------------------------------------------------------------
# 4. Shortcut Path Smoothing (MR §10.8)
# ---------------------------------------------------------------------------
def segment_collision_free(
    a: tuple[float, float],
    b: tuple[float, float],
    rect_obstacles: list[tuple[float, float, float, float]],
    margin: float = 0.12,
) -> bool:
    """Check whether straight segment a -> b clears all axis-aligned rectangular obstacles."""
    dist = math.hypot(b[0] - a[0], b[1] - a[1])
    samples = max(12, int(math.ceil(dist / 0.1)))
    for k in range(samples + 1):
        t = k / samples
        px = a[0] + t * (b[0] - a[0])
        py = a[1] + t * (b[1] - a[1])
        for x0, y0, x1, y1 in rect_obstacles:
            if (x0 - margin) <= px <= (x1 + margin) and (y0 - margin) <= py <= (y1 + margin):
                return False
    return True


def path_metrics(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """Return (total_length, total_turning_angle_deg) of a polyline path."""
    length = 0.0
    diffs = []
    for i in range(len(pts) - 1):
        dx = pts[i + 1][0] - pts[i][0]
        dy = pts[i + 1][1] - pts[i][1]
        length += math.hypot(dx, dy)
        diffs.append((dx, dy))

    turn_rad = 0.0
    for i in range(len(diffs) - 1):
        n1 = math.hypot(*diffs[i])
        n2 = math.hypot(*diffs[i + 1])
        if n1 > 1e-9 and n2 > 1e-9:
            dot = diffs[i][0] * diffs[i + 1][0] + diffs[i][1] * diffs[i + 1][1]
            cos_a = max(-1.0, min(1.0, dot / (n1 * n2)))
            turn_rad += math.acos(cos_a)
    return length, math.degrees(turn_rad)


def shortcut_smooth(
    raw_path: list[tuple[float, float]],
    rect_obstacles: list[tuple[float, float, float, float]],
    iterations: int = 120,
    seed: int = 42,
) -> list[tuple[float, float]]:
    """MR §10.8 Subdivide-and-reconnect random shortcut smoother."""
    rng = random.Random(seed)
    pts = list(raw_path)
    for _ in range(iterations):
        if len(pts) <= 2:
            break
        i = rng.randrange(0, len(pts) - 2)
        j = rng.randrange(i + 2, len(pts))
        if segment_collision_free(pts[i], pts[j], rect_obstacles):
            pts = pts[: i + 1] + pts[j:]
    return pts


def main() -> None:
    print("=== Experiment 1: Virtual Potential Field (MR §10.6.1) ===")
    obs = [(5.4, 3.85, 0.72), (5.4, 2.15, 0.72), (7.6, 1.05, 0.78)]
    goal = (9.8, 3.0)

    traj_trap, status_trap = simulate_potential_field((2.1, 3.0), goal, obs, k_rep=12.0, d_range=2.0)
    traj_free, status_free = simulate_potential_field((2.1, 5.1), goal, obs, k_rep=12.0, d_range=2.0)
    print(f"Start (2.1, 3.0) -> status={status_trap:22s}, end=({traj_trap[-1][0]:.2f}, {traj_trap[-1][1]:.2f}), steps={len(traj_trap)-1}")
    print(f"Start (2.1, 5.1) -> status={status_free:22s}, end=({traj_free[-1][0]:.2f}, {traj_free[-1][1]:.2f}), steps={len(traj_free)-1}")
    assert status_trap == "trapped_local_minimum", "Expected twin-pillar trap on symmetry axis!"
    assert status_free == "reached_goal", "Expected off-axis start to reach goal!"

    print("\n=== Experiment 2: Nonholonomic Rolling Projection (MR §10.6.4) ===")
    f_des = (2.5, 1.8)
    theta = math.radians(35.0)
    f_proj = project_rolling_constraint(f_des, theta)
    lateral_leak = -math.sin(theta) * f_proj[0] + math.cos(theta) * f_proj[1]
    print(f"Desired F={f_des}, theta=35 deg -> F_proj=({f_proj[0]:.4f}, {f_proj[1]:.4f}), lateral_vel={lateral_leak:.2e}")
    assert abs(lateral_leak) < 1e-12

    print("\n=== Experiment 3: Braitenberg Vehicle (RVC §5.1.1) ===")
    b_hist = simulate_braitenberg()
    end_b = b_hist[-1]
    dist_b = math.hypot(end_b[0] - 60.0, end_b[1] - 90.0)
    print(f"Start=(45, 65) -> End=({end_b[0]:.2f}, {end_b[1]:.2f}), goal=(60, 90), err={dist_b:.2f}, steps={len(b_hist)-1}")
    assert dist_b < 1.0, "Braitenberg vehicle should converge to scalar field maximum!"

    print("\n=== Experiment 4: Shortcut Path Smoothing (MR §10.8) ===")
    rects = [(3.0, 0.8, 4.6, 3.6), (7.0, 2.5, 8.8, 5.2)]
    raw_path = [
        (0.8, 4.5), (1.6, 3.7), (2.2, 4.8), (2.8, 4.1), (4.0, 4.7), (5.1, 4.0),
        (5.6, 2.4), (6.3, 3.1), (6.5, 1.3), (8.0, 1.0), (9.1, 1.8), (10.0, 1.1), (11.2, 1.6),
    ]
    raw_len, raw_turn = path_metrics(raw_path)
    sm_path = shortcut_smooth(raw_path, rects, iterations=120, seed=42)
    sm_len, sm_turn = path_metrics(sm_path)
    print(f"Raw path     : vertices={len(raw_path):2d}, length={raw_len:.2f} m, total_turn={raw_turn:.1f} deg")
    print(f"Smoothed path: vertices={len(sm_path):2d}, length={sm_len:.2f} m, total_turn={sm_turn:.1f} deg")
    assert sm_len < raw_len and sm_turn < raw_turn
    print("\nAll Day 26 First-Principles Robotics checks passed!")


if __name__ == "__main__":
    main()
