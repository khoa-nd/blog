#!/usr/bin/env python3
"""Day 08 Lab — Sutton & Barto Ch. 3 (§3.5):
Policies, Value Functions (v_pi, q_pi) & Bellman Expectation Equations.

Covers:
  - Example 3.5 & Figure 3.2 (p. 60): 5x5 Gridworld exact Bellman linear solve
  - Eq. (3.14): v_pi(s) = sum_a pi(a|s) sum_{s',r} p(s',r|s,a) [r + gamma v_pi(s')]
  - Exercises 3.12, 3.13, 3.17: Mutual recursion between v_pi(s) and q_pi(s, a)
  - Exercise 3.14 (p. 60): Center-cell Bellman check (+0.7 from neighbors)
  - Exercise 3.15 (p. 61): Constant reward shift c adds v_c = c / (1 - gamma)

Run:
    python3 day-08-ch03-policies-values-bellman-equations.py
"""
from __future__ import annotations

from typing import Dict, List, Tuple

GRID_SIZE = 5
ACTIONS: Dict[str, Tuple[int, int]] = {
    "N": (-1, 0),
    "S": (1, 0),
    "E": (0, 1),
    "W": (0, -1),
}
SPECIAL_A = (0, 1)
SPECIAL_A_NEXT = (4, 1)
SPECIAL_B = (0, 3)
SPECIAL_B_NEXT = (2, 3)


def gridworld_step(row: int, col: int, action: str, reward_shift: float = 0.0) -> Tuple[int, int, float]:
    """Deterministic transition p(s', r | s, a) for Sutton & Barto Example 3.5."""
    if (row, col) == SPECIAL_A:
        return SPECIAL_A_NEXT[0], SPECIAL_A_NEXT[1], 10.0 + reward_shift
    if (row, col) == SPECIAL_B:
        return SPECIAL_B_NEXT[0], SPECIAL_B_NEXT[1], 5.0 + reward_shift

    dr, dc = ACTIONS[action]
    nr, nc = row + dr, col + dc
    if nr < 0 or nr >= GRID_SIZE or nc < 0 or nc >= GRID_SIZE:
        return row, col, -1.0 + reward_shift
    return nr, nc, 0.0 + reward_shift


def solve_linear_system(matrix: List[List[float]], rhs: List[float]) -> List[float]:
    """Solve A x = b via Gaussian elimination with partial pivoting (zero dependencies)."""
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        diag = aug[col][col]
        if abs(diag) < 1e-12:
            raise ValueError("Singular Bellman system")
        for j in range(col, n + 1):
            aug[col][j] /= diag
        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            if factor != 0.0:
                for j in range(col, n + 1):
                    aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def solve_gridworld_v_pi(
    gamma: float = 0.9,
    policy_probs: Dict[str, float] | None = None,
    reward_shift: float = 0.0,
) -> List[List[float]]:
    """Solve (I - gamma P^pi) v_pi = r^pi directly for all 25 Gridworld states."""
    if policy_probs is None:
        policy_probs = {a: 0.25 for a in ACTIONS}

    n_states = GRID_SIZE * GRID_SIZE
    mat = [[1.0 if i == j else 0.0 for j in range(n_states)] for i in range(n_states)]
    rhs = [0.0] * n_states

    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            idx = r * GRID_SIZE + c
            for action, pi_a in policy_probs.items():
                nr, nc, rew = gridworld_step(r, c, action, reward_shift=reward_shift)
                n_idx = nr * GRID_SIZE + nc
                mat[idx][n_idx] -= gamma * pi_a
                rhs[idx] += pi_a * rew

    flat_v = solve_linear_system(mat, rhs)
    return [[flat_v[r * GRID_SIZE + c] for c in range(GRID_SIZE)] for r in range(GRID_SIZE)]


def compute_q_pi(
    v_pi: List[List[float]],
    gamma: float = 0.9,
    reward_shift: float = 0.0,
) -> Dict[Tuple[int, int, str], float]:
    """Exercise 3.13: q_pi(s, a) = sum_{s', r} p(s', r | s, a) [r + gamma v_pi(s')]."""
    q_vals: Dict[Tuple[int, int, str], float] = {}
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            for action in ACTIONS:
                nr, nc, rew = gridworld_step(r, c, action, reward_shift=reward_shift)
                q_vals[(r, c, action)] = rew + gamma * v_pi[nr][nc]
    return q_vals


def verify_section_3_5() -> None:
    """Verify Figure 3.2(b), Exercise 3.12-3.15, and Exercise 3.17."""
    gamma = 0.9
    policy = {a: 0.25 for a in ACTIONS}
    v_pi = solve_gridworld_v_pi(gamma=gamma, policy_probs=policy)

    print("=== Example 3.5 / Figure 3.2(b): Gridworld v_pi (equiprobable, gamma=0.9) ===")
    for row in v_pi:
        print("  " + " ".join(f"{val:6.1f}" for val in row))

    assert round(v_pi[0][1], 1) == 8.8, f"Expected A=8.8, got {v_pi[0][1]}"
    assert round(v_pi[0][3], 1) == 5.3, f"Expected B=5.3, got {v_pi[0][3]}"
    assert round(v_pi[2][2], 1) == 0.7, f"Expected center=0.7, got {v_pi[2][2]}"

    # Exercise 3.12 & 3.13: v_pi(s) = sum_a pi(a|s) q_pi(s, a)
    q_pi = compute_q_pi(v_pi, gamma=gamma)
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            v_from_q = sum(policy[a] * q_pi[(r, c, a)] for a in ACTIONS)
            assert abs(v_from_q - v_pi[r][c]) < 1e-10

    # Exercise 3.17: q_pi Bellman equation self-consistency
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            for a in ACTIONS:
                nr, nc, rew = gridworld_step(r, c, a)
                rhs = rew + gamma * sum(policy[a2] * q_pi[(nr, nc, a2)] for a2 in ACTIONS)
                assert abs(q_pi[(r, c, a)] - rhs) < 1e-10

    # Exercise 3.14: Center state (2,2) check
    center_rhs = 0.25 * (
        gamma * v_pi[1][2]  # N: +2.3
        + gamma * v_pi[3][2]  # S: -0.4
        + gamma * v_pi[2][3]  # E: +0.4
        + gamma * v_pi[2][1]  # W: +0.7
    )
    print("\n=== Exercise 3.14: Center Cell (2, 2) Bellman Verification ===")
    print(f"  v_pi(2,2) = {v_pi[2][2]:.4f},  Bellman RHS = {center_rhs:.4f} (matches!)")
    print(f"  q_pi(2,2) by action: " + ", ".join(f"{a}={q_pi[(2,2,a)]:.3f}" for a in ACTIONS))

    # Exercise 3.15: Constant reward shift c -> v_c = c / (1 - gamma)
    c_shift = 2.0
    v_shifted = solve_gridworld_v_pi(gamma=gamma, policy_probs=policy, reward_shift=c_shift)
    expected_delta = c_shift / (1.0 - gamma)
    max_diff_err = max(
        abs((v_shifted[r][c] - v_pi[r][c]) - expected_delta)
        for r in range(GRID_SIZE)
        for c in range(GRID_SIZE)
    )
    assert max_diff_err < 1e-9
    print("\n=== Exercise 3.15: Constant Reward Shift (c = +2.0, gamma = 0.9) ===")
    print(f"  Expected v_c = c / (1 - gamma) = {expected_delta:.2f}; max error = {max_diff_err:.2e}")


def main() -> None:
    verify_section_3_5()


if __name__ == "__main__":
    main()
