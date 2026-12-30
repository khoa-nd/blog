#!/usr/bin/env python3
"""
Day 29 Lab — Expander Graphs: Sparse Yet Hyper-Connected (Ch. 8, §8.7)
From Avi Wigderson, "Mathematics and Computation" (2019), pp. 90–93.

Zero-dependency Python lab verifying:
  1. Sarnak's explicit 3-regular Mobius expander G_p (x-1, x+1, x^{-1} mod p)
     vs. the 3-regular lazy ring (x-1, x+1, x) on primes p = 17, 29, 53.
  2. All three equivalent expander properties:
       - S1 (Geometry): Edge cut across a contiguous half-subset
       - S2 (Algebra):  Exact adjacency eigenvalues via Jacobi rotation & Alon-Boppana floor
       - S3 (Mixing):   Random-walk steps to reach Total Variation distance < 0.05
  3. Karp-Pippenger-Sipser (1985) deterministic error reduction:
     reducing a ~10% adversarial error down to 0% using ZERO extra random bits.
"""

from __future__ import annotations
import math


def ring_neighbors(x: int, p: int) -> list[int]:
    """3-regular lazy ring on Z_p: {x-1, x+1, x}."""
    return [(x - 1) % p, (x + 1) % p, x]


def sarnak_neighbors(x: int, p: int) -> list[int]:
    """
    Sarnak's explicit 3-regular Mobius expander G_p (Theorem 8.8).
    Every vertex x connects to x-1, x+1, and x^{-1} mod p (0 connects to itself).
    Local neighbor computation takes poly(log p) time — no need to store the graph!
    """
    inv = 0 if x == 0 else pow(x, -1, p)
    return [(x - 1) % p, (x + 1) % p, inv]


def adjacency_matrix(neighbors_fn, p: int) -> list[list[float]]:
    """Build exact symmetric 3-regular adjacency matrix (counting edge multiplicities)."""
    A = [[0.0] * p for _ in range(p)]
    for u in range(p):
        for v in neighbors_fn(u, p):
            A[u][v] += 1.0
    return A


def jacobi_eigenvalues(A: list[list[float]], tol: float = 1e-9, max_sweeps: int = 80) -> list[float]:
    """Compute all eigenvalues of a symmetric matrix via Jacobi rotations."""
    n = len(A)
    M = [row[:] for row in A]
    for _ in range(max_sweeps * n):
        p, q, max_val = 0, 1, 0.0
        for i in range(n):
            row_i = M[i]
            for j in range(i + 1, n):
                v = abs(row_i[j])
                if v > max_val:
                    max_val, p, q = v, i, j
        if max_val < tol:
            break
        theta = 0.5 * math.atan2(2.0 * M[p][q], M[q][q] - M[p][p])
        c, s = math.cos(theta), math.sin(theta)
        for i in range(n):
            if i != p and i != q:
                mip, miq = M[i][p], M[i][q]
                M[i][p] = M[p][i] = c * mip - s * miq
                M[i][q] = M[q][i] = s * mip + c * miq
        mpp, mqq, mpq = M[p][p], M[q][q], M[p][q]
        M[p][p] = c * c * mpp - 2.0 * s * c * mpq + s * s * mqq
        M[q][q] = s * s * mpp + 2.0 * s * c * mpq + c * c * mqq
        M[p][q] = M[q][p] = 0.0
    return sorted((M[i][i] for i in range(n)), key=abs, reverse=True)


def half_cut_edges(neighbors_fn, p: int) -> int:
    """Count edges crossing from contiguous half {0..p//2 - 1} to its complement."""
    half = p // 2
    return sum(1 for u in range(half) for v in neighbors_fn(u, p) if v >= half)


def walk_distribution(neighbors_fn, p: int, start: int, steps: int) -> list[float]:
    """Exact probability distribution after `steps` of the 3-regular random walk."""
    dist = [0.0] * p
    dist[start] = 1.0
    for _ in range(steps):
        nxt = [0.0] * p
        for u, w in enumerate(dist):
            if w:
                share = w / 3.0
                for v in neighbors_fn(u, p):
                    nxt[v] += share
        dist = nxt
    return dist


def mixing_time(neighbors_fn, p: int, target_tv: float = 0.05, max_steps: int = 500) -> int:
    """Steps from vertex 0 until Total Variation distance to uniform drops below target_tv."""
    dist = [0.0] * p
    dist[0] = 1.0
    unif = 1.0 / p
    for step in range(max_steps + 1):
        tv = 0.5 * sum(abs(x - unif) for x in dist)
        if tv < target_tv:
            return step
        nxt = [0.0] * p
        for u, w in enumerate(dist):
            if w:
                share = w / 3.0
                for v in neighbors_fn(u, p):
                    nxt[v] += share
        dist = nxt
    return max_steps


def kps_majority_error(neighbors_fn, p: int, bad_set: set[int], depth: int) -> float:
    """
    Exact failure probability of Karp-Pippenger-Sipser (1985) deterministic error reduction:
    pick one uniform seed r0 in F_p, evaluate all 3^depth walk endpoints, and take majority vote.
    """
    failures = 0
    for seed in range(p):
        dist = walk_distribution(neighbors_fn, p, seed, depth)
        bad_fraction = sum(dist[b] for b in bad_set)
        if bad_fraction >= 0.5:
            failures += 1
    return failures / p


def main() -> None:
    d = 3
    alon_boppana = 2.0 * math.sqrt(d - 1)
    print("=" * 78)
    print("DAY 29 LAB: EXPANDER GRAPHS — SPARSE YET HYPER-CONNECTED (Ch. 8, §8.7)")
    print(f"Degree d = {d} | Alon-Boppana / Ramanujan floor: 2*sqrt(d-1) = {alon_boppana:.4f} (ratio {alon_boppana/d:.4f})")
    print("=" * 78)

    print("\n1. THREE EQUIVALENT FACES (S1 Cut, S2 Spectral Gap, S3 Rapid Mixing)")
    header = f"{'Prime p':>7} | {'Graph':<14} | {'S1 Half-Cut':>11} | {'S2 |lam2|/d':>11} | {'Gap 1-|l|/d':>11} | {'S3 Mix(TV<.05)':>14}"
    print(header)
    print("-" * len(header))

    for p in (17, 29, 53):
        expected_cut = d * (p // 2) * (p - p // 2) / p
        for name, fn in (("Lazy Ring", ring_neighbors), ("Expander G_p", sarnak_neighbors)):
            cut = half_cut_edges(fn, p)
            eigs = jacobi_eigenvalues(adjacency_matrix(fn, p))
            lam_ratio = abs(eigs[1]) / d
            gap = 1.0 - lam_ratio
            t_mix = mixing_time(fn, p, target_tv=0.05)
            mix_str = f"{t_mix} steps" if t_mix < 500 else ">500 steps"
            print(f"{p:>7} | {name:<14} | {cut:>4} (~{expected_cut:>4.1f}) | {lam_ratio:>11.4f} | {gap:>11.4f} | {mix_str:>14}")

    print("\n2. KARP-PIPPENGER-SIPSER (1985): ERROR REDUCTION WITH ZERO EXTRA RANDOM BITS")
    p = 53
    bad_cluster = set(range(6))  # 6/53 = 11.32% adversarial contiguous error pocket
    print(f"Setup: p = {p}, adversarial clustered bad set B = {{0..5}} (base error = {len(bad_cluster)/p:.2%})")
    print(f"{'Depth t':>7} | {'Walks 3^t':>9} | {'Extra Bits':>10} | {'Ring_53 Error':>14} | {'Expander G_53 Error':>19}")
    print("-" * 72)
    for t in range(7):
        err_ring = kps_majority_error(ring_neighbors, p, bad_cluster, t)
        err_exp = kps_majority_error(sarnak_neighbors, p, bad_cluster, t)
        print(f"{t:>7} | {3**t:>9} | {'0':>10} | {err_ring:>13.2%} | {err_exp:>18.2%}")


if __name__ == "__main__":
    main()
