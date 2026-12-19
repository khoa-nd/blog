#!/usr/bin/env python3
"""
Day 23 Lab — Models, Dyna-Q & Handling Changing Environments
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 8 (§8.1–8.3)

Experiments included:
  1. Example 8.1: Dyna Maze (n = 0, 5, 50 planning steps per real step)
  2. Example 8.2: Blocking Maze (Dyna-Q vs. Dyna-Q+ when an old path closes)
  3. Example 8.3 & Exercise 8.4: Shortcut Maze (Dyna-Q vs. Dyna-Q+ planning bonus
     vs. action-selection-only exploration bonus when a better path opens)

Run:
  python3 day-23-ch08-models-dyna-changing-world.py
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

State = Tuple[int, int]
ACTIONS: List[Tuple[int, int]] = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # U, D, L, R
ACTION_ARROWS = ["↑", "↓", "←", "→"]


@dataclass
class GridMaze:
    rows: int
    cols: int
    start: State
    goal: State
    obstacles: Set[State]

    def step(self, state: State, action: int) -> Tuple[State, float, bool]:
        dr, dc = ACTIONS[action]
        nr = max(0, min(self.rows - 1, state[0] + dr))
        nc = max(0, min(self.cols - 1, state[1] + dc))
        nxt = (nr, nc)
        if nxt in self.obstacles:
            nxt = state
        if nxt == self.goal:
            return nxt, 1.0, True
        return nxt, 0.0, False


def make_dyna_maze() -> GridMaze:
    """Example 8.1: 6x9 maze with 7 obstacle cells (47 non-obstacle states)."""
    obstacles = {
        (1, 2), (2, 2), (3, 2),
        (4, 5),
        (0, 7), (1, 7), (2, 7),
    }
    return GridMaze(rows=6, cols=9, start=(2, 0), goal=(0, 8), obstacles=obstacles)


def make_blocking_maze(after_change: bool = False) -> GridMaze:
    """Example 8.2: gap starts on right (col 8), then shifts to left (col 0)."""
    obs = {(3, c) for c in (range(1, 9) if after_change else range(0, 8))}
    return GridMaze(rows=6, cols=9, start=(5, 3), goal=(0, 8), obstacles=obs)


def make_shortcut_maze(after_change: bool = False) -> GridMaze:
    """Example 8.3: gap starts on left (col 0), then right shortcut (col 8) also opens."""
    obs = {(3, c) for c in (range(1, 8) if after_change else range(1, 9))}
    return GridMaze(rows=6, cols=9, start=(5, 3), goal=(0, 8), obstacles=obs)


def argmax_random_tie(values: List[float], rng: random.Random) -> int:
    best = max(values)
    candidates = [i for i, v in enumerate(values) if v == best]
    return rng.choice(candidates)


class DynaQAgent:
    """
    Tabular Dyna-Q / Dyna-Q+ agent.
    Modes:
      - 'dyna_q':      Standard Tabular Dyna-Q (kappa = 0)
      - 'dyna_q_plus': Dyna-Q+ (r + kappa * sqrt(tau) inside planning backups +
                       untried actions initialized as self-loops with r=0, per Footnote 1)
      - 'action_only': Exercise 8.4 variant (kappa * sqrt(tau) added only in action selection)
    """

    def __init__(
        self,
        n_planning: int = 5,
        alpha: float = 0.1,
        gamma: float = 0.95,
        epsilon: float = 0.1,
        kappa: float = 0.0,
        mode: str = "dyna_q",
        seed: int = 0,
    ) -> None:
        self.n_planning = n_planning
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.kappa = kappa
        self.mode = mode
        self.rng = random.Random(seed)

        self.q: Dict[State, List[float]] = {}
        self.model: Dict[Tuple[State, int], Tuple[float, State, bool]] = {}
        self.visited_states: List[State] = []
        self.visited_set: Set[State] = set()
        self.taken_actions: Dict[State, List[int]] = {}
        self.last_tried: Dict[Tuple[State, int], int] = {}
        self.t = 0

    def _ensure_state(self, s: State) -> List[float]:
        if s not in self.q:
            self.q[s] = [0.0, 0.0, 0.0, 0.0]
        return self.q[s]

    def select_action(self, s: State) -> int:
        q_s = self._ensure_state(s)
        if self.rng.random() < self.epsilon:
            return self.rng.randrange(4)
        if self.mode == "action_only" and self.kappa > 0.0:
            scored = [
                q_s[a] + self.kappa * math.sqrt(max(0, self.t - self.last_tried.get((s, a), 0)))
                for a in range(4)
            ]
            return argmax_random_tie(scored, self.rng)
        return argmax_random_tie(q_s, self.rng)

    def _q_update(self, s: State, a: int, r: float, s_next: State, done: bool) -> None:
        q_s = self._ensure_state(s)
        target = r if done else r + self.gamma * max(self._ensure_state(s_next))
        q_s[a] += self.alpha * (target - q_s[a])

    def learn_and_plan(self, s: State, a: int, r: float, s_next: State, done: bool) -> None:
        self.t += 1
        # (d) Direct RL update from real experience
        self._q_update(s, a, r, s_next, done)

        # (e) Model learning (deterministic tabular model)
        if s not in self.visited_set:
            self.visited_set.add(s)
            self.visited_states.append(s)
            self.taken_actions[s] = []
            # Footnote 1: Dyna-Q+ initializes untried actions from visited states as self-loops
            if self.mode == "dyna_q_plus":
                for act in range(4):
                    if (s, act) not in self.model:
                        self.model[(s, act)] = (0.0, s, False)
                        self.last_tried[(s, act)] = 0

        if a not in self.taken_actions[s]:
            self.taken_actions[s].append(a)
        self.model[(s, a)] = (r, s_next, done)
        self.last_tried[(s, a)] = self.t

        # (f) Planning: n simulated Q-updates
        for _ in range(self.n_planning):
            sim_s = self.rng.choice(self.visited_states)
            if self.mode == "dyna_q_plus":
                sim_a = self.rng.randrange(4)
            else:
                sim_a = self.rng.choice(self.taken_actions[sim_s])
            sim_r, sim_next, sim_done = self.model[(sim_s, sim_a)]
            if self.mode == "dyna_q_plus" and self.kappa > 0.0:
                tau = self.t - self.last_tried.get((sim_s, sim_a), 0)
                sim_r = sim_r + self.kappa * math.sqrt(max(0, tau))
            self._q_update(sim_s, sim_a, sim_r, sim_next, sim_done)


def run_dyna_maze_experiment(runs: int = 15, episodes: int = 30) -> None:
    print("=== Experiment 1: Example 8.1 Dyna Maze (6x9, 47 states, optimal = 14 steps) ===")
    maze = make_dyna_maze()
    for n in (0, 5, 50):
        ep_totals = [0.0] * episodes
        for run in range(runs):
            agent = DynaQAgent(n_planning=n, alpha=0.1, gamma=0.95, epsilon=0.1, seed=100 + run)
            for ep in range(episodes):
                s = maze.start
                steps = 0
                while True:
                    a = agent.select_action(s)
                    s_next, r, done = maze.step(s, a)
                    agent.learn_and_plan(s, a, r, s_next, done)
                    steps += 1
                    if done or steps >= 5000:
                        break
                    s = s_next
                ep_totals[ep] += steps / runs
        print(
            f"  n = {n:2d} | Ep 1: {ep_totals[0]:6.1f} | Ep 2: {ep_totals[1]:5.1f} | "
            f"Ep 3: {ep_totals[2]:5.1f} | Ep 5: {ep_totals[4]:5.1f} | Ep 25: {ep_totals[24]:4.1f}"
        )


def run_changing_maze_experiment(
    title: str,
    make_env,
    change_step: int,
    total_steps: int,
    kappa: float,
    runs: int = 10,
) -> None:
    print(f"\n=== {title} (env changes at t={change_step}, total={total_steps}) ===")
    configs = [
        ("Dyna-Q (baseline)", "dyna_q", 0.0),
        ("Dyna-Q+ (planning bonus)", "dyna_q_plus", kappa),
        ("Action-only bonus (Ex 8.4)", "action_only", kappa),
    ]
    for label, mode, k in configs:
        cum_before = 0.0
        cum_final = 0.0
        for run in range(runs):
            agent = DynaQAgent(
                n_planning=50, alpha=1.0, gamma=0.95, epsilon=0.1, kappa=k, mode=mode, seed=200 + run
            )
            env = make_env(False)
            s = env.start
            total_r = 0.0
            for t in range(1, total_steps + 1):
                if t == change_step:
                    env = make_env(True)
                a = agent.select_action(s)
                s_next, r, done = env.step(s, a)
                agent.learn_and_plan(s, a, r, s_next, done)
                total_r += r
                s = env.start if done else s_next
                if t == change_step:
                    cum_before += total_r / runs
            cum_final += total_r / runs
        gain_after = cum_final - cum_before
        print(
            f"  {label:28s} | CumR@{change_step}: {cum_before:6.1f} | "
            f"Post-change gain: +{gain_after:5.1f} | Final CumR: {cum_final:6.1f}"
        )


if __name__ == "__main__":
    run_dyna_maze_experiment(runs=15, episodes=30)
    run_changing_maze_experiment(
        "Experiment 2: Example 8.2 Blocking Maze",
        make_blocking_maze,
        change_step=1000,
        total_steps=3000,
        kappa=1e-3,
        runs=10,
    )
    run_changing_maze_experiment(
        "Experiment 3: Example 8.3 & Exercise 8.4 Shortcut Maze",
        make_shortcut_maze,
        change_step=3000,
        total_steps=6000,
        kappa=1e-3,
        runs=10,
    )
