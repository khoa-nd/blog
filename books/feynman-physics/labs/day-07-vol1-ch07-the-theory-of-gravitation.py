#!/usr/bin/env python3
"""
Day 07 Hands-On Physics Lab: The Theory of Gravitation
Companion to The Feynman Lectures on Physics, Vol. I, Ch. 7.

Three standard-library experiments verifying Feynman's core gravitational arguments:
  1. Newton's Falling Moon & Gagarin's 5 mi/s Bullet (§7-4):
     Compares the 1-second fall of an apple on Earth (~16 ft) with the Moon's
     1-second fall from its tangent (~1/20 inch), verifying the 60^2 = 3600x
     inverse-square law and computing Gagarin's orbital speed x = sqrt(2*R*S).
  2. Velocity-Verlet Kepler Orbit & Equal Areas / T^2 ~ a^3 (§7-2 & §7-4):
     Integrates a radial 1/r^2 orbit (e = 0.6) with a symplectic integrator,
     measuring swept area per equal time window at perihelion vs. aphelion
     (Kepler's 2nd Law) and verifying Kepler's 3rd Law across solar planets.
  3. Dual Tidal Bulges, Cavendish "Weighing the Earth" & 4.17e42 Ratio (§7-4, §7-6, §7-7):
     Computes differential lunar acceleration on the near vs. far sides of Earth
     (proving why tides bulge outward on BOTH sides every 12 h), weighs the Earth
     from Cavendish's G, and verifies the electron F_elec / F_grav = 4.17e42 ratio.
"""

import math


def experiment_1_falling_moon_and_gagarin() -> None:
    print("=" * 76)
    print("EXPERIMENT 1: Newton's Falling Moon & Gagarin's 5 mi/s Bullet (§7-4)")
    print("=" * 76)

    # Physical constants (US & SI)
    ft_per_mile = 5280.0
    in_per_ft = 12.0
    g_ft = 32.174  # ft/s^2
    s_earth_ft = 0.5 * g_ft * (1.0 ** 2)  # ~16.09 ft in 1 second

    r_earth_mi = 3959.0
    r_moon_mi = 238855.0
    ratio_r = r_moon_mi / r_earth_mi  # ~60.33

    # Moon sidereal orbital period (27.3217 days); Feynman uses ~29 days for rough estimate
    t_sidereal_s = 27.3217 * 86400.0
    v_moon_mi_s = 2.0 * math.pi * r_moon_mi / t_sidereal_s
    # Exact geometric drop below tangent in 1 second: s = R - sqrt(R^2 - (v*1)^2) ≈ v^2 / (2R)
    s_moon_mi = (v_moon_mi_s ** 2) / (2.0 * r_moon_mi)
    s_moon_in = s_moon_mi * ft_per_mile * in_per_ft

    # Inverse-square prediction from Earth's surface fall
    s_pred_in = (s_earth_ft * in_per_ft) / (ratio_r ** 2)

    print(f"Earth surface 1-s fall S_earth     : {s_earth_ft:6.2f} ft  ({s_earth_ft * in_per_ft:.1f} in)")
    print(f"Distance ratio R_moon / R_earth    : {ratio_r:6.2f}  ->  (R_m/R_e)^2 = {ratio_r**2:,.1f}")
    print(f"Observed Moon 1-s fall from tangent: {s_moon_in:6.4f} in  (~1/{1/s_moon_in:.1f} inch)")
    print(f"1/r^2 prediction (S_earth / 60.3^2): {s_pred_in:6.4f} in  (~1/{1/s_pred_in:.1f} inch)")
    print(f"Agreement ratio (Obs / Pred)       : {s_moon_in / s_pred_in:6.4f}")
    print()

    # Feynman's Fig. 7-4 chord theorem: x = sqrt(2 * R * S)
    x_feynman_mi_s = math.sqrt((16.0 / ft_per_mile) * 8000.0)
    v_circ_exact_mi_s = math.sqrt((g_ft / ft_per_mile) * r_earth_mi)
    v_esc_mi_s = math.sqrt(2.0) * v_circ_exact_mi_s

    print(f"Feynman chord estimate sqrt((16/5280)*8000): {x_feynman_mi_s:.3f} mi/s")
    print(f"Exact surface circular orbital speed       : {v_circ_exact_mi_s:.3f} mi/s ({v_circ_exact_mi_s*1.60934:.2f} km/s)")
    print(f"Escape speed sqrt(2)*v_circ                : {v_esc_mi_s:.3f} mi/s ({v_esc_mi_s*1.60934:.2f} km/s)")
    print()
    print(f"{'Launch v (mi/s)':>16} | {'1-s Drop vs Horizon':>22} | {'Orbit Outcome'}")
    print("-" * 76)
    for v in (0.38, 3.00, v_circ_exact_mi_s, 6.00, v_esc_mi_s):
        horizon_drop_ft = (v ** 2 / (2.0 * r_earth_mi)) * ft_per_mile
        if v < v_circ_exact_mi_s - 0.01:
            outcome = "Suborbital — hits Earth (falls faster than horizon curves)"
        elif abs(v - v_circ_exact_mi_s) <= 0.01:
            outcome = "Circular orbit — falls around Earth forever (Gagarin!)"
        elif v < v_esc_mi_s - 0.01:
            outcome = "Elliptical orbit — rises above horizon, returns at periapsis"
        else:
            outcome = "Parabolic escape — never returns"
        print(f"{v:16.3f} | {s_earth_ft:5.2f} ft vs {horizon_drop_ft:6.2f} ft | {outcome}")
    print()


def experiment_2_kepler_verlet_orbit() -> None:
    print("=" * 76)
    print("EXPERIMENT 2: Symplectic Verlet Orbit — Kepler's 2nd & 3rd Laws (§7-2)")
    print("=" * 76)

    # Units: AU, years, GM_sun = 4 * pi^2 AU^3 / yr^2
    mu = 4.0 * (math.pi ** 2)
    a = 1.0  # semi-major axis (AU)
    e = 0.6  # strong eccentricity to highlight speed contrast

    # Start at perihelion: r_p = a*(1 - e), v_p = sqrt(mu * (1 + e) / (a * (1 - e)))
    x = a * (1.0 - e)
    y = 0.0
    vx = 0.0
    vy = math.sqrt(mu * (1.0 + e) / (a * (1.0 - e)))

    dt = 0.0002  # years (~1.75 hours)
    n_steps = int(round(1.0 / dt))  # 1.0 full orbit period (since a = 1 AU -> T = 1 yr)

    def accel(px: float, py: float) -> tuple[float, float]:
        r2 = px * px + py * py
        r3 = r2 * math.sqrt(r2)
        return (-mu * px / r3, -mu * py / r3)

    ax, ay = accel(x, y)
    window_steps = 250  # 0.05 yr window (~18.25 days)
    window_areas = []
    window_radii = []
    window_speeds = []
    cur_area = 0.0

    for step in range(1, n_steps + 1):
        x_old, y_old = x, y
        # Velocity-Verlet step
        x += vx * dt + 0.5 * ax * dt * dt
        y += vy * dt + 0.5 * ay * dt * dt
        ax_new, ay_new = accel(x, y)
        vx += 0.5 * (ax + ax_new) * dt
        vy += 0.5 * (ay + ay_new) * dt
        ax, ay = ax_new, ay_new

        # Swept triangle area: 0.5 * |r_old x r_new|
        cur_area += 0.5 * abs(x_old * y - y_old * x)

        if step % window_steps == 0:
            r_now = math.hypot(x, y)
            v_now = math.hypot(vx, vy)
            window_areas.append(cur_area)
            window_radii.append(r_now)
            window_speeds.append(v_now)
            cur_area = 0.0

    expected_window_area = (math.pi * a * a * math.sqrt(1.0 - e * e)) / (n_steps / window_steps)
    max_rel_err = max(abs(area - expected_window_area) / expected_window_area for area in window_areas)

    print(f"Simulated radial 1/r^2 orbit: a = {a:.1f} AU, e = {e:.1f} (v_peri/v_aph = {(1+e)/(1-e):.1f}x)")
    print(f"{'Window':>8} | {'r (AU)':>8} | {'Speed (AU/yr)':>14} | {'Swept Area (AU^2)':>18} | {'Rel Error'}")
    print("-" * 76)
    for idx in (0, 2, 5, 9, 10, 14, 19):
        area = window_areas[idx]
        rel = abs(area - expected_window_area) / expected_window_area
        label = "Peri" if idx in (0, 19) else ("Aph" if idx in (9, 10) else "Mid")
        print(f"#{idx+1:02d} {label:<4} | {window_radii[idx]:8.3f} | {window_speeds[idx]:14.3f} | {area:18.6f} | {rel:9.2e}")
    print("-" * 76)
    print(f"Max relative deviation in equal-area law across all 20 windows: {max_rel_err:.2e}")
    print()

    # Kepler's 3rd Law check: real solar system planets (a in AU, T in years)
    planets = [
        ("Mercury", 0.3871, 0.2408),
        ("Venus",   0.7233, 0.6152),
        ("Earth",   1.0000, 1.0000),
        ("Mars",    1.5237, 1.8808),
        ("Jupiter", 5.2044, 11.862),
        ("Saturn",  9.5826, 29.457),
    ]
    print("Kepler's 3rd Law (T^2 / a^3 = 1.000 for all Sun-orbiting planets):")
    print(f"{'Planet':<10} | {'a (AU)':>8} | {'T (yr)':>8} | {'a^(3/2)':>8} | {'T^2 / a^3':>10}")
    print("-" * 56)
    for name, semi_a, period_t in planets:
        print(f"{name:<10} | {semi_a:8.4f} | {period_t:8.4f} | {semi_a**1.5:8.4f} | {(period_t**2)/(semi_a**3):10.5f}")
    print()


def experiment_3_tides_cavendish_and_large_numbers() -> None:
    print("=" * 76)
    print("EXPERIMENT 3: Dual Tides, Weighing the Earth & Electron Ratio (§7-4,6,7)")
    print("=" * 76)

    G = 6.67430e-11       # m^3 kg^-1 s^-2
    M_moon = 7.342e22     # kg
    R_em = 3.844e8        # Earth-Moon center distance (m)
    R_e = 6.371e6         # Earth mean radius (m)
    g_e = 9.80665         # m/s^2

    # Moon's gravitational pull at near side, center, and far side (+x points toward Moon)
    a_near = G * M_moon / ((R_em - R_e) ** 2)
    a_center = G * M_moon / (R_em ** 2)
    a_far = G * M_moon / ((R_em + R_e) ** 2)

    # Differential tidal acceleration relative to Earth's free-falling center
    da_near = a_near - a_center      # > 0 => pulled TOWARD Moon (outward from Earth!)
    da_far = a_far - a_center        # < 0 => pulled LESS than Earth (outward AWAY from Moon!)

    print("1) Why there are TWO tidal bulges (12-hour high-tide cycle):")
    print(f"   Moon pull at Near side   : +{a_near*1e6:7.3f} um/s^2  -> diff = {da_near*1e6:+6.3f} um/s^2 (bulges TOWARD Moon)")
    print(f"   Moon pull at Earth center: +{a_center*1e6:7.3f} um/s^2  -> diff =  0.000 um/s^2 (balanced by orbit)")
    print(f"   Moon pull at Far side    : +{a_far*1e6:7.3f} um/s^2  -> diff = {da_far*1e6:+6.3f} um/s^2 (bulges AWAY from Moon)")
    print("   Both sides feel nearly equal OUTWARD tidal lift (~1.1 um/s^2)!")
    print()

    # 2) Cavendish: Weighing the Earth once G is measured
    M_earth = g_e * (R_e ** 2) / G
    rho_earth = M_earth / ((4.0 / 3.0) * math.pi * (R_e ** 3))
    print("2) Cavendish's Torsion Balance — 'Weighing the Earth' (§7-6):")
    print(f"   Measured G               : {G:.5e} N*m^2/kg^2")
    print(f"   Deduced Earth mass M_E   : {M_earth:.4e} kg  (from g*R_E^2 / G)")
    print(f"   Deduced mean density     : {rho_earth:,.0f} kg/m^3  (~5.5x water -> dense iron core!)")
    print()

    # 3) Fundamental constant: electrical repulsion / gravitational attraction of two electrons
    k_e = 8.9875517923e9  # N*m^2/C^2
    q_e = 1.602176634e-19 # C
    m_e = 9.1093837015e-31 # kg
    ratio_em_g = (k_e * q_e * q_e) / (G * m_e * m_e)

    # Compare to Dirac/Feynman cosmological large number: age of universe / (proton crossing time)
    age_universe_s = 1.38e10 * 365.25 * 86400.0
    t_proton_light = 1e-24  # Feynman's ~10^-24 s
    cosmo_ratio = age_universe_s / t_proton_light

    print("3) Feynman's Great Number Mystery (§7-7, Fig. 7-14):")
    print(f"   F_electric / F_gravity (2 electrons) : {ratio_em_g:.3e}  (Feynman quotes 4.17e42!)")
    print(f"   Age of Universe / (proton / c)       : {cosmo_ratio:.2e}  (~10^42!)")
    print(f"   Solar luminosity if G was +10% larger: (1.10)^6 = {1.10**6:.2f}x brighter -> oceans boil!")


if __name__ == "__main__":
    experiment_1_falling_moon_and_gagarin()
    experiment_2_kepler_verlet_orbit()
    experiment_3_tides_cavendish_and_large_numbers()
