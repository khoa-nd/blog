"""
Day 20 Lab — n-Step TD Prediction, n-Step Sarsa & n-Step Expected Sarsa
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 7 (§7.1–7.2)

Experiments included:
  1. 19-State Random Walk (Example 7.1 / Figure 7.2):
     Compares n-step TD across n in {1, 2, 4, 8, 16, 32} and step sizes alpha.
  2. Exercise 7.2 Mini-Experiment:
     Standard n-step TD vs. online sum-of-TD-errors update when V changes mid-episode.
  3. Sparse-Reward Gridworld Control (Figure 7.4):
     Compares 1-step Sarsa, 4-step Sarsa, 10-step Sarsa, and 4-step Expected Sarsa.

Run:
  python3 day-20-ch07-n-step-td-and-sarsa.py
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple


# ---------------------------------------------------------------------------
# 1. 19-State Random Walk & n-Step TD Prediction (Example 7.1 / Figure 7.2)
# ---------------------------------------------------------------------------

N_STATES = 19
START_STATE = 10  # Center state (1..19); 0 and 20 are terminal
TRUE_VALUES = {s: (2.0 * s / (N_STATES + 1)) - 1.0 for s in range(1, N_STATES + 1)}


def generate_walk_episode(rng: random.Random) -> Tuple[List[int], List[float]]:
    """Generate one episode of the 19-state random walk (left=-1, right=+1)."""
    states = [START_STATE]
    rewards = [0.0]  # 1-indexed: rewards[t+1] = R_{t+1}
    s = START_STATE
    while 1 <= s <= N_STATES:
        s = s - 1 if rng.random() < 0.5 else s + 1
        r = -1.0 if s == 0 else (1.0 if s == N_STATES + 1 else 0.0)
        states.append(s)
        rewards.append(r)
    return states, rewards


def run_n_step_td(
    episodes: List[Tuple[List[int], List[float]]],
    n: int,
    alpha: float,
    gamma: float = 1.0,
    sum_td_errors: bool = False,
) -> float:
    """
    Run n-step TD (or Exercise 7.2 sum-of-TD-errors variant) over a list of
    pre-generated episodes and return average RMS error across episodes.
    """
    V = {s: 0.0 for s in range(N_STATES + 2)}  # V[0] = V[20] = 0.0
    rms_sum = 0.0

    for states, rewards in episodes:
        T = len(states) - 1
        # Ring buffer size n + 1 (we also store per-step TD errors if testing Ex. 7.2)
        td_buf: Dict[int, float] = {}
        for t in range(T + n):
            if t < T and sum_td_errors:
                td_buf[t] = rewards[t + 1] + gamma * V[states[t + 1]] - V[states[t]]

            tau = t - n + 1
            if tau >= 0:
                if sum_td_errors:
                    err = sum(
                        (gamma ** (k - tau)) * td_buf[k]
                        for k in range(tau, min(tau + n, T))
                    )
                    V[states[tau]] += alpha * err
                else:
                    G = sum(
                        (gamma ** (i - tau - 1)) * rewards[i]
                        for i in range(tau + 1, min(tau + n, T) + 1)
                    )
                    if tau + n < T:
                        G += (gamma ** n) * V[states[tau + n]]
                    V[states[tau]] += alpha * (G - V[states[tau]])

            if tau == T - 1:
                break

        mse = sum((V[s] - TRUE_VALUES[s]) ** 2 for s in range(1, N_STATES + 1)) / N_STATES
        rms_sum += math.sqrt(mse)

    return rms_sum / len(episodes)


def experiment_random_walk(runs: int = 40, episodes_per_run: int = 10) -> None:
    print("=== Experiment 1: 19-State Random Walk (Example 7.1 / Fig. 7.2) ===")
    rng = random.Random(42)
    all_runs = [
        [generate_walk_episode(rng) for _ in range(episodes_per_run)]
        for _ in range(runs)
    ]

    ns = [1, 2, 4, 8, 16, 32]
    alphas = [0.05, 0.1, 0.2, 0.4, 0.6, 0.8]
    header = "  n  | " + " | ".join(f"a={a:4.2f}" for a in alphas) + " | best RMS"
    print(header)
    print("-" * len(header))

    for n in ns:
        scores = []
        for alpha in alphas:
            avg_rms = sum(run_n_step_td(ep_list, n, alpha) for ep_list in all_runs) / runs
            scores.append(avg_rms)
        row = " | ".join(f"{s:6.3f}" for s in scores)
        print(f" {n:3d} | {row} | {min(scores):6.3f}")

    print("\n=== Experiment 2: Standard n-Step TD vs. Sum-of-TD-Errors (Ex. 7.2) ===")
    for n, alpha in [(2, 0.4), (4, 0.4), (8, 0.2)]:
        std_rms = sum(run_n_step_td(ep, n, alpha, sum_td_errors=False) for ep in all_runs) / runs
        sum_rms = sum(run_n_step_td(ep, n, alpha, sum_td_errors=True) for ep in all_runs) / runs
        print(f"  n={n:2d}, alpha={alpha:.1f} -> Standard n-step TD: {std_rms:.4f} | Sum-of-TD-errors: {sum_rms:.4f}")


# ---------------------------------------------------------------------------
# 2. Sparse-Reward Gridworld: n-Step Sarsa & n-Step Expected Sarsa (§7.2)
# ---------------------------------------------------------------------------

GRID_W, GRID_H = 10, 7
START_CELL = (1, 3)
GOAL_CELL = (7, 4)
ACTIONS = [(0, -1), (1, 0), (0, 1), (-1, 0)]  # U, R, D, L


def step_grid(state: Tuple[int, int], action: int) -> Tuple[Tuple[int, int], float, bool]:
    dx, dy = ACTIONS[action]
    nx = min(max(state[0] + dx, 0), GRID_W - 1)
    ny = min(max(state[1] + dy, 0), GRID_H - 1)
    next_state = (nx, ny)
    if next_state == GOAL_CELL:
        return next_state, 1.0, True
    return next_state, 0.0, False


def eps_greedy_probs(q_vals: List[float], eps: float) -> List[float]:
    n_a = len(q_vals)
    best_q = max(q_vals)
    best_actions = [a for a, q in enumerate(q_vals) if q == best_q]
    probs = [eps / n_a] * n_a
    for a in best_actions:
        probs[a] += (1.0 - eps) / len(best_actions)
    return probs


def choose_action(q_vals: List[float], eps: float, rng: random.Random) -> int:
    if rng.random() < eps:
        return rng.randrange(len(q_vals))
    best_q = max(q_vals)
    best_actions = [a for a, q in enumerate(q_vals) if q == best_q]
    return rng.choice(best_actions)


def train_n_step_sarsa(
    n: int,
    expected: bool = False,
    episodes: int = 80,
    alpha: float = 0.4,
    gamma: float = 0.95,
    eps: float = 0.1,
    seed: int = 7,
) -> List[int]:
    """Train n-step Sarsa or n-step Expected Sarsa on the sparse 10x7 gridworld."""
    rng = random.Random(seed)
    Q: Dict[Tuple[int, int], List[float]] = {
        (x, y): [0.0] * len(ACTIONS) for x in range(GRID_W) for y in range(GRID_H)
    }
    steps_per_ep: List[int] = []
    buf_len = n + 1

    for _ in range(episodes):
        S_buf: List[Tuple[int, int]] = [START_CELL] * buf_len
        A_buf: List[int] = [0] * buf_len
        R_buf: List[float] = [0.0] * buf_len

        S_buf[0] = START_CELL
        A_buf[0] = choose_action(Q[START_CELL], eps, rng)
        T = 10**9
        t = 0

        while True:
            if t < T:
                s_next, r_next, done = step_grid(S_buf[t % buf_len], A_buf[t % buf_len])
                S_buf[(t + 1) % buf_len] = s_next
                R_buf[(t + 1) % buf_len] = r_next
                if done or t + 1 >= 400:
                    T = t + 1
                else:
                    A_buf[(t + 1) % buf_len] = choose_action(Q[s_next], eps, rng)

            tau = t - n + 1
            if tau >= 0:
                G = 0.0
                for i in range(tau + 1, min(tau + n, T) + 1):
                    G += (gamma ** (i - tau - 1)) * R_buf[i % buf_len]
                if tau + n < T:
                    s_boot = S_buf[(tau + n) % buf_len]
                    if expected:
                        probs = eps_greedy_probs(Q[s_boot], eps)
                        v_bar = sum(p * q for p, q in zip(probs, Q[s_boot]))
                        G += (gamma ** n) * v_bar
                    else:
                        a_boot = A_buf[(tau + n) % buf_len]
                        G += (gamma ** n) * Q[s_boot][a_boot]

                s_tau = S_buf[tau % buf_len]
                a_tau = A_buf[tau % buf_len]
                Q[s_tau][a_tau] += alpha * (G - Q[s_tau][a_tau])

            if tau == T - 1:
                break
            t += 1

        steps_per_ep.append(T)
    return steps_per_ep


def experiment_gridworld() -> None:
    print("\n=== Experiment 3: Sparse-Reward 10x7 Gridworld Control (§7.2 / Fig. 7.4) ===")
    configs = [
        ("1-step Sarsa (Sarsa(0))", 1, False),
        ("4-step Sarsa", 4, False),
        ("10-step Sarsa", 10, False),
        ("4-step Expected Sarsa", 4, True),
    ]
    for label, n, expected in configs:
        avg_first20 = 0.0
        avg_last20 = 0.0
        n_seeds = 25
        for seed in range(n_seeds):
            steps = train_n_step_sarsa(n=n, expected=expected, episodes=80, seed=seed)
            avg_first20 += sum(steps[:20]) / 20.0
            avg_last20 += sum(steps[-20:]) / 20.0
        print(
            f"  {label:24s} | avg steps (ep 1–20): {avg_first20 / n_seeds:6.1f} "
            f"| avg steps (ep 61–80): {avg_last20 / n_seeds:5.1f}"
        )


if __name__ == "__main__":
    experiment_random_walk()
    experiment_gridworld()
