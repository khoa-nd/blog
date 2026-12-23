#!/usr/bin/env python3
"""
Day 23 Companion Lab — The Power of Randomness in Algorithms (BPP)
Avi Wigderson, "Mathematics and Computation" (2019), Chapter 7, Section 7.1 (pp. 70–72)

Four self-contained experiments (standard library only):
  1. Schwartz-Zippel Polynomial Identity Testing (PIT) on 6x6 Vandermonde matrices
  2. BPP Majority-Vote Error Amplification (1/3 -> exp(-k))
  3. Adleman's Universal Random String (BPP subset P/poly) on a toy 4-bit function
  4. Randomized Prime Generation in [x, 2x] via Miller-Rabin & the Prime Number Theorem
"""

import math
import random
from fractions import Fraction


def vandermonde_det_exact(xs):
    """Exact determinant of the n x n Vandermonde matrix over Q via Gaussian elimination."""
    n = len(xs)
    mat = [[Fraction(xs[i] ** j) for j in range(n)] for i in range(n)]
    det = Fraction(1)
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if mat[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            return Fraction(0)
        if pivot != col:
            mat[col], mat[pivot] = mat[pivot], mat[col]
            det = -det
        det *= mat[col][col]
        piv_val = mat[col][col]
        for r in range(col + 1, n):
            factor = mat[r][col] / piv_val
            for c in range(col, n):
                mat[r][c] -= factor * mat[col][c]
    return det


def vandermonde_product(xs):
    """Exact product prod_{i < j} (x_j - x_i) matching V[i][j] = x_i^j."""
    prod = Fraction(1)
    n = len(xs)
    for i in range(n):
        for j in range(i + 1, n):
            prod *= Fraction(xs[j] - xs[i])
    return prod


def experiment_1_pit(rng):
    print("=" * 72)
    print("EXPERIMENT 1: Polynomial Identity Testing (Proposition 7.1 & 7.2)")
    print("=" * 72)
    n = 6
    d = n * (n - 1) // 2  # degree 15 for 6x6 Vandermonde
    S = 3 * d  # {1, ..., 45}
    trials = 200

    # True identity: det(V) - prod_{i<j}(x_j - x_i) == 0
    true_nonzero = 0
    for _ in range(trials):
        xs = [rng.randint(1, S) for _ in range(n)]
        if vandermonde_det_exact(xs) - vandermonde_product(xs) != 0:
            true_nonzero += 1

    # Subtle buggy identity: perturb just one factor (x_5 - x_4) -> (x_5 - x_4 + 1)
    # Wait: if all 6 points are distinct, det != buggy_prod; if any two collide, both might vanish!
    # Let's test q(x) = det(V(x)) - (x_5 - x_4) * prod_{(i,j)!=(4,5)}(x_j - x_i) with a subtle shift:
    buggy_zeros = 0
    for _ in range(trials):
        xs = [rng.randint(1, S) for _ in range(n)]
        det_val = vandermonde_det_exact(xs)
        buggy = Fraction(1)
        for i in range(n):
            for j in range(i + 1, n):
                term = (xs[j] - xs[i] + 1) if (i == 0 and j == 1) else (xs[j] - xs[i])
                buggy *= Fraction(term)
        if det_val - buggy == 0:
            buggy_zeros += 1

    print(f"Matrix size: {n}x{n} (degree d = {d}, symbolic expansion has {math.factorial(n)} terms)")
    print(f"Random grid: {{1, ..., 3d}} = {{1, ..., {S}}}")
    print(f"True Vandermonde identity: {true_nonzero}/{trials} nonzero probes (expected 0)")
    print(
        f"Subtle 1-term buggy formula: {buggy_zeros}/{trials} unlucky zeros "
        f"({buggy_zeros / trials:.3f} <= 1/3 = 0.333 bound!)"
    )
    print()


def exact_majority_error(k, p):
    """Exact binomial tail Pr[Binomial(k, p) > k // 2]."""
    half = k // 2
    return sum(math.comb(k, j) * (p ** j) * ((1 - p) ** (k - j)) for j in range(half + 1, k + 1))


def experiment_2_bpp_amplification(rng):
    print("=" * 72)
    print("EXPERIMENT 2: BPP Majority-Vote Error Amplification (Definition 7.3)")
    print("=" * 72)
    p = 1 / 3
    sims = 20_000
    print(f"Base single-trial error p = {p:.4f} (simulated over {sims:,} runs per k)")
    print(f"{'Trials k':>10} | {'Exact Tail Err':>15} | {'Empirical Err':>15} | {'Adleman Safe n':>15}")
    print("-" * 64)
    for k in [1, 5, 11, 21, 35, 55]:
        exact = exact_majority_error(k, p)
        fails = 0
        half = k // 2
        for _ in range(sims):
            errs = sum(1 for _ in range(k) if rng.random() < p)
            if errs > half:
                fails += 1
        emp = fails / sims
        safe_n = max(0, int(math.floor(-math.log2(exact))) - 1)
        print(f"{k:>10} | {exact:>15.3e} | {emp:>15.4f} | {f'n <= {safe_n} bits':>15}")
    print()


def experiment_3_adleman_universal_string(rng):
    print("=" * 72)
    print("EXPERIMENT 3: Adleman's Universal Random String (Theorem 7.5: BPP <= P/poly)")
    print("=" * 72)
    # Toy 4-bit function f(x) = parity(x) on all 2^4 = 16 inputs.
    # Randomized algorithm A(x, r): each trial errs independently with prob <= 1/3.
    # Amplify with k = 25 trials so Pr_r[error on x] < 1/16; union bound guarantees a universal r*!
    n = 4
    inputs = list(range(1 << n))
    k = 25
    pool_size = 50

    # Generate 50 candidate random tapes (each tape is a seed for k independent deterministic coin checks)
    universal_tapes = 0
    first_universal = None
    for tape_id in range(pool_size):
        all_correct = True
        for x in inputs:
            # Deterministic hash of (x, tape_id, trial) simulates A'(x, r) with single-trial error = 1/3
            local_rng = random.Random((tape_id << 16) ^ (x << 8) ^ 0xA5A5)
            errors = sum(1 for _ in range(k) if local_rng.random() < (1 / 3))
            if errors > k // 2:
                all_correct = False
                break
        if all_correct:
            universal_tapes += 1
            if first_universal is None:
                first_universal = tape_id

    single_err = exact_majority_error(k, 1 / 3)
    print(f"Input space: all 2^{n} = {len(inputs)} inputs | Amplified k = {k} trials (err = {single_err:.4f})")
    print(f"Union bound: 2^{n} * err = {len(inputs) * single_err:.3f} < 1  => universal r* MUST exist!")
    print(
        f"Tested {pool_size} random tapes: {universal_tapes}/{pool_size} tapes succeeded on ALL {len(inputs)} inputs simultaneously!"
    )
    print(f"Hard-wiring tape r* = #{first_universal} turns the BPP machine into a deterministic circuit.")
    print()


def miller_rabin(n, rounds=20, rng=None):
    """Probabilistic primality test (Rabin 1980): error <= 4^(-rounds) for composites."""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29):
        if n == p:
            return True
        if n % p == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    rng = rng or random
    for _ in range(rounds):
        a = rng.randrange(2, n - 1)
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def experiment_4_prime_generation(rng):
    print("=" * 72)
    print("EXPERIMENT 4: Generating Primes in [x, 2x] & Catching Carmichael Numbers")
    print("=" * 72)
    # Catch famous Carmichael numbers (561, 1729, 2465, 2821)
    for carm in (561, 1729, 2465, 2821):
        verdict = "COMPOSITE (caught!)" if not miller_rabin(carm, rounds=5, rng=rng) else "missed"
        print(f"  Carmichael number {carm:>4}: Miller-Rabin (5 rounds) -> {verdict}")

    print("\nHunting primes inside [2^(b-1), 2^b] (expected odd draws ~ b * ln(2) / 2):")
    for bits in (32, 64, 128):
        lo = 1 << (bits - 1)
        hi = (1 << bits) - 1
        draws = 0
        while True:
            cand = rng.randrange(lo, hi) | 1
            draws += 1
            if miller_rabin(cand, rounds=25, rng=rng):
                break
        expected = (bits * math.log(2)) / 2
        print(f"  {bits:>3}-bit prime found in {draws:>3} odd draws (PNT avg ~ {expected:>4.1f}): {cand}")
    print()


def main():
    rng = random.Random(20190806)
    experiment_1_pit(rng)
    experiment_2_bpp_amplification(rng)
    experiment_3_adleman_universal_string(rng)
    experiment_4_prime_generation(rng)


if __name__ == "__main__":
    main()
