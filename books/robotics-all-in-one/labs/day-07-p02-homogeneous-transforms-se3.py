#!/usr/bin/env python3
"""
Day 07 Lab: 3D Homogeneous Transforms SE(3) & Frame Algebra
Synthesizes Modern Robotics §3.3.1 (Lynch & Park) and RVC §2.2.2 (Peter Corke).
Zero external dependencies (Python standard library only).

Run:
    python3 day-07-p02-homogeneous-transforms-se3.py
"""

import math
from typing import List

Mat = List[List[float]]
Vec = List[float]


def eye4() -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def matmul(A: Mat, B: Mat) -> Mat:
    n, m, p = len(A), len(B), len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(m)) for j in range(p)] for i in range(n)]


def matvec(A: Mat, v: Vec) -> Vec:
    return [sum(A[i][k] * v[k] for k in range(len(v))) for i in range(len(A))]


def allclose(A: Mat, B: Mat, tol: float = 1e-9) -> bool:
    return all(abs(A[i][j] - B[i][j]) <= tol for i in range(len(A)) for j in range(len(A[0])))


def allclose_vec(a: Vec, b: Vec, tol: float = 1e-9) -> bool:
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def rot_x(theta: float) -> Mat:
    c, s = math.cos(theta), math.sin(theta)
    return [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]]


def rot_y(theta: float) -> Mat:
    c, s = math.cos(theta), math.sin(theta)
    return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]


def rot_z(theta: float) -> Mat:
    c, s = math.cos(theta), math.sin(theta)
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def make_se3(R: Mat, p: Vec) -> Mat:
    """Pack (R in SO(3), p in R^3) into a 4x4 homogeneous transform T in SE(3)."""
    return [
        [R[0][0], R[0][1], R[0][2], float(p[0])],
        [R[1][0], R[1][1], R[1][2], float(p[1])],
        [R[2][0], R[2][1], R[2][2], float(p[2])],
        [0.0,     0.0,     0.0,     1.0],
    ]


def transl(x: float, y: float, z: float) -> Mat:
    return make_se3([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], [x, y, z])


def trotx(theta: float) -> Mat:
    return make_se3(rot_x(theta), [0.0, 0.0, 0.0])


def se3_inv(T: Mat) -> Mat:
    """Analytical SE(3) inverse: T^{-1} = [[R^T, -R^T p], [0, 1]] (MR Prop. 3.15)."""
    R_T = [[T[j][i] for j in range(3)] for i in range(3)]
    p = [T[0][3], T[1][3], T[2][3]]
    neg_Rt_p = [-val for val in matvec(R_T, p)]
    return make_se3(R_T, neg_Rt_p)


def fmt_mat(M: Mat) -> str:
    return "\n".join("    [" + "  ".join(f"{v:8.3f}" for v in row) + "]" for row in M)


def main() -> None:
    # ------------------------------------------------------------------
    # 1. Verify Analytical Inverse & Homogeneous Point vs. Free Vector
    # ------------------------------------------------------------------
    R_demo = matmul(rot_z(math.radians(35.0)), rot_x(math.radians(20.0)))
    T_demo = make_se3(R_demo, [1.2, -0.5, 0.8])
    T_inv = se3_inv(T_demo)
    assert allclose(matmul(T_demo, T_inv), eye4()), "Analytical inverse failed!"

    pt_h = [1.0, 0.0, 0.0, 1.0]   # Point (rotated + translated)
    vec_h = [1.0, 0.0, 0.0, 0.0]  # Free direction vector (rotated only)
    pt_out = matvec(T_demo, pt_h)
    vec_out = matvec(T_demo, vec_h)
    assert allclose_vec(pt_out[:3], [a + b for a, b in zip(matvec(R_demo, pt_h[:3]), [1.2, -0.5, 0.8])])
    assert allclose_vec(vec_out[:3], matvec(R_demo, vec_h[:3]))
    print("[1] Analytical SE(3) inverse & point-vs-vector check: PASS")
    print(f"    Point  [1,0,0,1]^T -> {[round(x, 4) for x in pt_out[:3]]}")
    print(f"    Vector [1,0,0,0]^T -> {[round(x, 4) for x in vec_out[:3]]}")

    # ------------------------------------------------------------------
    # 2. Pre-Multiply (Fixed {s}) vs. Post-Multiply (Body {b}) (MR Fig. 3.15)
    # ------------------------------------------------------------------
    T_sb = [
        [0.0,  0.0, 1.0,  0.0],
        [0.0, -1.0, 0.0, -2.0],
        [1.0,  0.0, 0.0,  0.0],
        [0.0,  0.0, 0.0,  1.0],
    ]
    T_op = make_se3(rot_z(math.pi / 2.0), [0.0, 2.0, 0.0])

    T_sb_fixed = matmul(T_op, T_sb)   # Pre-multiply: rotate about z_s, then translate +2 along y_s
    T_sb_body = matmul(T_sb, T_op)    # Post-multiply: translate +2 along y_b, then rotate about z_b

    p_fixed = [T_sb_fixed[i][3] for i in range(3)]
    p_body = [T_sb_body[i][3] for i in range(3)]
    assert allclose_vec(p_fixed, [2.0, 2.0, 0.0])
    assert allclose_vec(p_body, [0.0, -4.0, 0.0])
    print("\n[2] MR Fig. 3.15: Fixed-frame (T @ T_sb) vs. Body-frame (T_sb @ T)")
    print(f"    Fixed-frame origin p_sb'  = {[round(x, 3) for x in p_fixed]}")
    print(f"    Body-frame  origin p_sb'' = {[round(x, 3) for x in p_body]}")

    # ------------------------------------------------------------------
    # 3. RVC §2.2.2 Composition Walk: transl(1,0,0) * trotx(pi/2) * transl(0,1,0)
    # ------------------------------------------------------------------
    T_rvc = matmul(matmul(transl(1.0, 0.0, 0.0), trotx(math.pi / 2.0)), transl(0.0, 1.0, 0.0))
    p_rvc = [T_rvc[i][3] for i in range(3)]
    assert allclose_vec(p_rvc, [1.0, 0.0, 1.0])
    print(f"\n[3] RVC §2.2.2 chained walk origin = {[round(x, 3) for x in p_rvc]} (walk +x, rot_x 90°, walk +y_new = +z_old)")

    # ------------------------------------------------------------------
    # 4. Mobile Manipulator + Ceiling Camera Loop (MR Example 3.19, Fig. 3.16)
    # ------------------------------------------------------------------
    s2 = 1.0 / math.sqrt(2.0)
    T_db = [
        [ 0.0,  0.0, -1.0,  250.0],
        [ 0.0, -1.0,  0.0, -150.0],
        [-1.0,  0.0,  0.0,  200.0],
        [ 0.0,  0.0,  0.0,    1.0],
    ]
    T_de = [
        [ 0.0,  0.0, -1.0, 300.0],
        [ 0.0, -1.0,  0.0, 100.0],
        [-1.0,  0.0,  0.0, 120.0],
        [ 0.0,  0.0,  0.0,   1.0],
    ]
    T_ad = [
        [ 0.0,  0.0, -1.0, 400.0],
        [ 0.0, -1.0,  0.0,  50.0],
        [-1.0,  0.0,  0.0, 300.0],
        [ 0.0,  0.0,  0.0,   1.0],
    ]
    T_bc = [
        [0.0, -s2, -s2,  30.0],
        [0.0,  s2, -s2, -40.0],
        [1.0, 0.0, 0.0,  25.0],
        [0.0, 0.0, 0.0,   1.0],
    ]

    # Solve T_ab T_bc T_ce = T_ad T_de using T_ab = T_ad T_db
    T_ac = matmul(matmul(T_ad, T_db), T_bc)
    T_ae = matmul(T_ad, T_de)
    T_ce_via_room = matmul(se3_inv(T_ac), T_ae)

    # Algebraically, T_ad cancels completely: T_ce = T_bc^{-1} T_db^{-1} T_de
    T_ce_direct = matmul(matmul(se3_inv(T_bc), se3_inv(T_db)), T_de)
    assert allclose(T_ce_via_room, T_ce_direct)

    # Verify T_ad-invariance under an arbitrary camera-room calibration perturbation
    R_pert = matmul(rot_z(0.73), rot_y(-0.41))
    T_ad_pert = make_se3(R_pert, [999.0, -420.0, 123.0])
    T_ce_pert = matmul(se3_inv(matmul(matmul(T_ad_pert, T_db), T_bc)), matmul(T_ad_pert, T_de))
    assert allclose(T_ce_via_room, T_ce_pert)
    max_diff = max(abs(T_ce_via_room[i][j] - T_ce_pert[i][j]) for i in range(4) for j in range(4))

    print("\n[4] MR Example 3.19: Grasp Pose T_ce (object {e} in hand frame {c}):")
    print(fmt_mat(T_ce_via_room))
    print(f"    T_ad-invariance verified (max diff under arbitrary camera pose): {max_diff:.2e}")


if __name__ == "__main__":
    main()
