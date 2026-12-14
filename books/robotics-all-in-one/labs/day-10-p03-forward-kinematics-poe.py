#!/usr/bin/env python3
"""
Day 10 Lab: Forward Kinematics via Product of Exponentials (PoE)
Based on Modern Robotics §4.1 (Lynch & Park).
Zero external dependencies (Python standard library only).

Implements from scratch:
  1. Matrix exponential exp([S] * theta) on SE(3) for revolute & prismatic joints
  2. Space-Form PoE: T(theta) = exp([S_1] theta_1) ... exp([S_n] theta_n) M
  3. Body-Form PoE:  T(theta) = M exp([B_1] theta_1) ... exp([B_n] theta_n),
     where B_i = [Ad_{M^{-1}}] S_i
  4. Exact numerical verification of:
     - MR Example 4.2: 3R planar open chain vs. classical trigonometry
     - MR Example 4.5: Universal Robots UR5 6R industrial arm
     - MR Example 4.4: RRPRRR spatial chain (mixed revolute + prismatic)
     - MR Examples 4.3 & 4.6: 6R spatial chain Space-Form == Body-Form duality

Run:
    python3 day-10-p03-forward-kinematics-poe.py
"""

from __future__ import annotations

import math
from typing import List

Mat = List[List[float]]
Vec = List[float]


def eye(n: int) -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def matmul(A: Mat, B: Mat) -> Mat:
    n, m, p = len(A), len(B), len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(m)) for j in range(p)] for i in range(n)]


def matvec(A: Mat, v: Vec) -> Vec:
    return [sum(A[i][k] * v[k] for k in range(len(v))) for i in range(len(A))]


def transpose(A: Mat) -> Mat:
    return [[A[j][i] for j in range(len(A))] for i in range(len(A[0]))]


def frobenius_diff(A: Mat, B: Mat) -> float:
    return math.sqrt(
        sum((A[i][j] - B[i][j]) ** 2 for i in range(len(A)) for j in range(len(A[0])))
    )


def vec_to_so3(w: Vec) -> Mat:
    """Return 3x3 skew-symmetric matrix [w] in so(3)."""
    wx, wy, wz = w
    return [
        [0.0, -wz, wy],
        [wz, 0.0, -wx],
        [-wy, wx, 0.0],
    ]


def se3_inv(T: Mat) -> Mat:
    """Fast analytical inverse of T = (R, p) in SE(3)."""
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    Rt = transpose(R)
    p_inv = [-x for x in matvec(Rt, p)]
    return [
        [Rt[0][0], Rt[0][1], Rt[0][2], p_inv[0]],
        [Rt[1][0], Rt[1][1], Rt[1][2], p_inv[1]],
        [Rt[2][0], Rt[2][1], Rt[2][2], p_inv[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def adjoint(T: Mat) -> Mat:
    """Return 6x6 Adjoint matrix [Ad_T] of T = (R, p) in SE(3)."""
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    pR = matmul(vec_to_so3(p), R)
    Ad = [[0.0] * 6 for _ in range(6)]
    for r in range(3):
        for c in range(3):
            Ad[r][c] = R[r][c]
            Ad[r + 3][c] = pR[r][c]
            Ad[r + 3][c + 3] = R[r][c]
    return Ad


def exp_se3(S: Vec, theta: float) -> Mat:
    """Matrix exponential exp([S] * theta) in SE(3) for unit screw axis S = (w, v)."""
    w = S[:3]
    v = S[3:]
    T = eye(4)
    w_norm = math.sqrt(sum(x * x for x in w))

    if w_norm < 1e-10:
        # Pure prismatic joint (w = 0, ||v|| = 1)
        for r in range(3):
            T[r][3] = v[r] * theta
        return T

    # Revolute or general screw motion: Rodrigues formula + G(theta) v
    w_hat = [x / w_norm for x in w]
    th = theta * w_norm
    v_scaled = [x / w_norm for x in v]
    W = vec_to_so3(w_hat)
    W2 = matmul(W, W)
    s, c = math.sin(th), math.cos(th)

    G = [[0.0] * 3 for _ in range(3)]
    for r in range(3):
        for col in range(3):
            ident = 1.0 if r == col else 0.0
            T[r][col] = ident + s * W[r][col] + (1.0 - c) * W2[r][col]
            G[r][col] = ident * th + (1.0 - c) * W[r][col] + (th - s) * W2[r][col]
    p = matvec(G, v_scaled)
    for r in range(3):
        T[r][3] = p[r]
    return T


def fk_space(M: Mat, S_list: List[Vec], thetas: Vec) -> Mat:
    """Space-Form PoE: T(theta) = exp([S_1] th_1) ... exp([S_n] th_n) M."""
    T = [row[:] for row in M]
    for i in range(len(thetas) - 1, -1, -1):
        T = matmul(exp_se3(S_list[i], thetas[i]), T)
    return T


def fk_body(M: Mat, B_list: List[Vec], thetas: Vec) -> Mat:
    """Body-Form PoE: T(theta) = M exp([B_1] th_1) ... exp([B_n] th_n)."""
    T = [row[:] for row in M]
    for i in range(len(thetas)):
        T = matmul(T, exp_se3(B_list[i], thetas[i]))
    return T


def verify_3r_planar() -> None:
    """MR Example 4.2: 3R planar open chain PoE vs. classical trigonometry."""
    L1, L2, L3 = 1.0, 0.8, 0.6
    M = [
        [1.0, 0.0, 0.0, L1 + L2 + L3],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
    S_list = [
        [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0, -L1, 0.0],
        [0.0, 0.0, 1.0, 0.0, -(L1 + L2), 0.0],
    ]
    thetas = [math.radians(30.0), math.radians(45.0), math.radians(-20.0)]
    T_poe = fk_space(M, S_list, thetas)

    t1, t2, t3 = thetas
    x_trig = L1 * math.cos(t1) + L2 * math.cos(t1 + t2) + L3 * math.cos(t1 + t2 + t3)
    y_trig = L1 * math.sin(t1) + L2 * math.sin(t1 + t2) + L3 * math.sin(t1 + t2 + t3)
    phi_trig = t1 + t2 + t3

    err_pos = math.hypot(T_poe[0][3] - x_trig, T_poe[1][3] - y_trig)
    phi_poe = math.atan2(T_poe[1][0], T_poe[0][0])
    err_phi = abs(phi_poe - phi_trig)
    assert err_pos < 1e-12 and err_phi < 1e-12

    print("[1] 3R Planar Open Chain (MR Ex. 4.2)")
    print(f"    PoE position:  ({T_poe[0][3]:.4f}, {T_poe[1][3]:.4f}), phi = {math.degrees(phi_poe):.2f} deg")
    print(f"    Trig position: ({x_trig:.4f}, {y_trig:.4f}), phi = {math.degrees(phi_trig):.2f} deg")
    print(f"    Max error:     {max(err_pos, err_phi):.2e}\n")


def verify_ur5() -> None:
    """MR Example 4.5: Universal Robots UR5 6R arm at theta = (0, -pi/2, 0, 0, pi/2, 0)."""
    W1, W2 = 0.109, 0.082
    L1, L2 = 0.425, 0.392
    H1, H2 = 0.089, 0.095

    M = [
        [-1.0, 0.0, 0.0, L1 + L2],
        [0.0, 0.0, 1.0, W1 + W2],
        [0.0, 1.0, 0.0, H1 - H2],
        [0.0, 0.0, 0.0, 1.0],
    ]
    S_list = [
        [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, -H1, 0.0, 0.0],
        [0.0, 1.0, 0.0, -H1, 0.0, L1],
        [0.0, 1.0, 0.0, -H1, 0.0, L1 + L2],
        [0.0, 0.0, -1.0, -W1, L1 + L2, 0.0],
        [0.0, 1.0, 0.0, H2 - H1, 0.0, L1 + L2],
    ]

    thetas = [0.0, -math.pi / 2, 0.0, 0.0, math.pi / 2, 0.0]
    T_space = fk_space(M, S_list, thetas)

    Ad_Minv = adjoint(se3_inv(M))
    B_list = [matvec(Ad_Minv, S) for S in S_list]
    T_body = fk_body(M, B_list, thetas)

    T_expected = [
        [0.0, -1.0, 0.0, 0.095],
        [1.0, 0.0, 0.0, 0.109],
        [0.0, 0.0, 1.0, 0.988],
        [0.0, 0.0, 0.0, 1.0],
    ]
    err_book = frobenius_diff(T_space, T_expected)
    err_dual = frobenius_diff(T_space, T_body)
    assert err_book < 1e-12 and err_dual < 1e-12

    print("[2] Universal Robots UR5 6R Arm (MR Ex. 4.5)")
    print("    theta = (0, -pi/2, 0, 0, pi/2, 0)")
    print(f"    End-effector p (m): ({T_space[0][3]:.3f}, {T_space[1][3]:.3f}, {T_space[2][3]:.3f})")
    print(f"    ||T_space - T_book||_F = {err_book:.2e}")
    print(f"    ||T_space - T_body||_F = {err_dual:.2e}\n")


def verify_rrprrr_and_6r_duality() -> None:
    """MR Ex. 4.4 (RRPRRR with prismatic joint) & Ex. 4.3/4.6 (6R Space vs Body)."""
    L1, L2 = 0.5, 0.4
    M_p = [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, L1 + L2],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
    S_p = [
        [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0, 1.0, 0.0],  # Joint 3: prismatic along +y_s
        [0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0, 0.0, 0.0, -L1],
        [0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
    ]
    th_p = [0.4, -0.3, 0.25, 0.5, -0.2, 0.7]
    T_ps = fk_space(M_p, S_p, th_p)
    Ad_Mp_inv = adjoint(se3_inv(M_p))
    T_pb = fk_body(M_p, [matvec(Ad_Mp_inv, S) for S in S_p], th_p)
    err_p = frobenius_diff(T_ps, T_pb)
    assert err_p < 1e-12

    # 6R chain (MR Ex. 4.3 & Ex. 4.6)
    L = 0.3
    M_6 = [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 3.0 * L],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
    S_6 = [
        [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
        [-1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [-1.0, 0.0, 0.0, 0.0, 0.0, L],
        [-1.0, 0.0, 0.0, 0.0, 0.0, 2.0 * L],
        [0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
    ]
    B_6_book = [
        [0.0, 0.0, 1.0, -3.0 * L, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
        [-1.0, 0.0, 0.0, 0.0, 0.0, -3.0 * L],
        [-1.0, 0.0, 0.0, 0.0, 0.0, -2.0 * L],
        [-1.0, 0.0, 0.0, 0.0, 0.0, -L],
        [0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
    ]
    Ad_M6_inv = adjoint(se3_inv(M_6))
    B_6_calc = [matvec(Ad_M6_inv, S) for S in S_6]
    err_B = frobenius_diff(B_6_calc, B_6_book)
    th_6 = [0.2, -0.5, 0.3, 0.6, -0.4, 0.8]
    err_6 = frobenius_diff(fk_space(M_6, S_6, th_6), fk_body(M_6, B_6_book, th_6))
    assert err_B < 1e-12 and err_6 < 1e-12

    print("[3] RRPRRR Prismatic Chain & 6R Space/Body Duality (MR Ex. 4.3, 4.4, 4.6)")
    print(f"    RRPRRR end-effector p (m): ({T_ps[0][3]:.4f}, {T_ps[1][3]:.4f}, {T_ps[2][3]:.4f})")
    print(f"    RRPRRR ||T_space - T_body||_F = {err_p:.2e}")
    print(f"    6R ||Ad_(M^-1) S - B_book||_F = {err_B:.2e}")
    print(f"    6R ||T_space - T_body||_F     = {err_6:.2e}")


if __name__ == "__main__":
    verify_3r_planar()
    verify_ur5()
    verify_rrprrr_and_6r_duality()
    print("\nAll PoE forward kinematics checks passed!")
