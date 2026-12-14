#!/usr/bin/env python3
"""Day 14 Lab: Work and Potential Energy (Conclusion)
Verifies the four core quantitative results of Vol. I, Chapter 14:
  1. Path-independent work for conservative forces vs. path-dependent friction
  2. Escape velocity vs. circular orbit speed (sqrt(2) speed, 2x kinetic energy)
  3. Diatomic potential well U(r), equilibrium minimum r = d, and dissociation
  4. Scalar potential gradient C = -grad(Psi), zero-work magnetic force, and capacitor voltage

Standard library only. Run:
  python3 day-14-vol1-ch14-work-and-potential-energy-conclusion.py
"""
import math


def demo_path_independence() -> None:
    print("=== 1. Line Integrals: Conservative Gravity vs. Sliding Friction ===")
    gm = 10.0
    p1 = (1.0, 0.0)
    p2 = (3.0, 2.0)

    def grav_force(x: float, y: float) -> tuple[float, float]:
        r2 = x * x + y * y
        r3 = r2 * math.sqrt(r2)
        return (-gm * x / r3, -gm * y / r3)

    def u_grav(x: float, y: float) -> float:
        return -gm / math.hypot(x, y)

    # Three distinct paths from p1=(1,0) to p2=(3,2), parameterized by t in [0,1]
    paths = {
        "Straight line": lambda t: (1.0 + 2.0 * t, 2.0 * t),
        "Parabolic arc": lambda t: (1.0 + 2.0 * t, 2.0 * t + 1.5 * math.sin(math.pi * t)),
        "Curved detour": lambda t: (1.0 + 2.0 * t + 0.8 * math.sin(2.0 * math.pi * t), 2.0 * t * t),
    }

    steps = 4000
    f_fric_mag = 1.5
    exact_w = u_grav(*p1) - u_grav(*p2)
    print(f"Exact U(1) - U(2) for gravity = {exact_w:+.6f} J")
    for name, fn in paths.items():
        w_grav = 0.0
        w_fric = 0.0
        arc_len = 0.0
        for i in range(steps):
            t0 = i / steps
            t1 = (i + 1) / steps
            tm = 0.5 * (t0 + t1)
            x0, y0 = fn(t0)
            x1, y1 = fn(t1)
            xm, ym = fn(tm)
            dx, dy = x1 - x0, y1 - y0
            ds = math.hypot(dx, dy)
            fx, fy = grav_force(xm, ym)
            w_grav += fx * dx + fy * dy
            w_fric += -f_fric_mag * ds
            arc_len += ds
        print(
            f"  {name:<15} | L={arc_len:.4f} m | W_grav={w_grav:+.6f} J "
            f"(err={abs(w_grav - exact_w):.1e}) | W_fric={w_fric:+.4f} J"
        )
    print()


def demo_escape_vs_orbit() -> None:
    print("=== 2. Escape Velocity vs. Low-Earth Circular Orbit ===")
    g = 9.80665
    a_earth = 6.371e6  # meters
    m_per_mile = 1609.344

    v_orb = math.sqrt(g * a_earth)
    v_esc = math.sqrt(2.0 * g * a_earth)
    print(f"Circular orbit (r=a): v_orb = {v_orb/1000:.3f} km/s ({v_orb/m_per_mile:.2f} mi/s)")
    print(f"Escape speed   (r=a): v_esc = {v_esc/1000:.3f} km/s ({v_esc/m_per_mile:.2f} mi/s)")
    print(f"Ratio v_esc / v_orb = {v_esc / v_orb:.6f} (sqrt(2) = {math.sqrt(2):.6f})")
    print(f"Kinetic energy ratio (v_esc/v_orb)^2 = {(v_esc / v_orb)**2:.6f}\n")

    # Dimensionless radial leapfrog (GM = 1, a = 1 => v_esc = sqrt(2))
    v_esc_dim = math.sqrt(2.0)
    for frac in (0.90, 1.00, 1.10):
        r = 1.0
        v = frac * v_esc_dim
        dt = 0.002
        e0 = 0.5 * v * v - 1.0 / r
        r_max = r
        for _ in range(30000):
            a_curr = -1.0 / (r * r)
            v_half = v + 0.5 * a_curr * dt
            r_new = r + v_half * dt
            if r_new < 1.0:
                r = 1.0
                break
            a_new = -1.0 / (r_new * r_new)
            v = v_half + 0.5 * a_new * dt
            r = r_new
            if r > r_max:
                r_max = r
        e_end = 0.5 * v * v - 1.0 / r
        outcome = "ESCAPES (E >= 0)" if e0 >= -1e-12 else f"BOUND (falls back, r_max={r_max:.2f}a)"
        print(f"  v0 = {frac:.2f} v_esc | E0 = {e0:+.4f} | E_end = {e_end:+.4f} | {outcome}")
    print()


def demo_molecular_potential() -> None:
    print("=== 3. Diatomic Potential Well U(r) & Dissociation ===")
    eps = 1.0
    sigma = 1.0

    def u_lj(r: float) -> float:
        sr6 = (sigma / r) ** 6
        return 4.0 * eps * (sr6 * sr6 - sr6)

    def f_lj_exact(r: float) -> float:
        # F = -dU/dr = 24*eps/r * [2*(sigma/r)^12 - (sigma/r)^6]
        sr6 = (sigma / r) ** 6
        return (24.0 * eps / r) * (2.0 * sr6 * sr6 - sr6)

    d_eq = (2.0 ** (1.0 / 6.0)) * sigma
    h = 1e-6
    f_num_eq = -(u_lj(d_eq + h) - u_lj(d_eq - h)) / (2.0 * h)
    print(f"Equilibrium separation d = {d_eq:.6f} sigma | U(d) = {u_lj(d_eq):+.6f} eps")
    print(f"Force at r = d: exact = {f_lj_exact(d_eq):+.2e}, finite-diff -dU/dr = {f_num_eq:+.2e}")
    print(f"Dissociation energy U(inf) - U(d) = {0.0 - u_lj(d_eq):.6f} eps")

    # Compare bound vibration (E = -0.6 eps) vs dissociation (E = +0.2 eps)
    for label, e_target in (("Cold bound molecule", -0.6), ("Hot dissociating pair", +0.2)):
        r = d_eq
        v = math.sqrt(2.0 * (e_target - u_lj(r)))
        dt = 0.002
        r_min, r_max = r, r
        for _ in range(5000):
            f0 = f_lj_exact(r)
            v_half = v + 0.5 * f0 * dt
            r = r + v_half * dt
            f1 = f_lj_exact(r)
            v = v_half + 0.5 * f1 * dt
            r_min = min(r_min, r)
            r_max = max(r_max, r)
        print(f"  {label:<22} | E={e_target:+.2f} | r in [{r_min:.3f}, {r_max:.3f}] | r_final={r:.3f}")
    print()


def demo_gradient_magnetic_capacitor() -> None:
    print("=== 4. Scalar Gradient C = -grad(Psi), Magnetic Zero-Work & Capacitor ===")
    # Two point masses generating scalar potential Psi(x, y)
    masses = [(1.5, -1.0, 0.0), (2.2, 1.4, 0.6)]

    def psi(x: float, y: float) -> float:
        return sum(-m / math.hypot(x - mx, y - my) for m, mx, my in masses)

    def field_exact(x: float, y: float) -> tuple[float, float]:
        cx = cy = 0.0
        for m, mx, my in masses:
            dx, dy = x - mx, y - my
            r3 = math.hypot(dx, dy) ** 3
            cx += -m * dx / r3
            cy += -m * dy / r3
        return (cx, cy)

    px, py = 0.25, 1.35
    h = 1e-6
    cx_num = -(psi(px + h, py) - psi(px - h, py)) / (2.0 * h)
    cy_num = -(psi(px, py + h) - psi(px, py - h)) / (2.0 * h)
    cx_ex, cy_ex = field_exact(px, py)
    print(f"At ({px}, {py}): Psi = {psi(px, py):.6f}")
    print(f"  -grad(Psi) = ({cx_num:+.8f}, {cy_num:+.8f})")
    print(f"  Exact C    = ({cx_ex:+.8f}, {cy_ex:+.8f}) | diff = {math.hypot(cx_num-cx_ex, cy_num-cy_ex):.2e}")

    # Charged particle in pure magnetic field B_z (Boris rotation => exact energy conservation)
    q_over_m = 1.0
    bz = 2.0
    vx, vy = 3.0, 0.0
    t0 = 0.5 * (vx * vx + vy * vy)
    dt = 0.01
    for _ in range(1000):
        # F = q(v x B) = (q*vy*bz, -q*vx*bz); exact rotation by omega*dt
        angle = -q_over_m * bz * dt
        c, s = math.cos(angle), math.sin(angle)
        vx, vy = vx * c - vy * s, vx * s + vy * c
    t_end = 0.5 * (vx * vx + vy * vy)
    f_dot_v = (q_over_m * vy * bz) * vx + (-q_over_m * vx * bz) * vy
    print(f"Magnetic deflection (1000 steps): T0={t0:.6f}, T_end={t_end:.6f}, F.v={f_dot_v:.2e} (zero work!)")

    # Parallel-plate capacitor voltage Delta_phi = sigma * d / eps0
    eps0 = 8.8541878128e-12
    sigma = 2.0e-6  # C/m^2
    d_plate = 0.005  # 5 mm
    e_field = sigma / eps0
    delta_phi = e_field * d_plate
    print(f"Parallel-plate capacitor: E = sigma/eps0 = {e_field:.3e} V/m, Delta_phi = {delta_phi:.2f} V")


if __name__ == "__main__":
    demo_path_independence()
    demo_escape_vs_orbit()
    demo_molecular_potential()
    demo_gradient_magnetic_capacitor()
