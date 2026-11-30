#!/usr/bin/env python3
"""
Day 04 Lab — Sutton & Barto §2.4–2.6:
Incremental Updates, Nonstationary Tracking & Optimistic Initial Values
=======================================================================
Reproduces two classic Chapter 2 experiments using pure Python stdlib:
  1. Exercise 2.5 (p. 33): Nonstationary 10-armed random-walk testbed
     comparing Sample Average (1/n), Constant Step-Size (alpha=0.1), and
     Exercise 2.7's Unbiased Constant-Step-Size Trick (beta_n = alpha / o_bar).
  2. Figure 2.3 (p. 34): Stationary 10-armed testbed comparing Optimistic
     Greedy (Q_1=5, eps=0) vs. Realistic eps-Greedy (Q_1=0, eps=0.1).

Run:
    python3 day-04-ch02-incremental-nonstationary-optimistic.py
    python3 day-04-ch02-incremental-nonstationary-optimistic.py --runs 400 --steps 5000
"""
from __future__ import annotations

import argparse
import random
from typing import Dict, List, Tuple


def select_eps_greedy(q_est: List[float], eps: float, rng: random.Random) -> int:
    """Choose a random arm with probability eps, else break ties randomly among argmax."""
    if rng.random() < eps:
        return rng.randrange(len(q_est))
    max_q = max(q_est)
    best = [a for a, q in enumerate(q_est) if q == max_q]
    return rng.choice(best)


def run_nonstationary_ex25(
    k: int = 10,
    runs: int = 200,
    steps: int = 2000,
    eps: float = 0.1,
    alpha: float = 0.1,
    walk_std: float = 0.01,
    seed: int = 7,
) -> Dict[str, Tuple[List[float], List[float]]]:
    """Exercise 2.5 + 2.7: compare 1/n, constant alpha, and unbiased alpha/o_bar."""
    rng = random.Random(seed)
    methods = ("sample_avg", "const_alpha", "unbiased_alpha")
    reward_sums = {m: [0.0] * steps for m in methods}
    opt_hits = {m: [0] * steps for m in methods}

    for _ in range(runs):
        # All q*(a) start equal (0.0) and take independent random walks
        q_true_init = [0.0] * k
        walks = [[rng.gauss(0.0, walk_std) for _ in range(k)] for _ in range(steps)]
        noise = [rng.gauss(0.0, 1.0) for _ in range(steps)]

        # Precompute true trajectory for fair side-by-side comparison across methods
        q_true_traj: List[List[float]] = []
        cur = list(q_true_init)
        for t in range(steps):
            if t > 0:
                cur = [cur[a] + walks[t][a] for a in range(k)]
            q_true_traj.append(cur)

        for method in methods:
            q_est = [0.0] * k
            counts = [0] * k
            o_bar = [0.0] * k

            for t in range(steps):
                q_true = q_true_traj[t]
                best_arm = max(range(k), key=lambda a: q_true[a])
                action = select_eps_greedy(q_est, eps, rng)
                reward = q_true[action] + noise[t]

                if method == "sample_avg":
                    counts[action] += 1
                    step_size = 1.0 / counts[action]
                elif method == "const_alpha":
                    step_size = alpha
                else:
                    # Eq. (2.8)-(2.9): Unbiased Constant-Step-Size Trick
                    o_bar[action] += alpha * (1.0 - o_bar[action])
                    step_size = alpha / o_bar[action]

                q_est[action] += step_size * (reward - q_est[action])
                reward_sums[method][t] += reward
                if action == best_arm:
                    opt_hits[method][t] += 1

    return {
        m: (
            [s / runs for s in reward_sums[m]],
            [100.0 * h / runs for h in opt_hits[m]],
        )
        for m in methods
    }


def run_optimistic_fig23(
    k: int = 10,
    runs: int = 300,
    steps: int = 1000,
    alpha: float = 0.1,
    seed: int = 19,
) -> Dict[str, List[float]]:
    """Figure 2.3: Optimistic Greedy (Q1=5, eps=0) vs Realistic eps-Greedy (Q1=0, eps=0.1)."""
    rng = random.Random(seed)
    configs = {
        "optimistic_greedy": (5.0, 0.0),
        "realistic_eps01": (0.0, 0.1),
    }
    opt_hits = {name: [0] * steps for name in configs}

    for _ in range(runs):
        q_true = [rng.gauss(0.0, 1.0) for _ in range(k)]
        best_arm = max(range(k), key=lambda a: q_true[a])

        for name, (q1, eps) in configs.items():
            q_est = [q1] * k
            for t in range(steps):
                action = select_eps_greedy(q_est, eps, rng)
                reward = rng.gauss(q_true[action], 1.0)
                q_est[action] += alpha * (reward - q_est[action])
                if action == best_arm:
                    opt_hits[name][t] += 1

    return {name: [100.0 * h / runs for h in hits] for name, hits in opt_hits.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Day 04 Bandit Labs (§2.4–2.6)")
    parser.add_argument("--runs", type=int, default=200, help="Independent bandit runs")
    parser.add_argument("--steps", type=int, default=2000, help="Steps for Ex. 2.5 random walk")
    args = parser.parse_args()

    print(f"=== Exercise 2.5 & 2.7: Nonstationary Random Walk ({args.runs} runs, {args.steps} steps) ===")
    ex25 = run_nonstationary_ex25(runs=args.runs, steps=args.steps)
    checkpoints = sorted({0, args.steps // 4 - 1, args.steps // 2 - 1, args.steps - 1})
    print(f"{'Step':>6} | {'1/n %Opt':>9} | {'α=0.1 %Opt':>11} | {'Unbiased %Opt':>14}")
    print("-" * 48)
    for t in checkpoints:
        print(
            f"{t + 1:>6} | "
            f"{ex25['sample_avg'][1][t]:>8.1f}% | "
            f"{ex25['const_alpha'][1][t]:>10.1f}% | "
            f"{ex25['unbiased_alpha'][1][t]:>13.1f}%"
        )

    print(f"\n=== Figure 2.3: Optimistic Initial Values ({args.runs} runs, 1000 steps) ===")
    fig23 = run_optimistic_fig23(runs=args.runs, steps=1000)
    print(f"{'Step':>6} | {'Optimistic (Q1=5, ε=0)':>23} | {'Realistic (Q1=0, ε=0.1)':>24}")
    print("-" * 60)
    for t in (0, 10, 49, 199, 499, 999):
        print(
            f"{t + 1:>6} | "
            f"{fig23['optimistic_greedy'][t]:>22.1f}% | "
            f"{fig23['realistic_eps01'][t]:>23.1f}%"
        )


if __name__ == "__main__":
    main()
