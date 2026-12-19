#!/usr/bin/env python3
"""
Day 15 Lab: Numerical Inverse Kinematics, Pseudoinverses & Redundancy
Synthesizes Modern Robotics (Ch. 6.2–6.4) & Robotics, Vision and Control (Ch. 7.3, 8.2.3, 8.4).
Pure Python standard library (zero external dependencies) for instant portability.

Demonstrates from first principles:
  1. SE(3) Matrix Logarithm & Body-Frame Newton–Raphson IK (reproducing MR Example 6.1)
  2. Near-Singularity Comparison: Pseudoinverse vs. Damped Least Squares vs. Jacobian Transpose
  3. Redundant 3R Planar Arm: Null-Space Secondary Objective & Closed-Loop Joint Drift (MR §6.4)
"""

import math
from typing import List, Tuple

Vec = List[float]
Mat = List[List[float]]


# ---------------------------------------------------------------------------
# 0. Minimal Pure-Python Linear Algebra Helpers
# ---------------------------------------------------------------------------
def zeros(r: int, c: int) -> Mat:
    return [[0.0] * c for _ in range(r)]


def eye(n: int) -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def transpose(A: Mat) -> Mat:
    return [[A[i][j] for i in range(len(A))] for j in range(len(A[0]))]


def matmul(A: Mat, B: Mat) -> Mat:
    r, k, c = len(A), len(B), len(B[0])
    return [[sum(A[i][t] * B[t][j] for t in range(k)) for j in range(c)] for i in range(r)]


def matvec(A: Mat, x: Vec) -> Vec:
    return [sum(row[j] * x[j] for j in range(len(x))) for row in A]


def vadd(a: Vec, b: Vec) -> Vec:
    return [x + y for x, y in zip(a, b)]


def vsub(a: Vec, b: Vec) -> Vec:
    return [x - y for x, y in zip(a, b)]


def vscale(s: float, a: Vec) -> Vec:
    return [s * x for x in a]


def norm(a: Vec) -> float:
    return math.sqrt(sum(x * x for x in a))


def solve_linear(A: Mat, b: Vec) -> Vec:
    """Gaussian elimination with partial pivoting for small dense systems Ax = b."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        if abs(M[col][col]) < 1e-14:
            raise ValueError("Singular matrix encountered in solve_linear")
        for r in range(col + 1, n):
            f = M[r][col] / M[col][col]
            for j in range(col, n + 1):
                M[r][j] -= f * M[col][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def mat_inv(A: Mat) -> Mat:
    n = len(A)
    cols = [solve_linear(A, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return transpose(cols)


def pinv_full_rank(J: Mat) -> Mat:
    """Moore-Penrose pseudoinverse for full-rank tall (m>=n) or fat (n>m) Jacobian."""
    m, n = len(J), len(J[0])
    JT = transpose(J)
    if m >= n:
        # Left pseudoinverse: (J^T J)^-1 J^T (least-squares)
        return matmul(mat_inv(matmul(JT, J)), JT)
    # Right pseudoinverse: J^T (J J^T)^-1 (minimum-norm)
    return matmul(JT, mat_inv(matmul(J, JT)))


def dls_step(J: Mat, err: Vec, damping: float) -> Vec:
    """Damped Least Squares (Levenberg-Marquardt): J^T (J J^T + lambda^2 I)^-1 err."""
    m = len(J)
    JT = transpose(J)
    JJT = matmul(J, JT)
    lam2 = damping * damping
    for i in range(m):
        JJT[i][i] += lam2
    return matvec(JT, solve_linear(JJT, err))


# ---------------------------------------------------------------------------
# 1. Core Lie-Group Primitives: so(3), SO(3), se(3), SE(3)
# ---------------------------------------------------------------------------
def skew(v: Vec) -> Mat:
    return [
        [0.0, -v[2], v[1]],
        [v[2], 0.0, -v[0]],
        [-v[1], v[0], 0.0],
    ]


def unskew(S: Mat) -> Vec:
    return [S[2][1], S[0][2], S[1][0]]


def se3_exp(V_theta: Vec) -> Mat:
    """Matrix exponential exp([V]theta) on SE(3)."""
    w, v = V_theta[:3], V_theta[3:]
    theta = norm(w)
    T = eye(4)
    if theta < 1e-10:
        for i in range(3):
            T[i][3] = v[i]
        return T
    wh = skew(vscale(1.0 / theta, w))
    wh2 = matmul(wh, wh)
    s, c = math.sin(theta), math.cos(theta)
    R = [[(1.0 if i == j else 0.0) + s * wh[i][j] + (1.0 - c) * wh2[i][j] for j in range(3)] for i in range(3)]
    G = [[(theta if i == j else 0.0) + (1.0 - c) * wh[i][j] + (theta - s) * wh2[i][j] for j in range(3)] for i in range(3)]
    p = matvec(G, vscale(1.0 / theta, v))
    for i in range(3):
        for j in range(3):
            T[i][j] = R[i][j]
        T[i][3] = p[i]
    return T


def se3_log(T: Mat) -> Vec:
    """Matrix logarithm log(T) -> 6D twist V = (omega, v) such that exp([V]) = T."""
    R = [[T[i][j] for j in range(3)] for i in range(3)]
    p = [T[i][3] for i in range(3)]
    tr = R[0][0] + R[1][1] + R[2][2]
    cos_theta = max(-1.0, min(1.0, (tr - 1.0) / 2.0))
    theta = math.acos(cos_theta)

    if theta < 1e-10:
        return [0.0, 0.0, 0.0] + p

    if abs(theta - math.pi) < 1e-7:
        idx = max(range(3), key=lambda k: R[k][k])
        axis = [0.0, 0.0, 0.0]
        axis[idx] = math.sqrt((R[idx][idx] + 1.0) / 2.0)
        for j in range(3):
            if j != idx:
                axis[j] = R[idx][j] / (2.0 * axis[idx])
        wh = skew(axis)
        w = vscale(theta, axis)
    else:
        s2 = 2.0 * math.sin(theta)
        wh = [[(R[i][j] - R[j][i]) / s2 for j in range(3)] for i in range(3)]
        w = vscale(theta, unskew(wh))

    wh2 = matmul(wh, wh)
    coef = 1.0 / theta - 0.5 / math.tan(theta / 2.0)
    G_inv = [
        [(1.0 / theta if i == j else 0.0) - 0.5 * wh[i][j] + coef * wh2[i][j] for j in range(3)]
        for i in range(3)
    ]
    v = vscale(theta, matvec(G_inv, p))
    return w + v


def se3_inv(T: Mat) -> Mat:
    R = [[T[i][j] for j in range(3)] for i in range(3)]
    RT = transpose(R)
    p = [T[i][3] for i in range(3)]
    p_inv = vscale(-1.0, matvec(RT, p))
    Ti = eye(4)
    for i in range(3):
        for j in range(3):
            Ti[i][j] = RT[i][j]
        Ti[i][3] = p_inv[i]
    return Ti


def adjoint(T: Mat) -> Mat:
    R = [[T[i][j] for j in range(3)] for i in range(3)]
    p = [T[i][3] for i in range(3)]
    pR = matmul(skew(p), R)
    Ad = zeros(6, 6)
    for i in range(3):
        for j in range(3):
            Ad[i][j] = R[i][j]
            Ad[i + 3][j] = pR[i][j]
            Ad[i + 3][j + 3] = R[i][j]
    return Ad


# ---------------------------------------------------------------------------
# 2. Body-Frame PoE Forward Kinematics, Body Jacobian & Numerical IK
# ---------------------------------------------------------------------------
def fk_body(M: Mat, Blist: List[Vec], theta: Vec) -> Mat:
    T = [row[:] for row in M]
    for B, th in zip(Blist, theta):
        T = matmul(T, se3_exp(vscale(th, B)))
    return T


def jacobian_body(Blist: List[Vec], theta: Vec) -> Mat:
    """Returns 6 x n Body Jacobian J_b(theta)."""
    n = len(theta)
    cols = [B[:] for B in Blist]
    T = eye(4)
    for i in range(n - 2, -1, -1):
        T = matmul(T, se3_exp(vscale(-theta[i + 1], Blist[i + 1])))
        cols[i] = matvec(adjoint(T), Blist[i])
    return transpose(cols)


def ik_body_nr(
    Blist: List[Vec],
    M: Mat,
    T_sd: Mat,
    theta0: Vec,
    eomg: float = 1e-3,
    ev: float = 1e-4,
    max_iter: int = 30,
    method: str = "pinv",
    damping: float = 0.15,
    alpha: float = 0.18,
    verbose: bool = False,
) -> Tuple[Vec, bool, list]:
    theta = theta0[:]
    history = []
    for i in range(max_iter + 1):
        T_sb = fk_body(M, Blist, theta)
        V_b = se3_log(matmul(se3_inv(T_sb), T_sd))
        w_err = norm(V_b[:3])
        v_err = norm(V_b[3:])
        history.append((i, theta[:], (T_sb[0][3], T_sb[1][3]), V_b[:], w_err, v_err))

        if verbose:
            d = [math.degrees(t) for t in theta]
            print(
                f"  i={i:2d} | theta=({d[0]:6.2f} deg, {d[1]:6.2f} deg) "
                f"| xy=({T_sb[0][3]:6.3f}, {T_sb[1][3]:6.3f}) "
                f"| ||w_b||={w_err:.4f} | ||v_b||={v_err:.4f}"
            )

        if w_err < eomg and v_err < ev:
            return theta, True, history
        if i == max_iter:
            break

        Jb = jacobian_body(Blist, theta)
        if method == "pinv":
            dtheta = matvec(pinv_full_rank(Jb), V_b)
        elif method == "dls":
            dtheta = dls_step(Jb, V_b, damping)
        elif method == "transpose":
            dtheta = vscale(alpha, matvec(transpose(Jb), V_b))
        else:
            raise ValueError(f"Unknown method: {method}")

        theta = vadd(theta, dtheta)

    return theta, False, history


# ---------------------------------------------------------------------------
# 3. Redundant 3R Planar Arm: Null-Space Projection & Closed-Loop Drift
# ---------------------------------------------------------------------------
def fk_3r_planar(q: Vec, L=(1.0, 1.0, 1.0)) -> Vec:
    a1 = q[0]
    a2 = q[0] + q[1]
    a3 = q[0] + q[1] + q[2]
    return [
        L[0] * math.cos(a1) + L[1] * math.cos(a2) + L[2] * math.cos(a3),
        L[0] * math.sin(a1) + L[1] * math.sin(a2) + L[2] * math.sin(a3),
    ]


def jac_3r_planar(q: Vec, L=(1.0, 1.0, 1.0)) -> Mat:
    a1 = q[0]
    a2 = q[0] + q[1]
    a3 = q[0] + q[1] + q[2]
    s1, c1 = math.sin(a1), math.cos(a1)
    s2, c2 = math.sin(a2), math.cos(a2)
    s3, c3 = math.sin(a3), math.cos(a3)
    return [
        [-L[0] * s1 - L[1] * s2 - L[2] * s3, -L[1] * s2 - L[2] * s3, -L[2] * s3],
        [ L[0] * c1 + L[1] * c2 + L[2] * c3,  L[1] * c2 + L[2] * c3,  L[2] * c3],
    ]


def main() -> None:
    print("=" * 72)
    print("PART 1: SE(3) Body-Frame Newton–Raphson IK (MR Example 6.1, 2R Arm)")
    print("=" * 72)
    M = [
        [1.0, 0.0, 0.0, 2.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
    Blist = [
        [0.0, 0.0, 1.0, 0.0, 2.0, 0.0],
        [0.0, 0.0, 1.0, 0.0, 1.0, 0.0],
    ]
    theta_target = [math.radians(30.0), math.radians(90.0)]
    T_sd = fk_body(M, Blist, theta_target)
    theta0 = [math.radians(0.0), math.radians(30.0)]

    sol, ok, hist = ik_body_nr(Blist, M, T_sd, theta0, verbose=True)
    assert ok, "MR Example 6.1 must converge!"
    assert abs(math.degrees(sol[0]) - 30.0) < 0.05 and abs(math.degrees(sol[1]) - 90.0) < 0.05
    print(f"  -> Converged in {len(hist) - 1} iterations (exact match to MR p.232)!\n")

    print("=" * 72)
    print("PART 2: Near-Singularity Stress Test (2D Positional IK, theta0 = (0, 1 deg))")
    print("=" * 72)
    p_goal = [0.366, 1.366]
    theta_sing = [math.radians(0.0), math.radians(1.0)]

    def run_2d_ik(method: str, lam: float = 0.25, alpha: float = 0.35, max_iter: int = 30):
        q = theta_sing[:]
        step1 = 0.0
        for it in range(1, max_iter + 1):
            c1, s1 = math.cos(q[0]), math.sin(q[0])
            c12, s12 = math.cos(q[0] + q[1]), math.sin(q[0] + q[1])
            err = [p_goal[0] - (c1 + c12), p_goal[1] - (s1 + s12)]
            if norm(err) < 1e-4:
                return it - 1, step1, norm(err), True
            J2 = [[-s1 - s12, -s12], [c1 + c12, c12]]
            if method == "pinv":
                dq = matvec(pinv_full_rank(J2), err)
            elif method == "dls":
                dq = dls_step(J2, err, lam)
            else:
                dq = vscale(alpha, matvec(transpose(J2), err))
            if it == 1:
                step1 = norm(dq)
            q = vadd(q, dq)
        c1, s1 = math.cos(q[0]), math.sin(q[0])
        c12, s12 = math.cos(q[0] + q[1]), math.sin(q[0] + q[1])
        return max_iter, step1, norm([p_goal[0] - (c1 + c12), p_goal[1] - (s1 + s12)]), False

    for label, m, kw in [
        ("Raw Inverse / Pseudoinverse (J+)", "pinv", dict(max_iter=25)),
        ("Damped Least Squares (lam=0.25)", "dls", dict(lam=0.25, max_iter=25)),
        ("Jacobian Transpose (a=0.35, RVC 8.4)", "transpose", dict(alpha=0.35, max_iter=80)),
    ]:
        iters, s1_norm, ferr, conv = run_2d_ik(m, **kw)
        print(
            f"  {label:38s} | iters={iters:2d} | ||dtheta_1||={s1_norm:7.2f} rad "
            f"| pos_err={ferr:.5f} m | converged={conv}"
        )
    print()

    print("=" * 72)
    print("PART 3: Redundant 3R Arm — Null-Space Posture Control & Loop Drift")
    print("=" * 72)
    q = [math.radians(20.0), math.radians(55.0), math.radians(-35.0)]
    q_pref = [math.radians(45.0), math.radians(45.0), math.radians(45.0)]
    J = jac_3r_planar(q)
    J_pinv = pinv_full_rank(J)
    JpinvJ = matmul(J_pinv, J)
    P_null = [[(1.0 if i == j else 0.0) - JpinvJ[i][j] for j in range(3)] for i in range(3)]

    qdot_sec = vscale(1.5, vsub(q_pref, q))
    qdot_null = matvec(P_null, qdot_sec)
    ee_dist = norm(matvec(J, qdot_null))
    print(f"  Null-space velocity qdot_null = {[round(x, 4) for x in qdot_null]} rad/s")
    print(f"  End-effector disturbance ||J * qdot_null|| = {ee_dist:.2e} m/s (exact zero!)")
    assert ee_dist < 1e-14

    # Closed-loop Cartesian circle -> Non-closed joint loop (MR §6.4 / RVC §8.2.3)
    q_loop = q[:]
    q_start = q[:]
    p0 = fk_3r_planar(q_start)
    radius = 0.35
    center = [p0[0] - radius, p0[1]]
    steps = 400
    dt = (2.0 * math.pi) / steps
    for k in range(steps):
        t = k * dt
        p_des = [center[0] + radius * math.cos(t), center[1] + radius * math.sin(t)]
        v_ff = [-radius * math.sin(t), radius * math.cos(t)]
        p_cur = fk_3r_planar(q_loop)
        v_cmd = vadd(v_ff, vscale(5.0, vsub(p_des, p_cur)))
        Jk = jac_3r_planar(q_loop)
        q_loop = vadd(q_loop, vscale(dt, matvec(pinv_full_rank(Jk), v_cmd)))

    ee_gap = norm(vsub(fk_3r_planar(q_loop), p0))
    joint_drift = [round(math.degrees(a - b), 2) for a, b in zip(q_loop, q_start)]
    print(f"  After 1 closed Cartesian circle (R={radius} m):")
    print(f"    End-effector loop closure error : {ee_gap:.5f} m")
    print(f"    Joint-space drift dtheta (deg)  : {joint_drift} deg (non-holonomic drift!)")
    assert ee_gap < 0.01
    print("\nAll Day 15 Numerical IK & Redundancy checks passed!")


if __name__ == "__main__":
    main()
