#!/usr/bin/env python3
"""
Day 20 Lab — Algebraic & Geometric Proof Systems (§6.3 Part 1, pp. 61–65)
Avi Wigderson, "Mathematics and Computation" (2019)

Hands-on verification and automated discovery of proofs across all four
algebraic & geometric proof systems:
  1. Nullstellensatz (NS)   — Automated proof search via linear algebra (automatizability!)
  2. Polynomial Calculus (PC) — Symbolic verification of Figure 14 (refuting φ)
  3. Cutting Planes (CP)    — Step-by-step verifier for Figure 15 & Pigeonhole Principle
  4. Sum-of-Squares (SOS)   — Exact degree-4 SOS certificate for Knapsack (Σ x_i = 1/2)
                              and Lagrange's degree-4 SOS proof of Cauchy-Schwarz

Zero external dependencies (Python 3 standard library only).
"""

from collections import defaultdict
from fractions import Fraction
from itertools import combinations, product
import math


# =============================================================================
# MINIMAL EXACT MULTIVARIATE POLYNOMIAL ENGINE (over Q)
# Monomials are represented as sorted tuples of (var_name, exponent) pairs.
# =============================================================================

class Poly:
    def __init__(self, terms=None):
        self.terms = defaultdict(Fraction)
        if terms:
            for mon, coeff in terms.items():
                c = Fraction(coeff)
                if c != 0:
                    self.terms[mon] += c
        self._prune()

    def _prune(self):
        self.terms = defaultdict(Fraction, {m: c for m, c in self.terms.items() if c != 0})

    @staticmethod
    def const(val):
        return Poly({(): Fraction(val)})

    @staticmethod
    def var(name):
        return Poly({((name, 1),): Fraction(1)})

    def __add__(self, other):
        if not isinstance(other, Poly):
            other = Poly.const(other)
        out = defaultdict(Fraction, self.terms)
        for m, c in other.terms.items():
            out[m] += c
        return Poly(out)

    def __radd__(self, other):
        return self.__add__(other)

    def __neg__(self):
        return Poly({m: -c for m, c in self.terms.items()})

    def __sub__(self, other):
        if not isinstance(other, Poly):
            other = Poly.const(other)
        return self + (-other)

    def __rsub__(self, other):
        return Poly.const(other) - self

    def __mul__(self, other):
        if not isinstance(other, Poly):
            other = Poly.const(other)
        out = defaultdict(Fraction)
        for m1, c1 in self.terms.items():
            for m2, c2 in other.terms.items():
                exps = defaultdict(int, dict(m1))
                for v, e in m2:
                    exps[v] += e
                mon = tuple(sorted((v, e) for v, e in exps.items() if e > 0))
                out[mon] += c1 * c2
        return Poly(out)

    def __rmul__(self, other):
        return self.__mul__(other)

    def degree(self):
        if not self.terms:
            return -1
        return max(sum(e for _, e in m) for m in self.terms)

    def multilinear_reduce(self):
        """Reduce modulo Boolean axioms x^2 - x = 0 (replace any x^k with x)."""
        out = defaultdict(Fraction)
        for m, c in self.terms.items():
            reduced = tuple((v, 1) for v, _ in m)
            out[reduced] += c
        return Poly(out)

    def eval(self, env):
        total = Fraction(0)
        for m, c in self.terms.items():
            val = c
            for v, e in m:
                val *= Fraction(env[v]) ** e
            total += val
        return total

    def is_zero(self):
        return len(self.terms) == 0

    def is_one(self):
        return len(self.terms) == 1 and self.terms.get((), 0) == 1

    def __eq__(self, other):
        if not isinstance(other, Poly):
            other = Poly.const(other)
        return (self - other).is_zero()

    def __repr__(self):
        if not self.terms:
            return "0"
        parts = []
        for m, c in sorted(self.terms.items(), key=lambda kv: (-sum(e for _, e in kv[0]), kv[0])):
            m_str = "*".join(f"{v}^{e}" if e > 1 else v for v, e in m)
            if not m_str:
                parts.append(f"{c}")
            elif c == 1:
                parts.append(m_str)
            elif c == -1:
                parts.append(f"-{m_str}")
            else:
                parts.append(f"{c}*{m_str}")
        return " + ".join(parts).replace("+ -", "- ")


# =============================================================================
# PART 1: POLYNOMIAL CALCULUS (FIGURE 14) & NULLSTELLENSATZ FOR φ
# =============================================================================

def verify_pc_figure14():
    print("=" * 72)
    print("PART 1: Polynomial Calculus (Figure 14) & Nullstellensatz on φ")
    print("=" * 72)
    x, y, z, w = Poly.var("x"), Poly.var("y"), Poly.var("z"), Poly.var("w")

    # Axioms of φ (Figure 13): A1: ¬x∨w, A2: ¬w∨y, A3: ¬y, A4: x∨y∨z, A5: ¬z∨x
    A1 = x * (1 - w)
    A2 = (1 - y) * w
    A3 = y
    A4 = (1 - x) * (1 - y) * (1 - z)
    A5 = (1 - x) * z

    # Check brute-force unsatisfiability over {0,1}^4
    unsat = True
    for vals in product([0, 1], repeat=4):
        env = dict(zip(["x", "y", "z", "w"], vals))
        if all(ax.eval(env) == 0 for ax in [A1, A2, A3, A4, A5]):
            unsat = False
    print(f"All 16 Boolean assignments violate at least one axiom of φ: {unsat}")

    # Exact bottom-up PC tree from Figure 14 (book p. 63)
    p1 = (1 - y) * A1                  # Extension: (1-y)*x*(1-w)
    p2 = x * A2                        # Extension: x*(1-y)*w
    p3 = p1 + p2                       # Addition:  x*(1-y)
    p4 = x * A3                        # Extension: x*y
    p5 = p3 + p4                       # Addition:  x

    p6 = (1 - y) * A5                  # Extension: (1-y)*(1-x)*z
    p7 = A4 + p6                       # Addition:  (1-x)*(1-y)
    p8 = (1 - x) * A3                  # Extension: (1-x)*y
    p9 = p8 + p7                       # Addition:  1 - x

    final = p5 + p9                    # Addition:  x + (1 - x) = 1
    assert p3 == x * (1 - y)
    assert p5 == x
    assert p7 == (1 - x) * (1 - y)
    assert p9 == 1 - x
    assert final.is_one()
    print(f"Figure 14 PC derivation check: p5 = {p5}, p9 = {p9}, p5 + p9 = {final}  [PASS]")

    # Collapsed one-shot Nullstellensatz identity Σ f_i g_i ≡ 1
    g1, g2, g3, g4, g5 = (1 - y), x, Poly.const(1), Poly.const(1), (1 - y)
    ns_sum = A1 * g1 + A2 * g2 + A3 * g3 + A4 * g4 + A5 * g5
    max_deg = max((f * g).degree() for f, g in zip([A1, A2, A3, A4, A5], [g1, g2, g3, g4, g5]))
    assert ns_sum.is_one()
    print(f"Nullstellensatz certificate Σ f_i g_i = {ns_sum} (degree {max_deg})  [PASS]")


# =============================================================================
# PART 2: AUTOMATIZABILITY — AUTOMATICALLY DISCOVERING AN NS PROOF VIA LINALG
# =============================================================================

def solve_linear_system(A, b):
    """Exact Gaussian elimination over Q (Fraction) to find one solution to Ax = b."""
    m = len(A)
    n = len(A[0])
    M = [list(row) + [b[i]] for i, row in enumerate(A)]
    pivots = []
    r = 0
    for c in range(n):
        pivot = None
        for i in range(r, m):
            if M[i][c] != 0:
                pivot = i
                break
        if pivot is None:
            continue
        M[r], M[pivot] = M[pivot], M[r]
        scale = M[r][c]
        M[r] = [val / scale for val in M[r]]
        for i in range(m):
            if i != r and M[i][c] != 0:
                factor = M[i][c]
                M[i] = [M[i][j] - factor * M[r][j] for j in range(n + 1)]
        pivots.append((r, c))
        r += 1
    for i in range(r, m):
        if M[i][n] != 0:
            return None  # No solution at this degree
    sol = [Fraction(0)] * n
    for row_idx, col_idx in pivots:
        sol[col_idx] = M[row_idx][n]
    return sol


def auto_find_nullstellensatz(axioms, vars_list, max_deg):
    """
    Automatizability in action: reduce degree-d Nullstellensatz proof search
    (modulo x^2 - x) to a linear system over Q!
    """
    # All multilinear monomials up to degree max_deg
    all_mons = [()]
    for d in range(1, max_deg + 1):
        for comb in combinations(vars_list, d):
            all_mons.append(tuple((v, 1) for v in sorted(comb)))
    mon_to_row = {m: i for i, m in enumerate(all_mons)}

    # Unknown coefficients: for each axiom f_i and each monomial u with deg(f_i)+deg(u) <= max_deg
    unknowns = []
    columns = []
    for idx, f in enumerate(axioms):
        f_deg = f.degree()
        for u in all_mons:
            if f_deg + len(u) <= max_deg:
                prod_poly = (f * Poly({u: 1})).multilinear_reduce()
                col = [Fraction(0)] * len(all_mons)
                for m, c in prod_poly.terms.items():
                    if m in mon_to_row:
                        col[mon_to_row[m]] = c
                unknowns.append((idx, u))
                columns.append(col)

    # Transpose columns into matrix A
    A = [[columns[j][i] for j in range(len(columns))] for i in range(len(all_mons))]
    b = [Fraction(1) if m == () else Fraction(0) for m in all_mons]
    sol = solve_linear_system(A, b)
    if sol is None:
        return None
    gs = [Poly() for _ in axioms]
    for (idx, u), coeff in zip(unknowns, sol):
        if coeff != 0:
            gs[idx] = gs[idx] + Poly({u: coeff})
    return gs


def demo_automatizability():
    print("\n" + "=" * 72)
    print("PART 2: Automatizability — Linear Algebra Discovers an NS Proof of φ")
    print("=" * 72)
    x, y, z, w = Poly.var("x"), Poly.var("y"), Poly.var("z"), Poly.var("w")
    axioms = [x * (1 - w), (1 - y) * w, y, (1 - x) * (1 - y) * (1 - z), (1 - x) * z]
    for d in [2, 3]:
        gs = auto_find_nullstellensatz(axioms, ["x", "y", "z", "w"], d)
        if gs is None:
            print(f"  Degree <= {d}: No Nullstellensatz proof exists.")
        else:
            check = sum((f * g for f, g in zip(axioms, gs)), Poly()).multilinear_reduce()
            assert check.is_one()
            print(f"  Degree <= {d}: FOUND automated NS proof! Σ f_i g_i ≡ {check} (mod x^2-x)")
            for i, g in enumerate(gs, 1):
                print(f"    g_{i} = {g}")
            break


# =============================================================================
# PART 3: CUTTING PLANES (FIGURE 15) & 2-LINE PROOF OF PIGEONHOLE PRINCIPLE
# =============================================================================

class LinearIneq:
    """Represents Σ coeffs[v] * v >= rhs (all integer coefficients)."""
    def __init__(self, coeffs, rhs):
        self.coeffs = {v: int(c) for v, c in coeffs.items() if c != 0}
        self.rhs = int(rhs)

    def add(self, other):
        merged = defaultdict(int, self.coeffs)
        for v, c in other.coeffs.items():
            merged[v] += c
        return LinearIneq(merged, self.rhs + other.rhs)

    def div_round(self, c):
        assert c > 0 and all(v % c == 0 for v in self.coeffs.values()), "c must divide all coeffs"
        new_coeffs = {k: v // c for k, v in self.coeffs.items()}
        new_rhs = math.ceil(self.rhs / c)
        return LinearIneq(new_coeffs, new_rhs)

    def is_contradiction(self):
        return len(self.coeffs) == 0 and self.rhs >= 1

    def __repr__(self):
        if not self.coeffs:
            return f"0 >= {self.rhs}"
        lhs = " + ".join(f"{c}*{v}" for v, c in sorted(self.coeffs.items())).replace("+ -", "- ")
        return f"{lhs} >= {self.rhs}"


def verify_cutting_planes():
    print("\n" + "=" * 72)
    print("PART 3: Cutting Planes (Figure 15) & Short Proof of PHP^{n+1}_n")
    print("=" * 72)
    # Axioms of φ as linear inequalities (book p. 64)
    A1 = LinearIneq({"w": 1, "x": -1}, 0)           # w + (1 - x) >= 1
    A2 = LinearIneq({"y": 1, "w": -1}, 0)           # (1 - w) + y >= 1
    A3 = LinearIneq({"y": -1}, 0)                   # 1 - y >= 1
    A4 = LinearIneq({"x": 1, "y": 1, "z": 1}, 1)    # x + y + z >= 1
    A5 = LinearIneq({"x": 1, "z": -1}, 0)           # x + (1 - z) >= 1

    # Left branch
    s1 = A1.add(A2)          # y - x >= 0
    s2 = s1.add(A3)          # -x >= 0
    # Right branch
    s3 = A4.add(A5)          # 2x + y >= 1
    s4 = s3.add(A3)          # 2x >= 1
    s5 = s4.div_round(2)     # Chvátal-Gomory cut: x >= ceil(1/2) = 1
    # Contradiction
    s6 = s2.add(s5)          # 0 >= 1
    assert s6.is_contradiction()
    print(f"  Left branch:  A1 + A2 -> ({s1}), + A3 -> ({s2})")
    print(f"  Right branch: A4 + A5 -> ({s3}), + A3 -> ({s4}), /2 & ceil -> ({s5})")
    print(f"  Final line:   ({s2}) + ({s5}) -> ({s6})  [CONTRADICTION VERIFIED]")

    # 2-line Cutting Planes refutation of PHP^{n+1}_n (p. 64)
    n = 10
    m = n + 1
    pigeon_sum = LinearIneq({}, 0)
    for i in range(m):
        pigeon_sum = pigeon_sum.add(LinearIneq({f"x_{i}_{j}": 1 for j in range(n)}, 1))
    hole_sum = LinearIneq({}, 0)
    for j in range(n):
        # Σ_i x_ij <= 1  <=>  -Σ_i x_ij >= -1
        hole_sum = hole_sum.add(LinearIneq({f"x_{i}_{j}": -1 for i in range(m)}, -1))
    php_contra = pigeon_sum.add(hole_sum)
    assert php_contra.is_contradiction()
    print(f"  PHP^{m}_{n} CP refutation: Σ(pigeons) + Σ(holes) -> ({php_contra})  [ONLY {m+n} ADDITIONS!]")


# =============================================================================
# PART 4: SUM-OF-SQUARES (SOS) — DEGREE-4 KNAPSACK & CAUCHY-SCHWARZ
# =============================================================================

def verify_sos_certificates():
    print("\n" + "=" * 72)
    print("PART 4: Sum-of-Squares (SOS) — Degree-4 Knapsack & Cauchy-Schwarz")
    print("=" * 72)
    # Footnote 8 (p. 65): x_1 + ... + x_n = 1/2 has NO {0,1} solution.
    # Exact minimal Degree-4 SOS certificate (valid for ALL n >= 2!):
    #   4*(Σ x_i - 1/2)^2 - 4*Σ(x_i^2 - x_i) + 8*Σ_{i<j}[x_i^2(x_j^2 - x_j) + x_j(x_i^2 - x_i)]
    #   ≡ 1 + 8 * Σ_{i<j} (x_i * x_j)^2
    for n in [2, 3, 4, 5]:
        xs = [Poly.var(f"x{i}") for i in range(1, n + 1)]
        S = sum(xs, Poly())
        f0 = S - Fraction(1, 2)

        # Ideal part: Σ f_i g_i
        ideal_part = 4 * f0 * f0
        for xi in xs:
            ideal_part = ideal_part - 4 * (xi * xi - xi)
        for i in range(n):
            for j in range(i + 1, n):
                xi, xj = xs[i], xs[j]
                ideal_part = ideal_part + 8 * (xi * xi * (xj * xj - xj) + xj * (xi * xi - xi))

        # SOS part: 1 + Σ h_k^2
        squares = [xi * xj for i, xi in enumerate(xs) for xj in xs[i + 1:]]
        sos_part = Poly.const(1) + 8 * sum((h * h for h in squares), Poly())

        assert ideal_part == sos_part
        print(f"  Knapsack n={n} (Σ x_i = 1/2): exact SOS identity verified! "
              f"degree={sos_part.degree()} (constant!), #squares={len(squares)}")

    # Footnote 10 (p. 65): Degree-4 SOS proof of Cauchy-Schwarz (Lagrange identity)
    n = 3
    xs = [Poly.var(f"x{i}") for i in range(1, n + 1)]
    ys = [Poly.var(f"y{i}") for i in range(1, n + 1)]
    dot = sum((xi * yi for xi, yi in zip(xs, ys)), Poly())
    lhs = sum((xi * xi for xi in xs), Poly()) * sum((yi * yi for yi in ys), Poly()) - dot * dot
    rhs = sum(((xs[i] * ys[j] - xs[j] * ys[i]) * (xs[i] * ys[j] - xs[j] * ys[i])
               for i in range(n) for j in range(i + 1, n)), Poly())
    assert lhs == rhs
    print(f"  Cauchy-Schwarz (n={n}): (Σx^2)(Σy^2) - (Σxy)^2 == Σ_(i<j)(x_i y_j - x_j y_i)^2 "
          f"(degree {rhs.degree()})  [PASS]")


if __name__ == "__main__":
    verify_pc_figure14()
    demo_automatizability()
    verify_cutting_planes()
    verify_sos_certificates()
    print("\nAll Day 20 algebraic & geometric proof verifications passed!")
