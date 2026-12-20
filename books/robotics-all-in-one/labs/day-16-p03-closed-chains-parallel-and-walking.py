#!/usr/bin/env python3
"""
Day 16 Lab: Closed Chains, Parallel Robots (Stewart-Gough & 3xRPR) & Quadruped Walking Legs
Synthesizes Modern Robotics (Ch. 7) & Robotics, Vision and Control (§7.6-7.7).
Pure Python standard library (zero external dependencies) for instant portability.

Demonstrates from first principles:
  1. 3xRPR Planar Parallel Mechanism: Analytical IK, Actuator Singularity (MR Fig 7.3a) & Twin FK Branches (Fig 7.3b)
  2. Stewart-Gough 6xSPS: Analytical IK, Statics Power-Duality Inverse Jacobian J_s^-1, and SE(3) Newton-Raphson FK
  3. Quadruped 3-DOF Walking Leg (RVC §7.7): Forward Kinematics sanity checks, Masked Position IK & 3/4-Stance Gait Invariant
"""

import math
from typing import List, Tuple

Vec = List[float]
Mat = List[List[float]]


# ---------------------------------------------------------------------------
# 0. Minimal Pure-Python Linear Algebra Helpers
# ---------------------------------------------------------------------------
def vadd(a: Vec, b: Vec) -> Vec:
    return [x + y for x, y in zip(a, b)]


def vsub(a: Vec, b: Vec) -> Vec:
    return [x - y for x, y in zip(a, b)]


def vscale(s: float, a: Vec) -> Vec:
    return [s * x for x in a]


def norm(a: Vec) -> float:
    return math.sqrt(sum(x * x for x in a))


def cross3(a: Vec, b: Vec) -> Vec:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def matvec(A: Mat, x: Vec) -> Vec:
    return [sum(row[j] * x[j] for j in range(len(x))) for row in A]


def matmul(A: Mat, B: Mat) -> Mat:
    r, k, c = len(A), len(B), len(B[0])
    return [[sum(A[i][t] * B[t][j] for t in range(k)) for j in range(c)] for i in range(r)]


def transpose(A: Mat) -> Mat:
    return [[A[i][j] for i in range(len(A))] for j in range(len(A[0]))]


def eye(n: int) -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def det3(M: Mat) -> float:
    return (
        M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1])
        - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
        + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0])
    )


def solve_linear(A: Mat, b: Vec) -> Vec:
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-14:
            raise ValueError("Singular matrix encountered in solve_linear")
        M[col], M[piv] = M[piv], M[col]
        div = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= div
        for r in range(n):
            if r != col and abs(M[r][col]) > 0.0:
                fac = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= fac * M[col][j]
    return [M[i][n] for i in range(n)]


def exp_so3(w: Vec) -> Mat:
    """Rodrigues' formula: matrix exponential from so(3) to SO(3)."""
    th = norm(w)
    if th < 1e-12:
        return eye(3)
    wx, wy, wz = w[0] / th, w[1] / th, w[2] / th
    W = [[0.0, -wz, wy], [wz, 0.0, -wx], [-wy, wx, 0.0]]
    W2 = matmul(W, W)
    s, c = math.sin(th), 1.0 - math.cos(th)
    I = eye(3)
    return [[I[i][j] + s * W[i][j] + c * W2[i][j] for j in range(3)] for i in range(3)]


def rot_zyx(yaw: float, pitch: float, roll: float) -> Mat:
    cz, sz = math.cos(yaw), math.sin(yaw)
    cy, sy = math.cos(pitch), math.sin(pitch)
    cx, sx = math.cos(roll), math.sin(roll)
    Rz = [[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]]
    Ry = [[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]]
    Rx = [[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]]
    return matmul(matmul(Rz, Ry), Rx)


def fmt_vec(v: Vec, digits: int = 4) -> str:
    return "[" + ", ".join(f"{x:+.{digits}f}" for x in v) + "]"


# ---------------------------------------------------------------------------
# 1. 3xRPR PLANAR PARALLEL MECHANISM (MR §7.1.1 & Fig 7.3)
# ---------------------------------------------------------------------------
def demo_3rpr() -> None:
    print("=== 1. 3xRPR Planar Parallel Mechanism (MR §7.1.1 & Fig 7.3) ===")
    Ra, Rb = 1.32, 0.52
    angs = [math.radians(a) for a in (-150.0, -30.0, 90.0)]
    A = [[Ra * math.cos(t), Ra * math.sin(t)] for t in angs]
    B = [[Rb * math.cos(t), Rb * math.sin(t)] for t in angs]

    def rpr_ik_and_jinv(px: float, py: float, phi_deg: float) -> Tuple[Vec, Mat]:
        phi = math.radians(phi_deg)
        c, s = math.cos(phi), math.sin(phi)
        lengths: Vec = []
        J_inv: Mat = []
        for ai, bi in zip(A, B):
            dx = px + (c * bi[0] - s * bi[1]) - ai[0]
            dy = py + (s * bi[0] + c * bi[1]) - ai[1]
            L = math.hypot(dx, dy)
            nx, ny = dx / L, dy / L
            lengths.append(L)
            # Statics power duality row: [a_i x n_i, n_ix, n_iy]
            J_inv.append([ai[0] * ny - ai[1] * nx, nx, ny])
        return lengths, J_inv

    cases = [
        ("Normal pose", 0.15, 0.10, 25.0),
        ("MR Fig 7.3a Actuator Singularity", 0.0, 0.0, 0.0),
        ("MR Fig 7.3b FK Branch #1 (+35 deg)", 0.0, 0.0, 35.0),
        ("MR Fig 7.3b FK Branch #2 (-35 deg)", 0.0, 0.0, -35.0),
    ]
    for label, px, py, phi in cases:
        s, J_inv = rpr_ik_and_jinv(px, py, phi)
        print(f"  {label:35s} -> s = {fmt_vec(s, 4)}, det(J_s^-1) = {det3(J_inv):+.4f}")

    s_pos, _ = rpr_ik_and_jinv(0.0, 0.0, 35.0)
    s_neg, _ = rpr_ik_and_jinv(0.0, 0.0, -35.0)
    assert all(abs(a - b) < 1e-12 for a, b in zip(s_pos, s_neg)), "Twin FK branches must match!"
    _, J_sing = rpr_ik_and_jinv(0.0, 0.0, 0.0)
    assert abs(det3(J_sing)) < 1e-12, "Symmetric radial pose must be singular!"
    print("  [OK] Verified identical leg lengths on twin FK branches and det=0 at singularity.\n")


# ---------------------------------------------------------------------------
# 2. STEWART-GOUGH 6xSPS IK, STATICS JACOBIAN & SE(3) NEWTON FK (MR §7.1.2, §7.2.1)
# ---------------------------------------------------------------------------
def make_stewart_anchors(r_base: float = 0.50, r_plat: float = 0.30) -> Tuple[List[Vec], List[Vec]]:
    base_deg = (-15.0, 15.0, 105.0, 135.0, 225.0, 255.0)
    plat_deg = (-45.0, 45.0, 75.0, 165.0, 195.0, 285.0)
    A = [[r_base * math.cos(math.radians(a)), r_base * math.sin(math.radians(a)), 0.0] for a in base_deg]
    B = [[r_plat * math.cos(math.radians(a)), r_plat * math.sin(math.radians(a)), 0.0] for a in plat_deg]
    return A, B


def stewart_ik_and_jinv(p: Vec, R: Mat, A: List[Vec], B: List[Vec]) -> Tuple[Vec, Mat]:
    lengths: Vec = []
    J_inv: Mat = []
    for ai, bi in zip(A, B):
        di = vsub(vadd(p, matvec(R, bi)), ai)
        si = norm(di)
        ni = vscale(1.0 / si, di)
        # MR §7.2.1 statics duality: m_i = a_i x n_i = -n_i x a_i => row_i(J_s^-1) = [a_i x n_i, n_i]
        mi = cross3(ai, ni)
        lengths.append(si)
        J_inv.append(mi + ni)
    return lengths, J_inv


def stewart_fk_newton(
    s_target: Vec, A: List[Vec], B: List[Vec], p0: Vec, R0: Mat, tol: float = 1e-10, max_iter: int = 20
) -> Tuple[Vec, Mat, int]:
    p = p0[:]
    R = [row[:] for row in R0]
    for it in range(1, max_iter + 1):
        s, J_inv = stewart_ik_and_jinv(p, R, A, B)
        ds = vsub(s_target, s)
        if norm(ds) < tol:
            return p, R, it - 1
        Vs = solve_linear(J_inv, ds)
        w, v = Vs[:3], Vs[3:]
        dR = exp_so3(w)
        R = matmul(dR, R)
        p = vadd(matvec(dR, p), v)
    return p, R, max_iter


def demo_stewart() -> None:
    print("=== 2. Stewart-Gough 6xSPS IK, Statics Duality & SE(3) Newton FK ===")
    A, B = make_stewart_anchors()
    p_true = [0.08, -0.06, 0.58]
    R_true = rot_zyx(math.radians(12.0), math.radians(-8.0), math.radians(10.0))

    # Closed-form IK (O(1) per leg)
    s_meas, J_inv = stewart_ik_and_jinv(p_true, R_true, A, B)
    print(f"  Analytical IK leg lengths (m): {fmt_vec(s_meas, 5)}")

    # Verify static-kinematic power duality via finite-difference spatial twist
    Vs_test = [0.1, -0.2, 0.15, 0.3, -0.1, 0.25]
    eps = 1e-7
    dR = exp_so3(vscale(eps, Vs_test[:3]))
    p_pert = vadd(matvec(dR, p_true), vscale(eps, Vs_test[3:]))
    R_pert = matmul(dR, R_true)
    s_pert, _ = stewart_ik_and_jinv(p_pert, R_pert, A, B)
    sdot_fd = vscale(1.0 / eps, vsub(s_pert, s_meas))
    sdot_statics = matvec(J_inv, Vs_test)
    duality_err = norm(vsub(sdot_fd, sdot_statics))
    print(f"  Static-kinematic duality ||sdot_FD - J_s^-1 V_s|| = {duality_err:.2e}")
    assert duality_err < 1e-6

    # Numerical FK from neutral home guess
    p_est, R_est, iters = stewart_fk_newton(s_meas, A, B, [0.0, 0.0, 0.50], eye(3))
    pos_err = norm(vsub(p_est, p_true))
    rot_err = math.sqrt(sum((R_est[i][j] - R_true[i][j]) ** 2 for i in range(3) for j in range(3)))
    print(f"  Newton-Raphson FK converged in {iters} iters: pos_err={pos_err:.2e} m, rot_err={rot_err:.2e}")
    assert pos_err < 1e-9 and rot_err < 1e-9
    print("  [OK] Exact recovery of 6D platform pose from 6 leg lengths.\n")


# ---------------------------------------------------------------------------
# 3. QUADRUPED WALKING LEG FK, MASKED IK & 3/4-STANCE GAIT (RVC §7.7)
# ---------------------------------------------------------------------------
def leg_fk_rvc(q: Vec, L1: float = 0.1, L2: float = 0.1) -> Vec:
    """RVC §7.7.1 leg transform chain: Rz(q1) * Rx(q2) * Ty(L1) * Rx(q3) * Tz(L2)."""
    q1, q2, q3 = q
    c1, s1 = math.cos(q1), math.sin(q1)
    c2, s2 = math.cos(q2), math.sin(q2)
    c3, s3 = math.cos(q3), math.sin(q3)
    Rz1 = [[c1, -s1, 0.0], [s1, c1, 0.0], [0.0, 0.0, 1.0]]
    Rx2 = [[1.0, 0.0, 0.0], [0.0, c2, -s2], [0.0, s2, c2]]
    Rx3 = [[1.0, 0.0, 0.0], [0.0, c3, -s3], [0.0, s3, c3]]
    foot_in_hip2 = vadd([0.0, L1, 0.0], matvec(Rx3, [0.0, 0.0, L2]))
    return matvec(Rz1, matvec(Rx2, foot_in_hip2))


def leg_ik_masked(p_target: Vec, q_init: Vec, L1: float = 0.1, L2: float = 0.1) -> Vec:
    """Position-only (mask=[1,1,1,0,0,0]) damped Gauss-Newton IK for 3-DOF walking leg."""
    q = q_init[:]
    eps = 1e-6
    for _ in range(30):
        e = vsub(p_target, leg_fk_rvc(q, L1, L2))
        if norm(e) < 1e-9:
            break
        J = [[0.0] * 3 for _ in range(3)]
        for j in range(3):
            qp = q[:]
            qp[j] += eps
            col = vscale(1.0 / eps, vsub(leg_fk_rvc(qp, L1, L2), leg_fk_rvc(q, L1, L2)))
            for i in range(3):
                J[i][j] = col[i]
        JT = transpose(J)
        JTJ = matmul(JT, J)
        for i in range(3):
            JTJ[i][i] += 1e-6
        dq = solve_linear(JTJ, matvec(JT, e))
        q = vadd(q, dq)
    return q


def demo_walking_robot() -> None:
    print("=== 3. Quadruped 3-DOF Leg & 3/4-Stance Wave Gait (RVC §7.7) ===")
    p0 = leg_fk_rvc([0.0, 0.0, 0.0])
    p_q1 = leg_fk_rvc([0.2, 0.0, 0.0])
    p_q2 = leg_fk_rvc([0.0, 0.2, 0.0])
    p_q3 = leg_fk_rvc([0.0, 0.0, 0.2])
    print(f"  FK(0,0,0)   = {fmt_vec(p0, 4)}  (RVC expected: [+0.0000, +0.1000, +0.1000])")
    print(f"  FK(0.2,0,0) = {fmt_vec(p_q1, 4)}  (RVC expected: [-0.0199, +0.0980, +0.1000])")
    print(f"  FK(0,0.2,0) = {fmt_vec(p_q2, 4)}  (RVC expected: [+0.0000, +0.0781, +0.1179])")
    print(f"  FK(0,0,0.2) = {fmt_vec(p_q3, 4)}  (RVC expected: [+0.0000, +0.0801, +0.0980])")
    assert norm(vsub(p0, [0.0, 0.1, 0.1])) < 1e-4
    assert norm(vsub(p_q1, [-0.0199, 0.0980, 0.1000])) < 1e-4

    corners = [
        [0.05, 0.05, 0.05],   # start stance (xf, y, zd)
        [-0.05, 0.05, 0.05],  # end stance   (xb, y, zd)
        [-0.05, 0.05, 0.02],  # top lift     (xb, y, zu)
        [0.05, 0.05, 0.02],   # top return   (xf, y, zu)
    ]
    q_prev = [0.0, 0.3, -0.5]
    max_ik_err = 0.0
    for c in corners:
        q_sol = leg_ik_masked(c, q_prev)
        max_ik_err = max(max_ik_err, norm(vsub(leg_fk_rvc(q_sol), c)))
        q_prev = q_sol
    print(f"  Masked 3-DOF IK max foot-position error across cycle corners: {max_ik_err:.2e} m")
    assert max_ik_err < 1e-8

    phases = (0, 100, 200, 300)
    min_stance = min(sum(((k + ph) % 400) < 300 for ph in phases) for k in range(400))
    print(f"  Minimum legs on ground over 400-step cycle: {min_stance} / 4 (always >= 3 for static stability!)")
    assert min_stance == 3
    print("  [OK] RVC §7.7 quadruped kinematics and 3/4-stance gait invariant verified.")


if __name__ == "__main__":
    demo_3rpr()
    demo_stewart()
    demo_walking_robot()
