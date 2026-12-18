"""
Day 22 Lab: n-Step Tree Backup & Unifying n-Step Q(sigma)
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Sections 7.5-7.7.

What this script demonstrates:
1. Exact numerical verification of Exercise 7.11:
   The n-step tree-backup return G_{t:t+n} equals Q(S_t, A_t) plus a
   product-weighted sum of expectation-based TD errors delta_k.
2. Clean tabular implementations of:
   - n-step Tree Backup (Section 7.5, p. 154)
   - Off-policy n-step Q(sigma) (Section 7.6, p. 156)
3. Off-policy prediction benchmark on a 9-state Markov chain comparing:
   - n-step Sarsa with control variates (sigma = 1)
   - n-step Tree Backup (sigma = 0)
   - Continuous n-step Q(0.5)
   - Alternating n-step Q(sigma) (sigma_k alternates 1, 0, 1, 0, ...)

Run:
    python3 day-22-ch07-tree-backup-and-q-sigma.py
"""

from __future__ import annotations

import math
import random
from typing import Callable, Dict, List, Tuple


# ---------------------------------------------------------------------------
# 1. Environment: 9-State Chain (states 1..9, terminal 0 [r=0] and 10 [r=1])
# ---------------------------------------------------------------------------
N_STATES = 9
ACTIONS = (0, 1)  # 0 = Left, 1 = Right


def step_chain(state: int, action: int) -> Tuple[int, float, bool]:
    """Deterministic step on the 9-state chain with terminal 0 and 10."""
    nxt = state - 1 if action == 0 else state + 1
    if nxt <= 0:
        return 0, 0.0, True
    if nxt >= N_STATES + 1:
        return N_STATES + 1, 1.0, True
    return nxt, 0.0, False


def exact_action_values(pi_right: float, gamma: float = 0.95) -> Dict[Tuple[int, int], float]:
    """Solve exact q_pi(s, a) by iterative Bellman expectation evaluation."""
    q: Dict[Tuple[int, int], float] = {(s, a): 0.0 for s in range(1, N_STATES + 1) for a in ACTIONS}
    probs = (1.0 - pi_right, pi_right)
    for _ in range(500):
        delta = 0.0
        for s in range(1, N_STATES + 1):
            for a in ACTIONS:
                ns, r, done = step_chain(s, a)
                if done:
                    target = r
                else:
                    v_bar = sum(probs[ap] * q[(ns, ap)] for ap in ACTIONS)
                    target = r + gamma * v_bar
                delta = max(delta, abs(target - q[(s, a)]))
                q[(s, a)] = target
        if delta < 1e-12:
            break
    return q


def policy_prob(pi_right: float, action: int) -> float:
    return pi_right if action == 1 else (1.0 - pi_right)


def sample_action(rng: random.Random, b_right: float) -> int:
    return 1 if rng.random() < b_right else 0


# ---------------------------------------------------------------------------
# 2. Verify Exercise 7.11: Recursive Tree Backup == Sum of Expectation TD Errors
# ---------------------------------------------------------------------------
def verify_exercise_7_11() -> None:
    """Confirm Eq. (7.16) equals Q(S_t, A_t) + sum delta_k * prod gamma*pi(A_i|S_i)."""
    rng = random.Random(7)
    gamma = 0.9
    pi_right = 0.75
    n = 4
    Q = {(s, a): rng.uniform(0.1, 0.9) for s in range(1, N_STATES + 1) for a in ACTIONS}

    # Generate one trajectory starting from state 5
    states = [5]
    actions = [sample_action(rng, 0.5)]
    rewards = [0.0]  # 1-indexed: rewards[t+1] is R_{t+1}
    t = 0
    while True:
        ns, r, done = step_chain(states[-1], actions[-1])
        rewards.append(r)
        states.append(ns)
        t += 1
        if done or t >= n:
            break
        actions.append(sample_action(rng, 0.5))

    T = t if states[-1] in (0, N_STATES + 1) else 10**9
    h = min(n, T)

    def v_bar(s: int) -> float:
        return sum(policy_prob(pi_right, a) * Q[(s, a)] for a in ACTIONS)

    # Recursive Tree-Backup return (Eq. 7.15 & 7.16)
    if h == T:
        G_rec = rewards[T]
        start_k = T - 1
    else:
        G_rec = rewards[h] + gamma * v_bar(states[h])
        start_k = h - 1

    for k in range(start_k, 0, -1):
        s_k, a_k = states[k], actions[k]
        unselected = sum(
            policy_prob(pi_right, a) * Q[(s_k, a)] for a in ACTIONS if a != a_k
        )
        G_rec = rewards[k] + gamma * unselected + gamma * policy_prob(pi_right, a_k) * G_rec

    # Telescoping expectation-based TD-error sum (Exercise 7.11)
    G_sum = Q[(states[0], actions[0])]
    prod_weight = 1.0
    for k in range(0, h):
        if k > 0:
            prod_weight *= gamma * policy_prob(pi_right, actions[k])
        next_v = 0.0 if (k + 1 == T) else v_bar(states[k + 1])
        delta_k = rewards[k + 1] + gamma * next_v - Q[(states[k], actions[k])]
        G_sum += prod_weight * delta_k

    diff = abs(G_rec - G_sum)
    print(f"[Exercise 7.11 Check] Recursive G_0:{h} = {G_rec:.10f} | TD-Error Sum = {G_sum:.10f} | |diff| = {diff:.2e}")
    assert diff < 1e-12, f"Mismatch in Exercise 7.11 identity: {diff}"


# ---------------------------------------------------------------------------
# 3. Off-Policy n-Step Tree Backup (Section 7.5, p. 154)
# ---------------------------------------------------------------------------
def run_tree_backup(
    episodes: int,
    n: int,
    alpha: float,
    gamma: float,
    pi_right: float,
    b_right: float,
    seed: int = 0,
) -> Dict[Tuple[int, int], float]:
    """Tabular n-step Tree Backup for off-policy prediction of q_pi."""
    rng = random.Random(seed)
    Q: Dict[Tuple[int, int], float] = {(s, a): 0.5 for s in range(1, N_STATES + 1) for a in ACTIONS}
    buf = n + 1

    for _ in range(episodes):
        S = [0] * buf
        A = [0] * buf
        R = [0.0] * buf

        S[0] = (N_STATES + 1) // 2  # start at middle state 5
        A[0] = sample_action(rng, b_right)
        T = math.inf
        t = 0

        while True:
            if t < T:
                ns, r, done = step_chain(S[t % buf], A[t % buf])
                R[(t + 1) % buf] = r
                S[(t + 1) % buf] = ns
                if done:
                    T = t + 1
                else:
                    A[(t + 1) % buf] = sample_action(rng, b_right)

            tau = t + 1 - n
            if tau >= 0:
                if t + 1 >= T:
                    G = R[int(T) % buf]
                else:
                    s_end = S[(t + 1) % buf]
                    G = R[(t + 1) % buf] + gamma * sum(
                        policy_prob(pi_right, a) * Q[(s_end, a)] for a in ACTIONS
                    )

                k_start = int(min(t, T - 1))
                for k in range(k_start, tau, -1):
                    s_k = S[k % buf]
                    a_k = A[k % buf]
                    unselected = sum(
                        policy_prob(pi_right, a) * Q[(s_k, a)] for a in ACTIONS if a != a_k
                    )
                    G = R[k % buf] + gamma * unselected + gamma * policy_prob(pi_right, a_k) * G

                s_tau, a_tau = S[tau % buf], A[tau % buf]
                Q[(s_tau, a_tau)] += alpha * (G - Q[(s_tau, a_tau)])

            if tau == T - 1:
                break
            t += 1

    return Q


# ---------------------------------------------------------------------------
# 4. Off-Policy n-Step Q(sigma) (Section 7.6, p. 156)
# ---------------------------------------------------------------------------
def run_q_sigma(
    episodes: int,
    n: int,
    alpha: float,
    gamma: float,
    pi_right: float,
    b_right: float,
    sigma_fn: Callable[[int], float],
    seed: int = 0,
) -> Dict[Tuple[int, int], float]:
    """
    Unifying off-policy n-step Q(sigma) for prediction of q_pi.
      - sigma_fn(t) == 1.0 -> n-step Sarsa with control variates (full sampling)
      - sigma_fn(t) == 0.0 -> n-step Tree Backup (full expectation)
      - 0 < sigma_fn(t) < 1 -> continuous blend at step t
    """
    rng = random.Random(seed)
    Q: Dict[Tuple[int, int], float] = {(s, a): 0.5 for s in range(1, N_STATES + 1) for a in ACTIONS}
    buf = n + 1

    for _ in range(episodes):
        S = [0] * buf
        A = [0] * buf
        R = [0.0] * buf
        SIG = [0.0] * buf
        RHO = [1.0] * buf

        S[0] = (N_STATES + 1) // 2
        A[0] = sample_action(rng, b_right)
        T = math.inf
        t = 0

        while True:
            if t < T:
                ns, r, done = step_chain(S[t % buf], A[t % buf])
                R[(t + 1) % buf] = r
                S[(t + 1) % buf] = ns
                if done:
                    T = t + 1
                else:
                    a_next = sample_action(rng, b_right)
                    A[(t + 1) % buf] = a_next
                    SIG[(t + 1) % buf] = sigma_fn(t + 1)
                    RHO[(t + 1) % buf] = policy_prob(pi_right, a_next) / policy_prob(b_right, a_next)

            tau = t - n + 1
            if tau >= 0:
                G = 0.0
                if t + 1 < T:
                    G = Q[(S[(t + 1) % buf], A[(t + 1) % buf])]

                k_start = int(min(t + 1, T))
                for k in range(k_start, tau, -1):
                    if k == T:
                        G = R[int(T) % buf]
                    else:
                        s_k = S[k % buf]
                        a_k = A[k % buf]
                        v_bar = sum(policy_prob(pi_right, a) * Q[(s_k, a)] for a in ACTIONS)
                        sig_k = SIG[k % buf]
                        rho_k = RHO[k % buf]
                        pi_k = policy_prob(pi_right, a_k)
                        w_k = sig_k * rho_k + (1.0 - sig_k) * pi_k
                        G = R[k % buf] + gamma * w_k * (G - Q[(s_k, a_k)]) + gamma * v_bar

                s_tau, a_tau = S[tau % buf], A[tau % buf]
                Q[(s_tau, a_tau)] += alpha * (G - Q[(s_tau, a_tau)])

            if tau == T - 1:
                break
            t += 1

    return Q


def rmse(Q: Dict[Tuple[int, int], float], Q_true: Dict[Tuple[int, int], float]) -> float:
    sq = [(Q[k] - Q_true[k]) ** 2 for k in Q_true]
    return math.sqrt(sum(sq) / len(sq))


def main() -> None:
    verify_exercise_7_11()

    gamma = 0.95
    pi_right = 0.85   # target policy strongly prefers Right
    b_right = 0.50    # behavior policy explores uniformly 50/50
    episodes = 150
    alpha = 0.15
    seeds = list(range(30))

    Q_true = exact_action_values(pi_right, gamma)
    print(f"\nOff-policy 9-state chain (pi_right={pi_right}, b_right={b_right}, gamma={gamma}, {episodes} eps, avg over {len(seeds)} seeds)")
    print("-" * 76)
    print(f"{'n':>3} | {'Sarsa (σ=1)':>13} | {'Q(0.5)':>13} | {'Alt Q(σ)':>13} | {'Tree (σ=0)':>13}")
    print("-" * 76)

    for n in (1, 2, 4, 8):
        err_sarsa = sum(rmse(run_q_sigma(episodes, n, alpha, gamma, pi_right, b_right, lambda _: 1.0, s), Q_true) for s in seeds) / len(seeds)
        err_half = sum(rmse(run_q_sigma(episodes, n, alpha, gamma, pi_right, b_right, lambda _: 0.5, s), Q_true) for s in seeds) / len(seeds)
        err_alt = sum(rmse(run_q_sigma(episodes, n, alpha, gamma, pi_right, b_right, lambda k: float(k % 2), s), Q_true) for s in seeds) / len(seeds)
        err_tree = sum(rmse(run_tree_backup(episodes, n, alpha, gamma, pi_right, b_right, s), Q_true) for s in seeds) / len(seeds)
        err_q0 = sum(rmse(run_q_sigma(episodes, n, alpha, gamma, pi_right, b_right, lambda _: 0.0, s), Q_true) for s in seeds) / len(seeds)
        assert abs(err_tree - err_q0) < 1e-12, f"Tree Backup and Q(0) should match exactly! {err_tree} vs {err_q0}"
        print(f"{n:>3} | {err_sarsa:>13.4f} | {err_half:>13.4f} | {err_alt:>13.4f} | {err_tree:>13.4f}")

    print("-" * 76)
    print("Verified: run_tree_backup() and run_q_sigma(sigma=0) match to < 1e-12 across all n.")


if __name__ == "__main__":
    main()
