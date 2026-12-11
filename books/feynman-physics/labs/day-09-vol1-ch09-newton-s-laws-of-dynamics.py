#!/usr/bin/env python3
"""
Feynman Lectures on Physics — Vol. I, Ch. 9: Newton's Laws of Dynamics
Hands-On Python Simulation Lab (Standard Library Only)

Reproduces Feynman's exact Chapter 9 numerical mechanics calculations:
  1. Table 9-1 (Spring a = -x): Naive Euler vs. Feynman's Half-Step Leapfrog vs. exact cos(t)
  2. O(eps^2) Convergence Check: Shrinking eps by 10x cuts Leapfrog error by ~100x
  3. Table 9-2 (Planetary Orbit): 2D inverse-square Leapfrog (x0=0.5, vy0=1.63, GM=1) + Kepler check
  4. Eq. (9.18)-(9.19) N-Body Perturbation: 3-body Sun-Jupiter-Outer Planet leapfrog demo
"""

import math


def spring_leapfrog_vs_euler(eps: float = 0.1, steps: int = 16) -> None:
    """Reproduce Feynman's Table 9-1 (x0=1, v0=0, a=-x) and compare with naive Euler & cos(t)."""
    print(f"=== 1. Table 9-1: Mass on a Spring (a = -x, eps = {eps:.3f} s) ===")
    print(f"  {'t':>4} | {'Euler x':>9} | {'Leapfrog x':>10} | {'Exact cos(t)':>12} | {'Leap err':>10} | {'v(t+eps/2)':>10}")
    print("  " + "-" * 70)

    # Naive Euler state
    xe, ve = 1.0, 0.0
    # Feynman Half-Step Leapfrog state (Eq. 9.16)
    xl = 1.0
    al = -xl
    vl_half = 0.0 + 0.5 * eps * al  # Bootstrap v(eps/2) = v(0) + (eps/2)*a(0)

    for k in range(steps + 1):
        t = k * eps
        exact = math.cos(t)
        err_l = xl - exact
        v_disp = vl_half if k < steps else float("nan")
        v_str = f"{v_disp:10.4f}" if not math.isnan(v_disp) else f"{'—':>10}"
        print(f"  {t:4.1f} | {xe:9.4f} | {xl:10.4f} | {exact:12.4f} | {err_l:+10.4e} | {v_str}")

        # Advance Naive Euler (uses stale velocity & stale acceleration)
        ae = -xe
        xe = xe + eps * ve
        ve = ve + eps * ae

        # Advance Velocity-Verlet Leapfrog (Eq. 9.16)
        xl = xl + eps * vl_half
        al = -xl
        vl_half = vl_half + eps * al

    print("  Note: At t = 1.6 s, Leapfrog hits -0.0299 (Feynman Table 9-1: -0.030, cos(1.6) = -0.0292).\n")


def convergence_order_demo(t_end: float = 1.5) -> None:
    """Verify Feynman's Section 9-7 remark: Leapfrog error scales as O(eps^2), Euler as O(eps)."""
    exact = math.cos(t_end)
    print(f"=== 2. Error Scaling at t = {t_end:.1f} s (exact cos({t_end:.1f}) = {exact:.8f}) ===")
    print(f"  {'eps (s)':>10} | {'Euler |err|':>13} | {'Leapfrog |err|':>15} | {'Leap ratio (expect ~100x)':>26}")
    print("  " + "-" * 74)
    prev_leap_err = None
    for n in (15, 150, 1500):
        eps = t_end / n
        # Naive Euler
        xe, ve = 1.0, 0.0
        for _ in range(n):
            xe, ve = xe + eps * ve, ve - eps * xe
        err_e = abs(xe - exact)

        # Leapfrog
        xl = 1.0
        vl = -0.5 * eps * xl
        for _ in range(n):
            xl += eps * vl
            vl -= eps * xl
        err_l = abs(xl - exact)
        ratio = f"{prev_leap_err / err_l:8.2f}x" if prev_leap_err is not None else "—"
        prev_leap_err = err_l
        print(f"  {eps:10.6f} | {err_e:13.6e} | {err_l:15.6e} | {ratio:>26}")
    print("  Shrinking eps by 10x drops Leapfrog error by 100x (O(eps^2)) vs. only 10x for Euler!\n")


def planetary_orbit_table_9_2(eps: float = 0.1, steps: int = 22) -> None:
    """Reproduce Feynman's Table 9-2 & Fig. 9-6: 2D planet around fixed Sun (GM = 1)."""
    print("=== 3. Table 9-2: Planetary Orbit (GM=1, x0=0.500, y0=0, vy0=1.630, eps=0.1) ===")
    x, y = 0.500, 0.000
    r = math.hypot(x, y)
    ax, ay = -x / (r ** 3), -y / (r ** 3)
    vx_half = 0.0 + 0.5 * eps * ax
    vy_half = 1.630 + 0.5 * eps * ay

    print(f"  {'t':>4} | {'x':>7} | {'y':>7} | {'r':>6} | {'1/r^3':>6} | {'ax':>7} | {'ay':>7} | {'L=x*vy-y*vx':>11}")
    print("  " + "-" * 74)

    prev_y = y
    prev_x = x
    prev_t = 0.0
    cross_t = None
    cross_x = None

    for k in range(steps + 1):
        t = k * eps
        r = math.hypot(x, y)
        inv_r3 = 1.0 / (r ** 3)
        ax, ay = -x * inv_r3, -y * inv_r3
        # Synchronized velocity at integer t for diagnostics (angular momentum L)
        vx_sync = vx_half - 0.5 * eps * ax
        vy_sync = vy_half - 0.5 * eps * ay
        ang_mom = x * vy_sync - y * vx_sync

        if k in (0, 1, 2, 4, 6, 8, 10, 14, 18, 20, 21, 22):
            print(f"  {t:4.1f} | {x:7.3f} | {y:7.3f} | {r:6.3f} | {inv_r3:6.3f} | {ax:+7.3f} | {ay:+7.3f} | {ang_mom:11.5f}")

        if k > 0 and prev_y > 0.0 and y <= 0.0 and cross_t is None:
            frac = prev_y / (prev_y - y)
            cross_t = prev_t + frac * eps
            cross_x = prev_x + frac * (x - prev_x)

        prev_t, prev_x, prev_y = t, x, y
        # Leapfrog step
        x += eps * vx_half
        y += eps * vy_half
        r_new = math.hypot(x, y)
        vx_half += eps * (-x / (r_new ** 3))
        vy_half += eps * (-y / (r_new ** 3))

    assert cross_t is not None and cross_x is not None
    semimajor = (abs(cross_x) + 0.500) / 2.0
    kepler_half_period = math.pi * (semimajor ** 1.5)
    print(f"\n  Crossed x-axis at t = {cross_t:.3f} (Feynman: 2.101), x = {cross_x:.3f} (Feynman: -1.022)")
    print(f"  Semimajor axis a = ({abs(cross_x):.3f} + 0.500)/2 = {semimajor:.3f}")
    print(f"  Kepler's 3rd Law half-period pi*a^(3/2) = {kepler_half_period:.3f} (within ~1% of {cross_t:.3f}!)")
    print("  Notice L = x*vy - y*vx stays ~0.815 throughout -> Kepler's Equal-Areas Law emerges automatically!\n")


def n_body_perturbation_demo() -> None:
    """Eq. (9.18)-(9.19): Measure Jupiter's gravitational perturbation on an outer planet (Uranus-like)."""
    print("=== 4. Eq. (9.18)-(9.19) N-Body Perturbation: Sun + Jupiter + Outer Planet ===")

    def simulate(m_jupiter: float, steps: int = 4000, eps: float = 0.005):
        # Units: G = 1, M_sun = 1. Circular orbits at r_J = 1.0, r_U = 2.0
        masses = [1.0, m_jupiter, 1e-5]
        pos = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]]
        vel = [[0.0, 0.0], [0.0, 1.0], [0.0, 1.0 / math.sqrt(2.0)]]
        # Remove center-of-mass drift
        tot_m = sum(masses)
        v_cm_y = sum(m * v[1] for m, v in zip(masses, vel)) / tot_m
        for v in vel:
            v[1] -= v_cm_y

        def accels(p):
            a = [[0.0, 0.0] for _ in range(3)]
            for i in range(3):
                for j in range(3):
                    if i == j:
                        continue
                    dx = p[i][0] - p[j][0]
                    dy = p[i][1] - p[j][1]
                    r3 = (dx * dx + dy * dy) ** 1.5
                    a[i][0] -= masses[j] * dx / r3
                    a[i][1] -= masses[j] * dy / r3
            return a

        # Bootstrap half-step velocities
        a0 = accels(pos)
        vh = [[vel[i][0] + 0.5 * eps * a0[i][0], vel[i][1] + 0.5 * eps * a0[i][1]] for i in range(3)]
        for _ in range(steps):
            for i in range(3):
                pos[i][0] += eps * vh[i][0]
                pos[i][1] += eps * vh[i][1]
            an = accels(pos)
            for i in range(3):
                vh[i][0] += eps * an[i][0]
                vh[i][1] += eps * an[i][1]
        # Return outer planet position relative to Sun
        return pos[2][0] - pos[0][0], pos[2][1] - pos[0][1]

    u_clean = simulate(m_jupiter=0.0)
    u_jup = simulate(m_jupiter=0.001)  # Real Jupiter/Sun mass ratio ≈ 0.000955
    shift = math.hypot(u_jup[0] - u_clean[0], u_jup[1] - u_clean[1])
    print(f"  After t = 20.0 (~1.1 outer orbits):")
    print(f"    Without Jupiter (m_J = 0.000): outer planet at ({u_clean[0]:+.5f}, {u_clean[1]:+.5f})")
    print(f"    With Jupiter    (m_J = 0.001): outer planet at ({u_jup[0]:+.5f}, {u_jup[1]:+.5f})")
    print(f"    Observable orbital perturbation |Delta r| = {shift:.5f} AU (how Neptune was discovered!)")


if __name__ == "__main__":
    spring_leapfrog_vs_euler()
    convergence_order_demo()
    planetary_orbit_table_9_2()
    n_body_perturbation_demo()
