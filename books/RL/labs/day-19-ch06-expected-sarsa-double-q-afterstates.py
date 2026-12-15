#!/usr/bin/env python3
"""
Day 19 Lab — Expected Sarsa, Maximization Bias, Double Q-Learning & Afterstates
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Sections 6.6-6.9

Pure Python standard-library implementation (zero external dependencies).

Experiments:
1. Cliff Walking (Fig. 6.3): Interim performance across step-size alpha for
   Sarsa, Q-learning, and Expected Sarsa (highlighting alpha=1.0 stability).
2. Maximization Bias MDP (Example 6.7 / Fig. 6.5): % left actions from state A
   for Q-learning, Double Q-learning, and Double Expected Sarsa (Exercise 6.13).
3. Afterstate Collapse Demo: Why evaluating post-decision states shares updates
   across equivalent (state, action) pairs.
"""

from __future__ import annotations
import random


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def argmax_random(values: list[float], rng: random.Random) -> int:
    max_val = max(values)
    best = [i for i, v in enumerate(values) if v == max_val]
    return rng.choice(best)


def eps_greedy(q_row: list[float], eps: float, rng: random.Random) -> int:
    if rng.random() < eps:
        return rng.randrange(len(q_row))
    return argmax_random(q_row, rng)


def eps_greedy_probs(q_row: list[float], eps: float) -> list[float]:
    n = len(q_row)
    max_val = max(q_row)
    best = [i for i, v in enumerate(q_row) if v == max_val]
    probs = [eps / n] * n
    bonus = (1.0 - eps) / len(best)
    for i in best:
        probs[i] += bonus
    return probs


# ---------------------------------------------------------------------------
# Experiment 1: Cliff Walking — Sarsa vs. Q-learning vs. Expected Sarsa
# ---------------------------------------------------------------------------
class CliffWalking:
    HEIGHT, WIDTH = 4, 12
    START = (3, 0)
    GOAL = (3, 11)
    ACTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # U, D, L, R

    def step(self, state: tuple[int, int], action: int) -> tuple[tuple[int, int], float, bool]:
        dr, dc = self.ACTIONS[action]
        nr = min(max(state[0] + dr, 0), self.HEIGHT - 1)
        nc = min(max(state[1] + dc, 0), self.WIDTH - 1)
        nxt = (nr, nc)
        if nr == 3 and 1 <= nc <= 10:
            return self.START, -100.0, False
        if nxt == self.GOAL:
            return nxt, -1.0, True
        return nxt, -1.0, False


def run_cliff_walking(
    method: str, alpha: float, episodes: int = 100, runs: int = 30, eps: float = 0.1, seed: int = 42
) -> float:
    env = CliffWalking()
    rng = random.Random(seed)
    total_returns = 0.0

    for _ in range(runs):
        q = [[[0.0] * 4 for _ in range(env.WIDTH)] for _ in range(env.HEIGHT)]
        for _ep in range(episodes):
            s = env.START
            a = eps_greedy(q[s[0]][s[1]], eps, rng)
            ep_ret = 0.0
            for _step in range(500):
                ns, r, done = env.step(s, a)
                ep_ret += r
                q_next = q[ns[0]][ns[1]]
                na = eps_greedy(q_next, eps, rng)

                if done:
                    target = r
                elif method == "sarsa":
                    target = r + q_next[na]
                elif method == "q_learning":
                    target = r + max(q_next)
                elif method == "expected_sarsa":
                    probs = eps_greedy_probs(q_next, eps)
                    target = r + sum(p * v for p, v in zip(probs, q_next))
                else:
                    raise ValueError(f"Unknown method: {method}")

                q[s[0]][s[1]][a] += alpha * (target - q[s[0]][s[1]][a])
                s, a = ns, na
                if done:
                    break
            total_returns += ep_ret

    return total_returns / (runs * episodes)


# ---------------------------------------------------------------------------
# Experiment 2: Example 6.7 — Maximization Bias & Double Learning
# ---------------------------------------------------------------------------
def run_max_bias_mdp(
    method: str,
    n_b_actions: int = 10,
    episodes: int = 300,
    runs: int = 400,
    alpha: float = 0.1,
    eps: float = 0.1,
    seed: int = 7,
) -> tuple[float, float]:
    """
    Returns (early_pct_left [ep 1-50], late_pct_left [ep 251-300]).
    State A has actions: 0 = right (reward 0, terminal), 1 = left (reward 0 -> B).
    State B has n_b_actions actions, each giving R ~ N(-0.1, 1.0) and terminating.
    Optimal epsilon-greedy left rate is eps / 2 = 5.0%.
    """
    rng = random.Random(seed)
    left_counts = [0.0] * episodes

    for _ in range(runs):
        q1_a, q2_a = [0.0, 0.0], [0.0, 0.0]
        q1_b, q2_b = [0.0] * n_b_actions, [0.0] * n_b_actions

        for ep in range(episodes):
            q_a_beh = q1_a if method == "q_learning" else [q1_a[0] + q2_a[0], q1_a[1] + q2_a[1]]
            act_a = eps_greedy(q_a_beh, eps, rng)

            if act_a == 0:  # right -> terminal, reward 0
                if method == "q_learning":
                    q1_a[0] += alpha * (0.0 - q1_a[0])
                elif rng.random() < 0.5:
                    q1_a[0] += alpha * (0.0 - q1_a[0])
                else:
                    q2_a[0] += alpha * (0.0 - q2_a[0])
                continue

            # left -> state B
            left_counts[ep] += 1.0
            if method == "q_learning":
                q1_a[1] += alpha * (0.0 + max(q1_b) - q1_a[1])
                act_b = eps_greedy(q1_b, eps, rng)
                r_b = rng.gauss(-0.1, 1.0)
                q1_b[act_b] += alpha * (r_b - q1_b[act_b])
            elif method == "double_q":
                if rng.random() < 0.5:
                    best_b = argmax_random(q1_b, rng)
                    q1_a[1] += alpha * (0.0 + q2_b[best_b] - q1_a[1])
                else:
                    best_b = argmax_random(q2_b, rng)
                    q2_a[1] += alpha * (0.0 + q1_b[best_b] - q2_a[1])

                sum_b = [x + y for x, y in zip(q1_b, q2_b)]
                act_b = eps_greedy(sum_b, eps, rng)
                r_b = rng.gauss(-0.1, 1.0)
                if rng.random() < 0.5:
                    q1_b[act_b] += alpha * (r_b - q1_b[act_b])
                else:
                    q2_b[act_b] += alpha * (r_b - q2_b[act_b])
            elif method == "double_expected_sarsa":
                # Exercise 6.13: evaluate eps-greedy policy derived from Q1 using Q2 (and vice versa)
                if rng.random() < 0.5:
                    probs = eps_greedy_probs(q1_b, eps)
                    q1_a[1] += alpha * (sum(p * v for p, v in zip(probs, q2_b)) - q1_a[1])
                else:
                    probs = eps_greedy_probs(q2_b, eps)
                    q2_a[1] += alpha * (sum(p * v for p, v in zip(probs, q1_b)) - q2_a[1])

                sum_b = [x + y for x, y in zip(q1_b, q2_b)]
                act_b = eps_greedy(sum_b, eps, rng)
                r_b = rng.gauss(-0.1, 1.0)
                if rng.random() < 0.5:
                    q1_b[act_b] += alpha * (r_b - q1_b[act_b])
                else:
                    q2_b[act_b] += alpha * (r_b - q2_b[act_b])
            else:
                raise ValueError(f"Unknown method: {method}")

    pct_left = [100.0 * c / runs for c in left_counts]
    early = sum(pct_left[:50]) / 50.0
    late = sum(pct_left[-50:]) / 50.0
    return early, late


# ---------------------------------------------------------------------------
# Experiment 3: Afterstate Collapse Count on 3x3 Board Positions
# ---------------------------------------------------------------------------
def demo_afterstate_sharing() -> None:
    s1 = ("X", ".", ".", ".", ".", ".", ".", "O", "X")
    move_1 = 6  # X places at bottom-left
    s2 = (".", ".", ".", ".", ".", ".", "X", "O", "X")
    move_2 = 0  # X places at top-left

    def apply_move(board: tuple[str, ...], idx: int) -> tuple[str, ...]:
        b = list(board)
        b[idx] = "X"
        return tuple(b)

    after_1 = apply_move(s1, move_1)
    after_2 = apply_move(s2, move_2)
    assert after_1 == after_2
    print("3. Afterstate Collapse Check:")
    print(f"   Pair 1 (s1, move={move_1}) -> {after_1}")
    print(f"   Pair 2 (s2, move={move_2}) -> {after_2}")
    print("   Distinct Q(s,a) keys needed: 2  |  Afterstate V(s_after) keys needed: 1")


def main() -> None:
    print("=== Day 19 Lab: Expected Sarsa, Double Q-Learning & Afterstates ===\n")

    print("1. Cliff Walking Interim Return (first 100 episodes, eps=0.1):")
    print(f"   {'alpha':>5} | {'Sarsa':>10} | {'Q-learning':>10} | {'Expected Sarsa':>14}")
    print("   " + "-" * 48)
    for alpha in [0.1, 0.3, 0.5, 0.8, 1.0]:
        s_ret = run_cliff_walking("sarsa", alpha)
        q_ret = run_cliff_walking("q_learning", alpha)
        e_ret = run_cliff_walking("expected_sarsa", alpha)
        print(f"   {alpha:5.1f} | {s_ret:10.1f} | {q_ret:10.1f} | {e_ret:14.1f}")

    print("\n2. Example 6.7 Maximization Bias MDP (% left actions from A; optimal = 5.0%):")
    for label, method in [
        ("Q-learning", "q_learning"),
        ("Double Q-learning", "double_q"),
        ("Double Expected Sarsa (Ex. 6.13)", "double_expected_sarsa"),
    ]:
        early, late = run_max_bias_mdp(method)
        print(f"   {label:32s} -> Ep 1-50: {early:5.1f}%  |  Ep 251-300: {late:5.1f}%")

    print()
    demo_afterstate_sharing()


if __name__ == "__main__":
    main()
