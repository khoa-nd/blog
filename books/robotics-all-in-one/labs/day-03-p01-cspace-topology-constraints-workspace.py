#!/usr/bin/env python3
"""
Day 03 Hands-On Lab: Configuration Space Topology, Constraints & Workspace
Synthesizing Modern Robotics (Lynch & Park, §2.3–2.5).

Pure Python stdlib (zero dependencies) — three first-principles experiments:
1. Explicit vs. Implicit S^2 Singularity Test (North Pole velocity blowup).
2. Holonomic 4-Bar Loop-Closure Verification: g(q) = 0 and (dg/dq) q_dot = 0.
3. Nonholonomic Rolling Coin Parallel-Park Wiggle: A(q) q_dot = 0 with net sideways drift!
"""
import math


def norm(vec: list[float]) -> float:
    return math.sqrt(sum(v * v for v in vec))


def matvec(M: list[list[float]], v: list[float]) -> list[float]:
    return [sum(row[j] * v[j] for j in range(len(v))) for row in M]


def pole_singularity_demo() -> None:
    """Compare explicit (lat, lon) velocity against implicit (x, y, z) velocity near North Pole."""
    print("=== 1. S^2 Pole Singularity: Explicit (lat, lon) vs. Implicit (x, y, z) ===")
    v_phys = 1.0  # constant unit speed on unit sphere (rad/s)
    print(f"{'Pole miss eps (deg)':>20} | {'Max |d(lon)/dt| (rad/s)':>24} | {'Implicit ||v||':>15} | {'max | ||p||-1 |':>15}")
    print("-" * 82)
    n_pts = 2001
    for eps_deg in [30.0, 10.0, 2.0, 0.2, 0.02]:
        eps = math.radians(eps_deg)
        max_lon_dot = 0.0
        max_norm_err = 0.0
        speed_sum = 0.0
        for i in range(n_pts):
            t = -0.25 + 0.50 * i / (n_pts - 1)
            # Great circle tilted by (pi/2 - eps): passes within angle eps of North Pole (0, 0, 1)
            x = math.sin(v_phys * t)
            y = -math.sin(eps) * math.cos(v_phys * t)
            z = math.cos(eps) * math.cos(v_phys * t)
            vx = v_phys * math.cos(v_phys * t)
            vy = v_phys * math.sin(eps) * math.sin(v_phys * t)
            vz = -v_phys * math.cos(eps) * math.sin(v_phys * t)

            speed_sum += norm([vx, vy, vz])
            max_norm_err = max(max_norm_err, abs(x * x + y * y + z * z - 1.0))
            lon_dot = (x * vy - y * vx) / (x * x + y * y)
            max_lon_dot = max(max_lon_dot, abs(lon_dot))
        print(f"{eps_deg:20.2f} | {max_lon_dot:24.2f} | {speed_sum / n_pts:15.6f} | {max_norm_err:15.2e}")
    print("-> Physical speed stays 1.000 everywhere; only the flat chart explodes near the pole!\n")


def four_bar_holonomic_demo() -> None:
    """Verify loop-closure g(q) = 0 and Pfaffian derivative (dg/dq) q_dot = 0 on a 4-bar linkage."""
    print("=== 2. Holonomic Constraints: Planar 4-Bar Loop-Closure g(q) = 0 ===")
    L1, L2, L3, L4 = 1.0, 2.0, 1.0, 2.0

    def g(q: list[float]) -> list[float]:
        t1, t2, t3, t4 = q
        return [
            L1 * math.cos(t1) + L2 * math.cos(t1 + t2) + L3 * math.cos(t1 + t2 + t3) + L4 * math.cos(t1 + t2 + t3 + t4),
            L1 * math.sin(t1) + L2 * math.sin(t1 + t2) + L3 * math.sin(t1 + t2 + t3) + L4 * math.sin(t1 + t2 + t3 + t4),
            t1 + t2 + t3 + t4 - 2.0 * math.pi,
        ]

    def dg_dq(q: list[float]) -> list[list[float]]:
        t1, t2, t3, t4 = q
        s1, c1 = math.sin(t1), math.cos(t1)
        s12, c12 = math.sin(t1 + t2), math.cos(t1 + t2)
        s123, c123 = math.sin(t1 + t2 + t3), math.cos(t1 + t2 + t3)
        s1234, c1234 = math.sin(t1 + t2 + t3 + t4), math.cos(t1 + t2 + t3 + t4)
        return [
            [-L1 * s1 - L2 * s12 - L3 * s123 - L4 * s1234,
             -L2 * s12 - L3 * s123 - L4 * s1234,
             -L3 * s123 - L4 * s1234,
             -L4 * s1234],
            [L1 * c1 + L2 * c12 + L3 * c123 + L4 * c1234,
             L2 * c12 + L3 * c123 + L4 * c1234,
             L3 * c123 + L4 * c1234,
             L4 * c1234],
            [1.0, 1.0, 1.0, 1.0],
        ]

    # Parametric 1-DOF curve on the 4-bar C-space (MR Fig. 2.10 convention):
    # Link headings: alpha, pi, pi+alpha, 2*pi (Link 4 closes rightward back to origin)
    alpha = math.radians(60.0)
    alpha_dot = 1.5  # rad/s
    q = [alpha, math.pi - alpha, alpha, math.pi - alpha]
    q_dot = [alpha_dot, -alpha_dot, alpha_dot, -alpha_dot]

    pos_res = norm(g(q))
    vel_res = norm(matvec(dg_dq(q), q_dot))
    q_deg = [round(math.degrees(v), 1) for v in q]
    print(f"q (deg)           = {q_deg}")
    print(f"||g(q)||          = {pos_res:.2e}  (loop closed!)")
    print(f"||(dg/dq) q_dot|| = {vel_res:.2e}  (velocity tangent to 1D C-space curve)")
    print("3 independent constraints on 4 joints => C-space dim = 4 - 3 = 1 DOF\n")


def rolling_coin_nonholonomic_demo() -> None:
    """Simulate upright rolling coin (MR Eq. 2.10): zero slip A(q) q_dot = 0 yet pure sideways shift."""
    print("=== 3. Nonholonomic Rolling Coin: Zero Slip A(q) q_dot = 0 -> Sideways Motion ===")
    r = 0.25  # coin radius (m)
    q = [0.0, 0.0, 0.0, 0.0]  # [x, y, phi, theta]
    dt = 0.005
    max_pfaffian_err = 0.0

    # Parallel-parking commutator cycle:
    # (1) roll forward +dtheta, (2) steer +dphi, (3) roll back -dtheta, (4) steer -dphi
    dphi = math.radians(35.0)
    dtheta = 3.0  # rad
    segments = [
        ("Roll forward ", 0.0, +dtheta),
        ("Steer +35 deg", +dphi, 0.0),
        ("Roll backward", 0.0, -dtheta),
        ("Steer -35 deg", -dphi, 0.0),
    ]

    for cycle in range(1, 4):
        for _name, w_phi, w_theta in segments:
            steps = int(1.0 / dt)
            for _ in range(steps):
                phi = q[2]
                q_dot = [r * w_theta * math.cos(phi), r * w_theta * math.sin(phi), w_phi, w_theta]
                A = [
                    [1.0, 0.0, 0.0, -r * math.cos(phi)],
                    [0.0, 1.0, 0.0, -r * math.sin(phi)],
                ]
                max_pfaffian_err = max(max_pfaffian_err, norm(matvec(A, q_dot)))
                q = [q[i] + q_dot[i] * dt for i in range(4)]
        print(
            f"After wiggle cycle {cycle}: x = {q[0]:+.4f} m, y = {q[1]:+.4f} m, "
            f"phi = {math.degrees(q[2]):+.1f} deg, theta = {q[3]:+.2f} rad"
        )
    print(f"Max Pfaffian no-slip residual ||A(q) q_dot|| = {max_pfaffian_err:.2e}")
    print("-> Heading phi & spin theta return to 0, yet the coin slid sideways along -y without slipping!")


if __name__ == "__main__":
    pole_singularity_demo()
    four_bar_holonomic_demo()
    rolling_coin_nonholonomic_demo()
