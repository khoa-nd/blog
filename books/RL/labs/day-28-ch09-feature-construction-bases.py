#!/usr/bin/env python3
"""Day 28 Hands-On Lab: Feature Construction for Linear Methods (Sutton & Barto §9.5).

Zero-dependency Python experiments reproducing key results from §9.5:
  1. 1000-State Random Walk: Polynomial vs. Fourier Cosine vs. Tile Coding (Figs. 9.5 & 9.10)
  2. Example 9.3: Coarse Coding Width (Narrow vs. Broad) on a 1D Square Wave (Fig. 9.8)
  3. 2D Tile Coding Offset Isotropy: Uniform (1, 1) vs. Asymmetric (1, 3) (Fig. 9.11)
  4. Quick programmatic checks for Exercises 9.2, 9.3, and 9.4.
"""

import math
import random


# ---------------------------------------------------------------------------
# 1. Exact True Values for the 1000-State Random Walk (Example 9.1 / §9.5)
# ---------------------------------------------------------------------------
def compute_true_random_walk_values(n_states=1000, max_step=100, tol=1e-7):
    """Iterative dynamic programming for exact v_pi(s) on the 1000-state random walk."""
    v = [0.0] * (n_states + 1)  # 1-indexed
    for _ in range(400):
        delta = 0.0
        new_v = [0.0] * (n_states + 1)
        for s in range(1, n_states + 1):
            total = 0.0
            for step in range(1, max_step + 1):
                left = s - step
                right = s + step
                total += (-1.0 if left <= 0 else v[left])
                total += (1.0 if right > n_states else v[right])
            val = total / (2.0 * max_step)
            delta = max(delta, abs(val - v[s]))
            new_v[s] = val
        v = new_v
        if delta < tol:
            break
    return v


def generate_rw_episode(rng, n_states=1000, max_step=100):
    """Generate one episode of the 1000-state random walk starting at state 500."""
    s = n_states // 2
    traj = []
    while 1 <= s <= n_states:
        traj.append(s)
        jump = rng.randint(1, max_step)
        s = s - jump if rng.random() < 0.5 else s + jump
    reward = -1.0 if s <= 0 else 1.0
    return traj, reward


def poly_features(s_norm, order):
    """Order-n 1D polynomial basis: [1, s, s^2, ..., s^n] (Eq. 9.17)."""
    return [s_norm ** i for i in range(order + 1)]


def fourier_features(s_norm, order):
    """Order-n 1D Fourier cosine basis: [cos(0), cos(pi*s), ..., cos(n*pi*s)] (Eq. 9.18)."""
    return [math.cos(i * math.pi * s_norm) for i in range(order + 1)]


def tile_indices_1d(s, n_tilings=50, tile_width=200.0, offset_step=4.0):
    """Return active (tiling_idx, tile_idx) keys for 1D offset tile coding."""
    active = []
    for t in range(n_tilings):
        shifted = s + t * offset_step
        tile = int(math.floor(shifted / tile_width))
        active.append((t, tile))
    return active


def run_rw_comparison(true_v, episodes=800, seed=7):
    """Compare Gradient MC with Polynomial(5), Fourier(5), Single Tiling, and 50 Tilings."""
    rng = random.Random(seed)
    order = 5
    w_poly = [0.0] * (order + 1)
    w_four = [0.0] * (order + 1)
    w_agg = {}   # 1 tiling (state aggregation, width 200)
    w_tile = {}  # 50 tilings (width 200, offset 4)

    alpha_poly = 0.0006
    alpha_four = 0.0018  # scaled per-feature by 1 / max(1, i)
    alpha_agg = 0.003
    alpha_tile = 0.003 / 50.0

    for _ in range(episodes):
        traj, g_ret = generate_rw_episode(rng)
        for s in traj:
            sn = s / 1000.0
            # Polynomial update
            xp = poly_features(sn, order)
            err_p = g_ret - sum(wi * xi for wi, xi in zip(w_poly, xp))
            for i in range(order + 1):
                w_poly[i] += alpha_poly * err_p * xp[i]

            # Fourier update with Konidaris et al. per-feature step-size scaling
            xf = fourier_features(sn, order)
            err_f = g_ret - sum(wi * xi for wi, xi in zip(w_four, xf))
            for i in range(order + 1):
                step_i = alpha_four / (i if i > 0 else 1.0)
                w_four[i] += step_i * err_f * xf[i]

            # State aggregation (1 tiling of width 200)
            k_agg = (0, (s - 1) // 200)
            v_agg = w_agg.get(k_agg, 0.0)
            w_agg[k_agg] = v_agg + alpha_agg * (g_ret - v_agg)

            # Tile coding (50 tilings of width 200, offset by 4 states)
            keys = tile_indices_1d(s, n_tilings=50, tile_width=200.0, offset_step=4.0)
            v_tile = sum(w_tile.get(k, 0.0) for k in keys)
            err_t = g_ret - v_tile
            for k in keys:
                w_tile[k] = w_tile.get(k, 0.0) + alpha_tile * err_t

    def rms_error(pred_fn):
        mse = sum((pred_fn(s) - true_v[s]) ** 2 for s in range(1, 1001)) / 1000.0
        return math.sqrt(mse)

    return {
        "Polynomial (order 5)": rms_error(
            lambda s: sum(w * x for w, x in zip(w_poly, poly_features(s / 1000.0, order)))
        ),
        "Fourier Cosine (order 5)": rms_error(
            lambda s: sum(w * x for w, x in zip(w_four, fourier_features(s / 1000.0, order)))
        ),
        "State Aggregation (1 tiling)": rms_error(
            lambda s: w_agg.get((0, (s - 1) // 200), 0.0)
        ),
        "Tile Coding (50 tilings)": rms_error(
            lambda s: sum(w_tile.get(k, 0.0) for k in tile_indices_1d(s))
        ),
    }


# ---------------------------------------------------------------------------
# 2. Example 9.3: Coarseness of Coarse Coding on a 1D Square Wave
# ---------------------------------------------------------------------------
def coarse_coding_square_wave(width, n_features=50, checkpoints=(10, 160, 2560), seed=42):
    """Train 1D overlapping interval features on a square wave over [0, 2]."""
    rng = random.Random(seed)
    centers = [2.0 * i / (n_features - 1) for i in range(n_features)]
    w = [0.0] * n_features
    target = lambda x: 1.0 if 0.5 <= x <= 1.5 else 0.0

    def active_ids(x):
        half = width / 2.0
        return [i for i, c in enumerate(centers) if abs(x - c) <= half]

    def eval_rms():
        grid = [2.0 * i / 200.0 for i in range(201)]
        mse = 0.0
        for x in grid:
            pred = sum(w[i] for i in active_ids(x))
            mse += (pred - target(x)) ** 2
        return math.sqrt(mse / len(grid))

    scores = {}
    max_steps = max(checkpoints)
    for step in range(1, max_steps + 1):
        x = rng.uniform(0.0, 2.0)
        act = active_ids(x)
        if act:
            pred = sum(w[i] for i in act)
            alpha = 0.2 / len(act)  # Sutton & Barto Example 9.3: alpha = 0.2 / n
            err = target(x) - pred
            for i in act:
                w[i] += alpha * err
        if step in checkpoints:
            scores[step] = eval_rms()
    return scores


# ---------------------------------------------------------------------------
# 3. Figure 9.11: Uniform (1, 1) vs. Asymmetric (1, 3) 2D Tile Offset Isotropy
# ---------------------------------------------------------------------------
def measure_offset_anisotropy(displacement, n_tilings=8, tile_w=1.0):
    """Compare diagonal (+1,+1) vs anti-diagonal (+1,-1) overlap correlation."""
    def active_set(x, y):
        act = set()
        for t in range(n_tilings):
            ox = (t * displacement[0] * tile_w) / n_tilings
            oy = (t * displacement[1] * tile_w) / n_tilings
            act.add((t, int(math.floor((x + ox) / tile_w)), int(math.floor((y + oy) / tile_w))))
        return act

    gaps = []
    step = tile_w / n_tilings
    delta = 0.38 * tile_w
    for ix in range(n_tilings):
        for iy in range(n_tilings):
            cx = (ix + 0.5) * step
            cy = (iy + 0.5) * step
            base = active_set(cx, cy)
            d_ov = len(base & active_set(cx + delta, cy + delta)) / n_tilings
            a_ov = len(base & active_set(cx + delta, cy - delta)) / n_tilings
            gaps.append(abs(d_ov - a_ov))

    mean_gap = sum(gaps) / len(gaps)
    max_gap = max(gaps)
    return mean_gap, max_gap


if __name__ == "__main__":
    print("=== 1. 1000-State Random Walk: Feature Basis Benchmark (800 episodes) ===")
    true_v = compute_true_random_walk_values()
    rw_results = run_rw_comparison(true_v, episodes=800)
    for name, err in rw_results.items():
        print(f"  {name:<30s} -> RMS Value Error = {err:.4f}")

    print("\n=== 2. Example 9.3: Coarse Coding Width vs. Asymptotic Acuity (Square Wave) ===")
    for label, width in [("Narrow (w=0.10)", 0.10), ("Medium (w=0.35)", 0.35), ("Broad  (w=0.80)", 0.80)]:
        res = coarse_coding_square_wave(width)
        row = " | ".join(f"N={k:4d}: {v:.3f}" for k, v in res.items())
        print(f"  {label} -> {row}")

    print("\n=== 3. Figure 9.11: 2D Tile Coding Offset Isotropy (8 tilings) ===")
    for label, disp in [("Uniform    (1, 1)", (1, 1)), ("Asymmetric (1, 3)", (1, 3))]:
        mean_gap, max_gap = measure_offset_anisotropy(disp)
        print(f"  {label} -> mean |diag - anti|={mean_gap:.3f}, max={max_gap:.3f}")

    print("\n=== 4. Exercises 9.2 & 9.3 Check ===")
    k, n = 2, 2
    exponents = [(c1, c2) for c1 in range(n + 1) for c2 in range(n + 1)]
    print(f"  Order n={n}, dim k={k} -> (n+1)^k = {(n+1)**k} features: {exponents}")
