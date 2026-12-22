#!/usr/bin/env python3
"""Day 26 Lab: Value Approximation, VE Objective & Semi-Gradient Descent.

Reproduces Sutton & Barto (2nd Ed.) Example 9.1 & Figure 9.1 in pure Python:
  - 1000-state Random Walk (start at state 500, uniform +-1..100 step)
  - Exact Dynamic Programming computation of true v_pi(s) and on-policy mu(s)
  - Gradient Monte Carlo with State Aggregation (Eq. 9.7, unbiased target G_t)
  - Semi-Gradient TD(0) with State Aggregation (bootstrapped target R + v_hat(S', w))
  - Mean Squared Value Error VE(w) and Root VE comparison

Run:
    python3 day-26-ch09-value-approx-ve-semigradient.py
"""
from __future__ import annotations

import math
import random

N_STATES = 1000
START_STATE = 500
STEP_RANGE = 100


def compute_exact_truth(tol: float = 1e-10) -> tuple[list[float], list[float]]:
    """Compute exact true state values v_pi(1..1000) and on-policy mu(1..1000)."""
    v = [0.0] * (N_STATES + 2)
    for s in range(1, N_STATES + 1):
        v[s] = (2.0 * s / (N_STATES + 1)) - 1.0

    for _ in range(1000):
        prefix = [0.0] * (N_STATES + 2)
        acc = 0.0
        for s in range(1, N_STATES + 1):
            acc += v[s]
            prefix[s] = acc
        next_v = [0.0] * (N_STATES + 2)
        max_diff = 0.0
        for s in range(1, N_STATES + 1):
            left_in = min(STEP_RANGE, s - 1)
            left_term = STEP_RANGE - left_in
            right_in = min(STEP_RANGE, N_STATES - s)
            right_term = STEP_RANGE - right_in
            sum_l = prefix[s - 1] - prefix[s - 1 - left_in]
            sum_r = prefix[s + right_in] - prefix[s]
            nv = (sum_l + sum_r - left_term + right_term) / (2.0 * STEP_RANGE)
            next_v[s] = nv
            diff = abs(nv - v[s])
            if diff > max_diff:
                max_diff = diff
        v = next_v
        if max_diff < tol:
            break

    # Compute episodic on-policy visit counts eta(s) via Eq. 9.2:
    # eta(s) = h(s) + sum_{s_bar} eta(s_bar) p(s | s_bar)
    eta = [0.0] * (N_STATES + 1)
    eta[START_STATE] = 1.0
    for _ in range(1000):
        prefix = [0.0] * (N_STATES + 1)
        acc = 0.0
        for s in range(1, N_STATES + 1):
            acc += eta[s]
            prefix[s] = acc
        next_eta = [0.0] * (N_STATES + 1)
        next_eta[START_STATE] = 1.0
        max_diff = 0.0
        for s in range(1, N_STATES + 1):
            lo = max(1, s - STEP_RANGE)
            hi = min(N_STATES, s + STEP_RANGE)
            incoming = (prefix[hi] - prefix[lo - 1]) - eta[s]
            ne = next_eta[s] + incoming / (2.0 * STEP_RANGE)
            next_eta[s] = ne
            diff = abs(ne - eta[s])
            if diff > max_diff:
                max_diff = diff
        eta = next_eta
        if max_diff < tol:
            break

    total_eta = sum(eta[1:])
    mu = [x / total_eta for x in eta[1:]]
    return v[1:-1], mu


def step_1000_walk(s: int, rng: random.Random) -> tuple[int, float, bool]:
    """Take one random transition from state s in {1..1000}."""
    delta = rng.randint(1, STEP_RANGE)
    if rng.random() < 0.5:
        delta = -delta
    nxt = s + delta
    if nxt <= 0:
        return 0, -1.0, True
    if nxt > N_STATES:
        return N_STATES + 1, 1.0, True
    return nxt, 0.0, False


def train_state_aggregation(
    episodes: int = 10_000,
    groups: int = 10,
    alpha: float = 2e-3,
    mode: str = "mc",
    seed: int = 42,
) -> list[float]:
    """Train state-aggregation weights via Gradient MC or Semi-Gradient TD(0)."""
    assert N_STATES % groups == 0, "groups must divide 1000 evenly"
    rng = random.Random(seed)
    w = [0.0] * groups
    group_size = N_STATES // groups

    for _ in range(episodes):
        s = START_STATE
        traj: list[int] = []
        while True:
            g = (s - 1) // group_size
            s_next, r, done = step_1000_walk(s, rng)
            if mode == "td":
                v_next = 0.0 if done else w[(s_next - 1) // group_size]
                w[g] += alpha * (r + v_next - w[g])  # Semi-gradient TD(0)
            else:
                traj.append(g)
            if done:
                if mode == "mc":
                    # Undiscounted reward is 0 until terminal, so G_t = r for all t
                    for tg in traj:
                        w[tg] += alpha * (r - w[tg])  # Gradient Monte Carlo
                break
            s = s_next

    return [w[s // group_size] for s in range(N_STATES)]


def root_ve(v_true: list[float], v_hat: list[float], mu: list[float]) -> float:
    """Compute Root Mean Squared Value Error sqrt(VE(w)) (Eq. 9.1)."""
    return math.sqrt(sum(m * (vt - vh) ** 2 for vt, vh, m in zip(v_true, v_hat, mu)))


def main() -> None:
    print("Solving exact 1000-state random walk v_pi(s) and on-policy mu(s)...")
    v_true, mu = compute_exact_truth()
    print(f"  mu(500) = {mu[499] * 100:.3f}% (book ~1.37%), "
          f"mu(499) = {mu[498] * 100:.3f}% (book ~0.17%), "
          f"mu(1) = {mu[0] * 100:.4f}% (book ~0.0147%)")
    print(f"  Edge asymmetry in Group 1: mu(100) / mu(1) = {mu[99] / mu[0]:.2f}x\n")

    groups = 10
    size = N_STATES // groups
    w_opt = [
        sum(mu[i] * v_true[i] for i in range(g * size, (g + 1) * size))
        / sum(mu[i] for i in range(g * size, (g + 1) * size))
        for g in range(groups)
    ]
    v_opt = [w_opt[s // size] for s in range(N_STATES)]

    v_mc = train_state_aggregation(episodes=10_000, groups=groups, alpha=2e-4, mode="mc", seed=7)
    v_td = train_state_aggregation(episodes=10_000, groups=groups, alpha=2e-3, mode="td", seed=7)

    print("10-Group State Aggregation Comparison (10,000 episodes):")
    print(f"  Theoretical VE* Floor (exact w*) : Root VE = {root_ve(v_true, v_opt, mu):.4f}")
    print(f"  Gradient Monte Carlo (alpha=2e-4): Root VE = {root_ve(v_true, v_mc, mu):.4f}")
    print(f"  Semi-Gradient TD(0)  (alpha=2e-3): Root VE = {root_ve(v_true, v_td, mu):.4f}\n")

    print("Group | States     | Unweighted Mean | Exact VE* w* | Gradient MC | Semi-Grad TD(0)")
    print("-" * 82)
    for g in range(groups):
        lo, hi = g * size, (g + 1) * size
        unw = sum(v_true[lo:hi]) / size
        print(
            f"  {g + 1:2d}  | {lo + 1:4d}-{hi:4d}  | "
            f"{unw:+15.4f} | {w_opt[g]:+12.4f} | {v_mc[lo]:+11.4f} | {v_td[lo]:+15.4f}"
        )


if __name__ == "__main__":
    main()
