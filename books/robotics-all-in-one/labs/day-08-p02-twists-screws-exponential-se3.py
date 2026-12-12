#!/usr/bin/env python3
"""
Day 08 Lab: Twists, Screw Theory & Exponential Coordinates on SE(3)
Based on Modern Robotics §3.3.2–3.3.3 (Lynch & Park).
Zero external dependencies (Python standard library only).

Implements from scratch:
  1. Skew-symmetric [w] in so(3) and 4x4 twist matrix [V] in se(3)
  2. 6x6 Adjoint map [Ad_T] transforming twists/screws between frames
  3. Matrix Exponential exp([S] * theta) on SE(3) (Proposition 3.25)
  4. Matrix Logarithm log(T) on SE(3) (Chasles–Mozzi constructive algorithm)
  5. Exact verification of MR Example 3.23 (3-wheeled car) & Example 3.26 (planar screw)

Run:
    python3 day-08-p02-twists-screws-exponential-se3.py
"""

import math
from typing import List, Tuple

Mat = List[List[float]]
Vec = List[float]


def eye(n: int) -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def matmul(A: Mat, B: Mat) -> Mat:
    n, m, p = len(A), len(B), len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(m)) for j in range(p)] for i in range(n)]


def matvec(A: Mat, v: Vec) -> Vec:
    return [sum(A[i][k] * v[k] for k in range(len(v))) for i in range(len(A))]


def matadd(A: Mat, B: Mat) -> Mat:
    return [[A[i][j] + B[i][j] for j in range(len(A[0]))] for i in range(len(A))]


def matscale(c: float, A: Mat) -> Mat:
    return [[c * A[i][j] for j in range(len(A[0]))] for i in range(len(A))]


def transpose(A: Mat) -> Mat:
    return [[A[j][i] for j in range(len(A))] for i in range(len(A[0]))]


def dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def cross(a: Vec, b: Vec) -> Vec:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def norm(v: Vec) -> float:
    return math.sqrt(dot(v, v))


def allclose_mat(A: Mat, B: Mat, tol: float = 1e-8) -> bool:
    return all(abs(A[i][j] - B[i][j]) <= tol for i in range(len(A)) for j in range(len(A[0])))


def allclose_vec(a: Vec, b: Vec, tol: float = 1e-8) -> bool:
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def skew(w: Vec) -> Mat:
    """Convert 3-vector w to 3x3 skew-symmetric matrix [w] in so(3)."""
    wx, wy, wz = w
    return [
        [0.0, -wz,  wy],
        [wz,  0.0, -wx],
        [-wy,  wx, 0.0],
    ]


def unskew(W: Mat) -> Vec:
    """Extract 3-vector w from 3x3 skew-symmetric matrix [w]."""
    return [W[2][1], W[0][2], W[1][0]]


def vec_to_se3(V: Vec) -> Mat:
    """Convert 6D twist/screw V = (w, v) to 4x4 matrix [V] in se(3)."""
    W = skew(V[:3])
    return [
        [W[0][0], W[0][1], W[0][2], V[3]],
        [W[1][0], W[1][1], W[1][2], V[4]],
        [W[2][0], W[2][1], W[2][2], V[5]],
        [0.0,     0.0,     0.0,     0.0],
    ]


def inv_se3(T: Mat) -> Mat:
    """Analytical inverse of T = (R, p) in SE(3)."""
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    Rt = transpose(R)
    neg_Rt_p = [-x for x in matvec(Rt, p)]
    return [
        [Rt[0][0], Rt[0][1], Rt[0][2], neg_Rt_p[0]],
        [Rt[1][0], Rt[1][1], Rt[1][2], neg_Rt_p[1]],
        [Rt[2][0], Rt[2][1], Rt[2][2], neg_Rt_p[2]],
        [0.0,      0.0,      0.0,      1.0],
    ]


def adjoint(T: Mat) -> Mat:
    """Compute 6x6 Adjoint matrix [Ad_T] = [[R, 0], [[p]R, R]] (MR Def. 3.20)."""
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    pR = matmul(skew(p), R)
    Ad = [[0.0] * 6 for _ in range(6)]
    for i in range(3):
        for j in range(3):
            Ad[i][j] = R[i][j]
            Ad[i + 3][j] = pR[i][j]
            Ad[i + 3][j + 3] = R[i][j]
    return Ad


def screw_to_axis(q: Vec, s_hat: Vec, h: float) -> Vec:
    """Build normalized screw axis S = (w, v) from point q, direction s_hat, pitch h."""
    n = norm(s_hat)
    w = [x / n for x in s_hat]
    wxq = cross(w, q)
    v = [-wxq[i] + h * w[i] for i in range(3)]
    return w + v


def matrix_exp6(S: Vec, theta: float) -> Mat:
    """Matrix exponential on SE(3): T = exp([S] * theta) (MR Prop. 3.25)."""
    w, v = S[:3], S[3:]
    w_norm = norm(w)
    if w_norm < 1e-10:
        return [
            [1.0, 0.0, 0.0, v[0] * theta],
            [0.0, 1.0, 0.0, v[1] * theta],
            [0.0, 0.0, 1.0, v[2] * theta],
            [0.0, 0.0, 0.0, 1.0],
        ]
    w_hat = [x / w_norm for x in w]
    v_hat = [x / w_norm for x in v]
    th = theta * w_norm
    W = skew(w_hat)
    W2 = matmul(W, W)
    I3 = eye(3)
    R = matadd(matadd(I3, matscale(math.sin(th), W)), matscale(1.0 - math.cos(th), W2))
    G = matadd(
        matadd(matscale(th, I3), matscale(1.0 - math.cos(th), W)),
        matscale(th - math.sin(th), W2),
    )
    p = matvec(G, v_hat)
    return [
        [R[0][0], R[0][1], R[0][2], p[0]],
        [R[1][0], R[1][1], R[1][2], p[1]],
        [R[2][0], R[2][1], R[2][2], p[2]],
        [0.0,     0.0,     0.0,     1.0],
    ]


def matrix_log3(R: Mat) -> Tuple[Vec, float]:
    """Matrix logarithm on SO(3): returns (unit_w, theta)."""
    tr = R[0][0] + R[1][1] + R[2][2]
    cos_th = max(-1.0, min(1.0, (tr - 1.0) / 2.0))
    theta = math.acos(cos_th)
    if theta < 1e-10:
        return [0.0, 0.0, 0.0], 0.0
    if abs(theta - math.pi) < 1e-6:
        for i in range(3):
            if 1.0 + R[i][i] > 1e-6:
                col = [R[0][i], R[1][i], R[2][i]]
                col[i] += 1.0
                denom = math.sqrt(2.0 * (1.0 + R[i][i]))
                return [c / denom for c in col], theta
    factor = 1.0 / (2.0 * math.sin(theta))
    W = [[(R[i][j] - R[j][i]) * factor for j in range(3)] for i in range(3)]
    return unskew(W), theta


def matrix_log6(T: Mat) -> Tuple[Vec, float]:
    """Matrix logarithm on SE(3): returns (normalized_screw_S, theta) (MR §3.3.3.2)."""
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    if allclose_mat(R, eye(3), tol=1e-9):
        theta = norm(p)
        if theta < 1e-10:
            return [0.0] * 6, 0.0
        return [0.0, 0.0, 0.0] + [x / theta for x in p], theta
    w_hat, theta = matrix_log3(R)
    W = skew(w_hat)
    W2 = matmul(W, W)
    c2 = (1.0 / theta) - 0.5 / math.tan(theta / 2.0)
    G_inv = matadd(matadd(matscale(1.0 / theta, eye(3)), matscale(-0.5, W)), matscale(c2, W2))
    v_hat = matvec(G_inv, p)
    return w_hat + v_hat, theta


def fmt(v: Vec) -> str:
    return "[" + ", ".join(f"{x: .4f}" for x in v) + "]"


def run_demo() -> None:
    print("=== 1. MR Example 3.23: 3-Wheeled Car Spatial vs. Body Twist ===")
    T_sb = [
        [-1.0, 0.0,  0.0, 4.0],
        [ 0.0, 1.0,  0.0, 0.4],
        [ 0.0, 0.0, -1.0, 0.0],
        [ 0.0, 0.0,  0.0, 1.0],
    ]
    V_b = [0.0, 0.0, -2.0, 2.8, 4.0, 0.0]
    V_s = matvec(adjoint(T_sb), V_b)
    V_s_expected = [0.0, 0.0, 2.0, -2.0, -4.0, 0.0]
    print("V_b                =", fmt(V_b))
    print("V_s = [Ad_Tsb] V_b =", fmt(V_s))
    assert allclose_vec(V_s, V_s_expected)
    assert allclose_mat(vec_to_se3(V_s), matmul(matmul(T_sb, vec_to_se3(V_b)), inv_se3(T_sb)))
    print("Verified: [V_s] == T_sb [V_b] T_sb^-1 and [Ad_Tsb] V_b == (0,0,2,-2,-4,0)\n")

    print("=== 2. MR Example 3.26: Planar Screw Displacement (log6 & exp6) ===")
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    c60, s60 = math.cos(math.radians(60)), math.sin(math.radians(60))
    T_sb2 = [
        [c30, -s30, 0.0, 1.0],
        [s30,  c30, 0.0, 2.0],
        [0.0,  0.0, 1.0, 0.0],
        [0.0,  0.0, 0.0, 1.0],
    ]
    T_sc2 = [
        [c60, -s60, 0.0, 2.0],
        [s60,  c60, 0.0, 1.0],
        [0.0,  0.0, 1.0, 0.0],
        [0.0,  0.0, 0.0, 1.0],
    ]
    T_rel = matmul(T_sc2, inv_se3(T_sb2))
    S_26, th_26 = matrix_log6(T_rel)
    q_26 = cross(S_26[:3], S_26[3:])  # Closest point on screw axis to origin (h=0)
    print(f"theta = {math.degrees(th_26):.2f} deg ({th_26:.4f} rad)")
    print("S     =", fmt(S_26))
    print("q     =", fmt(q_26), "(MR Fig. 3.20: (3.37, 3.37, 0))")
    assert abs(math.degrees(th_26) - 30.0) < 1e-8
    assert allclose_mat(matmul(matrix_exp6(S_26, th_26), T_sb2), T_sc2)
    print("Verified: exp([S]*theta) @ T_sb == T_sc\n")

    print("=== 3. 3D Helical Screw Motion Round-Trip (Chasles–Mozzi) ===")
    q_3d = [0.0, 2.0, 0.0]
    s_hat = [0.0, 0.0, 1.0]
    h_3d = 0.5  # m/rad pitch
    theta_3d = math.radians(120.0)
    S_3d = screw_to_axis(q_3d, s_hat, h_3d)
    T_3d = matrix_exp6(S_3d, theta_3d)
    S_rec, th_rec = matrix_log6(T_3d)
    h_rec = dot(S_rec[:3], S_rec[3:])
    print("Original S  =", fmt(S_3d), f"| theta = {math.degrees(theta_3d):.1f} deg | h = {h_3d:.4f}")
    print("Recovered S =", fmt(S_rec), f"| theta = {math.degrees(th_rec):.1f} deg | h = {h_rec:.4f}")
    assert allclose_vec(S_3d, S_rec) and abs(theta_3d - th_rec) < 1e-8
    T_rec = matrix_exp6(S_rec, th_rec)
    err = math.sqrt(sum((T_rec[i][j] - T_3d[i][j]) ** 2 for i in range(4) for j in range(4)))
    print(f"Round-trip Frobenius error ||exp(log(T)) - T|| = {err:.2e}")


if __name__ == "__main__":
    run_demo()
