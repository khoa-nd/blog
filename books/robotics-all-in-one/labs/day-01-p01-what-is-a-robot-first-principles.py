#!/usr/bin/env python3
"""Day 01 Lab — First-Principles Sense-Plan-Act Closed-Loop vs Open-Loop Control.

Demonstrates on a 2-link planar robot arm (links L1, L2):
  1. Forward kinematics mapping configuration space q = (theta1, theta2)
     to task space (x, y).
  2. Why open-loop actuation fails when an unmodeled physical disturbance
     (e.g., payload sag or backlash) perturbs the joints.
  3. How closing the Sense -> Plan -> Act feedback loop eliminates steady-state error.

Run:
  python3 day-01-p01-what-is-a-robot-first-principles.py
"""
import math


def forward_kinematics(theta1: float, theta2: float, l1: float = 1.0, l2: float = 0.8) -> tuple[float, float]:
    """Map joint configuration q = (theta1, theta2) -> end-effector (x, y)."""
    x = l1 * math.cos(theta1) + l2 * math.cos(theta1 + theta2)
    y = l1 * math.sin(theta1) + l2 * math.sin(theta1 + theta2)
    return x, y


def analytic_ik_2link(x: float, y: float, l1: float = 1.0, l2: float = 0.8) -> tuple[float, float]:
    """Elbow-down analytic inverse kinematics for a reachable target (x, y)."""
    r2 = x * x + y * y
    cos_t2 = max(-1.0, min(1.0, (r2 - l1 * l1 - l2 * l2) / (2.0 * l1 * l2)))
    theta2 = math.acos(cos_t2)
    k1 = l1 + l2 * math.cos(theta2)
    k2 = l2 * math.sin(theta2)
    theta1 = math.atan2(y, x) - math.atan2(k2, k1)
    return theta1, theta2


def simulate_control(target_xy: tuple[float, float], disturbance: tuple[float, float], closed_loop: bool) -> None:
    """Compare open-loop vs closed-loop proportional feedback under joint disturbance."""
    q_goal = analytic_ik_2link(*target_xy)
    q = [0.2, 0.3]  # initial configuration (rad)
    kp = 0.45       # feedback gain (controller stiffness)

    mode = "CLOSED-LOOP (Sense -> Plan -> Act)" if closed_loop else "OPEN-LOOP (Blind Command)"
    print(f"\n=== {mode} ===")
    print(f"Target task-space pose: x={target_xy[0]:.3f} m, y={target_xy[1]:.3f} m")
    print(f"{'Step':>4} | {'theta1 (deg)':>12} | {'theta2 (deg)':>12} | {'End-Effector (x, y)':>22} | {'Pos Error (m)':>13}")
    print("-" * 74)

    for step in range(1, 11):
        if closed_loop:
            # SENSE current joint angles, PLAN proportional correction, ACT on motors
            u0 = kp * (q_goal[0] - q[0])
            u1 = kp * (q_goal[1] - q[1])
            q[0] += u0 + disturbance[0] * (0.15 if step == 1 else 0.0)
            q[1] += u1 + disturbance[1] * (0.15 if step == 1 else 0.0)
        else:
            # Command goal once without sensing the disturbance offset
            if step == 1:
                q[0] = q_goal[0] + disturbance[0]
                q[1] = q_goal[1] + disturbance[1]

        x, y = forward_kinematics(q[0], q[1])
        err = math.hypot(target_xy[0] - x, target_xy[1] - y)
        if step in (1, 2, 4, 6, 8, 10):
            print(
                f"{step:>4} | {math.degrees(q[0]):>12.2f} | {math.degrees(q[1]):>12.2f} | "
                f"({x:>8.3f}, {y:>8.3f})   | {err:>13.5f}"
            )


def main() -> None:
    target = (1.15, 0.95)
    # Simulate an unmodeled 8-deg / -6-deg disturbance (gear backlash / payload sag)
    disturbance_rad = (math.radians(8.0), math.radians(-6.0))

    simulate_control(target, disturbance_rad, closed_loop=False)
    simulate_control(target, disturbance_rad, closed_loop=True)


if __name__ == "__main__":
    main()
