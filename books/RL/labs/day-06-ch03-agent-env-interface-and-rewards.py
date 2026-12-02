#!/usr/bin/env python3
"""Day 06 Lab — Sutton & Barto Ch. 3 (§3.1–3.2):
The Agent-Environment Interface, Recycling Robot (Example 3.3),
and the 4-argument dynamics distribution p(s', r | s, a) (Exercise 3.4).
"""
import random
from collections import defaultdict


def build_recycling_robot_dynamics(
    alpha: float = 0.7,
    beta: float = 0.6,
    r_search: float = 2.0,
    r_wait: float = 0.5,
) -> dict[tuple[str, str], list[tuple[str, float, float]]]:
    """Return p(s', r | s, a) as {(s, a): [(s_next, reward, prob), ...]}.

    Note: To represent discrete rewards in Exercise 3.4, expected rewards
    r_search and r_wait are treated as exact deterministic rewards for those
    transitions, while battery depletion yields -3.0.
    """
    return {
        ("high", "search"): [
            ("high", r_search, alpha),
            ("low", r_search, 1.0 - alpha),
        ],
        ("high", "wait"): [
            ("high", r_wait, 1.0),
        ],
        ("low", "search"): [
            ("low", r_search, beta),
            ("high", -3.0, 1.0 - beta),
        ],
        ("low", "wait"): [
            ("low", r_wait, 1.0),
        ],
        ("low", "recharge"): [
            ("high", 0.0, 1.0),
        ],
    }


def verify_exercise_3_4(dynamics: dict) -> None:
    """Verify Eq. (3.3): sum_{s', r} p(s', r | s, a) == 1 and derive (3.4)-(3.6)."""
    print("=== Exercise 3.4: 4-Argument Dynamics p(s', r | s, a) ===")
    print(f"{'s':<6} {'a':<9} {'s_next':<7} {'r':>6} {'p(s\',r|s,a)':>12}")
    print("-" * 46)
    for (s, a), outcomes in dynamics.items():
        total_p = sum(prob for _, _, prob in outcomes)
        assert abs(total_p - 1.0) < 1e-9, f"Probabilities for {(s, a)} sum to {total_p}"
        for s_next, r, prob in outcomes:
            print(f"{s:<6} {a:<9} {s_next:<7} {r:>6.2f} {prob:>12.2f}")

    print("\n=== Derived Expected Rewards r(s, a) [Eq. 3.5] ===")
    for (s, a), outcomes in dynamics.items():
        exp_r = sum(r * prob for _, r, prob in outcomes)
        print(f"  r({s}, {a}) = {exp_r:+.3f}")


def simulate_policy(
    dynamics: dict,
    policy: dict[str, str],
    steps: int = 5000,
    seed: int = 42,
) -> float:
    """Roll out a deterministic policy in the Recycling Robot MDP."""
    rng = random.Random(seed)
    state = "high"
    total_reward = 0.0
    for _ in range(steps):
        action = policy[state]
        outcomes = dynamics[(state, action)]
        u = rng.random()
        cdf = 0.0
        for s_next, r, prob in outcomes:
            cdf += prob
            if u <= cdf:
                state = s_next
                total_reward += r
                break
    return total_reward / steps


def main() -> None:
    dynamics = build_recycling_robot_dynamics(alpha=0.7, beta=0.4, r_search=2.0, r_wait=0.5)
    verify_exercise_3_4(dynamics)

    policies = {
        "Always Search": {"high": "search", "low": "search"},
        "Search High, Wait Low": {"high": "search", "low": "wait"},
        "Search High, Recharge Low": {"high": "search", "low": "recharge"},
    }
    print("\n=== Average Reward per Step (beta=0.4, depletion risk 0.6) ===")
    for name, pol in policies.items():
        avg_r = simulate_policy(dynamics, pol)
        print(f"  {name:<26}: {avg_r:+.3f} / step")


if __name__ == "__main__":
    main()
