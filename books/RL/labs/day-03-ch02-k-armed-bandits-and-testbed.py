#!/usr/bin/env python3
"""
Day 03 Lab — Sutton & Barto §2.1–2.3: k-Armed Bandits & the 10-Armed Testbed
=============================================================================
Reproduces Figure 2.2 (p. 29) using pure Python standard library:
  - 10-armed Gaussian testbed: q*(a) ~ N(0, 1), rewards R_t ~ N(q*(A_t), 1)
  - Sample-average action-value estimates Q_t(a) initialized to 0
  - Epsilon-greedy action selection comparing eps in {0.0, 0.01, 0.1}
  - Also prints a step-by-step trace verifying Exercise 2.2 (p. 30).

Run:
    python3 day-03-ch02-k-armed-bandits-and-testbed.py
    python3 day-03-ch02-k-armed-bandits-and-testbed.py --runs 2000 --steps 1000
"""
from __future__ import annotations

import argparse
import random
from typing import Dict, List, Tuple


def run_testbed(
    epsilons: Tuple[float, ...] = (0.0, 0.01, 0.1),
    k: int = 10,
    runs: int = 500,
    steps: int = 1000,
    seed: int = 42,
) -> Dict[float, Tuple[List[float], List[float]]]:
    """Run the k-armed testbed and return (avg_reward, pct_optimal) curves."""
    rng = random.Random(seed)
    results: Dict[float, Tuple[List[float], List[float]]] = {}

    for eps in epsilons:
        reward_sum = [0.0] * steps
        optimal_hits = [0] * steps

        for _ in range(runs):
            q_true = [rng.gauss(0.0, 1.0) for _ in range(k)]
            best_arm = max(range(k), key=lambda a: q_true[a])

            q_est = [0.0] * k
            counts = [0] * k

            for t in range(steps):
                if rng.random() < eps:
                    action = rng.randrange(k)
                else:
                    max_q = max(q_est)
                    best_candidates = [a for a, q in enumerate(q_est) if q == max_q]
                    action = rng.choice(best_candidates)

                reward = rng.gauss(q_true[action], 1.0)
                counts[action] += 1
                # Incremental equivalent of sample average Eq. (2.1):
                q_est[action] += (reward - q_est[action]) / counts[action]

                reward_sum[t] += reward
                if action == best_arm:
                    optimal_hits[t] += 1

        avg_reward = [r / runs for r in reward_sum]
        pct_optimal = [100.0 * h / runs for h in optimal_hits]
        results[eps] = (avg_reward, pct_optimal)

    return results


def verify_exercise_2_2() -> None:
    """Trace Sutton & Barto Exercise 2.2 (k=4, Q1=0) to flag exploratory steps."""
    trace = [(1, 1), (2, 1), (2, 2), (2, 2), (3, 0)]
    totals = [0.0] * 4
    counts = [0] * 4

    print("Exercise 2.2 Step-by-Step Trace (Q1(a) = 0):")
    for t, (action, reward) in enumerate(trace, start=1):
        q = [totals[i] / counts[i] if counts[i] > 0 else 0.0 for i in range(4)]
        max_q = max(q)
        greedy_set = [i + 1 for i, val in enumerate(q) if val == max_q]
        status = "POSSIBLY eps" if action in greedy_set else "DEFINITELY eps"
        print(
            f"  t={t}: Q_t={[round(x, 2) for x in q]} | "
            f"greedy={greedy_set} | A_t={action}, R_t={reward} -> {status}"
        )
        idx = action - 1
        counts[idx] += 1
        totals[idx] += reward


def main() -> None:
    parser = argparse.ArgumentParser(description="10-armed bandit testbed benchmark")
    parser.add_argument("--runs", type=int, default=500, help="Number of bandit tasks")
    parser.add_argument("--steps", type=int, default=1000, help="Steps per run")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed")
    args = parser.parse_args()

    verify_exercise_2_2()
    print(f"\n10-Armed Testbed ({args.runs} runs x {args.steps} steps):")
    results = run_testbed(runs=args.runs, steps=args.steps, seed=args.seed)
    checkpoints = [1, 100, 250, 500, args.steps]

    for eps, (avg_r, pct_opt) in results.items():
        summary = " | ".join(
            f"t={t}: R={avg_r[t - 1]:.3f} ({pct_opt[t - 1]:.1f}% opt)"
            for t in checkpoints if t <= args.steps
        )
        print(f"  eps={eps:<4}: {summary}")


if __name__ == "__main__":
    main()
