#!/usr/bin/env python3
"""
Day 18 Hands-On Lab: Single Rigid-Body Dynamics & 6D Spatial Inertia (MR §8.2)
Pure Python standard library (zero external dependencies) for instant portability.

Verifies from first principles:
  1. Point-mass cloud derivation -> CoM decoupling -> classical Newton & Euler equations
  2. Unified 6D spatial Newton-Euler equation via spatial inertia G_b and Lie bracket [ad_V]
  3. Generalized Steiner's theorem: G_a = [Ad_{T_ba}]^T G_b [Ad_{T_ba}] and frame invariance
     of kinetic energy K and body-fixed dynamics F_a = G_a Vdot_a - [ad_{V_a}]^T G_a V_a
  4. Torque-free Euler integration (RK4): intermediate-axis instability (Tennis Racket /
     Dzhanibekov effect) with exact conservation of kinetic energy and angular momentum norm.
"""

import math
from typing import List

Vec = List[float]
Mat = List[List[float]]


# ---------------------------------------------------------------------------
# 0. Minimal Linear Algebra Helpers (Pure Stdlib)
# ---------------------------------------------------------------------------
def dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def norm(a: Vec) -> float:
    return math.sqrt(dot(a, a))


def cross(a: Vec, b: Vec) -> Vec:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def vec_add(a: Vec, b: Vec) -> Vec:
    return [x + y for x, y in zip(a, b)]


def vec_sub(a: Vec, b: Vec) -> Vec:
    return [x - y for x, y in zip(a, b)]


def vec_scale(s: float, a: Vec) -> Vec:
    return [s * x for x in a]


def mat_vec(A: Mat, x: Vec) -> Vec:
    return [sum(A[i][j] * x[j] for j in range(len(x))) for i in range(len(A))]


def mat_mul(A: Mat, B: Mat) -> Mat:
    n, m, p = len(A), len(B), len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(m)) for j in range(p)] for i in range(n)]


def mat_T(A: Mat) -> Mat:
    return [[A[j][i] for j in range(len(A))] for i in range(len(A[0]))]


def eye(n: int) -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def zeros(r: int, c: int) -> Mat:
    return [[0.0 for _ in range(c)] for _ in range(r)]


def block2x2(A: Mat, B: Mat, C: Mat, D: Mat) -> Mat:
    top = [A[i] + B[i] for i in range(len(A))]
    bot = [C[i] + D[i] for i in range(len(C))]
    return top + bot


def allclose_vec(a: Vec, b: Vec, atol: float = 1e-11) -> bool:
    return all(abs(x - y) <= atol for x, y in zip(a, b))


def allclose_mat(A: Mat, B: Mat, atol: float = 1e-11) -> bool:
    return all(allclose_vec(r1, r2, atol) for r1, r2 in zip(A, B))


# ---------------------------------------------------------------------------
# 1. Core Spatial Dynamics Operators (MR §8.2)
# ---------------------------------------------------------------------------
def skew(w: Vec) -> Mat:
    """3x3 skew-symmetric matrix [w] such that [w] v = w x v."""
    wx, wy, wz = w
    return [
        [0.0, -wz, wy],
        [wz, 0.0, -wx],
        [-wy, wx, 0.0],
    ]


def adjoint_T(R: Mat, p: Vec) -> Mat:
    """6x6 Adjoint matrix [Ad_T] mapping twists across SE(3) frames."""
    return block2x2(R, zeros(3, 3), mat_mul(skew(p), R), R)


def ad_bracket(V: Vec) -> Mat:
    """6x6 Lie bracket matrix [ad_V] for twist V = (w, v) (MR Eq. 8.38)."""
    w, v = V[:3], V[3:]
    return block2x2(skew(w), zeros(3, 3), skew(v), skew(w))


def box_inertia(m: float, lx: float, wy: float, hz: float) -> Mat:
    """Principal rotational inertia matrix I_b for a uniform rectangular box (MR Fig. 8.5)."""
    Ixx = m * (wy**2 + hz**2) / 12.0
    Iyy = m * (lx**2 + hz**2) / 12.0
    Izz = m * (lx**2 + wy**2) / 12.0
    return [[Ixx, 0.0, 0.0], [0.0, Iyy, 0.0], [0.0, 0.0, Izz]]


def spatial_inertia_com(I_b: Mat, m: float) -> Mat:
    """6x6 spatial inertia matrix G_b at the center of mass (MR Eq. 8.32)."""
    mI = [[m if i == j else 0.0 for j in range(3)] for i in range(3)]
    return block2x2(I_b, zeros(3, 3), zeros(3, 3), mI)


def newton_euler_6d(G: Mat, V: Vec, Vdot: Vec) -> Vec:
    """Unified 6D rigid-body dynamics: F = G Vdot - [ad_V]^T G V (MR Eq. 8.40 / 8.43)."""
    GVdot = mat_vec(G, Vdot)
    P = mat_vec(G, V)
    gyro = mat_vec(mat_T(ad_bracket(V)), P)
    return vec_sub(GVdot, gyro)


# ---------------------------------------------------------------------------
# 2. First-Principles Verification Suites
# ---------------------------------------------------------------------------
def verify_point_mass_cloud() -> None:
    """Derive Newton + Euler from a cloud of rigidly bonded point masses and match 6D formula."""
    masses = [1.2, 0.8, 1.5, 0.5]
    pts_raw = [
        [0.4, 0.1, -0.2],
        [-0.3, 0.5, 0.1],
        [0.1, -0.4, 0.3],
        [-0.2, -0.1, -0.4],
    ]
    m_total = sum(masses)
    com = [sum(mi * p[k] for mi, p in zip(masses, pts_raw)) / m_total for k in range(3)]
    r_list = [vec_sub(p, com) for p in pts_raw]
    assert allclose_vec([sum(mi * r[k] for mi, r in zip(masses, r_list)) for k in range(3)], [0.0, 0.0, 0.0])

    # Rotational inertia from point masses: I_b = -sum m_i [r_i]^2
    I_b = zeros(3, 3)
    for mi, ri in zip(masses, r_list):
        S2 = mat_mul(skew(ri), skew(ri))
        for r in range(3):
            for c in range(3):
                I_b[r][c] -= mi * S2[r][c]
    G_b = spatial_inertia_com(I_b, m_total)

    wb = [1.2, -0.7, 2.0]
    vb = [0.5, 1.1, -0.3]
    wdot = [-0.4, 1.5, 0.8]
    vdot = [0.9, -0.6, 0.2]

    # Direct sum of f_i = m_i pddot_i and m_i = r_i x f_i
    f_sum = [0.0, 0.0, 0.0]
    m_sum = [0.0, 0.0, 0.0]
    Sw = skew(wb)
    Sw2 = mat_mul(Sw, Sw)
    for mi, ri in zip(masses, r_list):
        pddot = vec_add(
            vec_add(vdot, cross(wdot, ri)),
            vec_add(cross(wb, vb), mat_vec(Sw2, ri)),
        )
        fi = vec_scale(mi, pddot)
        f_sum = vec_add(f_sum, fi)
        m_sum = vec_add(m_sum, cross(ri, fi))
    F_cloud = m_sum + f_sum

    # Classical MR Eqs. (8.22)-(8.23)
    f_classical = vec_scale(m_total, vec_add(vdot, cross(wb, vb)))
    m_classical = vec_add(mat_vec(I_b, wdot), cross(wb, mat_vec(I_b, wb)))
    F_classical = m_classical + f_classical

    # Unified 6D MR Eq. (8.40)
    F_6d = newton_euler_6d(G_b, wb + vb, wdot + vdot)

    assert allclose_vec(F_cloud, F_classical)
    assert allclose_vec(F_cloud, F_6d)
    max_diff = max(abs(a - b) for a, b in zip(F_cloud, F_6d))
    print("[1] Point-mass cloud == Classical Newton-Euler == 6D Twist-Wrench:")
    print(f"    F_b = {[round(x, 4) for x in F_6d]}  (max diff = {max_diff:.2e})")


def verify_generalized_steiner() -> None:
    """Verify G_a = [Ad_{T_ba}]^T G_b [Ad_{T_ba}], energy invariance, and Eq. (8.43)."""
    m = 3.0
    I_b = box_inertia(m, lx=0.6, wy=0.3, hz=0.15)
    G_b = spatial_inertia_com(I_b, m)

    # Frame {a} shifted by q = (0.3, 0.1, -0.05) in {b} and rotated by 35 deg about z
    th = math.radians(35.0)
    R_ba = [
        [math.cos(th), -math.sin(th), 0.0],
        [math.sin(th),  math.cos(th), 0.0],
        [0.0,           0.0,          1.0],
    ]
    p_ba = [0.3, 0.1, -0.05]
    Ad_ba = adjoint_T(R_ba, p_ba)
    G_a = mat_mul(mat_mul(mat_T(Ad_ba), G_b), Ad_ba)

    # Compare pure translation case (R = I) against 3D Steiner Eq. (8.27)
    Ad_shift = adjoint_T(eye(3), p_ba)
    G_shift = mat_mul(mat_mul(mat_T(Ad_shift), G_b), Ad_shift)
    p2 = dot(p_ba, p_ba)
    I_steiner = [
        [I_b[r][c] + m * ((p2 if r == c else 0.0) - p_ba[r] * p_ba[c]) for c in range(3)]
        for r in range(3)
    ]
    G_shift_top = [row[:3] for row in G_shift[:3]]
    assert allclose_mat(G_shift_top, I_steiner)

    # Check frame invariance of kinetic energy K and dynamics F_a = [Ad_{T_ba}]^T F_b
    Va = [0.8, -1.1, 1.5, 0.4, -0.2, 0.7]
    Vdot_a = [-0.5, 0.9, -0.3, 1.2, 0.5, -0.4]
    Vb = mat_vec(Ad_ba, Va)
    Vdot_b = mat_vec(Ad_ba, Vdot_a)

    K_a = 0.5 * dot(Va, mat_vec(G_a, Va))
    K_b = 0.5 * dot(Vb, mat_vec(G_b, Vb))
    assert abs(K_a - K_b) < 1e-12

    F_a = newton_euler_6d(G_a, Va, Vdot_a)
    F_b = newton_euler_6d(G_b, Vb, Vdot_b)
    F_a_from_b = mat_vec(mat_T(Ad_ba), F_b)
    assert allclose_vec(F_a, F_a_from_b)
    err = norm(vec_sub(F_a, F_a_from_b))

    print("\n[2] Generalized Steiner & Frame Invariance (MR Eqs. 8.27, 8.42, 8.43):")
    print(f"    K_a = {K_a:.6f} J  ==  K_b = {K_b:.6f} J")
    print(f"    ||F_a - [Ad_ba]^T F_b|| = {err:.2e}")
    print("    Off-diagonal coupling block G_a[:3, 3:] (non-zero off-CoM):")
    for row in G_a[:3]:
        print("     ", [round(x, 4) for x in row[3:]])


def simulate_tennis_racket_rk4() -> None:
    """Torque-free Euler rotation around intermediate axis (Ixx < Iyy < Izz) via RK4."""
    I_diag = [0.04, 0.10, 0.14]  # Ixx < Iyy < Izz

    def euler_rhs(w: Vec) -> Vec:
        wx, wy, wz = w
        return [
            -(I_diag[2] - I_diag[1]) * wy * wz / I_diag[0],
            -(I_diag[0] - I_diag[2]) * wx * wz / I_diag[1],
            -(I_diag[1] - I_diag[0]) * wx * wy / I_diag[2],
        ]

    w = [0.05, 5.0, 0.05]  # Spin nearly purely along intermediate axis y
    K0 = 0.5 * sum(I_diag[k] * w[k] ** 2 for k in range(3))
    L0 = norm([I_diag[k] * w[k] for k in range(3)])

    dt, steps = 0.005, 1600  # 8.0 seconds
    wy_min, wy_max = w[1], w[1]
    for _ in range(steps):
        k1 = euler_rhs(w)
        k2 = euler_rhs(vec_add(w, vec_scale(0.5 * dt, k1)))
        k3 = euler_rhs(vec_add(w, vec_scale(0.5 * dt, k2)))
        k4 = euler_rhs(vec_add(w, vec_scale(dt, k3)))
        w = [
            w[i] + (dt / 6.0) * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i])
            for i in range(3)
        ]
        wy_min = min(wy_min, w[1])
        wy_max = max(wy_max, w[1])

    K1 = 0.5 * sum(I_diag[k] * w[k] ** 2 for k in range(3))
    L1 = norm([I_diag[k] * w[k] for k in range(3)])
    assert abs(K0 - K1) < 1e-7
    assert abs(L0 - L1) < 1e-7
    assert wy_min < -4.5  # Confirmed full 180-deg flip!

    print("\n[3] Torque-Free Euler Rotation (Intermediate-Axis / Tennis Racket Flip):")
    print(f"    I_principal = {I_diag}, initial w = [0.05, 5.00, 0.05] rad/s")
    print(f"    wy swung from +{wy_max:.2f} to {wy_min:.2f} rad/s (180-deg flip!)")
    print(f"    Energy drift |K1 - K0| = {abs(K1 - K0):.2e} J, |L1 - L0| = {abs(L1 - L0):.2e} N·m·s")


if __name__ == "__main__":
    verify_point_mass_cloud()
    verify_generalized_steiner()
    simulate_tennis_racket_rk4()
    print("\nAll Day 18 spatial inertia & rigid-body dynamics checks passed!")
