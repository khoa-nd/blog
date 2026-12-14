"""Day 18 Lab: Sarsa (On-Policy) vs. Q-Learning (Off-Policy TD Control).

Reproduces Sutton & Barto (2nd Ed.), Chapter 6, Sections 6.4–6.5:
  1. Example 6.5: Windy Gridworld (4 moves)
  2. Exercise 6.9: Windy Gridworld with King's Moves (8 moves + 9th stay option)
  3. Exercise 6.10: Stochastic Wind (±1 around column wind)
  4. Example 6.6: Cliff Walking (Sarsa vs. Q-learning online & greedy returns)
  5. Exercise 6.12: Purely greedy action selection divergence between Sarsa & Q-learning
"""

from __future__ import annotations

import random
from typing import Dict, List, Sequence, Tuple

State = Tuple[int, int]


def random_argmax(values: Sequence[float], rng: random.Random) -> int:
    best = max(values)
    best_indices = [i for i, v in enumerate(values) if abs(v - best) <= 1e-12]
    return rng.choice(best_indices)


def epsilon_greedy(q_vals: Sequence[float], eps: float, rng: random.Random) -> int:
    if rng.random() < eps:
        return rng.randrange(len(q_vals))
    return random_argmax(q_vals, rng)


# ---------------------------------------------------------------------------
# 1. Windy Gridworld (Example 6.5, Exercise 6.9, Exercise 6.10)
# ---------------------------------------------------------------------------
WIND = (0, 0, 0, 1, 1, 1, 2, 2, 1, 0)
ROWS_WG, COLS_WG = 7, 10
START_WG, GOAL_WG = (3, 0), (3, 7)

ACTIONS_4 = [(-1, 0), (0, 1), (1, 0), (0, -1)]
ACTIONS_8 = ACTIONS_4 + [(-1, 1), (1, 1), (1, -1), (-1, -1)]
ACTIONS_9 = ACTIONS_8 + [(0, 0)]


def step_windy(
    state: State,
    action_idx: int,
    actions: Sequence[Tuple[int, int]],
    stochastic_wind: bool,
    rng: random.Random,
) -> Tuple[State, float, bool]:
    r, c = state
    dr, dc = actions[action_idx]
    w = WIND[c]
    if stochastic_wind and w > 0:
        w += rng.choice((-1, 0, 1))
    nr = max(0, min(ROWS_WG - 1, r + dr - w))
    nc = max(0, min(COLS_WG - 1, c + dc))
    done = (nr, nc) == GOAL_WG
    return (nr, nc), -1.0, done


def run_windy_sarsa(
    actions: Sequence[Tuple[int, int]],
    total_steps: int = 8000,
    alpha: float = 0.5,
    eps: float = 0.1,
    stochastic_wind: bool = False,
    seed: int = 0,
) -> Tuple[int, float]:
    rng = random.Random(seed)
    n_a = len(actions)
    q: Dict[State, List[float]] = {
        (r, c): [0.0] * n_a for r in range(ROWS_WG) for c in range(COLS_WG)
    }
    steps = 0
    ep_lengths: List[int] = []
    while steps < total_steps:
        s = START_WG
        a = epsilon_greedy(q[s], eps, rng)
        ep_len = 0
        while steps < total_steps:
            ns, rew, done = step_windy(s, a, actions, stochastic_wind, rng)
            steps += 1
            ep_len += 1
            na = epsilon_greedy(q[ns], eps, rng)
            target = rew if done else rew + q[ns][na]
            q[s][a] += alpha * (target - q[s][a])
            if done:
                ep_lengths.append(ep_len)
                break
            s, a = ns, na

    recent = ep_lengths[-20:] if ep_lengths else [total_steps]
    return len(ep_lengths), sum(recent) / len(recent)


# ---------------------------------------------------------------------------
# 2. Cliff Walking (Example 6.6)
# ---------------------------------------------------------------------------
def step_cliff(state: State, action_idx: int) -> Tuple[State, float, bool, bool]:
    r, c = state
    dr, dc = ACTIONS_4[action_idx]
    nr = max(0, min(3, r + dr))
    nc = max(0, min(11, c + dc))
    if nr == 3 and 1 <= nc <= 10:
        return (3, 0), -100.0, False, True
    return (nr, nc), -1.0, (nr == 3 and nc == 11), False


def run_cliff(
    algo: str,
    episodes: int = 500,
    runs: int = 30,
    alpha: float = 0.5,
    eps: float = 0.1,
) -> Tuple[float, float, int]:
    last100_totals = []
    greedy_returns = []
    total_falls = 0
    for run in range(runs):
        rng = random.Random(1000 + run)
        q = {(r, c): [0.0] * 4 for r in range(4) for c in range(12)}
        ep_returns = []
        for _ in range(episodes):
            s = (3, 0)
            a = epsilon_greedy(q[s], eps, rng)
            ep_ret = 0.0
            for _step in range(500):
                ns, rew, done, fell = step_cliff(s, a)
                ep_ret += rew
                if fell:
                    total_falls += 1
                na = epsilon_greedy(q[ns], eps, rng)
                if done:
                    target = rew
                elif algo == "sarsa":
                    target = rew + q[ns][na]
                else:
                    target = rew + max(q[ns])
                q[s][a] += alpha * (target - q[s][a])
                if done:
                    break
                s = ns
                a = na if algo == "sarsa" else epsilon_greedy(q[s], eps, rng)
            ep_returns.append(ep_ret)
        last100_totals.append(sum(ep_returns[-100:]) / 100.0)

        # Greedy evaluation
        s, g_ret = (3, 0), 0.0
        for _ in range(40):
            a = random_argmax(q[s], rng)
            s, rew, done, _ = step_cliff(s, a)
            g_ret += rew
            if done:
                break
        greedy_returns.append(g_ret)

    return (
        sum(last100_totals) / runs,
        sum(greedy_returns) / runs,
        round(total_falls / runs),
    )


# ---------------------------------------------------------------------------
# 3. Exercise 6.12: Greedy Selection Edge Case (S' == S)
# ---------------------------------------------------------------------------
def demo_exercise_6_12() -> None:
    """Shows why even purely greedy Sarsa and Q-learning can diverge when S' = S."""
    # Single non-terminal state S with two actions: a0 (loops to S with r=-1) and a1 (terminates with r=0).
    # Initial Q(S, a0) = 0.0, Q(S, a1) = 0.0; deterministic tie-break prefers a0 over a1.
    q_sarsa = [0.0, 0.0]
    q_qlearn = [0.0, 0.0]
    alpha = 0.5

    # Step 1: Both take a0 from S, get R = -1, stay in S' = S.
    # Sarsa picks A' = argmax(q_sarsa) = a0 BEFORE updating Q(S, a0):
    a_prime_sarsa = 0 if q_sarsa[0] >= q_sarsa[1] else 1
    q_sarsa[0] += alpha * (-1.0 + q_sarsa[a_prime_sarsa] - q_sarsa[0])
    # Sarsa is now committed to taking a_prime_sarsa (= a0) on Step 2!

    # Q-learning updates Q(S, a0) FIRST using max(q_qlearn) = 0.0:
    q_qlearn[0] += alpha * (-1.0 + max(q_qlearn) - q_qlearn[0])
    # THEN Q-learning chooses its Step 2 action from the UPDATED Q ([-0.5, 0.0] -> picks a1!):
    a_next_qlearn = 0 if q_qlearn[0] >= q_qlearn[1] else 1

    print("\n=== Exercise 6.12: Purely Greedy (eps=0) Divergence When S' = S ===")
    print(f"After Step 1 (a0 looped to S with R=-1): Q_sarsa={q_sarsa}, Q_qlearn={q_qlearn}")
    print(f"Step 2 action chosen -> Sarsa: a{a_prime_sarsa} (committed before update) | "
          f"Q-learning: a{a_next_qlearn} (re-evaluated after update)")


if __name__ == "__main__":
    print("=== Example 6.5 & Exercises 6.9–6.10: Windy Gridworld (avg over 10 runs, 8k steps) ===")
    for label, acts, stoch, steps_budget in [
        ("Standard 4 moves (Ex. 6.5)       ", ACTIONS_4, False, 8000),
        ("King's 8 moves (Ex. 6.9)         ", ACTIONS_8, False, 8000),
        ("King's 8 + Stay (Ex. 6.9)        ", ACTIONS_9, False, 8000),
        ("King's 8 + Stochastic Wind (6.10)", ACTIONS_8, True, 20000),
    ]:
        res = [
            run_windy_sarsa(acts, total_steps=steps_budget, stochastic_wind=stoch, seed=s)
            for s in range(10)
        ]
        avg_eps = sum(r[0] for r in res) / len(res)
        avg_len = sum(r[1] for r in res) / len(res)
        print(
            f"  {label}: {avg_eps:5.1f} episodes ({steps_budget//1000:2d}k steps) | "
            f"last-20 avg length = {avg_len:4.1f} steps"
        )

    print("\n=== Example 6.6: Cliff Walking (500 episodes, avg over 30 runs, eps=0.1) ===")
    for algo in ("sarsa", "qlearning"):
        online_avg, greedy_avg, falls = run_cliff(algo)
        print(
            f"  {algo:10s} -> online avg (ep 401-500): {online_avg:6.1f} | "
            f"greedy path return: {greedy_avg:5.1f} | avg cliff falls/run: {falls}"
        )

    demo_exercise_6_12()
