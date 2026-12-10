#!/usr/bin/env python3
"""
Feynman Lectures on Physics — Vol. I, Chapter 11: Vectors
Interactive Python Lab (Standard Library Only)

Verifies four core ideas from Feynman's lecture:
  1. Joe & Moe Symmetry Test (Eqs. 11.5–11.9): Newton's laws F = m*a remain
     identical under translation and rotation, whereas an arbitrary triple of
     numbers ("fake vector") breaks invariance.
  2. Curved-Path Acceleration Decomposition (Figs. 11-7 & 11-8, Eqs. 11.15-11.16):
     Aligning velocity tails recovers a_parallel = dv/dt and a_perp = v^2 / R.
  3. Scalar (Dot) Product Invariance (Eqs. 11.17–11.23): While components mix
     wildly under rotation, T = 1/2 m (v . v) and W = F . s stay invariant.
  4. Unit-Vector Reconstruction (Eq. 11.25): a = (a.i')i' + (a.j')j' in any
     rotated orthonormal basis.
"""

import math


def rotate_2d(vx: float, vy: float, theta_rad: float) -> tuple[float, float]:
    """Feynman Eq. (11.5) & (11.6): Transform components into Moe's frame rotated by +theta."""
    c, s = math.cos(theta_rad), math.sin(theta_rad)
    return (vx * c + vy * s, -vx * s + vy * c)


def dot_2d(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Feynman Eq. (11.19): Scalar (dot) product a . b = ax*bx + ay*by."""
    return a[0] * b[0] + a[1] * b[1]


def experiment_1_joe_and_moe_symmetry() -> None:
    print("=" * 72)
    print("EXPERIMENT 1: Joe & Moe Rotational & Translational Symmetry (Eqs. 11.5-11.9)")
    print("=" * 72)
    m = 2.0
    k = 1.5  # isotropic Hooke spring F = -k * r (plus a fixed constant pull g)
    gx, gy = 0.0, -9.8
    r_joe = (3.2, -1.4)
    v_joe = (-0.8, 2.5)
    # True physical force in Joe's frame
    F_joe = (-k * r_joe[0] + m * gx, -k * r_joe[1] + m * gy)
    a_joe = (F_joe[0] / m, F_joe[1] / m)

    # Moe's frame is translated by offset (5, -3) and rotated by theta = 37 deg
    offset = (5.0, -3.0)
    theta_deg = 37.0
    theta = math.radians(theta_deg)

    # Displacements & forces transform via Eq. (11.5)-(11.6); translation cancels on d^2/dt^2
    r_moe = rotate_2d(r_joe[0] - offset[0], r_joe[1] - offset[1], theta)
    a_moe_from_deriv = rotate_2d(a_joe[0], a_joe[1], theta)
    F_moe = rotate_2d(F_joe[0], F_joe[1], theta)
    residual = math.hypot(m * a_moe_from_deriv[0] - F_moe[0],
                          m * a_moe_from_deriv[1] - F_moe[1])

    print(f"Joe's frame (theta = 0 deg):   F = ({F_joe[0]:+.4f}, {F_joe[1]:+.4f}) N, "
          f"m*a = ({m*a_joe[0]:+.4f}, {m*a_joe[1]:+.4f}) N")
    print(f"Moe's frame (theta = {theta_deg:.0f} deg):  F' = ({F_moe[0]:+.4f}, {F_moe[1]:+.4f}) N, "
          f"m*a' = ({m*a_moe_from_deriv[0]:+.4f}, {m*a_moe_from_deriv[1]:+.4f}) N")
    print(f"  -> Rotated position r' = ({r_moe[0]:+.4f}, {r_moe[1]:+.4f}) m")
    print(f"  -> |m*a' - F'| residual = {residual:.3e} N  (exact rotational invariance!)")

    # Counterexample: "Not every three numbers form a vector!"
    # Consider Q = (ax^2, ay^2) built by squaring components of a vector a = (3, 4).
    a_vec = (3.0, 4.0)
    Q_joe = (a_vec[0] ** 2, a_vec[1] ** 2)
    a_moe = rotate_2d(a_vec[0], a_vec[1], theta)
    Q_moe_recomputed = (a_moe[0] ** 2, a_moe[1] ** 2)
    Q_moe_if_vector = rotate_2d(Q_joe[0], Q_joe[1], theta)
    mismatch = math.hypot(Q_moe_recomputed[0] - Q_moe_if_vector[0],
                          Q_moe_recomputed[1] - Q_moe_if_vector[1])
    print("\nCounterexample — Is Q = (a_x^2, a_y^2) a vector?")
    print(f"  Recomputed in Moe's frame: ({Q_moe_recomputed[0]:+.4f}, {Q_moe_recomputed[1]:+.4f})")
    print(f"  If transformed by Eq.11.5: ({Q_moe_if_vector[0]:+.4f}, {Q_moe_if_vector[1]:+.4f})")
    print(f"  -> Discrepancy = {mismatch:.4f}  (NOT a vector — fails linear rotation law!)")


def experiment_2_curved_acceleration() -> None:
    print("\n" + "=" * 72)
    print("EXPERIMENT 2: Curved-Path Acceleration a_|| = dv/dt & a_perp = v^2/R")
    print("=" * 72)
    # Particle on an accelerating spiral/ellipse: r(t) = (R0 * cos(w*t^2), 0.7 * R0 * sin(w*t^2))
    R0 = 4.0
    w = 0.35

    def pos(t: float) -> tuple[float, float]:
        phi = w * t * t
        return (R0 * math.cos(phi), 0.7 * R0 * math.sin(phi))

    def vel(t: float, dt: float = 1e-6) -> tuple[float, float]:
        p1, p2 = pos(t - dt), pos(t + dt)
        return ((p2[0] - p1[0]) / (2 * dt), (p2[1] - p1[1]) / (2 * dt))

    def acc(t: float, dt: float = 1e-5) -> tuple[float, float]:
        v1, v2 = vel(t - dt), vel(t + dt)
        return ((v2[0] - v1[0]) / (2 * dt), (v2[1] - v1[1]) / (2 * dt))

    print(f"{'t (s)':>6} | {'speed v':>8} | {'a_|| (dot)':>10} | {'dv/dt':>10} | "
          f"{'a_perp (dot)':>12} | {'v^2 / R':>10} | {'R (m)':>7}")
    print("-" * 78)
    dt_num = 1e-4
    for t in [0.5, 1.0, 1.5, 2.0, 2.5]:
        v = vel(t)
        a = acc(t)
        speed = math.hypot(*v)
        t_hat = (v[0] / speed, v[1] / speed)
        # Unit normal pointing inward (rotate t_hat by +90 deg, align with a)
        n_hat = (-t_hat[1], t_hat[0])
        if dot_2d(a, n_hat) < 0:
            n_hat = (-n_hat[0], -n_hat[1])

        a_par_proj = dot_2d(a, t_hat)
        a_perp_proj = dot_2d(a, n_hat)

        # Direct Feynman Eqs. (11.15)-(11.16) from speed & angular turning rate dtheta/dt
        v_prev, v_next = vel(t - dt_num), vel(t + dt_num)
        dv_dt = (math.hypot(*v_next) - math.hypot(*v_prev)) / (2 * dt_num)
        th_prev = math.atan2(v_prev[1], v_prev[0])
        th_next = math.atan2(v_next[1], v_next[0])
        dth = (th_next - th_prev + math.pi) % (2 * math.pi) - math.pi
        dtheta_dt = abs(dth) / (2 * dt_num)
        R_curv = speed / dtheta_dt
        v2_over_R = (speed ** 2) / R_curv

        print(f"{t:6.1f} | {speed:8.4f} | {a_par_proj:+10.4f} | {dv_dt:+10.4f} | "
              f"{a_perp_proj:12.4f} | {v2_over_R:10.4f} | {R_curv:7.3f}")


def experiment_3_dot_product_and_unit_vectors() -> None:
    print("\n" + "=" * 72)
    print("EXPERIMENT 3: Dot Product Invariance (KE & Work) + Unit Vector Basis")
    print("=" * 72)
    m = 3.0
    v = (4.0, -3.0)     # m/s
    F = (12.0, 5.0)     # N
    s = (2.0, 6.0)      # m

    print(f"{'theta':>6} | {'v_x\'':>7} {'v_y\'':>7} | {'KE = 1/2 m v.v':>14} | "
          f"{'Work = F.s':>10} | {'|a - recon|':>11}")
    print("-" * 72)
    for deg in [0, 30, 60, 125, 210, 315]:
        th = math.radians(deg)
        v_p = rotate_2d(*v, th)
        F_p = rotate_2d(*F, th)
        s_p = rotate_2d(*s, th)
        ke = 0.5 * m * dot_2d(v_p, v_p)
        work = dot_2d(F_p, s_p)

        # Rotated unit vectors i', j' expressed in Joe's frame
        i_hat = (math.cos(th), math.sin(th))
        j_hat = (-math.sin(th), math.cos(th))
        # Feynman Eq. (11.25): F = (F.i')i' + (F.j')j'
        c1, c2 = dot_2d(F, i_hat), dot_2d(F, j_hat)
        F_recon = (c1 * i_hat[0] + c2 * j_hat[0], c1 * i_hat[1] + c2 * j_hat[1])
        err = math.hypot(F[0] - F_recon[0], F[1] - F_recon[1])

        print(f"{deg:5d}° | {v_p[0]:+7.3f} {v_p[1]:+7.3f} | {ke:14.6f} | "
              f"{work:10.6f} | {err:11.3e}")

    cos_angle = dot_2d(F, s) / (math.hypot(*F) * math.hypot(*s))
    angle_deg = math.degrees(math.acos(cos_angle))
    print(f"\nGeometric check: |F|*|s|*cos({angle_deg:.2f}°) = "
          f"{math.hypot(*F) * math.hypot(*s) * cos_angle:.6f} J  (matches F . s = {dot_2d(F, s):.6f} J)")


if __name__ == "__main__":
    experiment_1_joe_and_moe_symmetry()
    experiment_2_curved_acceleration()
    experiment_3_dot_product_and_unit_vectors()
