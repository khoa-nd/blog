#!/usr/bin/env python3
"""
Day 24 Hands-On Lab: Prioritized Sweeping, Expected vs. Sample Updates & Trajectory Sampling
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 8 (§8.4–8.7)

Run:
    python3 day-24-ch08-prioritized-sweeping-rtdp.py

Demonstrates:
1. Prioritized Sweeping vs. Uniform Dyna-Q on a deterministic maze (Example 8.4).
2. Expected vs. Sample update RMS error scaling across branching factors b (Figure 8.7).
3. On-policy Trajectory Sampling vs. Uniform Exhaustive Sweeps (Figure 8.8 / Exercise 8.8).
"""

from collections import defaultdict
import heapq
import math
import random


# ---------------------------------------------------------------------------
# 1. Prioritized Sweeping vs. Dyna-Q on the Classic 6x9 Dyna Maze
# ---------------------------------------------------------------------------
ROWS, COLS = 6, 9
START = (2, 0)
GOAL = (0, 8)
WALLS = {(1, 2), (2, 2), (3, 2), (4, 5), (0, 7), (1, 7), (2, 7)}
ACTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # up, down, left, right


def maze_step(state, action):
    r, c = state
    dr, dc = ACTIONS[action]
    nr, nc = r + dr, c + dc
    if not (0 <= nr < ROWS and 0 <= nc < COLS) or (nr, nc) in WALLS:
        nr, nc = r, c
    next_state = (nr, nc)
    reward = 1.0 if next_state == GOAL else 0.0
    return next_state, reward


def eps_greedy(Q, state, eps, rng):
    if rng.random() < eps:
        return rng.randrange(4)
    vals = Q[state]
    best = max(vals)
    ties = [a for a, v in enumerate(vals) if v == best]
    return rng.choice(ties)


def run_dyna_q(episodes=25, n_plan=5, alpha=0.5, gamma=0.95, eps=0.1, seed=42):
    rng = random.Random(seed)
    Q = defaultdict(lambda: [0.0] * 4)
    model = {}
    seen = []
    seen_set = set()
    total_backups = 0
    steps_per_ep = []

    for _ in range(episodes):
        s = START
        steps = 0
        while s != GOAL and steps < 500:
            a = eps_greedy(Q, s, eps, rng)
            s_next, r = maze_step(s, a)
            Q[s][a] += alpha * (r + gamma * max(Q[s_next]) - Q[s][a])
            total_backups += 1
            if (s, a) not in seen_set:
                seen_set.add((s, a))
                seen.append((s, a))
            model[(s, a)] = (r, s_next)

            for _ in range(n_plan):
                ms, ma = rng.choice(seen)
                mr, ms_next = model[(ms, ma)]
                Q[ms][ma] += alpha * (mr + gamma * max(Q[ms_next]) - Q[ms][ma])
                total_backups += 1
            s = s_next
            steps += 1
        steps_per_ep.append(steps)
    return steps_per_ep, total_backups


def run_prioritized_sweeping(
    episodes=25, n_plan=5, alpha=0.5, gamma=0.95, eps=0.1, theta=1e-4, seed=42
):
    rng = random.Random(seed)
    Q = defaultdict(lambda: [0.0] * 4)
    model = {}
    preds = defaultdict(set)
    pqueue = []  # min-heap of (-priority, tie_breaker, state, action)
    in_queue = {}
    counter = 0
    total_backups = 0
    steps_per_ep = []

    def push_pair(s, a, p):
        nonlocal counter
        if p > theta and p > in_queue.get((s, a), -1.0):
            in_queue[(s, a)] = p
            counter += 1
            heapq.heappush(pqueue, (-p, counter, s, a))

    for _ in range(episodes):
        s = START
        steps = 0
        while s != GOAL and steps < 500:
            a = eps_greedy(Q, s, eps, rng)
            s_next, r = maze_step(s, a)
            model[(s, a)] = (r, s_next)
            preds[s_next].add((s, a))

            p = abs(r + gamma * max(Q[s_next]) - Q[s][a])
            push_pair(s, a, p)

            done = 0
            while pqueue and done < n_plan:
                neg_p, _, cur_s, cur_a = heapq.heappop(pqueue)
                if in_queue.get((cur_s, cur_a)) != -neg_p:
                    continue  # stale queue entry
                del in_queue[(cur_s, cur_a)]

                mr, ms_next = model[(cur_s, cur_a)]
                Q[cur_s][cur_a] += alpha * (
                    mr + gamma * max(Q[ms_next]) - Q[cur_s][cur_a]
                )
                total_backups += 1
                done += 1

                for ps, pa in preds[cur_s]:
                    pr, _ = model[(ps, pa)]
                    pp = abs(pr + gamma * max(Q[cur_s]) - Q[ps][pa])
                    push_pair(ps, pa, pp)

            s = s_next
            steps += 1
        steps_per_ep.append(steps)
    return steps_per_ep, total_backups


# ---------------------------------------------------------------------------
# 2. Expected vs. Sample Updates Analytic Comparison (Figure 8.7)
# ---------------------------------------------------------------------------
def demo_expected_vs_sample():
    print("\n=== 2. Expected vs. Sample Update RMS Error (Figure 8.7) ===")
    print("At 10% of the compute required for ONE expected update (t = 0.1 * b):")
    print(f"{'Branching b':>12} | {'Sample evals t':>14} | {'Expected Err':>12} | {'Sample RMS':>10}")
    print("-" * 58)
    for b in (10, 100, 1000, 10000):
        t = max(1, b // 10)
        sample_rms = math.sqrt((b - 1) / (b * t))
        print(f"{b:>12,d} | {t:>14,d} | {'1.000':>12} | {sample_rms:>10.4f}")


# ---------------------------------------------------------------------------
# 3. Trajectory Sampling vs. Uniform Sweeps (Figure 8.8 / Exercise 8.8)
# ---------------------------------------------------------------------------
def build_random_mdp(n_states=200, b=1, term_prob=0.1, seed=7):
    rng = random.Random(seed)
    transitions = {}
    rewards = {}
    for s in range(n_states):
        for a in range(2):
            nexts = [rng.randrange(n_states) for _ in range(b)]
            rews = [rng.gauss(0.0, 1.0) for _ in range(b)]
            transitions[(s, a)] = nexts
            rewards[(s, a)] = rews
    return transitions, rewards, term_prob


def evaluate_greedy_start(Q, transitions, rewards, term_prob, n_states, iters=60):
    """Exact policy evaluation of start state s=0 under greedy policy wrt Q."""
    V = [0.0] * n_states
    for _ in range(iters):
        new_V = [0.0] * n_states
        for s in range(n_states):
            a = 0 if Q[s][0] >= Q[s][1] else 1
            nexts = transitions[(s, a)]
            rews = rewards[(s, a)]
            b = len(nexts)
            val = 0.0
            for ns, r in zip(nexts, rews):
                val += (1.0 - term_prob) * (r + V[ns]) / b
            new_V[s] = val
        V = new_V
    return V[0]


def run_trajectory_vs_uniform(n_states=200, b=1, max_updates=1200, seed=7):
    transitions, rewards, term_prob = build_random_mdp(n_states, b, 0.1, seed)
    checkpoints = [200, 500, 900, max_updates]

    def expected_backup(Q, s, a):
        nexts = transitions[(s, a)]
        rews = rewards[(s, a)]
        val = 0.0
        for ns, r in zip(nexts, rews):
            val += (1.0 - term_prob) * (r + max(Q[ns])) / len(nexts)
        Q[s][a] = val

    # Uniform sweeps
    Q_uni = [[0.0, 0.0] for _ in range(n_states)]
    uni_scores = {}
    for u in range(1, max_updates + 1):
        idx = (u - 1) % (n_states * 2)
        expected_backup(Q_uni, idx // 2, idx % 2)
        if u in checkpoints:
            uni_scores[u] = evaluate_greedy_start(Q_uni, transitions, rewards, term_prob, n_states)

    # On-policy trajectory sampling (eps=0.1)
    rng = random.Random(seed + 101)
    Q_on = [[0.0, 0.0] for _ in range(n_states)]
    on_scores = {}
    s = 0
    for u in range(1, max_updates + 1):
        if rng.random() < 0.1:
            a = rng.randrange(2)
        else:
            a = 0 if Q_on[s][0] >= Q_on[s][1] else 1
        expected_backup(Q_on, s, a)
        if u in checkpoints:
            on_scores[u] = evaluate_greedy_start(Q_on, transitions, rewards, term_prob, n_states)
        if rng.random() < term_prob:
            s = 0
        else:
            s = rng.choice(transitions[(s, a)])

    print(f"\n=== 3. Trajectory Sampling vs. Uniform Sweeps (|S|={n_states}, b={b}) ===")
    print(f"{'Expected Updates':>16} | {'Uniform v_pi(s0)':>16} | {'On-Policy v_pi(s0)':>18}")
    print("-" * 58)
    for u in checkpoints:
        print(f"{u:>16,d} | {uni_scores[u]:>16.3f} | {on_scores[u]:>18.3f}")


def main():
    print("=== 1. Prioritized Sweeping vs. Dyna-Q on 6x9 Maze (n=5, 10-seed avg) ===")
    dq_ep, dq_bk, ps_ep, ps_bk = [], [], [], []
    for seed in range(10):
        s_dq, b_dq = run_dyna_q(episodes=20, n_plan=5, seed=seed)
        s_ps, b_ps = run_prioritized_sweeping(episodes=20, n_plan=5, seed=seed)
        dq_ep.append(sum(s_dq[1:6]) / 5)
        dq_bk.append(b_dq)
        ps_ep.append(sum(s_ps[1:6]) / 5)
        ps_bk.append(b_ps)
    print(f"Dyna-Q              | Ep 2-6 avg steps: {sum(dq_ep)/len(dq_ep):5.1f} | Avg total backups: {sum(dq_bk)/len(dq_bk):7.1f}")
    print(f"Prioritized Sweeping| Ep 2-6 avg steps: {sum(ps_ep)/len(ps_ep):5.1f} | Avg total backups: {sum(ps_bk)/len(ps_bk):7.1f}")

    demo_expected_vs_sample()
    run_trajectory_vs_uniform(n_states=200, b=1, max_updates=1200, seed=7)


if __name__ == "__main__":
    main()
