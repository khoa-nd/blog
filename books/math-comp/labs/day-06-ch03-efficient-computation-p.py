#!/usr/bin/env python3
"""
Day 06 Hands-On Lab: Motivating Examples & Efficient Computation (Class P)
Companion to Avi Wigderson's *Mathematics and Computation* (§3.1–3.2, pp. 15–20).

Three standard-library experiments:
  1. Finite Binary Representation (§3.1): Encode diverse mathematical objects
     (a 2DIO equation triple and a planar graph) into bitstrings I = {0,1}*.
  2. Polynomial vs. Exponential Wall (§3.2): Compare Euclid's GCD (poly in bit-length n)
     against naive divisor search (exponential in n) as integer bit-length grows.
  3. Perfect Matching in P vs. Brute Force (§3.2.3, Fig. 3): Run an augmenting-path
     matching solver on Wigderson's two Figure 3 graphs and verify why the left graph
     has a 3-edge perfect matching while the right graph fails.
"""

from __future__ import annotations

import itertools
import json
from collections import deque


# ---------------------------------------------------------------------------
# Experiment 1: Finite Binary Representations (Section 3.1)
# ---------------------------------------------------------------------------
def to_bitstring(obj: object) -> str:
    """Serialize any finite JSON-representable math object into a binary string in I."""
    raw = json.dumps(obj, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return "".join(f"{byte:08b}" for byte in raw)


def from_bitstring(bits: str) -> object:
    """Decode a binary string back into the mathematical object."""
    data = bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits), 8))
    return json.loads(data.decode("utf-8"))


# ---------------------------------------------------------------------------
# Experiment 2: Polynomial Time vs. Exponential Time on n-bit Integers (§3.2)
# ---------------------------------------------------------------------------
def euclid_gcd_steps(a: int, b: int) -> tuple[int, int]:
    """Return (gcd(a, b), step_count) using Euclid's polynomial-time algorithm."""
    steps = 0
    while b != 0:
        a, b = b, a % b
        steps += 1
    return a, steps


def naive_gcd_steps(a: int, b: int) -> tuple[int, int]:
    """Return (gcd(a, b), step_count) by scanning candidates downward (exp in bit-length)."""
    steps = 0
    for d in range(min(a, b), 0, -1):
        steps += 1
        if a % d == 0 and b % d == 0:
            return d, steps
    return 1, steps


# ---------------------------------------------------------------------------
# Experiment 3: Perfect Matching on Wigderson's Figure 3 Graphs (§3.2.3)
# ---------------------------------------------------------------------------
def max_matching_augmenting(n_vertices: int, edges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """
    Find a maximum matching in a general graph using Edmonds's blossom-style
    augmenting-path search (BFS over alternating trees for small/medium graphs,
    returning matched pairs). For bipartite or general graphs, uses standard
    blossom contraction so Figure 3 (which contains triangles!) is solved exact.
    """
    adj: list[list[int]] = [[] for _ in range(n_vertices)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)

    match = [-1] * n_vertices
    p = [-1] * n_vertices
    base = list(range(n_vertices))
    used = [False] * n_vertices
    blossom = [False] * n_vertices

    def lca(a: int, b: int) -> int:
        visited = [False] * n_vertices
        while True:
            a = base[a]
            visited[a] = True
            if match[a] == -1:
                break
            a = p[match[a]]
        while True:
            b = base[b]
            if visited[b]:
                return b
            b = p[match[b]]

    def mark_path(v: int, b: int, children: int) -> None:
        while base[v] != b:
            blossom[base[v]] = blossom[base[match[v]]] = True
            p[v] = children
            children = match[v]
            v = p[match[v]]

    def find_path(root: int) -> int:
        for i in range(n_vertices):
            used[i] = False
            p[i] = -1
            base[i] = i
        used[root] = True
        q: deque[int] = deque([root])
        while q:
            v = q.popleft()
            for to in adj[v]:
                if base[v] == base[to] or match[v] == to:
                    continue
                if to == root or (match[to] != -1 and p[match[to]] != -1):
                    curbase = lca(v, to)
                    for i in range(n_vertices):
                        blossom[i] = False
                    mark_path(v, curbase, to)
                    mark_path(to, curbase, v)
                    for i in range(n_vertices):
                        if blossom[base[i]]:
                            base[i] = curbase
                            if not used[i]:
                                used[i] = True
                                q.append(i)
                elif p[to] == -1:
                    p[to] = v
                    if match[to] == -1:
                        return to
                    to_m = match[to]
                    used[to_m] = True
                    q.append(to_m)
        return -1

    for i in range(n_vertices):
        if match[i] == -1:
            v = find_path(i)
            while v != -1:
                pv = p[v]
                ppv = match[pv]
                match[v] = pv
                match[pv] = v
                v = ppv

    pairs = []
    for u in range(n_vertices):
        if match[u] > u:
            pairs.append((u, match[u]))
    return pairs


def brute_force_perfect_matching(n_vertices: int, edges: list[tuple[int, int]]) -> tuple[bool, int]:
    """Try edge subsets of size n/2 to count how many subsets brute force inspects."""
    target = n_vertices // 2
    checked = 0
    for combo in itertools.combinations(edges, target):
        checked += 1
        seen: set[int] = set()
        for u, v in combo:
            seen.add(u)
            seen.add(v)
        if len(seen) == n_vertices:
            return True, checked
    return False, checked


def main() -> None:
    print("=== Experiment 1: Finite Bitstring Representations (Wigderson §3.1) ===")
    dio_instance = {"problem": "2DIO", "A": 3, "B": -5, "C": -7}
    col_instance = {"problem": "3COL", "V": [0, 1, 2, 3], "E": [[0, 1], [1, 2], [2, 0], [2, 3]]}
    dio_bits = to_bitstring(dio_instance)
    col_bits = to_bitstring(col_instance)
    print(f"2DIO (3x^2 - 5y - 7 = 0) -> {len(dio_bits)} bits: {dio_bits[:48]}...")
    print(f"3COL graph (4 vertices)  -> {len(col_bits)} bits: {col_bits[:48]}...")
    assert from_bitstring(dio_bits) == dio_instance

    print("\n=== Experiment 2: Euclid's GCD (P) vs. Naive Scan (Exp in Bit-Length) ===")
    print(f"{'Bits (n)':>8} | {'Fibonacci Pair (a, b)':>24} | {'Euclid steps':>12} | {'Naive steps':>12}")
    print("-" * 66)
    f0, f1 = 1, 1
    for target_bits in (6, 10, 14, 18, 22):
        while f1.bit_length() < target_bits:
            f0, f1 = f1, f0 + f1
        g_euc, steps_euc = euclid_gcd_steps(f1, f0)
        if target_bits <= 18:
            g_naive, steps_naive = naive_gcd_steps(f1, f0)
            assert g_euc == g_naive == 1
            naive_str = str(steps_naive)
        else:
            naive_str = f"~{f0:,}"
        print(f"{f1.bit_length():>8} | ({f1:>9}, {f0:>9}) | {steps_euc:>12} | {naive_str:>12}")

    print("\n=== Experiment 3: Wigderson Figure 3 — Perfect Matching in P ===")
    # Vertices: 0=top, 1=mid-left, 2=center, 3=mid-right, 4=bot-left, 5=bot-right
    fig3_left = [(0, 1), (0, 2), (1, 2), (1, 4), (1, 5), (2, 3), (2, 4), (2, 5), (3, 5)]
    fig3_right = [(0, 1), (0, 2), (1, 2), (1, 4), (1, 5), (2, 3), (2, 4), (2, 5)]

    m_left = max_matching_augmenting(6, fig3_left)
    bf_left, chk_left = brute_force_perfect_matching(6, fig3_left)
    print(f"Fig 3 (Left) : Edmonds matching = {m_left} (perfect={len(m_left)*2 == 6}, bf checks={chk_left})")

    m_right = max_matching_augmenting(6, fig3_right)
    bf_right, chk_right = brute_force_perfect_matching(6, fig3_right)
    print(f"Fig 3 (Right): Edmonds matching = {m_right} (perfect={len(m_right)*2 == 6}, bf checks={chk_right})")
    assert len(m_left) == 3 and bf_left is True
    assert len(m_right) == 2 and bf_right is False
    print("All assertions passed cleanly!")


if __name__ == "__main__":
    main()
