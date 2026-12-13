#!/usr/bin/env python3
"""
Day 09 Lab — Spatial Forces (Wrenches) & Velocity–Force Duality
Synthesizes Modern Robotics (MR §3.4–3.5) and Robotics, Vision and Control (RVC §8.3.1).
Pure Python standard library (zero external dependencies).

Run:
    python3 day-09-p02-wrenches-and-velocity-force-duality.py
"""

import math
from typing import List

Mat = List[List[float]]
Vec = List[float]


def skew(v: Vec) -> Mat:
    """Map a 3-vector to its 3x3 skew-symmetric matrix [v] in so(3)."""
    x, y, z = v
    return [
        [0.0, -z, y],
        [z, 0.0, -x],
        [-y, x, 0.0],
    ]


def transpose(A: Mat) -> Mat:
    return [list(col) for col in zip(*A)]


def matmul(A: Mat, B: Mat) -> Mat:
    rows, cols, inner = len(A), len(B[0]), len(B)
    return [[sum(A[i][k] * B[k][j] for k in range(inner)) for j in range(cols)] for i in range(rows)]


def matvec(A: Mat, x: Vec) -> Vec:
    return [sum(a * b for a, b in zip(row, x)) for row in A]


def dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def cross(a: Vec, b: Vec) -> Vec:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def vec_add(a: Vec, b: Vec) -> Vec:
    return [x + y for x, y in zip(a, b)]


def allclose(a: Vec, b: Vec, tol: float = 1e-10) -> bool:
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def fmt(v: Vec, nd: int = 3) -> str:
    return "[" + ", ".join(f"{(0.0 if abs(x) < 1e-12 else x):.{nd}f}" for x in v) + "]"


def adjoint(T: Mat) -> Mat:
    """6x6 Adjoint matrix [Ad_T] for T = [R, p; 0, 1] in SE(3) (MR ordering: [w; v])."""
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


def inv_se3(T: Mat) -> Mat:
    """Analytical inverse of T in SE(3): [R^T, -R^T p; 0, 1]."""
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    Rt = transpose(R)
    neg_Rt_p = [-x for x in matvec(Rt, p)]
    return [
        Rt[0] + [neg_Rt_p[0]],
        Rt[1] + [neg_Rt_p[1]],
        Rt[2] + [neg_Rt_p[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def transform_wrench_mr(T_ab: Mat, F_a: Vec) -> Vec:
    """
    Transform a wrench F_a = (m_a, f_a) in frame {a} into frame {b}:
        F_b = [Ad_{T_ab}]^T F_a   (MR Eq. 3.95 / Prop. 3.27)
    """
    return matvec(transpose(adjoint(T_ab)), F_a)


def rvc_tr2jac(T_ab: Mat) -> Mat:
    """
    RVC §8.3.1 velocity Jacobian ^B J_A = tr2jac(^A T_B) with RVC ordering [v; w].
    Maps spatial velocity in {A} to {B}: ^B nu = ^B J_A * ^A nu.
    """
    R = [row[:3] for row in T_ab[:3]]
    p = [T_ab[0][3], T_ab[1][3], T_ab[2][3]]
    Rt = transpose(R)
    neg_Rt_p_skew = [[-x for x in row] for row in matmul(Rt, skew(p))]
    J = [[0.0] * 6 for _ in range(6)]
    for i in range(3):
        for j in range(3):
            J[i][j] = Rt[i][j]
            J[i][j + 3] = neg_Rt_p_skew[i][j]
            J[i + 3][j + 3] = Rt[i][j]
    return J


def demo_power_invariance() -> None:
    """Verify V_a^T F_a == V_b^T F_b for an arbitrary SE(3) transform and twist-wrench pair."""
    cz, sz = math.cos(math.radians(35.0)), math.sin(math.radians(35.0))
    cx, sx = math.cos(math.radians(-20.0)), math.sin(math.radians(-20.0))
    Rz = [[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]]
    Rx = [[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]]
    R = matmul(Rz, Rx)
    p = [0.4, -0.25, 0.7]
    T_ab = [R[0] + [p[0]], R[1] + [p[1]], R[2] + [p[2]], [0.0, 0.0, 0.0, 1.0]]

    V_b = [0.5, -1.2, 0.8, 0.3, 0.9, -0.4]  # (omega_b, v_b)
    F_a = [1.5, -0.8, 2.2, 4.0, -3.0, 6.5]  # (m_a, f_a)

    V_a = matvec(adjoint(T_ab), V_b)
    F_b = transform_wrench_mr(T_ab, F_a)

    P_a = dot(V_a, F_a)
    P_b = dot(V_b, F_b)
    assert abs(P_a - P_b) < 1e-12, f"Power mismatch: {P_a} vs {P_b}"

    F_a_rec = transform_wrench_mr(inv_se3(T_ab), F_b)
    assert allclose(F_a, F_a_rec)

    print("=== 1. Frame-Invariance of Mechanical Power ===")
    print(f"Power in {{a}}: V_a^T F_a = {P_a:.6f} W")
    print(f"Power in {{b}}: V_b^T F_b = {P_b:.6f} W")
    print(f"Difference   : |P_a - P_b| = {abs(P_a - P_b):.2e} W\n")


def demo_mr_example_3_28() -> None:
    """MR Example 3.28 (pp. 110-111): 6-axis F/T sensor on a robot hand holding an apple."""
    F_h = [0.0, 0.0, 0.0, 0.0, -5.0, 0.0]  # hand 0.5 kg, g = 10 m/s^2, y_h up
    F_a = [0.0, 0.0, 0.0, 0.0, 0.0, 1.0]   # apple 0.1 kg, z_a down

    L1, L2 = 0.10, 0.15  # meters
    T_hf = [
        [1.0, 0.0, 0.0, -L1],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
    T_af = [
        [1.0, 0.0, 0.0, -(L1 + L2)],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]

    F_f_hand = transform_wrench_mr(T_hf, F_h)
    F_f_apple = transform_wrench_mr(T_af, F_a)
    F_f_total = vec_add(F_f_hand, F_f_apple)

    expected = [0.0, 0.0, -0.75, 0.0, -6.0, 0.0]
    assert allclose(F_f_total, expected)

    print("=== 2. MR Example 3.28: 6-Axis F/T Sensor (Hand + Apple) ===")
    print(f"Hand  in {{f}} : {fmt(F_f_hand, 2)}  (Nm, N)")
    print(f"Apple in {{f}} : {fmt(F_f_apple, 2)}  (Nm, N)")
    print(f"Total F_f    : {fmt(F_f_total, 2)}  (m_z = -0.75 Nm, f_y = -6.00 N)\n")


def demo_rvc_section_8_3_1() -> None:
    """RVC §8.3.1 (p. 186): 3 N force along y in frame {B} displaced by +2 m along x."""
    T_AB = [
        [1.0, 0.0, 0.0, 2.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]

    # RVC convention: g = (fx, fy, fz, mx, my, mz)
    J_BA = rvc_tr2jac(T_AB)
    g_B = [0.0, 3.0, 0.0, 0.0, 0.0, 0.0]
    g_A_rvc = matvec(transpose(J_BA), g_B)  # RVC Eq. 8.11

    # MR convention: F = (mx, my, mz, fx, fy, fz)
    F_B_mr = [0.0, 0.0, 0.0, 0.0, 3.0, 0.0]
    F_A_mr = transform_wrench_mr(inv_se3(T_AB), F_B_mr)  # [Ad_{T_BA}]^T F_B

    assert allclose(g_A_rvc, [0.0, 3.0, 0.0, 0.0, 0.0, 6.0])
    assert allclose(F_A_mr, g_A_rvc[3:] + g_A_rvc[:3])

    print("=== 3. RVC §8.3.1 vs MR Cross-Check (2 m Lever Arm, 3 N Force) ===")
    print(f"RVC ^A g = (^B J_A)^T ^B g = {fmt(g_A_rvc, 2)}  [f_x, f_y, f_z, m_x, m_y, m_z]")
    print(f"MR   F_a = [Ad_{{T_ba}}]^T F_b = {fmt(F_A_mr, 2)}  [m_x, m_y, m_z, f_x, f_y, f_z]")
    print("Exact match: 3 N along y_A + 6 Nm moment about z_A!\n")


def demo_line_of_action_invariance() -> None:
    """Sliding a force along its line of action leaves the wrench invariant."""
    f = [0.0, -6.0, 0.0]
    r0 = [0.25, 0.10, 0.0]
    m0 = cross(r0, f)
    for lam in (-2.5, 0.0, 3.7):
        r_shifted = [r0[i] + lam * f[i] for i in range(3)]
        m_shifted = cross(r_shifted, f)
        assert allclose(m0, m_shifted)
    print("=== 4. Line-of-Action Invariance ===")
    print(f"Moment (r + lambda*f) x f = {fmt(m0, 2)} Nm for all lambda in R (verified).\n")


if __name__ == "__main__":
    demo_power_invariance()
    demo_mr_example_3_28()
    demo_rvc_section_8_3_1()
    demo_line_of_action_invariance()
    print("All Day 09 wrench & duality checks passed!")
