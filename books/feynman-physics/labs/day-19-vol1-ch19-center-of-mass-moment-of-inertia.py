#!/usr/bin/env python3
"""
Day 19 Lab — Center of Mass, Moment of Inertia, Rotational KE & Coriolis Force
Volume I, Chapter 19: Center of Mass; Moment of Inertia

Standard-library Python simulation verifying:
  1. Theorem of Pappus centroids (right triangle, semicircular disc, semicircular wire)
  2. Parallel-Axis & Perpendicular-Axis Theorems via discrete mass summation
  3. Spinning turntable: radial work against centrifugal force == delta K_rot
  4. Carousel Coriolis test: inertial frame (Joe) vs rotating frame (Moe)
"""
from __future__ import annotations

import math


def verify_pappus_centroids() -> None:
    print("=== 1. Theorem of Pappus vs. Numerical Integration ===")
    # Right triangle: base D = 6.0, height H = 3.0
    D, H = 6.0, 3.0
    n = 20000
    dx = D / n
    area_tri = 0.0
    x_moment = 0.0
    for i in range(n):
        x = (i + 0.5) * dx
        h_x = H * (1.0 - x / D)
        dA = h_x * dx
        area_tri += dA
        x_moment += x * dA
    x_cm_num = x_moment / area_tri
    # Pappus: Volume of cone = (1/3) pi D^2 H = (2 pi x_cm) * (D H / 2)
    vol_cone = (math.pi * D**2 * H) / 3.0
    x_cm_pappus = vol_cone / (2.0 * math.pi * (0.5 * D * H))
    print(f"  Right triangle (D={D}, H={H}):")
    print(f"    Numerical x_CM = {x_cm_num:.6f} | Pappus (D/3) = {x_cm_pappus:.6f} | err = {abs(x_cm_num - x_cm_pappus):.2e}")

    # Semicircular disc of radius R = 2.0
    R = 2.0
    dx = R / n
    area_semi = 0.0
    x_moment = 0.0
    for i in range(n):
        x = (i + 0.5) * dx
        chord = 2.0 * math.sqrt(max(0.0, R**2 - x**2))
        dA = chord * dx
        area_semi += dA
        x_moment += x * dA
    x_semi_num = x_moment / area_semi
    # Pappus: Sphere volume = (4/3) pi R^3 = (2 pi x_cm) * (pi R^2 / 2)
    x_semi_pappus = (4.0 * R) / (3.0 * math.pi)
    print(f"  Semicircular disc (R={R}):")
    print(f"    Numerical x_CM = {x_semi_num:.6f} | Pappus (4R/3pi) = {x_semi_pappus:.6f} | err = {abs(x_semi_num - x_semi_pappus):.2e}")

    # Semicircular wire of radius R = 2.0
    dtheta = math.pi / n
    x_wire_num = sum(R * math.sin((i + 0.5) * dtheta) for i in range(n)) / n
    # Pappus: Sphere surface = 4 pi R^2 = (2 pi x_cm) * (pi R)
    x_wire_pappus = (2.0 * R) / math.pi
    print(f"  Semicircular wire (R={R}):")
    print(f"    Numerical x_CM = {x_wire_num:.6f} | Pappus (2R/pi)  = {x_wire_pappus:.6f} | err = {abs(x_wire_num - x_wire_pappus):.2e}")
    print()


def verify_inertia_theorems() -> None:
    print("=== 2. Parallel-Axis & Perpendicular-Axis Theorems ===")
    # Uniform rod of mass M = 3.0, length L = 2.0
    M, L = 3.0, 2.0
    n = 10000
    dm = M / n
    xs = [(-L / 2.0) + (i + 0.5) * (L / n) for i in range(n)]
    I_cm = sum(dm * x**2 for x in xs)
    d_shift = L / 2.0  # shift axis to one end
    I_end_direct = sum(dm * (x + d_shift) ** 2 for x in xs)
    I_end_parallel = I_cm + M * d_shift**2
    print(f"  Rod (M={M}, L={L}):")
    print(f"    I_cm (ML^2/12 = {M*L**2/12:.6f}) -> numeric = {I_cm:.6f}")
    print(f"    I_end direct   = {I_end_direct:.6f} | Parallel-axis = {I_end_parallel:.6f} | err = {abs(I_end_direct - I_end_parallel):.2e}")

    # Uniform rectangular plate: M = 4.0, width a = 1.2, length b = 2.0
    Mp, a, b = 4.0, 1.2, 2.0
    nx, ny = 200, 200
    dm_p = Mp / (nx * ny)
    Ix = Iy = Iz = 0.0
    for i in range(nx):
        x = -a / 2.0 + (i + 0.5) * (a / nx)
        for j in range(ny):
            y = -b / 2.0 + (j + 0.5) * (b / ny)
            Ix += dm_p * y**2
            Iy += dm_p * x**2
            Iz += dm_p * (x**2 + y**2)
    I_formula = Mp * (a**2 + b**2) / 12.0
    print(f"  Rectangular plate (M={Mp}, a={a}, b={b}):")
    print(f"    I_x = {Ix:.6f}, I_y = {Iy:.6f}, I_x + I_y = {Ix + Iy:.6f}")
    print(f"    I_z direct = {Iz:.6f} | Exact M(a^2+b^2)/12 = {I_formula:.6f} | err = {abs(Iz - I_formula):.2e}")
    print()


def verify_turntable_work_vs_ke() -> None:
    print("=== 3. Turntable Skater: Work Against Centrifugal Force == Delta K_rot ===")
    I_body = 1.5     # kg*m^2 (torso + stool)
    m_hand = 2.0     # kg in EACH hand (two weights total)
    r1 = 0.80        # initial arm radius (m)
    r2 = 0.20        # final arm radius (m)
    omega1 = 2.5     # initial angular speed (rad/s)

    I1 = I_body + 2.0 * m_hand * r1**2
    I2 = I_body + 2.0 * m_hand * r2**2
    L = I1 * omega1
    omega2 = L / I2

    K1 = 0.5 * I1 * omega1**2
    K2 = 0.5 * I2 * omega2**2
    delta_K = K2 - K1

    # Numerically integrate radial work W = integral_{r2}^{r1} (2 * m_hand * r * omega(r)^2) dr
    steps = 100000
    dr = (r1 - r2) / steps
    work = 0.0
    for k in range(steps):
        r = r2 + (k + 0.5) * dr
        I_r = I_body + 2.0 * m_hand * r**2
        omega_r = L / I_r
        f_centrifugal_total = 2.0 * m_hand * r * omega_r**2
        work += f_centrifugal_total * dr

    print(f"  I1 = {I1:.3f} kg*m^2, omega1 = {omega1:.3f} rad/s -> K1 = {K1:.4f} J")
    print(f"  I2 = {I2:.3f} kg*m^2, omega2 = {omega2:.3f} rad/s -> K2 = {K2:.4f} J  (L = {L:.3f} const)")
    print(f"  Delta K_rot = {delta_K:.6f} J | Work pulled against centrifugal = {work:.6f} J | err = {abs(delta_K - work):.2e}")
    print()


def verify_coriolis_carousel() -> None:
    print("=== 4. Carousel Coriolis Check: Inertial (Joe) vs. Rotating (Moe) ===")
    # A frictionless puck is launched from the center of a carousel rotating at omega
    # with initial velocity v0 along x in the inertial frame.
    omega = 1.2   # rad/s (counter-clockwise)
    v0 = 1.5      # m/s
    T = 2.0       # total time (s)
    dt = 0.0005
    steps = int(T / dt)

    # Moe's rotating frame integration using velocity-Verlet / RK4 with pseudo-forces:
    #   a_rot = -2 (omega x v_rot) + omega^2 r_rot
    # In 2D (omega along +z):
    #   -2 (omega x v) = (+2 omega vy, -2 omega vx)
    #   centrifugal    = (+omega^2 x, +omega^2 y)
    def deriv(state: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        x, y, vx, vy = state
        ax = 2.0 * omega * vy + (omega**2) * x
        ay = -2.0 * omega * vx + (omega**2) * y
        return (vx, vy, ax, ay)

    # At t=0, puck starts at origin (0,0) with v_inertial = (v0, 0). Since r=0, v_rot(0) = (v0, 0).
    state = (0.0, 0.0, v0, 0.0)
    max_err = 0.0
    for step in range(1, steps + 1):
        # RK4 step
        k1 = deriv(state)
        s2 = tuple(state[i] + 0.5 * dt * k1[i] for i in range(4))
        k2 = deriv(s2)
        s3 = tuple(state[i] + 0.5 * dt * k2[i] for i in range(4))
        k3 = deriv(s3)
        s4 = tuple(state[i] + dt * k3[i] for i in range(4))
        k4 = deriv(s4)
        state = tuple(state[i] + (dt / 6.0) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) for i in range(4))

        t = step * dt
        # Exact inertial position (straight line!): (v0 * t, 0)
        # Rotate inertial coordinates by -omega*t into Moe's frame:
        x_exact = v0 * t * math.cos(omega * t)
        y_exact = -v0 * t * math.sin(omega * t)
        err = math.hypot(state[0] - x_exact, state[1] - y_exact)
        if err > max_err:
            max_err = err
        if step in (steps // 4, steps // 2, steps):
            print(
                f"  t={t:4.2f}s | Moe RK4=({state[0]:+.4f}, {state[1]:+.4f}) "
                f"| Joe rotated=({x_exact:+.4f}, {y_exact:+.4f}) | diff={err:.2e} m"
            )
    print(f"  Max inertial vs. rotating-frame discrepancy over {T:.1f}s: {max_err:.2e} m")


if __name__ == "__main__":
    verify_pappus_centroids()
    verify_inertia_theorems()
    verify_turntable_work_vs_ke()
    verify_coriolis_carousel()
