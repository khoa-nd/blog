#!/usr/bin/env python3
"""Day 32 Lab: Average Reward & Differential Semi-Gradient n-Step Sarsa
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Sections 10.3-10.6.

Reproduces:
  1. Example 10.2 (Access-Control Queuing Task, 10 servers, priorities {1, 2, 4, 8}, p=0.06)
     using Differential Semi-Gradient 1-Step and n-Step Sarsa.
  2. Exercise 10.9: Unbiased constant-step-size trick (beta_t = beta / o_t) for R_bar.
  3. Exercise 10.8: 3-state ring MRP error variance comparison (R - R_bar vs. delta_t).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

PRIORITIES = (1, 2, 4, 8)
REJECT, ACCEPT = 0, 1


@dataclass
class AccessControlEnv:
    """Example 10.2: 10-server Access-Control Queuing Task (p. 252)."""

    n_servers: int = 10
    p_free: float = 0.06
    seed: int = 42

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.free_servers = self.n_servers
        self.priority_idx = self.rng.randrange(len(PRIORITIES))

    def reset(self) -> tuple[int, int]:
        self.free_servers = self.n_servers
        self.priority_idx = self.rng.randrange(len(PRIORITIES))
        return (self.free_servers, self.priority_idx)

    def step(self, action: int) -> tuple[tuple[int, int], float]:
        # Forced rejection when all servers are busy
        if self.free_servers == 0:
            action = REJECT

        if action == ACCEPT:
            reward = float(PRIORITIES[self.priority_idx])
            self.free_servers -= 1
        else:
            reward = 0.0

        busy = self.n_servers - self.free_servers
        freed = sum(1 for _ in range(busy) if self.rng.random() < self.p_free)
        self.free_servers += freed
        self.priority_idx = self.rng.randrange(len(PRIORITIES))
        return (self.free_servers, self.priority_idx), reward


def eps_greedy(
    state: tuple[int, int],
    q: list[list[list[float]]],
    eps: float,
    rng: random.Random,
) -> int:
    free, p_idx = state
    if free == 0:
        return REJECT
    if rng.random() < eps:
        return rng.choice((REJECT, ACCEPT))
    q_rej, q_acc = q[free][p_idx]
    if abs(q_acc - q_rej) < 1e-12:
        return rng.choice((REJECT, ACCEPT))
    return ACCEPT if q_acc > q_rej else REJECT


def differential_nstep_sarsa(
    num_steps: int = 500_000,
    n: int = 1,
    alpha: float = 0.01,
    beta: float = 0.01,
    eps: float = 0.1,
    unbiased_beta: bool = False,
    seed: int = 42,
) -> tuple[list[list[list[float]]], float]:
    """Differential semi-gradient n-step Sarsa (p. 255), tabular specialization."""
    env = AccessControlEnv(seed=seed)
    rng = random.Random(seed + 1000)
    q = [[[0.0, 0.0] for _ in range(len(PRIORITIES))] for _ in range(env.n_servers + 1)]
    r_bar = 0.0
    trace_o = 0.0

    mod = n + 1
    S: list[tuple[int, int]] = [(0, 0)] * mod
    A: list[int] = [0] * mod
    R: list[float] = [0.0] * mod

    S[0] = env.reset()
    A[0] = eps_greedy(S[0], q, eps, rng)

    for t in range(num_steps):
        s_next, reward = env.step(A[t % mod])
        S[(t + 1) % mod] = s_next
        R[(t + 1) % mod] = reward
        A[(t + 1) % mod] = eps_greedy(s_next, q, eps, rng)

        tau = t - n + 1
        if tau >= 0:
            delta = sum(R[i % mod] - r_bar for i in range(tau + 1, tau + n + 1))
            sn, an = S[(tau + n) % mod], A[(tau + n) % mod]
            st, at = S[tau % mod], A[tau % mod]
            delta += q[sn[0]][sn[1]][an] - q[st[0]][st[1]][at]

            if unbiased_beta:
                # Exercise 10.9 unbiased constant-step-size trick
                trace_o += beta * (1.0 - trace_o)
                step_beta = beta / trace_o
            else:
                step_beta = beta

            r_bar += step_beta * delta
            q[st[0]][st[1]][at] += alpha * delta

    return q, r_bar


def verify_exercise_10_8_ring_mrp(steps: int = 300, beta: float = 0.05) -> None:
    """Exercise 10.8: Compare R_bar stability using (R - R_bar) vs. differential delta_t."""
    # 3-state ring A(0) -> B(1) -> C(2) -> A(0); reward +1 on arrival at A (C -> A)
    rewards = (0.0, 0.0, 1.0)
    v_true = (-1.0 / 3.0, 0.0, 1.0 / 3.0)
    r_naive, r_td = 1.0 / 3.0, 1.0 / 3.0
    naive_errs, td_errs = [], []

    for t in range(steps):
        s, sn = t % 3, (t + 1) % 3
        r = rewards[s]
        err_raw = r - r_naive
        err_td = r - r_td + v_true[sn] - v_true[s]
        naive_errs.append(abs(err_raw))
        td_errs.append(abs(err_td))
        r_naive += beta * err_raw
        r_td += beta * err_td

    print("\n=== Exercise 10.8: 3-State Ring MRP (True r = 0.3333) ===")
    print(f"  Mean |R - R_bar| error : {sum(naive_errs)/len(naive_errs):.4f}  (final R_bar = {r_naive:.4f})")
    print(f"  Mean |delta_t| error   : {sum(td_errs)/len(td_errs):.4f}  (final R_bar = {r_td:.4f})")


def print_policy_table(q: list[list[list[float]]], r_bar: float, label: str) -> None:
    print(f"\n=== {label} | Learned R_bar = {r_bar:.3f} ===")
    header = "Priority | " + " ".join(f"{f:>2d}" for f in range(1, 11)) + "  (Free Servers)"
    print(header)
    print("-" * len(header))
    for p_idx, p_val in enumerate(PRIORITIES):
        row = " ".join(" A" if q[f][p_idx][ACCEPT] >= q[f][p_idx][REJECT] else " R" for f in range(1, 11))
        print(f"   P={p_val:<2d}  | {row}")


def main() -> None:
    print("Running Access-Control Queuing Task (Example 10.2)...")
    q1, r1 = differential_nstep_sarsa(num_steps=600_000, n=1, alpha=0.01, beta=0.01, unbiased_beta=False)
    print_policy_table(q1, r1, "1-Step Differential Sarsa (600k steps)")

    q4, r4 = differential_nstep_sarsa(num_steps=600_000, n=4, alpha=0.005, beta=0.01, unbiased_beta=True)
    print_policy_table(q4, r4, "4-Step Differential Sarsa + Ex. 10.9 Unbiased Beta (600k steps)")

    verify_exercise_10_8_ring_mrp()


if __name__ == "__main__":
    main()
