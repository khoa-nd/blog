#!/usr/bin/env python3
"""
Day 11 Hands-On Lab: NP-Completeness & Witness-Preserving Reductions
Companion to Avi Wigderson, Mathematics and Computation (2019), Chapter 3 (§3.8-3.9).

What this script demonstrates (using only Python's standard library):
  1. Wigderson's exact SAT vs. UNSAT formulas (p. 31) with unit-propagation trace.
  2. Exact SAT -> 3-Coloring (3COL) gadget compiler:
     - Uses a shared palette triangle {0=FALSE, 1=TRUE, 2=BASE}
     - Compiles NOT, OR, and AND gates into exact 3-colorable subgraph gadgets
     - Solves 3COL on the compiled graph and translates the coloring witness
       BACK into a satisfying Boolean assignment (witness-to-witness equivalence!).
  3. Classic Karp reduction 3-SAT -> CLIQUE:
     - Turns an m-clause 3-SAT formula into a graph where an m-clique exists
       if and only if the formula is satisfiable, and decodes the clique back
       to the truth assignment.

Run:
    python3 day-11-ch03-np-completeness-problems.py
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations


# =============================================================================
# PART 1: Wigderson's SAT / UNSAT Examples (Book p. 31)
# =============================================================================

def eval_cnf(clauses: list[list[tuple[str, bool]]], assignment: dict[str, bool]) -> bool:
    """Evaluate a CNF formula where each literal is (var_name, is_positive)."""
    for clause in clauses:
        if not any(assignment[v] == pos for v, pos in clause):
            return False
    return True


def unit_propagate_trace(clauses: list[list[tuple[str, bool]]]) -> tuple[dict[str, bool], list[str], bool]:
    """Run unit propagation and record each forced deduction."""
    assigned: dict[str, bool] = {}
    trace: list[str] = []

    changed = True
    while changed:
        changed = False
        for idx, clause in enumerate(clauses, start=1):
            satisfied = False
            unassigned = []
            for var, pos in clause:
                if var in assigned:
                    if assigned[var] == pos:
                        satisfied = True
                        break
                else:
                    unassigned.append((var, pos))
            if satisfied:
                continue
            if not unassigned:
                trace.append(f"Clause {idx} becomes EMPTY -> CONTRADICTION (UNSAT)!")
                return assigned, trace, False
            if len(unassigned) == 1:
                var, pos = unassigned[0]
                assigned[var] = pos
                trace.append(f"Clause {idx} forces {var} = {int(pos)}")
                changed = True
    return assigned, trace, True


def solve_cnf_backtrack(
    clauses: list[list[tuple[str, bool]]], variables: list[str]
) -> dict[str, bool] | None:
    """Exact backtracking SAT solver for small formulas."""
    def dfs(idx: int, assign: dict[str, bool]) -> dict[str, bool] | None:
        # Early pruning if any clause is already falsified
        for clause in clauses:
            if all(v in assign and assign[v] != pos for v, pos in clause):
                return None
        if idx == len(variables):
            return dict(assign)
        v = variables[idx]
        for val in (False, True):
            assign[v] = val
            res = dfs(idx + 1, assign)
            if res is not None:
                return res
        del assign[v]
        return None

    return dfs(0, {})


# =============================================================================
# PART 2: Exact SAT -> 3-Coloring (3COL) Gadget Compiler
# =============================================================================

class ThreeColorGraph:
    """Undirected graph with helper builders for Boolean-to-3COL gate gadgets."""

    def __init__(self) -> None:
        self.adj: dict[str, set[str]] = defaultdict(set)
        self._counter = 0
        # Palette triangle: 0 = FALSE, 1 = TRUE, 2 = BASE (forbidden on wire vertices)
        self.add_edge("P0", "P1")
        self.add_edge("P1", "P2")
        self.add_edge("P0", "P2")

    def fresh(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter}"

    def add_edge(self, u: str, v: str) -> None:
        if u != v:
            self.adj[u].add(v)
            self.adj[v].add(u)

    def add_wire(self, name: str) -> str:
        """Connect wire vertex to BASE (P2) so its color must be in {0, 1}."""
        self.add_edge(name, "P2")
        return name

    def add_not_gate(self, x: str, out: str | None = None) -> str:
        """Enforce out = NOT x using a triangle {P2, x, out}."""
        z = self.add_wire(out or self.fresh("not"))
        self.add_wire(x)
        self.add_edge(x, z)
        return z

    def add_or_gate(self, x: str, y: str, out: str | None = None) -> str:
        """
        Enforce out = (x OR y) using the 12-vertex OR-gate gadget (grounded in
        Wigderson Fig. 9 with the restoring edge (f, not_z) so all 4 input pairs
        strictly force z = x OR y):
          - a = NOT z via edge (z, a) and both adjacent to P2
          - Triangle (b, c, d) attached to (y, x, a) forbids x = y = a,
            which eliminates (0,0,1) and (1,1,0)
          - Pair (e, f) with edges (x,e), (y,e), (e,f), (f,P0), (f,a) forces
            e = 2 and f = 1 whenever x != y, forbidding a = 1 (hence forcing z = 1).
        """
        z = self.add_wire(out or self.fresh("or"))
        self.add_wire(x)
        self.add_wire(y)

        a = self.add_not_gate(z, self.fresh("not_z"))
        b, c, d = self.fresh("b"), self.fresh("c"), self.fresh("d")
        e, f = self.fresh("e"), self.fresh("f")

        # Triangle (b, c, d)
        self.add_edge(b, c)
        self.add_edge(b, d)
        self.add_edge(c, d)
        self.add_edge(y, b)
        self.add_edge(x, c)
        self.add_edge(a, d)

        # Asymmetric detector (e, f)
        self.add_edge(x, e)
        self.add_edge(y, e)
        self.add_edge(e, f)
        self.add_edge(f, "P0")
        self.add_edge(f, a)
        return z

    def add_and_gate(self, x: str, y: str, out: str | None = None) -> str:
        """Enforce out = (x AND y) via De Morgan: NOT( (NOT x) OR (NOT y) )."""
        nx = self.add_not_gate(x)
        ny = self.add_not_gate(y)
        or_n = self.add_or_gate(nx, ny)
        return self.add_not_gate(or_n, out)

    def force_true(self, wire: str) -> None:
        """Force wire to color 1 (TRUE) by connecting it to P0 (FALSE) and P2 (BASE)."""
        self.add_wire(wire)
        self.add_edge(wire, "P0")

    def solve_3coloring(self) -> dict[str, int] | None:
        """Find a legal 3-coloring with P0=0, P1=1, P2=2 using MRV backtracking."""
        colors: dict[str, int] = {"P0": 0, "P1": 1, "P2": 2}
        all_nodes = list(self.adj.keys())

        def backtrack() -> dict[str, int] | None:
            if len(colors) == len(all_nodes):
                return dict(colors)
            # Pick uncolored vertex with fewest available colors (MRV heuristic)
            best_v = None
            best_opts: list[int] | None = None
            for v in all_nodes:
                if v in colors:
                    continue
                used = {colors[nb] for nb in self.adj[v] if nb in colors}
                opts = [c for c in (0, 1, 2) if c not in used]
                if not opts:
                    return None
                if best_opts is None or len(opts) < len(best_opts):
                    best_v, best_opts = v, opts
                    if len(best_opts) == 1:
                        break
            assert best_v is not None and best_opts is not None
            for c in best_opts:
                colors[best_v] = c
                res = backtrack()
                if res is not None:
                    return res
            del colors[best_v]
            return None

        return backtrack()

    def verify_3coloring(self, colors: dict[str, int]) -> bool:
        """Polynomial-time verifier for 3COL."""
        for u, nbs in self.adj.items():
            if colors.get(u) not in (0, 1, 2):
                return False
            for v in nbs:
                if colors[u] == colors[v]:
                    return False
        return True


def compile_cnf_to_3col(
    clauses: list[list[tuple[str, bool]]], variables: list[str]
) -> ThreeColorGraph:
    """Reduce any CNF formula to a 3-Coloring instance."""
    g = ThreeColorGraph()
    neg_cache: dict[str, str] = {}
    for v in variables:
        g.add_wire(v)

    for clause in clauses:
        lit_wires = []
        for var, pos in clause:
            if pos:
                lit_wires.append(var)
            else:
                if var not in neg_cache:
                    neg_cache[var] = g.add_not_gate(var, f"not_{var}")
                lit_wires.append(neg_cache[var])

        cur = lit_wires[0]
        for nxt in lit_wires[1:]:
            cur = g.add_or_gate(cur, nxt)
        # Every clause must evaluate to TRUE (color 1)
        g.force_true(cur)

    return g


# =============================================================================
# PART 3: Classic Karp Reduction — 3-SAT -> CLIQUE
# =============================================================================

def reduce_3sat_to_clique(
    clauses: list[list[tuple[str, bool]]]
) -> tuple[list[tuple[int, int, str, bool]], dict[int, set[int]]]:
    """
    Build the classic Karp 3-SAT -> CLIQUE graph:
      - One vertex per literal occurrence (clause_idx, lit_idx, var, pos)
      - Edge between two vertices iff they belong to DIFFERENT clauses AND
        do NOT contradict each other (i.e., not (var, True) vs (var, False)).
    An m-clique exists iff the m-clause formula is satisfiable!
    """
    nodes: list[tuple[int, int, str, bool]] = []
    for ci, clause in enumerate(clauses):
        for li, (var, pos) in enumerate(clause):
            nodes.append((ci, li, var, pos))

    adj: dict[int, set[int]] = {i: set() for i in range(len(nodes))}
    for i, j in combinations(range(len(nodes)), 2):
        ci, _, vi, pi = nodes[i]
        cj, _, vj, pj = nodes[j]
        if ci != cj and not (vi == vj and pi != pj):
            adj[i].add(j)
            adj[j].add(i)
    return nodes, adj


def find_k_clique(adj: dict[int, set[int]], k: int) -> list[int] | None:
    """Find a clique of size k via simple backtracking."""
    def search(chosen: list[int], candidates: list[int]) -> list[int] | None:
        if len(chosen) == k:
            return list(chosen)
        if len(chosen) + len(candidates) < k:
            return None
        for idx, v in enumerate(candidates):
            next_cands = [u for u in candidates[idx + 1:] if u in adj[v]]
            res = search(chosen + [v], next_cands)
            if res is not None:
                return res
        return None

    return search([], sorted(adj.keys()))


# =============================================================================
# MAIN DEMO
# =============================================================================

def main() -> None:
    print("=" * 72)
    print("DAY 11 LAB: NP-COMPLETENESS & WITNESS-PRESERVING REDUCTIONS (§3.8-3.9)")
    print("=" * 72)

    vars4 = ["x1", "x2", "x3", "x4"]

    # Wigderson p. 31 formulas:
    unsat_formula = [
        [("x1", False), ("x2", True)],
        [("x2", False), ("x3", True)],
        [("x3", False)],
        [("x1", True), ("x3", True), ("x4", True)],
        [("x4", False), ("x1", True)],
    ]
    sat_formula = [
        [("x1", False), ("x2", True)],
        [("x2", False), ("x3", True)],
        [("x1", True), ("x3", True), ("x4", True)],
        [("x4", False), ("x1", True)],
    ]

    print("\n[1] Wigderson's UNSAT Formula (p. 31) — Unit Propagation Dominoes")
    _, trace, ok = unit_propagate_trace(unsat_formula)
    for step in trace:
        print("   ->", step)
    print(f"   Backtracking solver result: {solve_cnf_backtrack(unsat_formula, vars4)}")

    print("\n[2] Wigderson's SAT Formula (p. 31, drop ~x3)")
    sol = solve_cnf_backtrack(sat_formula, vars4)
    print("   Satisfying assignment:", {k: int(v) for k, v in sol.items()} if sol else None)
    assert sol is not None and eval_cnf(sat_formula, sol)

    print("\n[3] Exact SAT -> 3COL Gadget Reduction (Witness-to-Witness)")
    for label, formula, expected_sat in [
        ("UNSAT (5 clauses)", unsat_formula, False),
        ("SAT   (4 clauses)", sat_formula, True),
    ]:
        g = compile_cnf_to_3col(formula, vars4)
        n_verts = len(g.adj)
        n_edges = sum(len(nbs) for nbs in g.adj.values()) // 2
        coloring = g.solve_3coloring()
        print(f"   {label}: compiled to 3COL graph with {n_verts} vertices, {n_edges} edges")
        if coloring is None:
            print("     -> No legal 3-coloring exists (correctly certifies UNSAT!)")
            assert not expected_sat
        else:
            assert expected_sat and g.verify_3coloring(coloring)
            decoded = {v: bool(coloring[v]) for v in vars4}
            assert eval_cnf(formula, decoded)
            print("     -> Legal 3-coloring found & verified!")
            print("     -> Decoded SAT witness from vertex colors:", {k: int(v) for k, v in decoded.items()})

    print("\n[4] Exact 3-SAT -> CLIQUE Reduction (Karp 1972)")
    toy_3sat = [
        [("x1", True), ("x2", False), ("x3", True)],
        [("x1", False), ("x2", True), ("x3", False)],
        [("x1", True), ("x2", True), ("x3", False)],
    ]
    nodes, clique_adj = reduce_3sat_to_clique(toy_3sat)
    k = len(toy_3sat)
    clique = find_k_clique(clique_adj, k)
    assert clique is not None
    print(f"   3-SAT with {k} clauses -> Graph with {len(nodes)} vertices; searching for {k}-clique")
    picked = [nodes[i] for i in clique]
    print("   Found clique literals:", [(f"C{ci+1}", f"{'' if pos else '~'}{var}") for ci, _, var, pos in picked])
    decoded_clique = {"x1": False, "x2": False, "x3": False}
    for _, _, var, pos in picked:
        decoded_clique[var] = pos
    assert eval_cnf(toy_3sat, decoded_clique)
    print("   Decoded SAT assignment:", {k: int(v) for k, v in decoded_clique.items()}, "(verified!)")
    print("\nAll reductions and witness translations verified cleanly.")


if __name__ == "__main__":
    main()
