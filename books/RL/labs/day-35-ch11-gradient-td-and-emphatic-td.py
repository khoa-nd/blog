#!/usr/bin/env python3
"""Day 35 Hands-On Lab: Gradient-TD (GTD2, TDC), Emphatic-TD & Variance Reduction
Sutton & Barto, Reinforcement Learning: An Introduction (2nd Ed.), Ch. 11 (§11.7-11.10)

Zero external dependencies (Python standard library only).
Compares on Baird's 7-state off-policy counterexample (gamma = 0.99):
  1. Semi-Gradient Off-Policy TD(0)       -> diverges (Deadly Triad)
  2. GTD2 (stochastic)                    -> O(d) true SGD on PBE, converges
  3. TDC / GTD(0) (expected & stochastic) -> matches Figure 11.5 (alpha=0.005, beta=0.05)
  4. Emphatic-TD(0) (expected & sample)   -> matches Figure 11.6 (alpha=0.03) & shows high variance
  5. Polyak-Ruppert iterate averaging     -> variance reduction on stochastic TDC

Run:
  python3 day-35-ch11-gradient-td-and-emphatic-td.py
"""
from __future__ import annotations
import math
import random

# ---------------------------------------------------------------------------
# Baird's 7-state counterexample (Sutton & Barto §11.2, §11.7-11.8)
# States 0..5: upper states, v_hat(s) = 2*w[s] + w[7]
# State  6   : lower state 7, v_hat(6) = w[6] + 2*w[7]
# Behavior b : dashed (prob 6/7 -> uniform 0..5), solid (prob 1/7 -> state 6)
# Target  pi : always solid (-> state 6), reward = 0 everywhere, gamma = 0.99
# ---------------------------------------------------------------------------
NUM_STATES = 7
DIM = 8
GAMMA = 0.99
MU = 1.0 / NUM_STATES

X: list[list[float]] = []
for i in range(6):
    row = [0.0] * DIM
    row[i] = 2.0
    row[7] = 1.0
    X.append(row)
row6 = [0.0] * DIM
row6[6] = 1.0
row6[7] = 2.0
X.append(row6)

W_INIT = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 10.0, 1.0]


def dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def state_values(w: list[float]) -> list[float]:
    return [dot(X[s], w) for s in range(NUM_STATES)]


def rms_ve(w: list[float]) -> float:
    """Root Mean Squared Value Error sqrt(VE(w)) since true v_pi = 0."""
    v = state_values(w)
    return math.sqrt(MU * sum(val * val for val in v))


def solve_linear_system(A: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for small d x d systems."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[pivot] = M[pivot], M[col]
        if abs(M[col][col]) < 1e-12:
            continue
        for r in range(col + 1, n):
            factor = M[r][col] / M[col][col]
            for c in range(col, n + 1):
                M[r][c] -= factor * M[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        if abs(M[r][r]) < 1e-12:
            x[r] = 0.0
        else:
            x[r] = (M[r][n] - sum(M[r][c] * x[c] for c in range(r + 1, n))) / M[r][r]
    return x


def rms_pbe(w: list[float]) -> float:
    """Root Mean Squared Projected Bellman Error sqrt(PBE(w)) (Eq. 11.22, 11.26)."""
    v = state_values(w)
    bellman_err = [GAMMA * v[6] - v[s] for s in range(NUM_STATES)]
    # Solve (X^T D X) u = X^T D delta_bar  (ridge 1e-10 handles 1D nullspace of X)
    A = [[0.0] * DIM for _ in range(DIM)]
    rhs = [0.0] * DIM
    for s in range(NUM_STATES):
        for i in range(DIM):
            rhs[i] += MU * X[s][i] * bellman_err[s]
            for j in range(DIM):
                A[i][j] += MU * X[s][i] * X[s][j]
    for i in range(DIM):
        A[i][i] += 1e-10
    u = solve_linear_system(A, rhs)
    pbe = max(0.0, dot(rhs, u))
    return math.sqrt(pbe)


def sample_step(rng: random.Random) -> tuple[int, float]:
    """Sample next state and importance ratio rho under behavior policy b."""
    if rng.random() < 1.0 / 7.0:
        return 6, 7.0  # solid action -> state 6, rho = 1 / (1/7) = 7
    return rng.randrange(0, 6), 0.0  # dashed action -> upper state, rho = 0


# ---------------------------------------------------------------------------
# 1. Expected Semi-Gradient TD(0) — diverges
# ---------------------------------------------------------------------------
def run_expected_semi_gradient(sweeps: int = 1000, alpha: float = 0.01) -> list[float]:
    w = W_INIT[:]
    for _ in range(sweeps):
        v = state_values(w)
        dw = [0.0] * DIM
        for s in range(NUM_STATES):
            delta = GAMMA * v[6] - v[s]
            for i in range(DIM):
                dw[i] += MU * delta * X[s][i]
        for i in range(DIM):
            w[i] += alpha * dw[i]
    return w


# ---------------------------------------------------------------------------
# 2. TDC / GTD(0) — Expected & Stochastic (Figure 11.5)
# ---------------------------------------------------------------------------
def run_expected_tdc(
    sweeps: int = 1000, alpha: float = 0.005, beta: float = 0.05
) -> tuple[list[float], list[float]]:
    """Synchronous expected TDC updates (Figure 11.5 right)."""
    w = W_INIT[:]
    v_aux = [0.0] * DIM
    for _ in range(sweeps):
        vals = state_values(w)
        dw = [0.0] * DIM
        dv = [0.0] * DIM
        for s in range(NUM_STATES):
            delta = GAMMA * vals[6] - vals[s]
            xv = dot(X[s], v_aux)
            for i in range(DIM):
                dw[i] += MU * (delta * X[s][i] - GAMMA * X[6][i] * xv)
                dv[i] += MU * (delta - xv) * X[s][i]
        for i in range(DIM):
            w[i] += alpha * dw[i]
            v_aux[i] += beta * dv[i]
    return w, v_aux


def run_stochastic_tdc(
    steps: int = 1000,
    alpha: float = 0.005,
    beta: float = 0.05,
    seed: int = 7,
    use_gtd2: bool = False,
) -> tuple[list[float], list[float]]:
    """Online O(d) stochastic TDC (or GTD2) + Polyak-Ruppert averaged weights."""
    rng = random.Random(seed)
    w = W_INIT[:]
    v_aux = [0.0] * DIM
    w_sum = [0.0] * DIM
    avg_start = steps // 2
    s = rng.randrange(0, NUM_STATES)

    for t in range(steps):
        s_next, rho = sample_step(rng)
        xs = X[s]
        xn = X[s_next]
        delta = GAMMA * dot(w, xn) - dot(w, xs)
        xv = dot(xs, v_aux)  # scalar first -> O(d)!

        if rho > 0.0:
            if use_gtd2:
                # GTD2: w <- w + alpha * rho * (x_t - gamma * x_{t+1}) * (x_t^T v_t)
                for i in range(DIM):
                    w[i] += alpha * rho * (xs[i] - GAMMA * xn[i]) * xv
            else:
                # TDC: w <- w + alpha * rho * (delta * x_t - gamma * x_{t+1} * (x_t^T v_t))
                for i in range(DIM):
                    w[i] += alpha * rho * (delta * xs[i] - GAMMA * xn[i] * xv)
            # Secondary LMS update: v <- v + beta * rho * (delta - x_t^T v_t) * x_t
            for i in range(DIM):
                v_aux[i] += beta * rho * (delta - xv) * xs[i]

        if t >= avg_start:
            for i in range(DIM):
                w_sum[i] += w[i]
        s = s_next

    n_avg = steps - avg_start
    w_avg = [val / n_avg for val in w_sum]
    return w, w_avg


# ---------------------------------------------------------------------------
# 3. Emphatic-TD(0) — Expected (Figure 11.6) & Stochastic
# ---------------------------------------------------------------------------
def run_expected_emphatic_td(sweeps: int = 1000, alpha: float = 0.03) -> list[float]:
    """Synchronous expected one-step Emphatic-TD (Figure 11.6, I_t = 1)."""
    w = W_INIT[:]
    # Expected emphasis across states (I_t = 1):
    # Arriving at upper state (0..5) implies dashed (rho=0) -> M_t = 1.
    # Arriving at lower state (6) implies solid (rho=7) from any state -> M_t = 1 + gamma*7*mean(M).
    m_avg = 0.0
    for _ in range(sweeps):
        vals = state_values(w)
        m_upper = 1.0
        m_lower = 1.0 + GAMMA * 7.0 * m_avg
        dw = [0.0] * DIM
        for s in range(NUM_STATES):
            delta = GAMMA * vals[6] - vals[s]
            m_s = m_upper if s < 6 else m_lower
            for i in range(DIM):
                dw[i] += MU * m_s * delta * X[s][i]
        for i in range(DIM):
            w[i] += alpha * dw[i]
        m_avg = (6.0 * m_upper + m_lower) / 7.0
        if not all(math.isfinite(x) for x in w) or max(abs(x) for x in w) > 1e6:
            break
    return w


def run_stochastic_emphatic_td(
    steps: int = 1000, alpha: float = 0.001, seed: int = 7
) -> tuple[list[float], float]:
    """Online one-step Emphatic-TD; tracks max emphasis spike M_t * rho_t."""
    rng = random.Random(seed)
    w = W_INIT[:]
    s = rng.randrange(0, NUM_STATES)
    m_t = 0.0
    rho_prev = 0.0
    max_mult = 0.0

    for _ in range(steps):
        m_t = GAMMA * rho_prev * m_t + 1.0  # I_t = 1
        s_next, rho = sample_step(rng)
        mult = m_t * rho
        if mult > max_mult:
            max_mult = mult
        if rho > 0.0:
            delta = GAMMA * dot(w, X[s_next]) - dot(w, X[s])
            for i in range(DIM):
                w[i] += alpha * mult * delta * X[s][i]
        rho_prev = rho
        s = s_next
        if not all(math.isfinite(x) for x in w) or max(abs(x) for x in w) > 1e6:
            break
    return w, max_mult


def main() -> None:
    print("=== Baird's 7-State Counterexample (gamma=0.99, 1000 steps/sweeps) ===\n")
    print(f"Initial weights w0 : sqrt(VE)={rms_ve(W_INIT):.3f}, sqrt(PBE)={rms_pbe(W_INIT):.3f}\n")

    w_semi = run_expected_semi_gradient(sweeps=1000, alpha=0.01)
    print("1. Expected Semi-Gradient TD(0) [alpha=0.01]:")
    print(f"   sqrt(VE)={rms_ve(w_semi):.2f} (DIVERGES!), w7={w_semi[6]:.1f}, w8={w_semi[7]:.1f}\n")

    w_tdc_exp, _ = run_expected_tdc(sweeps=1000, alpha=0.005, beta=0.05)
    print("2. Expected TDC [alpha=0.005, beta=0.05] (Fig. 11.5 right):")
    print(
        f"   sqrt(VE)={rms_ve(w_tdc_exp):.3f}, sqrt(PBE)={rms_pbe(w_tdc_exp):.5f} | "
        f"w1={w_tdc_exp[0]:.2f}, w7={w_tdc_exp[6]:.2f}, w8={w_tdc_exp[7]:.2f}\n"
    )

    w_tdc, w_tdc_pr = run_stochastic_tdc(steps=1000, alpha=0.005, beta=0.05, seed=7)
    w_gtd2, _ = run_stochastic_tdc(steps=1000, alpha=0.005, beta=0.05, seed=7, use_gtd2=True)
    print("3. Stochastic TDC vs. GTD2 [alpha=0.005, beta=0.05, 1000 steps]:")
    print(f"   TDC final    : sqrt(VE)={rms_ve(w_tdc):.3f}, sqrt(PBE)={rms_pbe(w_tdc):.4f}")
    print(f"   TDC PolyakAvg: sqrt(VE)={rms_ve(w_tdc_pr):.3f}, sqrt(PBE)={rms_pbe(w_tdc_pr):.4f}")
    print(f"   GTD2 final   : sqrt(VE)={rms_ve(w_gtd2):.3f}, sqrt(PBE)={rms_pbe(w_gtd2):.4f}\n")

    w_emp_exp = run_expected_emphatic_td(sweeps=1000, alpha=0.03)
    print("4. Expected Emphatic-TD(0) [alpha=0.03]:")
    print(
        f"   sqrt(VE)={rms_ve(w_emp_exp):.5f}, sqrt(PBE)={rms_pbe(w_emp_exp):.5f} | "
        f"w1={w_emp_exp[0]:.2f}, w7={w_emp_exp[6]:.2f}, w8={w_emp_exp[7]:.2f}\n"
    )

    print("5. Stochastic Emphatic-TD(0) [alpha=0.001] variance across 5 seeds:")
    for seed in range(1, 6):
        w_e, max_m = run_stochastic_emphatic_td(steps=1000, alpha=0.001, seed=seed)
        ve = rms_ve(w_e) if all(math.isfinite(x) for x in w_e) else float("inf")
        print(f"   seed={seed}: max(M_t * rho_t) = {max_m:8.1f} | sqrt(VE) = {ve:.3f}")


if __name__ == "__main__":
    main()
