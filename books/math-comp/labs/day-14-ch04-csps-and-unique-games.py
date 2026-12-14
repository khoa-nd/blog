#!/usr/bin/env python3
"""
Day 14 Hands-On Lab: CSP Dichotomy, Polymorphisms & Unique Games
Companion to Avi Wigderson, Mathematics and Computation (2019), Chapter 4 (§4.3).

What this script demonstrates (using only Python's standard library):
  1. Automated Polymorphism Detector (Schaefer / Universal Algebra Dichotomy):
     Tests whether a Boolean relation R ⊆ {0,1}^k is closed under any of the 6
     tractable polymorphism families (Const-0, Const-1, AND, OR, Majority,
     Minority/XOR). Presence of a non-trivial polymorphism => IN P; otherwise
     => NP-COMPLETE.
  2. Wigderson's Two Deterministic Approximation Challenges (§4.3.2, p. 42 & fn. 9):
     - Deterministic 2/3-approximation for Graph 3-Coloring via the Method of
       Conditional Expectations (derandomizing a uniform random 3-coloring).
     - Deterministic 1/2-approximation for Max-3-XOR mod 2 right at the PCP
       hardness cliff (1/2 is in P; 1/2 + eps is NP-hard!).
  3. Unique Games UG(eps, m) Propagator & Noise-Cliff Experiment:
     Shows that exact Unique Games (eps = 0) is trivially solvable in linear
     time via BFS propagation, whereas tiny edge corruption (eps > 0) causes
     cycle contradictions that shatter naive propagation as alphabet m grows.

Run:
    python3 day-14-ch04-csps-and-unique-games.py
"""

from __future__ import annotations

import random
from collections import deque
from itertools import product


# =============================================================================
# PART 1: Automated Polymorphism Detector for Boolean CSPs
# =============================================================================

TupleRow = tuple[int, ...]


def is_closed_unary(rel: set[TupleRow], op) -> bool:
    """Check if constant unary polymorphism f(x) = c maps every tuple into R."""
    if not rel:
        return True
    k = len(next(iter(rel)))
    return tuple(op() for _ in range(k)) in rel


def is_closed_binary(rel: set[TupleRow], op) -> bool:
    """Check if binary op f(u, v) applied coordinate-wise preserves R."""
    for u, v in product(rel, repeat=2):
        combined = tuple(op(a, b) for a, b in zip(u, v))
        if combined not in rel:
            return False
    return True


def is_closed_ternary(rel: set[TupleRow], op) -> bool:
    """Check if ternary op f(u, v, w) applied coordinate-wise preserves R."""
    for u, v, w in product(rel, repeat=3):
        combined = tuple(op(a, b, c) for a, b, c in zip(u, v, w))
        if combined not in rel:
            return False
    return True


def classify_boolean_language(relations: list[set[TupleRow]]) -> list[str]:
    """
    Check Schaefer's 6 tractable polymorphism classes across a constraint
    language Gamma = {R_1, ..., R_m}. A polymorphism must simultaneously
    preserve EVERY relation R in Gamma!
    """
    found: list[str] = []
    if all(is_closed_unary(r, lambda: 0) for r in relations):
        found.append("0-valid (all-zeros works)")
    if all(is_closed_unary(r, lambda: 1) for r in relations):
        found.append("1-valid (all-ones works)")
    if all(is_closed_binary(r, lambda a, b: a & b) for r in relations):
        found.append("AND (Horn-SAT -> Unit Propagation)")
    if all(is_closed_binary(r, lambda a, b: a | b) for r in relations):
        found.append("OR (Dual-Horn -> Unit Propagation)")
    if all(is_closed_ternary(r, lambda a, b, c: 1 if (a + b + c) >= 2 else 0) for r in relations):
        found.append("Majority (2-SAT -> Implication Graph)")
    if all(is_closed_ternary(r, lambda a, b, c: a ^ b ^ c) for r in relations):
        found.append("Affine XOR (Linear mod 2 -> Gaussian Elim)")
    return found


def demo_polymorphisms() -> None:
    print("=" * 72)
    print("PART 1: ALGEBRAIC DICHOTOMY — AUTOMATED POLYMORPHISM DETECTOR")
    print("=" * 72)

    all_bits_2 = set(product((0, 1), repeat=2))
    all_bits_3 = set(product((0, 1), repeat=3))

    # Build all 4 signed 2-SAT clauses and all 8 signed 3-SAT clauses (Wigderson p. 41)
    two_sat_lang = [
        {t for t in all_bits_2 if (t[0] ^ s0) or (t[1] ^ s1)}
        for s0, s1 in product((0, 1), repeat=2)
    ]
    three_sat_lang = [
        {t for t in all_bits_3 if (t[0] ^ s0) or (t[1] ^ s1) or (t[2] ^ s2)}
        for s0, s1, s2 in product((0, 1), repeat=3)
    ]
    three_xor_lang = [
        {t for t in all_bits_3 if (t[0] ^ t[1] ^ t[2]) == rhs}
        for rhs in (0, 1)
    ]
    horn_lang = [
        {t for t in all_bits_3 if (not t[0]) or (not t[1]) or t[2]},
        {t for t in all_bits_3 if (not t[0]) or (not t[1]) or (not t[2])},
    ]
    one_in_three_lang = [{t for t in all_bits_3 if sum(t) == 1}]
    nae_three_lang = [{t for t in all_bits_3 if len(set(t)) == 2}]

    languages: list[tuple[str, list[set[TupleRow]], str]] = [
        ("3-XOR (both parity relations mod 2)", three_xor_lang, "Linear algebra over GF(2)"),
        ("2-SAT (all 4 literal-sign clauses)", two_sat_lang, "Implication graph / SCC"),
        ("Horn-SAT (at most 1 positive literal)", horn_lang, "Greedy unit propagation"),
        ("3-SAT (all 8 literal-sign clauses)", three_sat_lang, "No shared symmetry survives!"),
        ("1-in-3 SAT (exact sum = 1)", one_in_three_lang, "Single relation, already NP-complete"),
        ("NAE-3-SAT (not all equal)", nae_three_lang, "Single relation, already NP-complete"),
    ]

    for name, lang, note in languages:
        syms = classify_boolean_language(lang)
        verdict = "IN P" if syms else "NP-COMPLETE"
        print(f"\n• {name}  ({len(lang)} relation{'s' if len(lang) > 1 else ''})")
        print(f"  Shared symmetries : {', '.join(syms) if syms else 'NONE (dictators only)'}")
        print(f"  Schaefer verdict  : {verdict}")
        print(f"  Mechanism         : {note}")


# =============================================================================
# PART 2: Wigderson's Deterministic Approximation Challenges (§4.3.2, p. 42)
# =============================================================================

def deterministic_3color_approx(
    num_vertices: int, edges: list[tuple[int, int]]
) -> tuple[list[int], int]:
    """
    Solves Wigderson Footnote 9 (p. 42):
    Deterministically find a 3-coloring satisfying at least 2/3 of all edges.

    Method of Conditional Expectations:
      Color vertices v = 0, 1, ..., n-1 one by one. At step v, pick the color
      c in {0, 1, 2} that minimizes conflicts with ALREADY-colored neighbors.
      Since there are 3 colors, by pigeonhole at least one color hits <= 1/3
      of v's earlier neighbors => satisfies >= 2/3 of those edges!
    """
    adj: list[list[int]] = [[] for _ in range(num_vertices)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)

    color = [-1] * num_vertices
    for v in range(num_vertices):
        # Count conflicts for each candidate color against already-colored neighbors
        conflicts = [0, 0, 0]
        for nb in adj[v]:
            if color[nb] != -1:
                conflicts[color[nb]] += 1
        color[v] = min(range(3), key=lambda c: conflicts[c])

    satisfied = sum(1 for u, v in edges if color[u] != color[v])
    return color, satisfied


def deterministic_max_3xor_approx(
    num_vars: int, equations: list[tuple[int, int, int, int]]
) -> tuple[list[int], int]:
    """
    Solves Wigderson's Challenge (p. 42):
    Deterministically satisfy at least 1/2 of linear equations a + b + c = rhs (mod 2).

    Method of Conditional Expectations:
      Fix x_0, x_1, ..., x_{n-1} greedily. Any equation with >= 1 unassigned
      variable still has exact conditional satisfaction probability 1/2.
      When assigning the LAST unassigned variable of one or more equations,
      setting it to 0 vs. 1 satisfies complementary sets of those equations —
      picking the better bit guarantees >= 1/2 of newly-completed equations!
    """
    assignment = [-1] * num_vars
    for var in range(num_vars):
        gain = [0, 0]
        for a, b, c, rhs in equations:
            vars_in_eq = (a, b, c)
            if var not in vars_in_eq:
                continue
            unassigned = [u for u in vars_in_eq if assignment[u] == -1]
            # Only equations where `var` is the FINAL unassigned variable change E[sat]
            if len(unassigned) == 1 and unassigned[0] == var:
                other_parity = sum(assignment[u] for u in vars_in_eq if u != var) % 2
                for bit in (0, 1):
                    if (other_parity ^ bit) == rhs:
                        gain[bit] += 1
        assignment[var] = 0 if gain[0] >= gain[1] else 1

    satisfied = sum(
        1 for a, b, c, rhs in equations
        if (assignment[a] ^ assignment[b] ^ assignment[c]) == rhs
    )
    return assignment, satisfied


def demo_deterministic_approximations() -> None:
    print("\n" + "=" * 72)
    print("PART 2: WIGDERSON'S DETERMINISTIC APPROXIMATIONS (§4.3.2, p. 42)")
    print("=" * 72)

    rng = random.Random(42)

    # 2A: Dense non-3-colorable graph (K_12 has chromatic number 12, lots of triangles)
    n = 15
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.65]
    colors, sat_edges = deterministic_3color_approx(n, edges)
    ratio_3col = sat_edges / len(edges)
    print(f"\n[A] Deterministic 3-Coloring (Footnote 9 challenge):")
    print(f"    Graph: {n} vertices, {len(edges)} edges")
    print(f"    Satisfied edges: {sat_edges}/{len(edges)} = {ratio_3col:.3f}  (guarantee >= 0.667)")
    assert ratio_3col >= 2 / 3 - 1e-9

    # 2B: Overconstrained random 3-XOR system (120 equations on 20 variables -> unsatisfiable!)
    num_vars = 20
    equations = []
    for _ in range(120):
        a, b, c = rng.sample(range(num_vars), 3)
        rhs = rng.randint(0, 1)
        equations.append((a, b, c, rhs))
    _, sat_eqs = deterministic_max_3xor_approx(num_vars, equations)
    ratio_xor = sat_eqs / len(equations)
    print(f"\n[B] Deterministic Max-3-XOR mod 2 (p. 42 PCP cliff challenge):")
    print(f"    System: {num_vars} variables, {len(equations)} equations (random RHS)")
    print(f"    Satisfied equations: {sat_eqs}/{len(equations)} = {ratio_xor:.3f}  (guarantee >= 0.500)")
    print("    Reminder: 0.500 is in P, while 0.500 + eps is NP-hard (Håstad / PCP)!")
    assert ratio_xor >= 0.5 - 1e-9


# =============================================================================
# PART 3: Unique Games UG(eps, m) Propagator & Noise Cliff
# =============================================================================

def generate_ug_instance(
    n: int, m: int, eps: float, seed: int = 7
) -> tuple[list[tuple[int, int, int]], list[int]]:
    """
    Generate a planted Unique Games instance over Z_m:
      x_u - x_v == c (mod m)
    A fraction (1 - eps) of edges match the planted truth; eps are corrupted.
    """
    rng = random.Random(seed)
    truth = [rng.randrange(m) for _ in range(n)]
    # Build a connected random 4-regular-ish graph (ring + random chords)
    edge_pairs = set()
    for i in range(n):
        edge_pairs.add((i, (i + 1) % n))
    while len(edge_pairs) < n * 3:
        u, v = rng.sample(range(n), 2)
        if u > v:
            u, v = v, u
        edge_pairs.add((u, v))

    constraints: list[tuple[int, int, int]] = []
    for u, v in sorted(edge_pairs):
        true_diff = (truth[u] - truth[v]) % m
        if rng.random() < eps:
            # Corrupt the edge to a wrong offset mod m
            wrong = (true_diff + rng.randrange(1, m)) % m
            constraints.append((u, v, wrong))
        else:
            constraints.append((u, v, true_diff))
    return constraints, truth


def bfs_propagate_ug(
    n: int, m: int, constraints: list[tuple[int, int, int]], root_val: int
) -> tuple[list[int], float]:
    """
    Try every value for x_0? Here we fix x_0 = root_val and uniquely propagate
    along a BFS spanning tree:
      x_u - x_v == c (mod m)  =>  x_v = (x_u - c) mod m,  x_u = (x_v + c) mod m.
    """
    adj: list[list[tuple[int, int]]] = [[] for _ in range(n)]
    for u, v, c in constraints:
        adj[u].append((v, (-c) % m))  # x_v = x_u + (-c)
        adj[v].append((u, c % m))     # x_u = x_v + c

    val = [-1] * n
    val[0] = root_val
    q = deque([0])
    while q:
        u = q.popleft()
        for nb, delta in adj[u]:
            if val[nb] == -1:
                val[nb] = (val[u] + delta) % m
                q.append(nb)

    sat = sum(1 for u, v, c in constraints if (val[u] - val[v]) % m == c)
    return val, sat / len(constraints)


def demo_unique_games_cliff() -> None:
    print("\n" + "=" * 72)
    print("PART 3: UNIQUE GAMES UG(eps, m) — WHY eps = 0 IS EASY & eps > 0 IS HARD")
    print("=" * 72)
    print("Trying all m root choices for x_0 and propagating uniquely along BFS tree:\n")

    n, m = 40, 29
    print(f"Graph: n = {n} variables, |E| = {n * 3} constraints, alphabet Z_{m}")
    print(f"{'Noise eps':>10} | {'Planted Truth':>14} | {'Best BFS Tree':>14} | {'Random Guess (1/m)':>18}")
    print("-" * 66)

    for eps in (0.00, 0.03, 0.08, 0.15, 0.25):
        constraints, truth = generate_ug_instance(n, m, eps, seed=101)
        planted_sat = sum(
            1 for u, v, c in constraints if (truth[u] - truth[v]) % m == c
        ) / len(constraints)
        best_bfs = max(bfs_propagate_ug(n, m, constraints, r)[1] for r in range(m))
        print(f"{eps:>10.2f} | {planted_sat:>13.1%} | {best_bfs:>13.1%} | {1/m:>17.1%}")

    print(
        "\nTakeaway: At eps = 0, a single clean BFS sweep recovers 100% in linear time.\n"
        "Introduce even 8-15% corrupted edges and a single bad tree edge derails\n"
        "entire subtrees — illustrating why distinguishing (1 - eps) vs. eps is\n"
        "conjectured to be NP-hard (Khot's Unique Games Conjecture)!"
    )


if __name__ == "__main__":
    demo_polymorphisms()
    demo_deterministic_approximations()
    demo_unique_games_cliff()
