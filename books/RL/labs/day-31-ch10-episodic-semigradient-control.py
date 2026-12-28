"""
Day 31 Lab — Episodic Semi-Gradient Control & n-Step Sarsa
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Chapter 10 (§10.1–10.2)

Zero-dependency (Python standard library) lab demonstrating:
1. Exact Mountain Car physics (Example 10.1, p. 245) with 8-tiling asymmetrical
   tile coding (1/8 width per dimension, separate weights per discrete action).
2. Episodic semi-gradient 1-step Sarsa (p. 244) with optimistic zero initialization
   (w = 0, epsilon = 0) showing rapid drop in steps per episode.
3. Episodic semi-gradient n-step Sarsa (p. 247) using a circular buffer mod (n + 1),
   comparing n = 1, 4, 8 on early performance and standard error (Figs. 10.3–10.4,
   Exercise 10.3).
4. Episodic semi-gradient 1-step Expected Sarsa (Exercise 10.2).

Run:
    python3 day-31-ch10-episodic-semigradient-control.py
"""

import math
import random
import statistics

ACTIONS = (-1, 0, 1)  # full reverse, coast, full forward


# ---------------------------------------------------------------------------
# Example 10.1: Mountain Car Environment (pp. 245-246)
# ---------------------------------------------------------------------------
class MountainCar:
    X_MIN, X_MAX = -1.2, 0.5
    V_MIN, V_MAX = -0.07, 0.07

    def __init__(self, rng: random.Random):
        self.rng = rng

    def reset(self) -> tuple[float, float]:
        x = self.rng.uniform(-0.6, -0.4)
        return (x, 0.0)

    def step(self, state: tuple[float, float], action: int) -> tuple[tuple[float, float], float, bool]:
        x, v = state
        v_next = v + 0.001 * action - 0.0025 * math.cos(3.0 * x)
        v_next = max(self.V_MIN, min(self.V_MAX, v_next))
        x_next = x + v_next
        if x_next <= self.X_MIN:
            x_next = self.X_MIN
            v_next = 0.0
        done = x_next >= self.X_MAX
        if done:
            x_next = self.X_MAX
        return (x_next, v_next), -1.0, done


# ---------------------------------------------------------------------------
# 8-Tiling Asymmetrical Grid Tile Coder (§9.5.4 & Footnote 1, p. 246)
# ---------------------------------------------------------------------------
class MountainCarTileCoder:
    """8 tilings, each tile covering 1/8th of the position and velocity ranges."""

    def __init__(self, num_tilings: int = 8, bins: int = 8):
        self.num_tilings = num_tilings
        self.bins = bins
        self.stride = bins + 1  # 0..8 inclusive per dimension
        self.tiles_per_tiling = self.stride * self.stride
        self.features_per_action = num_tilings * self.tiles_per_tiling
        self.num_features = 3 * self.features_per_action
        # Asymmetrical displacement vector (1, 3) across tilings (Section 9.5.4)
        self.offsets = [
            ((k * 1) % num_tilings) / num_tilings for k in range(num_tilings)
        ]
        self.v_offsets = [
            ((k * 3) % num_tilings) / num_tilings for k in range(num_tilings)
        ]

    def active_tiles(self, state: tuple[float, float], action_idx: int) -> list[int]:
        x, v = state
        sx = (x - MountainCar.X_MIN) / (MountainCar.X_MAX - MountainCar.X_MIN) * self.bins
        sv = (v - MountainCar.V_MIN) / (MountainCar.V_MAX - MountainCar.V_MIN) * self.bins
        base_a = action_idx * self.features_per_action
        indices = []
        for k in range(self.num_tilings):
            ix = min(self.bins, max(0, int(math.floor(sx + self.offsets[k]))))
            iv = min(self.bins, max(0, int(math.floor(sv + self.v_offsets[k]))))
            idx = base_a + k * self.tiles_per_tiling + ix * self.stride + iv
            indices.append(idx)
        return indices


# ---------------------------------------------------------------------------
# Linear Action-Value Helper & Epsilon-Greedy Selection
# ---------------------------------------------------------------------------
def q_value(w: list[float], tiles: list[int]) -> float:
    return sum(w[i] for i in tiles)


def select_action(
    state: tuple[float, float],
    w: list[float],
    coder: MountainCarTileCoder,
    epsilon: float,
    rng: random.Random,
) -> int:
    if epsilon > 0.0 and rng.random() < epsilon:
        return rng.randrange(len(ACTIONS))
    qs = [q_value(w, coder.active_tiles(state, a_idx)) for a_idx in range(len(ACTIONS))]
    max_q = max(qs)
    best = [i for i, q in enumerate(qs) if q == max_q]
    return rng.choice(best)


# ---------------------------------------------------------------------------
# Episodic Semi-Gradient n-Step Sarsa (Section 10.2, p. 247)
# ---------------------------------------------------------------------------
def run_nstep_sarsa(
    n: int,
    alpha_per_tiling: float,
    episodes: int = 50,
    epsilon: float = 0.0,
    gamma: float = 1.0,
    max_steps: int = 2000,
    seed: int = 0,
) -> list[int]:
    """
    Runs episodic semi-gradient n-step Sarsa on Mountain Car using circular
    buffers of size (n + 1). Set n = 1 for standard 1-step semi-gradient Sarsa.
    """
    rng = random.Random(seed)
    env = MountainCar(rng)
    coder = MountainCarTileCoder(num_tilings=8, bins=8)
    alpha = alpha_per_tiling / coder.num_tilings
    w = [0.0] * coder.num_features  # Optimistic init (all true returns are negative)

    mod = n + 1
    steps_per_ep = []

    for _ in range(episodes):
        states = [None] * mod
        actions = [0] * mod
        rewards = [0.0] * mod

        s0 = env.reset()
        a0 = select_action(s0, w, coder, epsilon, rng)
        states[0] = s0
        actions[0] = a0

        T = math.inf
        t = 0
        while True:
            if t < T:
                s_next, r, done = env.step(states[t % mod], ACTIONS[actions[t % mod]])
                states[(t + 1) % mod] = s_next
                rewards[(t + 1) % mod] = r
                if done or (t + 1) >= max_steps:
                    T = t + 1
                else:
                    actions[(t + 1) % mod] = select_action(s_next, w, coder, epsilon, rng)

            tau = t - n + 1
            if tau >= 0:
                end = int(min(tau + n, T))
                G = 0.0
                for i in range(tau + 1, end + 1):
                    G += (gamma ** (i - tau - 1)) * rewards[i % mod]
                if tau + n < T:
                    boot_tiles = coder.active_tiles(states[(tau + n) % mod], actions[(tau + n) % mod])
                    G += (gamma ** n) * q_value(w, boot_tiles)

                upd_tiles = coder.active_tiles(states[tau % mod], actions[tau % mod])
                delta = G - q_value(w, upd_tiles)
                step = alpha * delta
                for idx in upd_tiles:
                    w[idx] += step

            if tau == T - 1:
                break
            t += 1

        steps_per_ep.append(int(T))
    return steps_per_ep


# ---------------------------------------------------------------------------
# Exercise 10.2: Episodic Semi-Gradient 1-Step Expected Sarsa
# ---------------------------------------------------------------------------
def run_expected_sarsa(
    alpha_per_tiling: float = 0.5,
    episodes: int = 50,
    epsilon: float = 0.05,
    gamma: float = 1.0,
    max_steps: int = 2000,
    seed: int = 0,
) -> list[int]:
    """
    Exercise 10.2: Replace q_hat(S', A', w) with sum_a pi(a|S') q_hat(S', a, w)
    under the epsilon-greedy target/behavior policy.
    """
    rng = random.Random(seed)
    env = MountainCar(rng)
    coder = MountainCarTileCoder(num_tilings=8, bins=8)
    alpha = alpha_per_tiling / coder.num_tilings
    w = [0.0] * coder.num_features
    n_actions = len(ACTIONS)
    steps_per_ep = []

    for _ in range(episodes):
        s = env.reset()
        a = select_action(s, w, coder, epsilon, rng)
        steps = 0
        while steps < max_steps:
            s_next, r, done = env.step(s, ACTIONS[a])
            steps += 1
            tiles_sa = coder.active_tiles(s, a)
            if done:
                target = r
            else:
                q_next = [q_value(w, coder.active_tiles(s_next, ai)) for ai in range(n_actions)]
                max_q = max(q_next)
                best_count = sum(1 for q in q_next if q == max_q)
                exp_q = 0.0
                for q in q_next:
                    prob = epsilon / n_actions + ((1.0 - epsilon) / best_count if q == max_q else 0.0)
                    exp_q += prob * q
                target = r + gamma * exp_q

            delta = target - q_value(w, tiles_sa)
            step = alpha * delta
            for idx in tiles_sa:
                w[idx] += step

            if done:
                break
            s = s_next
            a = select_action(s, w, coder, epsilon, rng)
        steps_per_ep.append(steps)
    return steps_per_ep


def main() -> None:
    print("=== Day 31 Lab: Episodic Semi-Gradient Control & n-Step Sarsa (Mountain Car) ===\n")

    # 1. Single-run learning curve (optimistic zero init, epsilon = 0)
    curve_n1 = run_nstep_sarsa(n=1, alpha_per_tiling=0.5, episodes=100, epsilon=0.0, seed=42)
    curve_n8 = run_nstep_sarsa(n=8, alpha_per_tiling=0.3, episodes=100, epsilon=0.0, seed=42)
    print("1. Learning trajectory (steps per episode, w=0 optimistic init, eps=0):")
    print(f"   n=1 (alpha=0.5/8): Ep 1={curve_n1[0]:4d} | Ep 10={curve_n1[9]:3d} | Ep 50={curve_n1[49]:3d} | Ep 100={curve_n1[99]:3d}")
    print(f"   n=8 (alpha=0.3/8): Ep 1={curve_n8[0]:4d} | Ep 10={curve_n8[9]:3d} | Ep 50={curve_n8[49]:3d} | Ep 100={curve_n8[99]:3d}\n")

    # 2. Multi-run comparison of n = 1, 4, 8, 16 over first 50 episodes (Fig. 10.4 & Ex. 10.3)
    print("2. Early performance (mean steps over first 50 episodes across 8 seeds):")
    configs = [
        (1, 0.5),
        (4, 0.5),
        (8, 0.3),
        (16, 0.2),
    ]
    for n_val, a_mult in configs:
        run_means = [
            statistics.mean(run_nstep_sarsa(n=n_val, alpha_per_tiling=a_mult, episodes=50, epsilon=0.0, seed=s))
            for s in range(8)
        ]
        mean_steps = statistics.mean(run_means)
        se = statistics.stdev(run_means) / math.sqrt(len(run_means))
        print(f"   n={n_val:2d} (alpha={a_mult:.1f}/8) -> mean = {mean_steps:6.1f} steps  (SE = {se:4.1f})")

    # 3. Exercise 10.2: Semi-gradient 1-step Expected Sarsa
    exp_means = [
        statistics.mean(run_expected_sarsa(alpha_per_tiling=0.5, episodes=50, epsilon=0.05, seed=s))
        for s in range(8)
    ]
    print(
        f"\n3. Exercise 10.2 — Semi-gradient 1-step Expected Sarsa (eps=0.05, alpha=0.5/8):"
        f"\n   mean over first 50 episodes = {statistics.mean(exp_means):.1f} steps "
        f"(SE = {statistics.stdev(exp_means) / math.sqrt(len(exp_means)):.1f})"
    )


if __name__ == "__main__":
    main()
