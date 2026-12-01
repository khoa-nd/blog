#!/usr/bin/env python3
"""
Day 02 Hands-On Physics Lab: Basic Physics
Companion to The Feynman Lectures on Physics, Vol. I, Ch. 2.

Three standard-library simulations illustrating Feynman's core themes:
  1. Quantum Uncertainty & Atomic Stability (dx * dp >= hbar / 2):
     Sweeps electron confinement radius from the nuclear scale (1e-13 cm)
     to the atomic scale (1e-8 cm), balancing Coulomb attraction against
     the Heisenberg kinetic energy explosion.
  2. Shaking Charge & Electromagnetic Spectrum (10^2 Hz -> 10^24 Hz):
     Computes wave phase delay r/c, wavelength, and photon energy E = h*f
     across Feynman's Table 2-1 bands (from wall pickup to synchrotron gamma).
  3. Baryon Number & Strangeness Conservation (Gell-Mann / Nishijima):
     Evaluates particle reactions from Table 2-2 to separate allowed strong
     interactions (Delta S = 0) from slow weak decays (|Delta S| = 1) and
     forbidden transitions.
"""

import math

HBAR_J_S = 1.054571817e-34
H_J_S = 2.0 * math.pi * HBAR_J_S
C_M_S = 2.99792458e8
E_CHARGE_C = 1.602176634e-19
M_ELECTRON_KG = 9.1093837015e-31
EPS0 = 8.8541878128e-12
KE_COULOMB = 1.0 / (4.0 * math.pi * EPS0)


def experiment_1_uncertainty_atom_size() -> None:
    print("=" * 74)
    print("EXPERIMENT 1: Why Electrons Don't Fall Into the Nucleus (dx * dp >= hbar/2)")
    print("=" * 74)
    print(f"{'Radius r (cm)':>14} | {'Kinetic E (eV)':>16} | {'Coulomb V (eV)':>16} | {'Total E (eV)':>14}")
    print("-" * 74)

    radii_cm = [1e-13, 1e-11, 1e-9, 1.3e-9, 5.3e-9, 1e-8, 3e-8]
    best_r = None
    best_e = float("inf")

    for r_cm in radii_cm:
        r_m = r_cm * 1e-2
        # Minimum momentum uncertainty ~ hbar / (2 * r)
        p_min = HBAR_J_S / (2.0 * r_m)
        ke_ev = (p_min**2 / (2.0 * M_ELECTRON_KG)) / E_CHARGE_C
        pe_ev = -(KE_COULOMB * E_CHARGE_C**2 / r_m) / E_CHARGE_C
        tot_ev = ke_ev + pe_ev
        if tot_ev < best_e:
            best_e = tot_ev
            best_r = r_cm
        print(f"{r_cm:>14.2e} | {ke_ev:>16.3e} | {pe_ev:>16.3e} | {tot_ev:>14.3e}")

    # Exact derivative minimum of T(r) + V(r) for dp = hbar / (2*r): r_min = a0 / 4
    r_exact_cm = ((HBAR_J_S**2) / (4.0 * M_ELECTRON_KG * KE_COULOMB * E_CHARGE_C**2)) * 1e2
    print("-" * 74)
    print(f"Minimum energy occurs near r ~ {r_exact_cm:.2e} cm (atomic ~10^-8 cm scale, NOT 10^-13 cm!)")
    print(f"Lowest sampled radius: {best_r:.2e} cm (Total E = {best_e:.2f} eV)\n")


def experiment_2_em_spectrum_and_delay(distance_m: float = 10.0) -> None:
    print("=" * 74)
    print(f"EXPERIMENT 2: Feynman Table 2-1 — Shaking Charge at r = {distance_m:.1f} m")
    print("=" * 74)
    print(f"{'Band':>22} | {'Freq (Hz)':>10} | {'Wavelength (m)':>14} | {'Photon E (eV)':>14} | {'Regime'}")
    print("-" * 74)

    bands = [
        ("Wall pickup", 1e2),
        ("AM Radio", 1e6),
        ("FM / TV", 1e8),
        ("Radar", 1e10),
        ("Visible Light", 6e14),
        ("X-rays", 1e18),
        ("Nuclear gamma", 1e21),
        ("Caltech synchrotron", 1e24),
    ]
    delay_ns = (distance_m / C_M_S) * 1e9
    for name, freq in bands:
        wavelength = C_M_S / freq
        photon_ev = (H_J_S * freq) / E_CHARGE_C
        regime = "Field" if freq < 1e4 else ("Waves" if freq <= 1e15 else "Particle (photon)")
        print(f"{name:>22} | {freq:>10.1e} | {wavelength:>14.2e} | {photon_ev:>14.2e} | {regime}")
    print("-" * 74)
    print(f"Signal delay across {distance_m:.1f} m = {delay_ns:.2f} ns (finite speed c, never instantaneous!)\n")


PARTICLES = {
    "p":      {"Q": +1, "B": 1, "S": 0, "lepton": False},
    "n":      {"Q":  0, "B": 1, "S": 0, "lepton": False},
    "Lambda": {"Q":  0, "B": 1, "S": -1, "lepton": False},
    "Sigma+": {"Q": +1, "B": 1, "S": -1, "lepton": False},
    "Xi-":    {"Q": -1, "B": 1, "S": -2, "lepton": False},
    "pi+":    {"Q": +1, "B": 0, "S": 0, "lepton": False},
    "pi-":    {"Q": -1, "B": 0, "S": 0, "lepton": False},
    "K+":     {"Q": +1, "B": 0, "S": +1, "lepton": False},
    "K0":     {"Q":  0, "B": 0, "S": +1, "lepton": False},
    "e-":     {"Q": -1, "B": 0, "S": 0, "lepton": True},
    "nu_bar": {"Q":  0, "B": 0, "S": 0, "lepton": True},
}


def check_reaction(initial: list[str], final: list[str]) -> str:
    sum_prop = lambda lst, k: sum(PARTICLES[p][k] for p in lst)
    dq = sum_prop(final, "Q") - sum_prop(initial, "Q")
    db = sum_prop(final, "B") - sum_prop(initial, "B")
    ds = sum_prop(final, "S") - sum_prop(initial, "S")
    has_lepton = any(PARTICLES[p]["lepton"] for p in initial + final)

    if dq != 0 or db != 0:
        return f"FORBIDDEN (dQ={dq:+d}, dB={db:+d})"
    if has_lepton:
        return f"ALLOWED slowly via Weak beta-decay (leptons present, dS={ds:+d})"
    if ds == 0:
        return "ALLOWED via Strong interaction (dQ=0, dB=0, dS=0)"
    if abs(ds) == 1:
        return f"ALLOWED slowly via Weak decay (dQ=0, dB=0, dS={ds:+d})"
    return f"SUPPRESSED (|dS|={abs(ds)} > 1)"


def experiment_3_strangeness_checker() -> None:
    print("=" * 74)
    print("EXPERIMENT 3: Conservation Rules in Feynman's Table 2-2 Particle Zoo")
    print("=" * 74)
    reactions = [
        (["pi-", "p"], ["Lambda", "K0"]),
        (["n"], ["p", "e-", "nu_bar"]),
        (["Lambda"], ["p", "pi-"]),
        (["p", "n"], ["Lambda", "n"]),
        (["pi-", "p"], ["Sigma+", "pi-"]),
    ]
    for lhs, rhs in reactions:
        eqn = f"{' + '.join(lhs)} -> {' + '.join(rhs)}"
        print(f"{eqn:<32} | {check_reaction(lhs, rhs)}")


if __name__ == "__main__":
    experiment_1_uncertainty_atom_size()
    experiment_2_em_spectrum_and_delay()
    experiment_3_strangeness_checker()
