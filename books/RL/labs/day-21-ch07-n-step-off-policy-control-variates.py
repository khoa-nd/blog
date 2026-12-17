#!/usr/bin/env python3
"""
Day 21 Lab — n-Step Off-Policy Learning & Control Variates
Sutton & Barto, Chapter 7 (§7.3–7.4, pp. 148–152)

Implements:
1. Exercise 7.10: Off-policy prediction benchmark comparing Simple Whole-Window
   Importance Sampling (Eq. 7.9) vs. Per-Decision Control Variates (Eq. 7.13).
2. Off-Policy n-Step Sarsa (p. 149 pseudocode, Eq. 7.11) with ring-buffer
   indexing mod (n + 1) on a 1D corridor control task.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple


# ---------------------------------------------------------------------------
# Part 1: Exercise 7.10 — Simple IS (Eq. 7.9) vs. Control Variates (Eq. 7.13)
# ---------------------------------------------------------------------------
def run_chain_episode(rng: random.Random, p_b: float) -> Tuple[List[int], List[float], List[float]]:
    """5-state chain (0..4, start at 2). Target pi(Right)=1.0, Behavior b(Right)=p_b."""
    states = [2]
    rewards = [0.0]  # 1-indexed: rewards[t+1] = R_{t+1}
    rhos: List[float] = []
    s = 2
    while len(rhos) < 60:
        go_right = rng.random() < p_b
        rho_t = (1.0 / p_b) if go_right else 0.0
        rhos.append(rho_t)
        ns = s + 1 if go_right else s - 1
        if ns < 0:
            rewards.append(0.0)
            states.append(-1)
            break
        if ns > 4:
            rewards.append(1.0)
            states.append(5)
            break
        rewards.append(0.0)
        states.append(ns)
        s = ns
    return states, rewards, rhos


def control_variate_return(
    rewards: List[float],
    states: List[int],
    rhos: List[float],
    V: List[float],
    tau: int,
    h: int,
    T: int,
    gamma: float = 1.0,
) -> float:
    """Recursive per-decision off-policy n-step return with control variates (Eq. 7.13)."""
    G = 0.0 if h >= T else V[states[h]]
    for k in range(min(h, T) - 1, tau - 1, -1):
        rho_k = rhos[k]
        G = rho_k * (rewards[k + 1] + gamma * G) + (1.0 - rho_k) * V[states[k]]
    return G


def benchmark_exercise_7_10(
    n: int = 4, p_b: float = 0.60, alpha: float = 0.06, episodes: int = 120, runs: int = 100
) -> Tuple[float, float, int, int]:
    """Compare final RMS error across `runs` seeds for Eq. 7.9 vs. Eq. 7.13."""
    simple_errs: List[float] = []
    cv_errs: List[float] = []
    total_zeroed = 0
    total_salvaged = 0

    for seed in range(runs):
        rng = random.Random(1000 + seed)
        v_simple = [0.5] * 5
        v_cv = [0.5] * 5

        for _ in range(episodes):
            states, rewards, rhos = run_chain_episode(rng, p_b)
            T = len(rhos)

            for tau in range(T):
                h = min(tau + n, T)
                st = states[tau]

                # 1. Simple whole-window IS (Eq. 7.9)
                rho_prod = 1.0
                for k in range(tau, h):
                    rho_prod *= rhos[k]
                g_plain = v_simple[states[h]] if h < T else 0.0
                for k in range(h - 1, tau - 1, -1):
                    g_plain = rewards[k + 1] + g_plain
                v_simple[st] += alpha * rho_prod * (g_plain - v_simple[st])

                # 2. Per-decision control variates (Eq. 7.13 + Eq. 7.2)
                g_cv = control_variate_return(rewards, states, rhos, v_cv, tau, h, T, gamma=1.0)
                v_cv[st] += alpha * (g_cv - v_cv[st])

                if rho_prod == 0.0:
                    total_zeroed += 1
                    if rhos[tau] > 0.0:
                        total_salvaged += 1

        simple_errs.append(math.sqrt(sum((v - 1.0) ** 2 for v in v_simple) / 5.0))
        cv_errs.append(math.sqrt(sum((v - 1.0) ** 2 for v in v_cv) / 5.0))

    return (
        sum(simple_errs) / runs,
        sum(cv_errs) / runs,
        total_zeroed,
        total_salvaged,
    )


# ---------------------------------------------------------------------------
# Part 2: Off-Policy n-Step Sarsa (Sutton & Barto p. 149 pseudocode)
# ---------------------------------------------------------------------------
def off_policy_n_step_sarsa(
    n: int = 3, alpha: float = 0.1, gamma: float = 0.95, eps_b: float = 0.3, episodes: int = 300
) -> Dict[int, List[float]]:
    """
    Corridor states 0..5 (5 is terminal goal with reward +10; step cost -1).
    Actions: 0 = Left, 1 = Right.
    Behavior policy b is eps-greedy; target policy pi is greedy wrt Q.
    """
    rng = random.Random(73)
    Q: Dict[int, List[float]] = {s: [0.0, 0.0] for s in range(6)}

    def greedy_action(s: int) -> int:
        return 1 if Q[s][1] >= Q[s][0] else 0

    def b_prob(s: int, a: int) -> float:
        g = greedy_action(s)
        return (1.0 - eps_b + eps_b / 2.0) if a == g else (eps_b / 2.0)

    def sample_b(s: int) -> int:
        return greedy_action(s) if rng.random() > eps_b else rng.choice([0, 1])

    buf = n + 1
    for _ in range(episodes):
        S = [0] * buf
        A = [0] * buf
        R = [0.0] * buf

        S[0] = 0
        A[0] = sample_b(0)
        T = 10**9
        t = 0
        while True:
            if t < T:
                s_cur = S[t % buf]
                a_cur = A[t % buf]
                s_next = min(5, max(0, s_cur + (1 if a_cur == 1 else -1)))
                r_next = 10.0 if s_next == 5 else -1.0
                R[(t + 1) % buf] = r_next
                S[(t + 1) % buf] = s_next
                if s_next == 5:
                    T = t + 1
                else:
                    A[(t + 1) % buf] = sample_b(s_next)

            tau = t - n + 1
            if tau >= 0:
                rho = 1.0
                for i in range(tau + 1, min(tau + n, T - 1) + 1):
                    si, ai = S[i % buf], A[i % buf]
                    pi_p = 1.0 if ai == greedy_action(si) else 0.0
                    rho *= pi_p / b_prob(si, ai)
                    if rho == 0.0:
                        break

                G = sum(
                    (gamma ** (i - tau - 1)) * R[i % buf]
                    for i in range(tau + 1, min(tau + n, T) + 1)
                )
                if tau + n < T:
                    G += (gamma**n) * Q[S[(tau + n) % buf]][A[(tau + n) % buf]]

                st, at = S[tau % buf], A[tau % buf]
                Q[st][at] += alpha * rho * (G - Q[st][at])

            if tau == T - 1:
                break
            t += 1

    return Q


if __name__ == "__main__":
    print("=== Exercise 7.10: Off-Policy 5-State Chain (n=4, pi(Right)=1.0, b(Right)=0.50, 40 eps, 100 runs) ===")
    print(f"{'alpha':>6} | {'Simple IS (Eq 7.9)':>18} | {'Control Var (Eq 7.13)':>21} | {'Salvaged / Zeroed':>18}")
    print("-" * 74)
    for a in [0.05, 0.10, 0.14, 0.18]:
        err_simple, err_cv, zeroed, salvaged = benchmark_exercise_7_10(n=4, p_b=0.50, alpha=a, episodes=40, runs=100)
        print(f"{a:6.2f} | {err_simple:18.4f} | {err_cv:21.4f} | {salvaged:8d} / {zeroed:<8d}")
    print()

    print("=== Off-Policy n-Step Sarsa (n=3, ring buffer mod n+1) on 1D Corridor ===")
    Q = off_policy_n_step_sarsa()
    for s in range(5):
        best = "Right" if Q[s][1] >= Q[s][0] else "Left"
        print(f"State {s}: Q(Left)={Q[s][0]:6.2f}, Q(Right)={Q[s][1]:6.2f} -> greedy pi={best}")
