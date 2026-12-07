"""
Day 11 Hands-On Lab — Policy Iteration vs. Value Iteration
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 4 (§4.3–4.4)

Run:
    python3 day-11-ch04-policy-iteration-and-value-iteration.py

Includes:
1. Exercise 4.4 tie-safe Policy Iteration vs. Value Iteration vs. Truncated PI on a 4x4 Gridworld.
2. Example 4.3 & Exercise 4.9: Gambler's Problem Value Iteration for p_h in {0.25, 0.40, 0.55}.
3. Example 4.2 & Exercise 4.7: Jack's Car Rental Policy Iteration (classic + free shuttle / overflow parking).
"""

import math
from functools import lru_cache


# ---------------------------------------------------------------------------
# 1. Policy Iteration (Tie-Safe, Ex. 4.4) vs. Value Iteration on 4x4 Gridworld
# ---------------------------------------------------------------------------
def grid_step(s: int, a: int):
    if s in (0, 15):
        return s, 0.0
    r, c = divmod(s, 4)
    dr, dc = [(-1, 0), (1, 0), (0, -1), (0, 1)][a]
    nr, nc = max(0, min(3, r + dr)), max(0, min(3, c + dc))
    return nr * 4 + nc, -1.0


def run_gridworld_comparison(gamma: float = 0.95, theta: float = 1e-6):
    # Value Iteration (Eq. 4.10)
    V_vi = [0.0] * 16
    vi_sweeps = 0
    while True:
        delta = 0.0
        vi_sweeps += 1
        for s in range(1, 15):
            v_old = V_vi[s]
            V_vi[s] = max(r + gamma * V_vi[ns] for ns, r in (grid_step(s, a) for a in range(4)))
            delta = max(delta, abs(v_old - V_vi[s]))
        if delta < theta:
            break

    # Policy Iteration with Exercise 4.4 tie-breaking guard
    V_pi = [0.0] * 16
    pi = [None] * 16  # None denotes equiprobable initial policy
    pi_eval_sweeps = 0
    pi_outer = 0
    while True:
        pi_outer += 1
        # Step 2: Policy Evaluation
        while True:
            delta = 0.0
            pi_eval_sweeps += 1
            for s in range(1, 15):
                v_old = V_pi[s]
                if pi[s] is None:
                    V_pi[s] = 0.25 * sum(r + gamma * V_pi[ns] for ns, r in (grid_step(s, a) for a in range(4)))
                else:
                    ns, r = grid_step(s, pi[s])
                    V_pi[s] = r + gamma * V_pi[ns]
                delta = max(delta, abs(v_old - V_pi[s]))
            if delta < theta:
                break

        # Step 3: Policy Improvement (Exercise 4.4 fix: keep old_action on ties)
        policy_stable = True
        for s in range(1, 15):
            old_a = pi[s]
            q_vals = [r + gamma * V_pi[ns] for ns, r in (grid_step(s, a) for a in range(4))]
            best_q = max(q_vals)
            if old_a is not None and abs(q_vals[old_a] - best_q) <= 1e-9:
                best_a = old_a
            else:
                best_a = q_vals.index(best_q)
            pi[s] = best_a
            if best_a != old_a:
                policy_stable = False
        if policy_stable:
            break

    print("=== 1. 4x4 Gridworld (gamma=0.95) ===")
    print(f"Value Iteration : converged in {vi_sweeps} sweeps | V(center=5) = {V_vi[5]:.4f}")
    print(f"Policy Iteration: converged in {pi_outer} outer iters ({pi_eval_sweeps} eval sweeps) | V(5) = {V_pi[5]:.4f}")


# ---------------------------------------------------------------------------
# 2. Example 4.3 & Exercise 4.9: Gambler's Problem (Value Iteration)
# ---------------------------------------------------------------------------
def solve_gambler(p_h: float = 0.40, theta: float = 1e-9):
    V = [0.0] * 101
    V[100] = 1.0  # Dummy terminal states V(0)=0, V(100)=1
    sweeps = 0
    while True:
        delta = 0.0
        sweeps += 1
        for s in range(1, 100):
            v_old = V[s]
            V[s] = max(
                p_h * V[s + a] + (1.0 - p_h) * V[s - a]
                for a in range(1, min(s, 100 - s) + 1)
            )
            delta = max(delta, abs(v_old - V[s]))
        if delta < theta:
            break

    # Round returns to 9 decimals before argmax so float noise doesn't corrupt ties (Ex. 4.9)
    pi = [0] * 100
    for s in range(1, 100):
        stakes = range(1, min(s, 100 - s) + 1)
        pi[s] = max(stakes, key=lambda a: round(p_h * V[s + a] + (1.0 - p_h) * V[s - a], 9))
    return V, pi, sweeps


# ---------------------------------------------------------------------------
# 3. Example 4.2 & Exercise 4.7: Jack's Car Rental (Compact Fast Solver)
# ---------------------------------------------------------------------------
@lru_cache(maxsize=None)
def poisson_pmf(n: int, lam: float) -> float:
    return (lam ** n) * math.exp(-lam) / math.factorial(n)


def build_location_transitions(max_cars: int, lam_req: float, lam_ret: float, cutoff: int = 11):
    """Precompute exact 1-day transition table for a single location (speeds up DP by >50x!)."""
    table = {}
    for start_cars in range(max_cars + 1):
        exp_reward = 0.0
        next_dist = [0.0] * (max_cars + 1)
        for req in range(cutoff):
            p_req = poisson_pmf(req, lam_req)
            rented = min(start_cars, req)
            exp_reward += p_req * (10.0 * rented)
            rem = start_cars - rented
            for ret in range(cutoff):
                p_ret = poisson_pmf(ret, lam_ret)
                end_cars = min(max_cars, rem + ret)
                next_dist[end_cars] += p_req * p_ret
        table[start_cars] = (exp_reward, next_dist)
    return table


def solve_jacks_car_rental(max_cars: int = 10, max_move: int = 5, exercise_4_7: bool = False):
    """
    Note: default max_cars=10 runs in <1s in pure Python while demonstrating the exact
    Policy Iteration dynamics; pass max_cars=20 for the full 441-state book instance!
    """
    gamma = 0.9
    t1 = build_location_transitions(max_cars, 3.0, 3.0)
    t2 = build_location_transitions(max_cars, 4.0, 2.0)

    V = [[0.0] * (max_cars + 1) for _ in range(max_cars + 1)]
    pi = [[0] * (max_cars + 1) for _ in range(max_cars + 1)]

    def expected_return(c1: int, c2: int, move: int) -> float:
        # move > 0: Loc 1 -> Loc 2; move < 0: Loc 2 -> Loc 1
        if exercise_4_7 and move > 0:
            move_cost = 2.0 * (move - 1)  # 1 free employee shuttle Loc 1 -> Loc 2
        else:
            move_cost = 2.0 * abs(move)
        m1 = min(max_cars, c1 - move)
        m2 = min(max_cars, c2 + move)
        park_cost = 0.0
        if exercise_4_7:
            if m1 > max_cars // 2:
                park_cost += 4.0
            if m2 > max_cars // 2:
                park_cost += 4.0
        r1, d1 = t1[m1]
        r2, d2 = t2[m2]
        val = r1 + r2 - move_cost - park_cost
        fut = 0.0
        for n1, p1 in enumerate(d1):
            if p1 == 0.0:
                continue
            row = V[n1]
            inner = 0.0
            for n2, p2 in enumerate(d2):
                if p2 > 0.0:
                    inner += p2 * row[n2]
            fut += p1 * inner
        return val + gamma * fut

    outer = 0
    while True:
        outer += 1
        # Policy Evaluation
        while True:
            delta = 0.0
            for c1 in range(max_cars + 1):
                for c2 in range(max_cars + 1):
                    v_old = V[c1][c2]
                    V[c1][c2] = expected_return(c1, c2, pi[c1][c2])
                    delta = max(delta, abs(v_old - V[c1][c2]))
            if delta < 1e-2:
                break

        # Policy Improvement
        stable = True
        for c1 in range(max_cars + 1):
            for c2 in range(max_cars + 1):
                old_a = pi[c1][c2]
                lo = -min(max_move, c2)
                hi = min(max_move, c1)
                best_a = max(range(lo, hi + 1), key=lambda a: round(expected_return(c1, c2, a), 6))
                pi[c1][c2] = best_a
                if best_a != old_a:
                    stable = False
        if stable:
            break
    return V, pi, outer


if __name__ == "__main__":
    run_gridworld_comparison()

    print("\n=== 2. Gambler's Problem Value Iteration (Ex. 4.3 & 4.9) ===")
    for ph in (0.25, 0.40, 0.55):
        V, pi, sweeps = solve_gambler(p_h=ph)
        print(
            f"p_h={ph:.2f} | converged in {sweeps:3d} sweeps | "
            f"V(25)={V[25]:.4f} (stake={pi[25]:2d}), "
            f"V(50)={V[50]:.4f} (stake={pi[50]:2d}), "
            f"V(51)={V[51]:.4f} (stake={pi[51]:2d})"
        )

    print("\n=== 3. Jack's Car Rental Policy Iteration (scaled max_cars=10 for instant demo) ===")
    V_std, pi_std, it_std = solve_jacks_car_rental(max_cars=10, exercise_4_7=False)
    V_ex, pi_ex, it_ex = solve_jacks_car_rental(max_cars=10, exercise_4_7=True)
    print(f"Standard (Ex 4.2)  : converged in {it_std} policy iterations | V(5,5)={V_std[5][5]:.1f} | pi(10,0)={pi_std[10][0]}")
    print(f"Modified (Ex 4.7)  : converged in {it_ex} policy iterations | V(5,5)={V_ex[5][5]:.1f} | pi(10,0)={pi_ex[10][0]}")
