#!/usr/bin/env python3
"""Day 27 Lab: Abstract Pseudo-Randomness, Haystacks & the Riemann Hypothesis.

Explores three pillars from Avi Wigderson's Mathematics and Computation (Ch. 8, §8.1–8.3):
  1. Finding Hay in a Haystack: Paley weak tournaments T_p vs. ranked "needle" tournaments.
  2. The Riemann Hypothesis as a Drunkard's Walk: Mobius sum M(n) = sum_{k<=n} mu(k),
     square-root cancellation vs. fair random walks, and Sarnak zero-entropy correlations.
  3. Weil's Exponential Sum Bound: |sum_{x in F_p} chi(f(x))| <= d * sqrt(p) for nonsquare
     polynomials vs. linear blowup for perfect squares.

Standard library only. Run directly:
    python3 day-27-ch08-haystacks-and-riemann.py
"""
from __future__ import annotations

import itertools
import math
import random


def legendre(a: int, p: int) -> int:
    """Quadratic character chi(a) mod odd prime p in {-1, 0, +1}."""
    m = a % p
    if m == 0:
        return 0
    return 1 if pow(m, (p - 1) // 2, p) == 1 else -1


def paley_tournament(p: int) -> list[list[int]]:
    """Build Paley tournament T_p (requires prime p == 3 mod 4): edge i -> j iff chi(i - j) == 1."""
    assert p % 4 == 3, f"Need p == 3 (mod 4), got {p}"
    return [[1 if legendre(i - j, p) == 1 else 0 for j in range(p)] for i in range(p)]


def ranked_tournament(n: int) -> list[list[int]]:
    """Structured 'needle' tournament: player i beats j whenever i < j."""
    return [[1 if i < j else 0 for j in range(n)] for i in range(n)]


def count_dominating_sets(adj: list[list[int]], w: int) -> int:
    """Count subsets of size w that beat every remaining player."""
    n = len(adj)
    hits = 0
    for group in itertools.combinations(range(n), w):
        group_set = set(group)
        if all(any(adj[u][v] for u in group) for v in range(n) if v not in group_set):
            hits += 1
    return hits


def mobius_sieve(limit: int) -> list[int]:
    """Compute mu(k) for 0 <= k <= limit via a linear-style prime sieve."""
    mu = [1] * (limit + 1)
    mu[0] = 0
    is_prime = [True] * (limit + 1)
    for p in range(2, limit + 1):
        if is_prime[p]:
            for mult in range(p, limit + 1, p):
                is_prime[mult] = False
                mu[mult] *= -1
            p2 = p * p
            for mult in range(p2, limit + 1, p2):
                mu[mult] = 0
    return mu


def run_paley_demo() -> None:
    print("=" * 72)
    print("1. FINDING HAY IN A HAYSTACK: PALEY WEAK TOURNAMENTS (§8.1-8.2)")
    print("=" * 72)
    for p in (7, 11, 19):
        paley = paley_tournament(p)
        needle = ranked_tournament(p)
        dom_paley_2 = count_dominating_sets(paley, 2)
        dom_needle_2 = count_dominating_sets(needle, 2)
        dom_paley_3 = count_dominating_sets(paley, 3) if p >= 11 else None
        extra = f", w=3 doms={dom_paley_3}" if dom_paley_3 is not None else ""
        print(
            f"  p = {p:2d}: Paley T_{p:2d} -> w=2 doms={dom_paley_2:2d} (2-weak={dom_paley_2 == 0}){extra} | "
            f"Ranked needle -> w=2 doms={dom_needle_2}"
        )


def run_mobius_riemann_demo(n_max: int = 10_000) -> None:
    print("\n" + "=" * 72)
    print("2. RIEMANN HYPOTHESIS AS A DRUNKARD'S WALK: M(n) = sum mu(k) (§8.3)")
    print("=" * 72)
    mu = mobius_sieve(n_max)
    rng = random.Random(42)

    m_sum = 0
    r_sum = 0
    checkpoints = {10, 50, 100, 500, 1000, 5000, 10_000}
    max_ratio = 0.0
    print(f"  {'n':>7} | {'M(n)':>7} | {'|M(n)|/sqrt(n)':>14} | {'Random Walk':>11} | {'sqrt(n)':>8}")
    print("  " + "-" * 58)
    for k in range(1, n_max + 1):
        m_sum += mu[k]
        r_sum += rng.choice((-1, 0, 1))
        ratio = abs(m_sum) / math.sqrt(k)
        if ratio > max_ratio:
            max_ratio = ratio
        if k in checkpoints:
            print(f"  {k:7d} | {m_sum:+7d} | {ratio:14.4f} | {r_sum:+11d} | {math.sqrt(k):8.2f}")

    # Sarnak zero-entropy correlation tests: (1/N) * sum_{k=1..N} mu(k) * g(k)
    corr_const = sum(mu[k] for k in range(1, n_max + 1)) / n_max
    corr_alt = sum(mu[k] * (1 if k % 2 == 0 else -1) for k in range(1, n_max + 1)) / n_max
    corr_mod3 = sum(mu[k] * (1 if k % 3 == 1 else (-1 if k % 3 == 2 else 0)) for k in range(1, n_max + 1)) / n_max
    print(f"\n  Max |M(n)| / sqrt(n) for n <= {n_max}: {max_ratio:.4f} (RH <=> O(n^(1/2 + delta)))")
    print("  Sarnak correlation tests (should vanish -> 0 as n -> inf):")
    print(f"    vs. constant [1, 1, 1, ...] (PNT):   {corr_const:+.6f}")
    print(f"    vs. alternating [-1, +1, -1, ...]:   {corr_alt:+.6f}")
    print(f"    vs. period-3 [+1, -1, 0, ...]:       {corr_mod3:+.6f}")


def run_weil_demo() -> None:
    print("\n" + "=" * 72)
    print("3. WEIL'S EXPONENTIAL SUM BOUND: |sum chi(f(x))| <= d * sqrt(p) (§8.3)")
    print("=" * 72)
    polys = [
        ("f(x) = x^3 + x + 1 (nonsquare, d=3)", 3, lambda x: x**3 + x + 1),
        ("f(x) = x^2 + 1     (nonsquare, d=2)", 2, lambda x: x**2 + 1),
        ("f(x) = x^2         (SQUARE needle!)", 2, lambda x: x**2),
    ]
    for p in (47, 199, 1009):
        print(f"  Prime p = {p} (sqrt(p) = {math.sqrt(p):.2f}):")
        for label, d, fn in polys:
            s = sum(legendre(fn(x), p) for x in range(p))
            bound = d * math.sqrt(p)
            status = "PASS" if abs(s) <= bound else "FAIL (square!)"
            print(f"    {label:38s} -> sum = {s:+5d} | d*sqrt(p) = {bound:6.2f} [{status}]")


if __name__ == "__main__":
    run_paley_demo()
    run_mobius_riemann_demo()
    run_weil_demo()
