#!/usr/bin/env python3
"""
Day 32 Lab: Explicit & Deterministic Randomness Extractors (Ch. 9, §§9.2–9.3)
Book: Avi Wigderson, "Mathematics and Computation" (2019), pp. 100–102

Experiments:
  1. Expander-Walk Proto-Extractor & Error Amplifier (Theorems 9.7 & 9.8):
     Compare random-bit cost and tail error of independent sampling vs. a
     correlated walk on an explicit 16-regular Margulis-Gabber-Galil expander
     (built from invertible affine shears on Z_m x Z_m).
  2. Trevisan's Extractor Idea (PRG-to-Extractor Truth-Table Flip, §9.2):
     Treat a weak source sample x as a polynomial over GF(16), evaluate it
     on overlapping subsets of a short seed (combinatorial design), and
     verify how near-uniform output bits emerge from a biased source.
  3. Deterministic Two-Source Extractor (Chor-Goldreich Inner Product, §9.3):
     Extract an almost-unbiased bit with ZERO random seed from two independent
     even-parity weak sources—and watch it fail completely when Y = X.
"""

import math
import random
from collections import Counter


# ---------------------------------------------------------------------------
# 1. Explicit 16-Regular Expander Walk Sampler & Error Amplifier (Thm 9.7-9.8)
# ---------------------------------------------------------------------------

def gabber_galil_8(u: int, v: int, m: int) -> list[tuple[int, int]]:
    """8-regular symmetric Gabber-Galil expander neighbors on Z_m x Z_m."""
    return [
        ((u + 2 * v) % m, v),
        ((u - 2 * v) % m, v),
        ((u + 2 * v + 1) % m, v),
        ((u - 2 * v - 1) % m, v),
        (u, (v + 2 * u) % m),
        (u, (v - 2 * u) % m),
        (u, (v + 2 * u + 1) % m),
        (u, (v - 2 * u - 1) % m),
    ]


def margulis_neighbors_16(u: int, v: int, m: int) -> list[tuple[int, int]]:
    """
    Explicit 16-regular symmetric expander on Z_m x Z_m:
    4 horizontal shears composed with 4 vertical shears (16 exact bijections,
    4 bits per step, strictly uniform stationary distribution).
    """
    h_steps = [
        ((u + 2 * v) % m, v),
        ((u - 2 * v) % m, v),
        ((u + 2 * v + 1) % m, v),
        ((u - 2 * v - 1) % m, v),
    ]
    nbrs = []
    for a, b in h_steps:
        nbrs.extend([
            (a, (b + 2 * a) % m),
            (a, (b - 2 * a) % m),
            (a, (b + 2 * a + 1) % m),
            (a, (b - 2 * a - 1) % m),
        ])
    return nbrs


def run_expander_error_amplification(m: int = 32, t: int = 25, trials: int = 5000, seed: int = 42):
    """
    Amplify a BPP algorithm with 1/3 error on 2^r = m^2 = 1024 random strings
    (r = 10 bits) via majority vote over t samples:
      - Independent samples: uses r * t = 250 bits
      - Expander walk (G_r): uses only r + 4*(t - 1) = 106 bits
      - 1D Cycle walk (bad): uses r + (t - 1) = 34 bits (trapped in cluster!)
    """
    rng = random.Random(seed)
    n_verts = m * m
    r = int(math.log2(n_verts))  # r = 10 bits

    # Contiguous bad witness region B of size ~1/3 to stress mixing speed
    bad_set = set(range(n_verts // 3))

    def to_id(u: int, v: int) -> int:
        return u * m + v

    def from_id(idx: int) -> tuple[int, int]:
        return divmod(idx, m)

    adj = [
        [to_id(nu, nv) for (nu, nv) in margulis_neighbors_16(*from_id(i), m)]
        for i in range(n_verts)
    ]

    err_indep = err_exp = err_cycle = 0
    for _ in range(trials):
        # A. Independent sampling (r * t bits)
        if sum(1 for _ in range(t) if rng.randrange(n_verts) in bad_set) > t // 2:
            err_indep += 1

        # B. 16-regular Expander walk (r + 4*(t-1) bits)
        v = rng.randrange(n_verts)
        hits_e = 1 if v in bad_set else 0
        for _ in range(t - 1):
            v = adj[v][rng.randrange(16)]
            if v in bad_set:
                hits_e += 1
        if hits_e > t // 2:
            err_exp += 1

        # C. 1D Cycle walk (poor expansion — slow mixing)
        c = rng.randrange(n_verts)
        hits_c = 1 if c in bad_set else 0
        for _ in range(t - 1):
            c = (c + rng.choice((-1, 1))) % n_verts
            if c in bad_set:
                hits_c += 1
        if hits_c > t // 2:
            err_cycle += 1

    indep_bits = r * t
    exp_bits = r + 4 * (t - 1)
    cyc_bits = r + (t - 1)

    print("=" * 74)
    print(f"1. EXPANDER-WALK PROTO-EXTRACTOR & AMPLIFIER (r={r}, t={t}, trials={trials})")
    print("=" * 74)
    print(f"  Method               | Random Bits | Majority-Vote Error | Bit Savings")
    print(f"  ---------------------+-------------+---------------------+------------")
    print(f"  Independent Samples  | {indep_bits:7d} bit | {err_indep/trials:18.4%} | baseline")
    print(f"  Expander Walk (G_r)  | {exp_bits:7d} bit | {err_exp/trials:18.4%} | {indep_bits/exp_bits:.2f}x fewer")
    print(f"  1D Cycle Walk (bad)  | {cyc_bits:7d} bit | {err_cycle/trials:18.4%} | slow mixing!")
    print()


# ---------------------------------------------------------------------------
# 2. Trevisan-Style Extractor over GF(16) (Truth-Table Flip, §9.2)
# ---------------------------------------------------------------------------

def gf16_mul(a: int, b: int) -> int:
    """Multiply elements in GF(2^4) modulo x^4 + x + 1 (0b10011)."""
    res = 0
    for _ in range(4):
        if b & 1:
            res ^= a
        hi = a & 8
        a = (a << 1) & 15
        if hi:
            a ^= 0b0011
        b >>= 1
    return res


def trevisan_gf16_extract(x_int: int, seed_int: int) -> int:
    """
    Toy Trevisan extractor (n = 16 bits -> r = 3 bits, seed d = 6 bits):
      1. View weak source x (16 bits) as four GF(16) coefficients c0..c3 of
         a degree-3 polynomial P_x(a) over GF(16).
      2. Encode P_x into a 16-entry binary truth table g_x(a) = parity(P_x(a)).
      3. Slice the 6-bit seed y via a combinatorial design (3 subsets of size 4
         with pairwise overlap 2): S_1=(0,1,2,3), S_2=(2,3,4,5), S_3=(0,1,4,5).
      4. Output the 3 bits (g_x(y|_{S_1}), g_x(y|_{S_2}), g_x(y|_{S_3})).
    """
    c0 = (x_int >> 12) & 15
    c1 = (x_int >> 8) & 15
    c2 = (x_int >> 4) & 15
    c3 = x_int & 15

    design = ((0, 1, 2, 3), (2, 3, 4, 5), (0, 1, 4, 5))
    out = 0
    for subset in design:
        a = 0
        for pos in subset:
            a = (a << 1) | ((seed_int >> pos) & 1)
        # Horner evaluation of P_x(a) in GF(16)
        val = gf16_mul(gf16_mul(gf16_mul(c0, a) ^ c1, a) ^ c2, a) ^ c3
        bit = bin(val).count("1") & 1
        out = (out << 1) | bit
    return out


def run_trevisan_demo():
    """
    Weak 16-bit source with k = 8 bits of min-entropy:
    Top 8 bits are leaked/fixed to 0xA5, only lower 8 bits vary (256 strings).
    """
    support = [(0xA5 << 8) | low for low in range(256)]

    raw_counts = Counter((x >> 13) & 7 for x in support)
    raw_tv = 0.5 * sum(abs(raw_counts[o] / len(support) - 1 / 8) for o in range(8))

    tv_list = []
    for y in range(64):
        counts = Counter(trevisan_gf16_extract(x, y) for x in support)
        tv = 0.5 * sum(abs(counts[o] / len(support) - 1 / 8) for o in range(8))
        tv_list.append((tv, y))

    avg_tv = sum(tv for tv, _ in tv_list) / len(tv_list)
    good_seeds = sum(1 for tv, _ in tv_list if tv <= 0.05)
    best_tv, best_y = min(tv_list)

    print("=" * 74)
    print("2. TREVISAN TRUTH-TABLE EXTRACTOR OVER GF(16) (n=16, k=8 -> r=3 bits)")
    print("=" * 74)
    print(f"  Raw top 3 bits TV distance from uniform U_3   : {raw_tv:.4f} (leaked & fixed!)")
    print(f"  Avg TV distance across all 64 seeds           : {avg_tv:.4f}")
    print(f"  Seeds achieving TV <= 0.05 (nearly uniform)   : {good_seeds} / 64 ({good_seeds/64:.1%})")
    print(f"  Best seed y={best_y:06b} TV distance from U_3         : {best_tv:.4f}")
    print()


# ---------------------------------------------------------------------------
# 3. Deterministic Two-Source Extractor: Chor-Goldreich Inner Product (§9.3)
# ---------------------------------------------------------------------------

def inner_product_mod2(x: int, y: int) -> int:
    return bin(x & y).count("1") & 1


def run_two_source_demo(n: int = 12, k1: int = 8, k2: int = 8, samples: int = 12000, seed: int = 99):
    """
    Chor-Goldreich [CG88]: For two INDEPENDENT n-bit sources X, Y with
    k1 + k2 > n, Ext(X, Y) = <X, Y> mod 2 has bias <= 0.5 * 2^((n - k1 - k2)/2)
    with ZERO random seed!
    Here both X and Y are restricted to EVEN Hamming weight + fixed MSB/LSB:
      - If Y = X (no independence): <X, X> mod 2 = popcount(X) mod 2 = 0 ALWAYS!
      - If X, Y are independent:    <X, Y> mod 2 is nearly 50/50!
    """
    rng = random.Random(seed)

    # Source X: even Hamming weight & MSB = 1 (valid k1=8 source of 256 strings)
    pool_x = [z for z in range(1 << n) if (z >> (n - 1)) == 1 and (bin(z).count("1") & 1) == 0]
    rng.shuffle(pool_x)
    src_x = pool_x[: 1 << k1]

    # Source Y: even Hamming weight & LSB = 1 (valid k2=8 source of 256 strings)
    pool_y = [z for z in range(1 << n) if (z & 1) == 1 and (bin(z).count("1") & 1) == 0]
    rng.shuffle(pool_y)
    src_y = pool_y[: 1 << k2]

    ones_indep = sum(
        inner_product_mod2(rng.choice(src_x), rng.choice(src_y))
        for _ in range(samples)
    )
    bias_indep = abs(ones_indep / samples - 0.5)
    theo_bound = 0.5 * (2 ** ((n - k1 - k2) / 2))

    ones_dep = sum(
        inner_product_mod2(x, x)
        for x in (rng.choice(src_x) for _ in range(samples))
    )
    bias_dep = abs(ones_dep / samples - 0.5)

    print("=" * 74)
    print(f"3. SEEDLESS TWO-SOURCE EXTRACTOR: <X, Y> mod 2 (n={n}, k1={k1}, k2={k2})")
    print("=" * 74)
    print(f"  Both sources X, Y have EVEN Hamming weight + fixed MSB/LSB (100% biased)")
    print(f"  Independent <X, Y> mod 2 empirical bias       : {bias_indep:.4f} (theory <= {theo_bound:.4f})")
    print(f"  Dependent   <X, X> mod 2 empirical bias       : {bias_dep:.4f} (100% zeros — total collapse!)")
    print()


if __name__ == "__main__":
    run_expander_error_amplification()
    run_trevisan_demo()
    run_two_source_demo()
