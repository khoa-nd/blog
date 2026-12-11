#!/usr/bin/env python3
"""Day 12 Simulation Lab — Characteristics of Force (Vol. I, Chapter 12).

Standard-library numerical verification of four core force mechanisms:
  1. Dry friction on an inclined plane (mu = tan theta, weight cancellation)
     and viscous (-b*v) vs. turbulent (-c*v^2) drag terminal velocities.
  2. Interatomic force with 1/r^7 nonpolar attraction & steep repulsion,
     exact equilibrium spacing d, and Hooke's law tangent accuracy.
  3. Electron-beam tube under Lorentz force F = q(E + v x B): electric plate
     deflection, horseshoe-magnet perpendicular deflection, and E/B balance.
  4. Accelerating/decelerating water jar pseudo-force tilt (tan alpha = a/g)
     and nuclear short-range Yukawa decay (1/r^2) * exp(-r/r0) vs. 1/r^2.
"""

from __future__ import annotations

import math


def demo_friction_and_drag() -> None:
    print("=== 1. Dry Friction (mu = tan theta) & Viscous vs. Turbulent Drag ===")
    mu_true = 0.32
    g = 9.81
    theta_crit_deg = math.degrees(math.atan(mu_true))
    print(f"Critical slip angle for mu = {mu_true:.2f}: theta_c = {theta_crit_deg:.2f} deg")
    for mass_kg in (0.5, 2.5, 10.0):
        weight = mass_kg * g
        theta = math.radians(theta_crit_deg)
        f_down = weight * math.sin(theta)
        normal = weight * math.cos(theta)
        mu_measured = f_down / normal
        print(
            f"  mass={mass_kg:4.1f} kg | W*sin(theta)={f_down:6.2f} N | "
            f"N={normal:6.2f} N | implied mu={mu_measured:.4f}"
        )

    # Terminal speed scaling: doubling mass doubles v_t in viscous drag (F=bv),
    # but increases v_t by only sqrt(2) in turbulent drag (F=cv^2).
    b, c = 2.0, 0.25
    print("\nTerminal speed scaling when mass doubles (1 kg -> 2 kg -> 4 kg):")
    for m in (1.0, 2.0, 4.0):
        v_viscous = (m * g) / b
        v_turbulent = math.sqrt((m * g) / c)
        print(f"  m={m:3.1f} kg | viscous v_t={v_viscous:6.2f} m/s | turbulent v_t={v_turbulent:5.2f} m/s")


def atomic_force(r: float, a_rep: float = 1.0, b_att: float = 1.0) -> float:
    """Interatomic force: positive = repulsive, negative = attractive (~ -1/r^7)."""
    return a_rep / (r ** 13) - b_att / (r ** 7)


def demo_molecular_hooke() -> None:
    print("\n=== 2. Molecular Force (1/r^7 Attraction) & Hooke's Law Linearization ===")
    # F(r) = 1/r^13 - 1/r^7 vanishes at r = d = 1.0 (in units of equilibrium spacing d).
    d = 1.0
    # Slope at r = d: dF/dr = -13/r^14 + 7/r^8 = -6 at r = 1 -> k_eff = 6.0
    k_eff = 6.0
    # Maximum attractive force occurs where dF/dr = 0 -> 13/r^14 = 7/r^8 -> r_break = (13/7)^(1/6)
    r_break = (13.0 / 7.0) ** (1.0 / 6.0)
    f_break = atomic_force(r_break)
    print(f"Equilibrium spacing d = {d:.3f} | Effective Hooke stiffness k = {k_eff:.2f}")
    print(f"Peak bond tension at r_break = {r_break:.4f} d (F_min = {f_break:.4f}, beyond this bond yields)")
    print("  delta/d |  F_exact  | F_Hooke=-k*dx | rel_err")
    for dx in (-0.05, -0.02, -0.01, 0.01, 0.02, 0.05, 0.12):
        r = d + dx
        f_exact = atomic_force(r)
        f_hooke = -k_eff * dx
        rel_err = abs(f_exact - f_hooke) / abs(f_exact) * 100.0
        print(f"  {dx:+7.3f} | {f_exact:+9.5f} | {f_hooke:+13.5f} | {rel_err:6.2f}%")


def simulate_electron_beam(ez: float, by: float, vx0: float = 2.0e7) -> tuple[float, float]:
    """Simulate an electron (q = -e) traversing parallel plates & magnet region (L = 0.10 m)
    then drifting to a fluorescent screen (L_drift = 0.20 m). Returns (z_screen_mm, vz_exit)."""
    q = -1.602176634e-19
    m = 9.1093837015e-31
    l_field = 0.10
    l_drift = 0.20
    dt = 1.0e-11

    x, y, z = 0.0, 0.0, 0.0
    vx, vy, vz = vx0, 0.0, 0.0

    # RK4 integration inside the field region 0 <= x <= l_field
    def accel(v_vec: tuple[float, float, float]) -> tuple[float, float, float]:
        vx_c, vy_c, vz_c = v_vec
        # E = (0, 0, ez), B = (0, by, 0)
        # v x B = (-vz*by, 0, vx*by)
        ax = (q / m) * (-vz_c * by)
        ay = 0.0
        az = (q / m) * (ez + vx_c * by)
        return (ax, ay, az)

    steps = 0
    while x < l_field and steps < 20000:
        a1 = accel((vx, vy, vz))
        v2 = (vx + 0.5 * dt * a1[0], vy + 0.5 * dt * a1[1], vz + 0.5 * dt * a1[2])
        a2 = accel(v2)
        v3 = (vx + 0.5 * dt * a2[0], vy + 0.5 * dt * a2[1], vz + 0.5 * dt * a2[2])
        a3 = accel(v3)
        v4 = (vx + dt * a3[0], vy + dt * a3[1], vz + dt * a3[2])
        a4 = accel(v4)

        x += (dt / 6.0) * (vx + 2 * v2[0] + 2 * v3[0] + v4[0])
        z += (dt / 6.0) * (vz + 2 * v2[2] + 2 * v3[2] + v4[2])
        vx += (dt / 6.0) * (a1[0] + 2 * a2[0] + 2 * a3[0] + a4[0])
        vz += (dt / 6.0) * (a1[2] + 2 * a2[2] + 2 * a3[2] + a4[2])
        steps += 1

    # Free drift to fluorescent screen
    t_drift = l_drift / vx
    z_screen = z + vz * t_drift
    return (z_screen * 1000.0, vz)


def demo_lorentz_tube() -> None:
    print("\n=== 3. Electron-Beam Tube: Electric vs. Horseshoe-Magnet Deflection ===")
    vx0 = 2.0e7  # 20,000 km/s
    cases = [
        ("Lower plate negative (E_z = -4000 V/m, B_y = 0)", -4000.0, 0.0),
        ("Upper plate negative (E_z = +4000 V/m, B_y = 0)", +4000.0, 0.0),
        ("Horseshoe magnet (+B_y = +2.0e-4 T, E_z = 0)", 0.0, +2.0e-4),
        ("Magnet rotated 180 deg (-B_y = -2.0e-4 T, E_z = 0)", 0.0, -2.0e-4),
        ("Wien velocity balance (E_z = -4000 V/m, B_y = +2.0e-4 T)", -4000.0, +2.0e-4),
    ]
    for label, ez, by in cases:
        z_mm, vz = simulate_electron_beam(ez, by, vx0)
        direction = "UP" if z_mm > 0.05 else ("DOWN" if z_mm < -0.05 else "STRAIGHT")
        print(f"  {label:56s} -> z = {z_mm:+7.2f} mm ({direction})")


def demo_pseudo_and_nuclear() -> None:
    print("\n=== 4. Pseudo Forces (Water Jar) & Nuclear Short-Range Cutoff ===")
    g = 9.81
    for phase, accel_x in (
        ("Forward push (a = +3.5 m/s^2)", +3.5),
        ("Coasting constant v (a = 0.0 m/s^2)", 0.0),
        ("Friction slowdown (a = -2.9 m/s^2)", -2.9),
    ):
        tilt_deg = math.degrees(math.atan2(accel_x, g))
        side = "rear higher" if tilt_deg > 0 else ("front higher" if tilt_deg < 0 else "flat")
        print(f"  {phase:36s} -> surface tilt = {tilt_deg:+6.2f} deg ({side})")

    print("\nYukawa nuclear cutoff (1/r^2)*exp(-r/r0) vs. Coulomb 1/r^2 (r in units of r0 ~ 10^-13 cm):")
    print("  r/r0 | Coulomb (1/r^2) | Nuclear (1/r^2)e^(-r/r0) | Ratio Nuc/Coul")
    for r_over_r0 in (0.5, 1.0, 2.0, 4.0, 6.0, 10.0):
        coul = 1.0 / (r_over_r0 ** 2)
        yukawa = coul * math.exp(-r_over_r0)
        ratio = yukawa / coul
        print(f"  {r_over_r0:4.1f} | {coul:15.5f} | {yukawa:24.8f} | {ratio:12.6e}")


if __name__ == "__main__":
    demo_friction_and_drag()
    demo_molecular_hooke()
    demo_lorentz_tube()
    demo_pseudo_and_nuclear()
