#!/usr/bin/env python3
"""
Day 21 Lab — Trajectory Generation: Paths, Polynomials, Trapezoids & SLERP
Synthesizes Modern Robotics §9.1–9.3 (Lynch & Park) & RVC §3.1, §7.4 (Peter Corke).
Zero external dependencies (pure Python stdlib) so it runs anywhere out of the box.

Run:
    python3 day-21-p04-trajectory-generation-paths-time-scaling.py
"""
import math


# ---------------------------------------------------------------------------
# TINY PURE-PYTHON LINEAR ALGEBRA HELPERS (3D / 4x4)
# ---------------------------------------------------------------------------
def matmul(A, B):
    n, k, m = len(A), len(B), len(B[0])
    return [[sum(A[i][p] * B[p][j] for p in range(k)) for j in range(m)] for i in range(n)]


def matvec(A, v):
    return [sum(A[i][j] * v[j] for j in range(len(v))) for i in range(len(A))]


def transpose(A):
    return [[A[j][i] for j in range(len(A))] for i in range(len(A[0]))]


def eye(n):
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def mat_add(A, B, scale_b=1.0):
    return [[A[i][j] + scale_b * B[i][j] for j in range(len(A[0]))] for i in range(len(A))]


def frob_norm(A):
    return math.sqrt(sum(v * v for row in A for v in row))


def vec_norm(v):
    return math.sqrt(sum(x * x for x in v))


def vec_dot(u, v):
    return sum(a * b for a, b in zip(u, v))


# ---------------------------------------------------------------------------
# 1. TIME SCALING PROFILES s(t) in [0, 1] FOR t in [0, T] (MR §9.2.2, RVC §3.1.1)
# ---------------------------------------------------------------------------
def cubic_time_scaling(t: float, T: float):
    """Third-order polynomial matching s(0)=0, s'(0)=0, s(T)=1, s'(T)=0."""
    u = t / T
    s = 3.0 * u**2 - 2.0 * u**3
    sd = (6.0 * u - 6.0 * u**2) / T
    sdd = (6.0 - 12.0 * u) / (T**2)
    sddd = -12.0 / (T**3)
    return s, sd, sdd, sddd


def quintic_time_scaling(t: float, T: float):
    """Fifth-order polynomial (RVC tpoly) adding s''(0)=s''(T)=0 -> finite jerk."""
    u = t / T
    s = 10.0 * u**3 - 15.0 * u**4 + 6.0 * u**5
    sd = (30.0 * u**2 - 60.0 * u**3 + 30.0 * u**4) / T
    sdd = (60.0 * u - 180.0 * u**2 + 120.0 * u**3) / (T**2)
    sddd = (60.0 - 360.0 * u + 360.0 * u**2) / (T**3)
    return s, sd, sdd, sddd


def trapezoidal_time_scaling(t: float, T: float, v: float):
    """
    Trapezoidal / LSPB profile given cruise velocity v and duration T.
    Feasibility condition (MR §9.2.2.2): 1 < v*T <= 2.
    """
    if not (1.0 < v * T <= 2.0):
        raise ValueError(f"Require 1 < v*T <= 2 for 3-phase trapezoid; got v*T = {v*T:.3f}")
    a = (v**2) / (v * T - 1.0)
    ta = v / a
    if t <= ta:
        return 0.5 * a * t**2, a * t, a, 0.0
    if t <= T - ta:
        return v * t - (v**2) / (2.0 * a), v, 0.0, 0.0
    dt = T - t
    s = (2.0 * a * v * T - 2.0 * v**2 - (a**2) * (t - T) ** 2) / (2.0 * a)
    return s, a * dt, -a, 0.0


def scurve_time_scaling(t: float, T: float, frac_j: float = 0.15, frac_a: float = 0.25):
    """
    Symmetric 7-stage S-curve with bounded jerk J (MR §9.2.2.3).
    """
    tj = frac_j * T
    ta = max(0.0, (frac_a - frac_j) * T)
    t1 = tj
    t2 = t1 + ta
    t3 = t2 + tj
    tc = T - 2.0 * t3
    if tc < -1e-12:
        raise ValueError("Stage fractions exceed total duration T")
    t4 = t3 + max(0.0, tc)
    t5 = t4 + tj
    t6 = t5 + ta
    J = 1.0 / (tj * (tj + ta) * (T - t3))
    stages = [
        (0.0, t1, +J),
        (t1, t2, 0.0),
        (t2, t3, -J),
        (t3, t4, 0.0),
        (t4, t5, -J),
        (t5, t6, 0.0),
        (t6, T, +J),
    ]
    s, sd, sdd = 0.0, 0.0, 0.0
    j_cur = 0.0
    for ts, te, j_val in stages:
        if t <= ts:
            break
        dt = min(t, te) - ts
        s = s + sd * dt + 0.5 * sdd * dt**2 + (1.0 / 6.0) * j_val * dt**3
        sd = sd + sdd * dt + 0.5 * j_val * dt**2
        sdd = sdd + j_val * dt
        j_cur = j_val
        if t <= te:
            break
    return s, sd, sdd, j_cur


# ---------------------------------------------------------------------------
# 2. SO(3) / SE(3) EXPONENTIAL, LOGARITHM & QUATERNION SLERP (MR §9.2.1, RVC §3.1.4)
# ---------------------------------------------------------------------------
def skew(w):
    return [
        [0.0, -w[2], w[1]],
        [w[2], 0.0, -w[0]],
        [-w[1], w[0], 0.0],
    ]


def so3_exp(w_theta):
    theta = vec_norm(w_theta)
    if theta < 1e-12:
        return eye(3)
    W = skew([c / theta for c in w_theta])
    W2 = matmul(W, W)
    return mat_add(mat_add(eye(3), W, math.sin(theta)), W2, 1.0 - math.cos(theta))


def so3_log(R):
    tr = R[0][0] + R[1][1] + R[2][2]
    cos_th = max(-1.0, min(1.0, 0.5 * (tr - 1.0)))
    theta = math.acos(cos_th)
    if theta < 1e-12:
        return [0.0, 0.0, 0.0]
    if abs(theta - math.pi) < 1e-6:
        diag = [R[0][0], R[1][1], R[2][2]]
        k = max(range(3), key=lambda i: diag[i])
        w = [0.0, 0.0, 0.0]
        w[k] = math.sqrt(max(0.0, (diag[k] + 1.0) / 2.0))
        for j in range(3):
            if j != k:
                w[j] = R[k][j] / (2.0 * w[k])
        return [c * theta for c in w]
    factor = theta / (2.0 * math.sin(theta))
    return [
        factor * (R[2][1] - R[1][2]),
        factor * (R[0][2] - R[2][0]),
        factor * (R[1][0] - R[0][1]),
    ]


def rot_to_quat(R):
    """Convert R in SO(3) to unit quaternion q = [w, x, y, z] on S^3."""
    tr = R[0][0] + R[1][1] + R[2][2]
    if tr > 0.0:
        S = math.sqrt(tr + 1.0) * 2.0
        q = [0.25 * S, (R[2][1] - R[1][2]) / S, (R[0][2] - R[2][0]) / S, (R[1][0] - R[0][1]) / S]
    elif R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        S = math.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2]) * 2.0
        q = [(R[2][1] - R[1][2]) / S, 0.25 * S, (R[0][1] + R[1][0]) / S, (R[0][2] + R[2][0]) / S]
    elif R[1][1] > R[2][2]:
        S = math.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2]) * 2.0
        q = [(R[0][2] - R[2][0]) / S, (R[0][1] + R[1][0]) / S, 0.25 * S, (R[1][2] + R[2][1]) / S]
    else:
        S = math.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1]) * 2.0
        q = [(R[1][0] - R[0][1]) / S, (R[0][2] + R[2][0]) / S, (R[1][2] + R[2][1]) / S, 0.25 * S]
    n = vec_norm(q)
    return [c / n for c in q]


def quat_to_rot(q):
    n = vec_norm(q)
    w, x, y, z = [c / n for c in q]
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
    ]


def slerp(q0, q1, s: float):
    """Spherical Linear Interpolation (SLERP) along shortest great-circle arc on S^3."""
    dot = vec_dot(q0, q1)
    if dot < 0.0:
        q1 = [-c for c in q1]
        dot = -dot
    dot = min(1.0, dot)
    if dot > 1.0 - 1e-10:
        q = [(1.0 - s) * a + s * b for a, b in zip(q0, q1)]
        n = vec_norm(q)
        return [c / n for c in q]
    omega = math.acos(dot)
    c0 = math.sin((1.0 - s) * omega) / math.sin(omega)
    c1 = math.sin(s * omega) / math.sin(omega)
    return [c0 * a + c1 * b for a, b in zip(q0, q1)]


def se3_inv(R, p):
    Rt = transpose(R)
    neg_Rtp = [-x for x in matvec(Rt, p)]
    return Rt, neg_Rtp


def se3_mul(R1, p1, R2, p2):
    R = matmul(R1, R2)
    Rp2 = matvec(R1, p2)
    p = [p1[i] + Rp2[i] for i in range(3)]
    return R, p


def se3_log(R, p):
    """Return (w_theta, v_theta) twist coordinates for T = (R, p) in SE(3)."""
    w_th = so3_log(R)
    th = vec_norm(w_th)
    if th < 1e-12:
        return [0.0, 0.0, 0.0], list(p)
    W = skew(w_th)
    W2 = matmul(W, W)
    c2 = (1.0 / (th * th)) - (1.0 + math.cos(th)) / (2.0 * th * math.sin(th))
    G_inv = mat_add(mat_add(eye(3), W, -0.5), W2, c2)
    return w_th, matvec(G_inv, p)


def se3_exp(w_th, v_th):
    """Return (R, p) = exp([S]theta) in SE(3)."""
    th = vec_norm(w_th)
    if th < 1e-12:
        return eye(3), list(v_th)
    R = so3_exp(w_th)
    W = skew(w_th)
    W2 = matmul(W, W)
    c1 = (1.0 - math.cos(th)) / (th * th)
    c2 = (th - math.sin(th)) / (th**3)
    G = mat_add(mat_add(eye(3), W, c1), W2, c2)
    return R, matvec(G, v_th)


def screw_pose_path(R0, p0, R1, p1, s: float):
    """MR Eq. (9.6): Constant-screw-axis interpolation in SE(3)."""
    R_inv, p_inv = se3_inv(R0, p0)
    R_rel, p_rel = se3_mul(R_inv, p_inv, R1, p1)
    w_th, v_th = se3_log(R_rel, p_rel)
    R_step, p_step = se3_exp([c * s for c in w_th], [c * s for c in v_th])
    return se3_mul(R0, p0, R_step, p_step)


def decoupled_pose_path(R0, p0, R1, p1, s: float):
    """MR Eq. (9.7)-(9.8) & RVC trinterp/ctraj: Straight-line p(s) + geodesic R(s)."""
    p = [p0[i] + s * (p1[i] - p0[i]) for i in range(3)]
    w_th = so3_log(matmul(transpose(R0), R1))
    R = matmul(R0, so3_exp([c * s for c in w_th]))
    return R, p


# ---------------------------------------------------------------------------
# 3. CUBIC VIA-POINT TRAJECTORY (MR §9.3, Eqs. 9.26–9.29)
# ---------------------------------------------------------------------------
def cubic_via_coeffs(b0, b1, bd0, bd1, dT):
    a0 = b0
    a1 = bd0
    a2 = (3.0 * b1 - 3.0 * b0 - 2.0 * bd0 * dT - bd1 * dT) / (dT**2)
    a3 = (2.0 * b0 + (bd0 + bd1) * dT - 2.0 * b1) / (dT**3)
    return a0, a1, a2, a3


def eval_cubic_via(times, points, vels, t):
    idx = 0
    for i in range(len(times) - 1):
        if t >= times[i]:
            idx = i
    dt = t - times[idx]
    dT = times[idx + 1] - times[idx]
    pos, vel, acc = [], [], []
    for d in range(len(points[0])):
        a0, a1, a2, a3 = cubic_via_coeffs(
            points[idx][d], points[idx + 1][d], vels[idx][d], vels[idx + 1][d], dT
        )
        pos.append(a0 + a1 * dt + a2 * dt**2 + a3 * dt**3)
        vel.append(a1 + 2.0 * a2 * dt + 3.0 * a3 * dt**2)
        acc.append(2.0 * a2 + 6.0 * a3 * dt)
    return pos, vel, acc


# ---------------------------------------------------------------------------
# MAIN VERIFICATION & NUMERICAL BENCHMARKS
# ---------------------------------------------------------------------------
def rotx(a):
    c, s = math.cos(a), math.sin(a)
    return [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]]


def roty(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]


def rotz(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def main():
    print("=" * 74)
    print("DAY 21 LAB: TRAJECTORY GENERATION — PATHS, TIME SCALING & SLERP")
    print("=" * 74)

    # 1. Compare Time Scaling Profiles over T = 2.0 s
    T = 2.0
    N = 2000
    ts = [T * i / N for i in range(N + 1)]
    profiles = {
        "Cubic (MR §9.2.2.1)": [cubic_time_scaling(t, T) for t in ts],
        "Quintic / tpoly (MR & RVC)": [quintic_time_scaling(t, T) for t in ts],
        "Trapezoid / LSPB (v=0.75)": [trapezoidal_time_scaling(t, T, v=0.75) for t in ts],
        "7-Stage S-Curve (MR §9.2.2.3)": [scurve_time_scaling(t, T) for t in ts],
    }
    print(f"\n[1] Time-Scaling Comparison (T = {T:.1f} s, s: 0 -> 1)")
    print(f"{'Profile':<30} {'s(T)':>6} {'v_max':>7} {'v_avg/v_max':>12} {'a_max':>7} {'a(0+)':>7}")
    print("-" * 74)
    for name, vals in profiles.items():
        s_end = vals[-1][0]
        v_max = max(v[1] for v in vals)
        v_eff = (1.0 / T) / v_max
        a_max = max(abs(v[2]) for v in vals)
        a_0 = vals[0][2]
        assert abs(s_end - 1.0) < 1e-6, f"{name} did not reach s(T)=1!"
        print(f"{name:<30} {s_end:6.3f} {v_max:7.3f} {v_eff*100:11.1f}% {a_max:7.3f} {a_0:7.3f}")

    # Verify analytical peak formulas from MR §9.2.2.1
    assert abs(cubic_time_scaling(T / 2, T)[1] - 3.0 / (2.0 * T)) < 1e-12
    assert abs(quintic_time_scaling(T / 2, T)[1] - 15.0 / (8.0 * T)) < 1e-12
    assert abs(quintic_time_scaling(0.0, T)[2]) < 1e-12
    assert abs(quintic_time_scaling(T, T)[2]) < 1e-12

    # 2. Equivalence of SO(3) Geodesic Exp-Log and Quaternion SLERP vs Naive Matrix Blend
    R0 = matmul(rotz(-1.0), roty(-1.0))  # RVC §3.1.4 example
    R1 = matmul(rotz(1.0), roty(1.0))
    q0, q1 = rot_to_quat(R0), rot_to_quat(R1)

    max_slerp_diff = 0.0
    for k in range(21):
        s = k / 20.0
        R_exp = matmul(R0, so3_exp([c * s for c in so3_log(matmul(transpose(R0), R1))]))
        R_slerp = quat_to_rot(slerp(q0, q1, s))
        diff = frob_norm(mat_add(R_exp, R_slerp, -1.0))
        max_slerp_diff = max(max_slerp_diff, diff)

    R_naive_mid = [[0.5 * R0[i][j] + 0.5 * R1[i][j] for j in range(3)] for i in range(3)]
    naive_ortho_err = frob_norm(mat_add(matmul(transpose(R_naive_mid), R_naive_mid), eye(3), -1.0))
    assert max_slerp_diff < 1e-12
    print("\n[2] 3D Orientation Interpolation (RVC §3.1.4: R0 = Rz(-1)Ry(-1) -> R1 = Rz(1)Ry(1))")
    print(f"    Max ||R_SLERP(s) - R0 exp(log(R0^T R1) s)||_F = {max_slerp_diff:.2e}  (exact geodesic match!)")
    print(f"    Naive linear blend (0.5 R0 + 0.5 R1) ||R^T R - I||_F = {naive_ortho_err:.4f} (NOT in SO(3)!)")

    # 3. SE(3) Screw Path vs Decoupled Cartesian+SLERP (RVC §3.1.5 T0, T1 example)
    R_t0, p_t0 = rotx(math.pi), [0.4, 0.2, 0.0]
    R_t1, p_t1 = matmul(roty(math.pi / 2), rotz(-math.pi / 2)), [-0.4, -0.2, 0.3]
    _, p_dec_mid = decoupled_pose_path(R_t0, p_t0, R_t1, p_t1, 0.5)
    _, p_scr_mid = screw_pose_path(R_t0, p_t0, R_t1, p_t1, 0.5)
    print("\n[3] SE(3) Midpoint Pose (s = 0.5, RVC §3.1.5 T0 -> T1)")
    print(f"    Decoupled origin p(0.5) = {[round(x, 4) for x in p_dec_mid]}  (straight midpoint [0, 0, 0.15])")
    print(f"    Screw SE(3) origin p(0.5) = {[round(x, 4) for x in p_scr_mid]}  (curves around fixed screw axis)")
    assert vec_norm([a - b for a, b in zip(p_dec_mid, [0.0, 0.0, 0.15])]) < 1e-12

    # 4. MR §9.3 Cubic Via-Point Example (Fig. 9.7a / Fig. 9.8)
    times = [0.0, 1.0, 2.0, 3.0]
    pts = [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, 0.0]]
    vels = [[0.0, 0.0], [1.0, 0.0], [0.0, -1.0], [0.0, 0.0]]
    print("\n[4] MR §9.3 Piecewise Cubic Via-Point Check (4 waypoints, T = 0, 1, 2, 3 s)")
    for i, tk in enumerate(times):
        p, v, _ = eval_cubic_via(times, pts, vels, tk)
        assert vec_norm([a - b for a, b in zip(p, pts[i])]) < 1e-12
        assert vec_norm([a - b for a, b in zip(v, vels[i])]) < 1e-12
        print(f"    t = {tk:.1f} s: pos = ({p[0]:.2f}, {p[1]:.2f}), vel = ({v[0]:+.2f}, {v[1]:+.2f})  [OK]")

    print("\nAll Day 21 first-principles trajectory checks passed!")


if __name__ == "__main__":
    main()
