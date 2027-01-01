#!/usr/bin/env python3
"""
Day 31 Lab: Weak Random Sources, Min-Entropy & Seeded Randomness Extractors
Based on Avi Wigderson, Mathematics and Computation (2019), Ch. 9 Intro & Section 9.1 (pp. 97-100).

Run with:
    python3 day-31-ch09-min-entropy-and-extractors.py
"""

from __future__ import annotations

import math
import random
from typing import Callable, List, Sequence


# ---------------------------------------------------------------------------
# 1. Von Neumann Biased-Coin Purifier (and where it breaks)
# ---------------------------------------------------------------------------
def von_neumann_extract(bits: Sequence[int]) -> List[int]:
    """Pair bits left-to-right: drop 00/11, map 01 -> 0 and 10 -> 1."""
    out: List[int] = []
    for i in range(0, len(bits) - 1, 2):
        a, b = bits[i], bits[i + 1]
        if a == 0 and b == 1:
            out.append(0)
        elif a == 1 and b == 0:
            out.append(1)
    return out


def demo_von_neumann(rng: random.Random) -> None:
    print("=== 1. Von Neumann Purifier: Identical Bias vs. Alternating Biases ===")
    n_bits = 40_000

    # Source 1: Identical unknown bias p = 0.80
    same_bias = [1 if rng.random() < 0.80 else 0 for _ in range(n_bits)]
    purified_same = von_neumann_extract(same_bias)
    print(
        f"Identical bias (p=0.80): raw P(1)={sum(same_bias)/n_bits:.4f} -> "
        f"purified P(1)={sum(purified_same)/len(purified_same):.4f} "
        f"(extracted {len(purified_same)} bits)"
    )

    # Source 2: Different biases per position (even=0.80, odd=0.20)
    alt_bias = [
        1 if rng.random() < (0.80 if i % 2 == 0 else 0.20) else 0
        for i in range(n_bits)
    ]
    purified_alt = von_neumann_extract(alt_bias)
    print(
        f"Alternating bias (0.80/0.20): raw P(1)={sum(alt_bias)/n_bits:.4f} -> "
        f"purified P(1)={sum(purified_alt)/len(purified_alt):.4f}  <-- BREAKS!"
    )
    print()


# ---------------------------------------------------------------------------
# 2. Shannon Entropy vs. Min-Entropy (The Spike Trap)
# ---------------------------------------------------------------------------
def shannon_entropy(probs: Sequence[float]) -> float:
    return -sum(p * math.log2(p) for p in probs if p > 0.0)


def min_entropy(probs: Sequence[float]) -> float:
    return -math.log2(max(probs))


def demo_entropy_gap() -> None:
    print("=== 2. The Spike Trap: Shannon Entropy vs. Min-Entropy (n = 8 bits) ===")
    n = 8
    size = 1 << n
    for p0 in (1 / size, 0.25, 0.50, 0.80):
        rest = (1.0 - p0) / (size - 1)
        probs = [p0] + [rest] * (size - 1)
        print(
            f"Spike on 0^8 = {p0:5.2f} | Shannon H1 = {shannon_entropy(probs):5.2f} bits | "
            f"Min-Entropy H_inf = {min_entropy(probs):5.2f} bits"
        )
    print()


# ---------------------------------------------------------------------------
# 3. Impossibility of a Single Deterministic Extractor (Even at k = n - 1)
# ---------------------------------------------------------------------------
def adversarial_source_against(f: Callable[[int], int], n: int) -> tuple[int, List[int]]:
    """Construct a flat (n-1)-source on which f is 100% constant."""
    pre0 = [x for x in range(1 << n) if f(x) == 0]
    pre1 = [x for x in range(1 << n) if f(x) == 1]
    if len(pre0) >= len(pre1):
        return 0, pre0
    return 1, pre1


def demo_single_function_impossibility() -> None:
    print("=== 3. Single-Function Impossibility (n = 8, k = n - 1 = 7) ===")
    n = 8
    candidates = {
        "parity(x)": lambda x: x.bit_count() & 1,
        "majority_bit(x)": lambda x: 1 if x.bit_count() >= 4 else 0,
        "sha-like mix": lambda x: ((x * 131 + 17) ^ (x >> 3)) & 1,
    }
    for name, fn in candidates.items():
        const_bit, support = adversarial_source_against(fn, n)
        h_inf = math.log2(len(support))
        unique_outputs = {fn(x) for x in support}
        print(
            f"Rule {name:16s} -> Adversary picks |S|={len(support):3d} (H_inf={h_inf:.2f} >= 7), "
            f"outputs={unique_outputs}, L1 error = 1.000!"
        )
    print()


# ---------------------------------------------------------------------------
# 4. Seeded Toeplitz Extractor & Zero-Coin BPP Majority Emulation
# ---------------------------------------------------------------------------
def toeplitz_extract(sample_int: int, seed_int: int, n: int, r: int) -> int:
    """Universal hash extractor F(seed, z) -> r bits via binary Toeplitz matrix."""
    out = 0
    mask = (1 << n) - 1
    for row in range(r):
        row_vec = (seed_int >> row) & mask
        bit = (sample_int & row_vec).bit_count() & 1
        out = (out << 1) | bit
    return out


def l1_distance_to_uniform(
    support: Sequence[int], seed: int, n: int, r: int
) -> float:
    """Exact L1 distance |f_seed(D) - U_r|_1 for a flat k-source D."""
    counts = [0] * (1 << r)
    for z in support:
        counts[toeplitz_extract(z, seed, n, r)] += 1
    m = len(support)
    u = 1.0 / (1 << r)
    return sum(abs(c / m - u) for c in counts)


def demo_seeded_extractor_and_bpp(rng: random.Random) -> None:
    print("=== 4. Seeded Extractor & Zero-Coin BPP Majority Emulation ===")
    n, k, r = 10, 6, 3  # n=10 bits, min-entropy k=6 (|S|=64), output r=3 bits
    eps = 0.25

    # Construct 3 distinct adversarial flat k-sources (each |S| = 2^6 = 64)
    leaked_key = [(0b1011 << 6) | i for i in range(64)]  # 4 bits leaked/fixed
    low_weight = [z for z in range(1 << n) if z.bit_count() <= 3][:64]
    random_subset = rng.sample(range(1 << n), 64)

    sources = {
        "Leaked Key (4 fixed bits)": leaked_key,
        "Low-Weight Biased Source": low_weight,
        "Random 64-Subset Source": random_subset,
    }

    # Family of t = 64 explicit seeds (only log2(64) = 6 seed bits!)
    t = 64
    seeds = [((i * 757 + 193) & ((1 << (n + r - 1)) - 1)) | 1 for i in range(t)]

    # Toy BPP algorithm A(y): errs on 1 out of 8 uniform 3-bit strings (base error = 1/8 <= 1/5)
    def bpp_algorithm_correct(y: int) -> bool:
        return y != 0  # fails only when y == 000

    for label, support in sources.items():
        l1_vals = [l1_distance_to_uniform(support, s, n, r) for s in seeds]
        bad_seeds = sum(1 for d in l1_vals if d > eps)
        avg_l1 = sum(l1_vals) / t

        # Zero-coin BPP emulation: draw ONE sample z ~ D, run ALL t seeds, majority vote
        trials = 2_000
        maj_errors = 0
        for _ in range(trials):
            z = rng.choice(support)
            correct_votes = sum(
                1 for s in seeds if bpp_algorithm_correct(toeplitz_extract(z, s, n, r))
            )
            if correct_votes <= t // 2:
                maj_errors += 1

        print(
            f"{label:26s} | bad seeds (L1>{eps:.2f}): {bad_seeds:2d}/{t} "
            f"| avg L1={avg_l1:.3f} | BPP maj err={maj_errors/trials:.4f}"
        )


def main() -> None:
    rng = random.Random(31)
    demo_von_neumann(rng)
    demo_entropy_gap()
    demo_single_function_impossibility()
    demo_seeded_extractor_and_bpp(rng)


if __name__ == "__main__":
    main()
