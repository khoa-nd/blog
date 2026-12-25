"""
Day 29 Lab — Step-Size Selection, Artificial Neural Networks & LSTD
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Chapter 9 (§9.6–9.8)

Zero-dependency (Python standard library) lab demonstrating three core ideas:
1. Linear SGD step-size rule of thumb (Eq. 9.19), Exercise 9.5 (98 tilings),
   and exact single-step error elimination for tau = 1 (Exercise 9.6).
2. A 1-hidden-layer Artificial Neural Network trained via semi-gradient TD(0)
   and backpropagation on a nonlinear 1D state-value task.
3. Exact O(d^2) Sherman-Morrison LSTD (Eq. 9.20-9.22, p. 230) vs.
   semi-gradient TD(0) on a 19-state Random Walk, including verification that
   the incremental inverse matches direct Gaussian-elimination inversion.

Run:
    python3 day-29-ch09-stepsize-neural-nets-lstd.py
"""

import math
import random


# ---------------------------------------------------------------------------
# Small Linear Algebra Helpers (pure Python stdlib)
# ---------------------------------------------------------------------------
def dot(u: list[float], v: list[float]) -> float:
    return sum(a * b for a, b in zip(u, v))


def mat_vec(M: list[list[float]], v: list[float]) -> list[float]:
    return [dot(row, v) for row in M]


def mat_t_vec(M: list[list[float]], v: list[float]) -> list[float]:
    d = len(M[0])
    return [sum(M[i][j] * v[i] for i in range(len(M))) for j in range(d)]


def eye(d: int, scale: float = 1.0) -> list[list[float]]:
    return [[scale if i == j else 0.0 for j in range(d)] for i in range(d)]


def invert_matrix(A: list[list[float]]) -> list[list[float]]:
    """Gauss-Jordan matrix inversion for verifying Sherman-Morrison accuracy."""
    n = len(A)
    aug = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(A)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        div = aug[col][col]
        aug[col] = [x / div for x in aug[col]]
        for r in range(n):
            if r != col:
                factor = aug[r][col]
                aug[r] = [aug[r][c] - factor * aug[col][c] for c in range(2 * n)]
    return [row[n:] for row in aug]


# ---------------------------------------------------------------------------
# Part 1: Section 9.6 — Manual Step-Size Selection (Eq. 9.19, Ex. 9.5 & 9.6)
# ---------------------------------------------------------------------------
def demo_step_size_rules() -> None:
    print("=" * 72)
    print("PART 1: Manual Step-Size Selection (§9.6, Eq. 9.19, Exercises 9.5 & 9.6)")
    print("=" * 72)

    # Exercise 9.5: 7D state space with 7*8=56 stripe tilings + C(7,2)*2=42 pair tilings
    stripe_tilings = 7 * 8
    pair_tilings = (7 * 6 // 2) * 2
    total_tilings = stripe_tilings + pair_tilings  # x^T x = 98 (exact binary norm)
    tau = 10
    alpha_ex95 = 1.0 / (tau * total_tilings)
    print(f"Exercise 9.5: {stripe_tilings} stripe + {pair_tilings} pairwise = {total_tilings} tilings")
    print(f"  E[x^T x] = {total_tilings}, desired tau = {tau} -> alpha = 1 / ({tau} * {total_tilings}) = {alpha_ex95:.6f}")

    # Exercise 9.6: tau = 1 with x^T x == E[x^T x] eliminates error in 1 step
    rng = random.Random(7)
    d = 120
    active_idx = set(rng.sample(range(d), total_tilings))
    x = [1.0 if i in active_idx else 0.0 for i in range(d)]
    w = [rng.gauss(0.0, 0.2) for _ in range(d)]
    target = 3.75

    alpha_one_shot = 1.0 / (1.0 * dot(x, x))
    err_before = target - dot(w, x)
    w_new = [wi + alpha_one_shot * err_before * xi for wi, xi in zip(w, x)]
    err_after = target - dot(w_new, x)
    print(f"Exercise 9.6 (tau = 1): error before = {err_before:.6f}, error after 1 update = {err_after:.2e}\n")


# ---------------------------------------------------------------------------
# Part 2: Section 9.7 — 1-Hidden-Layer ANN with Backpropagation + TD(0)
# ---------------------------------------------------------------------------
def demo_ann_backprop_td() -> None:
    print("=" * 72)
    print("PART 2: Nonlinear ANN Value Approximation via Backprop TD(0) (§9.7)")
    print("=" * 72)

    # 1D deterministic chain with a nonlinear curved true value function v(s)
    n_states = 10
    gamma = 0.95
    step_rewards = [math.sin(0.2 + (math.pi - 0.4) * i / (n_states - 1)) for i in range(n_states)]
    true_v = [0.0] * n_states
    running = 0.0
    for s in range(n_states - 1, -1, -1):
        running = step_rewards[s] + gamma * running
        true_v[s] = running

    rng = random.Random(42)
    hidden = 16
    w1 = [rng.gauss(0.0, 0.8) for _ in range(hidden)]
    b1 = [0.0] * hidden
    w2 = [rng.gauss(0.0, 0.3) for _ in range(hidden)]
    b2 = 0.0

    def forward(s_norm: float):
        a1 = [1.0 / (1.0 + math.exp(-(w1[h] * s_norm + b1[h]))) for h in range(hidden)]
        v_hat = dot(w2, a1) + b2
        return a1, v_hat

    alpha = 0.03
    for _ in range(400):
        for s in range(n_states):
            s_norm = (s / (n_states - 1)) * 2.0 - 1.0
            a1, v_hat = forward(s_norm)
            if s + 1 < n_states:
                s_next_norm = ((s + 1) / (n_states - 1)) * 2.0 - 1.0
                _, v_next = forward(s_next_norm)
            else:
                v_next = 0.0

            td_error = step_rewards[s] + gamma * v_next - v_hat

            # Backpropagation: gradients of v_hat w.r.t. output and hidden weights
            for h in range(hidden):
                da1 = w2[h] * a1[h] * (1.0 - a1[h])
                w2[h] += alpha * td_error * a1[h]
                w1[h] += alpha * td_error * da1 * s_norm
                b1[h] += alpha * td_error * da1
            b2 += alpha * td_error

    preds = [forward((s / (n_states - 1)) * 2.0 - 1.0)[1] for s in range(n_states)]
    rms = math.sqrt(sum((p - t) ** 2 for p, t in zip(preds, true_v)) / n_states)
    print(f"Trained 1-hidden-layer sigmoid MLP ({hidden} hidden units) over 400 episodes")
    print(f"  True v_pi (even states): {[round(true_v[i], 3) for i in range(0, n_states, 2)]}")
    print(f"  ANN v_hat (even states): {[round(preds[i], 3) for i in range(0, n_states, 2)]}")
    print(f"  Final RMS error:         {rms:.4f}\n")


# ---------------------------------------------------------------------------
# Part 3: Section 9.8 — Exact O(d^2) Sherman-Morrison LSTD vs. Linear TD(0)
# ---------------------------------------------------------------------------
def lstd_sherman_morrison_step(
    A_inv: list[list[float]],
    b: list[float],
    x: list[float],
    x_next: list[float],
    reward: float,
    gamma: float = 1.0,
):
    """Exact O(d^2) LSTD update (Sutton & Barto 2nd Ed., p. 230)."""
    d = len(x)
    diff = [x[i] - gamma * x_next[i] for i in range(d)]
    v = mat_t_vec(A_inv, diff)
    denom = 1.0 + dot(v, x)
    Ax = mat_vec(A_inv, x)
    for i in range(d):
        for j in range(d):
            A_inv[i][j] -= (Ax[i] * v[j]) / denom
    b = [b[i] + reward * x[i] for i in range(d)]
    w = mat_vec(A_inv, b)
    return A_inv, b, w


def demo_lstd_vs_td0() -> None:
    print("=" * 72)
    print("PART 3: O(d^2) Sherman-Morrison LSTD vs. Semi-Gradient TD(0) (§9.8)")
    print("=" * 72)

    n_states = 19  # non-terminal states 1..19; terminal 0 (r=-1), terminal 20 (r=+1)
    true_v = [-1.0 + 2.0 * s / (n_states + 1) for s in range(1, n_states + 1)]
    d = 5  # order-4 polynomial basis [1, u, u^2, u^3, u^4]

    def features(s: int) -> list[float]:
        if s <= 0 or s > n_states:
            return [0.0] * d
        u = -1.0 + 2.0 * (s - 1) / (n_states - 1)
        return [1.0, u, u**2, u**3, u**4]

    phi = [features(s) for s in range(1, n_states + 1)]
    rng = random.Random(123)
    eps = 0.5
    alpha_td = 0.04

    A_inv = eye(d, 1.0 / eps)
    A_direct = eye(d, eps)  # kept only to verify Sherman-Morrison accuracy
    b_lstd = [0.0] * d
    w_lstd = [0.0] * d
    w_td = [0.0] * d

    checkpoints = {5, 15, 40, 100}
    print(f"19-State Random Walk | d={d} polynomial features | LSTD eps={eps} vs. TD(0) alpha={alpha_td}")
    print(f"{'Episode':>8} | {'LSTD RMS':>10} | {'TD(0) RMS':>10} | {'||A_inv - inv(A)||_max':>22}")
    print("-" * 60)

    for ep in range(1, 101):
        s = 10  # center state
        while 1 <= s <= n_states:
            x = features(s)
            s_next = s - 1 if rng.random() < 0.5 else s + 1
            r = -1.0 if s_next == 0 else (1.0 if s_next == n_states + 1 else 0.0)
            x_next = features(s_next)

            # Semi-gradient TD(0) update
            delta = r + dot(w_td, x_next) - dot(w_td, x)
            w_td = [w_td[i] + alpha_td * delta * x[i] for i in range(d)]

            # Exact O(d^2) Sherman-Morrison LSTD update
            A_inv, b_lstd, w_lstd = lstd_sherman_morrison_step(A_inv, b_lstd, x, x_next, r, gamma=1.0)
            for i in range(d):
                for j in range(d):
                    A_direct[i][j] += x[i] * (x[j] - x_next[j])

            s = s_next

        if ep in checkpoints:
            rms_lstd = math.sqrt(sum((dot(phi[i], w_lstd) - true_v[i]) ** 2 for i in range(n_states)) / n_states)
            rms_td = math.sqrt(sum((dot(phi[i], w_td) - true_v[i]) ** 2 for i in range(n_states)) / n_states)
            A_inv_exact = invert_matrix(A_direct)
            inv_diff = max(abs(A_inv[i][j] - A_inv_exact[i][j]) for i in range(d) for j in range(d))
            print(f"{ep:8d} | {rms_lstd:10.4f} | {rms_td:10.4f} | {inv_diff:22.2e}")


if __name__ == "__main__":
    demo_step_size_rules()
    demo_ann_backprop_td()
    demo_lstd_vs_td0()
