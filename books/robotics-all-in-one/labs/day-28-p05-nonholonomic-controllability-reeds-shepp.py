#!/usr/bin/env python3
"""
Day 28 Lab: Parallel Parking Math — Lie Brackets, Dubins/Reeds-Shepp,
Exact SE(2) Odometry & Mobile Manipulation (MR §13.3.2–13.5).

Zero-dependency pure Python (standard library `math` only) with exact checks:
  1. Lie bracket [g1, g2] and O(eps^2) parallel-parking commutator via RK4
     (MR Example 13.5, 13.8 & 13.9).
  2. Exact Dubins CSC shortest-path solver + Diff-Drive time-optimal LFR vs FRB
     comparison (MR Theorem 13.11 & Fig. 13.17).
  3. Exact SE(2) arc odometry T_bb' = exp([V_b6]) vs Euler drift (MR §13.4).
  4. Mobile manipulator Jacobian J_e(theta) = [J_base(theta), J_arm(theta)]
     and task-space PI+FF control for diff-drive + 1R arm (MR §13.5 Eq. 13.37).
"""
import math
from typing import List, Tuple

Vec = List[float]
Mat = List[List[float]]


# =============================================================================
# TINY LINEAR ALGEBRA HELPERS (PURE STDLIB)
# =============================================================================
def v_add(a: Vec, b: Vec) -> Vec:
    return [x + y for x, y in zip(a, b)]


def v_sub(a: Vec, b: Vec) -> Vec:
    return [x - y for x, y in zip(a, b)]


def v_scale(s: float, a: Vec) -> Vec:
    return [s * x for x in a]


def mat_vec(M: Mat, v: Vec) -> Vec:
    return [sum(row[j] * v[j] for j in range(len(v))) for row in M]


def mat_mul(A: Mat, B: Mat) -> Mat:
    r, k, c = len(A), len(B), len(B[0])
    return [[sum(A[i][t] * B[t][j] for t in range(k)) for j in range(c)] for i in range(r)]


def det3(M: Mat) -> float:
    return (
        M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1])
        - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
        + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0])
    )


def solve3(A: Mat, b: Vec) -> Vec:
    """Solve 3x3 linear system A x = b via Gaussian elimination with pivoting."""
    M = [row[:] + [rhs] for row, rhs in zip(A, b)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        for r in range(col + 1, 3):
            fac = M[r][col] / M[col][col]
            for c in range(col, 4):
                M[r][c] -= fac * M[col][c]
    x = [0.0, 0.0, 0.0]
    for r in (2, 1, 0):
        x[r] = (M[r][3] - sum(M[r][c] * x[c] for c in range(r + 1, 3))) / M[r][r]
    return x


# =============================================================================
# 1. LIE BRACKET & PARALLEL-PARKING COMMUTATOR (MR §13.3.2, Ex. 13.5 & 13.8)
# =============================================================================
def g1_unicycle(q: Vec) -> Vec:
    """Forward-backward vector field g1(q) = [0, cos(phi), sin(phi)]^T."""
    return [0.0, math.cos(q[0]), math.sin(q[0])]


def g2_unicycle(_q: Vec) -> Vec:
    """Spin-in-place vector field g2(q) = [1, 0, 0]^T."""
    return [1.0, 0.0, 0.0]


def lie_bracket_numeric(f1, f2, q: Vec, h: float = 1e-6) -> Vec:
    """Compute [f1, f2](q) = (df2/dq) f1 - (df1/dq) f2 by central differences."""
    n = len(q)
    J1 = [[0.0] * n for _ in range(n)]
    J2 = [[0.0] * n for _ in range(n)]
    for k in range(n):
        qp, qm = q[:], q[:]
        qp[k] += h
        qm[k] -= h
        d1 = v_scale(0.5 / h, v_sub(f1(qp), f1(qm)))
        d2 = v_scale(0.5 / h, v_sub(f2(qp), f2(qm)))
        for i in range(n):
            J1[i][k] = d1[i]
            J2[i][k] = d2[i]
    return v_sub(mat_vec(J2, f1(q)), mat_vec(J1, f2(q)))


def rk4_flow(vec_field, q0: Vec, duration: float, sign: float = 1.0, steps: int = 80) -> Vec:
    """Integrate q_dot = sign * vec_field(q) for `duration` using RK4."""
    q = q0[:]
    dt = duration / steps
    for _ in range(steps):
        k1 = v_scale(sign, vec_field(q))
        k2 = v_scale(sign, vec_field(v_add(q, v_scale(0.5 * dt, k1))))
        k3 = v_scale(sign, vec_field(v_add(q, v_scale(0.5 * dt, k2))))
        k4 = v_scale(sign, vec_field(v_add(q, v_scale(dt, k3))))
        q = [q[i] + (dt / 6.0) * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]) for i in range(len(q))]
    return q


def commutator_maneuver(q0: Vec, eps: float) -> Vec:
    """Execute (+g1, +g2, -g1, -g2) each for time eps."""
    q = rk4_flow(g1_unicycle, q0, eps, +1.0)
    q = rk4_flow(g2_unicycle, q, eps, +1.0)
    q = rk4_flow(g1_unicycle, q, eps, -1.0)
    q = rk4_flow(g2_unicycle, q, eps, -1.0)
    return q


# =============================================================================
# 2. DUBINS CSC SHORTEST PATHS & DIFF-DRIVE TIME-OPTIMAL (MR §13.3.3)
# =============================================================================
def mod2pi(angle: float) -> float:
    return angle % (2.0 * math.pi)


def dubins_csc_shortest(q0: Tuple[float, float, float], q1: Tuple[float, float, float], r_min: float = 1.0):
    """Exact Dubins CSC (LSL, RSR, LSR, RSL) shortest path length & segment lengths."""
    phi0, x0, y0 = q0
    phi1, x1, y1 = q1
    dx, dy = (x1 - x0) / r_min, (y1 - y0) / r_min
    D = math.hypot(dx, dy)
    theta = math.atan2(dy, dx)
    alpha = mod2pi(phi0 - theta)
    beta = mod2pi(phi1 - theta)
    sa, ca = math.sin(alpha), math.cos(alpha)
    sb, cb = math.sin(beta), math.cos(beta)

    candidates = []
    # LSL
    p_sq = 2.0 + D * D - 2.0 * math.cos(alpha - beta) + 2.0 * D * (sa - sb)
    if p_sq >= 0.0:
        tmp = math.atan2(cb - ca, D + sa - sb)
        t, p, q = mod2pi(-alpha + tmp), math.sqrt(p_sq), mod2pi(beta - tmp)
        candidates.append(("LSL", (t + p + q) * r_min, (t * r_min, p * r_min, q * r_min)))
    # RSR
    p_sq = 2.0 + D * D - 2.0 * math.cos(alpha - beta) + 2.0 * D * (sb - sa)
    if p_sq >= 0.0:
        tmp = math.atan2(ca - cb, D - sa + sb)
        t, p, q = mod2pi(alpha - tmp), math.sqrt(p_sq), mod2pi(-beta + tmp)
        candidates.append(("RSR", (t + p + q) * r_min, (t * r_min, p * r_min, q * r_min)))
    # LSR
    p_sq = -2.0 + D * D + 2.0 * math.cos(alpha - beta) + 2.0 * D * (sa + sb)
    if p_sq >= 0.0:
        p = math.sqrt(p_sq)
        tmp = math.atan2(-ca - cb, D + sa + sb) - math.atan2(-2.0, p)
        t, q = mod2pi(-alpha + tmp), mod2pi(-mod2pi(beta) + tmp)
        candidates.append(("LSR", (t + p + q) * r_min, (t * r_min, p * r_min, q * r_min)))
    # RSL
    p_sq = -2.0 + D * D + 2.0 * math.cos(alpha - beta) - 2.0 * D * (sa + sb)
    if p_sq >= 0.0:
        p = math.sqrt(p_sq)
        tmp = math.atan2(ca + cb, D - sa - sb) - math.atan2(2.0, p)
        t, q = mod2pi(alpha - tmp), mod2pi(beta - tmp)
        candidates.append(("RSL", (t + p + q) * r_min, (t * r_min, p * r_min, q * r_min)))

    return min(candidates, key=lambda item: item[1]), candidates


# =============================================================================
# 3. EXACT SE(2) ARC ODOMETRY (MR §13.4, Eq. 13.34–13.36)
# =============================================================================
def odometry_step_diff_drive(q: Vec, dtheta_lr: Tuple[float, float], r: float, d: float) -> Vec:
    """Exact matrix-exponential SE(2) odometry update for a diff-drive chassis."""
    dL, dR = dtheta_lr
    wbz = r * (dR - dL) / (2.0 * d)
    vbx = 0.5 * r * (dL + dR)
    if abs(wbz) < 1e-12:
        dq_b = [0.0, vbx, 0.0]
    else:
        dq_b = [wbz, vbx * math.sin(wbz) / wbz, vbx * (1.0 - math.cos(wbz)) / wbz]
    c, s = math.cos(q[0]), math.sin(q[0])
    return [q[0] + dq_b[0], q[1] + c * dq_b[1] - s * dq_b[2], q[2] + s * dq_b[1] + c * dq_b[2]]


# =============================================================================
# 4. MOBILE MANIPULATION JACOBIAN & SE(2) TRACKING (MR §13.5, Eq. 13.37)
# =============================================================================
def se2_mat(phi: float, x: float, y: float) -> Mat:
    c, s = math.cos(phi), math.sin(phi)
    return [[c, -s, x], [s, c, y], [0.0, 0.0, 1.0]]


def se2_inv(T: Mat) -> Mat:
    c, s, x, y = T[0][0], T[1][0], T[0][2], T[1][2]
    return [[c, s, -(c * x + s * y)], [-s, c, -(-s * x + c * y)], [0.0, 0.0, 1.0]]


def se2_adjoint(T: Mat) -> Mat:
    """Planar 3x3 Adjoint [Ad_T] mapping (w_z, v_x, v_y) across SE(2) frames."""
    c, s, x, y = T[0][0], T[1][0], T[0][2], T[1][2]
    return [[1.0, 0.0, 0.0], [y, c, -s], [-x, s, c]]


def se2_log(T: Mat) -> Vec:
    """Exact SE(2) matrix logarithm returning planar twist (w_z, v_x, v_y)."""
    wz = math.atan2(T[1][0], T[0][0])
    px, py = T[0][2], T[1][2]
    if abs(wz) < 1e-10:
        return [0.0, px, py]
    a = 0.5 * wz / math.tan(0.5 * wz)
    b = 0.5 * wz
    vx = a * px + b * py
    vy = -b * px + a * py
    return [wz, vx, vy]


def mobile_manip_1r_jacobian_planar(theta1: float, r: float = 0.1, d: float = 0.3, xr: float = 0.35, L1: float = 0.6):
    """
    Diff-drive base + 1R planar arm mounted at x_r ahead of the wheel axle (MR Fig. 13.24).
    Note: x_r != 0 is essential so the base spin axis and joint 1 axis are distinct (full rank!).
    Returns planar 3x3 Jacobian J_e(theta1) = [J_base, J_arm] for twist (w_z, v_x, v_y) in {e},
    plus T_be = T_b0 @ T_0e in SE(2).
    """
    F = [
        [-r / (2.0 * d), r / (2.0 * d)],
        [0.5 * r, 0.5 * r],
        [0.0, 0.0],
    ]
    T_b0 = se2_mat(0.0, xr, 0.0)
    T_0e = se2_mat(theta1, L1 * math.cos(theta1), L1 * math.sin(theta1))
    T_be = mat_mul(T_b0, T_0e)
    Ad_eb = se2_adjoint(se2_inv(T_be))
    J_base = mat_mul(Ad_eb, F)  # 3x2
    # Joint 1 at (-L1, 0) in {e}: w_z = 1, v_e = (0, L1)
    J_arm = [[1.0], [0.0], [L1]]
    J_e = [J_base[i] + J_arm[i] for i in range(3)]
    return J_e, T_be


def main() -> None:
    print("=== 1. Lie Bracket & Parallel-Parking Scaling (MR Ex. 13.5 & 13.8) ===")
    q_test = [0.4, 1.0, -0.5]
    g1 = g1_unicycle(q_test)
    g2 = g2_unicycle(q_test)
    g3_num = lie_bracket_numeric(g1_unicycle, g2_unicycle, q_test)
    g3_exact = [0.0, math.sin(q_test[0]), -math.cos(q_test[0])]
    M_lie = [[g1[i], g2[i], g3_exact[i]] for i in range(3)]
    d_lie = det3(M_lie)
    print(f"Numeric [g1, g2] = {[round(v, 6) for v in g3_num]}")
    print(f"Exact   [g1, g2] = {[round(v, 6) for v in g3_exact]} | det[g1, g2, g3] = {d_lie:.4f} (Full rank 3 => STLC)")
    assert all(abs(a - b) < 1e-7 for a, b in zip(g3_num, g3_exact))
    assert abs(d_lie - 1.0) < 1e-12

    print("\nCommutator (+g1, +g2, -g1, -g2) from q0=(0,0,0): Delta_y ≈ -eps^2")
    for eps in (0.4, 0.2, 0.1):
        q_end = commutator_maneuver([0.0, 0.0, 0.0], eps)
        ratio = q_end[2] / (-(eps ** 2))
        print(f"  eps={eps:.1f} -> q_end=({q_end[0]:+.5f}, {q_end[1]:+.5f}, {q_end[2]:+.5f}) | Delta_y / (-eps^2) = {ratio:.4f}")
        assert abs(ratio - 1.0) < 0.05

    print("\n=== 2. Dubins CSC & Diff-Drive Time-Optimal Check (MR §13.3.3, Fig. 13.17) ===")
    best, all_csc = dubins_csc_shortest((0.0, 0.0, 0.0), (math.pi / 2.0, 4.0, 3.0), r_min=1.0)
    print(f"Dubins (0,0,0) -> (pi/2, 4, 3), r_min=1.0: Best = {best[0]}, length = {best[1]:.4f}")
    for name, length, segs in all_csc:
        print(f"  {name}: total={length:.4f} (seg1={segs[0]:.3f}, S={segs[1]:.3f}, seg3={segs[2]:.3f})")

    xg, yg, phig = 1.924, 0.383, -7.0 * math.pi / 8.0
    dist = math.hypot(xg, yg)
    ang = math.atan2(yg, xg)
    t_lfr = abs(ang) + dist + abs(phig - ang)
    t_frb = 1.0 + abs(phig) + 1.0
    print(f"Diff-Drive MR Fig. 13.17: T(LFR) = {t_lfr:.3f} s vs T(FRB) = {t_frb:.3f} s (FRB wins by {t_lfr - t_frb:.3f} s!)")
    assert abs(t_lfr - 5.103) < 0.005 and abs(t_frb - 4.749) < 0.005

    print("\n=== 3. Exact SE(2) Arc Odometry vs. Naive Euler (MR §13.4) ===")
    r_w, d_w = 0.1, 0.25
    dtheta_arc = ((1.0 - d_w) * (math.pi / 2.0) / r_w, (1.0 + d_w) * (math.pi / 2.0) / r_w)
    q_exact = odometry_step_diff_drive([0.0, 0.0, 0.0], dtheta_arc, r_w, d_w)
    v_lin = 0.5 * r_w * (dtheta_arc[0] + dtheta_arc[1])
    w_ang = (r_w / (2.0 * d_w)) * (dtheta_arc[1] - dtheta_arc[0])
    q_euler = [w_ang, v_lin, 0.0]
    print(f"Quarter-circle exact SE(2): (phi={q_exact[0]:.4f}, x={q_exact[1]:.4f}, y={q_exact[2]:.4f}) [true: (1.5708, 1.0, 1.0)]")
    print(f"Single-step naive Euler   : (phi={q_euler[0]:.4f}, x={q_euler[1]:.4f}, y={q_euler[2]:.4f}) [huge drift!]")
    assert all(abs(a - b) < 1e-10 for a, b in zip(q_exact, [math.pi / 2.0, 1.0, 1.0]))

    print("\n=== 4. Mobile Manipulator J_e(theta) & Tracking Control (MR §13.5, Eq. 13.37) ===")
    q_base = [0.0, -3.2, 0.2]
    theta1 = 0.4
    dt, Kp, Ki = 0.01, 6.0, 0.5
    x_err_int = [0.0, 0.0, 0.0]
    max_pos_err = 0.0
    final_pos_err = 0.0

    for step in range(101):
        t = step * dt
        alpha_d = -math.pi * t
        xd = -3.0 * math.cos(math.pi * t)
        yd = 3.0 * math.sin(math.pi * t)
        Xd = se2_mat(alpha_d, xd, yd)
        xd_dot = 3.0 * math.pi * math.sin(math.pi * t)
        yd_dot = 3.0 * math.pi * math.cos(math.pi * t)
        c, s = math.cos(alpha_d), math.sin(alpha_d)
        Vd = [-math.pi, c * xd_dot + s * yd_dot, -s * xd_dot + c * yd_dot]

        J_e, T_0e = mobile_manip_1r_jacobian_planar(theta1)
        X = mat_mul(se2_mat(q_base[0], q_base[1], q_base[2]), T_0e)
        X_inv_Xd = mat_mul(se2_inv(X), Xd)
        X_err = se2_log(X_inv_Xd)
        x_err_int = v_add(x_err_int, v_scale(dt, X_err))

        V_ff = mat_vec(se2_adjoint(X_inv_Xd), Vd)
        V_cmd = [V_ff[i] + Kp * X_err[i] + Ki * x_err_int[i] for i in range(3)]
        u_L, u_R, th1_dot = solve3(J_e, V_cmd)

        pos_err = math.hypot(X[0][2] - xd, X[1][2] - yd)
        max_pos_err = max(max_pos_err, pos_err)
        final_pos_err = pos_err

        q_base = odometry_step_diff_drive(q_base, (u_L * dt, u_R * dt), r=0.1, d=0.3)
        theta1 += th1_dot * dt

    print(f"End-effector tracking (MR Fig. 13.24): final pos error = {final_pos_err:.4f} m (max = {max_pos_err:.4f} m)")
    assert final_pos_err < 0.03
    print("\nALL DAY 28 FIRST-PRINCIPLES CHECKS PASSED.")


if __name__ == "__main__":
    main()
