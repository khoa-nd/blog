#!/usr/bin/env python3
"""
Day 06 Hands-On Physics Lab: Probability
Companion to The Feynman Lectures on Physics, Vol. I, Ch. 6.

Three standard-library experiments illustrating Feynman's core themes:
  1. Feynman's 30-Penny Box & Binomial Fluctuations (§6-2):
     Simulates 100 games of 30 coin tosses (3,000 tosses total), comparing the
     observed counts against the exact binomial curve 100 * C(30, k) / 2^30 and
     measuring whether the running fraction N_H / N stays inside +/- 1/(2*sqrt(N)).
  2. Random Walk sqrt(N) Scaling & Universal Gaussian Density (§6-3 & §6-4):
     Compares unit-step (+/-1) and continuous variable-step (S_rms = 1) random
     walks across N = 10, 40, 160, 640 steps, verifying <D_N^2> = N, D_rms = sqrt(N),
     and convergence to the normal density p(x) = exp(-x^2/(2N)) / sqrt(2*pi*N).
  3. Heisenberg Uncertainty Squeeze & Hydrogen Probability Cloud (§6-5):
     Evaluates Delta_v >= hbar / (2*m*Delta_x) from macroscopic dust to nuclei,
     then numerically integrates the 3D hydrogen probability cloud p(r) = A*exp(-2r/a)
     over spherical shells 4*pi*r^2*dr to verify normalization and radial quantiles.
"""

import math
import random


def experiment_1_thirty_penny_box(n_games: int = 100, n_tosses: int = 30) -> None:
    print("=" * 74)
    print("EXPERIMENT 1: Feynman's 30-Penny Box & Binomial Fluctuations (§6-2)")
    print("=" * 74)
    rng = random.Random(6)

    scores = [sum(rng.randint(0, 1) for _ in range(n_tosses)) for _ in range(n_games)]
    total_heads = sum(scores)
    total_tosses = n_games * n_tosses
    frac = total_heads / total_tosses
    expected_frac_rms = 1.0 / (2.0 * math.sqrt(total_tosses))

    print(f"First 3 games (compare Feynman's 11, 11, 16): {scores[:3]}")
    print(f"Total heads across {total_tosses:,} tosses: {total_heads:,} "
          f"(fraction = {frac:.4f}, expected rms dev = +/-{expected_frac_rms:.4f})")
    print()
    print(f"{'k heads':>7} | {'Obs':>4} | {'Expected':>8} | Histogram (Obs='#' vs Exp='|')")
    print("-" * 74)

    for k in range(8, 23):
        obs = scores.count(k)
        exp = n_games * math.comb(n_tosses, k) / (2 ** n_tosses)
        bar_len = max(obs, int(round(exp)))
        chars = [" "] * (bar_len + 1)
        for i in range(obs):
            chars[i] = "#"
        exp_pos = int(round(exp))
        chars[exp_pos] = "|" if chars[exp_pos] == " " else "*"
        print(f"{k:>7d} | {obs:>4d} | {exp:>8.2f} | {''.join(chars).rstrip()}")

    k_rms_emp = math.sqrt(sum((s - n_tosses / 2) ** 2 for s in scores) / n_games)
    k_rms_theory = math.sqrt(n_tosses) / 2.0
    print("-" * 74)
    print(f"Empirical RMS spread around 15: {k_rms_emp:.2f}  "
          f"(Theory sqrt(N)/2 = {k_rms_theory:.2f})\n")


def experiment_2_random_walk_gaussian(n_walkers: int = 4000) -> None:
    print("=" * 74)
    print("EXPERIMENT 2: Random Walk sqrt(N) Law & Gaussian Density (§6-3, §6-4)")
    print("=" * 74)
    rng = random.Random(42)

    # Continuous step lengths with S_rms = 1:
    # Uniform on [0, sqrt(3)] has E[S^2] = (sqrt(3))^2 / 3 = 1.0, times random +/-1.
    max_s = math.sqrt(3.0)
    # Exact Gaussian probability inside [-0.5*sigma, +0.5*sigma]: erf(0.5 / sqrt(2))
    gauss_half_sigma_prob = math.erf(0.5 / math.sqrt(2.0))

    print(f"Walkers per N: {n_walkers:,}  |  Gaussian target P(|D| <= 0.5*sigma) = {gauss_half_sigma_prob:.4f}")
    print(f"{'N steps':>7} | {'Theory √N':>9} | {'Unit D_rms':>10} | {'Var-S D_rms':>11} | "
          f"{'P(|D|<=σ/2)':>11} | {'Peak 1/√2πN':>11}")
    print("-" * 74)

    for n_steps in (10, 40, 160, 640):
        unit_finals = []
        var_finals = []
        for _ in range(n_walkers):
            du = 0.0
            dv = 0.0
            for _ in range(n_steps):
                sign = 1.0 if rng.random() < 0.5 else -1.0
                du += sign
                dv += sign * rng.uniform(0.0, max_s)
            unit_finals.append(du)
            var_finals.append(dv)

        rms_unit = math.sqrt(sum(d * d for d in unit_finals) / n_walkers)
        rms_var = math.sqrt(sum(d * d for d in var_finals) / n_walkers)
        sigma = math.sqrt(n_steps)
        in_half_sigma = sum(1 for d in var_finals if abs(d) <= 0.5 * sigma) / n_walkers
        peak_density = 1.0 / math.sqrt(2.0 * math.pi * n_steps)
        print(f"{n_steps:>7d} | {sigma:>9.2f} | {rms_unit:>10.2f} | {rms_var:>11.2f} | "
              f"{in_half_sigma:>11.4f} | {peak_density:>11.4f}")

    print("-" * 74)
    print("Note: Quadrupling N (10->40->160->640) doubles D_rms and halves peak density p(0).\n")


def experiment_3_uncertainty_and_hydrogen_cloud() -> None:
    print("=" * 74)
    print("EXPERIMENT 3: Heisenberg Uncertainty & Hydrogen Cloud p(r)=Ae^(-2r/a) (§6-5)")
    print("=" * 74)

    hbar = 1.054571817e-34  # J*s
    m_e = 9.1093837015e-31  # kg
    c = 2.99792458e8        # m/s

    cases = [
        ("1-mg dust grain (Delta_x = 1 um)", 1e-6, 1e-6),
        ("Electron in H atom (Delta_x = 1e-10 m)", m_e, 1e-10),
        ("Electron forced into nucleus (1e-15 m)", m_e, 1e-15),
    ]
    print(f"{'System':<40} | {'Min Delta_v (m/s)':>17} | {'Delta_v / c':>11}")
    print("-" * 74)
    for label, mass, dx in cases:
        dv = hbar / (2.0 * mass * dx)
        print(f"{label:<40} | {dv:>17.3e} | {dv / c:>11.3e}")

    # Hydrogen 1s cloud: p(r) = A * exp(-2r/a), where A = 1 / (pi * a^3)
    # Radial shell probability density: P_radial(r) dr = 4*pi*r^2 * p(r) dr = (4/a^3) r^2 exp(-2r/a) dr
    # Work in dimensionless units u = r / a: P_radial(u) du = 4 * u^2 * exp(-2u) du
    dr = 1e-4
    total_prob = 0.0
    mean_u = 0.0
    checkpoints = {1.0: 0.0, 2.0: 0.0, 3.0: 0.0, 5.0: 0.0}
    max_u = 15.0
    steps = int(max_u / dr)
    for i in range(steps):
        u = (i + 0.5) * dr
        dp = 4.0 * (u ** 2) * math.exp(-2.0 * u) * dr
        total_prob += dp
        mean_u += u * dp
        for cap in checkpoints:
            if u <= cap:
                checkpoints[cap] += dp

    print()
    print("Hydrogen 1s probability cloud p(r) = (1/(pi*a^3)) * exp(-2r/a):")
    print(f"  Integral over all space [0, 15a]: {total_prob:.6f}  (exact = 1.000000)")
    print(f"  Most probable radius r_mp = 1.000 a  |  Mean radius <r> = {mean_u:.4f} a (exact = 1.5a)")
    for cap, prob in checkpoints.items():
        print(f"  P(r <= {cap:.0f}a) = {prob * 100:6.2f}%")
    print("=" * 74)


if __name__ == "__main__":
    experiment_1_thirty_penny_box()
    experiment_2_random_walk_gaussian()
    experiment_3_uncertainty_and_hydrogen_cloud()
