#!/usr/bin/env python3
"""
Day 13 Lab — Monte Carlo Prediction & Action-Value Estimation
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 5 (§5.1–5.2)

Experiments included:
  1. First-Visit vs. Every-Visit MC on a looping 3-state MRP (where revisits occur).
  2. Example 5.1 (Blackjack): First-Visit MC state-value prediction (reproducing Fig. 5.1)
     plus verification of Exercise 5.1 (value geometry) and Exercise 5.2 (no revisits).
  3. Example 5.2 (Soap Bubble): Single-point Monte Carlo random walk vs. DP grid relaxation.
  4. Section 5.2: First-Visit MC Action-Value Estimation Q(s, a) with Exploring Starts.

Run:
    python3 day-13-ch05-monte-carlo-prediction.py
"""

from collections import defaultdict
import math
import random


# =============================================================================
# 1. First-Visit vs. Every-Visit MC on a Looping MRP
# =============================================================================
def run_looping_mrp_demo(n_episodes: int = 20_000, gamma: float = 0.9, seed: int = 42) -> None:
    """Compare First-Visit and Every-Visit MC when episodes can revisit states."""
    rng = random.Random(seed)
    # States: 'A' -> ('B', r=0) w.p. 0.5, ('A', r=1) w.p. 0.5
    #         'B' -> ('A', r=2) w.p. 0.5, (Terminal, r=4) w.p. 0.5
    fv_sum, fv_cnt = defaultdict(float), defaultdict(int)
    ev_sum, ev_cnt = defaultdict(float), defaultdict(int)

    for _ in range(n_episodes):
        state = "A"
        ep = []
        while state != "T":
            if state == "A":
                if rng.random() < 0.5:
                    ep.append(("A", 0.0))
                    state = "B"
                else:
                    ep.append(("A", 1.0))
                    state = "A"
            else:
                if rng.random() < 0.5:
                    ep.append(("B", 2.0))
                    state = "A"
                else:
                    ep.append(("B", 4.0))
                    state = "T"

        G = 0.0
        first_idx = {}
        for idx, (s, _) in enumerate(ep):
            if s not in first_idx:
                first_idx[s] = idx

        for t in range(len(ep) - 1, -1, -1):
            s, r = ep[t]
            G = gamma * G + r
            ev_sum[s] += G
            ev_cnt[s] += 1
            if t == first_idx[s]:
                fv_sum[s] += G
                fv_cnt[s] += 1

    # Exact Bellman solution:
    # v(A) = 0.5*(0 + g*v(B)) + 0.5*(1 + g*v(A))
    # v(B) = 0.5*(2 + g*v(A)) + 0.5*4 = 3 + 0.5*g*v(A)
    # => (1 - 0.5g - 0.25g^2) v(A) = 0.5 + 1.5g
    v_a_exact = (0.5 + 1.5 * gamma) / (1.0 - 0.5 * gamma - 0.25 * gamma * gamma)
    v_b_exact = 3.0 + 0.5 * gamma * v_a_exact

    print("=== 1. Looping MRP: First-Visit vs. Every-Visit MC ===")
    print(f"Exact Bellman solution (gamma={gamma}): V(A)={v_a_exact:.3f}, V(B)={v_b_exact:.3f}")
    print(f"First-Visit MC ({n_episodes:,} eps):      V(A)={fv_sum['A']/fv_cnt['A']:.3f}, V(B)={fv_sum['B']/fv_cnt['B']:.3f}")
    print(f"Every-Visit MC ({n_episodes:,} eps):      V(A)={ev_sum['A']/ev_cnt['A']:.3f}, V(B)={ev_sum['B']/ev_cnt['B']:.3f}\n")


# =============================================================================
# 2. Example 5.1: Blackjack MC Prediction (Figure 5.1 & Exercises 5.1–5.2)
# =============================================================================
def draw_card(rng: random.Random) -> int:
    return min(rng.randint(1, 13), 10)


def play_blackjack_episode(rng: random.Random, stick_at: int = 20):
    player = [draw_card(rng), draw_card(rng)]
    dealer = [draw_card(rng), draw_card(rng)]

    p_sum = sum(player)
    usable = (1 in player) and (p_sum + 10 <= 21)
    if usable:
        p_sum += 10
    while p_sum < 12:
        c = draw_card(rng)
        p_sum += c
        if c == 1 and not usable and p_sum + 10 <= 21:
            p_sum += 10
            usable = True

    states = []
    while p_sum < stick_at:
        states.append((p_sum, dealer[0], usable))
        c = draw_card(rng)
        p_sum += c
        if c == 1 and not usable and p_sum + 10 <= 21:
            p_sum += 10
            usable = True
        if p_sum > 21 and usable:
            p_sum -= 10
            usable = False
        if p_sum > 21:
            return states, -1.0

    states.append((p_sum, dealer[0], usable))

    d_sum = sum(dealer)
    d_ace = (1 in dealer) and (d_sum + 10 <= 21)
    if d_ace:
        d_sum += 10
    while d_sum < 17:
        c = draw_card(rng)
        d_sum += c
        if c == 1 and not d_ace and d_sum + 10 <= 21:
            d_sum += 10
            d_ace = True
        if d_sum > 21 and d_ace:
            d_sum -= 10
            d_ace = False

    if d_sum > 21 or p_sum > d_sum:
        return states, 1.0
    if p_sum < d_sum:
        return states, -1.0
    return states, 0.0


def run_blackjack_prediction(n_episodes: int = 100_000, seed: int = 7) -> None:
    rng = random.Random(seed)
    V = defaultdict(float)
    N = defaultdict(int)
    revisits = 0

    for _ in range(n_episodes):
        ep, G = play_blackjack_episode(rng, stick_at=20)
        if len(ep) != len(set(ep)):
            revisits += 1
        seen = set()
        for s in ep:
            if s not in seen:
                seen.add(s)
                N[s] += 1
                V[s] += (G - V[s]) / N[s]

    print(f"=== 2. Example 5.1: Blackjack First-Visit MC ({n_episodes:,} episodes, stick >= 20) ===")
    print(f"Exercise 5.2 check — episodes with ANY revisited state: {revisits} (always 0!)")
    probe = [
        ("Sum 21, Dealer 10, No Ace (rear jump)", (21, 10, False)),
        ("Sum 20, Dealer 6,  No Ace (rear jump)", (20, 6, False)),
        ("Sum 20, Dealer A,  No Ace (dealer Ace drop)", (20, 1, False)),
        ("Sum 14, Dealer 6,  No Ace (bust risk)", (14, 6, False)),
        ("Sum 14, Dealer 6,  Usable Ace (safety net)", (14, 6, True)),
    ]
    for label, st in probe:
        print(f"  {label:<44s} V={V[st]:+.3f}  (N={N[st]:,}, SE~{1/math.sqrt(max(N[st],1)):.3f})")
    print()


# =============================================================================
# 3. Example 5.2: Soap Bubble Single-Point MC vs. DP Relaxation
# =============================================================================
def run_soap_bubble_demo(size: int = 11, walks: int = 5_000, seed: int = 12) -> None:
    """Estimate soap film height at one interior point (5, 5) via MC vs. full-grid DP."""
    def boundary_height(r: int, c: int) -> float:
        # Smooth wavy wire frame around [0..size-1]^2
        x, y = c / (size - 1), r / (size - 1)
        return math.sin(math.pi * x) + 0.5 * math.cos(math.pi * y)

    # DP full-grid relaxation
    grid = [[0.0] * size for _ in range(size)]
    for r in range(size):
        for c in range(size):
            if r in (0, size - 1) or c in (0, size - 1):
                grid[r][c] = boundary_height(r, c)
    for _ in range(400):
        for r in range(1, size - 1):
            for c in range(1, size - 1):
                grid[r][c] = 0.25 * (
                    grid[r - 1][c] + grid[r + 1][c] + grid[r][c - 1] + grid[r][c + 1]
                )
    dp_val = grid[size // 2][size // 2]

    # Single-point Monte Carlo random walk (independent of grid size!)
    rng = random.Random(seed)
    total = 0.0
    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    for _ in range(walks):
        r, c = size // 2, size // 2
        while 0 < r < size - 1 and 0 < c < size - 1:
            dr, dc = rng.choice(dirs)
            r, c = r + dr, c + dc
        total += boundary_height(r, c)
    mc_val = total / walks

    print("=== 3. Example 5.2: Soap Bubble Height at Center Point ===")
    print(f"DP full-grid relaxation ({size}x{size}): {dp_val:.4f}")
    print(f"MC random walk ({walks:,} walks):     {mc_val:.4f} (abs error = {abs(mc_val - dp_val):.4f})\n")


# =============================================================================
# 4. Section 5.2: Action-Value Estimation Q(s, a) with Exploring Starts
# =============================================================================
def run_blackjack_action_values_es(n_episodes: int = 100_000, seed: int = 99) -> None:
    """Estimate q_pi(s, a) for pi = (stick >= 20) using Exploring Starts."""
    rng = random.Random(seed)
    Q = defaultdict(float)
    N = defaultdict(int)

    for _ in range(n_episodes):
        # Exploring start: sample every (sum, dealer, usable_ace, first_action) uniformly
        p_sum = rng.randint(12, 21)
        dealer_show = rng.randint(1, 10)
        usable = rng.choice([False, True])
        first_action = rng.choice(["hit", "stick"])

        state_actions = []
        action = first_action
        bust = False
        while True:
            state_actions.append(((p_sum, dealer_show, usable), action))
            if action == "stick":
                break
            c = draw_card(rng)
            p_sum += c
            if c == 1 and not usable and p_sum + 10 <= 21:
                p_sum += 10
                usable = True
            if p_sum > 21 and usable:
                p_sum -= 10
                usable = False
            if p_sum > 21:
                bust = True
                break
            action = "stick" if p_sum >= 20 else "hit"

        if bust:
            G = -1.0
        else:
            d2 = draw_card(rng)
            d_sum = dealer_show + d2
            d_ace = (dealer_show == 1 or d2 == 1) and (d_sum + 10 <= 21)
            if d_ace:
                d_sum += 10
            while d_sum < 17:
                c = draw_card(rng)
                d_sum += c
                if c == 1 and not d_ace and d_sum + 10 <= 21:
                    d_sum += 10
                    d_ace = True
                if d_sum > 21 and d_ace:
                    d_sum -= 10
                    d_ace = False
            G = 1.0 if (d_sum > 21 or p_sum > d_sum) else (-1.0 if p_sum < d_sum else 0.0)

        seen = set()
        for sa in state_actions:
            if sa not in seen:
                seen.add(sa)
                N[sa] += 1
                Q[sa] += (G - Q[sa]) / N[sa]

    print(f"=== 4. Section 5.2: Action-Value Estimation q_pi(s, a) w/ Exploring Starts ({n_episodes:,} eps) ===")
    for st in [(18, 6, False), (18, 10, False), (13, 6, False), (18, 10, True)]:
        q_hit = Q[(st, "hit")]
        q_stick = Q[(st, "stick")]
        better = "STICK" if q_stick > q_hit else "HIT"
        print(f"  State {str(st):<18s} | Q(hit)={q_hit:+.3f}, Q(stick)={q_stick:+.3f} -> greedy choice: {better}")


if __name__ == "__main__":
    run_looping_mrp_demo()
    run_blackjack_prediction()
    run_soap_bubble_demo()
    run_blackjack_action_values_es()
