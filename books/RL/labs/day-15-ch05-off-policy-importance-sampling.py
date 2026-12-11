#!/usr/bin/env python3
"""Day 15 Hands-On Lab: Off-Policy MC Prediction & Control via Importance Sampling
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Sections 5.5-5.7

Pure Python standard library (no external packages required).
Includes three self-contained experiments:
1. Example 5.4: Off-Policy Blackjack single-state evaluation (Ordinary vs. Weighted IS MSE)
2. Example 5.5: One-state Infinite Variance MDP (Ordinary IS instability vs. Weighted IS exactness)
3. Exercise 5.12: Off-Policy MC Control on a simplified Racetrack right turn
"""

from collections import defaultdict
import random


def argmax(values):
    """Return index of maximum element with consistent tie-breaking (first max)."""
    best_i = 0
    best_v = values[0]
    for i in range(1, len(values)):
        if values[i] > best_v:
            best_v = values[i]
            best_i = i
    return best_i


# ---------------------------------------------------------------------------
# 1. Example 5.4: Off-Policy Estimation of a Blackjack State Value
# ---------------------------------------------------------------------------
def draw_card(rng: random.Random) -> int:
    return min(rng.randint(1, 13), 10)


def blackjack_off_policy_episode(rng: random.Random):
    """Start in state (player_sum=13, usable_ace=True, dealer_showing=2).
    Behavior b: hit or stick with 0.5/0.5 probability.
    Target pi: stick only on 20 or 21.
    Returns (return_G, importance_ratio_rho).
    """
    player_sum = 13
    usable_ace = True
    dealer_showing = 2
    rho = 1.0

    # Player turn
    while True:
        action = rng.randint(0, 1)  # 0=stick, 1=hit
        target_action = 0 if player_sum >= 20 else 1
        if action != target_action:
            rho = 0.0
        else:
            rho *= 2.0  # pi(a|s)=1, b(a|s)=0.5

        if action == 0:
            break
        card = draw_card(rng)
        if card == 1 and player_sum + 11 <= 21:
            player_sum += 11
            usable_ace = True
        else:
            player_sum += card
        if player_sum > 21:
            if usable_ace:
                player_sum -= 10
                usable_ace = False
            else:
                return -1.0, rho

    # Dealer turn (hits until 17+)
    dealer_card2 = draw_card(rng)
    dealer_usable = (dealer_showing == 1) or (dealer_card2 == 1)
    dealer_sum = (11 if dealer_showing == 1 else dealer_showing) + (
        11 if dealer_card2 == 1 and dealer_showing != 1 else dealer_card2
    )
    while dealer_sum < 17:
        c = draw_card(rng)
        if c == 1 and dealer_sum + 11 <= 21:
            dealer_sum += 11
            dealer_usable = True
        else:
            dealer_sum += c
        if dealer_sum > 21 and dealer_usable:
            dealer_sum -= 10
            dealer_usable = False

    if dealer_sum > 21 or player_sum > dealer_sum:
        return 1.0, rho
    if player_sum < dealer_sum:
        return -1.0, rho
    return 0.0, rho


def run_example_5_4(runs: int = 50, episodes: int = 2000, seed: int = 42):
    rng = random.Random(seed)
    true_val = -0.27726
    checkpoints = [10, 100, 1000, episodes]
    ord_sq = {c: 0.0 for c in checkpoints}
    wgt_sq = {c: 0.0 for c in checkpoints}

    for _ in range(runs):
        sum_rho_g = 0.0
        sum_rho = 0.0
        for ep in range(1, episodes + 1):
            g, rho = blackjack_off_policy_episode(rng)
            sum_rho_g += rho * g
            sum_rho += rho
            if ep in ord_sq:
                v_ord = sum_rho_g / ep
                v_wgt = (sum_rho_g / sum_rho) if sum_rho > 0 else 0.0
                ord_sq[ep] += (v_ord - true_val) ** 2
                wgt_sq[ep] += (v_wgt - true_val) ** 2

    print("=== Example 5.4: Blackjack Off-Policy MSE (True v_pi = -0.27726) ===")
    for c in checkpoints:
        print(
            f"  Episodes={c:5d} | Ordinary IS MSE = {ord_sq[c]/runs:.4f} | "
            f"Weighted IS MSE = {wgt_sq[c]/runs:.4f}"
        )


# ---------------------------------------------------------------------------
# 2. Example 5.5: Infinite Variance One-State Loop
# ---------------------------------------------------------------------------
def run_example_5_5(episodes: int = 100_000, seed: int = 7):
    rng = random.Random(seed)
    sum_rho_g = 0.0
    sum_rho = 0.0
    max_rho = 0.0

    for _ in range(episodes):
        rho = 1.0
        reward = 0.0
        while True:
            if rng.random() < 0.5:  # left under b
                rho *= 2.0          # pi(left|s)=1, b(left|s)=0.5
                if rng.random() < 0.1:
                    reward = 1.0
                    break
            else:                   # right under b -> inconsistent with pi
                rho = 0.0
                break
        sum_rho_g += rho * reward
        sum_rho += rho
        if rho > max_rho:
            max_rho = rho

    print("\n=== Example 5.5: Infinite Variance (True v_pi(s) = 1.0) ===")
    print(f"  After {episodes:,} episodes (max rho = {max_rho:,.1f}):")
    print(f"    Ordinary IS estimate = {sum_rho_g / episodes:.4f}")
    print(f"    Weighted IS estimate = {(sum_rho_g / sum_rho) if sum_rho > 0 else 0.0:.4f}")


# ---------------------------------------------------------------------------
# 3. Exercise 5.12: Racetrack Off-Policy MC Control (Compact Right Turn)
# ---------------------------------------------------------------------------
ACTIONS = [(dv_r, dv_c) for dv_r in (-1, 0, 1) for dv_c in (-1, 0, 1)]


def build_track():
    """Compact 14x12 right-turn racetrack: 'S'=start, 'F'=finish, '.'=track, '#'=wall."""
    grid = [
        "###........F",
        "##.........F",
        "#..........F",
        "#..........F",
        "#.....######",
        "#.....######",
        "#.....######",
        "#.....######",
        "##....######",
        "##....######",
        "##....######",
        "##....######",
        "##....######",
        "##SSSS######",
    ]
    starts = [(r, c) for r, row in enumerate(grid) for c, ch in enumerate(row) if ch == "S"]
    return grid, starts


def step_car(grid, starts, state, action_idx, rng: random.Random, slip_prob: float = 0.1):
    r, c, vr, vc = state
    H, W = len(grid), len(grid[0])
    if rng.random() < slip_prob:
        dvr, dvc = 0, 0
    else:
        dvr, dvc = ACTIONS[action_idx]

    nvr = min(4, max(0, vr + dvr))
    nvc = min(4, max(0, vc + dvc))
    if nvr == 0 and nvc == 0:
        nvr, nvc = vr, vc
        if nvr == 0 and nvc == 0:
            nvr = 1

    # Check intermediate cells along projected movement (up = -vr, right = +vc)
    steps = max(nvr, nvc)
    for k in range(1, steps + 1):
        cr = r - round(nvr * k / steps)
        cc = c + round(nvc * k / steps)
        if cr < 0 or cr >= H or cc < 0 or cc >= W or grid[cr][cc] == "#":
            sr, sc = rng.choice(starts)
            return (sr, sc, 0, 0), -1.0, False
        if grid[cr][cc] == "F":
            return (cr, cc, nvr, nvc), -1.0, True

    return (r - nvr, c + nvc, nvr, nvc), -1.0, False


def train_racetrack_off_policy(episodes: int = 8000, eps: float = 0.25, seed: int = 15):
    rng = random.Random(seed)
    grid, starts = build_track()
    n_act = len(ACTIONS)
    Q = defaultdict(lambda: [-25.0] * n_act)
    C = defaultdict(lambda: [0.0] * n_act)
    pi = {}

    for _ in range(episodes):
        sr, sc = rng.choice(starts)
        state = (sr, sc, 0, 0)
        episode = []
        for _step in range(120):
            greedy_a = pi.get(state, argmax(Q[state]))
            if rng.random() < eps:
                a = rng.randrange(n_act)
            else:
                a = greedy_a
            b_prob = (1.0 - eps + eps / n_act) if a == greedy_a else (eps / n_act)
            next_state, reward, done = step_car(grid, starts, state, a, rng, slip_prob=0.1)
            episode.append((state, a, reward, b_prob))
            state = next_state
            if done:
                break

        G, W = 0.0, 1.0
        for s, a, r, b_prob in reversed(episode):
            G += r
            C[s][a] += W
            Q[s][a] += (W / C[s][a]) * (G - Q[s][a])
            best_a = argmax(Q[s])
            pi[s] = best_a
            if a != best_a:
                break
            W /= b_prob

    # Noise-free greedy rollout from a starting cell
    state = (starts[1][0], starts[1][1], 0, 0)
    path = [(state[0], state[1])]
    for _ in range(40):
        a = pi.get(state, argmax(Q[state]))
        state, _, done = step_car(grid, starts, state, a, rng, slip_prob=0.0)
        path.append((state[0], state[1]))
        if done:
            break

    print(f"\n=== Exercise 5.12: Racetrack Off-Policy MC Control ({episodes} episodes) ===")
    print(f"  Noise-free optimal rollout length: {len(path) - 1} steps")
    canvas = [list(row) for row in grid]
    for idx, (r, c) in enumerate(path):
        if canvas[r][c] == ".":
            canvas[r][c] = "*" if idx < len(path) - 1 else "F"
    for row in canvas:
        print("  " + "".join(row))


if __name__ == "__main__":
    run_example_5_4()
    run_example_5_5()
    train_racetrack_off_policy()
