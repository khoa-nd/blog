#!/usr/bin/env python3
"""
Day 05 Hands-On Physics Lab: Time and Distance
Companion to The Feynman Lectures on Physics, Vol. I, Ch. 5.

Three standard-library experiments illustrating Feynman's core themes:
  1. Galileo's Inclined Trough & Pulse Clock (§5-1):
     Verifies d proportional to t^2 (1, 4, 9, 16) and odd-integer step ratios
     (1, 3, 5, 7), and shows how irregular pulse jitter affects timing.
  2. Radioactive Clocks for Long Times (§5-4):
     Solves (1/2)^(t/T) = B/A for Carbon-14 organic dating (T = 5,000 yr)
     and Uranium-to-Lead geological dating (~4.5 billion years).
  3. Nuclear Cross-Section Monte Carlo & Footnote 1 Correction (§5-7):
     Fires high-energy beam particles through a slab of N nuclei over area A,
     comparing Feynman's thin-slab estimate r = sqrt((A/(N*pi)) * (n1-n2)/n1)
     against the exact overlap-corrected Beer-Lambert law when nuclei overlap.
"""

import math
import random


def experiment_1_galileo_inclined_trough(accel: float = 0.40, beats: int = 5) -> None:
    print("=" * 72)
    print("EXPERIMENT 1: Galileo's Inclined Trough (d ~ t^2 & Pulse Jitter)")
    print("=" * 72)
    rng = random.Random(42)

    print(f"{'Beat n':>6} | {'Ideal t (s)':>11} | {'d_ideal (m)':>11} | {'Ratio d/d1':>10} | {'Pulse-jitter d (m)':>18}")
    print("-" * 72)

    d1 = 0.5 * accel * (1.0 ** 2)
    t_pulse = 0.0
    for n in range(1, beats + 1):
        t_ideal = float(n)
        d_ideal = 0.5 * accel * (t_ideal ** 2)
        # Simulate ~4% human pulse irregularity per beat
        t_pulse += 1.0 + rng.gauss(0.0, 0.04)
        d_pulse = 0.5 * accel * (t_pulse ** 2)
        print(f"{n:>6d} | {t_ideal:>11.2f} | {d_ideal:>11.3f} | {d_ideal / d1:>10.2f} | {d_pulse:>18.3f}")

    # Odd-number intervals traveled between consecutive beats: 1, 3, 5, 7, ...
    steps = [((n ** 2) - ((n - 1) ** 2)) for n in range(1, beats + 1)]
    print("-" * 72)
    print(f"Consecutive-beat distance increments (in units of d1): {steps}\n")


def radioactive_age(fraction_remaining: float, half_life_years: float) -> float:
    """Solve (1/2)^(t/T) = B/A for age t."""
    if not (0.0 < fraction_remaining <= 1.0):
        raise ValueError("fraction_remaining must be in (0, 1].")
    return -half_life_years * math.log2(fraction_remaining)


def experiment_2_radioactive_clocks() -> None:
    print("=" * 72)
    print("EXPERIMENT 2: Radioactive Clocks — (1/2)^(t/T) = B/A")
    print("=" * 72)

    # Carbon-14 dating (Feynman uses T ~ 5,000 years; detectable to ~20 half-lives)
    c14_half_life = 5000.0
    for label, frac in [("Ancient campfire wood (1/8 left)", 1 / 8),
                        ("Ice-Age bone (1/16 left)", 1 / 16),
                        ("Feynman 20-half-life limit (2^-20)", 2 ** -20)]:
        age = radioactive_age(frac, c14_half_life)
        print(f"C-14  | {label:<38} -> age = {age:>10,.0f} yr")

    # Uranium-238 -> Lead-206 dating of Earth / meteorites (T = 4.468e9 yr)
    u238_half_life = 4.468e9
    # If half of original U-238 remains -> 1 half-life (~4.5 billion yr)
    earth_frac = 0.498
    earth_age = radioactive_age(earth_frac, u238_half_life)
    print(f"U-238 | {'Earth/meteorite ratio (B/A = 0.498)':<38} -> age = {earth_age / 1e9:>9.2f} billion yr\n")


def experiment_3_nuclear_cross_section(
    true_radius_fm: float = 3.0,
    n_beam: int = 40_000,
) -> None:
    """
    Simulate high-energy beam particles passing through a slab of N nuclei
    across area A (1 fm = 1e-15 m). Compare thin-slab and overlap-corrected radii.
    """
    print("=" * 72)
    print("EXPERIMENT 3: Nuclear Cross-Section & Footnote 1 Overlap Correction")
    print("=" * 72)
    rng = random.Random(7)
    box_side_fm = 200.0
    area = box_side_fm ** 2
    true_sigma = math.pi * (true_radius_fm ** 2)

    print(f"True nuclear radius r = {true_radius_fm:.2f} fm  (sigma = {true_sigma:.2f} fm^2)")
    print(f"{'Regime':<16} | {'Nuclei N':>8} | {'(n1-n2)/n1':>10} | {'r_thin (fm)':>11} | {'r_exact (fm)':>12}")
    print("-" * 72)

    for regime, n_nuclei in [("Thin (Ch.5 §5-7)", 40), ("Medium", 250), ("Thick (Footnote 1)", 900)]:
        # Place N nuclei uniformly in A = 200 x 200 fm^2
        nuclei = [(rng.uniform(0, box_side_fm), rng.uniform(0, box_side_fm)) for _ in range(n_nuclei)]
        r2 = true_radius_fm ** 2
        hits = 0
        for _ in range(n_beam):
            bx = rng.uniform(0, box_side_fm)
            by = rng.uniform(0, box_side_fm)
            # Check if beam particle strikes any nucleus along its straight line
            for nx, ny in nuclei:
                if (bx - nx) ** 2 + (by - ny) ** 2 <= r2:
                    hits += 1
                    break

        n2 = n_beam - hits
        frac_blocked = hits / n_beam
        # Feynman's thin-slab formula: pi*r^2 = (A/N) * (n1 - n2)/n1
        sigma_thin = (area / n_nuclei) * frac_blocked
        r_thin = math.sqrt(sigma_thin / math.pi)
        # Overlap-corrected Beer-Lambert formula: n2/n1 = exp(-N*sigma/A)
        sigma_exact = -(area / n_nuclei) * math.log(n2 / n_beam)
        r_exact = math.sqrt(sigma_exact / math.pi)
        print(f"{regime:<16} | {n_nuclei:>8d} | {frac_blocked:>10.3f} | {r_thin:>11.2f} | {r_exact:>12.2f}")

    print("-" * 72)
    print("Notice: When (n1-n2)/n1 << 1, thin formula recovers r ~ 3.00 fm;")
    print("at high coverage, front nuclei obscure back nuclei (Footnote 1)!\n")


if __name__ == "__main__":
    experiment_1_galileo_inclined_trough()
    experiment_2_radioactive_clocks()
    experiment_3_nuclear_cross_section()
