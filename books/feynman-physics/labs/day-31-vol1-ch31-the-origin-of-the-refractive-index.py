#!/usr/bin/env python3
"""
Day 31 Simulation Lab — Vol. I, Ch. 31: The Origin of the Refractive Index
==========================================================================
Standard-library numerical lab verifying the four pillars of Chapter 31:
  1. Thin-Slab Superposition & Macroscopic Phase Delay (Eqs. 31.6–31.19)
  2. Damped Lorentz Dispersion, Anomalous Slope & n' < 1 Regime (Eq. 31.20)
  3. Complex Index Absorption & Energy Flux Conservation S = eps0 * c * <E^2> (Eqs. 31.22–31.28)
  4. Opaque Screen Self-Cancellation & Plug Complementarity (Sec. 31-6)

Run:
  python3 books/feynman-physics/labs/day-31-vol1-ch31-the-origin-of-the-refractive-index.py
"""

import cmath
import math

# Physical constants (SI)
C = 2.99792458e8          # Speed of light in vacuum (m/s)
EPS0 = 8.8541878128e-12   # Vacuum permittivity (F/m)
QE = 1.602176634e-19      # Elementary charge magnitude (C)
ME = 9.1093837015e-31     # Electron mass (kg)


def complex_index(omega: float, oscillators: list[tuple[float, float, float]]) -> complex:
    """
    Evaluate Eq. (31.20):
        n(w) = 1 + (q_e^2 / (2 eps0 m)) * sum_k N_k / (w_k^2 - w^2 + i gamma_k w)
    Each oscillator is (N_k [m^-3], omega_k [rad/s], gamma_k [rad/s]).
    Returns n = n' - i n'' with n'' >= 0.
    """
    pref = (QE ** 2) / (2.0 * EPS0 * ME)
    total = 0j
    for nk, wk, gk in oscillators:
        total += nk / ((wk ** 2 - omega ** 2) + 1j * gk * omega)
    return 1.0 + pref * total


def exp1_thin_slab_superposition() -> None:
    print("=" * 74)
    print("1. THIN-SLAB SUPERPOSITION -> MACROSCOPIC PHASE DELAY (Sec. 31-1 & 31-2)")
    print("=" * 74)
    # Dilute optical gas (like air at visible wavelength 550 nm)
    lam = 550e-9
    omega = 2.0 * math.pi * C / lam
    omega0 = 2.0 * math.pi * C / 120e-9  # UV resonance at 120 nm
    N = 2.5e25                           # molecules / m^3 (~1 atm gas)

    n_exact = complex_index(omega, [(N, omega0, 0.0)]).real
    L = 1.0e-3  # 1 mm gas cell
    exact_phase_factor = cmath.exp(-1j * omega * (n_exact - 1.0) * L / C)

    print(f"Wavelength = {lam*1e9:.0f} nm, UV resonance = 120 nm, N = {N:.2e} m^-3")
    print(f"Predicted n - 1 = {n_exact - 1.0:.6e}  (n = {n_exact:.6f})")
    print(f"Exact delay factor across L = 1 mm: {exact_phase_factor.real:+.6f} {exact_phase_factor.imag:+.6f}i  (|E/E0| = {abs(exact_phase_factor):.6f})")
    print("\nStacking M thin slabs, each adding perpendicular radiated field E_a = -i * dphi * E_s:")
    print(f"  {'Slabs M':>8} | {'dphi (rad)':>11} | {'Stacked |E/E0|':>14} | {'Phase (rad)':>12} | {'Err vs exp(-i phi)':>18}")
    print("  " + "-" * 72)
    for M in (1, 10, 100, 1000, 10000):
        dz = L / M
        dphi = omega * (n_exact - 1.0) * dz / C
        # Each slab adds -i * dphi * E_in (Eq. 31.8)
        stacked = (1.0 - 1j * dphi) ** M
        err = abs(stacked - exact_phase_factor)
        print(f"  {M:8d} | {dphi:11.4e} | {abs(stacked):14.8f} | {cmath.phase(stacked):12.6f} | {err:18.4e}")


def exp2_dispersion_and_absorption() -> None:
    print("\n" + "=" * 74)
    print("2. DISPERSION CURVE: NORMAL, ANOMALOUS & n' < 1 REGIMES (Sec. 31-3 & 31-4)")
    print("=" * 74)
    # Single resonance normalized around w0 = 1.0 (dimensionless units where strength = 0.08)
    w0 = 1.0
    gamma = 0.12
    strength = 0.08  # (N q_e^2) / (2 eps0 m w0^2)

    print(f"Single damped oscillator: w0 = {w0:.2f}, gamma/w0 = {gamma:.2f}, coupling = {strength:.2f}")
    print(f"  {'w/w0':>6} | {'n_real (n\')':>11} | {'n_abs (n\'\')':>11} | {'Regime':<24} | Visual (n\'-1)")
    print("  " + "-" * 72)
    freqs = [0.2, 0.5, 0.75, 0.88, 0.94, 0.97, 1.00, 1.03, 1.06, 1.12, 1.25, 1.60, 2.50]
    for w in freqs:
        n_c = 1.0 + strength / ((w0 ** 2 - w ** 2) + 1j * gamma * w)
        nr = n_c.real
        ni = -n_c.imag  # n = n' - i n''
        if abs(w - w0) <= 0.065:
            regime = "ANOMALOUS (dn'/dw < 0)"
        elif w < w0:
            regime = "Normal (n' > 1, v < c)"
        else:
            regime = "Fast phase (n' < 1, v>c)"
        # ASCII bar centered at col 10 for n' - 1
        shift = int(round((nr - 1.0) * 28))
        shift = max(-10, min(10, shift))
        canvas = [" "] * 21
        canvas[10] = "|"
        if shift > 0:
            for k in range(11, 11 + shift):
                canvas[k] = "+"
        elif shift < 0:
            for k in range(10 + shift, 10):
                canvas[k] = "-"
        print(f"  {w:6.2f} | {nr:11.5f} | {ni:11.5f} | {regime:<24} | {''.join(canvas)}")

    # Free-electron ionosphere example (w0 = 0)
    f_radio = 10.0e6   # 10 MHz shortwave radio
    w_radio = 2.0 * math.pi * f_radio
    N_iono = 3.0e11    # m^-3 free electrons in F-layer
    n_iono = complex_index(w_radio, [(N_iono, 0.0, 0.0)]).real
    print(f"\nIonosphere radio check (f = 10 MHz, N_e = 3e11 m^-3, w0 = 0):")
    print(f"  n = {n_iono:.6f} < 1  =>  phase velocity v_p = c/n = {1.0/n_iono:.4f} c")


def exp3_energy_flux_conservation() -> None:
    print("\n" + "=" * 74)
    print("3. BONUS DERIVATION CHECK: ENERGY FLUX S = eps0 * c * <E^2> (Sec. 31-5)")
    print("=" * 74)
    # Drive a thin damped oscillator sheet and time-average over one full optical period
    w0 = 3.0e15
    gamma = 0.08 * w0
    N = 1.0e22
    dz = 1.0e-7   # very thin slab so N*dz is small (low-density regime)
    eta = N * dz
    E0 = 1000.0   # V/m

    print(f"Verifying alpha = (work/area/time) / (2 * <-E_s E_a>) against eps0 * c = {EPS0*C:.6e} W/V^2:")
    print(f"  {'w/w0':>6} | {'Work P_abs (W/m^2)':>19} | {'Flux Drop (W/m^2)':>19} | {'Ratio (alpha/eps0 c)':>21}")
    print("  " + "-" * 72)

    n_samples = 4000
    for ratio in (0.7, 0.95, 1.00, 1.05, 1.3):
        w = ratio * w0
        # Complex displacement x0 = (q_e E0 / m) / (w0^2 - w^2 + i gamma w)
        x0 = (QE * E0 / ME) / ((w0 ** 2 - w ** 2) + 1j * gamma * w)
        v0 = 1j * w * x0
        # Radiated sheet field Eq. (31.26) evaluated at z = 0 (retarded phase cancels in time avg)
        Ea0 = -(eta * QE / (2.0 * EPS0 * C)) * v0

        # Direct numerical time-average over one cycle T = 2*pi/w
        sum_Es_v = 0.0
        sum_Es_Ea = 0.0
        sum_Ea2 = 0.0
        for s in range(n_samples):
            phi = 2.0 * math.pi * s / n_samples
            phase = cmath.exp(1j * phi)
            Es_t = (E0 * phase).real
            v_t = (v0 * phase).real
            Ea_t = (Ea0 * phase).real
            sum_Es_v += Es_t * v_t
            sum_Es_Ea += Es_t * Ea_t
            sum_Ea2 += Ea_t * Ea_t

        avg_Es_v = sum_Es_v / n_samples
        avg_Es_Ea = sum_Es_Ea / n_samples
        avg_Ea2 = sum_Ea2 / n_samples

        work_power = eta * QE * avg_Es_v
        # Flux drop using linear (low-density) interference term: -2 * eps0 * c * <E_s E_a>
        flux_drop_linear = -2.0 * EPS0 * C * avg_Es_Ea
        alpha_measured = work_power / (-2.0 * avg_Es_Ea)
        print(
            f"  {ratio:6.2f} | {work_power:19.6e} | {flux_drop_linear:19.6e} | {alpha_measured/(EPS0*C):21.12f}"
        )
    print(f"  (Note: O((N dz)^2) neglected term <Ea^2>/|2<Es Ea>| ~ {avg_Ea2 / abs(2*avg_Es_Ea):.2e})")


def exp4_babinet_plug() -> None:
    print("\n" + "=" * 74)
    print("4. OPAQUE SCREEN & PLUG COMPLEMENTARITY (Sec. 31-6)")
    print("=" * 74)
    # 1D Fraunhofer observation at angle theta: sum of screen oscillators cancels E_s.
    # For any off-axis angle theta != 0, E_open = 0, so E_slit + E_plug = 0 => E_slit = -E_plug!
    lam = 500e-9
    slit_w = 10.0 * lam   # wide hole: 10 wavelengths across
    screen_w = 200.0 * lam
    n_pts = 4000
    dx = screen_w / n_pts

    print(f"Hole width = 10 lambda, screen span = 200 lambda (checking E_hole = -E'_plug):")
    print(f"  {'sin(theta)':>10} | {'|E_hole|':>11} | {'|-E_plug|':>11} | {'|E_hole + E_plug|':>18}")
    print("  " + "-" * 58)
    for sin_th in (0.02, 0.05, 0.10, 0.15, 0.22):
        k_sin = 2.0 * math.pi * sin_th / lam
        e_wall = 0j
        e_plug = 0j
        for i in range(n_pts):
            y = -0.5 * screen_w + (i + 0.5) * dx
            # Smooth Gaussian taper at far outer edges of finite screen to mimic infinite wall
            taper = math.exp(-((y / (0.35 * screen_w)) ** 2))
            contrib = -taper * cmath.exp(1j * k_sin * y) * (dx / slit_w)
            if abs(y) <= 0.5 * slit_w:
                e_plug += contrib
            else:
                e_wall += contrib
        # At off-axis angle, source wave E_s = 0, so E_hole = E_wall, while E_wall + E_plug = 0
        e_hole = e_wall
        print(f"  {sin_th:10.2f} | {abs(e_hole):11.5f} | {abs(-e_plug):11.5f} | {abs(e_hole + e_plug):18.4e}")


if __name__ == "__main__":
    exp1_thin_slab_superposition()
    exp2_dispersion_and_absorption()
    exp3_energy_flux_conservation()
    exp4_babinet_plug()
    print("\nAll Day 31 Chapter 31 numerical verifications completed cleanly.")
