"""
Day 27 Lab — Linear Methods & the TD Fixed Point (Sutton & Barto, Section 9.4)
Pure Python standard library (zero external dependencies).

Covers:
  1. Exact TD fixed point w_TD = A^{-1} b vs. global VE minimum w_MC (2D linear MDP)
  2. Positive-definiteness check of D(I - gamma P) + VE bound (Eq. 9.14) + off-policy divergence
  3. Exercise 9.1: Tabular TD(0) as one-hot linear function approximation
  4. Example 9.2: n-step semi-gradient TD on the 1000-state random walk (Figure 9.2)
"""

import math
import random


def mat_mul(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
    rows, inner, cols = len(A), len(B), len(B[0])
    return [
        [sum(A[i][k] * B[k][j] for k in range(inner)) for j in range(cols)]
        for i in range(rows)
    ]


def mat_vec(A: list[list[float]], v: list[float]) -> list[float]:
    return [sum(row[j] * v[j] for j in range(len(v))) for row in A]


def transpose(A: list[list[float]]) -> list[list[float]]:
    return [[A[i][j] for i in range(len(A))] for j in range(len(A[0]))]


def solve_linear(A: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[pivot] = M[pivot], M[col]
        div = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= div
        for r in range(n):
            if r != col:
                factor = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= factor * M[col][j]
    return [M[i][n] for i in range(n)]


def stationary_dist(P: list[list[float]], steps: int = 300) -> list[float]:
    n = len(P)
    mu = [1.0 / n] * n
    for _ in range(steps):
        mu = [sum(mu[i] * P[i][j] for i in range(n)) for j in range(n)]
    return mu


def min_sym_eig_2x2(A: list[list[float]]) -> float:
    """Smallest eigenvalue of the symmetric part (A + A^T) / 2 for a 2x2 matrix."""
    s00 = A[0][0]
    s11 = A[1][1]
    s01 = 0.5 * (A[0][1] + A[1][0])
    tr = s00 + s11
    disc = math.sqrt((s00 - s11) ** 2 + 4.0 * s01 * s01)
    return 0.5 * (tr - disc)


def exact_td_vs_mc_demo(gamma: float = 0.90) -> None:
    """Compare w_TD = A^{-1} b against w_MC on a 3-state continuing chain (d=2)."""
    P = [
        [0.05, 0.90, 0.05],
        [0.05, 0.85, 0.10],
        [0.85, 0.05, 0.10],
    ]
    r_exp = [0.0, 0.4, 2.2]
    X = [
        [1.0, 0.8],
        [1.0, 2.2],
        [1.0, 0.3],
    ]
    mu = stationary_dist(P)
    n = len(P)
    I_minus_gP = [[(1.0 if i == j else 0.0) - gamma * P[i][j] for j in range(n)] for i in range(n)]
    v_pi = solve_linear(I_minus_gP, r_exp)

    # Key matrix M = D(I - gamma P)
    M = [[mu[i] * I_minus_gP[i][j] for j in range(n)] for i in range(n)]
    XT = transpose(X)
    A = mat_mul(mat_mul(XT, M), X)
    D_r = [mu[i] * r_exp[i] for i in range(n)]
    b = mat_vec(XT, D_r)

    w_td = solve_linear(A, b)
    DX = [[mu[i] * X[i][j] for j in range(2)] for i in range(n)]
    XTDX = mat_mul(XT, DX)
    XTDv = mat_vec(XT, [mu[i] * v_pi[i] for i in range(n)])
    w_mc = solve_linear(XTDX, XTDv)

    v_td = mat_vec(X, w_td)
    v_mc = mat_vec(X, w_mc)
    ve_td = sum(mu[i] * (v_pi[i] - v_td[i]) ** 2 for i in range(n))
    ve_mc = sum(mu[i] * (v_pi[i] - v_mc[i]) ** 2 for i in range(n))
    col_sums = [sum(M[i][j] for i in range(n)) for j in range(n)]

    print(f"=== 1. Exact TD Fixed Point vs. Global VE Minimum (gamma = {gamma:.2f}) ===")
    print("Stationary dist mu        :", [round(x, 4) for x in mu])
    print("Column sums 1^T D(I - gP) :", [round(x, 5) for x in col_sums], "(all > 0 => PD!)")
    print("Min eig of (A + A^T)/2    :", round(min_sym_eig_2x2(A), 5))
    print("w_MC (min VE)             :", [round(x, 4) for x in w_mc], f"| VE = {ve_mc:.5f}")
    print("w_TD = A^{-1} b           :", [round(x, 4) for x in w_td], f"| VE = {ve_td:.5f}")
    print(f"Bound (Eq. 9.14)          : VE(w_TD) <= {ve_mc / (1 - gamma):.5f} (ratio = {ve_td / ve_mc:.3f}x <= {1/(1-gamma):.1f}x)")

    # Skewed off-policy weighting breaks mu^T P = mu^T and can destroy PD
    d_off = [0.85, 0.10, 0.05]
    M_off = [[d_off[i] * I_minus_gP[i][j] for j in range(n)] for i in range(n)]
    A_off = mat_mul(mat_mul(XT, M_off), X)
    print("Off-policy min eig(A_sym) :", round(min_sym_eig_2x2(A_off), 5), "(< 0 => stability lost!)\n")


def exercise_9_1_one_hot_equivalence() -> None:
    """Exercise 9.1: Show tabular TD(0) is identical to linear TD(0) with one-hot features."""
    n_states = 5
    alpha, gamma = 0.1, 0.9
    transitions = [(2, 0.0, 3, False), (3, 0.0, 4, False), (4, 1.0, 0, True)]

    V_tab = [0.0] * n_states
    w_lin = [0.0] * n_states

    for s, r, s_next, done in transitions:
        # Tabular TD(0)
        target_tab = r if done else r + gamma * V_tab[s_next]
        V_tab[s] += alpha * (target_tab - V_tab[s])

        # Linear semi-gradient TD(0) with one-hot x(s) = e_s
        x_s = [1.0 if i == s else 0.0 for i in range(n_states)]
        v_s = sum(w_lin[i] * x_s[i] for i in range(n_states))
        v_next = 0.0 if done else w_lin[s_next]
        delta = r + gamma * v_next - v_s
        w_lin = [w_lin[i] + alpha * delta * x_s[i] for i in range(n_states)]

    max_diff = max(abs(a - b) for a, b in zip(V_tab, w_lin))
    print("=== 2. Exercise 9.1: Tabular TD(0) == One-Hot Linear TD(0) ===")
    print("Tabular V :", [round(x, 5) for x in V_tab])
    print("Linear w  :", [round(x, 5) for x in w_lin])
    print(f"Max |V_tab - w_lin| = {max_diff:.2e}\n")


def compute_true_1000_walk_values(n_states: int = 1000, max_step: int = 100) -> list[float]:
    """Iterative dynamic programming for exact v_pi of the 1000-state random walk."""
    v = [0.0] * (n_states + 2)
    v[0], v[-1] = -1.0, 1.0
    for _ in range(250):
        # Prefix sums for O(N) DP sweep
        pref = [0.0] * (n_states + 3)
        for i in range(n_states + 2):
            pref[i + 1] = pref[i] + v[i]
        v_new = v[:]
        max_delta = 0.0
        for s in range(1, n_states + 1):
            # Left steps s-1 .. s-100 (clamped to 0)
            l_lo = s - max_step
            if l_lo <= 0:
                left_sum = (1 - l_lo) * v[0] + (pref[s] - pref[1])
            else:
                left_sum = pref[s] - pref[l_lo]
            # Right steps s+1 .. s+100 (clamped to n_states+1)
            r_hi = s + max_step
            if r_hi >= n_states + 1:
                right_sum = (pref[n_states + 1] - pref[s + 1]) + (r_hi - n_states) * v[-1]
            else:
                right_sum = pref[r_hi + 1] - pref[s + 1]
            val = 0.5 * (left_sum + right_sum) / max_step
            max_delta = max(max_delta, abs(val - v[s]))
            v_new[s] = val
        v = v_new
        if max_delta < 1e-6:
            break
    return v[1:-1]


def n_step_semigradient_td_1000walk(
    n: int,
    alpha: float,
    episodes: int = 10,
    n_groups: int = 20,
    seed: int = 42,
) -> list[list[float]]:
    """Run n-step semi-gradient TD (Sutton & Barto p. 209) with state aggregation."""
    rng = random.Random(seed)
    n_states = 1000
    group_size = n_states // n_groups
    w = [0.0] * n_groups
    ep_snapshots: list[list[float]] = []

    for _ in range(episodes):
        states = [500]
        rewards = [0.0]
        T = 10**9
        t = 0
        while True:
            if t < T:
                s = states[t]
                step = rng.randint(1, 100)
                nxt = s - step if rng.random() < 0.5 else s + step
                if nxt <= 0:
                    r, nxt = -1.0, 0
                    T = t + 1
                elif nxt > n_states:
                    r, nxt = 1.0, n_states + 1
                    T = t + 1
                else:
                    r = 0.0
                states.append(nxt)
                rewards.append(r)

            tau = t - n + 1
            if tau >= 0:
                end = min(tau + n, T)
                G = sum(rewards[tau + 1 : end + 1])  # gamma = 1
                if tau + n < T:
                    G += w[(states[tau + n] - 1) // group_size]
                g_tau = (states[tau] - 1) // group_size
                w[g_tau] += alpha * (G - w[g_tau])

            if tau == T - 1:
                break
            t += 1

        ep_snapshots.append([w[s // group_size] for s in range(n_states)])
    return ep_snapshots


def run_example_9_2_benchmark() -> None:
    """Reproduce Example 9.2 (Figure 9.2 right): RMS error over first 10 episodes."""
    print("=== 3. Example 9.2: n-Step Semi-Gradient TD on 1000-State Random Walk ===")
    true_v = compute_true_1000_walk_values()
    configs = [(1, 0.6), (2, 0.5), (4, 0.4), (8, 0.25), (16, 0.15), (64, 0.05)]
    n_runs = 20
    print(f"20 groups x 50 states | Avg unweighted RMS over first 10 episodes ({n_runs} runs):")
    for n, alpha in configs:
        total_rms = 0.0
        for seed in range(n_runs):
            snaps = n_step_semigradient_td_1000walk(n=n, alpha=alpha, episodes=10, n_groups=20, seed=100 + seed)
            ep_rms = [
                math.sqrt(sum((v_hat - v_true) ** 2 for v_hat, v_true in zip(snap, true_v)) / 1000.0)
                for snap in snaps
            ]
            total_rms += sum(ep_rms) / len(ep_rms)
        print(f"  n = {n:2d}, alpha = {alpha:.2f} -> Avg RMS = {total_rms / n_runs:.4f}")


if __name__ == "__main__":
    exact_td_vs_mc_demo(gamma=0.90)
    exercise_9_1_one_hot_equivalence()
    run_example_9_2_benchmark()
