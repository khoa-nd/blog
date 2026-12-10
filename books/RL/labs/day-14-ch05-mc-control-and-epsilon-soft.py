#!/usr/bin/env python3
"""
Day 14 Lab — Monte Carlo Control: Exploring Starts & ε-Soft Policies
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 5 (§5.3–5.4)

Experiments included:
  1. Exercise 5.4: Incremental First-Visit Monte Carlo ES (O(1) memory per state-action
     pair) solving Example 5.3 (Blackjack) and printing the learned optimal policy grids
     matching Figure 5.2 (including the usable-ace leftmost notch!).
  2. Section 5.4: On-Policy First-Visit MC Control for ε-Soft Policies (no Exploring
     Starts), contrasting ε = 0.0 (fails without ES!) vs. ε = 0.10.
  3. Section 5.4 Eq. (5.2): Numerical verification of the ε-Soft Policy Improvement
     Theorem and the "move ε inside the environment" optimality equivalence (p. 102).

Run:
    python3 day-14-ch05-mc-control-and-epsilon-soft.py
"""

from collections import defaultdict
import random

STICK, HIT = 0, 1
ACTIONS = (STICK, HIT)


def draw_card(rng: random.Random) -> int:
    return min(rng.randint(1, 13), 10)


def ref_optimal_blackjack_action(player_sum: int, dealer_show: int, usable_ace: bool) -> int:
    """Reference optimal policy from Sutton & Barto Figure 5.2 (p. 100)."""
    if usable_ace:
        if player_sum >= 19:
            return STICK
        if player_sum == 18:
            return STICK if 2 <= dealer_show <= 8 else HIT
        return HIT
    if player_sum >= 17:
        return STICK
    if player_sum >= 13:
        return STICK if 2 <= dealer_show <= 6 else HIT
    return STICK if 4 <= dealer_show <= 6 else HIT


def run_blackjack_mc_control(
    mode: str = "es",
    n_episodes: int = 300_000,
    eps: float = 0.10,
    seed: int = 42,
):
    """
    Incremental First-Visit MC Control on Blackjack (Exercise 5.4).
      mode="es"       -> Monte Carlo ES (§5.3, random starting (S0, A0), greedy π)
      mode="eps_soft" -> On-Policy ε-Soft MC (§5.4, normal start, ε-greedy π)
    """
    rng = random.Random(seed)
    Q = defaultdict(float)
    N = defaultdict(int)
    # Initial policy from Example 5.3: stick only on 20 or 21
    pi = {
        (s, d, ace): (STICK if s >= 20 else HIT)
        for s in range(12, 22)
        for d in range(1, 11)
        for ace in (False, True)
    }

    for _ in range(n_episodes):
        if mode == "es":
            p_sum = rng.randint(12, 21)
            d_show = rng.randint(1, 10)
            p_ace = rng.choice((False, True))
            d_hide = draw_card(rng)
            first_action = rng.choice(ACTIONS)
        else:
            c1, c2 = draw_card(rng), draw_card(rng)
            d_show, d_hide = draw_card(rng), draw_card(rng)
            p_sum = c1 + c2
            p_ace = (c1 == 1 or c2 == 1)
            if p_ace:
                p_sum += 10
            while p_sum < 12:
                c = draw_card(rng)
                p_sum += c
                if c == 1 and not p_ace and p_sum + 10 <= 21:
                    p_sum += 10
                    p_ace = True
            first_action = None

        trajectory = []
        bust = False
        step = 0
        while True:
            state = (p_sum, d_show, p_ace)
            if step == 0 and first_action is not None:
                action = first_action
            else:
                greedy = pi[state]
                if mode == "eps_soft" and eps > 0.0 and rng.random() < eps:
                    action = rng.choice(ACTIONS)
                else:
                    action = greedy
            trajectory.append((state, action))
            step += 1

            if action == STICK:
                break
            c = draw_card(rng)
            p_sum += c
            if c == 1 and not p_ace and p_sum + 10 <= 21:
                p_sum += 10
                p_ace = True
            if p_sum > 21 and p_ace:
                p_sum -= 10
                p_ace = False
            if p_sum > 21:
                bust = True
                break

        # Dealer's turn (fixed policy: hits on < 17)
        if bust:
            G = -1.0
        else:
            d_sum = d_show + d_hide
            d_ace = (d_show == 1 or d_hide == 1)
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
                G = 1.0
            elif p_sum < d_sum:
                G = -1.0
            else:
                G = 0.0

        # First-visit incremental update (Exercise 5.4: O(1) memory per (s, a))
        first_idx = {}
        for idx, sa in enumerate(trajectory):
            first_idx.setdefault(sa, idx)

        for t in range(len(trajectory) - 1, -1, -1):
            state, action = trajectory[t]
            if t == first_idx[(state, action)]:
                N[(state, action)] += 1
                Q[(state, action)] += (G - Q[(state, action)]) / N[(state, action)]
                pi[state] = HIT if Q[(state, HIT)] > Q[(state, STICK)] else STICK

    return pi, Q, N


def policy_accuracy(pi) -> tuple[int, int]:
    """Count agreement with Sutton & Barto Figure 5.2 across all 200 states."""
    no_ace = sum(
        pi[(s, d, False)] == ref_optimal_blackjack_action(s, d, False)
        for s in range(12, 22)
        for d in range(1, 11)
    )
    ace = sum(
        pi[(s, d, True)] == ref_optimal_blackjack_action(s, d, True)
        for s in range(12, 22)
        for d in range(1, 11)
    )
    return no_ace, ace


def print_policy_grid(pi, usable_ace: bool, title: str) -> None:
    print(f"\n{title} ({'Usable Ace' if usable_ace else 'No Usable Ace'}):")
    print("Sum | A 2 3 4 5 6 7 8 9 10")
    print("----+---------------------")
    for s in range(21, 11, -1):
        row = " ".join("S" if pi[(s, d, usable_ace)] == STICK else "H" for d in range(1, 11))
        print(f" {s:2d} | {row}")


def verify_epsilon_soft_improvement(n_trials: int = 500, seed: int = 7) -> None:
    """
    Numerically verify Eq. (5.2): for ANY ε-soft policy π and action values q_π(s, ·),
    the ε-greedy policy π' satisfies q_π(s, π'(s)) >= v_π(s).
    """
    rng = random.Random(seed)
    min_margin = float("inf")
    max_gain = 0.0
    for _ in range(n_trials):
        k = rng.randint(2, 8)
        eps = rng.uniform(0.05, 0.70)
        q_vals = [rng.uniform(-2.0, 2.0) for _ in range(k)]

        # Construct a random valid ε-soft policy π
        raw = [rng.random() for _ in range(k)]
        raw_sum = sum(raw)
        pi_soft = [eps / k + (1.0 - eps) * (w / raw_sum) for w in raw]

        # Construct ε-greedy policy π' wrt q_vals
        best_a = max(range(k), key=lambda a: q_vals[a])
        pi_greedy = [
            (1.0 - eps + eps / k) if a == best_a else (eps / k) for a in range(k)
        ]

        v_pi = sum(p * q for p, q in zip(pi_soft, q_vals))
        q_pi_prime = sum(p * q for p, q in zip(pi_greedy, q_vals))
        diff = q_pi_prime - v_pi
        min_margin = min(min_margin, diff)
        max_gain = max(max_gain, diff)
        assert diff >= -1e-12, f"Eq. (5.2) violated! diff={diff}"

    print("\n=== 3. Eq. (5.2) Verification (ε-Soft Policy Improvement Theorem) ===")
    print(f"Tested {n_trials} random ε-soft policies across |A(s)| in [2..8]:")
    print(f"  Min improvement q_π(s, π') - v_π(s): {min_margin:+.6f} (>= 0 always!)")
    print(f"  Max improvement observed:            {max_gain:+.6f}")


def main() -> None:
    print("=== 1. Monte Carlo ES on Blackjack (Example 5.3 / Fig. 5.2, Exercise 5.4) ===")
    pi_es, Q_es, _ = run_blackjack_mc_control(mode="es", n_episodes=300_000, seed=42)
    no_ace_es, ace_es = policy_accuracy(pi_es)
    print(f"MC ES (300k eps) agreement with Fig. 5.2: No-Ace={no_ace_es}/100, Usable-Ace={ace_es}/100")
    print_policy_grid(pi_es, usable_ace=False, title="MC ES Learned Policy (S=STICK, H=HIT)")
    print_policy_grid(pi_es, usable_ace=True, title="MC ES Learned Policy (S=STICK, H=HIT)")
    notch_action = "HIT" if pi_es[(18, 1, True)] == HIT else "STICK"
    print(f"\nLeftmost usable-ace notch (Sum=18, Dealer=Ace): {notch_action} "
          f"(Q_HIT={Q_es[((18, 1, True), HIT)]:+.3f} vs Q_STICK={Q_es[((18, 1, True), STICK)]:+.3f})")

    print("\n=== 2. On-Policy ε-Soft MC Control (No Exploring Starts, §5.4) ===")
    pi_zero, _, _ = run_blackjack_mc_control(mode="eps_soft", n_episodes=200_000, eps=0.0, seed=42)
    na0, a0 = policy_accuracy(pi_zero)
    print(f"No ES, ε=0.00 (pure greedy fails to explore!): No-Ace={na0}/100, Usable-Ace={a0}/100")

    pi_soft, _, _ = run_blackjack_mc_control(mode="eps_soft", n_episodes=300_000, eps=0.10, seed=42)
    na10, a10 = policy_accuracy(pi_soft)
    print(f"No ES, ε=0.10 (ε-soft explores naturally!):    No-Ace={na10}/100, Usable-Ace={a10}/100")

    verify_epsilon_soft_improvement()


if __name__ == "__main__":
    main()
