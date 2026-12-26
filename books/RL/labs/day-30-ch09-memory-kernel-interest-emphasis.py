"""Day 30 Lab — Memory-Based, Kernel Approximation & Interest/Emphasis (Ch. 9, §9.9–9.12).

Zero external dependencies (Python standard library only). Covers:
1. Memory-based local learning: 1-NN, Gaussian RBF Kernel Regression, and Locally Weighted Linear Regression.
2. Kernel Trick verification: primal linear ridge regression vs. dual kernel k(s, s') = x(s)^T x(s').
3. Example 9.4 (4-state shared-weight MRP): Uniform on-policy vs. Interest & Emphasis for MC and 2-step TD.
4. Exercises 9.7 & 9.8: Logistic value unit trained with Squared Error vs. Cross-Entropy loss.

Run:
    python3 day-30-ch09-memory-kernel-interest-emphasis.py
"""

import math
import random


def solve_linear(A, b):
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        diag = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= diag
        for r in range(n):
            if r != col:
                f = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= f * M[col][j]
    return [M[i][n] for i in range(n)]


# ---------------------------------------------------------------------------
# 1. Memory-Based & Kernel Regression (§9.9–9.10)
# ---------------------------------------------------------------------------
def true_value(s):
    return 1.5 + 1.25 * math.sin(0.68 * s - 0.5) + 0.16 * (s - 5.0)


def predict_1nn(query, s_mem, g_mem):
    best_i = min(range(len(s_mem)), key=lambda i: abs(s_mem[i] - query))
    return g_mem[best_i]


def predict_rbf_kernel(query, s_mem, g_mem, sigma=1.0):
    ws = [math.exp(-((query - sp) ** 2) / (2.0 * sigma * sigma)) for sp in s_mem]
    return sum(w * g for w, g in zip(ws, g_mem)) / (sum(ws) + 1e-12)


def predict_lwr(query, s_mem, g_mem, sigma=1.0):
    """Locally weighted linear regression around query state."""
    sw = sx = sy = sxx = sxy = 0.0
    for sp, g in zip(s_mem, g_mem):
        w = math.exp(-((query - sp) ** 2) / (2.0 * sigma * sigma)) + 1e-9
        dx = sp - query
        sw += w
        sx += w * dx
        sy += w * g
        sxx += w * dx * dx
        sxy += w * dx * g
    det = sw * (sxx + 1e-6) - sx * sx
    return ((sxx + 1e-6) * sy - sx * sxy) / det


def demo_memory_and_kernels():
    rng = random.Random(7)
    s_mem = [0.5 + i * (9.0 / 15.0) for i in range(16)]
    g_mem = [true_value(s) + rng.gauss(0.0, 0.22) for s in s_mem]
    queries = [0.5 + i * 0.1 for i in range(91)]
    y_true = [true_value(q) for q in queries]

    def rmse(fn):
        return math.sqrt(sum((fn(q) - yt) ** 2 for q, yt in zip(queries, y_true)) / len(queries))

    print("=== 1. Memory-Based & Kernel Regression (RMSE across 91 queries) ===")
    print(f"  Nearest Neighbor (1-NN):            {rmse(lambda q: predict_1nn(q, s_mem, g_mem)):.4f}")
    print(f"  Gaussian RBF Kernel (sigma=0.6):    {rmse(lambda q: predict_rbf_kernel(q, s_mem, g_mem, 0.6)):.4f}")
    print(f"  Locally Weighted Reg (sigma=0.9):   {rmse(lambda q: predict_lwr(q, s_mem, g_mem, 0.9)):.4f}")


# ---------------------------------------------------------------------------
# 2. Kernel Trick Equivalence: Primal Linear vs. Dual k(s, s') = x(s)^T x(s')
# ---------------------------------------------------------------------------
def demo_kernel_trick():
    rng = random.Random(42)
    s_train = [-1.0 + i * (2.0 / 11.0) for i in range(12)]
    y_train = [math.sin(2.2 * s) + rng.gauss(0.0, 0.05) for s in s_train]
    s_test = [-0.9 + i * 0.45 for i in range(5)]
    lam = 1e-2

    def phi(s):
        return [s ** p for p in range(5)]

    X = [phi(s) for s in s_train]
    X_test = [phi(s) for s in s_test]
    d = len(X[0])
    n = len(X)

    # Primal: (X^T X + lam I) w = X^T y
    XtX = [[sum(X[k][i] * X[k][j] for k in range(n)) + (lam if i == j else 0.0) for j in range(d)] for i in range(d)]
    Xty = [sum(X[k][i] * y_train[k] for k in range(n)) for i in range(d)]
    w_primal = solve_linear(XtX, Xty)
    pred_primal = [sum(xt[j] * w_primal[j] for j in range(d)) for xt in X_test]

    # Dual kernel: K_ij = k(s_i, s_j) = x(s_i)^T x(s_j)
    K = [[sum(X[i][m] * X[j][m] for m in range(d)) + (lam if i == j else 0.0) for j in range(n)] for i in range(n)]
    alpha = solve_linear(K, y_train)
    pred_dual = [
        sum(sum(xt[m] * X[j][m] for m in range(d)) * alpha[j] for j in range(n))
        for xt in X_test
    ]

    max_diff = max(abs(a - b) for a, b in zip(pred_primal, pred_dual))
    print("\n=== 2. Kernel Trick Verification (Eq. 9.24) ===")
    print(f"  Max |Primal Linear - Dual Kernel| across test states: {max_diff:.2e}")


# ---------------------------------------------------------------------------
# 3. Example 9.4: Interest & Emphasis on 4-State Shared-Weight MRP (§9.11)
# ---------------------------------------------------------------------------
def run_example_9_4(n=2, use_emphasis=True, episodes=3000, alpha=0.04, gamma=1.0):
    w = [0.0, 0.0]
    idx = [0, 0, 1, 1]              # S0, S1 share w[0]; S2, S3 share w[1]
    interest = [1.0, 0.0, 0.0, 0.0]

    for _ in range(episodes):
        if not use_emphasis:
            M = [1.0, 1.0, 1.0, 1.0]
        elif n >= 4:
            M = list(interest)      # Monte Carlo case: M_t = I_t
        else:
            M = [0.0] * 4
            for t in range(4):
                M[t] = interest[t] + ((gamma ** n) * M[t - n] if t >= n else 0.0)

        w_snap = w[:]
        for t in range(4):
            h = min(t + n, 4)
            G = sum((gamma ** (k - t)) * 1.0 for k in range(t, h))
            if h < 4:
                G += (gamma ** n) * w_snap[idx[h]]
            w[idx[t]] += alpha * M[t] * (G - w_snap[idx[t]])
    return w


def demo_example_9_4():
    print("\n=== 3. Example 9.4: Interest & Emphasis (True v_pi = [4, 3, 2, 1]) ===")
    for label, n, emph in [
        ("Gradient MC   (uniform) ", 4, False),
        ("Gradient MC   (emphasis)", 4, True),
        ("2-step TD     (uniform) ", 2, False),
        ("2-step TD     (emphasis)", 2, True),
    ]:
        w = run_example_9_4(n=n, use_emphasis=emph)
        print(f"  {label} -> w = ({w[0]:.3f}, {w[1]:.3f}) | v_hat(S0) error = {abs(4.0 - w[0]):.4f}")


# ---------------------------------------------------------------------------
# 4. Exercises 9.7 & 9.8: Logistic Unit (Squared Error vs. Cross-Entropy)
# ---------------------------------------------------------------------------
def demo_logistic_losses():
    """Compare recovery speed when a logistic value unit starts confidently wrong."""
    x = [1.0, 1.0]
    target = 1.0
    w_mse = [-2.5, -2.5]  # initial v_hat = sigmoid(-5) ≈ 0.0067 (saturated!)
    w_ce = w_mse[:]
    alpha = 0.25

    def sig(z):
        return 1.0 / (1.0 + math.exp(-z))

    for _ in range(40):
        v_m = sig(sum(a * b for a, b in zip(w_mse, x)))
        w_mse = [wi + alpha * (target - v_m) * v_m * (1.0 - v_m) * xi for wi, xi in zip(w_mse, x)]
        v_c = sig(sum(a * b for a, b in zip(w_ce, x)))
        w_ce = [wi + alpha * (target - v_c) * xi for wi, xi in zip(w_ce, x)]

    print("\n=== 4. Exercises 9.7 & 9.8: Saturated Logistic Recovery (40 steps) ===")
    print(f"  Squared-error v_hat:  {sig(sum(a * b for a, b in zip(w_mse, x))):.4f}  (vanishing gradient stall)")
    print(f"  Cross-entropy v_hat:  {sig(sum(a * b for a, b in zip(w_ce, x))):.4f}  (rapid recovery, no v(1-v) factor)")


if __name__ == "__main__":
    demo_memory_and_kernels()
    demo_kernel_trick()
    demo_example_9_4()
    demo_logistic_losses()
