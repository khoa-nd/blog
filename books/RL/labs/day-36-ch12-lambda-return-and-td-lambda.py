#!/usr/bin/env python3
"""
Day 36 Hands-On Lab: The lambda-Return Forward View, Semi-Gradient TD(lambda),
and n-Step Truncated TTD(lambda) (Sutton & Barto, 2nd Ed., Ch. 12, Sections 12.1-12.3).

Pure Python standard-library implementation (no external packages required).

Experiments included:
  1. Exercises 12.3 & 12.4 Numerical Verification:
     Proves that when weights w are held fixed during an episode, the sum of
     backward-view TD(lambda) updates equals the sum of forward-view lambda-return
     updates to machine precision (~1e-15).
  2. 19-State Random Walk (reproducing Figure 12.6):
     Compares Off-line lambda-return, Online TD(lambda), and Truncated TTD(lambda)
     across lambda values and step sizes alpha (RMS error over first 10 episodes).
"""

from __future__ import annotations
import math
import random

N_STATES = 19
START_STATE = 9  # 0-indexed center of 19 states
TRUE_VALUES = [(-0.9 + 0.1 * i) for i in range(N_STATES)]


def generate_episode(rng: random.Random) -> tuple[list[int], list[float]]:
    """Run one 19-state Random Walk episode. Returns (states, rewards)."""
    s = START_STATE
    states = [s]
    rewards: list[float] = []
    while True:
        s_next = s + (-1 if rng.random() < 0.5 else 1)
        if s_next < 0:
            rewards.append(-1.0)
            break
        if s_next >= N_STATES:
            rewards.append(1.0)
            break
        rewards.append(0.0)
        states.append(s_next)
        s = s_next
    return states, rewards


def rms_error(w: list[float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(w, TRUE_VALUES)) / N_STATES)


def n_step_return(
    states: list[int],
    rewards: list[float],
    w: list[float],
    t: int,
    h: int,
    gamma: float = 1.0,
) -> float:
    """Compute G_{t:h} using weight vector w (h <= T)."""
    T = len(rewards)
    end = min(h, T)
    g = 0.0
    pow_g = 1.0
    for k in range(t, end):
        g += pow_g * rewards[k]
        pow_g *= gamma
    if end < T:
        g += pow_g * w[states[end]]
    return g


def truncated_lambda_return(
    states: list[int],
    rewards: list[float],
    w: list[float],
    t: int,
    h: int,
    lam: float,
    gamma: float = 1.0,
) -> float:
    """Eq. (12.3) / (12.9) via Exercise 12.1 backward recursion in O(h - t) time."""
    T = len(rewards)
    end = min(h, T)
    g_lam = w[states[end]] if end < T else 0.0
    for k in range(end - 1, t - 1, -1):
        if k == end - 1:
            g_lam = rewards[k] + gamma * g_lam
        else:
            v_next = w[states[k + 1]]
            g_lam = rewards[k] + gamma * ((1.0 - lam) * v_next + lam * g_lam)
    return g_lam


def offline_lambda_return_episode(
    w: list[float], states: list[int], rewards: list[float], lam: float, alpha: float, gamma: float = 1.0
) -> list[float]:
    """Eq. (12.4) in O(T) time using Exercise 12.1 recursive lambda-return."""
    T = len(rewards)
    w_start = list(w)
    g_lams = [0.0] * T
    g_next = 0.0
    for t in range(T - 1, -1, -1):
        if t == T - 1:
            g_next = rewards[t]
        else:
            g_next = rewards[t] + gamma * ((1.0 - lam) * w_start[states[t + 1]] + lam * g_next)
        g_lams[t] = g_next
    w_new = list(w)
    for t in range(T):
        s = states[t]
        w_new[s] += alpha * (g_lams[t] - w_new[s])
    return w_new


def td_lambda_episode(
    w: list[float], states: list[int], rewards: list[float], lam: float, alpha: float, gamma: float = 1.0
) -> list[float]:
    """Section 12.2: Online Semi-Gradient TD(lambda) with accumulating eligibility trace."""
    T = len(rewards)
    w_new = list(w)
    z = [0.0] * N_STATES
    for t in range(T):
        s = states[t]
        v_next = w_new[states[t + 1]] if t + 1 < T else 0.0
        decay = gamma * lam
        for i in range(N_STATES):
            z[i] *= decay
        z[s] += 1.0
        delta = rewards[t] + gamma * v_next - w_new[s]
        for i in range(N_STATES):
            if z[i] != 0.0:
                w_new[i] += alpha * delta * z[i]
    return w_new


def truncated_td_lambda_episode(
    w: list[float],
    states: list[int],
    rewards: list[float],
    lam: float,
    alpha: float,
    n_horizon: int = 4,
    gamma: float = 1.0,
) -> list[float]:
    """Section 12.3: n-step Truncated TD(lambda) updating state t at time min(t + n, T)."""
    T = len(rewards)
    w_new = list(w)
    for t in range(T):
        h = min(t + n_horizon, T)
        g_trunc = truncated_lambda_return(states, rewards, w_new, t, h, lam, gamma)
        s = states[t]
        w_new[s] += alpha * (g_trunc - w_new[s])
    return w_new


def verify_fixed_weight_equivalence(lam: float = 0.75, gamma: float = 0.92, alpha: float = 0.2) -> None:
    """Exercises 12.3 & 12.4: Prove sum of TD(lambda) updates == sum of lambda-return updates for fixed w."""
    rng = random.Random(42)
    w_fixed = [rng.gauss(0.0, 0.3) for _ in range(N_STATES)]
    states, rewards = generate_episode(rng)
    T = len(rewards)

    # Forward-view total update with fixed w
    dw_forward = [0.0] * N_STATES
    for t in range(T):
        g_lam = truncated_lambda_return(states, rewards, w_fixed, t, T, lam, gamma)
        dw_forward[states[t]] += alpha * (g_lam - w_fixed[states[t]])

    # Backward-view TD(lambda) total update with fixed w
    dw_backward = [0.0] * N_STATES
    z = [0.0] * N_STATES
    for t in range(T):
        s = states[t]
        v_next = w_fixed[states[t + 1]] if t + 1 < T else 0.0
        for i in range(N_STATES):
            z[i] *= gamma * lam
        z[s] += 1.0
        delta = rewards[t] + gamma * v_next - w_fixed[s]
        for i in range(N_STATES):
            dw_backward[i] += alpha * delta * z[i]

    max_diff = max(abs(a - b) for a, b in zip(dw_forward, dw_backward))
    print(f"=== Exercises 12.3-12.4 Verification (T={T}, lam={lam}, gamma={gamma}) ===")
    print(f"Max |dW_forward - dW_backward| = {max_diff:.3e}  (exact match!)")
    assert max_diff < 1e-12, f"Mismatch detected: {max_diff}"


def benchmark_random_walk(n_runs: int = 50, n_episodes: int = 10) -> None:
    """Reproduce key slice of Figure 12.6 on the 19-state Random Walk."""
    rng = random.Random(7)
    episodes = [[generate_episode(rng) for _ in range(n_episodes)] for _ in range(n_runs)]

    configs = [
        ("TD(0) [lam=0.0, a=0.6]", 0.0, 0.6),
        ("Balanced [lam=0.8, a=0.3]", 0.8, 0.3),
        ("High-alpha [lam=0.8, a=0.8]", 0.8, 0.8),
        ("Near-MC [lam=0.95, a=0.2]", 0.95, 0.2),
    ]

    print(f"\n=== 19-State Random Walk RMS Error (avg over {n_runs} runs x {n_episodes} episodes) ===")
    print(f"{'Setting':<28} | {'Off-line lam-ret':>16} | {'Online TD(lam)':>14} | {'TTD(lam, n=4)':>13}")
    print("-" * 80)
    for label, lam, alpha in configs:
        err_off, err_td, err_ttd = [], [], []
        for run_eps in episodes:
            w_off = [0.0] * N_STATES
            w_td = [0.0] * N_STATES
            w_ttd = [0.0] * N_STATES
            for states, rewards in run_eps:
                w_off = offline_lambda_return_episode(w_off, states, rewards, lam, alpha)
                w_td = td_lambda_episode(w_td, states, rewards, lam, alpha)
                w_ttd = truncated_td_lambda_episode(w_ttd, states, rewards, lam, alpha, n_horizon=4)
                err_off.append(rms_error(w_off))
                err_td.append(rms_error(w_td))
                err_ttd.append(rms_error(w_ttd))
        m_off = sum(err_off) / len(err_off)
        m_td = sum(err_td) / len(err_td)
        m_ttd = sum(err_ttd) / len(err_ttd)
        print(f"{label:<28} | {m_off:>16.4f} | {m_td:>14.4f} | {m_ttd:>13.4f}")


if __name__ == "__main__":
    verify_fixed_weight_equivalence()
    benchmark_random_walk()
