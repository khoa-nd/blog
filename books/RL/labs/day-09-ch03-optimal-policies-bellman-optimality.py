"""
Day 09 Lab — Optimal Policies & Bellman Optimality Equations (Sutton & Barto §3.6–3.8)
Zero-dependency pure Python script reproducing:
  1. Example 3.8 & Figure 3.5: Exact optimal value function v* and optimal policies π*
     for the 5x5 Gridworld, plus Exercise 3.24 analytic verification of v*(A).
  2. Example 3.9: Exact nonlinear Bellman optimality solution (v*(h), v*(l)) and q*
     for the Recycling Robot across multiple parameter regimes.
  3. Exercise 3.22: Discount factor γ policy flip in the 2-action continuing MDP.
"""

from __future__ import annotations

ACTIONS = [("N", -1, 0), ("S", 1, 0), ("W", 0, -1), ("E", 0, 1)]
ARROWS = {"N": "↑", "S": "↓", "W": "←", "E": "→"}


def gridworld_step(r: int, c: int, dr: int, dc: int) -> tuple[tuple[int, int], float]:
    """Deterministic dynamics for Sutton & Barto's 5x5 Gridworld."""
    if (r, c) == (0, 1):  # State A -> A' with +10
        return (4, 1), 10.0
    if (r, c) == (0, 3):  # State B -> B' with +5
        return (2, 3), 5.0
    nr, nc = r + dr, c + dc
    if 0 <= nr < 5 and 0 <= nc < 5:
        return (nr, nc), 0.0
    return (r, c), -1.0


def solve_gridworld_optimal(gamma: float = 0.9, tol: float = 1e-10):
    """Solve v*(s) = max_a [r + gamma * v*(s')] via fixed-point iteration."""
    v = [[0.0] * 5 for _ in range(5)]
    for it in range(1, 1000):
        v_next = [[0.0] * 5 for _ in range(5)]
        delta = 0.0
        for r in range(5):
            for c in range(5):
                best = max(
                    rew + gamma * v[nr][nc]
                    for _, dr, dc in ACTIONS
                    for (nr, nc), rew in [gridworld_step(r, c, dr, dc)]
                )
                delta = max(delta, abs(best - v[r][c]))
                v_next[r][c] = best
        v = v_next
        if delta < tol:
            break

    policy = []
    for r in range(5):
        row = []
        for c in range(5):
            q_vals = [
                (name, rew + gamma * v[nr][nc])
                for name, dr, dc in ACTIONS
                for (nr, nc), rew in [gridworld_step(r, c, dr, dc)]
            ]
            best_q = max(q for _, q in q_vals)
            row.append("".join(ARROWS[n] for n, q in q_vals if abs(q - best_q) < 1e-6))
        policy.append(row)
    return v, policy, it


def solve_recycling_robot(
    alpha: float = 0.7,
    beta: float = 0.5,
    gamma: float = 0.9,
    r_search: float = 3.0,
    r_wait: float = 1.0,
    rescue_penalty: float = -3.0,
    tol: float = 1e-12,
):
    """Solve the 2-state nonlinear Bellman optimality equations for v*(h), v*(l)."""
    vh, vl = 0.0, 0.0
    for _ in range(1000):
        q_hs = r_search + gamma * (alpha * vh + (1.0 - alpha) * vl)
        q_hw = r_wait + gamma * vh
        q_ls = beta * r_search + (1.0 - beta) * rescue_penalty + gamma * ((1.0 - beta) * vh + beta * vl)
        q_lw = r_wait + gamma * vl
        q_lr = gamma * vh
        vh_new, vl_new = max(q_hs, q_hw), max(q_ls, q_lw, q_lr)
        if abs(vh_new - vh) + abs(vl_new - vl) < tol:
            vh, vl = vh_new, vl_new
            break
        vh, vl = vh_new, vl_new

    q_high = {"search": r_search + gamma * (alpha * vh + (1.0 - alpha) * vl), "wait": r_wait + gamma * vh}
    q_low = {
        "search": beta * r_search + (1.0 - beta) * rescue_penalty + gamma * ((1.0 - beta) * vh + beta * vl),
        "wait": r_wait + gamma * vl,
        "recharge": gamma * vh,
    }
    return (vh, vl), (max(q_high, key=q_high.get), max(q_low, key=q_low.get)), (q_high, q_low)


def exercise_3_22_check():
    """Compare v_left = 1 / (1 - gamma^2) vs v_right = 2*gamma / (1 - gamma^2)."""
    print("\n=== Exercise 3.22: Discount-Dependent Optimal Policy ===")
    for gamma in [0.0, 0.5, 0.9]:
        v_left = 1.0 / (1.0 - gamma**2)
        v_right = (2.0 * gamma) / (1.0 - gamma**2)
        winner = "TIE (both optimal)" if abs(v_left - v_right) < 1e-9 else ("π_left" if v_left > v_right else "π_right")
        print(f"  gamma={gamma:.1f} -> v_left={v_left:.3f}, v_right={v_right:.3f} => {winner}")


def main():
    print("=== Example 3.8 & Fig 3.5: 5x5 Gridworld Optimal Solution (gamma=0.9) ===")
    v_star, pi_star, iters = solve_gridworld_optimal(gamma=0.9)
    print(f"Converged in {iters} Bellman optimality sweeps.\n")
    print("v* (rounded to 1 decimal, matching Fig 3.5):")
    for r in range(5):
        print("  " + "  ".join(f"{v_star[r][c]:5.1f}" for c in range(5)))

    print("\nπ* (all tied optimal actions):")
    for r in range(5):
        print("  " + "  ".join(f"{pi_star[r][c]:^4s}" for c in range(5)))

    v_a_analytic = 10.0 / (1.0 - 0.9**5)
    print(f"\n=== Exercise 3.24 Verification ===")
    print(f"  Numerical v*(A) = {v_star[0][1]:.6f}")
    print(f"  Analytic  v*(A) = 10 / (1 - 0.9^5) = {v_a_analytic:.6f}")

    print("\n=== Example 3.9: Recycling Robot Bellman Optimality ===")
    for label, kwargs in [
        ("Standard (alpha=0.7, beta=0.5, r_s=3)", dict(alpha=0.7, beta=0.5, gamma=0.9, r_search=3.0)),
        ("Risky low-battery (beta=0.2, r_s=3)",   dict(alpha=0.7, beta=0.2, gamma=0.9, r_search=3.0)),
        ("High search reward (beta=0.8, r_s=5)",  dict(alpha=0.7, beta=0.8, gamma=0.9, r_search=5.0)),
    ]:
        (vh, vl), (pih, pil), _ = solve_recycling_robot(**kwargs)
        print(f"  {label}: v*(h)={vh:.2f} [π*={pih}], v*(l)={vl:.2f} [π*={pil}]")

    exercise_3_22_check()


if __name__ == "__main__":
    main()
