"""Day 25 Lab: Decision-Time Planning — Flat Rollouts vs. UCB-MCTS (§8.10–8.11).

Compares three decision-time action selectors on a stochastic depth-4 tactical
decision tree (branching factor 3, 81 terminal leaves) where a high-reward
winning corridor is surrounded by tempting mediocre traps:

  1. Random Policy          — uniform baseline (no lookahead)
  2. Flat Rollout (§8.10)   — equal Monte Carlo rollouts per root action
  3. UCB-MCTS (§8.11)       — Select (UCB1) -> Expand -> Simulate -> Backup

Pure Python standard library (zero external dependencies). Run directly:
    python3 day-25-ch08-decision-time-planning-mcts-summary.py
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


class TacticalTreeEnv:
    """Depth-4 branching-3 sequential decision problem with Bernoulli rewards.

    Each state is represented as a tuple of actions taken so far (length 0..4).
    One hidden optimal path yields win probability 0.92; a deceptive decoy
    branch has moderate average leaves (0.48) so shallow/uniform rollouts can
    be fooled, while MCTS concentrates simulations down the winning corridor.
    """

    def __init__(self, depth: int = 4, branching: int = 3, seed: int = 42) -> None:
        self.depth = depth
        self.branching = branching
        rng = random.Random(seed)
        self.leaf_probs: dict[tuple[int, ...], float] = {}

        # Generate baseline leaf win probabilities in [0.08, 0.35]
        def populate(prefix: tuple[int, ...]) -> None:
            if len(prefix) == depth:
                # Decoy branch (action 0) has slightly higher random-rollout mean
                if prefix[0] == 0:
                    self.leaf_probs[prefix] = rng.uniform(0.38, 0.56)
                else:
                    self.leaf_probs[prefix] = rng.uniform(0.08, 0.30)
                return
            for a in range(branching):
                populate(prefix + (a,))

        populate(())
        # Plant a narrow high-reward winning corridor under action 2 -> 1 -> 2 -> 0
        self.optimal_path = (2, 1, 2, 0)
        self.leaf_probs[self.optimal_path] = 0.95
        # Neighboring siblings near the optimal end get moderate partial credit
        self.leaf_probs[(2, 1, 2, 1)] = 0.72
        self.leaf_probs[(2, 1, 2, 2)] = 0.68

    def is_terminal(self, state: tuple[int, ...]) -> bool:
        return len(state) >= self.depth

    def actions(self, state: tuple[int, ...]) -> list[int]:
        return [] if self.is_terminal(state) else list(range(self.branching))

    def step(self, state: tuple[int, ...], action: int, rng: random.Random) -> tuple[tuple[int, ...], float, bool]:
        nxt = state + (action,)
        if self.is_terminal(nxt):
            win = 1.0 if rng.random() < self.leaf_probs[nxt] else 0.0
            return nxt, win, True
        return nxt, 0.0, False

    def true_optimal_value(self, state: tuple[int, ...]) -> float:
        if self.is_terminal(state):
            return self.leaf_probs[state]
        return max(self.true_optimal_value(state + (a,)) for a in range(self.branching))


def random_rollout(env: TacticalTreeEnv, state: tuple[int, ...], rng: random.Random) -> float:
    """Simulate to termination using a uniform random rollout policy."""
    cur = state
    while not env.is_terminal(cur):
        a = rng.randrange(env.branching)
        cur, reward, done = env.step(cur, a, rng)
        if done:
            return reward
    return 1.0 if rng.random() < env.leaf_probs[cur] else 0.0


def flat_rollout_action(
    env: TacticalTreeEnv, state: tuple[int, ...], budget: int, rng: random.Random
) -> int:
    """Section 8.10 Rollout Algorithm: equal MC rollouts for each candidate action."""
    acts = env.actions(state)
    totals = {a: 0.0 for a in acts}
    counts = {a: 0 for a in acts}
    for i in range(budget):
        a = acts[i % len(acts)]
        nxt, r, done = env.step(state, a, rng)
        ret = r if done else random_rollout(env, nxt, rng)
        totals[a] += ret
        counts[a] += 1
    return max(acts, key=lambda a: totals[a] / max(1, counts[a]))


@dataclass
class MCTSNode:
    state: tuple[int, ...]
    parent: MCTSNode | None = None
    visits: int = 0
    total_return: float = 0.0
    children: dict[int, MCTSNode] = field(default_factory=dict)

    @property
    def q_value(self) -> float:
        return self.total_return / self.visits if self.visits > 0 else 0.0

    def ucb_score(self, child: MCTSNode, c: float) -> float:
        if child.visits == 0:
            return float("inf")
        return child.q_value + c * math.sqrt(math.log(self.visits) / child.visits)


def mcts_action(
    env: TacticalTreeEnv,
    root_state: tuple[int, ...],
    budget: int,
    rng: random.Random,
    c: float = 1.4,
) -> tuple[int, dict[int, tuple[int, float]]]:
    """Section 8.11 Monte Carlo Tree Search: Select -> Expand -> Simulate -> Backup."""
    root = MCTSNode(root_state)

    for _ in range(budget):
        node = root
        # 1. SELECTION: descend tree via UCB1 until a non-expanded or terminal node
        while not env.is_terminal(node.state) and len(node.children) == env.branching:
            best_a = max(node.children, key=lambda a: node.ucb_score(node.children[a], c))
            node = node.children[best_a]

        # 2. EXPANSION: add one unexplored child node if non-terminal
        if not env.is_terminal(node.state):
            unexplored = [a for a in env.actions(node.state) if a not in node.children]
            a = rng.choice(unexplored)
            child = MCTSNode(state=node.state + (a,), parent=node)
            node.children[a] = child
            node = child

        # 3. SIMULATION: complete episode using the rollout policy (no nodes saved)
        reward = random_rollout(env, node.state, rng)

        # 4. BACKUP: propagate simulated return back up traversed tree nodes only
        cur: MCTSNode | None = node
        while cur is not None:
            cur.visits += 1
            cur.total_return += reward
            cur = cur.parent

    # Select root action with highest visit count (robust against noisy outliers)
    stats = {a: (ch.visits, ch.q_value) for a, ch in root.children.items()}
    best_action = max(root.children, key=lambda a: (root.children[a].visits, root.children[a].q_value))
    return best_action, stats


def evaluate_planners(trials: int = 120) -> None:
    env = TacticalTreeEnv(depth=4, branching=3, seed=42)
    rng = random.Random(2026)

    print("Day 25 Lab: Decision-Time Planning — Flat Rollouts vs. UCB-MCTS")
    print("=" * 68)
    print(f"Environment: Depth-{env.depth}, Branching-{env.branching} Tactical Tree ({env.branching**env.depth} leaves)")
    print(f"Optimal path: {env.optimal_path} (true win prob = {env.leaf_probs[env.optimal_path]:.2f})")
    print(f"Decoy branch 0 avg leaf prob ~ 0.47 | Branch 2 avg leaf prob ~ 0.21 (except winning corridor!)\n")

    # Random baseline
    rand_wins = sum(random_rollout(env, (), rng) for _ in range(trials)) / trials
    print(f"Baseline Uniform Random Policy win rate: {rand_wins:.3f}\n")

    print(f"{'Sims/Move':>10} | {'Flat Rollout Win':>16} | {'UCB-MCTS Win':>14} | {'MCTS Opt-Root %':>15}")
    print("-" * 68)
    for budget in (18, 60, 150, 300):
        flat_wins = 0.0
        mcts_wins = 0.0
        mcts_opt_root = 0

        for _ in range(trials):
            # Flat Rollout full episode
            s = ()
            while not env.is_terminal(s):
                a = flat_rollout_action(env, s, budget, rng)
                s, r, done = env.step(s, a, rng)
            flat_wins += r

            # UCB-MCTS full episode
            s = ()
            first_move = True
            while not env.is_terminal(s):
                a, _ = mcts_action(env, s, budget, rng, c=1.4)
                if first_move:
                    if a == env.optimal_path[0]:
                        mcts_opt_root += 1
                    first_move = False
                s, r, done = env.step(s, a, rng)
            mcts_wins += r

        print(
            f"{budget:>10} | {flat_wins / trials:>16.3f} | {mcts_wins / trials:>14.3f} | "
            f"{100.0 * mcts_opt_root / trials:>14.1f}%"
        )

    # Show single-decision visit allocation at root for B=240
    _, root_stats = mcts_action(env, (), 240, rng, c=1.4)
    print("\nSingle-Root Decision Snapshot (B=240 simulations):")
    for a in sorted(root_stats):
        v, q = root_stats[a]
        tag = " <-- hidden winning corridor!" if a == env.optimal_path[0] else (" (deceptive decoy)" if a == 0 else "")
        print(f"  Root Action {a}: visits = {v:3d} ({100*v/240:4.1f}%), Q_hat = {q:.3f}{tag}")


if __name__ == "__main__":
    evaluate_planners()
