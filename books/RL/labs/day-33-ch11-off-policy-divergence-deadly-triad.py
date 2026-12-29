#!/usr/bin/env python3
"""
Day 33 Lab — Off-Policy Divergence, Baird's Counterexample & the Deadly Triad
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 11 (§11.1–11.3, pp. 257–266)

Pure Python (standard library only) demonstration of:
  1. Two-state w -> 2w semi-gradient TD(0) instability for gamma > 0.5
  2. Example 11.1 (Tsitsiklis & Van Roy) exact least-squares DP divergence
  3. Baird's 7-state Counterexample (Fig. 11.1–11.2):
     - Semi-gradient Off-Policy TD(0) (Eq. 11.2) -> DIVERGES
     - Semi-gradient Uniform DP (Eq. 11.9) -> DIVERGES
     - Semi-gradient On-Policy DP (mu_pi) -> CONVERGES to 0
  4. Exercise 11.3: One-step semi-gradient Q-learning on Baird's Counterexample -> DIVERGES
"""

import random


def dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def build_baird_state_features() -> list[list[float]]:
    """7x8 state feature matrix for Baird's counterexample (Fig. 11.1)."""
    X = [[0.0] * 8 for _ in range(7)]
    for i in range(6):
        X[i][i] = 2.0
        X[i][7] = 1.0
    X[6][6] = 1.0
    X[6][7] = 2.0
    return X


def demo_two_state(alpha: float = 0.1, steps: int = 25) -> None:
    print("=== 1. Two-State w -> 2w Semi-Gradient TD(0) (§11.2, p. 260) ===")
    for gamma in (0.40, 0.90):
        w = 10.0
        factor = 1.0 + alpha * (2.0 * gamma - 1.0)
        for _ in range(steps):
            delta = 0.0 + gamma * (2.0 * w) - w
            w = w + alpha * delta * 1.0
        status = "DIVERGES" if factor > 1.0 else "CONVERGES"
        print(f"  gamma={gamma:.2f} | multiplier={factor:.4f} | w_{steps}={w:10.3f}  [{status}]")


def demo_tsitsiklis_van_roy(eps: float = 0.05, sweeps: int = 30) -> None:
    print("\n=== 2. Example 11.1: Tsitsiklis & Van Roy Exact Least-Squares DP (p. 263) ===")
    crit = 5.0 / (6.0 - 4.0 * eps)
    print(f"  eps={eps:.2f} -> critical gamma = 5/(6 - 4*eps) = {crit:.4f}")
    for gamma in (0.80, 0.95):
        w = 10.0
        # Exact closed-form LS projection minimizing (w - gamma*2w_k)^2 + (2w - gamma*(1-eps)*2w_k)^2
        factor = gamma * (6.0 - 4.0 * eps) / 5.0
        for _ in range(sweeps):
            w = factor * w
        status = "DIVERGES" if factor > 1.0 else "CONVERGES"
        print(f"  gamma={gamma:.2f} | multiplier={factor:.4f} | w_{sweeps}={w:10.3f}  [{status}]")


def run_baird_dp(alpha: float = 0.01, gamma: float = 0.99, sweeps: int = 1000, on_policy: bool = False) -> list[float]:
    """Semi-gradient DP (Eq. 11.9) on Baird's counterexample."""
    X = build_baird_state_features()
    w = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 10.0, 1.0]
    mu = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0] if on_policy else [1.0 / 7.0] * 7
    for _ in range(sweeps):
        v = [dot(x, w) for x in X]
        v7 = v[6]
        dw = [0.0] * 8
        for s in range(7):
            delta = 0.0 + gamma * v7 - v[s]  # target policy pi always picks solid -> state 6
            scale = alpha * mu[s] * delta
            for j in range(8):
                dw[j] += scale * X[s][j]
        w = [wj + dwj for wj, dwj in zip(w, dw)]
    return w


def run_baird_td(alpha: float = 0.01, gamma: float = 0.99, steps: int = 1000, seed: int = 7) -> list[float]:
    """Semi-gradient off-policy TD(0) (Eq. 11.2) on Baird's counterexample."""
    rng = random.Random(seed)
    X = build_baird_state_features()
    w = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 10.0, 1.0]
    s = rng.randrange(7)
    for _ in range(steps):
        if rng.random() < 1.0 / 7.0:  # solid action: b=1/7, pi=1 -> rho=7
            s_next = 6
            delta = 0.0 + gamma * dot(X[s_next], w) - dot(X[s], w)
            scale = alpha * 7.0 * delta
            for j in range(8):
                w[j] += scale * X[s][j]
        else:  # dashed action: pi=0 -> rho=0 (no weight update)
            s_next = rng.randrange(6)
        s = s_next
    return w


def run_baird_q_learning_ex11_3(alpha: float = 0.01, gamma: float = 0.99, steps: int = 5000, seed: int = 42) -> list[float]:
    """
    Exercise 11.3: One-step semi-gradient Q-learning on Baird's counterexample.
    Action 0 = solid (-> state 6), Action 1 = dashed (-> uniform states 0..5).
    Solid action uses Baird's 8 state features; dashed action uses 7 separate indicator weights
    initialized to 0 so greedy argmax selects solid while behavior b explores dashed w.p. 6/7.
    """
    rng = random.Random(seed)
    X_solid = build_baird_state_features()
    w = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 10.0, 1.0] + [0.0] * 7

    def q_val(s: int, a: int) -> float:
        return dot(X_solid[s], w[:8]) if a == 0 else w[8 + s]

    s = rng.randrange(7)
    for _ in range(steps):
        a = 0 if rng.random() < 1.0 / 7.0 else 1
        s_next = 6 if a == 0 else rng.randrange(6)
        q_next_max = max(q_val(s_next, 0), q_val(s_next, 1))
        delta = 0.0 + gamma * q_next_max - q_val(s, a)
        if a == 0:
            for j in range(8):
                w[j] += alpha * delta * X_solid[s][j]
        else:
            w[8 + s] += alpha * delta
        s = s_next
    return w


if __name__ == "__main__":
    demo_two_state()
    demo_tsitsiklis_van_roy()

    print("\n=== 3. Baird's Counterexample (Fig. 11.2, alpha=0.01, gamma=0.99) ===")
    w_dp_off = run_baird_dp(on_policy=False, sweeps=1000)
    w_td_off = run_baird_td(steps=1000)
    w_dp_on = run_baird_dp(on_policy=True, sweeps=1000)

    print(f"  Uniform Semi-Gradient DP (1000 sweeps) : w8={w_dp_off[7]:8.2f}, w1..6={w_dp_off[0]:7.2f}, w7={w_dp_off[6]:6.2f}  [DIVERGES]")
    mean_td = sum(w_td_off[:6]) / 6.0
    print(f"  Off-Policy Semi-Grad TD  (1000 steps)  : w8={w_td_off[7]:8.2f}, mean(w1..6)={mean_td:7.2f}, w7={w_td_off[6]:6.2f}  [DIVERGES]")
    print(f"  On-Policy Semi-Grad DP   (1000 sweeps) : w8={w_dp_on[7]:8.4f}, v(s7)={(w_dp_on[6]+2*w_dp_on[7]):.4f}  [CONVERGES]")

    print("\n=== 4. Exercise 11.3: Semi-Gradient Q-Learning on Baird's Counterexample ===")
    for n_steps in (1000, 5000, 15000):
        wq = run_baird_q_learning_ex11_3(alpha=0.01, gamma=0.99, steps=n_steps)
        mean_q = sum(wq[:6]) / 6.0
        print(f"  Q-learning ({n_steps:5d} steps): w8={wq[7]:10.2f}, mean(w1..6)={mean_q:9.2f}, w7={wq[6]:7.2f}")
