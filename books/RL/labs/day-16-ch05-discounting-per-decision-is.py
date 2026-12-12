"""
Day 16 Lab — Discounting-Aware & Per-Decision Importance Sampling
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Sections 5.8–5.10

Compares four off-policy Monte Carlo estimators on a finite-horizon chain MDP:
  1. Standard Ordinary IS (Eq. 5.5)
  2. Discounting-Aware Ordinary IS (Eq. 5.9)
  3. Discounting-Aware Weighted IS (Eq. 5.10)
  4. Per-Decision Ordinary IS (Eq. 5.15)
Also illustrates Exercise 5.15: action-value Q(s, a) IS uses rho_{t+1:T-1} (one fewer ratio).
"""

import math
import random
from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class Episode:
    actions: List[int]   # 0 = target-preferred, 1 = exploratory
    rewards: List[float] # R_1, ..., R_T
    ratios: List[float]  # pi(A_k | S_k) / b(A_k | S_k) for k = 0..T-1


def sample_episode(
    horizon: int,
    pi_prob: float,
    b_prob: float,
    rng: random.Random,
) -> Episode:
    """
    Generate an episode of fixed length `horizon` from a simple chain:
    - Taking action 0 gives reward +1.0 at step 1, +0.2 at later steps.
    - Taking action 1 gives reward  0.0 at every step.
    Target policy pi picks action 0 with probability pi_prob.
    Behavior policy b picks action 0 with probability b_prob.
    """
    actions, rewards, ratios = [], [], []
    for k in range(horizon):
        a = 0 if rng.random() < b_prob else 1
        p_pi = pi_prob if a == 0 else (1.0 - pi_prob)
        p_b = b_prob if a == 0 else (1.0 - b_prob)
        r = (1.0 if k == 0 else 0.2) if a == 0 else 0.0
        actions.append(a)
        rewards.append(r)
        ratios.append(p_pi / p_b)
    return Episode(actions=actions, rewards=rewards, ratios=ratios)


def exact_v_pi(horizon: int, gamma: float, pi_prob: float) -> float:
    """Analytical ground-truth v_pi(S_0) for the independent-step chain."""
    total = 0.0
    for k in range(horizon):
        expected_r = pi_prob * (1.0 if k == 0 else 0.2)
        total += (gamma ** k) * expected_r
    return total


def evaluate_episode(ep: Episode, gamma: float) -> Tuple[float, float, float, float, float]:
    """
    Return per-episode quantities from t = 0:
      - std_ois: full-horizon rho_{0:T-1} * G_0
      - da_num:  discounting-aware numerator (Eq. 5.9 & 5.10)
      - da_den:  discounting-aware weight denominator (Eq. 5.10)
      - pd_ois:  per-decision return G_tilde_0 (Eq. 5.15)
      - q_ois:   action-value OIS sample for (S_0, A_0) using rho_{1:T-1} (Ex. 5.15)
    """
    T = len(ep.rewards)
    # Prefix products rho_{0:k}
    prefix_rho = []
    prod = 1.0
    for r in ep.ratios:
        prod *= r
        prefix_rho.append(prod)

    # Full discounted return G_0
    G0 = sum((gamma ** k) * ep.rewards[k] for k in range(T))
    std_ois = prefix_rho[-1] * G0

    # Discounting-aware flat partial returns G_bar_{0:h} = sum_{j=0}^{h-1} R_{j+1}
    da_num = 0.0
    da_den = 0.0
    flat_partial = 0.0
    for h in range(1, T + 1):
        flat_partial += ep.rewards[h - 1]
        rho_trunc = prefix_rho[h - 1]
        if h < T:
            weight = (1.0 - gamma) * (gamma ** (h - 1))
        else:
            weight = gamma ** (T - 1)
        da_num += weight * rho_trunc * flat_partial
        da_den += weight * rho_trunc

    # Per-decision importance sampling (Eq. 5.15)
    pd_ois = sum((gamma ** k) * prefix_rho[k] * ep.rewards[k] for k in range(T))

    # Exercise 5.15: for Q(S_0, A_0), A_0 is already conditioned on -> drop ratios[0]
    rho_after_0 = 1.0
    for r in ep.ratios[1:]:
        rho_after_0 *= r
    q_ois = rho_after_0 * G0

    return std_ois, da_num, da_den, pd_ois, q_ois


def benchmark(gamma: float, horizon: int = 12, n_episodes: int = 400, n_runs: int = 150) -> None:
    pi_prob = 0.90
    b_prob = 0.50
    true_v = exact_v_pi(horizon, gamma, pi_prob)
    rng = random.Random(42)

    sq_err = {"Standard OIS": 0.0, "Discounting-Aware OIS": 0.0, "Discounting-Aware WIS": 0.0, "Per-Decision OIS": 0.0}
    means = {k: 0.0 for k in sq_err}

    for _ in range(n_runs):
        s_std = s_da_num = s_da_den = s_pd = 0.0
        for _ in range(n_episodes):
            ep = sample_episode(horizon, pi_prob, b_prob, rng)
            std_ois, da_num, da_den, pd_ois, _ = evaluate_episode(ep, gamma)
            s_std += std_ois
            s_da_num += da_num
            s_da_den += da_den
            s_pd += pd_ois

        ests = {
            "Standard OIS": s_std / n_episodes,
            "Discounting-Aware OIS": s_da_num / n_episodes,
            "Discounting-Aware WIS": (s_da_num / s_da_den) if s_da_den > 0 else 0.0,
            "Per-Decision OIS": s_pd / n_episodes,
        }
        for name, val in ests.items():
            means[name] += val / n_runs
            sq_err[name] += ((val - true_v) ** 2) / n_runs

    print(f"\n=== Horizon T={horizon}, gamma={gamma:.2f}, pi(0)={pi_prob}, b(0)={b_prob} ===")
    print(f"Analytical ground-truth v_pi(S_0) = {true_v:.4f}")
    print(f"{'Estimator':<24} | {'Mean Est':>9} | {'RMSE':>9}")
    print("-" * 48)
    for name in sq_err:
        print(f"{name:<24} | {means[name]:>9.4f} | {math.sqrt(sq_err[name]):>9.4f}")


if __name__ == "__main__":
    print("Comparing Off-Policy MC Estimators across gamma regimes:")
    for g in (0.0, 0.5, 0.9, 1.0):
        benchmark(gamma=g)
