#!/usr/bin/env python3
"""
Day 30 Lab: Structure vs. Pseudo-Randomness (Wigderson, Ch. 8, §8.8)
====================================================================
Demonstrates two core engines from §8.8 using pure Python standard library:

1. Trevisan-Tulsiani-Vadhan (TTV) Greedy Decomposition (Theorem 8.12):
   Decomposes an edge-weighted adjacency function g: V x V -> [-1, 1]
   (a graph with planted communities + random noise) into:
       g = s + e
   where s is a linear combination of at most 1/eps^2 cut test functions
   (Frieze-Kannan weak regularity) and e is (eps, F)-pseudo-random.

2. Roth's 3-AP Fourier Dichotomy on Z_p:
   Compares a structured subset vs. a pseudo-random subset of Z_101:
   - Small non-trivial Fourier bias => 3-AP count closely matches delta^3 * N^2.
   - Large Fourier bias => subset clusters in a periodic pattern (density increment).

Run:
    python3 day-30-ch08-structure-vs-pseudorandomness.py
"""

import cmath
import math
import random


def inner_product(a: list[float], b: list[float]) -> float:
    """Uniform expectation E_x[a(x) * b(x)]."""
    return sum(x * y for x, y in zip(a, b)) / len(a)


def energy(v: list[float]) -> float:
    """L2 energy E_x[v(x)^2]."""
    return inner_product(v, v)


def build_planted_graph(n: int, seed: int = 42) -> list[float]:
    """
    Create an n x n graph function g in {-1, +1} with two dense communities
    plus random noise flips, flattened to length n*n.
    """
    rng = random.Random(seed)
    g = [-1.0] * (n * n)
    half = n // 2
    for i in range(n):
        for j in range(i + 1, n):
            same_block = (i < half and j < half) or (i >= half and j >= half)
            prob_edge = 0.78 if same_block else 0.22
            val = 1.0 if rng.random() < prob_edge else -1.0
            g[i * n + j] = val
            g[j * n + i] = val
    return g


def build_cut_dictionary(n: int, num_cuts: int = 60, seed: int = 7) -> list[tuple[str, list[float]]]:
    """
    Build a non-orthogonal test family F of cut indicator functions f_{S,T}: V x V -> {0, 1}
    including planted-like splits and random subsets S, T.
    """
    rng = random.Random(seed)
    tests: list[tuple[str, list[float]]] = []
    half = n // 2

    def make_cut(S: set[int], T: set[int]) -> list[float]:
        vec = [0.0] * (n * n)
        for i in S:
            base = i * n
            for j in T:
                vec[base + j] = 1.0
        return vec

    # Structured candidate cuts (e.g., halves, quarters)
    A = set(range(0, half))
    B = set(range(half, n))
    tests.append(("Block A x A", make_cut(A, A)))
    tests.append(("Block B x B", make_cut(B, B)))
    tests.append(("Cross A x B", make_cut(A, B)))
    tests.append(("Cross B x A", make_cut(B, A)))
    tests.append(("All V x V", make_cut(set(range(n)), set(range(n)))))

    # Plus random rectangular cuts to form a rich non-orthogonal family F
    for k in range(num_cuts):
        S = {i for i in range(n) if rng.random() < 0.5}
        T = {j for j in range(n) if rng.random() < 0.5}
        if S and T:
            tests.append((f"RandCut-{k+1}", make_cut(S, T)))
    return tests


def ttv_greedy_decompose(
    g: list[float],
    tests: list[tuple[str, list[float]]],
    eps: float = 0.08,
) -> tuple[list[float], list[float], list[tuple[str, float, float]]]:
    """
    Greedy Energy-Increment / TTV decomposition (Theorem 8.12):
    Repeatedly find f in F with |<f, g - s>| >= eps and project residual onto f.
    Guaranteed to halt in <= 1 / eps^2 steps because energy drops by >= eps^2 per step.
    """
    m = len(g)
    s = [0.0] * m
    e = g[:]
    history: list[tuple[str, float, float]] = []
    max_steps = int(math.ceil(1.0 / (eps * eps))) + 5

    for _ in range(max_steps):
        best_name = ""
        best_vec: list[float] | None = None
        best_corr = 0.0

        for name, f in tests:
            c = inner_product(f, e)
            if abs(c) > abs(best_corr):
                best_corr = c
                best_name = name
                best_vec = f

        if abs(best_corr) < eps or best_vec is None:
            break

        # Exact projection step: alpha = <f, e> / <f, f> guarantees energy drop >= <f, e>^2 >= eps^2
        f_norm2 = energy(best_vec)
        alpha = best_corr / f_norm2
        for idx in range(m):
            delta = alpha * best_vec[idx]
            s[idx] += delta
            e[idx] -= delta
        history.append((best_name, best_corr, energy(e)))

    return s, e, history


def analyze_3ap_fourier(subset: set[int], n: int) -> dict[str, float]:
    """
    Count non-trivial 3-term arithmetic progressions (a, a+d, a+2d) mod n
    and compute maximum non-trivial Fourier coefficient of 1_A on Z_n.
    """
    delta = len(subset) / n
    ap3_count = 0
    for a in subset:
        for d in range(1, n):
            if (a + d) % n in subset and (a + 2 * d) % n in subset:
                ap3_count += 1

    # Non-trivial Fourier coefficients: c_r = (1/n) * sum_{x in A} exp(-2*pi*i*r*x / n)
    max_fourier = 0.0
    max_freq = 0
    for r in range(1, n):
        val = sum(cmath.exp(-2j * math.pi * r * x / n) for x in subset) / n
        mag = abs(val)
        if mag > max_fourier:
            max_fourier = mag
            max_freq = r

    expected_random = (delta ** 3) * n * (n - 1)
    return {
        "density": delta,
        "ap3_actual": ap3_count,
        "ap3_random_expected": expected_random,
        "max_fourier": max_fourier,
        "dominant_freq": max_freq,
    }


def main() -> None:
    print("=== 1. TTV Greedy Decomposition (Frieze-Kannan Weak Regularity) ===")
    n = 24
    eps = 0.08
    g = build_planted_graph(n, seed=42)
    tests = build_cut_dictionary(n, num_cuts=60, seed=7)
    init_e = energy(g)

    s, e, history = ttv_greedy_decompose(g, tests, eps=eps)
    max_rem_corr = max(abs(inner_product(f, e)) for _, f in tests)

    print(f"Graph vertices n = {n} ({n*n} pairs), tolerance eps = {eps}")
    print(f"Theoretical step ceiling 1/eps^2 = {1.0/(eps*eps):.1f} | Initial energy E[g^2] = {init_e:.4f}")
    print(f"Greedy steps taken: {len(history)}")
    for step, (name, corr, rem_e) in enumerate(history, start=1):
        print(f"  Step {step:2d}: picked {name:<12s} | corr = {corr:+.4f} | residual energy = {rem_e:.4f}")
    print(f"Final max |<f, e>| over all {len(tests)} cut tests = {max_rem_corr:.4f} (<= eps = {eps})")
    assert max_rem_corr < eps + 1e-9, "Residual should be (eps, F)-pseudo-random!"
    assert len(history) <= int(1.0 / (eps * eps)) + 1, "Must halt within 1/eps^2 steps!"

    print("\n=== 2. Roth's 3-AP Dichotomy on Z_101 (Structure vs. Pseudo-Randomness) ===")
    p = 101
    rng = random.Random(2026)
    random_set = set(rng.sample(range(p), 40))
    structured_set = set(range(40))  # Contiguous block: huge Fourier spike
    qr_set = {(x * x) % p for x in range(1, p)}  # Quadratic residues (Paley): famously pseudo-random!

    for label, A in [
        ("Random subset (40/101)", random_set),
        ("Paley quadratic residues (50/101)", qr_set),
        ("Contiguous interval [0..39] (40/101)", structured_set),
    ]:
        stats = analyze_3ap_fourier(A, p)
        ratio = stats["ap3_actual"] / stats["ap3_random_expected"]
        regime = "PSEUDO-RANDOM" if stats["max_fourier"] < 0.13 else "STRUCTURED (Fourier spike!)"
        print(
            f"- {label:<37s} | delta={stats['density']:.3f} | "
            f"3-APs={stats['ap3_actual']:4d} (rnd~{stats['ap3_random_expected']:6.1f}, ratio={ratio:.2f}x) | "
            f"max|c_r|={stats['max_fourier']:.3f} (r={stats['dominant_freq']}) -> {regime}"
        )


if __name__ == "__main__":
    main()
