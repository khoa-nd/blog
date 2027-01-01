#!/usr/bin/env python3
"""
Day 32 Physics Simulation Lab — Vol. I, Ch. 32: Radiation Damping & Light Scattering
Standard-library only. Verifies:
  1. Vacuum impedance Z0 = 1/(eps0*c) and numerical spherical integration of Larmor power (Eqs. 32.2-32.6)
  2. Classical electron radius r0, atomic Q, lifetime tau, and wavelength-independent line width d_lambda (Eqs. 32.10-32.13)
  3. Thomson vs. Rayleigh omega^4 cross sections and sunset Beer-Lambert transmission (Eq. 32.19)
  4. Monte Carlo interference: crystal cancellation, random gas (I ~ N), and coherent droplet clumping (I ~ N^2 -> white clouds)
"""
import cmath
import math
import random

# Fundamental SI constants
C = 299_792_458.0            # m/s
EPS0 = 8.8541878128e-12      # F/m
QE = 1.602176634e-19         # C
ME = 9.1093837015e-31        # kg


def simpson_sin3(n_steps: int = 2000) -> float:
    """Numerically integrate sin^3(theta) dtheta from 0 to pi via Simpson's rule."""
    h = math.pi / n_steps
    total = 0.0
    for i in range(n_steps + 1):
        theta = i * h
        val = math.sin(theta) ** 3
        weight = 1 if (i == 0 or i == n_steps) else (4 if i % 2 == 1 else 2)
        total += weight * val
    return total * h / 3.0


def part1_larmor_power() -> None:
    print("=== [1] Vacuum Impedance & Larmor Power Integral (Eqs. 32.2-32.6) ===")
    z0 = 1.0 / (EPS0 * C)
    integral_num = simpson_sin3(2000)
    integral_exact = 4.0 / 3.0
    err = abs(integral_num - integral_exact)
    print(f"Vacuum impedance Z0 = 1/(eps0*c) = {z0:.4f} ohms (approx 377 ohms)")
    print(f"Integral_0^pi sin^3(theta) dtheta: numeric = {integral_num:.12f}, exact = {integral_exact:.12f}, err = {err:.2e}")

    # Check oscillating electron at sodium wavelength lambda = 600 nm, amplitude x0 = 1e-10 m
    lam = 600e-9
    omega = 2.0 * math.pi * C / lam
    x0 = 1.0e-10
    p_larmor = (QE ** 2 * omega ** 4 * x0 ** 2) / (12.0 * math.pi * EPS0 * C ** 3)
    w_osc = 0.5 * ME * omega ** 2 * x0 ** 2
    print(f"Oscillating electron (lambda=600nm, x0=1 A): W = {w_osc:.3e} J, P = {p_larmor:.3e} W, tau = W/P = {w_osc/p_larmor:.3e} s\n")


def part2_radiation_damping() -> None:
    print("=== [2] Radiation Damping: r0, Atomic Q, Lifetime tau & Universal d_lambda (Eqs. 32.10-32.13) ===")
    e2 = (QE ** 2) / (4.0 * math.pi * EPS0)
    r0 = e2 / (ME * C ** 2)
    dlam_theory = (4.0 * math.pi * r0) / 3.0
    print(f"Classical electron radius r0 = e^2/(m_e c^2) = {r0:.6e} m (text: 2.82e-15 m)")
    print(f"Universal natural line width 4*pi*r0/3      = {dlam_theory:.6e} m (text: 1.18e-14 m)")
    print(f"{'Color':<10} {'lambda (nm)':>12} {'Q = 3lam/4pir0':>16} {'tau = Q/w0 (ns)':>16} {'d_lam = lam/Q (m)':>20}")
    for name, lam_nm in [("UV", 200.0), ("Blue", 450.0), ("Na Yellow", 600.0), ("Red", 700.0)]:
        lam = lam_nm * 1e-9
        omega0 = 2.0 * math.pi * C / lam
        q_val = (3.0 * lam) / (4.0 * math.pi * r0)
        tau_ns = (q_val / omega0) * 1e9
        dlam = lam / q_val
        print(f"{name:<10} {lam_nm:>12.1f} {q_val:>16.3e} {tau_ns:>16.3f} {dlam:>20.6e}")
    print()


def part3_scattering_cross_section() -> None:
    print("=== [3] Thomson vs. Rayleigh Scattering & Sunset Transmission (Eq. 32.19) ===")
    r0 = (QE ** 2) / (4.0 * math.pi * EPS0 * ME * C ** 2)
    sigma_thomson = (8.0 * math.pi * r0 ** 2) / 3.0
    print(f"Thomson free-electron cross section sigma_T = {sigma_thomson:.4e} m^2 (side ~ {math.sqrt(sigma_thomson):.2e} m)")

    # Bound air oscillator with UV natural resonance lambda0 = 120 nm
    lam0 = 120e-9
    w0 = 2.0 * math.pi * C / lam0

    def sigma_s(lam_m: float) -> float:
        w = 2.0 * math.pi * C / lam_m
        return sigma_thomson * (w ** 4) / ((w ** 2 - w0 ** 2) ** 2)

    s_400 = sigma_s(400e-9)
    s_450 = sigma_s(450e-9)
    s_550 = sigma_s(550e-9)
    s_680 = sigma_s(680e-9)
    s_800 = sigma_s(800e-9)
    print(f"2:1 frequency ratio (400nm vs 800nm): sigma(400)/sigma(800) = {s_400/s_800:.2f}x (pure w^4 limit = 16.0x)")
    print(f"Visible blue (450nm) vs red (680nm):  sigma(450)/sigma(680) = {s_450/s_680:.2f}x")

    # Sunset Beer-Lambert transmission: optical depth calibrated so blue has tau_blue = 1.8 at long air path
    scale = 1.8 / s_450
    print("Sunset long-path atmospheric transmission exp(-tau):")
    for label, s_val in [("Blue 450nm", s_450), ("Green 550nm", s_550), ("Red 680nm", s_680)]:
        tau = scale * s_val
        trans = math.exp(-tau) * 100.0
        print(f"  {label:<12}: optical depth tau = {tau:.2f} -> transmitted = {trans:5.1f}%")
    print()


def part4_coherent_clouds_mc() -> None:
    print("=== [4] Independent Sources vs. Coherent Droplet Clumping (Monte Carlo, N=100) ===")
    rng = random.Random(32)
    n_atoms = 100
    trials = 120

    # Sideways scattering (90 deg): wave vector difference delta_k = k*(e_in - e_out)
    # Phase for atom at (x, y) is (2*pi/lambda)*(x - y)
    # Case A: Ordered 10x10 crystal lattice with spacing 0.1*lambda -> destructive cancellation sideways
    amp_crys = 0j
    for ix in range(10):
        for iy in range(10):
            phi = 2.0 * math.pi * (ix * 0.1 - iy * 0.1)
            amp_crys += cmath.exp(1j * phi)
    i_crys = abs(amp_crys) ** 2
    print(f"Ordered 10x10 crystal (spacing 0.1*lam): sideways I/I_1 = {i_crys:.4f} (near-total cancellation!)")

    # Case B: Random gas spread over 20*lambda cube -> cross terms average out -> I/I_1 ~ N
    gas_sum = 0.0
    for _ in range(trials):
        amp = sum(cmath.exp(1j * 2.0 * math.pi * (rng.uniform(0, 20) - rng.uniform(0, 20))) for _ in range(n_atoms))
        gas_sum += abs(amp) ** 2
    print(f"Random gas (20*lam box, {trials} trials):   sideways I/I_1 = {gas_sum/trials:.1f} (theory = N = {n_atoms})")

    # Case C: Water droplet of N=100 molecules with diameter D/lambda sweeping from 0.05 to 2.0
    print(f"\nCoherent water droplet (N={n_atoms} molecules, max coherent N^2 = {n_atoms**2}):")
    print(f"{'Drop D/lam':>12} {'Blue/drop I/I_1':>18} {'Boost vs vapor (I/N)':>22} {'Regime'}")
    for d_over_lam in [0.05, 0.15, 0.35, 0.70, 1.20, 2.00]:
        r = 0.5 * d_over_lam
        tot_i = 0.0
        for _ in range(trials):
            amp = 0j
            count = 0
            while count < n_atoms:
                x = rng.uniform(-r, r)
                y = rng.uniform(-r, r)
                z = rng.uniform(-r, r)
                if x * x + y * y + z * z <= r * r:
                    amp += cmath.exp(1j * 2.0 * math.pi * (x - y))
                    count += 1
            tot_i += abs(amp) ** 2
        mean_i = tot_i / trials
        regime = "Coherent N^2 (bluish/bright)" if d_over_lam < 0.3 else ("Transition" if d_over_lam < 0.9 else "Phase-mixed (>lam, white clouds!)")
        print(f"{d_over_lam:>12.2f} {mean_i:>18.1f} {mean_i/n_atoms:>21.1f}x  {regime}")


if __name__ == "__main__":
    part1_larmor_power()
    part2_radiation_damping()
    part3_scattering_cross_section()
    part4_coherent_clouds_mc()
