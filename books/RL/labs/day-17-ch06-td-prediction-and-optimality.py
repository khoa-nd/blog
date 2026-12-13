#!/usr/bin/env python3
"""
Day 17 Lab — TD(0) Prediction, Bootstrapping Advantages & Batch Optimality
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 6 (§6.1–6.3)

Reproduces:
  1. Example 6.1 (Driving Home): MC vs. TD(0) errors & telescoping sum identity (Eq. 6.6)
  2. Example 6.2 (5-State Random Walk MRP): Online TD(0) vs. Constant-alpha MC RMS curves
  3. Example 6.3 (Batch Random Walk): Batch TD(0) vs. Batch MC RMS error
  4. Example 6.4 (You Are the Predictor): Certainty-equivalence V(A)=0.75 vs. MSE V(A)=0.00

Run:
  python3 day-17-ch06-td-prediction-and-optimality.py
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple

TRUE_RW_VALUES = [1 / 6, 2 / 6, 3 / 6, 4 / 6, 5 / 6]  # States A..E (indices 0..4)


def driving_home_demo() -> None:
    """Example 6.1: Compare offline MC errors vs. online TD(0) errors."""
    states = [
        ("leaving office", 0, 30),
        ("reach car (rain)", 5, 35),
        ("exiting highway", 20, 15),
        ("2ndary road (truck)", 30, 10),
        ("home street", 40, 3),
        ("arrive home", 43, 0),
    ]
    total_time = states[-1][1]
    print("=== Example 6.1: Driving Home (gamma = 1, alpha = 1) ===")
    print(f"{'State':<22} {'R_{t+1}':>7} {'V(S_t)':>7} {'G_t':>6} {'MC Err':>8} {'TD Err δ_t':>11}")
    td_sum = 0.0
    for t in range(len(states) - 1):
        name, elapsed, v_s = states[t]
        _, next_elapsed, v_next = states[t + 1]
        r_next = next_elapsed - elapsed
        g_t = total_time - elapsed
        mc_err = g_t - v_s
        td_err = r_next + v_next - v_s
        td_sum += td_err
        print(f"{name:<22} {r_next:>7.1f} {v_s:>7.1f} {g_t:>6.1f} {mc_err:>+8.1f} {td_err:>+11.1f}")
    print(f"Telescoping check (Eq. 6.6): sum(δ_t) = {td_sum:+.1f} == G_0 - V(S_0) = {(total_time - 30):+.1f}\n")


def generate_random_walk_episode(rng: random.Random) -> List[Tuple[int, float]]:
    """Sample one episode in the 5-state Random Walk MRP (start at C = index 2)."""
    s = 2
    traj: List[Tuple[int, float]] = []
    while 0 <= s < 5:
        step = -1 if rng.random() < 0.5 else 1
        s_next = s + step
        r = 1.0 if s_next == 5 else 0.0
        traj.append((s, r))
        s = s_next
    return traj


def rms_error(values: List[float]) -> float:
    return math.sqrt(sum((v - tv) ** 2 for v, tv in zip(values, TRUE_RW_VALUES)) / 5.0)


def random_walk_online_benchmark(n_runs: int = 100, n_episodes: int = 100, seed: int = 42) -> None:
    """Example 6.2: Average RMS error over 100 runs for online TD(0) vs. Constant-alpha MC."""
    td_alphas = [0.05, 0.10, 0.15]
    mc_alphas = [0.01, 0.02, 0.03, 0.04]

    td_rms = {a: [0.0] * n_episodes for a in td_alphas}
    mc_rms = {a: [0.0] * n_episodes for a in mc_alphas}

    rng = random.Random(seed)
    for _ in range(n_runs):
        episodes = [generate_random_walk_episode(rng) for _ in range(n_episodes)]

        for alpha in td_alphas:
            v = [0.5] * 5
            for ep_idx, ep in enumerate(episodes):
                for t, (s, r) in enumerate(ep):
                    v_next = v[ep[t + 1][0]] if t + 1 < len(ep) else 0.0
                    v[s] += alpha * (r + v_next - v[s])
                td_rms[alpha][ep_idx] += rms_error(v) / n_runs

        for alpha in mc_alphas:
            v = [0.5] * 5
            for ep_idx, ep in enumerate(episodes):
                g = ep[-1][1]  # Undiscounted; only final right-exit gives +1
                for s, _ in ep:
                    v[s] += alpha * (g - v[s])
                mc_rms[alpha][ep_idx] += rms_error(v) / n_runs

    print(f"=== Example 6.2: Random Walk Online RMS Error ({n_runs} runs) ===")
    print("Method        alpha    Ep 10    Ep 25    Ep 50   Ep 100")
    for a in td_alphas:
        c = td_rms[a]
        print(f"TD(0)         {a:5.2f}   {c[9]:6.4f}   {c[24]:6.4f}   {c[49]:6.4f}   {c[99]:6.4f}")
    for a in mc_alphas:
        c = mc_rms[a]
        print(f"Const-α MC    {a:5.2f}   {c[9]:6.4f}   {c[24]:6.4f}   {c[49]:6.4f}   {c[99]:6.4f}")
    print()


def batch_td_and_mc(
    episodes: List[List[Tuple[str, float]]],
    states: List[str],
    alpha: float = 0.005,
    tol: float = 1e-7,
    max_iters: int = 20000,
) -> Tuple[Dict[str, float], Dict[str, float]]:
    """Run batch TD(0) and batch constant-alpha MC until convergence on a fixed episode set."""
    v_td = {s: 0.0 for s in states}
    v_mc = {s: 0.0 for s in states}

    for _ in range(max_iters):
        inc = {s: 0.0 for s in states}
        for ep in episodes:
            for t, (s, r) in enumerate(ep):
                v_next = v_td[ep[t + 1][0]] if t + 1 < len(ep) else 0.0
                inc[s] += alpha * (r + v_next - v_td[s])
        delta = max(abs(d) for d in inc.values())
        for s in states:
            v_td[s] += inc[s]
        if delta < tol:
            break

    for _ in range(max_iters):
        inc = {s: 0.0 for s in states}
        for ep in episodes:
            g = sum(r for _, r in ep)
            running_g = g
            for s, r in ep:
                inc[s] += alpha * (running_g - v_mc[s])
                running_g -= r
        delta = max(abs(d) for d in inc.values())
        for s in states:
            v_mc[s] += inc[s]
        if delta < tol:
            break

    return v_td, v_mc


def example_6_4_demo() -> None:
    """Example 6.4: You Are the Predictor — Batch TD(0) vs. Batch MC."""
    episodes = [
        [("A", 0.0), ("B", 0.0)],
        [("B", 1.0)],
        [("B", 1.0)],
        [("B", 1.0)],
        [("B", 1.0)],
        [("B", 1.0)],
        [("B", 1.0)],
        [("B", 0.0)],
    ]
    v_td, v_mc = batch_td_and_mc(episodes, ["A", "B"])
    print("=== Example 6.4: You Are the Predictor (8-Episode Batch) ===")
    print(f"Batch MC    (Min training MSE):      V(A) = {v_mc['A']:.4f}, V(B) = {v_mc['B']:.4f}")
    print(f"Batch TD(0) (Certainty-equivalence): V(A) = {v_td['A']:.4f}, V(B) = {v_td['B']:.4f}")


def batch_random_walk_demo(n_runs: int = 30, n_episodes: int = 50, seed: int = 7) -> None:
    """Example 6.3 (lightweight): Batch TD(0) vs. Batch MC on Random Walk."""
    rng = random.Random(seed)
    td_final, mc_final = 0.0, 0.0
    names = ["A", "B", "C", "D", "E"]
    for _ in range(n_runs):
        eps = [
            [(names[s], r) for s, r in generate_random_walk_episode(rng)]
            for _ in range(n_episodes)
        ]
        v_td, v_mc = batch_td_and_mc(eps, names, alpha=0.002, tol=1e-5, max_iters=5000)
        td_final += rms_error([v_td[k] for k in names]) / n_runs
        mc_final += rms_error([v_mc[k] for k in names]) / n_runs
    print(f"\n=== Example 6.3: Batch Random Walk after {n_episodes} eps ({n_runs} runs) ===")
    print(f"Batch MC RMS error:    {mc_final:.4f}")
    print(f"Batch TD(0) RMS error: {td_final:.4f}")


if __name__ == "__main__":
    driving_home_demo()
    random_walk_online_benchmark()
    example_6_4_demo()
    batch_random_walk_demo()
