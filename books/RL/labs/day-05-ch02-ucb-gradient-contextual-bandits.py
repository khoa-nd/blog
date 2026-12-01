#!/usr/bin/env python3
"""
Day 05 Lab — Sutton & Barto §2.7–2.10:
UCB, Gradient Bandits & Associative Search (Contextual Bandits)
=================================================================
Reproduces three key Chapter 2 experiments using pure Python stdlib:
  1. Figure 2.4 & Exercise 2.8 (p. 36): UCB (c=2) vs. eps-greedy (eps=0.1)
     on the 10-armed testbed, printing steps 1..15 to inspect the step-11 spike.
  2. Figure 2.5 (p. 38): Gradient Bandit on shifted rewards q*(a) ~ N(+4, 1)
     with and without the average-reward baseline R_bar_t (alpha in {0.1, 0.4}).
  3. Exercise 2.10 (p. 41): Non-associative vs. Associative Search (Contextual
     Bandit) on Case A=(10, 20) vs. Case B=(90, 80) -> 50.0 vs. 55.0 reward.

Run:
    python3 day-05-ch02-ucb-gradient-contextual-bandits.py
    python3 day-05-ch02-ucb-gradient-contextual-bandits.py --runs 500 --steps 1000
"""
from __future__ import annotations

import argparse
import math
import random
from typing import Dict, List, Tuple


def argmax_tie_break(values: List[float], rng: random.Random) -> int:
    """Return an index maximizing values, breaking ties uniformly at random."""
    max_v = max(values)
    best = [i for i, v in enumerate(values) if v == max_v]
    return rng.choice(best)


def softmax(prefs: List[float]) -> List[float]:
    """Numerically stable softmax action probabilities (Eq. 2.11)."""
    m = max(prefs)
    exps = [math.exp(h - m) for h in prefs]
    z = sum(exps)
    return [e / z for e in exps]


def sample_categorical(probs: List[float], rng: random.Random) -> int:
    """Sample an action index from a probability vector."""
    u = rng.random()
    acc = 0.0
    for i, p in enumerate(probs):
        acc += p
        if u <= acc:
            return i
    return len(probs) - 1


def run_ucb_fig24(
    k: int = 10, runs: int = 400, steps: int = 1000, c: float = 2.0, eps: float = 0.1, seed: int = 11
) -> Dict[str, List[float]]:
    """Figure 2.4 & Exercise 2.8: compare UCB (c=2) vs. eps-greedy (eps=0.1)."""
    rng = random.Random(seed)
    avg_rewards = {"ucb": [0.0] * steps, "eps": [0.0] * steps}

    for _ in range(runs):
        q_true = [rng.gauss(0.0, 1.0) for _ in range(k)]
        noise = [rng.gauss(0.0, 1.0) for _ in range(steps)]

        # UCB state
        q_ucb = [0.0] * k
        n_ucb = [0] * k
        # eps-greedy state
        q_eps = [0.0] * k
        n_eps = [0] * k

        for t in range(1, steps + 1):
            # --- UCB Eq. (2.10) ---
            untried = [a for a in range(k) if n_ucb[a] == 0]
            if untried:
                a_ucb = rng.choice(untried)
            else:
                ln_t = math.log(t)
                scores = [q_ucb[a] + c * math.sqrt(ln_t / n_ucb[a]) for a in range(k)]
                a_ucb = argmax_tie_break(scores, rng)
            r_ucb = q_true[a_ucb] + noise[t - 1]
            n_ucb[a_ucb] += 1
            q_ucb[a_ucb] += (r_ucb - q_ucb[a_ucb]) / n_ucb[a_ucb]
            avg_rewards["ucb"][t - 1] += r_ucb

            # --- eps-greedy ---
            a_eps = rng.randrange(k) if rng.random() < eps else argmax_tie_break(q_eps, rng)
            r_eps = q_true[a_eps] + noise[t - 1]
            n_eps[a_eps] += 1
            q_eps[a_eps] += (r_eps - q_eps[a_eps]) / n_eps[a_eps]
            avg_rewards["eps"][t - 1] += r_eps

    return {m: [v / runs for v in arr] for m, arr in avg_rewards.items()}


def run_gradient_fig25(
    k: int = 10, runs: int = 400, steps: int = 1000, seed: int = 23
) -> Dict[str, List[float]]:
    """Figure 2.5: Gradient bandit on q*(a) ~ N(+4, 1) with vs. without baseline."""
    rng = random.Random(seed)
    configs = [
        ("alpha=0.1, with baseline", 0.1, True),
        ("alpha=0.4, with baseline", 0.4, True),
        ("alpha=0.1, no baseline", 0.1, False),
        ("alpha=0.4, no baseline", 0.4, False),
    ]
    opt_pct = {name: [0.0] * steps for name, _, _ in configs}

    for _ in range(runs):
        q_true = [4.0 + rng.gauss(0.0, 1.0) for _ in range(k)]
        best_arm = max(range(k), key=lambda a: q_true[a])
        noise = [rng.gauss(0.0, 1.0) for _ in range(steps)]

        for name, alpha, use_baseline in configs:
            prefs = [0.0] * k
            r_bar = 0.0
            for t in range(1, steps + 1):
                probs = softmax(prefs)
                action = sample_categorical(probs, rng)
                reward = q_true[action] + noise[t - 1]

                if use_baseline:
                    r_bar += (reward - r_bar) / t
                baseline = r_bar if use_baseline else 0.0

                # Eq. (2.12) stochastic gradient ascent
                adv = reward - baseline
                for a in range(k):
                    indicator = 1.0 if a == action else 0.0
                    prefs[a] += alpha * adv * (indicator - probs[a])

                if action == best_arm:
                    opt_pct[name][t - 1] += 100.0

    return {name: [v / runs for v in arr] for name, arr in opt_pct.items()}


def run_contextual_ex210(steps: int = 5000, seed: int = 42) -> Tuple[float, float]:
    """Exercise 2.10: Case A=(10,20) vs. Case B=(90,80), p=0.5 each."""
    rng = random.Random(seed)
    payoffs = {0: (10.0, 20.0), 1: (90.0, 80.0)}  # 0=Case A, 1=Case B

    # 1. Blind (non-associative) UCB agent: ignores context
    q_blind = [0.0, 0.0]
    n_blind = [0, 0]
    tot_blind = 0.0

    # 2. Contextual (associative) agent: separate table Q(s, a) per case s in {0, 1}
    q_ctx = [[0.0, 0.0], [0.0, 0.0]]
    n_ctx = [[0, 0], [0, 0]]
    tot_ctx = 0.0

    for t in range(1, steps + 1):
        case = 0 if rng.random() < 0.5 else 1

        # Blind choice
        a_b = 0 if n_blind[0] == 0 else (1 if n_blind[1] == 0 else argmax_tie_break(
            [q_blind[a] + 2.0 * math.sqrt(math.log(t) / n_blind[a]) for a in (0, 1)], rng
        ))
        r_b = payoffs[case][a_b]
        n_blind[a_b] += 1
        q_blind[a_b] += (r_b - q_blind[a_b]) / n_blind[a_b]
        tot_blind += r_b

        # Contextual choice conditioned on case
        a_c = 0 if n_ctx[case][0] == 0 else (1 if n_ctx[case][1] == 0 else argmax_tie_break(
            [q_ctx[case][a] + 2.0 * math.sqrt(math.log(t) / n_ctx[case][a]) for a in (0, 1)], rng
        ))
        r_c = payoffs[case][a_c]
        n_ctx[case][a_c] += 1
        q_ctx[case][a_c] += (r_c - q_ctx[case][a_c]) / n_ctx[case][a_c]
        tot_ctx += r_c

    return tot_blind / steps, tot_ctx / steps


def main() -> None:
    parser = argparse.ArgumentParser(description="Day 05 Bandit Experiments (Sutton & Barto §2.7–2.10)")
    parser.add_argument("--runs", type=int, default=400, help="Number of independent bandit tasks")
    parser.add_argument("--steps", type=int, default=1000, help="Steps per run")
    args = parser.parse_args()

    print("=== 1. Figure 2.4 & Exercise 2.8: UCB (c=2) vs. eps-greedy (eps=0.1) ===")
    ucb_res = run_ucb_fig24(runs=args.runs, steps=args.steps)
    print("Early steps (notice UCB spike at step 11 when every arm has N=1):")
    for t in (1, 5, 10, 11, 12, 13, 25, 100, 500, args.steps):
        if t <= args.steps:
            print(f"  step {t:4d} | UCB={ucb_res['ucb'][t-1]:+.3f} | eps-greedy={ucb_res['eps'][t-1]:+.3f}")

    print("\n=== 2. Figure 2.5: Gradient Bandit (q* ~ N(+4, 1)) With vs. Without Baseline ===")
    grad_res = run_gradient_fig25(runs=args.runs, steps=args.steps)
    for name, series in grad_res.items():
        print(f"  {name:26s} | step 100: {series[99]:5.1f}% | final: {series[-1]:5.1f}% optimal")

    print("\n=== 3. Exercise 2.10: Associative Search (Contextual Bandit) ===")
    blind_avg, ctx_avg = run_contextual_ex210(steps=5000)
    print(f"  Blind (non-associative) avg reward : {blind_avg:.2f} (theoretical max = 50.00)")
    print(f"  Contextual (associative) avg reward: {ctx_avg:.2f} (theoretical max = 55.00)")


if __name__ == "__main__":
    main()
