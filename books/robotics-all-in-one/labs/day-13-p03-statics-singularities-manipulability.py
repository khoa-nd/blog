#!/usr/bin/env python3
"""
Day 13 Hands-On Lab: Statics, Kinematic Singularities & Manipulability Ellipsoids
Synthesizes:
  - Modern Robotics (Lynch & Park), Sections 5.2 - 5.4
  - Robotics, Vision and Control (Peter Corke), Sections 8.1.4, 8.2 - 8.3

Pure Python standard library implementation (zero external dependencies):
  1. Static equilibrium duality (tau = J^T F) & virtual power conservation (tau^T qdot = F^T v)
  2. Passive structural load resistance at singularity: Null(J^T)
  3. Velocity vs. Force Manipulability Ellipsoids (A = J J^T, B = A^-1) & V_A * V_B = 1
  4. Three manipulability measures: mu1 (isotropy/cond), mu2 (cond of A), mu3 (Yoshikawa volume)
  5. Near-singularity explosion of exact inverse J^-1 vs. Damped Least Squares (DLS)
  6. Redundant 3R planar arm null-space projection (RVC Eq. 8.10): secondary motion with zero tip disturbance
"""

import math
from typing import List, Tuple

Matrix = List[List[float]]
Vec = List[float]


def transpose(A: Matrix) -> Matrix:
    return [list(col) for col in zip(*A)]


def matmul(A: Matrix, B: Matrix) -> Matrix:
    Bt = transpose(B)
    return [[sum(a * b for a, b in zip(row, col)) for col in Bt] for row in A]


def matvec(A: Matrix, x: Vec) -> Vec:
    return [sum(a * xi for a, xi in zip(row, x)) for row in A]


def dot(u: Vec, v: Vec) -> float:
    return sum(a * b for a, b in zip(u, v))


def norm(v: Vec) -> float:
    return math.sqrt(dot(v, v))


def solve_2x2(A: Matrix, b: Vec) -> Vec:
    """Analytical solution of a 2x2 linear system A x = b."""
    det = A[0][0] * A[1][1] - A[0][1] * A[1][0]
    if abs(det) < 1e-12:
        raise ValueError("2x2 matrix is singular.")
    return [
        ( A[1][1] * b[0] - A[0][1] * b[1]) / det,
        (-A[1][0] * b[0] + A[0][0] * b[1]) / det,
    ]


def inv_2x2(A: Matrix) -> Matrix:
    det = A[0][0] * A[1][1] - A[0][1] * A[1][0]
    if abs(det) < 1e-12:
        raise ValueError("2x2 matrix is singular.")
    return [
        [ A[1][1] / det, -A[0][1] / det],
        [-A[1][0] / det,  A[0][0] / det],
    ]


def jacobian_2r(t1: float, t2: float, L1: float = 1.0, L2: float = 1.0) -> Matrix:
    """Planar 2R positional Jacobian J(theta) in R^{2x2} (MR Eq. 5.1)."""
    s1, c1 = math.sin(t1), math.cos(t1)
    s12, c12 = math.sin(t1 + t2), math.cos(t1 + t2)
    return [
        [-L1 * s1 - L2 * s12, -L2 * s12],
        [ L1 * c1 + L2 * c12,  L2 * c12],
    ]


def jacobian_3r(t1: float, t2: float, t3: float,
                L1: float = 1.0, L2: float = 1.0, L3: float = 0.6) -> Matrix:
    """Planar 3R positional Jacobian J(theta) in R^{2x3} (redundant in x-y)."""
    s1, c1 = math.sin(t1), math.cos(t1)
    s12, c12 = math.sin(t1 + t2), math.cos(t1 + t2)
    s123, c123 = math.sin(t1 + t2 + t3), math.cos(t1 + t2 + t3)
    return [
        [-L1 * s1 - L2 * s12 - L3 * s123, -L2 * s12 - L3 * s123, -L3 * s123],
        [ L1 * c1 + L2 * c12 + L3 * c123,  L2 * c12 + L3 * c123,  L3 * c123],
    ]


def analyze_ellipsoids_2d(J: Matrix) -> Tuple[Tuple[float, float], Tuple[float, float], float, float, float]:
    """Eigen-analysis of A = J J^T (2x2 SPD) for velocity & force ellipsoids."""
    A = matmul(J, transpose(J))
    a, b, d = A[0][0], A[0][1], A[1][1]
    tr = a + d
    disc = math.sqrt(max(0.0, (a - d) ** 2 * 0.25 + b * b))
    l1 = max(0.0, tr * 0.5 + disc)
    l2 = max(0.0, tr * 0.5 - disc)
    s_max, s_min = math.sqrt(l1), math.sqrt(l2)
    vel_axes = (s_max, s_min)
    force_axes = (1.0 / s_max if s_max > 1e-12 else float("inf"),
                  1.0 / s_min if s_min > 1e-12 else float("inf"))
    mu1 = (s_max / s_min) if s_min > 1e-12 else float("inf")
    mu2 = mu1 * mu1
    mu3 = s_max * s_min  # Yoshikawa manipulability sqrt(det(J J^T))
    return vel_axes, force_axes, mu1, mu2, mu3


def dls_velocity_2d(J: Matrix, v_des: Vec, lam: float = 0.15) -> Vec:
    """Damped Least Squares: qdot = J^T (J J^T + lam^2 I)^-1 v_des."""
    A = matmul(J, transpose(J))
    A_damped = [
        [A[0][0] + lam * lam, A[0][1]],
        [A[1][0], A[1][1] + lam * lam],
    ]
    y = solve_2x2(A_damped, v_des)
    return matvec(transpose(J), y)


def nullspace_control_2xn(J: Matrix, v_des: Vec, qdot_null: Vec) -> Tuple[Vec, Vec]:
    """Redundant RRMC (RVC Eq. 8.10): qdot = J^+ v_des + (I - J^+ J) qdot_null."""
    Jt = transpose(J)
    A_inv = inv_2x2(matmul(J, Jt))
    J_pinv = matmul(Jt, A_inv)  # Right Moore-Penrose pseudoinverse (n x 2)
    q_primary = matvec(J_pinv, v_des)
    # Null-space component: qdot_null - J^+ (J qdot_null)
    proj = matvec(J_pinv, matvec(J, qdot_null))
    q_null = [qn - p for qn, p in zip(qdot_null, proj)]
    q_total = [a + b for a, b in zip(q_primary, q_null)]
    return q_primary, q_total


def main() -> None:
    print("=== 1. Statics & Virtual Power Conservation (MR §5.2, RVC §8.3) ===")
    t1, t2 = math.radians(20.0), math.radians(65.0)
    J = jacobian_2r(t1, t2)
    qdot = [0.8, -0.5]
    F_tip = [12.0, -7.5]  # External force at tip (N)

    v_tip = matvec(J, qdot)
    tau = matvec(transpose(J), F_tip)
    power_joints = dot(tau, qdot)
    power_tip = dot(F_tip, v_tip)
    print(f"  tau = J^T F = {[round(x, 4) for x in tau]} N·m")
    print(f"  Joint power (tau^T qdot) = {power_joints:.6f} W")
    print(f"  Tip power   (F^T v_tip)  = {power_tip:.6f} W")
    assert math.isclose(power_joints, power_tip, rel_tol=1e-9)

    print("\n=== 2. Passive Load Resistance at Singularity: Null(J^T) ===")
    J_sing = jacobian_2r(0.0, 0.0)
    F_radial = [100.0, 0.0]  # 100 N push straight along the stretched arm
    tau_sing = matvec(transpose(J_sing), F_radial)
    det_sing = J_sing[0][0] * J_sing[1][1] - J_sing[0][1] * J_sing[1][0]
    print(f"  Stretched det(J(0,0)) = {det_sing:.6f} (singular!)")
    print(f"  External radial force F = {F_radial} N -> required tau = {[round(x, 6) for x in tau_sing]} N·m")
    assert all(abs(x) < 1e-12 for x in tau_sing)

    print("\n=== 3. Velocity vs. Force Ellipsoids & Volume Invariance (MR §5.4) ===")
    for deg in [90.0, 45.0, 15.0, 5.0]:
        Ji = jacobian_2r(0.0, math.radians(deg))
        v_ax, f_ax, mu1, mu2, mu3 = analyze_ellipsoids_2d(Ji)
        vol_prod = (v_ax[0] * v_ax[1]) * (f_ax[0] * f_ax[1])
        print(
            f"  theta2={deg:4.1f}° | vel=({v_ax[0]:.3f}, {v_ax[1]:.3f}) "
            f"| force=({f_ax[0]:.3f}, {f_ax[1]:.3f}) | mu1={mu1:6.2f} | mu3={mu3:.3f} | V_A*V_B={vol_prod:.3f}"
        )
        assert math.isclose(vol_prod, 1.0, rel_tol=1e-9)

    print("\n=== 4. Near-Singularity Resolved-Rate Control: Exact J^-1 vs. DLS (RVC §8.2.1) ===")
    t2_near = math.radians(3.0)
    J_near = jacobian_2r(0.0, t2_near)
    px, py = 1.0 + math.cos(t2_near), math.sin(t2_near)
    r = math.hypot(px, py)
    v_cmd = [0.5 * px / r, 0.5 * py / r]  # 0.5 m/s along radial (nearly forbidden) direction

    qdot_exact = solve_2x2(J_near, v_cmd)
    qdot_dls = dls_velocity_2d(J_near, v_cmd, lam=0.15)
    v_dls = matvec(J_near, qdot_dls)
    err_pct = 100.0 * norm([a - b for a, b in zip(v_dls, v_cmd)]) / norm(v_cmd)
    print(f"  At theta2=3°, radial v_cmd={[round(x, 3) for x in v_cmd]} m/s:")
    print(f"    Exact J^-1 -> qdot = {[round(x, 2) for x in qdot_exact]} rad/s (||qdot|| = {norm(qdot_exact):.2f})")
    print(f"    DLS (λ=.15)-> qdot = {[round(x, 2) for x in qdot_dls]} rad/s (||qdot|| = {norm(qdot_dls):.2f}, vel err = {err_pct:.1f}%)")
    assert norm(qdot_dls) < norm(qdot_exact)

    print("\n=== 5. Redundant 3R Null-Space Self-Motion (RVC §8.2.3, Eq. 8.10) ===")
    J3 = jacobian_3r(math.radians(30.0), math.radians(45.0), math.radians(-35.0))
    v_task = [0.2, -0.1]
    qdot_sec = [0.0, -0.8, 0.4]  # Secondary objective: move elbow away from limit

    q_primary, q_total = nullspace_control_2xn(J3, v_task, qdot_sec)
    q_null_only = [a - b for a, b in zip(q_total, q_primary)]
    disturbance = norm(matvec(J3, q_null_only))
    v_err = norm([a - b for a, b in zip(matvec(J3, q_total), v_task)])
    print(f"  Primary min-norm qdot  = {[round(x, 4) for x in q_primary]}")
    print(f"  Total (primary + null) = {[round(x, 4) for x in q_total]}")
    print(f"  Tip velocity error ||J qdot_total - v_task|| = {v_err:.2e}")
    print(f"  Null-space tip disturbance ||J qdot_null||   = {disturbance:.2e}")
    assert disturbance < 1e-12
    assert v_err < 1e-12
    print("\nAll Day 13 first-principles checks passed!")


if __name__ == "__main__":
    main()
