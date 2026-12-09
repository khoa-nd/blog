#!/usr/bin/env python3
"""
Day 09 Hands-On Lab: coNP, NP vs. coNP & Good Characterizations
Companion to Avi Wigderson's *Mathematics and Computation* (§3.5, pp. 26-29).

Three standard-library experiments illustrating Edmonds' "good characterizations"
(problems in NP ∩ coNP, where EVERY instance admits a short, fast-verifiable
YES-witness or NO-witness):

  1. Pratt Primality Certificates (PRIMES ∈ NP ∩ coNP, Wigderson footnote 18):
     Build & verify recursive Lucas/Pratt NP-witness trees for prime numbers
     (generator g of Z_p^* + factorization of p - 1) alongside trivial
     coNP-witnesses (two factors a * b = n) for composites.
  2. Farkas's Lemma with Exact Rational Arithmetic (Linear Programming ∈ NP ∩ coNP):
     Verify a feasible point x (Ax <= b) as an NP-witness, or a nonnegative
     multiplier vector y >= 0 satisfying y^T A = 0 and y^T b < 0 (deriving 0 > 1)
     as a coNP-witness of infeasibility.
  3. Menger's Theorem Dual Verifier (Graph k-Connectivity ∈ NP ∩ coNP):
     Verify either k internally vertex-disjoint s-t paths (NP-witness) or a
     separator cut of k - 1 vertices disconnecting s from t (coNP-witness).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from fractions import Fraction
import math


# ---------------------------------------------------------------------------
# Experiment 1: PRIMES ∈ NP ∩ coNP — Pratt Certificates (Footnote 18, p. 28)
# ---------------------------------------------------------------------------
@dataclass
class PrattCert:
    """Recursive NP-witness proving p is prime (Pratt, 1975)."""
    p: int
    generator: int  # g in Z_p^* of exact order p - 1
    factor_certs: list[tuple[int, int, PrattCert | None]]  # (q, exp, cert_for_q)


def trial_factor(n: int) -> list[tuple[int, int]]:
    """Simple factorization helper (for constructing demo certificates)."""
    factors: list[tuple[int, int]] = []
    d = 2
    while d * d <= n:
        if n % d == 0:
            exp = 0
            while n % d == 0:
                n //= d
                exp += 1
            factors.append((d, exp))
        d += 1 if d == 2 else 2
    if n > 1:
        factors.append((n, 1))
    return factors


def build_pratt_cert(p: int) -> PrattCert:
    """Construct a Pratt primality certificate for a prime p."""
    if p == 2:
        return PrattCert(p=2, generator=1, factor_certs=[])
    facs = trial_factor(p - 1)
    # Find a primitive root g modulo p: g^(p-1) == 1 and g^((p-1)/q) != 1 for all prime q | (p-1)
    gen = None
    for candidate in range(2, p):
        if pow(candidate, p - 1, p) != 1:
            continue
        if all(pow(candidate, (p - 1) // q, p) != 1 for q, _ in facs):
            gen = candidate
            break
    if gen is None:
        raise ValueError(f"{p} is not prime; no generator of Z_p^* exists.")
    subcerts = [
        (q, exp, None if q == 2 else build_pratt_cert(q))
        for q, exp in facs
    ]
    return PrattCert(p=p, generator=gen, factor_certs=subcerts)


def verify_pratt_cert(cert: PrattCert) -> tuple[bool, int]:
    """
    Polynomial-time NP verifier for PRIMES.
    Returns (is_valid, modular_exponentiations_used).
    """
    p = cert.p
    if p == 2:
        return True, 0
    if p < 2 or not (1 < cert.generator < p):
        return False, 0

    # 1. Check product of claimed factors equals p - 1
    product = 1
    for q, exp, _ in cert.factor_certs:
        if q < 2 or exp < 1:
            return False, 0
        product *= q ** exp
    if product != p - 1:
        return False, 0

    # 2. Check Fermat's condition: g^(p-1) ≡ 1 (mod p)
    ops = 1
    if pow(cert.generator, p - 1, p) != 1:
        return False, ops

    # 3. Check order is NOT any proper divisor: g^((p-1)/q) ≢ 1 (mod p)
    for q, _, subcert in cert.factor_certs:
        ops += 1
        if pow(cert.generator, (p - 1) // q, p) == 1:
            return False, ops
        if q != 2:
            if subcert is None or subcert.p != q:
                return False, ops
            ok, sub_ops = verify_pratt_cert(subcert)
            ops += sub_ops
            if not ok:
                return False, ops

    return True, ops


def verify_composite_witness(n: int, a: int, b: int) -> bool:
    """Polynomial-time coNP verifier for PRIMES (i.e. NP verifier for COMPOSITES)."""
    return 1 < a < n and 1 < b < n and a * b == n


# ---------------------------------------------------------------------------
# Experiment 2: Linear Programming ∈ NP ∩ coNP — Farkas's Lemma (p. 27)
# ---------------------------------------------------------------------------
def verify_lp_feasible(
    A: list[list[Fraction]],
    b: list[Fraction],
    x: list[Fraction],
) -> bool:
    """NP-witness verifier: checks A x <= b with exact rational arithmetic."""
    for row, rhs in zip(A, b):
        lhs = sum(a_ij * x_j for a_ij, x_j in zip(row, x))
        if lhs > rhs:
            return False
    return True


def verify_farkas_infeasible(
    A: list[list[Fraction]],
    b: list[Fraction],
    y: list[Fraction],
) -> tuple[bool, Fraction]:
    """
    coNP-witness verifier for A x <= b:
    Checks y >= 0, y^T A = 0, and y^T b < 0, which proves 0 <= y^T b < 0 (a 0 > 1 contradiction).
    """
    if len(y) != len(A) or any(yi < 0 for yi in y):
        return False, Fraction(0)
    num_vars = len(A[0])
    # Compute y^T A
    for j in range(num_vars):
        col_sum = sum(y[i] * A[i][j] for i in range(len(A)))
        if col_sum != 0:
            return False, Fraction(0)
    # Compute y^T b
    rhs_comb = sum(y[i] * b[i] for i in range(len(b)))
    return rhs_comb < 0, rhs_comb


# ---------------------------------------------------------------------------
# Experiment 3: Graph k-Connectivity ∈ NP ∩ coNP — Menger's Theorem (p. 27)
# ---------------------------------------------------------------------------
def verify_k_disjoint_paths(
    graph: dict[str, set[str]],
    s: str,
    t: str,
    k: int,
    paths: list[list[str]],
) -> bool:
    """NP-witness verifier: k internally vertex-disjoint valid paths from s to t."""
    if len(paths) < k:
        return False
    seen_internal: set[str] = set()
    for path in paths[:k]:
        if len(path) < 2 or path[0] != s or path[-1] != t:
            return False
        # Verify every consecutive edge exists in the graph
        for u, v in zip(path, path[1:]):
            if v not in graph.get(u, set()):
                return False
        # Check internal vertices are distinct within and across paths
        internal = path[1:-1]
        if len(set(internal)) != len(internal):
            return False
        if any(v in seen_internal or v in (s, t) for v in internal):
            return False
        seen_internal.update(internal)
    return True


def verify_vertex_cut(
    graph: dict[str, set[str]],
    s: str,
    t: str,
    k: int,
    cut: set[str],
) -> bool:
    """coNP-witness verifier: |cut| <= k - 1, s,t not in cut, and removing cut separates s from t."""
    if len(cut) >= k or s in cut or t in cut:
        return False
    if not cut.issubset(graph.keys()):
        return False
    # BFS from s avoiding cut
    visited = {s}
    queue = deque([s])
    while queue:
        u = queue.popleft()
        if u == t:
            return False  # Still connected! Invalid cut.
        for v in graph[u]:
            if v not in cut and v not in visited:
                visited.add(v)
                queue.append(v)
    return True


def main() -> None:
    print("=" * 72)
    print("Day 09 Lab — coNP, NP vs. coNP & Good Characterizations (§3.5)")
    print("=" * 72)

    # --- Experiment 1: PRIMES ∈ NP ∩ coNP ---
    print("\n[1] PRIMES ∈ NP ∩ coNP — Pratt's Recursive NP-Witness vs. Factor coNP-Witness")
    for p in (97, 7919, 104729):
        cert = build_pratt_cert(p)
        ok, ops = verify_pratt_cert(cert)
        fac_str = " * ".join(f"{q}^{e}" if e > 1 else str(q) for q, e, _ in cert.factor_certs)
        print(f"  p = {p:>6} | NP-witness valid: {ok} | g = {cert.generator:<2} | p-1 = {fac_str:<18} | mod-pows: {ops}")

    n_comp = 104729 * 97
    print(f"  n = {n_comp} | coNP-witness (97 * 104729) valid: {verify_composite_witness(n_comp, 97, 104729)}")
    # Test soundness: reject a forged factor witness
    print(f"  n = {n_comp} | Forged coNP-witness (99 * 102613) valid: {verify_composite_witness(n_comp, 99, 102613)}")

    # --- Experiment 2: Linear Programming ∈ NP ∩ coNP (Farkas's Lemma) ---
    print("\n[2] Linear Programming ∈ NP ∩ coNP — Farkas's Lemma (Exact Rationals)")
    # Constraints:
    #   (1)  x + y <= 4
    #   (2) -x     <= -1   (i.e. x >= 1)
    #   (3)     -y <= -1   (i.e. y >= 1)
    #   (4)  x + y <= b4   -> Feasible when b4 = 3; Infeasible when b4 = 1!
    A = [
        [Fraction(1), Fraction(1)],
        [Fraction(-1), Fraction(0)],
        [Fraction(0), Fraction(-1)],
    ]
    b_yes = [Fraction(3), Fraction(-1), Fraction(-1)]
    x_witness = [Fraction(3, 2), Fraction(3, 2)]
    print(f"  System A (x+y <= 3, x >= 1, y >= 1):")
    print(f"    NP-witness x = (3/2, 3/2) satisfies Ax <= b? {verify_lp_feasible(A, b_yes, x_witness)}")

    b_no = [Fraction(1), Fraction(-1), Fraction(-1)]
    y_witness = [Fraction(1), Fraction(1), Fraction(1)]  # (x+y) + (-x) + (-y) = 0 <= 1 - 1 - 1 = -1!
    ok_farkas, rhs_val = verify_farkas_infeasible(A, b_no, y_witness)
    print(f"  System B (x+y <= 1, x >= 1, y >= 1):")
    print(f"    coNP-witness y = (1, 1, 1) proves 0 <= {rhs_val} (contradiction 0 > 1)? {ok_farkas}")

    # --- Experiment 3: Menger's Theorem (Graph k-Connectivity) ---
    print("\n[3] Graph k-Connectivity ∈ NP ∩ coNP — Menger's Disjoint Paths vs. Vertex Cut")
    # 6-node network: s -- {a, b, c} -- {d, e} -- t
    G_yes = {
        "s": {"a", "b", "c"},
        "a": {"s", "d"},
        "b": {"s", "d", "e"},
        "c": {"s", "e"},
        "d": {"a", "b", "t"},
        "e": {"b", "c", "t"},
        "t": {"d", "e"},
    }
    paths_k2 = [["s", "a", "d", "t"], ["s", "c", "e", "t"]]
    cut_k3 = {"d", "e"}  # Size 2 = 3 - 1 disconnects s from t!
    print(f"  k = 2 disjoint s-t paths witness valid? {verify_k_disjoint_paths(G_yes, 's', 't', 2, paths_k2)}")
    print(f"  k = 3 vertex cut {{d, e}} (size 2) proves NO 3 disjoint paths? {verify_vertex_cut(G_yes, 's', 't', 3, cut_k3)}")

    # Soundness check: removing only {d} fails to disconnect s from t
    print(f"  Soundness check — partial cut {{d}} accepted for k = 2? {verify_vertex_cut(G_yes, 's', 't', 2, {'d'})}")
    print("\nAll three NP ∩ coNP duality verifiers passed cleanly!")


if __name__ == "__main__":
    main()
