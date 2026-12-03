#!/usr/bin/env python3
"""Day 07 Lab — Sutton & Barto Ch. 3 (§3.3–3.4):
Returns, Discounting, Recursive Identity G_t = R_{t+1} + gamma * G_{t+1},
and Unified Episodic/Continuing Notation.

Covers:
  - Eq. (3.8)–(3.10): Discounted returns and infinite geometric series bound
  - Eq. (3.9): O(T) backward return computation
  - Exercise 3.8 (p. 56): G_0..G_5 for gamma=0.5, R=[-1, 2, 6, 3, 2]
  - Exercise 3.9 (p. 56): G_1 and G_0 for gamma=0.9, R_1=2, R_{2..}=7
  - Example 3.4 & Exercise 3.7 (p. 56): Pole-balancing & maze discounting intuition
  - Eq. (3.11): Absorbing terminal state equivalence (finite vs zero-padded infinite)

Run:
    python3 day-07-ch03-returns-episodes-unified-notation.py
"""
from __future__ import annotations

from typing import List


def compute_returns_backward(rewards: List[float], gamma: float) -> List[float]:
    """Compute [G_0, G_1, ..., G_T] in O(T) via Eq. (3.9): G_t = R_{t+1} + gamma * G_{t+1}.

    Args:
        rewards: Sequence [R_1, R_2, ..., R_T] of length T.
        gamma: Discount rate in [0, 1].

    Returns:
        List of length T + 1 where index t is G_t and G_T = 0.0.
    """
    t_final = len(rewards)
    returns = [0.0] * (t_final + 1)
    for t in range(t_final - 1, -1, -1):
        returns[t] = rewards[t] + gamma * returns[t + 1]
    return returns


def compute_return_direct(rewards: List[float], t: int, gamma: float) -> float:
    """Compute G_t directly from Eq. (3.11): sum_{k=t+1}^T gamma^{k-t-1} R_k."""
    return sum((gamma ** offset) * r for offset, r in enumerate(rewards[t:]))


def verify_exercises() -> None:
    """Verify Exercise 3.8, Exercise 3.9, Eq. (3.10), and absorbing-state equivalence."""
    # 1. Exercise 3.8 (p. 56)
    ex38_rewards = [-1.0, 2.0, 6.0, 3.0, 2.0]
    g_seq = compute_returns_backward(ex38_rewards, gamma=0.5)
    expected_38 = [2.0, 6.0, 8.0, 4.0, 2.0, 0.0]
    assert g_seq == expected_38, f"Expected {expected_38}, got {g_seq}"
    for t in range(len(ex38_rewards) + 1):
        assert abs(g_seq[t] - compute_return_direct(ex38_rewards, t, 0.5)) < 1e-12

    print("=== Exercise 3.8 (gamma=0.5, R=[-1, 2, 6, 3, 2], T=5) ===")
    for t, g_val in enumerate(g_seq):
        print(f"  G_{t} = {g_val:g}")

    # 2. Exercise 3.9 (p. 56): R_1 = 2, followed by infinite 7s, gamma = 0.9
    gamma_39 = 0.9
    g1_analytic = 7.0 / (1.0 - gamma_39)  # Eq. (3.10) scaled by 7
    g0_analytic = 2.0 + gamma_39 * g1_analytic
    # Approximate with a long rollout of 500 steps
    approx = compute_returns_backward([2.0] + [7.0] * 500, gamma=gamma_39)
    assert abs(g1_analytic - 70.0) < 1e-9
    assert abs(g0_analytic - 65.0) < 1e-9
    assert abs(approx[1] - g1_analytic) < 1e-6
    assert abs(approx[0] - g0_analytic) < 1e-6

    print("\n=== Exercise 3.9 (gamma=0.9, R_1=2, R_{k>=2}=7) ===")
    print(f"  G_1 = 7 / (1 - 0.9) = {g1_analytic:.1f}")
    print(f"  G_0 = 2 + 0.9 * G_1 = {g0_analytic:.1f}")

    # 3. Unified absorbing-state equivalence (§3.4, p. 57)
    ep_rewards = [1.0, 1.0, 1.0]
    padded_rewards = ep_rewards + [0.0] * 100  # absorbing terminal state loop
    for g in (0.0, 0.5, 0.9, 1.0):
        g_ep = compute_returns_backward(ep_rewards, gamma=g)[0]
        g_cont = compute_returns_backward(padded_rewards, gamma=g)[0]
        assert abs(g_ep - g_cont) < 1e-12
    print("\n=== Absorbing-State Equivalence (§3.4, R=[+1,+1,+1, 0,0,...]) ===")
    print("  Episodic G_0 == Zero-padded Continuing G_0 for gamma in {0, 0.5, 0.9, 1.0} [OK]")


def demo_maze_and_pole_balancing() -> None:
    """Demonstrate Exercise 3.7 (maze trap) and Example 3.4 (pole-balancing)."""
    print("\n=== Exercise 3.7: Sparse Maze Escape (+1 at exit, 0 elsewhere) ===")
    fast_escape = [0.0, 0.0, 1.0]         # T = 3 steps
    slow_escape = [0.0] * 19 + [1.0]      # T = 20 steps
    for gamma in (1.0, 0.9):
        g_fast = compute_returns_backward(fast_escape, gamma)[0]
        g_slow = compute_returns_backward(slow_escape, gamma)[0]
        note = "NO incentive for speed!" if abs(g_fast - g_slow) < 1e-12 else "Prefers fast escape!"
        print(f"  gamma={gamma:.1f} -> G_0(T=3)={g_fast:.3f}, G_0(T=20)={g_slow:.3f}  ({note})")

    print("\n=== Example 3.4: Continuing Pole-Balancing (-1 on failure, 0 otherwise) ===")
    fail_at_5 = [0.0, 0.0, 0.0, 0.0, -1.0]
    fail_at_25 = [0.0] * 24 + [-1.0]
    gamma = 0.9
    print(f"  gamma=0.9 -> Failure at K=5:  G_0 = {compute_returns_backward(fail_at_5, gamma)[0]:+.4f}")
    print(f"  gamma=0.9 -> Failure at K=25: G_0 = {compute_returns_backward(fail_at_25, gamma)[0]:+.4f}")


def main() -> None:
    verify_exercises()
    demo_maze_and_pole_balancing()


if __name__ == "__main__":
    main()
