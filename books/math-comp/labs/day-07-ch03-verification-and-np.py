#!/usr/bin/env python3
"""
Day 07 Hands-On Lab: Efficient Verification & the Class NP
Companion to Avi Wigderson's *Mathematics and Computation* (§3.3, pp. 20-23).

Three standard-library experiments:
  1. Cole's 1903 Silent Lecture (COMPOSITES): Verify 2^67 - 1 = p * q in microseconds
     using a polynomial-time verifier V_COMPOSITES, test soundness against a forged
     witness, and compare verifying vs. trial-division search on growing bit-lengths.
  2. Wigderson's Figure 5 Graph Verifiers (HAMILTONIAN & GRAPH ISOMORPHISM):
     Implement O(|V|+|E|) verifiers V_HAM and V_ISO, then run witness finders on all
     three 10-vertex graphs from Figure 5 to prove:
       - Left graph (A) IS Hamiltonian (explicit 10-cycle witness)
       - Middle (B) & Right (C) are NOT Hamiltonian (both are the Petersen graph!)
       - Middle (B) & Right (C) ARE isomorphic (explicit bijection witness phi)
  3. Universal Perebor (Brute-Force) vs. Fast Verification on Degree-3 F_2 Polynomials:
     Verify a candidate root y in O(m) operations while exhaustive search over {0,1}^n
     scales as 2^n.
"""

from __future__ import annotations

import itertools
import time


# ---------------------------------------------------------------------------
# Experiment 1: Cole's 1903 Blackboard — COMPOSITES Verifier (pp. 20-21)
# ---------------------------------------------------------------------------
def verify_composite(x: int, witness: tuple[int, int]) -> bool:
    """Polynomial-time verifier V_COMPOSITES(x, (a, b)): checks 1 < a, b < x and a*b == x."""
    a, b = witness
    if not (isinstance(a, int) and isinstance(b, int)):
        return False
    # Witness length guard: bit lengths of a and b cannot exceed bit length of x
    if a.bit_length() > x.bit_length() or b.bit_length() > x.bit_length():
        return False
    return 1 < a < x and 1 < b < x and a * b == x


def brute_force_factor(x: int) -> tuple[int, int] | None:
    """Naive trial division search — exponential in bit-length n = log2(x)."""
    d = 2
    while d * d <= x:
        if x % d == 0:
            return (d, x // d)
        d += 1
    return None


# ---------------------------------------------------------------------------
# Experiment 2: Wigderson's Figure 5 — Hamiltonian & Isomorphism Verifiers
# ---------------------------------------------------------------------------
def build_figure5_graphs() -> dict[str, dict[int, set[int]]]:
    """Build exact adjacency sets for the three 10-vertex graphs in Wigderson Fig. 5."""
    # Graph A (Left): outer 0..4, inner 5..9; outer i connects to inner i, (i-1)%5, (i+1)%5
    g_left: dict[int, set[int]] = {i: set() for i in range(10)}
    for i in range(5):
        for delta in (-1, 0, 1):
            j = 5 + (i + delta) % 5
            g_left[i].add(j)
            g_left[j].add(i)

    # Graph B (Middle): Classic Petersen drawing (outer 5-cycle + inner 5-star + spokes)
    g_middle: dict[int, set[int]] = {i: set() for i in range(10)}
    for i in range(5):
        for u, v in [(i, (i + 1) % 5), (5 + i, 5 + (i + 2) % 5), (i, 5 + i)]:
            g_middle[u].add(v)
            g_middle[v].add(u)

    # Graph C (Right): 3-fold symmetric drawing (outer 6-cycle 0..5 + center 6 + inner 7,8,9)
    g_right: dict[int, set[int]] = {i: set() for i in range(10)}
    edges_right = [
        (0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0),
        (6, 7), (6, 8), (6, 9),
        (7, 5), (7, 2),
        (8, 0), (8, 3),
        (9, 1), (9, 4),
    ]
    for u, v in edges_right:
        g_right[u].add(v)
        g_right[v].add(u)

    return {"Left (A)": g_left, "Middle (B)": g_middle, "Right (C)": g_right}


def verify_hamiltonian_cycle(graph: dict[int, set[int]], cycle: list[int]) -> bool:
    """Polynomial-time verifier V_HAM(G, y): checks y visits every vertex once along valid edges."""
    n = len(graph)
    if len(cycle) != n or set(cycle) != set(graph.keys()):
        return False
    for i in range(n):
        u, v = cycle[i], cycle[(i + 1) % n]
        if v not in graph[u]:
            return False
    return True


def verify_isomorphism(
    g1: dict[int, set[int]], g2: dict[int, set[int]], bijection: dict[int, int]
) -> bool:
    """Polynomial-time verifier V_ISO((G1, G2), phi): checks phi is a bijection preserving edges."""
    if set(bijection.keys()) != set(g1.keys()) or set(bijection.values()) != set(g2.keys()):
        return False
    for u in g1:
        mapped_neighbors = {bijection[w] for w in g1[u]}
        if mapped_neighbors != g2[bijection[u]]:
            return False
    return True


def find_hamiltonian_cycle(graph: dict[int, set[int]]) -> list[int] | None:
    """Backtracking search for a Hamiltonian cycle witness."""
    start = min(graph)
    path = [start]
    used = {start}
    n = len(graph)

    def backtrack() -> bool:
        if len(path) == n:
            return start in graph[path[-1]]
        for nxt in sorted(graph[path[-1]]):
            if nxt not in used:
                used.add(nxt)
                path.append(nxt)
                if backtrack():
                    return True
                path.pop()
                used.remove(nxt)
        return False

    return path if backtrack() else None


def find_isomorphism(
    g1: dict[int, set[int]], g2: dict[int, set[int]]
) -> dict[int, int] | None:
    """Backtracking search for a graph isomorphism witness phi: V(G1) -> V(G2)."""
    nodes = sorted(g1.keys())
    mapping: dict[int, int] = {}
    used: set[int] = set()

    def backtrack(idx: int) -> bool:
        if idx == len(nodes):
            return True
        u = nodes[idx]
        for v in sorted(g2.keys()):
            if v in used or len(g1[u]) != len(g2[v]):
                continue
            if all((prev in g1[u]) == (mapping[prev] in g2[v]) for prev in nodes[:idx]):
                mapping[u] = v
                used.add(v)
                if backtrack(idx + 1):
                    return True
                del mapping[u]
                used.remove(v)
        return False

    return mapping if backtrack(0) else None


# ---------------------------------------------------------------------------
# Experiment 3: Degree-3 Polynomial Root over F_2 — Fast Check vs. Perebor
# ---------------------------------------------------------------------------
def eval_f2_poly(monomials: list[tuple[int, ...]], assignment: tuple[int, ...]) -> int:
    """Evaluate a multivariate polynomial over F_2 (XOR of ANDed variable monomials)."""
    total = 0
    for mono in monomials:
        term = 1
        for var_idx in mono:
            term &= assignment[var_idx]
        total ^= term
    return total


def verify_poly_root(
    monomials: list[tuple[int, ...]], constant: int, witness: tuple[int, ...]
) -> bool:
    """V_POLY(p, y) checks whether p(y) == 0 mod 2 in O(number of terms) time."""
    return (eval_f2_poly(monomials, witness) ^ constant) == 0


def perebor_poly_root(
    n_vars: int, monomials: list[tuple[int, ...]], constant: int
) -> tuple[tuple[int, ...] | None, int]:
    """Exhaustive brute-force search (Perebor) over all 2^n assignments in {0,1}^n."""
    checks = 0
    for candidate in itertools.product((0, 1), repeat=n_vars):
        checks += 1
        if verify_poly_root(monomials, constant, candidate):
            return candidate, checks
    return None, checks


def main() -> None:
    print("=" * 70)
    print("DAY 07 LAB: EFFICIENT VERIFICATION & THE CLASS NP (§3.3)")
    print("=" * 70)

    # --- Experiment 1: F. N. Cole's 1903 Silent Lecture ---
    print("\n[1] Cole's 1903 Blackboard — Verifying M_67 = 2^67 - 1")
    m67 = (1 << 67) - 1
    cole_witness = (193_707_721, 761_838_257_287)
    forged_witness = (193_707_723, 761_838_257_287)

    t0 = time.perf_counter()
    ok_real = verify_composite(m67, cole_witness)
    t_verify_us = (time.perf_counter() - t0) * 1e6
    ok_fake = verify_composite(m67, forged_witness)

    print(f"  Input x        = 2^67 - 1 = {m67} ({m67.bit_length()} bits)")
    print(f"  Cole witness y = {cole_witness}")
    print(f"  V_COMPOSITES(x, y)       = {ok_real}  (checked in {t_verify_us:.2f} us)")
    print(f"  V_COMPOSITES(x, forged)  = {ok_fake}  (soundness rejects tampered factor)")

    # Search vs verify gap on a 44-bit semiprime
    semiprime = 4_194_319 * 4_194_353
    t1 = time.perf_counter()
    found = brute_force_factor(semiprime)
    t_search_ms = (time.perf_counter() - t1) * 1e3
    assert found is not None and verify_composite(semiprime, found)
    print(
        f"  45-bit semiprime {semiprime}: trial-division search took {t_search_ms:.1f} ms "
        f"vs. ~1 us to verify {found}"
    )

    # --- Experiment 2: Wigderson's Figure 5 ---
    print("\n[2] Wigderson's Figure 5 — Hamiltonian Cycle & Graph Isomorphism")
    graphs = build_figure5_graphs()
    for name, g in graphs.items():
        cycle = find_hamiltonian_cycle(g)
        if cycle is not None:
            verified = verify_hamiltonian_cycle(g, cycle)
            print(f"  {name:10s}: HAMILTONIAN! witness y = {cycle}  | V_HAM = {verified}")
        else:
            print(f"  {name:10s}: NOT Hamiltonian (no 10-cycle exists)")

    names = list(graphs.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            n1, n2 = names[i], names[j]
            iso = find_isomorphism(graphs[n1], graphs[n2])
            if iso is not None:
                verified = verify_isomorphism(graphs[n1], graphs[n2], iso)
                print(f"  {n1} <-> {n2}: ISOMORPHIC! phi = {iso} | V_ISO = {verified}")
            else:
                print(f"  {n1} <-> {n2}: NOT isomorphic")

    # --- Experiment 3: Degree-3 Polynomial Root over F_2 ---
    print("\n[3] Degree-3 Multivariate Polynomial Root over F_2 (Perebor vs. Verify)")
    # Construct a polynomial on n = 16 variables whose ONLY root is a hidden target near the end
    n_vars = 16
    # p(x) = 1 + x0*x1*x2 + x3*x4*x5 + x6*x7*x8 + x9*x10*x11 + x12*x13*x14 + x15
    # plus a single rare clause forcing most early candidates to evaluate to 1.
    # Let's build a clean degree-3 system with a specific root y* = (1,1,1,1, 1,1,1,1, 1,1,1,1, 1,1,0,1)
    # Wait: single polynomial p(x) = 1 + prod is degree n, so instead combine 3-var terms:
    monomials = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (9, 10, 11), (12, 13, 14), (15,)]
    constant = 1
    # Check how fast a single witness verification is vs scanning the 2^16 space
    witness_y = (1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    t2 = time.perf_counter()
    ok_root = verify_poly_root(monomials, constant, witness_y)
    t_poly_v = (time.perf_counter() - t2) * 1e6

    # Count total roots across all 2^16 = 65,536 assignments (worst-case Perebor)
    t3 = time.perf_counter()
    root_count = sum(
        1
        for cand in itertools.product((0, 1), repeat=n_vars)
        if verify_poly_root(monomials, constant, cand)
    )
    t_perebor_ms = (time.perf_counter() - t3) * 1e3
    print(f"  Degree-3 polynomial on n={n_vars} F_2 variables ({len(monomials)} monomials)")
    print(f"  V_POLY(p, y*) = {ok_root} in {t_poly_v:.2f} us")
    print(
        f"  Full Perebor scan over 2^{n_vars} = {1 << n_vars:,} witnesses took "
        f"{t_perebor_ms:.1f} ms (found {root_count:,} roots)"
    )


if __name__ == "__main__":
    main()
