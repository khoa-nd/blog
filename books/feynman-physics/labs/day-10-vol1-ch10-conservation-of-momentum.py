#!/usr/bin/env python3
"""
Feynman Lectures on Physics — Vol. I, Ch. 10: Conservation of Momentum
Hands-On Python Simulation Lab (Standard Library Only)

Reproduces and verifies the four pillars of Feynman's Chapter 10:
  1. Air-Trough Collisions & Galilean Frame Boosts (Secs. 10-2 to 10-4):
     Putty (e=0) to Steel/Magnet (e=1), velocity exchange, 1:2 and 2:3 mass ratios.
  2. Rocket Recoil in Vacuum (Sec. 10-4):
     Discrete exhaust puffs vs. Tsiolkovsky limit — exact zero total momentum, no air needed.
  3. Why There Is No "Heat Momentum" (Sec. 10-5):
     Random thermal velocities sum to ~0 (vector cancellation), while sum(v^2) is huge (heat).
  4. Relativistic Momentum & Light Radiation Pressure (Sec. 10-5):
     p = m0*v / sqrt(1 - v^2/c^2) divergence and measurable photon momentum flux (P = I/c).
"""

import math
import random


def collide_1d(m1: float, v1: float, m2: float, v2: float, e: float) -> tuple[float, float]:
    """Exact 1D collision with coefficient of restitution e in [0, 1]."""
    p_tot = m1 * v1 + m2 * v2
    v1_f = (p_tot - m2 * e * (v1 - v2)) / (m1 + m2)
    v2_f = (p_tot + m1 * e * (v1 - v2)) / (m1 + m2)
    return v1_f, v2_f


def demo_air_trough_and_galilean_boosts() -> None:
    """Verify Feynman's Sec. 10-3 & 10-4 air-trough milestones and Galilean boost invariance."""
    print("=== 1. Air-Trough Collisions & Galilean Relativity (Secs. 10-3 & 10-4) ===")
    cases = [
        ("Symmetric putty (Fig 10-4a)", 1.0, 2.0, 1.0, -2.0, 0.0),
        ("Boosted by u=+2 (Fig 10-4b)", 1.0, 4.0, 1.0, 0.0, 0.0),
        ("m hits 2m putty (Fig 10-7)", 1.0, 3.0, 2.0, 0.0, 0.0),
        ("2m hits 3m putty (Fig 10-8)", 2.0, 5.0, 3.0, 0.0, 0.0),
        ("Equal elastic swap (Sec 10-4)", 1.0, 4.0, 1.0, 0.0, 1.0),
        ("Partial bounce (e = 0.5)", 1.0, 4.0, 2.0, -1.0, 0.5),
    ]
    print(f"  {'Scenario':<31} | {'v1_f':>6} | {'v2_f':>6} | {'dp':>9} | {'KE lost %':>9}")
    print("  " + "-" * 74)
    for label, m1, v1, m2, v2, e in cases:
        v1_f, v2_f = collide_1d(m1, v1, m2, v2, e)
        p_i = m1 * v1 + m2 * v2
        p_f = m1 * v1_f + m2 * v2_f
        ke_i = 0.5 * m1 * v1**2 + 0.5 * m2 * v2**2
        ke_f = 0.5 * m1 * v1_f**2 + 0.5 * m2 * v2_f**2
        ke_lost_pct = 100.0 * (ke_i - ke_f) / ke_i if ke_i > 0 else 0.0
        print(f"  {label:<31} | {v1_f:6.2f} | {v2_f:6.2f} | {p_f - p_i:+9.2e} | {ke_lost_pct:8.1f}%")

    # Verify Galilean invariance across an arbitrary car velocity u = -7.3 m/s
    u = -7.3
    m1, v1, m2, v2, e = 1.5, 4.0, 2.5, -1.0, 0.7
    v1_lab, v2_lab = collide_1d(m1, v1, m2, v2, e)
    v1_car, v2_car = collide_1d(m1, v1 - u, m2, v2 - u, e)
    err = max(abs((v1_car + u) - v1_lab), abs((v2_car + u) - v2_lab))
    print(f"\n  Galilean boost check (car at u = {u} m/s): max velocity discrepancy = {err:.2e} m/s")
    print("  -> Momentum conservation holds in every inertial frame; KE loss (heat) is frame-invariant!\n")


def demo_rocket_recoil_in_vacuum() -> None:
    """Simulate a rocket ejecting fuel puffs in vacuum — verifying exact p_total = 0."""
    print("=== 2. Rocket Recoil in Vacuum (Sec. 10-4) ===")
    m_dry = 100.0       # kg dry rocket body
    m_fuel = 200.0      # kg propellant (mass ratio M0/Mf = 3.0)
    v_exhaust = 3000.0  # m/s relative to rocket

    print(f"  Dry mass = {m_dry:.0f} kg, Fuel = {m_fuel:.0f} kg, Exhaust speed V = {v_exhaust:.0f} m/s")
    print(f"  {'Puffs N':>8} | {'Final v_rocket (m/s)':>20} | {'Total p (rocket+gas)':>21}")
    print("  " + "-" * 58)
    for n_puffs in [1, 5, 20, 200, 5000]:
        m_rocket = m_dry + m_fuel
        dm = m_fuel / n_puffs
        v_rocket = 0.0
        p_exhaust_total = 0.0
        for _ in range(n_puffs):
            # Eject dm backward at speed v_exhaust relative to the post-puff rocket:
            # (m_rocket - dm) * v_new + dm * (v_new - v_exhaust) = m_rocket * v_rocket
            # => v_new = v_rocket + (dm / m_rocket) * v_exhaust
            v_new = v_rocket + (dm / m_rocket) * v_exhaust
            v_puff_lab = v_new - v_exhaust
            p_exhaust_total += dm * v_puff_lab
            m_rocket -= dm
            v_rocket = v_new
        p_total = m_rocket * v_rocket + p_exhaust_total
        print(f"  {n_puffs:8d} | {v_rocket:20.3f} | {p_total:+21.3e}")

    v_tsiolkovsky = v_exhaust * math.log((m_dry + m_fuel) / m_dry)
    print(f"  Continuous limit V * ln(M0/Mf) = {v_tsiolkovsky:.3f} m/s (zero air needed!)\n")


def demo_no_heat_momentum() -> None:
    """Show why random thermal velocities hide huge energy (sum v^2) but zero momentum (sum v)."""
    print("=== 3. Why There Is No 'Heat Momentum' (Sec. 10-5) ===")
    rng = random.Random(42)
    n_atoms = 10_000
    v_rms_target = 500.0  # ~m/s (typical air molecule speed)

    # Generate isotropic 1D thermal velocities and remove tiny sample mean for a stationary box
    vels = [rng.gauss(0.0, v_rms_target) for _ in range(n_atoms)]
    mean_v = sum(vels) / n_atoms
    vels_stationary = [v - mean_v for v in vels]

    for label, drift in [("Stationary hot gas (V_drift = 0 m/s)", 0.0),
                         ("Drifting gas (V_drift = +10 m/s)", 10.0)]:
        vs = [v + drift for v in vels_stationary]
        sum_v = sum(vs)
        sum_v2 = sum(v * v for v in vs)
        bulk_ke = 0.5 * n_atoms * drift**2
        total_ke = 0.5 * sum_v2
        thermal_ke = total_ke - bulk_ke
        print(f"  {label}:")
        print(f"    Net momentum / m = sum(v_i) = {sum_v:+12.2f} m/s  (mean v = {sum_v/n_atoms:+.2f} m/s)")
        print(f"    Total KE / m     = {total_ke:14.1f}  (bulk: {bulk_ke:10.1f}, hidden heat: {thermal_ke:12.1f})")
    print("  -> Random signs cancel in sum(v_i), so heat carries NO hidden momentum; v_i^2 >= 0 never cancels!\n")


def demo_relativistic_and_light_pressure() -> None:
    """Compare classical vs. relativistic momentum and compute sunlight radiation pressure."""
    print("=== 4. Relativistic Momentum & Light Pressure (Sec. 10-5) ===")
    print(f"  {'v / c':>7} | {'gamma = 1/sqrt(1-b^2)':>21} | {'p_rel / p_classical':>19}")
    print("  " + "-" * 54)
    for beta in [0.001, 0.1, 0.5, 0.8, 0.9, 0.99, 0.999]:
        gamma = 1.0 / math.sqrt(1.0 - beta * beta)
        print(f"  {beta:7.3f} | {gamma:21.4f} | {gamma:19.4f}")

    c = 299_792_458.0       # m/s
    solar_flux = 1361.0     # W/m^2 at Earth orbit (1 AU)
    p_absorb = solar_flux / c
    p_reflect = 2.0 * solar_flux / c
    sail_area = 1000.0      # m^2 (~32m x 32m solar sail)
    print(f"\n  Sunlight momentum flux at 1 AU (I = {solar_flux:.0f} W/m^2):")
    print(f"    Absorbing surface pressure (I/c):   {p_absorb * 1e6:.3f} uPa")
    print(f"    Reflecting mirror pressure (2I/c):  {p_reflect * 1e6:.3f} uPa")
    print(f"    Net thrust on a {sail_area:.0f} m^2 mirror sail: {p_reflect * sail_area * 1e3:.3f} mN (pure EM field momentum!)")


if __name__ == "__main__":
    demo_air_trough_and_galilean_boosts()
    demo_rocket_recoil_in_vacuum()
    demo_no_heat_momentum()
    demo_relativistic_and_light_pressure()
