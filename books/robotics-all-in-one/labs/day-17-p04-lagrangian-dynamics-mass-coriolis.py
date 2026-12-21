#!/usr/bin/env python3
"""
Day 17 Hands-On Lab: Lagrangian Dynamics, Christoffel Symbols & Mass Ellipsoids
Synthesizes Modern Robotics (Lynch & Park, §8.1) & Robotics, Vision and Control (Corke, §9.1).
Pure Python standard library (zero external dependencies) for instant portability.

Verifies from first principles on a planar 2R open chain:
  1. Analytic vs. automatic Christoffel-symbol derivation of M(theta), C(theta, dtheta), g(theta)
  2. Skew-symmetry passivity property: (Mdot - 2C)^T = -(Mdot - 2C) and zero Coriolis power
  3. Ice-skater Coriolis torque (MR Fig. 8.2) & end-effector effective mass Lambda(theta) (MR Fig. 8.4)
  4. RK4 forward-dynamics free-fall simulation verifying total energy conservation (K + P = const)
  5. Payload scaling impact on joint/end-effector inertia & gravity (RVC §9.1.4 analogy)
"""

import math
from typing import Callable, List, Tuple

Vec = List[float]
Mat = List[List[float]]


# ---------------------------------------------------------------------------
# 0. Minimal 2x2 Linear Algebra Helpers (Pure Stdlib)
# ---------------------------------------------------------------------------
def mat_vec(A: Mat, x: Vec) -> Vec:
    return [sum(A[i][j] * x[j] for j in range(len(x))) for i in range(len(A))]


def mat_mul(A: Mat, B: Mat) -> Mat:
    n, m, p = len(A), len(B), len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(m)) for j in range(p)] for i in range(n)]


def mat_T(A: Mat) -> Mat:
    return [[A[j][i] for j in range(len(A))] for i in range(len(A[0]))]


def inv2(A: Mat) -> Mat:
    det = A[0][0] * A[1][1] - A[0][1] * A[1][0]
    return [[A[1][1] / det, -A[0][1] / det], [-A[1][0] / det, A[0][0] / det]]


def solve2(A: Mat, b: Vec) -> Vec:
    return mat_vec(inv2(A), b)


def dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def norm2(a: Vec) -> float:
    return math.sqrt(dot(a, a))


def frob_norm(A: Mat) -> float:
    return math.sqrt(sum(v * v for row in A for v in row))


# ---------------------------------------------------------------------------
# 1. Planar 2R Point-Mass Lagrangian Dynamics (MR Eq. 8.9 - 8.10)
# ---------------------------------------------------------------------------
def mass_matrix_2r(th: Vec, m1: float = 1.0, m2: float = 1.0, L1: float = 1.0, L2: float = 1.0) -> Mat:
    """Symmetric positive-definite mass matrix M(theta)."""
    c2 = math.cos(th[1])
    M11 = m1 * L1**2 + m2 * (L1**2 + 2.0 * L1 * L2 * c2 + L2**2)
    M12 = m2 * (L1 * L2 * c2 + L2**2)
    M22 = m2 * L2**2
    return [[M11, M12], [M12, M22]]


def gravity_vector_2r(
    th: Vec, m1: float = 1.0, m2: float = 1.0, L1: float = 1.0, L2: float = 1.0, g: float = 9.81
) -> Vec:
    """Gravity torque vector g(theta) = dP/d(theta)."""
    c1 = math.cos(th[0])
    c12 = math.cos(th[0] + th[1])
    return [(m1 + m2) * g * L1 * c1 + m2 * g * L2 * c12, m2 * g * L2 * c12]


def coriolis_analytic_2r(th: Vec, dth: Vec, m2: float = 1.0, L1: float = 1.0, L2: float = 1.0) -> Vec:
    """Analytic Coriolis/centripetal torque vector c(theta, dtheta)."""
    h = m2 * L1 * L2 * math.sin(th[1])
    return [-h * (2.0 * dth[0] * dth[1] + dth[1] ** 2), h * dth[0] ** 2]


def coriolis_from_christoffel(
    th: Vec, dth: Vec, M_fn: Callable[[Vec], Mat], eps: float = 1e-6
) -> Tuple[Mat, Mat]:
    """
    Derive Coriolis matrix C(theta, dtheta) and Mdot(theta) automatically from M(theta)
    via Christoffel symbols of the first kind (MR Eq. 8.17 & 8.19):
        Gamma_{ijk} = 0.5 * (dM_ij/dth_k + dM_ik/dth_j - dM_jk/dth_i)
        C_ij = sum_k Gamma_{ijk} * dth_k
    """
    n = len(th)
    dM = []  # dM[k][i][j] = dM_ij / d(th_k)
    for k in range(n):
        tp = list(th)
        tm = list(th)
        tp[k] += eps
        tm[k] -= eps
        Mp, Mm = M_fn(tp), M_fn(tm)
        dM.append([[(Mp[i][j] - Mm[i][j]) / (2.0 * eps) for j in range(n)] for i in range(n)])

    C = [[0.0] * n for _ in range(n)]
    Mdot = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            for k in range(n):
                gamma = 0.5 * (dM[k][i][j] + dM[j][i][k] - dM[i][j][k])
                C[i][j] += gamma * dth[k]
                Mdot[i][j] += dM[k][i][j] * dth[k]
    return C, Mdot


def jacobian_2r(th: Vec, L1: float = 1.0, L2: float = 1.0) -> Mat:
    """End-effector linear velocity Jacobian J(theta) mapping dtheta -> (xdot, ydot)."""
    s1, c1 = math.sin(th[0]), math.cos(th[0])
    s12, c12 = math.sin(th[0] + th[1]), math.cos(th[0] + th[1])
    return [[-L1 * s1 - L2 * s12, -L2 * s12], [L1 * c1 + L2 * c12, L2 * c12]]


def energies_2r(
    th: Vec, dth: Vec, m1: float = 1.0, m2: float = 1.0, L1: float = 1.0, L2: float = 1.0, g: float = 9.81
) -> Tuple[float, float, float, float]:
    """Return kinetic K, potential P, Lagrangian L = K - P, and total energy E = K + P."""
    M = mass_matrix_2r(th, m1, m2, L1, L2)
    K = 0.5 * dot(dth, mat_vec(M, dth))
    P = m1 * g * (L1 * math.sin(th[0])) + m2 * g * (L1 * math.sin(th[0]) + L2 * math.sin(th[0] + th[1]))
    return K, P, K - P, K + P


def forward_dynamics_2r(
    th: Vec, dth: Vec, tau: Vec, m1: float = 1.0, m2: float = 1.0, L1: float = 1.0, L2: float = 1.0, g: float = 9.81
) -> Vec:
    """Forward dynamics: ddtheta = M(theta)^-1 (tau - c(theta, dtheta) - g(theta))."""
    M = mass_matrix_2r(th, m1, m2, L1, L2)
    c = coriolis_analytic_2r(th, dth, m2, L1, L2)
    grav = gravity_vector_2r(th, m1, m2, L1, L2, g)
    rhs = [tau[i] - c[i] - grav[i] for i in range(2)]
    return solve2(M, rhs)


def simulate_free_fall_rk4(th0: Vec, dth0: Vec, dt: float = 0.001, steps: int = 4000) -> Tuple[Vec, Vec, List[float]]:
    """Integrate unactuated (tau = 0) 2R arm with 4th-order Runge-Kutta."""
    y = [th0[0], th0[1], dth0[0], dth0[1]]

    def rhs(s: Vec) -> Vec:
        q, dq = s[:2], s[2:]
        ddq = forward_dynamics_2r(q, dq, [0.0, 0.0])
        return [dq[0], dq[1], ddq[0], ddq[1]]

    energies = [energies_2r(y[:2], y[2:])[3]]
    for _ in range(steps):
        k1 = rhs(y)
        k2 = rhs([y[i] + 0.5 * dt * k1[i] for i in range(4)])
        k3 = rhs([y[i] + 0.5 * dt * k2[i] for i in range(4)])
        k4 = rhs([y[i] + dt * k3[i] for i in range(4)])
        y = [y[i] + (dt / 6.0) * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]) for i in range(4)]
        energies.append(energies_2r(y[:2], y[2:])[3])
    return y[:2], y[2:], energies


def fmt_mat(A: Mat) -> str:
    return "[" + ", ".join("[" + ", ".join(f"{v:6.2f}" for v in row) + "]" for row in A) + "]"


def main() -> None:
    print("=== 1. Christoffel Symbols & Passivity Check (MR §8.1.2, Prop. 8.1) ===")
    th = [0.0, math.pi / 2.0]
    dth = [1.0, 1.0]
    C, Mdot = coriolis_from_christoffel(th, dth, mass_matrix_2r)
    c_num = mat_vec(C, dth)
    c_ana = coriolis_analytic_2r(th, dth)
    S = [[Mdot[i][j] - 2.0 * C[i][j] for j in range(2)] for i in range(2)]
    S_sym = [[S[i][j] + S[j][i] for j in range(2)] for i in range(2)]

    err_c = norm2([c_num[i] - c_ana[i] for i in range(2)])
    err_skew = frob_norm(S_sym)
    cor_power = dot(dth, mat_vec(S, dth))

    print("At theta=(0, pi/2), dtheta=(1, 1) [MR Fig 8.2]:")
    print(f"  c_christoffel = [{c_num[0]:.6f}, {c_num[1]:.6f}] N*m")
    print(f"  c_analytic    = [{c_ana[0]:.6f}, {c_ana[1]:.6f}] N*m")
    print(f"  ||c_num - c_ana|| = {err_c:.2e}")
    print(f"  Skew-symmetry error ||(Mdot - 2C) + (Mdot - 2C)^T|| = {err_skew:.2e}")
    print(f"  Coriolis power dtheta^T (Mdot - 2C) dtheta = {cor_power:.2e}")
    assert err_c < 1e-7
    assert err_skew < 1e-7

    print("\n=== 2. End-Effector Effective Mass Matrix Lambda(theta) (MR Fig. 8.4) ===")
    for deg2 in (90.0, 150.0):
        q = [0.0, math.radians(deg2)]
        M = mass_matrix_2r(q)
        Jinv = inv2(jacobian_2r(q))
        Lam = mat_mul(mat_mul(mat_T(Jinv), M), Jinv)
        Lam_inv = inv2(Lam)
        f_unit = [1.0, 0.0]
        acc = mat_vec(Lam_inv, f_unit)
        cos_ang = max(-1.0, min(1.0, dot(f_unit, acc) / norm2(acc)))
        mis_deg = math.degrees(math.acos(cos_ang))
        print(f"Pose (0 deg, {deg2:.0f} deg):")
        print(f"  M(theta)      = {fmt_mat(M)}")
        print(f"  Lambda(theta) = {fmt_mat(Lam)}")
        print(f"  f=(1,0) => acc=({acc[0]:.2f}, {acc[1]:.2f}) m/s^2 (misalignment = {mis_deg:.1f} deg)")

    print("\n=== 3. Free-Fall Forward Dynamics & Energy Conservation (tau = 0) ===")
    _, _, E_hist = simulate_free_fall_rk4([0.4, 0.9], [0.0, 0.0])
    drift = max(abs(e - E_hist[0]) for e in E_hist)
    print(f"Initial E = {E_hist[0]:.6f} J | Final E = {E_hist[-1]:.6f} J | Max |dE| = {drift:.2e} J")
    assert drift < 1e-6

    print("\n=== 4. Payload Impact on Inertia & Gravity (RVC §9.1.4 Analogy) ===")
    q_nom = [0.0, math.radians(60.0)]
    M_base = mass_matrix_2r(q_nom, m1=1.0, m2=1.0)
    M_load = mass_matrix_2r(q_nom, m1=1.0, m2=3.5)
    g_base = gravity_vector_2r(q_nom, m1=1.0, m2=1.0)
    g_load = gravity_vector_2r(q_nom, m1=1.0, m2=3.5)
    print("Adding +2.5 kg payload at tip (theta=(0, 60 deg)):")
    print(f"  Diag inertia ratio M_load / M_base = [{M_load[0][0]/M_base[0][0]:.2f}x, {M_load[1][1]/M_base[1][1]:.2f}x]")
    print(f"  Gravity torque ratio g_load / g_base = [{g_load[0]/g_base[0]:.2f}x, {g_load[1]/g_base[1]:.2f}x]")
    print("\nAll Lagrangian dynamics checks passed!")


if __name__ == "__main__":
    main()
