#!/usr/bin/env python3
"""
Day 16 Lab — Vol. I, Ch. 16: Relativistic Energy and Momentum
Standard-library numerical verification of four core results from Chapter 16:
  1. Twin Paradox proper-time integral & magnetic storage-ring muon lifetime
  2. Relativistic velocity addition (parallel 1/2 + 1/2 = 4/5 & transverse slowdown)
  3. Glancing elastic collision proof of m = gamma * m0 (exact for arbitrary w)
     and inelastic elevator collision showing M = 2 * gamma_w * m0 > 2 * m0
  4. Mass-energy liberation (fission vs. CO2 chemistry), K-meson decay into 2 or 3 pions,
     and the dispersion triangle E^2 - P^2 c^2 = m0^2 c^4, P c = E v / c
"""
import math

C = 299_792_458.0          # Speed of light (m/s)
C_MILES = 186_282.397      # Speed of light (mi/s)
AMU_MEV = 931.49410242     # 1 atomic mass unit in MeV / c^2


def gamma(beta: float) -> float:
    return 1.0 / math.sqrt(1.0 - beta * beta)


def lab_1_twin_paradox_and_ring_muons() -> None:
    print("=" * 74)
    print("1. TWIN PARADOX & ACCELERATED MUONS IN A CIRCULAR MAGNETIC RING")
    print("=" * 74)
    # Peter stays on Earth for T_earth = 10.0 years while Paul flies out & back
    T_earth = 10.0
    print(f"Round trip duration on Peter's Earth clock: {T_earth:.1f} years")
    print(f"{'Paul speed v/c':>14} | {'gamma':>8} | {'Paul age (yr)':>13} | {'Age gap (yr)':>12}")
    print("-" * 58)
    for beta in (0.50, 0.80, 0.90, 0.99):
        g = gamma(beta)
        tau_paul = T_earth / g
        print(f"{beta:14.2f} | {g:8.3f} | {tau_paul:13.3f} | {T_earth - tau_paul:12.3f}")

    # Numerical proper-time integration for a smooth turnaround trajectory (non-uniform v(t))
    steps = 10_000
    v_max = 0.8660254  # sqrt(3)/2 -> gamma_max = 2.0
    dt = T_earth / steps
    tau_smooth = 0.0
    for i in range(steps):
        # Smooth sinusoidal velocity profile: outbound then inbound
        t_mid = (i + 0.5) * dt
        v_inst = v_max * abs(math.sin(math.pi * t_mid / T_earth))
        tau_smooth += math.sqrt(1.0 - v_inst * v_inst) * dt
    print(f"\nSmooth accelerated round-trip (v_max={v_max:.3f}c, 10 yr Earth): Paul ages {tau_smooth:.3f} yr (< 10 yr)")

    # Circular magnetic storage-ring muon (centripetal acceleration does not alter gamma!)
    beta_ring = 0.9994
    g_ring = gamma(beta_ring)
    tau0_mu = 2.19698  # microseconds
    tau_ring = g_ring * tau0_mu
    print(f"Storage-ring muon at v={beta_ring:.4f}c: gamma={g_ring:.2f}, dilated lifetime={tau_ring:.2f} us (vs {tau0_mu:.2f} us at rest)\n")


def lab_2_velocity_addition() -> None:
    print("=" * 74)
    print("2. RELATIVISTIC VELOCITY ADDITION (PARALLEL & TRANSVERSE)")
    print("=" * 74)

    def add_parallel(u_c: float, vp_c: float) -> float:
        return (u_c + vp_c) / (1.0 + u_c * vp_c)

    # Classic Ch. 16 examples
    ex1 = add_parallel(0.5, 0.5)
    u_mi = 100_000.0 / C_MILES
    ex2 = add_parallel(u_mi, u_mi) * C_MILES
    ex3 = add_parallel(0.95, 1.0)

    print(f"Half + Half in relativity : 0.5c (+) 0.5c = {ex1:.6f}c  (exact 4/5 = 0.800000c)")
    print(f"100,000 + 100,000 mi/s    : Galilean = 200,000 mi/s | Relativistic = {ex2:,.1f} mi/s (< c)")
    print(f"Light inside 0.95c ship   : 0.95c (+) 1.0c = {ex3:.6f}c  (light speed invariant!)")

    # Transverse particle clock vs. light clock coincidence check (Fig. 16-1)
    u_ship = 0.80  # ship horizontal speed in units of c
    n = 5          # particle clock bounces vertically at v_y' = c / n
    vy_prime = 1.0 / n
    sqrt_factor = math.sqrt(1.0 - u_ship * u_ship)
    cy_lab = 1.0 * sqrt_factor
    vy_lab = vy_prime * sqrt_factor
    ratio_clicks = cy_lab / vy_lab
    print(f"\nTransverse velocity (u = {u_ship:.2f}c, particle v_y' = c/{n} = {vy_prime:.2f}c):")
    print(f"  Light vertical component c_y  = {cy_lab:.4f}c")
    print(f"  Particle vertical speed v_y   = {vy_lab:.4f}c  (= v_y' * sqrt(1 - u^2/c^2))")
    print(f"  Light-to-particle bounce ratio = {ratio_clicks:.6f} (exact {n}: coincidences stay frame-invariant!)\n")


def lab_3_collision_derivations() -> None:
    print("=" * 74)
    print("3. COLLISION PROOF OF m = gamma*m0 & INELASTIC MASS EXCESS (M = 2*mw)")
    print("=" * 74)
    # Check Eq. (16.9) exact consistency for ARBITRARY finite vertical speed w!
    print("Verifying m_v / m_w = 1 / sqrt(1 - u^2/c^2) for finite w (exact, not just w -> 0):")
    print(f"{'u/c':>6} | {'w/c':>6} | {'v/c (oblique)':>13} | {'gamma(v)/gamma(w)':>17} | {'1/sqrt(1-u^2/c^2)':>17} | {'|err|':>10}")
    print("-" * 80)
    for u, w in ((0.6, 0.01), (0.6, 0.50), (0.8, 0.60), (0.9, 0.70)):
        vy = w * math.sqrt(1.0 - u * u)
        v = math.hypot(u, vy)
        lhs = gamma(v) / gamma(w)
        rhs = gamma(u)
        print(f"{u:6.2f} | {w:6.2f} | {v:13.6f} | {lhs:17.10f} | {rhs:17.10f} | {abs(lhs - rhs):10.2e}")

    # Inelastic sticking collision viewed from an elevator moving at -u (Fig. 16-4)
    print("\nInelastic head-on sticking collision (two m0=1 objects at +/- w, elevator u=1e-4c):")
    m0 = 1.0
    u_elev = 1e-4
    for w in (0.10, 0.60, 0.8660254, 0.95):
        # Exact relativistic velocities in the elevator frame moving at -u_elev along y:
        # Particle 1 has v_x' = +w, v_y' = 0 in rest frame -> boosted by +u_elev along y:
        # v_y = u_elev, v_x = w * sqrt(1 - u_elev^2)
        vx = w * math.sqrt(1.0 - u_elev * u_elev)
        v_mag = math.hypot(vx, u_elev)
        p_y_before = 2.0 * (gamma(v_mag) * m0) * u_elev
        # After sticking, composite mass M moves upward at u_elev -> p_y_after = gamma(u_elev) * M * u_elev
        M_inferred = p_y_before / (gamma(u_elev) * u_elev)
        M_exact = 2.0 * gamma(w) * m0
        excess_pct = (M_inferred - 2.0 * m0) / (2.0 * m0) * 100.0
        print(f"  w={w:.4f}c -> M = {M_inferred:.6f} m0 (exact 2*gamma_w*m0 = {M_exact:.6f} m0, +{excess_pct:6.2f}% heavier than 2m0!)")
    print()


def lab_4_mass_energy_and_dispersion() -> None:
    print("=" * 74)
    print("4. MASS-ENERGY LIBERATION, K-MESON DECAY & E^2 - P^2 c^2 = m0^2 c^4")
    print("=" * 74)
    # (a) Uranium-235 symmetric-like fission vs. CO2 chemical combustion
    # U-235 + n -> Ba-141 + Kr-92 + 3n (standard benchmark) or I-137 + Y-96 + 3n
    m_u235 = 235.0439299
    m_n = 1.0086649
    m_ba141 = 140.914411
    m_kr92 = 91.926156
    dm_fission_amu = (m_u235 + m_n) - (m_ba141 + m_kr92 + 3.0 * m_n)
    E_fission_mev = dm_fission_amu * AMU_MEV
    frac_fission = dm_fission_amu / (m_u235 + m_n)

    # Chemical combustion: C + O2 -> CO2 releases ~393.5 kJ/mol (~4.078 eV per molecule)
    E_co2_ev = 4.078
    m_co2_ev = 44.01 * AMU_MEV * 1e6
    frac_co2 = E_co2_ev / m_co2_ev
    print(f"Nuclear fission (U-235+n -> Ba-141+Kr-92+3n): dm = {dm_fission_amu:.5f} u -> E = {E_fission_mev:.2f} MeV ({frac_fission*100:.4f}% of mass)")
    print(f"Chemical burn   (C + O2 -> CO2, 4.08 eV)    : dm / M = {frac_co2:.3e} (~10^7x smaller fractional mass defect!)")

    # (b) Neutral K-meson decay: K0 (497.611 MeV) -> pi+ + pi- (each 139.570 MeV)
    # Demonstrates total energy E = mc^2 without "parts inside" (K0 can decay to 2 pi OR 3 pi)
    m_K = 497.611
    m_pi = 139.570
    E_pi = m_K / 2.0
    Pc_pi = math.sqrt(E_pi * E_pi - m_pi * m_pi)
    v_pi_c = Pc_pi / E_pi  # From Eq. (16.14): P c = E v / c  =>  v/c = Pc / E
    inv_check = math.sqrt(E_pi * E_pi - Pc_pi * Pc_pi)

    print(f"\nK0 decay at rest (M_K = {m_K:.3f} MeV -> 2 pions of m_pi = {m_pi:.3f} MeV each):")
    print(f"  Each pion energy E     = {E_pi:.3f} MeV  (kinetic K = {E_pi - m_pi:.3f} MeV)")
    print(f"  Each pion momentum P*c = {Pc_pi:.3f} MeV")
    print(f"  Each pion speed v/c    = {v_pi_c:.5f}  (from Eq. 16.14: Pc = Ev/c)")
    print(f"  Invariant sqrt(E^2 - P^2c^2) = {inv_check:.3f} MeV (matches m_pi = {m_pi:.3f} MeV!)")
    print(f"  Max kinetic energy available in 3-pion mode (K0 -> 3 pi0, m_pi0=134.977): {m_K - 3*134.977:.3f} MeV")
    print(f"  Massless photon limit (m0 = 0): E^2 - P^2c^2 = 0  =>  E = Pc and v/c = Pc/E = 1.00000!")


if __name__ == "__main__":
    lab_1_twin_paradox_and_ring_muons()
    lab_2_velocity_addition()
    lab_3_collision_derivations()
    lab_4_mass_energy_and_dispersion()
