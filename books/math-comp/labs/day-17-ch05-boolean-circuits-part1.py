#!/usr/bin/env python3
"""
Day 17 Hands-On Lab: Boolean Circuits & Boolean Formulas (Ch. 5, §5.2 Part 1)
Companion script for Avi Wigderson's *Mathematics and Computation* (2019), pp. 49–53.

Explores four core phenomena from §5.2:
  1. De Morgan Circuit (DAG) vs. Boolean Formula (Tree) size for n-bit Parity
     — verifying S(PAR_n) = 5(n - 1) = O(n) vs. L(PAR_n) = n^2 (for powers of 2).
  2. Shannon's Counting Chasm (Theorem 5.6): log2(2^(2^n)) vs. log2(# circuits of size s).
  3. Subbotovskaya's Random Restriction Method (1961): empirical formula shrinkage
     on Parity formulas vs. the p^1.5 theoretical envelope.
  4. Wigderson's Prime vs. Composite Communication Puzzle (p. 53): finding small
     distinguishing moduli z < 10n with x != y (mod z).

Standard library only — run directly with:
    python3 day-17-ch05-boolean-circuits-part1.py
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 1. BOOLEAN FORMULA AST & EXACT PARITY CONSTRUCTIONS (DAG vs. TREE)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Formula:
    kind: str  # 'lit', 'const', 'AND', 'OR'
    var: Optional[int] = None
    neg: bool = False
    val: Optional[int] = None
    left: Optional["Formula"] = None
    right: Optional["Formula"] = None

    def eval(self, bits: List[int]) -> int:
        if self.kind == "const":
            return int(self.val or 0)
        if self.kind == "lit":
            b = bits[self.var]  # type: ignore[index]
            return 1 - b if self.neg else b
        if self.kind == "AND":
            return self.left.eval(bits) & self.right.eval(bits)  # type: ignore[union-attr]
        if self.kind == "OR":
            return self.left.eval(bits) | self.right.eval(bits)  # type: ignore[union-attr]
        raise ValueError(f"Unknown node kind: {self.kind}")

    def leaves(self) -> int:
        if self.kind == "const":
            return 0
        if self.kind == "lit":
            return 1
        return self.left.leaves() + self.right.leaves()  # type: ignore[union-attr]

    def restrict(self, env: Dict[int, Optional[int]]) -> "Formula":
        if self.kind == "const":
            return self
        if self.kind == "lit":
            v = env.get(self.var)  # type: ignore[arg-type]
            if v is None:
                return self
            return Formula("const", val=(1 - v if self.neg else v))
        L = self.left.restrict(env)  # type: ignore[union-attr]
        R = self.right.restrict(env)  # type: ignore[union-attr]
        if self.kind == "AND":
            if (L.kind == "const" and L.val == 0) or (R.kind == "const" and R.val == 0):
                return Formula("const", val=0)
            if L.kind == "const" and L.val == 1:
                return R
            if R.kind == "const" and R.val == 1:
                return L
        elif self.kind == "OR":
            if (L.kind == "const" and L.val == 1) or (R.kind == "const" and R.val == 1):
                return Formula("const", val=1)
            if L.kind == "const" and L.val == 0:
                return R
            if R.kind == "const" and R.val == 0:
                return L
        return Formula(self.kind, left=L, right=R)


def build_parity_formula(indices: List[int], negated: bool = False) -> Formula:
    """Recursive balanced De Morgan formula for Parity (or ¬Parity) on indices."""
    if len(indices) == 1:
        return Formula("lit", var=indices[0], neg=negated)
    mid = len(indices) // 2
    left_idx, right_idx = indices[:mid], indices[mid:]
    if not negated:
        # u ^ v = (u & !v) | (!u & v)
        u = build_parity_formula(left_idx, False)
        nu = build_parity_formula(left_idx, True)
        v = build_parity_formula(right_idx, False)
        nv = build_parity_formula(right_idx, True)
        return Formula(
            "OR",
            left=Formula("AND", left=u, right=nv),
            right=Formula("AND", left=nu, right=v),
        )
    # !(u ^ v) = (u & v) | (!u & !v)
    u = build_parity_formula(left_idx, False)
    nu = build_parity_formula(left_idx, True)
    v = build_parity_formula(right_idx, False)
    nv = build_parity_formula(right_idx, True)
    return Formula(
        "OR",
        left=Formula("AND", left=u, right=v),
        right=Formula("AND", left=nu, right=nv),
    )


def circuit_parity_dag_size(n: int) -> int:
    """De Morgan DAG gate count for n-bit Parity: (n - 1) XOR gadgets × 5 gates each."""
    return 5 * (n - 1)


# ---------------------------------------------------------------------------
# 2. SHANNON'S COUNTING CHASM (THEOREM 5.6)
# ---------------------------------------------------------------------------

def demo_shannon_chasm() -> None:
    print("=" * 72)
    print("2. SHANNON'S COUNTING CHASM (Theorem 5.6: S(f) >= 2^(n/3) for almost all f)")
    print("=" * 72)
    print(f"{'n':>4} | {'log2(#funcs) = 2^n':>20} | {'s = n^2 -> s^2':>16} | {'Shannon s=2^(n/3) -> s^2':>25}")
    print("-" * 72)
    for n in [4, 8, 12, 16, 20, 24]:
        log_funcs = 1 << n
        poly_s = n * n
        shan_s = max(1, int(2 ** (n / 3)))
        print(
            f"{n:>4} | {log_funcs:>20,} | {poly_s**2:>16,} | {shan_s**2:>25,}"
        )
    print("Observation: 2^n crushes every polynomial s^2 (and even (2^(n/3))^2 = 2^(2n/3))!\n")


# ---------------------------------------------------------------------------
# 3. SUBBOTOVSKAYA'S RANDOM RESTRICTION SHRINKAGE EXPERIMENT
# ---------------------------------------------------------------------------

def demo_random_restrictions(n: int = 8, trials: int = 1000, seed: int = 42) -> None:
    print("=" * 72)
    print(f"3. SUBBOTOVSKAYA RANDOM RESTRICTION EXPERIMENT (n={n} Parity Formula, {trials} trials)")
    print("=" * 72)
    rng = random.Random(seed)
    f = build_parity_formula(list(range(n)))
    base_leaves = f.leaves()

    # Sanity-check exact parity on 20 random inputs
    for _ in range(20):
        x = [rng.randint(0, 1) for _ in range(n)]
        assert f.eval(x) == (sum(x) % 2), "Parity formula mismatch!"

    print(f"Base formula size L(PAR_{n}) = {base_leaves} leaves  (vs. DAG circuit size S = {circuit_parity_dag_size(n)} gates)")
    print(f"{'Keep k':>6} | {'p = k/n':>7} | {'Avg Leaves':>11} | {'Linear (L*p)':>13} | {'Subb. (L*p^1.5)':>15} | {'Exact k^2':>9}")
    print("-" * 72)
    for k in [7, 6, 5, 4, 3, 2, 1]:
        p = k / n
        total = 0
        for _ in range(trials):
            free = set(rng.sample(range(n), k))
            env = {i: (None if i in free else rng.randint(0, 1)) for i in range(n)}
            total += f.restrict(env).leaves()
        avg = total / trials
        print(
            f"{k:>6} | {p:>7.3f} | {avg:>11.2f} | {base_leaves * p:>13.2f} | "
            f"{base_leaves * (p ** 1.5):>15.2f} | {k * k:>9}"
        )
    print("Observation: Random restrictions shrink formulas strictly faster than linearly!\n")


# ---------------------------------------------------------------------------
# 4. WIGDERSON'S PRIME VS. COMPOSITE COMMUNICATION PUZZLE (p. 53)
# ---------------------------------------------------------------------------

def is_prime(num: int) -> bool:
    if num < 2:
        return False
    if num % 2 == 0:
        return num == 2
    d = 3
    while d * d <= num:
        if num % d == 0:
            return False
        d += 2
    return True


def demo_prime_composite_puzzle(bit_len: int = 12, pairs: int = 5, seed: int = 17) -> None:
    print("=" * 72)
    print(f"4. WIGDERSON'S PRIME VS. COMPOSITE PUZZLE (p. 53, n={bit_len}-bit inputs)")
    print("=" * 72)
    rng = random.Random(seed)
    lo, hi = 1 << (bit_len - 1), (1 << bit_len) - 1
    primes = [v for v in range(lo, hi + 1) if is_prime(v)]
    composites = [v for v in range(lo, hi + 1) if not is_prime(v)]
    bound = 10 * bit_len

    for idx in range(1, pairs + 1):
        x = rng.choice(primes)
        y = rng.choice(composites)
        # Find smallest z < 10n with x != y (mod z)
        witness = next(z for z in range(2, bound) if (x % z) != (y % z))
        print(
            f"Pair {idx}: Prime x={x:<5} | Composite y={y:<5}  =>  "
            f"smallest z < {bound}: z = {witness}  (x mod z = {x % witness}, y mod z = {y % witness})"
        )
    print("Open Challenge: Prove Alice (x) & Bob (y) cannot agree on such z < 10n in O(log n) bits -> proves Conj. 5.11!\n")


def main() -> None:
    print("=" * 72)
    print("1. PARITY SIZE GAP: BOOLEAN CIRCUIT (DAG) vs. BOOLEAN FORMULA (TREE)")
    print("=" * 72)
    print(f"{'n':>4} | {'DAG Circuit S(PAR_n) = 5(n-1)':>30} | {'Tree Formula L(PAR_n)':>24}")
    print("-" * 72)
    for n in [2, 4, 8, 16]:
        f = build_parity_formula(list(range(n)))
        print(f"{n:>4} | {circuit_parity_dag_size(n):>30} | {f.leaves():>24}")
    print()

    demo_shannon_chasm()
    demo_random_restrictions(n=8, trials=800)
    demo_prime_composite_puzzle(bit_len=12, pairs=5)


if __name__ == "__main__":
    main()
