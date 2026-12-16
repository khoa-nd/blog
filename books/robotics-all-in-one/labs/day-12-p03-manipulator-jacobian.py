#!/usr/bin/env python3
"""
Day 12 Lab: The Manipulator Jacobian — Space, Body, Hybrid (RVC) & Analytical
Synthesizes Modern Robotics (Lynch & Park, §5.1) and Robotics, Vision and Control (Corke, §8.1.1–8.1.3).
Pure Python standard library (zero external dependencies).

Run:
    python3 day-12-p03-manipulator-jacobian.py
"""
import math


def matmul(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
    m, k, n = len(A), len(B), len(B[0])
    return [
        [sum(A[i][p] * B[p][j] for p in range(k)) for j in range(n)]
        for i in range(m)
    ]


def matvec(A: list[list[float]], x: list[float]) -> list[float]:
    return [sum(A[i][j] * x[j] for j in range(len(x))) for i in range(len(A))]


def transpose(A: list[list[float]]) -> list[list[float]]:
    return [[A[i][j] for i in range(len(A))] for j in range(len(A[0]))]


def eye(n: int) -> list[list[float]]:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def max_abs_diff(A: list[list[float]], B: list[list[float]]) -> float:
    return max(abs(A[i][j] - B[i][j]) for i in range(len(A)) for j in range(len(A[0])))


def vec_to_so3(w: list[float]) -> list[list[float]]:
    """Convert 3-vector w to 3x3 skew-symmetric matrix [w] in so(3)."""
    wx, wy, wz = w
    return [
        [0.0, -wz,  wy],
        [wz,  0.0, -wx],
        [-wy,  wx, 0.0],
    ]


def so3_to_vec(W: list[list[float]]) -> list[float]:
    """Inverse of vec_to_so3: extract 3-vector from skew-symmetric matrix."""
    return [W[2][1], W[0][2], W[1][0]]


def matrix_exp3(w_hat: list[float], theta: float) -> list[list[float]]:
    """Rodrigues' formula: exp([w_hat] * theta) in SO(3)."""
    W = vec_to_so3(w_hat)
    W2 = matmul(W, W)
    s, c = math.sin(theta), math.cos(theta)
    I = eye(3)
    return [
        [I[i][j] + s * W[i][j] + (1.0 - c) * W2[i][j] for j in range(3)]
        for i in range(3)
    ]


def matrix_exp6(S: list[float], theta: float) -> list[list[float]]:
    """Exponential map from screw axis S = (w, v) and scalar theta to SE(3)."""
    w, v = S[:3], S[3:]
    T = eye(4)
    w_norm = math.sqrt(sum(c * c for c in w))
    if w_norm < 1e-12:
        for i in range(3):
            T[i][3] = v[i] * theta
        return T
    w_hat = [c / w_norm for c in w]
    W = vec_to_so3(w_hat)
    W2 = matmul(W, W)
    th = theta * w_norm
    R = matrix_exp3(w_hat, th)
    I = eye(3)
    G = [
        [I[i][j] * th + (1.0 - math.cos(th)) * W[i][j] + (th - math.sin(th)) * W2[i][j] for j in range(3)]
        for i in range(3)
    ]
    p = matvec(G, [c / w_norm for c in v])
    for i in range(3):
        for j in range(3):
            T[i][j] = R[i][j]
        T[i][3] = p[i]
    return T


def adjoint(T: list[list[float]]) -> list[list[float]]:
    """6x6 Adjoint matrix [Ad_T] for T = (R, p) in SE(3) with twist order (w, v)."""
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    pR = matmul(vec_to_so3(p), R)
    Ad = [[0.0] * 6 for _ in range(6)]
    for i in range(3):
        for j in range(3):
            Ad[i][j] = R[i][j]
            Ad[i + 3][j] = pR[i][j]
            Ad[i + 3][j + 3] = R[i][j]
    return Ad


def trans_inv(T: list[list[float]]) -> list[list[float]]:
    """Fast analytical inverse of T in SE(3)."""
    R = [row[:3] for row in T[:3]]
    Rt = transpose(R)
    p = [T[0][3], T[1][3], T[2][3]]
    p_inv = [-x for x in matvec(Rt, p)]
    Tinv = eye(4)
    for i in range(3):
        for j in range(3):
            Tinv[i][j] = Rt[i][j]
        Tinv[i][3] = p_inv[i]
    return Tinv


def fk_space(M: list[list[float]], S_cols: list[list[float]], theta: list[float]) -> list[list[float]]:
    """Forward kinematics in Space PoE form: T = exp([S1]t1)...exp([Sn]tn) M."""
    T = eye(4)
    for S, th in zip(S_cols, theta):
        T = matmul(T, matrix_exp6(S, th))
    return matmul(T, M)


def fk_body(M: list[list[float]], B_cols: list[list[float]], theta: list[float]) -> list[list[float]]:
    """Forward kinematics in Body PoE form: T = M exp([B1]t1)...exp([Bn]tn)."""
    T = [row[:] for row in M]
    for B, th in zip(B_cols, theta):
        T = matmul(T, matrix_exp6(B, th))
    return T


def jacobian_space(S_cols: list[list[float]], theta: list[float]) -> list[list[float]]:
    """MR Def. 5.1 (Eq. 5.11): Space Jacobian J_s(theta) in R^{6xn}."""
    cols = [S_cols[0][:]]
    T = eye(4)
    for i in range(1, len(theta)):
        T = matmul(T, matrix_exp6(S_cols[i - 1], theta[i - 1]))
        cols.append(matvec(adjoint(T), S_cols[i]))
    return transpose(cols)


def jacobian_body(B_cols: list[list[float]], theta: list[float]) -> list[list[float]]:
    """MR Def. 5.4 (Eq. 5.18): Body Jacobian J_b(theta) in R^{6xn}."""
    n = len(theta)
    cols: list[list[float]] = [[]] * n
    cols[n - 1] = B_cols[n - 1][:]
    T = eye(4)
    for i in range(n - 2, -1, -1):
        neg_B = [-c for c in B_cols[i + 1]]
        T = matmul(T, matrix_exp6(neg_B, theta[i + 1]))
        cols[i] = matvec(adjoint(T), B_cols[i])
    return transpose(cols)


def jacobian_space_fd(M: list[list[float]], S_cols: list[list[float]], theta: list[float], eps: float = 1e-7) -> list[list[float]]:
    """Numerical finite-difference check via [V_s] = (dT/dtheta_i) T^{-1} (RVC §8.1 intuition)."""
    n = len(theta)
    T0 = fk_space(M, S_cols, theta)
    T0_inv = trans_inv(T0)
    cols = []
    for i in range(n):
        th_p = theta[:]
        th_m = theta[:]
        th_p[i] += eps
        th_m[i] -= eps
        Tp = fk_space(M, S_cols, th_p)
        Tm = fk_space(M, S_cols, th_m)
        dT = [[(Tp[r][c] - Tm[r][c]) / (2.0 * eps) for c in range(4)] for r in range(4)]
        Vs_mat = matmul(dT, T0_inv)
        w_s = so3_to_vec([row[:3] for row in Vs_mat[:3]])
        v_s = [Vs_mat[0][3], Vs_mat[1][3], Vs_mat[2][3]]
        cols.append(w_s + v_s)
    return transpose(cols)


def space_to_rvc_jacob0(Js: list[list[float]], T_sb: list[list[float]]) -> list[list[float]]:
    """
    Convert MR Space Jacobian J_s (order: w, v_at_base_origin)
    to RVC World-Frame Jacobian ^0J / jacob0 (order: v_at_ee_origin, w).
    Kinematic bridge: v_ee_world = v_s + w_s x p_sb = v_s - [p_sb] w_s.
    """
    p = [T_sb[0][3], T_sb[1][3], T_sb[2][3]]
    P = vec_to_so3(p)
    w_part = Js[:3]
    v_s_part = Js[3:]
    Pw = matmul(P, w_part)
    v_ee = [[v_s_part[i][j] - Pw[i][j] for j in range(len(Js[0]))] for i in range(3)]
    return v_ee + w_part


def rpy_to_jac(tr: float, tp: float, ty: float) -> list[list[float]]:
    """
    RVC §8.1.3 (p. 176–177): Matrix B(Gamma) mapping RPY rates (tr_dot, tp_dot, ty_dot)
    to angular velocity w = B(Gamma) * Gamma_dot for R = Rx(tr) Ry(tp) Rz(ty).
    """
    cr, sr = math.cos(tr), math.sin(tr)
    cp, sp = math.cos(tp), math.sin(tp)
    return [
        [1.0,  0.0,      sp],
        [0.0,   cr, -cp * sr],
        [0.0,   sr,  cp * cr],
    ]


def solve_rpy_rates(tr: float, tp: float, w: list[float]) -> list[float]:
    """Analytical inverse B(Gamma)^{-1} * w (valid for cos(tp) != 0)."""
    cr, sr = math.cos(tr), math.sin(tr)
    cp, sp = math.cos(tp), math.sin(tp)
    wx, wy, wz = w
    ty_dot = (-sr * wy + cr * wz) / cp
    tp_dot = cr * wy + sr * wz
    tr_dot = wx - sp * ty_dot
    return [tr_dot, tp_dot, ty_dot]


def fmt_mat(M: list[list[float]]) -> str:
    return "\n".join("  [ " + "  ".join(f"{v:7.4f}" for v in row) + " ]" for row in M)


def main() -> None:
    print("=" * 68)
    print("DAY 12 LAB: MANIPULATOR JACOBIAN (SPACE, BODY, RVC HYBRID, ANALYTICAL)")
    print("=" * 68)

    # 1. MR Example 5.2: Spatial RRRP (SCARA-like) open chain
    L1, L2 = 0.5, 0.4
    M = [
        [1.0, 0.0, 0.0, L1 + L2],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
    # Zero-configuration space screw axes S_i = (w_i, v_i)
    S_cols = [
        [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0, -L1, 0.0],
        [0.0, 0.0, 1.0, 0.0, -(L1 + L2), 0.0],
        [0.0, 0.0, 0.0, 0.0, 0.0, 1.0],
    ]
    # Equivalent body screw axes B_i = [Ad_{M^{-1}}] S_i
    Ad_Minv = adjoint(trans_inv(M))
    B_cols = [matvec(Ad_Minv, S) for S in S_cols]

    theta = [math.pi / 4, math.pi / 3, -math.pi / 6, 0.15]
    T_sb = fk_space(M, S_cols, theta)
    T_sb_body = fk_body(M, B_cols, theta)
    assert max_abs_diff(T_sb, T_sb_body) < 1e-12, "Space and Body FK must match!"

    # Analytic formula from MR Example 5.2 (p. 181)
    c1, s1 = math.cos(theta[0]), math.sin(theta[0])
    c12, s12 = math.cos(theta[0] + theta[1]), math.sin(theta[0] + theta[1])
    Js_mr_formula = [
        [0.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0],
        [1.0, 1.0, 1.0, 0.0],
        [0.0, L1 * s1, L1 * s1 + L2 * s12, 0.0],
        [0.0, -L1 * c1, -L1 * c1 - L2 * c12, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]

    Js_poe = jacobian_space(S_cols, theta)
    Js_fd = jacobian_space_fd(M, S_cols, theta)
    Jb_poe = jacobian_body(B_cols, theta)

    err_formula = max_abs_diff(Js_poe, Js_mr_formula)
    err_fd = max_abs_diff(Js_poe, Js_fd)
    print("\n[1] Spatial RRRP Chain (MR Ex. 5.2) at theta = [45 deg, 60 deg, -30 deg, 0.15 m]")
    print("Space Jacobian J_s(theta) via PoE:")
    print(fmt_mat(Js_poe))
    print(f"Max |J_s(PoE) - J_s(MR Ex. 5.2 formula)| = {err_formula:.2e}")
    print(f"Max |J_s(PoE) - J_s(Finite-Diff)       | = {err_fd:.2e}")
    assert err_formula < 1e-12
    assert err_fd < 1e-7

    # 2. Adjoint Bridge: J_s = [Ad_{T_sb}] J_b (MR Eq. 5.22–5.23)
    Js_from_Jb = matmul(adjoint(T_sb), Jb_poe)
    err_adj = max_abs_diff(Js_poe, Js_from_Jb)
    print("\n[2] Space <-> Body Adjoint Bridge (MR Eq. 5.22–5.23)")
    print(f"Max |J_s - [Ad_Tsb] J_b| = {err_adj:.2e}")
    assert err_adj < 1e-12

    # 3. Cross-Book Reconciliation: MR J_s vs. RVC ^0J (jacob0) & ^NJ (jacobn)
    J0_rvc = space_to_rvc_jacob0(Js_poe, T_sb)
    R_sb = [row[:3] for row in T_sb[:3]]
    Jn_rvc = Jb_poe[3:] + Jb_poe[:3]  # RVC stacks [v; w]
    rot_block = [[0.0] * 6 for _ in range(6)]
    for i in range(3):
        for j in range(3):
            rot_block[i][j] = R_sb[i][j]
            rot_block[i + 3][j + 3] = R_sb[i][j]
    err_rvc = max_abs_diff(J0_rvc, matmul(rot_block, Jn_rvc))
    print("\n[3] MR vs. RVC Reconciliation (v_ee_world = v_s + w_s x p_sb)")
    print("RVC World-Frame Jacobian ^0J (rows: vx, vy, vz, wx, wy, wz):")
    print(fmt_mat(J0_rvc))
    print(f"Max |^0J - diag(R_sb, R_sb) ^NJ| = {err_rvc:.2e}")
    assert err_rvc < 1e-12

    # 4. Analytical Jacobian & Representational Singularity (RVC §8.1.3, p. 177)
    B_rvc_ex = rpy_to_jac(0.1, 0.2, 0.3)
    print("\n[4] Analytical Jacobian B(Gamma) Verification (RVC p. 177: rpy2jac(0.1, 0.2, 0.3))")
    print(fmt_mat(B_rvc_ex))
    assert abs(B_rvc_ex[0][2] - math.sin(0.2)) < 1e-12

    print("\nRepresentational Singularity Test as pitch theta_p -> 90 deg (desired w = [0, 0, 1] rad/s):")
    w_des = [0.0, 0.0, 1.0]
    for pitch_deg in [0.0, 45.0, 80.0, 89.0]:
        tp = math.radians(pitch_deg)
        det_B = math.cos(tp)
        g_dot = solve_rpy_rates(0.2, tp, w_des)
        norm_g = math.sqrt(sum(c * c for c in g_dot))
        print(f"  pitch = {pitch_deg:4.1f} deg | det(B) = {det_B:7.4f} | ||Gamma_dot|| = {norm_g:7.2f} rad/s")

    print("\nAll Jacobian identities and cross-book checks passed!")


if __name__ == "__main__":
    main()
