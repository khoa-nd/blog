#!/usr/bin/env python3
"""
Day 11 Lab: Denavit-Hartenberg Parameters (Standard & Modified),
Algebraic Bridge to Product of Exponentials (PoE), Ill-Conditioning,
and URDF Tree Forward Kinematics.

Synthesizes:
  - Lynch & Park, Modern Robotics (MR §4.2, Appendix C)
  - Peter Corke, Robotics, Vision and Control (RVC §7.1-7.2, §7.5)

Zero external dependencies (Python standard library only).

Run:
    python3 day-11-p03-dh-parameters-and-urdf.py
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

Mat = List[List[float]]
Vec = List[float]


# ---------------------------------------------------------------------------
# 1. Pure-Python Matrix & SE(3) Lie Algebra Primitives
# ---------------------------------------------------------------------------
def eye(n: int) -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def matmul(A: Mat, B: Mat) -> Mat:
    n, m, p = len(A), len(B), len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(m)) for j in range(p)] for i in range(n)]


def matvec(A: Mat, v: Vec) -> Vec:
    return [sum(A[i][k] * v[k] for k in range(len(v))) for i in range(len(A))]


def cross(a: Vec, b: Vec) -> Vec:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def norm(v: Vec) -> float:
    return math.sqrt(sum(x * x for x in v))


def frobenius_diff(A: Mat, B: Mat) -> float:
    return math.sqrt(sum((A[i][j] - B[i][j]) ** 2 for i in range(len(A)) for j in range(len(A[0]))))


def se3_inv(T: Mat) -> Mat:
    """Analytical inverse of T = [R, p; 0, 1] in SE(3): [R^T, -R^T p; 0, 1]."""
    RT = [[T[j][i] for j in range(3)] for i in range(3)]
    p = [T[i][3] for i in range(3)]
    p_inv = [-sum(RT[i][k] * p[k] for k in range(3)) for i in range(3)]
    return [
        [RT[0][0], RT[0][1], RT[0][2], p_inv[0]],
        [RT[1][0], RT[1][1], RT[1][2], p_inv[1]],
        [RT[2][0], RT[2][1], RT[2][2], p_inv[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def rot_x(alpha: float) -> Mat:
    c, s = math.cos(alpha), math.sin(alpha)
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, c, -s, 0.0],
        [0.0, s, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def rot_y(beta: float) -> Mat:
    c, s = math.cos(beta), math.sin(beta)
    return [
        [c, 0.0, s, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [-s, 0.0, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def rot_z(theta: float) -> Mat:
    c, s = math.cos(theta), math.sin(theta)
    return [
        [c, -s, 0.0, 0.0],
        [s, c, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def trans(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Mat:
    return [
        [1.0, 0.0, 0.0, x],
        [0.0, 1.0, 0.0, y],
        [0.0, 0.0, 1.0, z],
        [0.0, 0.0, 0.0, 1.0],
    ]


def vec_to_so3(w: Vec) -> Mat:
    return [
        [0.0, -w[2], w[1]],
        [w[2], 0.0, -w[0]],
        [-w[1], w[0], 0.0],
    ]


def vec_to_se3(S: Vec) -> Mat:
    W = vec_to_so3(S[:3])
    return [
        [W[0][0], W[0][1], W[0][2], S[3]],
        [W[1][0], W[1][1], W[1][2], S[4]],
        [W[2][0], W[2][1], W[2][2], S[5]],
        [0.0, 0.0, 0.0, 0.0],
    ]


def se3_to_vec(M: Mat) -> Vec:
    return [M[2][1], M[0][2], M[1][0], M[0][3], M[1][3], M[2][3]]


def matrix_exp6(S: Vec, theta: float) -> Mat:
    """Rodrigues matrix exponential exp([S] * theta) on SE(3)."""
    w = S[:3]
    v = S[3:]
    wn = norm(w)
    if wn < 1e-10:
        return trans(v[0] * theta, v[1] * theta, v[2] * theta)
    wh = [x / wn for x in w]
    vh = [x / wn for x in v]
    th = theta * wn
    W = vec_to_so3(wh)
    W2 = matmul(W, W)
    s, c = math.sin(th), math.cos(th)
    I3 = eye(3)
    R = [[I3[i][j] + s * W[i][j] + (1.0 - c) * W2[i][j] for j in range(3)] for i in range(3)]
    G = [
        [I3[i][j] * th + (1.0 - c) * W[i][j] + (th - s) * W2[i][j] for j in range(3)]
        for i in range(3)
    ]
    p = matvec(G, vh)
    return [
        [R[0][0], R[0][1], R[0][2], p[0]],
        [R[1][0], R[1][1], R[1][2], p[1]],
        [R[2][0], R[2][1], R[2][2], p[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


# ---------------------------------------------------------------------------
# 2. Standard D-H (RVC §7.1-7.2) vs. Modified / Craig D-H (MR Appendix C)
# ---------------------------------------------------------------------------
def dh_standard(theta: float, d: float, a: float, alpha: float) -> Mat:
    """Standard D-H (RVC Eq. 7.1): Rot_z(theta) Trans_z(d) Trans_x(a) Rot_x(alpha)."""
    ct, st = math.cos(theta), math.sin(theta)
    ca, sa = math.cos(alpha), math.sin(alpha)
    return [
        [ct, -st * ca, st * sa, a * ct],
        [st, ct * ca, -ct * sa, a * st],
        [0.0, sa, ca, d],
        [0.0, 0.0, 0.0, 1.0],
    ]


def dh_modified(alpha_prev: float, a_prev: float, d: float, phi: float) -> Mat:
    """Modified / Craig D-H (MR Eq. C.2): Rot_x(alpha_{i-1}) Trans_x(a_{i-1}) Trans_z(d_i) Rot_z(phi_i)."""
    cf, sf = math.cos(phi), math.sin(phi)
    ca, sa = math.cos(alpha_prev), math.sin(alpha_prev)
    return [
        [cf, -sf, 0.0, a_prev],
        [sf * ca, cf * ca, -sa, -d * sa],
        [sf * sa, cf * sa, ca, d * ca],
        [0.0, 0.0, 0.0, 1.0],
    ]


def fk_dh_standard(table: List[Tuple[float, float, float, float, str]], q: Vec) -> Mat:
    """Forward kinematics for Standard D-H table: (d, a, alpha, offset, type)."""
    T = eye(4)
    for (d, a, alpha, offset, jtype), qi in zip(table, q):
        if jtype == "R":
            T = matmul(T, dh_standard(qi + offset, d, a, alpha))
        else:
            T = matmul(T, dh_standard(offset, qi + d, a, alpha))
    return T


def fk_dh_modified(table: List[Tuple[float, float, float, float, str]], q: Vec) -> Mat:
    """Forward kinematics for Modified D-H table: (alpha_{i-1}, a_{i-1}, d_i, phi_offset, type)."""
    T = eye(4)
    for (alpha_prev, a_prev, d, phi_offset, jtype), qi in zip(table, q):
        if jtype == "R":
            T = matmul(T, dh_modified(alpha_prev, a_prev, d, qi + phi_offset))
        else:
            T = matmul(T, dh_modified(alpha_prev, a_prev, qi + d, phi_offset))
    return T


# ---------------------------------------------------------------------------
# 3. Algebraic Bridge: Modified D-H -> Space-Form PoE (MR App. C §C.5)
# ---------------------------------------------------------------------------
def modified_dh_to_poe(
    table: List[Tuple[float, float, float, float, str]]
) -> Tuple[Mat, List[Vec]]:
    """
    Convert Modified D-H table into Space-Form PoE (M, S_list) via
    the similarity identity M exp(P) = exp(M P M^{-1}) M (MR Eq. C.10-C.13).
    """
    M_cum = eye(4)
    S_list: List[Vec] = []
    for alpha_prev, a_prev, d, phi_offset, jtype in table:
        if jtype == "R":
            M_i = matmul(
                matmul(rot_x(alpha_prev), trans(x=a_prev)),
                matmul(trans(z=d), rot_z(phi_offset)),
            )
            A_i = [0.0, 0.0, 1.0, 0.0, 0.0, 0.0]  # local z-rotation
        else:
            M_i = matmul(
                matmul(rot_x(alpha_prev), trans(x=a_prev)),
                matmul(rot_z(phi_offset), trans(z=d)),
            )
            A_i = [0.0, 0.0, 0.0, 0.0, 0.0, 1.0]  # local z-translation
        M_cum = matmul(M_cum, M_i)
        S_mat = matmul(matmul(M_cum, vec_to_se3(A_i)), se3_inv(M_cum))
        S_list.append(se3_to_vec(S_mat))
    return M_cum, S_list


def fk_poe_space(M: Mat, S_list: List[Vec], q: Vec) -> Mat:
    T = eye(4)
    for S_i, qi in zip(S_list, q):
        T = matmul(T, matrix_exp6(S_i, qi))
    return matmul(T, M)


# ---------------------------------------------------------------------------
# 4. URDF Serial Chain Forward Kinematics (MR §4.2, Fig. 4.11 UR5)
# ---------------------------------------------------------------------------
def urdf_origin_transform(xyz: Vec, rpy: Vec) -> Mat:
    """URDF fixed-axis roll(x) -> pitch(y) -> yaw(z): Trans(xyz) Rz(y) Ry(p) Rx(r)."""
    r, p, y = rpy
    return matmul(trans(*xyz), matmul(rot_z(y), matmul(rot_y(p), rot_x(r))))


def fk_urdf_chain(joints: List[Dict], q: Vec) -> Mat:
    T = eye(4)
    q_idx = 0
    for j in joints:
        T = matmul(T, urdf_origin_transform(j["xyz"], j["rpy"]))
        jtype = j["type"]
        if jtype in ("revolute", "continuous", "prismatic"):
            ax = j["axis"]
            an = norm(ax)
            u = [x / an for x in ax]
            S_local = (u + [0.0, 0.0, 0.0]) if jtype != "prismatic" else ([0.0, 0.0, 0.0] + u)
            T = matmul(T, matrix_exp6(S_local, q[q_idx]))
            q_idx += 1
    return T


def fmt_vec(v: Vec, decimals: int = 4) -> str:
    return "[" + ", ".join(f"{x:+.{decimals}f}" for x in v) + "]"


# ---------------------------------------------------------------------------
# 5. Demonstrations & Textbook Verification
# ---------------------------------------------------------------------------
def main() -> None:
    print("=== 1. Puma 560 Forward Kinematics (Standard D-H, RVC §7.2.2) ===")
    puma560_std = [
        (0.0, 0.0, math.pi / 2, 0.0, "R"),
        (0.0, 0.4318, 0.0, 0.0, "R"),
        (0.1500, 0.0203, -math.pi / 2, 0.0, "R"),
        (0.4318, 0.0, math.pi / 2, 0.0, "R"),
        (0.0, 0.0, -math.pi / 2, 0.0, "R"),
        (0.0, 0.0, 0.0, 0.0, "R"),
    ]
    T_qz = fk_dh_standard(puma560_std, [0.0] * 6)
    p_qz = [T_qz[i][3] for i in range(3)]
    print("T(qz) pos [m]:", fmt_vec(p_qz), "(RVC p.145 expects [+0.4521, -0.1500, +0.4318])")
    assert all(abs(a - b) < 1e-4 for a, b in zip(p_qz, [0.4521, -0.1500, 0.4318]))
    assert frobenius_diff([row[:3] for row in T_qz[:3]], eye(3)) < 1e-10

    T_tcp = matmul(T_qz, trans(z=0.2))
    p_tcp = [T_tcp[i][3] for i in range(3)]
    print("T(qz) + 200mm tool:", fmt_vec(p_tcp), "(RVC p.145 expects [+0.4521, -0.1500, +0.6318])")
    assert all(abs(a - b) < 1e-4 for a, b in zip(p_tcp, [0.4521, -0.1500, 0.6318]))

    # RVC §7.2.1 2-link planar robot check
    two_link = [(0.0, 1.0, 0.0, 0.0, "R"), (0.0, 1.0, 0.0, 0.0, "R")]
    T_2r = fk_dh_standard(two_link, [math.pi / 4, -math.pi / 4])
    p_2r = [T_2r[i][3] for i in range(3)]
    print("2R planar (pi/4, -pi/4):", fmt_vec(p_2r), "(RVC p.142 expects [+1.7071, +0.7071, +0.0000])")
    assert all(abs(a - b) < 1e-4 for a, b in zip(p_2r, [1.7071, 0.7071, 0.0]))

    print("\n=== 2. Algebraic Bridge: Modified D-H -> PoE (MR App. C Ex. C.2 RRRP) ===")
    L2 = 0.5
    rrrp_mod = [
        (0.0, 0.0, 0.0, 0.0, "R"),
        (math.pi / 2, 0.0, 0.0, 0.0, "R"),
        (0.0, L2, 0.0, math.pi / 2, "R"),
        (math.pi / 2, 0.0, 0.0, 0.0, "P"),
    ]
    M_poe, S_poe = modified_dh_to_poe(rrrp_mod)
    q_test = [0.4, -0.6, 0.8, 0.25]
    T_dh = fk_dh_modified(rrrp_mod, q_test)
    T_poe = fk_poe_space(M_poe, S_poe, q_test)
    err = frobenius_diff(T_dh, T_poe)
    print(f"Frobenius |T_modDH - T_PoE| on RRRP chain: {err:.2e}")
    assert err < 1e-12
    for idx, S in enumerate(S_poe, 1):
        print(f"  S_{idx}: w={fmt_vec(S[:3], 3)}, v={fmt_vec(S[3:], 3)}")

    print("\n=== 3. D-H Ill-Conditioning Near Parallel Axes (MR App. C §C.6) ===")
    dy = 0.001  # 1 mm manufacturing offset along y between nominally parallel z-axes
    for eps_deg in [10.0, 2.0, 0.5, 0.1, 0.01]:
        eps = math.radians(eps_deg)
        d_jump = dy / math.sin(eps)
        w2 = [0.0, -math.sin(eps), math.cos(eps)]
        q2_pt = [0.4, dy, 0.0]
        v2 = [-c for c in cross(w2, q2_pt)]
        print(
            f"  eps={eps_deg:5.2f} deg -> D-H z-offset jump = {d_jump:8.3f} m | "
            f"PoE w2={fmt_vec(w2, 4)}, v2={fmt_vec(v2, 4)}"
        )

    print("\n=== 4. UR5 URDF Chain Forward Kinematics (MR §4.2, Fig. 4.11) ===")
    ur5_joints = [
        {"name": "joint1", "type": "continuous", "xyz": [0.0, 0.0, 0.089159], "rpy": [0.0, 0.0, 0.0], "axis": [0, 0, 1]},
        {"name": "joint2", "type": "continuous", "xyz": [0.0, 0.13585, 0.0], "rpy": [0.0, math.pi / 2, 0.0], "axis": [0, 1, 0]},
        {"name": "joint3", "type": "continuous", "xyz": [0.0, -0.1197, 0.425], "rpy": [0.0, 0.0, 0.0], "axis": [0, 1, 0]},
        {"name": "joint4", "type": "continuous", "xyz": [0.0, 0.0, 0.39225], "rpy": [0.0, math.pi / 2, 0.0], "axis": [0, 1, 0]},
        {"name": "joint5", "type": "continuous", "xyz": [0.0, 0.093, 0.0], "rpy": [0.0, 0.0, 0.0], "axis": [0, 0, 1]},
        {"name": "joint6", "type": "continuous", "xyz": [0.0, 0.0, 0.09465], "rpy": [0.0, 0.0, 0.0], "axis": [0, 1, 0]},
        {"name": "ee_fixed", "type": "fixed", "xyz": [0.0, 0.0823, 0.0], "rpy": [0.0, 0.0, math.pi / 2], "axis": [0, 0, 0]},
    ]
    T_ur5_zero = fk_urdf_chain(ur5_joints, [0.0] * 6)
    p_ur5 = [T_ur5_zero[i][3] for i in range(3)]
    print("UR5 zero-pose EE pos [m]:", fmt_vec(p_ur5, 6))
    # Expected from MR Fig. 4.11 geometry: x = 0.81725, y = 0.19145, z = -0.005491 m
    assert all(abs(a - b) < 1e-5 for a, b in zip(p_ur5, [0.81725, 0.19145, -0.005491]))
    print("\nAll Day 11 numerical checks passed!")


if __name__ == "__main__":
    main()
