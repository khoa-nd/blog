#!/usr/bin/env python3
"""Day 17 Simulation Lab: Space-Time Geometry, Light Cones & Four-Vectors (Vol. I, Ch. 17).

Standard-library verification of:
  1. Lorentz invariance of the space-time interval s^2 = t^2 - x^2 - y^2 - z^2 (c = 1).
  2. Absolute causal ordering for timelike intervals vs. frame reversal & FTL causality paradox
     for spacelike Region 1 relays.
  3. Energy-momentum four-vector p_mu = (E, px, py, pz), invariant four-dot product a_mu . b_mu,
     massless photon relativistic Doppler shift, and two-photon invariant mass.
"""
import math


def gamma(u: float) -> float:
    return 1.0 / math.sqrt(1.0 - u * u)


def lorentz_boost(vec: tuple[float, float, float, float], u: float) -> tuple[float, float, float, float]:
    """Boost a four-vector (v0, vx, vy, vz) along +x with velocity u (in units where c = 1)."""
    v0, vx, vy, vz = vec
    g = gamma(u)
    return (g * (v0 - u * vx), g * (vx - u * v0), vy, vz)


def four_dot(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    """Lorentz-invariant Minkowski inner product: a_t*b_t - a_x*b_x - a_y*b_y - a_z*b_z."""
    return a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3]


def classify_interval(s2: float, dt: float) -> str:
    if abs(s2) < 1e-9:
        return "LIGHTLIKE (null cone)"
    if s2 > 0:
        return "TIMELIKE (Affective Future)" if dt >= 0 else "TIMELIKE (Affective Past)"
    return "SPACELIKE (Region 1 / Elsewhere)"


def main() -> None:
    print("=" * 74)
    print("DAY 17 SIMULATION LAB — SPACE-TIME, LIGHT CONES & FOUR-VECTORS (c = 1)")
    print("=" * 74)

    # 1. Interval invariance across multiple Lorentz boosts
    print("\n[1] Invariant Space-Time Interval s^2 = t^2 - x^2 - y^2 - z^2")
    events = [
        ("Timelike event", (5.0, 3.0, 0.0, 0.0)),
        ("Light ray event", (4.0, 4.0, 0.0, 0.0)),
        ("Spacelike event", (1.5, 4.0, 0.0, 0.0)),
    ]
    for name, ev in events:
        s2_lab = four_dot(ev, ev)
        print(f"  {name:16s} Lab={ev[:2]}  s^2={s2_lab:+.4f}  [{classify_interval(s2_lab, ev[0])}]")
        for u in (-0.6, 0.5, 0.85):
            ev_p = lorentz_boost(ev, u)
            s2_p = four_dot(ev_p, ev_p)
            assert abs(s2_p - s2_lab) < 1e-9, "Interval invariance violated!"
            print(f"    u={u:+.2f}c -> (t'={ev_p[0]:+7.3f}, x'={ev_p[1]:+7.3f})  s'^2={s2_p:+.4f}  OK")

    # 2. Spacelike FTL relay paradox (Sec. 17-3 student puzzle)
    print("\n[2] Causality Puzzle: Instant Spacelike Relay Back Into Own Past")
    x_dist = 4.0   # 4 light-years (Alpha Centauri)
    u_away = +0.6  # ship passing R moving away from Earth at +0.6c
    # Step A: Earth sends instant lab signal (t=0) from O=(0,0) to R=(0, x_dist)
    ev_r = (0.0, x_dist, 0.0, 0.0)
    t_prime_r = lorentz_boost(ev_r, u_away)[0]  # = -gamma * u_away * x_dist
    # Step B: Ship replies instantly along its own 'now' (t' = t'_R) back to Earth (x = 0):
    # t'_arrival = gamma * (t_back - u_away * 0) = t'_R  =>  t_back = -u_away * x_dist < 0!
    t_back = t_prime_r / gamma(u_away)
    print(f"  1. Earth sends FTL signal at t=0 to R=(t=0, x={x_dist} ly).")
    print(f"  2. Ship passing R moving away at u={u_away:+.2f}c receives it at t'={t_prime_r:+.2f} yr.")
    print(f"  3. Ship sends instant reply along its own 'now' (t'=const) to Earth (x=0).")
    print(f"  4. Reply arrives at Earth at t_back = -u * x = {t_back:+.2f} yr (BEFORE O sent it!)")
    assert t_back < 0, "Expected arrival in Earth's past!"

    # 3. 4-Momentum boost, 4-dot product invariance, photon Doppler & two-photon mass
    print("\n[3] 4-Momentum Boost, 4-Dot Product & Photon Relativistic Doppler")
    m0 = 0.511  # electron rest mass in MeV (Sec. 17-4)
    v = 0.8
    g_v = gamma(v)
    p_electron = (g_v * m0, g_v * m0 * v, 0.0, 0.0)
    p_photon_plus = (1.0, +1.0, 0.0, 0.0)
    p_photon_minus = (1.0, -1.0, 0.0, 0.0)

    u_obs = 0.6
    pe_p = lorentz_boost(p_electron, u_obs)
    pg_p = lorentz_boost(p_photon_plus, u_obs)
    dot_lab = four_dot(p_electron, p_photon_plus)
    dot_ship = four_dot(pe_p, pg_p)
    assert abs(four_dot(pe_p, pe_p) - m0 * m0) < 1e-9
    assert abs(four_dot(pg_p, pg_p)) < 1e-9
    assert abs(dot_lab - dot_ship) < 1e-9

    doppler_exact = math.sqrt((1.0 - u_obs) / (1.0 + u_obs))
    assert abs(pg_p[0] / p_photon_plus[0] - doppler_exact) < 1e-9

    print(f"  Electron (m0=0.511 MeV, v=0.8c): p^2={four_dot(p_electron, p_electron):.6f} == p'^2={four_dot(pe_p, pe_p):.6f}")
    print(f"  4-dot product (p_e . p_gamma):   lab={dot_lab:.6f} == ship={dot_ship:.6f}  OK")
    print(f"  Photon Doppler (u=+0.6c):        E'/E={pg_p[0]:.4f} == sqrt((1-u)/(1+u))={doppler_exact:.4f}  OK")

    # Two-photon system invariant mass (Integrative Level-5 Check)
    p_tot = tuple(a + b for a, b in zip(p_photon_plus, p_photon_minus))
    m_sys = math.sqrt(four_dot(p_tot, p_tot))
    p_tot_boosted = lorentz_boost(p_tot, u_obs)
    m_sys_boosted = math.sqrt(four_dot(p_tot_boosted, p_tot_boosted))
    assert abs(m_sys - 2.0) < 1e-9 and abs(m_sys_boosted - 2.0) < 1e-9
    print(f"  Two opposite photons (m0=0 each): P_tot={p_tot[:2]} -> M_sys={m_sys:.4f} == boosted {m_sys_boosted:.4f}  OK")
    print("\nAll space-time geometry and four-vector invariants verified cleanly.")


if __name__ == "__main__":
    main()
