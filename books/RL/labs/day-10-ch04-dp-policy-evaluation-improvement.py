#!/usr/bin/env python3
"""
Day 10 Hands-On Lab — Sutton & Barto (2nd Ed.), Chapter 4, Sections 4.1–4.2
Iterative Policy Evaluation & Policy Improvement

Covers:
  1. Example 4.1 & Figure 4.1: 4x4 Gridworld iterative policy evaluation
     (comparing two-array Eq. 4.5 vs. in-place sweeps).
  2. Policy Improvement (Eq. 4.9): greedy policy w.r.t. v_k and verifying
     that the greedy policy becomes optimal by k = 3.
  3. Exercise 4.1: Computing q_pi(11, down) and q_pi(7, down).
  4. Exercise 4.2: Adding state 15 below state 13 (Cases A & B).
  5. Exercise 4.3: Iterative action-value policy evaluation for q_pi(s, a).

Run:
  python3 day-10-ch04-dp-policy-evaluation-improvement.py
"""

from __future__ import annotations

ACTIONS = ("up", "down", "left", "right")
ARROWS = {"up": "↑", "down": "↓", "left": "←", "right": "→"}
DELTAS = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
TERMINALS = {0, 15}  # grid cells 0 (top-left) and 15 (bottom-right) represent one terminal state


def step_gridworld(state: int, action: str) -> tuple[int, float]:
    """Deterministic dynamics for Sutton & Barto Example 4.1 (4x4 Gridworld)."""
    if state in TERMINALS:
        return state, 0.0
    r, c = divmod(state, 4)
    dr, dc = DELTAS[action]
    nr, nc = r + dr, c + dc
    if 0 <= nr < 4 and 0 <= nc < 4:
        return nr * 4 + nc, -1.0
    return state, -1.0  # bumping off the grid leaves state unchanged


def iterative_policy_evaluation(
    theta: float = 1e-6,
    gamma: float = 1.0,
    in_place: bool = False,
    snapshots: tuple[int, ...] = (0, 1, 2, 3, 10),
) -> tuple[list[float], int, dict[int, list[float]]]:
    """Evaluate the equiprobable random policy on the 4x4 Gridworld."""
    V = [0.0] * 16
    saved: dict[int, list[float]] = {}
    if 0 in snapshots:
        saved[0] = V.copy()

    sweeps = 0
    while True:
        delta = 0.0
        sweeps += 1
        src = V if in_place else V.copy()
        new_V = V if in_place else [0.0] * 16

        for s in range(16):
            if s in TERMINALS:
                continue
            v_old = V[s]
            val = 0.0
            for a in ACTIONS:
                ns, rew = step_gridworld(s, a)
                val += 0.25 * (rew + gamma * src[ns])
            new_V[s] = val
            delta = max(delta, abs(v_old - val))

        V = new_V
        if sweeps in snapshots:
            saved[sweeps] = V.copy()
        if delta < theta:
            break

    return V, sweeps, saved


def q_from_v(V: list[float], state: int, action: str, gamma: float = 1.0) -> float:
    """Equation (4.6): q_pi(s, a) = sum_{s', r} p(s', r | s, a) [r + gamma * v_pi(s')]."""
    if state in TERMINALS:
        return 0.0
    ns, rew = step_gridworld(state, action)
    return rew + gamma * V[ns]


def greedy_policy(V: list[float], gamma: float = 1.0, tol: float = 1e-9) -> dict[int, list[str]]:
    """Equation (4.9): all maximizing actions per nonterminal state."""
    policy: dict[int, list[str]] = {}
    for s in range(16):
        if s in TERMINALS:
            policy[s] = []
            continue
        qs = {a: q_from_v(V, s, a, gamma) for a in ACTIONS}
        max_q = max(qs.values())
        policy[s] = [a for a in ACTIONS if abs(qs[a] - max_q) <= tol]
    return policy


def format_grid(V: list[float]) -> str:
    lines = []
    for r in range(4):
        row = " ".join(f"{V[r * 4 + c]:6.1f}" for c in range(4))
        lines.append("  " + row)
    return "\n".join(lines)


def format_policy(policy: dict[int, list[str]]) -> str:
    lines = []
    for r in range(4):
        cells = []
        for c in range(4):
            s = r * 4 + c
            if s in TERMINALS:
                cells.append("  [T] ")
            else:
                syms = "".join(ARROWS[a] for a in policy[s])
                cells.append(f"{syms:^6}")
        lines.append("  " + " ".join(cells))
    return "\n".join(lines)


def solve_exercise_4_2(state13_down_to_15: bool, theta: float = 1e-9) -> dict[int, float]:
    """Exercise 4.2: Add state 15 below state 13 (left->12, up->13, right->14, down->15)."""
    # Use ID 99 for the new state 15 so it doesn't collide with bottom-right terminal cell 15.
    states = list(range(1, 15)) + [99]
    V = {s: 0.0 for s in range(16)}
    V[99] = 0.0

    def step_ext(s: int, a: str) -> tuple[int, float]:
        if s == 99:
            nxt = {"left": 12, "up": 13, "right": 14, "down": 99}[a]
            return nxt, -1.0
        if state13_down_to_15 and s == 13 and a == "down":
            return 99, -1.0
        return step_gridworld(s, a)

    while True:
        delta = 0.0
        for s in states:
            old = V[s]
            V[s] = sum(0.25 * (r + V[ns]) for a in ACTIONS for ns, r in [step_ext(s, a)])
            delta = max(delta, abs(old - V[s]))
        if delta < theta:
            break
    return V


def evaluate_action_values(theta: float = 1e-6, gamma: float = 1.0) -> tuple[dict[tuple[int, str], float], int]:
    """Exercise 4.3: Direct iterative policy evaluation on q_k(s, a)."""
    Q = {(s, a): 0.0 for s in range(16) for a in ACTIONS}
    sweeps = 0
    while True:
        delta = 0.0
        sweeps += 1
        for s in range(1, 15):
            for a in ACTIONS:
                old = Q[(s, a)]
                ns, rew = step_gridworld(s, a)
                if ns in TERMINALS:
                    nxt_val = 0.0
                else:
                    nxt_val = sum(0.25 * Q[(ns, a2)] for a2 in ACTIONS)
                Q[(s, a)] = rew + gamma * nxt_val
                delta = max(delta, abs(old - Q[(s, a)]))
        if delta < theta:
            break
    return Q, sweeps


def main() -> None:
    print("=" * 68)
    print("Day 10 Lab — Iterative Policy Evaluation & Policy Improvement (§4.1–4.2)")
    print("=" * 68)

    # 1. Two-array vs In-place Iterative Policy Evaluation
    V_two, sweeps_two, snaps = iterative_policy_evaluation(theta=1e-6, in_place=False)
    V_inp, sweeps_inp, _ = iterative_policy_evaluation(theta=1e-6, in_place=True)

    print(f"\n[1] Convergence speed (theta = 1e-6):")
    print(f"    Two-array sweeps : {sweeps_two}")
    print(f"    In-place sweeps  : {sweeps_inp}  ({sweeps_two / sweeps_inp:.2f}x fewer sweeps)")

    opt_policy = greedy_policy(V_two)
    for k in (1, 2, 3, 10):
        pi_k = greedy_policy(snaps[k])
        is_opt = all(pi_k[s] == opt_policy[s] for s in range(1, 15))
        print(f"\n--- k = {k} (Two-array v_k) | Greedy policy optimal? {is_opt} ---")
        print(format_grid(snaps[k]))

    print("\n--- k = ∞ (Converged v_pi) ---")
    print(format_grid(V_two))
    print("\n--- Greedy Policy w.r.t. v_pi (Optimal!) ---")
    print(format_policy(opt_policy))

    # 2. Exercise 4.1
    print("\n[2] Exercise 4.1 — Action Values under Equiprobable Random Policy:")
    print(f"    q_pi(11, down) = {q_from_v(V_two, 11, 'down'):.2f}  (lands directly in terminal state)")
    print(f"    q_pi(7,  down) = {q_from_v(V_two, 7, 'down'):.2f}  (= -1 + v_pi(11) = -1 + (-14))")

    # 3. Exercise 4.2
    V_ex42_a = solve_exercise_4_2(state13_down_to_15=False)
    V_ex42_b = solve_exercise_4_2(state13_down_to_15=True)
    print("\n[3] Exercise 4.2 — Adding State 15 below State 13:")
    print(f"    Case A (original transitions unchanged)  : v_pi(15) = {V_ex42_a[99]:.4f}, v_pi(13) = {V_ex42_a[13]:.4f}")
    print(f"    Case B (state 13 'down' goes to state 15): v_pi(15) = {V_ex42_b[99]:.4f}, v_pi(13) = {V_ex42_b[13]:.4f}")

    # 4. Exercise 4.3
    Q_direct, q_sweeps = evaluate_action_values(theta=1e-6)
    print(f"\n[4] Exercise 4.3 — Direct q_k Iteration ({q_sweeps} in-place sweeps):")
    print(f"    q_pi(11, down) = {Q_direct[(11, 'down')]:.2f}, q_pi(7, down) = {Q_direct[(7, 'down')]:.2f}")


if __name__ == "__main__":
    main()
