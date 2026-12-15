#!/usr/bin/env python3
"""
Day 15 Lab — Vol. I, Ch. 15: The Special Theory of Relativity
Standard-library numerical verification of four core relativistic phenomena:
  1. Michelson-Morley interferometer arm times & Lorentz contraction cancellation
  2. Cosmic-ray muon survival (Earth frame time dilation vs. Muon frame contraction)
  3. Lorentz transformation, failure of simultaneity & spacetime interval invariance
  4. Constant-force relativistic dynamics, synchrotron race & E = mc^2 expansion
"""
import math
import random

C = 299_792_458.0  # Speed of light in vacuum (m/s)


def gamma(beta: float) -> float:
    return 1.0 / math.sqrt(1.0 - beta * beta)


def lab_1_michelson_morley() -> None:
    print("=" * 72)
    print("1. MICHELSON-MORLEY INTERFEROMETER & LORENTZ CONTRACTION")
    print("=" * 72)
    L = 11.0            # Effective optical arm length (m) in the 1887 setup
    wavelength = 550e-9 # Yellow-green light (m)
    u_earth = 29_780.0  # Earth orbital speed (~18.5 mi/s -> m/s)
    beta = u_earth / C
    g = gamma(beta)

    t_rest = 2.0 * L / C
    t_parallel_classical = t_rest / (1.0 - beta * beta)
    t_perp = t_rest * g
    dt_classical = t_parallel_classical - t_perp
    # Rotating by 90 degrees doubles the optical path difference
    fringe_shift_classical = 2.0 * (C * dt_classical) / wavelength

    # With Lorentz contraction along motion: L_parallel = L / gamma
    t_parallel_contracted = (2.0 * (L / g) / C) / (1.0 - beta * beta)
    residual = abs(t_parallel_contracted - t_perp)

    print(f"Arm length L = {L:.1f} m, Earth orbital speed u = {u_earth/1e3:.2f} km/s (u/c = {beta:.6e})")
    print(f"Rest round-trip time (2L/c)           : {t_rest*1e9:.6f} ns")
    print(f"Classical parallel - transverse dt    : {dt_classical*1e18:.4f} attoseconds")
    print(f"Predicted 90-deg rotation fringe shift: {fringe_shift_classical:.3f} fringes (easily observable!)")
    print(f"With Lorentz contraction (L_par=L/g)  : |t_par - t_perp| = {residual:.2e} s  -> NULL RESULT")
    print()


def lab_2_cosmic_muons() -> None:
    print("=" * 72)
    print("2. COSMIC-RAY MUON SURVIVAL (10 KM ATMOSPHERE, tau_0 = 2.2 us)")
    print("=" * 72)
    tau_0 = 2.2e-6      # Mean proper lifetime (s)
    altitude = 10_000.0 # Creation altitude (m)
    n_muons = 10_000
    rng = random.Random(1905)

    print(f"Classical max decay length (c * tau_0): {C * tau_0:.1f} m vs. altitude {altitude:.0f} m")
    print(f"{'v/c':>8} | {'gamma':>7} | {'tau_lab (us)':>12} | {'L_muon (m)':>10} | {'Newt %':>8} | {'Rel % (Theory)':>14} | {'MC (n=10k)':>10}")
    print("-" * 82)
    for beta in (0.90, 0.99, 0.995, 0.998):
        v = beta * C
        g = gamma(beta)
        t_flight_earth = altitude / v
        tau_lab = g * tau_0
        h_muon_frame = altitude / g
        t_flight_muon = h_muon_frame / v

        p_newt = math.exp(-t_flight_earth / tau_0)
        p_rel_earth = math.exp(-t_flight_earth / tau_lab)
        p_rel_muon = math.exp(-t_flight_muon / tau_0)
        assert abs(p_rel_earth - p_rel_muon) < 1e-12

        # Monte Carlo: sample proper decay times from Exponential(1/tau_0)
        survived = 0
        for _ in range(n_muons):
            proper_life = -tau_0 * math.log(1.0 - rng.random())
            if proper_life * g * v >= altitude:
                survived += 1
        print(
            f"{beta:8.3f} | {g:7.2f} | {tau_lab*1e6:12.2f} | {h_muon_frame:10.1f} | "
            f"{p_newt*100:7.4f}% | {p_rel_earth*100:13.2f}% | {survived/n_muons*100:9.2f}%"
        )
    print("Note: Earth frame (dilated lifetime) and Muon frame (contracted 10 km) match identically.")
    print()


def lab_3_lorentz_and_simultaneity() -> None:
    print("=" * 72)
    print("3. LORENTZ TRANSFORMATION, SIMULTANEITY & SPACETIME INVARIANCE")
    print("=" * 72)
    # Two clocks at x1 = 0 m and x2 = 300 m (length L_0 = 300 m -> 1 light-microsecond)
    # Simultaneous in S at t = 0: E1 = (0, 0, 0, 0), E2 = (300, 0, 0, 0)
    event = (300.0, 12.0, -5.0, 0.4e-6)  # (x, y, z, t) in meters and seconds
    s2_orig = event[0] ** 2 + event[1] ** 2 + event[2] ** 2 - (C * event[3]) ** 2

    print(f"Event E in S: x={event[0]} m, y={event[1]} m, z={event[2]} m, t={event[3]*1e6:.2f} us")
    print(f"Invariant s^2 = x^2 + y^2 + z^2 - c^2 t^2 = {s2_orig:.4f} m^2")
    print(f"{'u/c':>6} | {'x_prime (m)':>12} | {'t_prime (us)':>13} | {'|ds^2| err':>11} | {'Simul. gap dt_prime (L=300m)':>28}")
    print("-" * 82)
    for beta in (0.3, 0.6, 0.8, 0.95):
        u = beta * C
        g = gamma(beta)
        x, y, z, t = event
        xp = g * (x - u * t)
        tp = g * (t - u * x / (C * C))
        s2_prime = xp ** 2 + y ** 2 + z ** 2 - (C * tp) ** 2
        err = abs(s2_prime - s2_orig)
        # Failure of simultaneity for dx = 300 m simultaneous in S (dt = 0)
        dt_simul = -g * u * 300.0 / (C * C)
        print(f"{beta:6.2f} | {xp:12.3f} | {tp*1e6:13.4f} | {err:11.2e} | {dt_simul*1e6:+25.4f} us")
    print()


def lab_4_dynamics_and_synchrotron() -> None:
    print("=" * 72)
    print("4. CONSTANT FORCE SATURATION, SYNCHROTRON RACE & E = mc^2")
    print("=" * 72)
    # Dimensionless constant force F0 / (m0 * c) = 1.0 per unit time (p / (m0 c) = tau)
    print("Constant force F0 acting from rest (tau = F0 * t / (m0 * c)):")
    print(f"{'tau':>6} | {'v_Newt / c':>11} | {'v_Rel / c':>11} | {'gamma = m/m0':>13} | {'K_Rel / m0c^2':>14}")
    print("-" * 66)
    for tau in (0.1, 0.5, 1.0, 2.0, 5.0, 20.0):
        v_newt_c = tau
        v_rel_c = tau / math.sqrt(1.0 + tau * tau)
        g = math.sqrt(1.0 + tau * tau)
        k_rel = g - 1.0
        print(f"{tau:6.1f} | {v_newt_c:11.4f} | {v_rel_c:11.6f} | {g:13.4f} | {k_rel:14.4f}")

    # Caltech synchrotron electrons: gamma = 2000 over 700 ft race vs. vacuum light
    g_sync = 2000.0
    beta_sync = math.sqrt(1.0 - 1.0 / (g_sync * g_sync))
    dist_ft = 700.0
    lead_in = dist_ft * 12.0 * (1.0 - beta_sync) / beta_sync
    print()
    print(f"Synchrotron electron (m = {g_sync:.0f} m0):")
    print(f"  1 - v/c = {1.0 - beta_sync:.3e} (~1 part in 8,000,000)")
    print(f"  Over 700 ft race, vacuum light leads electron by {lead_in:.5f} in (~1/1000 in, paper thickness!)")

    # Binomial expansion check for E = gamma * m0 c^2 vs m0 c^2 + 0.5 m0 v^2
    beta_sat = 5.0 / 186_000.0  # Earth satellite at ~5 mi/s
    frac_mass_inc = gamma(beta_sat) - 1.0
    approx_ke = 0.5 * beta_sat * beta_sat
    print(f"Satellite (v = 5 mi/s): exact (gamma - 1) = {frac_mass_inc:.6e}, 0.5*(v/c)^2 = {approx_ke:.6e}")
    # 20 kiloton TNT = 8.368e13 J -> delta m = delta E / c^2
    dm_grams = (8.368e13 / (C * C)) * 1000.0
    print(f"20 kiloton TNT energy release (8.37e13 J) corresponds to mass loss = {dm_grams:.2f} g (~1 gram!)")


if __name__ == "__main__":
    lab_1_michelson_morley()
    lab_2_cosmic_muons()
    lab_3_lorentz_and_simultaneity()
    lab_4_dynamics_and_synchrotron()
