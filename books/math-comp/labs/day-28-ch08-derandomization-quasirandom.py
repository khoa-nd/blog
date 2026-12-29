#!/usr/bin/env python3
"""Day 28 Lab: Quasi-Random Graphs (Chung-Graham-Wilson) & De-Randomization Haystacks.

Companion script for Avi Wigderson's *Mathematics and Computation* (2019),
Chapter 8, Sections 8.4-8.6 (pp. 86-90). Zero external dependencies.

Experiments:
  1. Verify Chung-Graham-Wilson (1989) equivalence (S1, S2, S3, S4) on:
       - Explicit Paley graphs P_p (p == 1 mod 4)
       - Erdos-Renyi random graphs G(n, 1/2)
       - Equal-density deceptive needles (Complete Bipartite K_{a,b} & Half-Clique)
  2. Demonstrate Miller (1976) / Rabin (1980) primality witness haystacks on
     tricky Fermat pseudoprimes and Carmichael numbers.
"""
from __future__ import annotations

import math
import random
from typing import List, Tuple


def paley_graph(p: int) -> List[List[int]]:
    """Build the Paley graph P_p for a prime p == 1 (mod 4)."""
    if p % 4 != 1:
        raise ValueError("Paley graphs require prime p == 1 (mod 4).")
    squares = {(x * x) % p for x in range(1, p)}
    return [
        [1 if (i != j and (i - j) % p in squares) else 0 for j in range(p)]
        for i in range(p)
    ]


def erdos_renyi_graph(n: int, seed: int = 28) -> List[List[int]]:
    """Sample G(n, 1/2) deterministically from a fixed seed."""
    rng = random.Random(seed)
    adj = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < 0.5:
                adj[i][j] = adj[j][i] = 1
    return adj


def complete_bipartite_graph(n: int) -> List[List[int]]:
    """Deceptive needle: ~50% edge density, zero triangles, huge |lambda_2|."""
    a = n // 2
    return [[1 if (i < a) != (j < a) else 0 for j in range(n)] for i in range(n)]


def half_clique_needle(n: int) -> List[List[int]]:
    """Deceptive needle: dense clique of size ~n/sqrt(2) giving ~50% edge density."""
    k = int(round(n / math.sqrt(2)))
    adj = [[0] * n for _ in range(n)]
    for i in range(k):
        for j in range(i + 1, k):
            adj[i][j] = adj[j][i] = 1
    return adj


def symmetric_eigenvalues(adj: List[List[int]], max_iter: int = 400) -> List[float]:
    """Compute eigenvalues of a small symmetric matrix via Jacobi rotations."""
    n = len(adj)
    m = [[float(x) for x in row] for row in adj]
    for _ in range(max_iter):
        p, q, max_val = 0, 1, 0.0
        for i in range(n):
            for j in range(i + 1, n):
                v = abs(m[i][j])
                if v > max_val:
                    max_val, p, q = v, i, j
        if max_val < 1e-10:
            break
        theta = 0.5 * math.atan2(2.0 * m[p][q], m[q][q] - m[p][p])
        c, s = math.cos(theta), math.sin(theta)
        for i in range(n):
            if i != p and i != q:
                mip, miq = m[i][p], m[i][q]
                m[i][p] = m[p][i] = c * mip - s * miq
                m[i][q] = m[q][i] = s * mip + c * miq
        mpp, mqq, mpq = m[p][p], m[q][q], m[p][q]
        m[p][p] = c * c * mpp - 2.0 * s * c * mpq + s * s * mqq
        m[q][q] = s * s * mpp + 2.0 * s * c * mpq + c * c * mqq
        m[p][q] = m[q][p] = 0.0
    return sorted((m[i][i] for i in range(n)), key=abs, reverse=True)


def cgw_metrics(adj: List[List[int]]) -> Tuple[float, float, float, float, float, float]:
    """Return (edge_density, trA4/n^4, lam1/(n/2), |lam2|/(n/2), tri_ratio, sample_disc/n^2)."""
    n = len(adj)
    edges = sum(adj[i][j] for i in range(n) for j in range(i + 1, n))
    edge_density = edges / (n * (n - 1) / 2.0)

    # A^2 gives both tr(A^3) = 6 * triangles and tr(A^4) = sum_{i,j} (A^2)_{ij}^2
    a2 = [
        [sum(adj[i][k] * adj[k][j] for k in range(n)) for j in range(n)]
        for i in range(n)
    ]
    tr_a4 = sum(a2[i][j] * a2[i][j] for i in range(n) for j in range(n))
    tr_a3 = sum(a2[i][j] for i in range(n) for j in range(n) if adj[i][j])
    triangles = tr_a3 / 6.0
    expected_tri = (n * (n - 1) * (n - 2) / 6.0) / 8.0

    eigs = symmetric_eigenvalues(adj)
    lam1_norm = abs(eigs[0]) / (n / 2.0)
    lam2_norm = abs(eigs[1]) / (n / 2.0)

    # Estimate S1 worst subset discrepancy over structured + random subsets
    rng = random.Random(42)
    max_disc = 0.0
    candidates = [list(range(n // 2)), list(range(int(round(n / math.sqrt(2)))))]
    for _ in range(300):
        subset = [v for v in range(n) if rng.random() < 0.5]
        candidates.append(subset)
    for subset in candidates:
        s = len(subset)
        sub_edges = sum(
            adj[subset[a]][subset[b]] for a in range(s) for b in range(a + 1, s)
        )
        disc = abs(sub_edges - s * (s - 1) / 4.0)
        if disc > max_disc:
            max_disc = disc

    return (
        edge_density,
        tr_a4 / (n ** 4),
        lam1_norm,
        lam2_norm,
        triangles / expected_tri,
        max_disc / (n ** 2),
    )


def is_miller_rabin_witness(x: int, a: int) -> bool:
    """Return True iff base a certifies that odd integer x is composite."""
    if math.gcd(a, x) > 1:
        return True
    d, r = x - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    v = pow(a, d, x)
    if v == 1 or v == x - 1:
        return False
    for _ in range(r - 1):
        v = (v * v) % x
        if v == x - 1:
            return False
    return True


def main() -> None:
    print("=== Experiment 1: Chung-Graham-Wilson (S1-S4) on n = 29 ===")
    print("Random G(n, 1/2) targets: density ~ 0.50 | tr(A^4)/n^4 ~ 0.0625 | lam1/(n/2) ~ 1.0 | |lam2|/(n/2) -> 0")
    print("-" * 106)
    header = f"{'Graph (n=29)':<23} {'Dens':>6} {'tr(A^4)/n^4':>12} {'lam1/(n/2)':>11} {'|lam2|/(n/2)':>12} {'Tri/Exp':>8} {'Disc/n^2':>9}  Verdict"
    print(header)
    print("-" * 106)

    n = 29
    graphs = [
        ("Paley P_29 (Explicit)", paley_graph(n)),
        ("Erdos-Renyi G(29, 1/2)", erdos_renyi_graph(n, seed=7)),
        ("Bipartite K_{14,15}", complete_bipartite_graph(n)),
        ("Half-Clique Needle", half_clique_needle(n)),
    ]
    for name, adj in graphs:
        dens, c4_ratio, l1_n, l2_n, tri_r, disc_r = cgw_metrics(adj)
        ok = (abs(c4_ratio - 0.0625) < 0.025) and (abs(l1_n - 1.0) < 0.15) and (l2_n < 0.45)
        verdict = "QUASI-RANDOM" if ok else "CAUGHT (NEEDLE)"
        print(f"{name:<23} {dens:6.3f} {c4_ratio:12.4f} {l1_n:11.3f} {l2_n:12.3f} {tri_r:8.2f} {disc_r:9.4f}  {verdict}")

    print("\n=== Experiment 2: Miller-Rabin Primality Haystack (First n^2 Integers) ===")
    composites = [
        (341, "11 x 31 (base-2 Fermat pseudoprime)"),
        (561, "3 x 11 x 17 (smallest Carmichael number)"),
        (1105, "5 x 13 x 17 (Carmichael number)"),
        (1729, "7 x 13 x 19 (Hardy-Ramanujan Carmichael number)"),
        (2821, "7 x 13 x 31 (Carmichael number)"),
    ]
    for x, desc in composites:
        n_bits = x.bit_length()
        window = range(2, min(x, n_bits * n_bits + 1))
        witnesses = [y for y in window if is_miller_rabin_witness(x, y)]
        first = witnesses[0] if witnesses else None
        frac = len(witnesses) / len(list(window))
        print(f"x = {x:<5} ({desc:<46}) -> first witness y = {first}, hay ratio in [2..n^2]: {frac:.1%}")


if __name__ == "__main__":
    main()
