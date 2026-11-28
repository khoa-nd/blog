#!/usr/bin/env python3
"""
Day 02 Lab — Sutton & Barto §1.5: Tabular TD Tic-Tac-Toe Value Learning
======================================================================
Implements the self-learning Tic-Tac-Toe agent from Section 1.5 (pp. 8–13):
  - State values V(s) initialized to 1.0 (X win), 0.0 (O win / draw), 0.5 (other)
  - Epsilon-greedy move selection (mostly greedy, occasional exploratory moves)
  - Temporal-difference backup ONLY after greedy moves:
        V(S_t) <- V(S_t) + alpha * [V(S_{t+1}) - V(S_t)]
  - Evaluates win rate against an imperfect opponent and compares greedy vs.
    exploratory backup behavior (Exercise 1.4).

Run:
    python3 day-02-ch01-tic-tac-toe-and-history.py
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional, Tuple

Board = Tuple[str, ...]  # 9-tuple of " ", "X", "O"
WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6),
)


def winner(board: Board) -> Optional[str]:
    for a, b, c in WIN_LINES:
        if board[a] != " " and board[a] == board[b] == board[c]:
            return board[a]
    if " " not in board:
        return "DRAW"
    return None


def legal_moves(board: Board) -> List[int]:
    return [i for i, cell in enumerate(board) if cell == " "]


def apply_move(board: Board, idx: int, mark: str) -> Board:
    lst = list(board)
    lst[idx] = mark
    return tuple(lst)


class TDTicTacToeAgent:
    """Tabular temporal-difference Tic-Tac-Toe learner (playing as X)."""

    def __init__(
        self,
        alpha: float = 0.1,
        epsilon: float = 0.1,
        learn_on_explore: bool = False,
        seed: int = 42,
    ) -> None:
        self.alpha = alpha
        self.epsilon = epsilon
        self.learn_on_explore = learn_on_explore
        self.rng = random.Random(seed)
        self.values: Dict[Board, float] = {}

    def value(self, board: Board) -> float:
        if board not in self.values:
            w = winner(board)
            if w == "X":
                self.values[board] = 1.0
            elif w in ("O", "DRAW"):
                self.values[board] = 0.0
            else:
                self.values[board] = 0.5
        return self.values[board]

    def choose_move(self, board: Board, explore: bool = True) -> Tuple[int, bool]:
        moves = legal_moves(board)
        if explore and self.rng.random() < self.epsilon:
            return self.rng.choice(moves), True  # exploratory move

        best_val = -1.0
        best_moves: List[int] = []
        for m in moves:
            v = self.value(apply_move(board, m, "X"))
            if v > best_val + 1e-12:
                best_val = v
                best_moves = [m]
            elif abs(v - best_val) <= 1e-12:
                best_moves.append(m)
        return self.rng.choice(best_moves), False

    def backup(self, prev_state: Board, next_state: Board, was_exploratory: bool) -> None:
        if was_exploratory and not self.learn_on_explore:
            return  # Fig. 1.1: exploratory moves do not update earlier state values
        v_prev = self.value(prev_state)
        v_next = self.value(next_state)
        self.values[prev_state] = v_prev + self.alpha * (v_next - v_prev)


def imperfect_opponent(board: Board, rng: random.Random, blunder_prob: float = 0.35) -> int:
    """Opponent plays O: takes immediate winning/blocking moves unless it blunders."""
    moves = legal_moves(board)
    if rng.random() > blunder_prob:
        for mark in ("O", "X"):
            for m in moves:
                if winner(apply_move(board, m, mark)) == mark:
                    return m
    return rng.choice(moves)


def play_episode(
    agent: TDTicTacToeAgent,
    opp_rng: random.Random,
    train: bool = True,
) -> str:
    board: Board = (" ",) * 9
    prev_after_x: Optional[Board] = None

    while True:
        # Agent (X) turn
        move, explored = agent.choose_move(board, explore=train)
        after_x = apply_move(board, move, "X")
        if train and prev_after_x is not None:
            agent.backup(prev_after_x, after_x, explored)

        w = winner(after_x)
        if w is not None:
            # Terminal value is exact (1.0 for X, 0.0 for O/DRAW); ensure X's last state learns
            if train and prev_after_x is not None and w == "X":
                agent.backup(prev_after_x, after_x, explored)
            return w

        prev_after_x = after_x

        # Opponent (O) turn
        opp_move = imperfect_opponent(after_x, opp_rng)
        board = apply_move(after_x, opp_move, "O")
        w = winner(board)
        if w is not None:
            if train and prev_after_x is not None:
                agent.backup(prev_after_x, board, False)
            return w


def evaluate(agent: TDTicTacToeAgent, games: int = 1000, seed: int = 99) -> Tuple[float, float, float]:
    opp_rng = random.Random(seed)
    wins = draws = losses = 0
    for _ in range(games):
        res = play_episode(agent, opp_rng, train=False)
        if res == "X":
            wins += 1
        elif res == "DRAW":
            draws += 1
        else:
            losses += 1
    return wins / games, draws / games, losses / games


def main() -> None:
    agent = TDTicTacToeAgent(alpha=0.15, epsilon=0.10, learn_on_explore=False, seed=7)
    opp_rng = random.Random(123)

    w0, d0, l0 = evaluate(agent)
    print(f"Untrained baseline (1,000 games): Win={w0:.1%}  Draw={d0:.1%}  Loss={l0:.1%}")

    for epoch in (500, 2000, 5000, 10000):
        step_games = 500 if epoch == 500 else (1500 if epoch == 2000 else (3000 if epoch == 5000 else 5000))
        for _ in range(step_games):
            play_episode(agent, opp_rng, train=True)
        w, d, l = evaluate(agent)
        print(f"After {epoch:5d} training games:      Win={w:.1%}  Draw={d:.1%}  Loss={l:.1%}  (|V|={len(agent.values)})")


if __name__ == "__main__":
    main()
