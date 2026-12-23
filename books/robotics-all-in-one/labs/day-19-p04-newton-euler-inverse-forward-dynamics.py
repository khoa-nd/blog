#!/usr/bin/env python3
"""
Day 19 Lab — Recursive Newton–Euler Inverse & Forward Dynamics (RNEA)
Synthesizes Modern Robotics §8.3–8.7 (Lynch & Park) & RVC §9.3 (Peter Corke).
Zero external dependencies (pure Python stdlib) so it runs anywhere out of the box.

Run:
    python3 day-19-p04-newton-euler-inverse-forward-dynamics.py
"""
import math


def zeros(r: int, c: int | None = None):
    return [0.0] * r if c is None else [[0.0] * c for _ in range(r)]


def eye(n: int):
    M = zeros(n, n)
    for i in range(n):
        M[i][i] = 1.0
    return M


def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def vec_norm(a) -> float:
    return math.sqrt(dot(a, a))


def vec_add(a, b):
    return [x + y for x, y in zip(a, b)]


def vec_sub(a, b):
    return [x - y for x, y in zip(a, b)]


def vec_scale(a, s: float):
    return [x * s for x in a]


def mat_T(A):
    return [list(col) for col in zip(*A)]


def mat_mul(A, B):
    m, k, n = len(A), len(A[0]), len(B[0])
    C = zeros(m, n)
    for i in range(m):
        for j in range(n):
            C[i][j] = sum(A[i][p] * B[p][j] for p in range(k))
    return C


def mat_vec(A, v):
    return [sum(row[j] * v[j] for j in range(len(v))) for row in A]


def mat_add(A, B):
    return [[A[i][j] + B[i][j] for j in range(len(A[0]))] for i in range(len(A))]


def mat_sub(A, B):
    return [[A[i][j] - B[i][j] for j in range(len(A[0]))] for i in range(len(A))]


def mat_scale(A, s: float):
    return [[x * s for x in row] for row in A]


def mat_fro_norm(A) -> float:
    return math.sqrt(sum(x * x for row in A for x in row))


def solve_linear(A, b):
    """Gaussian elimination with partial pivoting for small n x n systems."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        diag = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= diag
        for r in range(n):
            if r != col:
                f = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= f * M[col][j]
    return [M[i][n] for i in range(n)]


def mat_inv(A):
    n = len(A)
    cols = [solve_linear(A, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return mat_T(cols)


def skew(v):
    """Return 3x3 skew-symmetric matrix [v] for a 3-vector v."""
    return [
        [0.0, -v[2], v[1]],
        [v[2], 0.0, -v[0]],
        [-v[1], v[0], 0.0],
    ]


def exp_se3(S, theta: float):
    """Matrix exponential exp([S]*theta) on SE(3) via Rodrigues formula."""
    w, v = S[:3], S[3:]
    wnorm = vec_norm(w)
    T = eye(4)
    if wnorm < 1e-12:
        for i in range(3):
            T[i][3] = v[i] * theta
        return T
    w_hat = vec_scale(w, 1.0 / wnorm)
    th = wnorm * theta
    W = skew(w_hat)
    W2 = mat_mul(W, W)
    R = mat_add(mat_add(eye(3), mat_scale(W, math.sin(th))), mat_scale(W2, 1.0 - math.cos(th)))
    G = mat_add(
        mat_add(mat_scale(eye(3), th), mat_scale(W, 1.0 - math.cos(th))),
        mat_scale(W2, th - math.sin(th)),
    )
    p = mat_vec(G, vec_scale(v, 1.0 / wnorm))
    for i in range(3):
        for j in range(3):
            T[i][j] = R[i][j]
        T[i][3] = p[i]
    return T


def inv_se3(T):
    """Analytical inverse of an SE(3) homogeneous transform."""
    R = [[T[i][j] for j in range(3)] for i in range(3)]
    RT = mat_T(R)
    p = [T[i][3] for i in range(3)]
    rp = mat_vec(RT, p)
    Ti = eye(4)
    for i in range(3):
        for j in range(3):
            Ti[i][j] = RT[i][j]
        Ti[i][3] = -rp[i]
    return Ti


def adjoint(T):
    """6x6 Adjoint transformation matrix [Ad_T] for twists."""
    R = [[T[i][j] for j in range(3)] for i in range(3)]
    p = [T[i][3] for i in range(3)]
    pR = mat_mul(skew(p), R)
    Ad = zeros(6, 6)
    for i in range(3):
        for j in range(3):
            Ad[i][j] = R[i][j]
            Ad[i + 3][j] = pR[i][j]
            Ad[i + 3][j + 3] = R[i][j]
    return Ad


def ad_twist(V):
    """6x6 Lie bracket matrix [ad_V] for spatial velocity V = (w, v)."""
    W, Vskew = skew(V[:3]), skew(V[3:])
    ad = zeros(6, 6)
    for i in range(3):
        for j in range(3):
            ad[i][j] = W[i][j]
            ad[i + 3][j] = Vskew[i][j]
            ad[i + 3][j + 3] = W[i][j]
    return ad


def rnea_inverse_dynamics(theta, dtheta, ddtheta, g, F_tip, M_list, G_list, S_list):
    """
    O(n) Recursive Newton–Euler Inverse Dynamics (MR §8.3.2 Eqs. 8.50–8.54).

    Parameters
    ----------
    theta, dtheta, ddtheta : length-n lists of joint angles, velocities, accelerations
    g      : 3-list gravity vector in base frame {0}, e.g., [0, -9.81, 0]
    F_tip  : 6-list wrench applied BY end-effector ON environment, in frame {n+1}
    M_list : list of n+1 home relative transforms [M_{0,1}, M_{1,2}, ..., M_{n,n+1}]
    G_list : list of n 6x6 spatial inertia matrices in link CoM frames {1}..{n}
    S_list : list of n 6-list joint screw axes in base frame {0} at home position
    """
    n = len(theta)
    M_0i = eye(4)
    A_list = []
    T_i_im1 = []

    V = [zeros(6) for _ in range(n + 1)]
    Vd = [zeros(6) for _ in range(n + 1)]
    # Gravity trick: accelerate base upward by -g (Equivalence Principle)
    Vd[0] = [0.0, 0.0, 0.0, -g[0], -g[1], -g[2]]

    # --- FORWARD ITERATIONS (Base -> Tip: i = 1..n) ---
    for i in range(n):
        M_0i = mat_mul(M_0i, M_list[i])
        Ai = mat_vec(adjoint(inv_se3(M_0i)), S_list[i])
        A_list.append(Ai)

        M_i_im1 = inv_se3(M_list[i])
        T_rel = mat_mul(exp_se3(vec_scale(Ai, -1.0), theta[i]), M_i_im1)
        T_i_im1.append(T_rel)

        Ad_rel = adjoint(T_rel)
        V[i + 1] = vec_add(mat_vec(Ad_rel, V[i]), vec_scale(Ai, dtheta[i]))
        Vd[i + 1] = vec_add(
            vec_add(
                mat_vec(Ad_rel, Vd[i]),
                mat_vec(ad_twist(V[i + 1]), vec_scale(Ai, dtheta[i])),
            ),
            vec_scale(Ai, ddtheta[i]),
        )

    T_i_im1.append(inv_se3(M_list[n]))

    # --- BACKWARD ITERATIONS (Tip -> Base: i = n..1) ---
    F = [zeros(6) for _ in range(n + 1)]
    F[n] = F_tip[:]
    tau = zeros(n)

    for i in range(n - 1, -1, -1):
        Ad_next_T = mat_T(adjoint(T_i_im1[i + 1]))
        coriolis_wrench = mat_vec(mat_T(ad_twist(V[i + 1])), mat_vec(G_list[i], V[i + 1]))
        F_i = vec_sub(
            vec_add(mat_vec(Ad_next_T, F[i + 1]), mat_vec(G_list[i], Vd[i + 1])),
            coriolis_wrench,
        )
        F[i] = F_i
        tau[i] = dot(F_i, A_list[i])

    return tau, V[1:], Vd[1:], F[:-1]


def mass_matrix_via_rnea(theta, M_list, G_list, S_list):
    """Extract n x n mass matrix M(theta) via n calls to RNEA (MR §8.5)."""
    n = len(theta)
    cols = []
    for k in range(n):
        e_k = [1.0 if i == k else 0.0 for i in range(n)]
        col, _, _, _ = rnea_inverse_dynamics(
            theta, zeros(n), e_k, [0.0, 0.0, 0.0], zeros(6), M_list, G_list, S_list
        )
        cols.append(col)
    return mat_T(cols)


def forward_dynamics(theta, dtheta, tau, g, F_tip, M_list, G_list, S_list):
    """Compute ddtheta = M(theta)^{-1} (tau - h(theta, dtheta) - J^T F_tip) (MR §8.5 & RVC §9.3)."""
    n = len(theta)
    M = mass_matrix_via_rnea(theta, M_list, G_list, S_list)
    h_and_tip, _, _, _ = rnea_inverse_dynamics(
        theta, dtheta, zeros(n), g, F_tip, M_list, G_list, S_list
    )
    return solve_linear(M, vec_sub(tau, h_and_tip))


def build_2r_arm(L1=1.0, L2=0.8, m1=2.0, m2=1.5):
    """2R planar point-mass arm in XY plane (matching MR §8.1.2)."""
    M01 = eye(4); M01[0][3] = L1
    M12 = eye(4); M12[0][3] = L2
    M23 = eye(4)
    M_list = [M01, M12, M23]

    def diag6(vals):
        G = zeros(6, 6)
        for i, v in enumerate(vals):
            G[i][i] = v
        return G

    G_list = [diag6([0.0, 0.0, 0.0, m1, m1, m1]), diag6([0.0, 0.0, 0.0, m2, m2, m2])]
    S_list = [
        [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0, -L1, 0.0],
    ]
    return M_list, G_list, S_list


def analytic_2r_inverse_dynamics(theta, dtheta, ddtheta, L1, L2, m1, m2, g_val=9.81):
    """Exact closed-form Lagrangian inverse dynamics for 2R point-mass arm (MR §8.1.2)."""
    th1, th2 = theta
    d1, d2 = dtheta
    c2, s2 = math.cos(th2), math.sin(th2)

    m11 = m1 * L1**2 + m2 * (L1**2 + 2.0 * L1 * L2 * c2 + L2**2)
    m12 = m2 * (L1 * L2 * c2 + L2**2)
    m22 = m2 * L2**2
    M = [[m11, m12], [m12, m22]]

    c_vec = [
        -m2 * L1 * L2 * s2 * (2.0 * d1 * d2 + d2**2),
        m2 * L1 * L2 * s2 * (d1**2),
    ]
    g_vec = [
        (m1 + m2) * g_val * L1 * math.cos(th1) + m2 * g_val * L2 * math.cos(th1 + th2),
        m2 * g_val * L2 * math.cos(th1 + th2),
    ]
    tau = vec_add(vec_add(mat_vec(M, ddtheta), c_vec), g_vec)
    return tau, M


def total_energy_2r(theta, dtheta, L1, L2, m1, m2, g_val=9.81) -> float:
    th1, th2 = theta
    _, M = analytic_2r_inverse_dynamics(theta, dtheta, [0.0, 0.0], L1, L2, m1, m2, g_val)
    K = 0.5 * dot(dtheta, mat_vec(M, dtheta))
    y1 = L1 * math.sin(th1)
    y2 = y1 + L2 * math.sin(th1 + th2)
    P = m1 * g_val * y1 + m2 * g_val * y2
    return K + P


def simulate_zero_torque(theta0, dtheta0, dt, steps, method, L1, L2, m1, m2, g_vec, M_list, G_list, S_list):
    """Simulate a zero-torque arm collapsing under gravity (RVC §9.3 sl_ztorque)."""
    th, dth = theta0[:], dtheta0[:]
    zero_tau, zero_tip = [0.0, 0.0], zeros(6)
    g_val = -g_vec[1]
    E0 = total_energy_2r(th, dth, L1, L2, m1, m2, g_val)
    max_drift = 0.0

    def rhs(q, dq):
        return dq, forward_dynamics(q, dq, zero_tau, g_vec, zero_tip, M_list, G_list, S_list)

    for _ in range(steps):
        if method == "euler":
            k1_q, k1_dq = rhs(th, dth)
            th = vec_add(th, vec_scale(k1_q, dt))
            dth = vec_add(dth, vec_scale(k1_dq, dt))
        elif method == "rk4":
            k1_q, k1_dq = rhs(th, dth)
            k2_q, k2_dq = rhs(vec_add(th, vec_scale(k1_q, 0.5 * dt)), vec_add(dth, vec_scale(k1_dq, 0.5 * dt)))
            k3_q, k3_dq = rhs(vec_add(th, vec_scale(k2_q, 0.5 * dt)), vec_add(dth, vec_scale(k2_dq, 0.5 * dt)))
            k4_q, k4_dq = rhs(vec_add(th, vec_scale(k3_q, dt)), vec_add(dth, vec_scale(k3_dq, dt)))
            for i in range(2):
                th[i] += (dt / 6.0) * (k1_q[i] + 2.0 * k2_q[i] + 2.0 * k3_q[i] + k4_q[i])
                dth[i] += (dt / 6.0) * (k1_dq[i] + 2.0 * k2_dq[i] + 2.0 * k3_dq[i] + k4_dq[i])
        E = total_energy_2r(th, dth, L1, L2, m1, m2, g_val)
        max_drift = max(max_drift, abs(E - E0))

    return th, dth, E0, max_drift


def main() -> None:
    print("=== Day 19 Lab: Recursive Newton–Euler Dynamics (MR §8.3–8.7 & RVC §9.3) ===\n")

    L1, L2, m1, m2 = 1.0, 0.8, 2.0, 1.5
    g_vec = [0.0, -9.81, 0.0]
    M_list, G_list, S_list = build_2r_arm(L1, L2, m1, m2)

    theta = [0.6, -0.9]
    dtheta = [1.2, -0.7]
    ddtheta = [0.5, 1.4]
    F_tip = zeros(6)

    # 1. Cross-check O(n) RNEA vs closed-form Lagrangian dynamics
    tau_rnea, _, _, _ = rnea_inverse_dynamics(theta, dtheta, ddtheta, g_vec, F_tip, M_list, G_list, S_list)
    tau_lag, M_lag = analytic_2r_inverse_dynamics(theta, dtheta, ddtheta, L1, L2, m1, m2)
    M_rnea = mass_matrix_via_rnea(theta, M_list, G_list, S_list)

    err_tau = vec_norm(vec_sub(tau_rnea, tau_lag))
    err_M = mat_fro_norm(mat_sub(M_rnea, M_lag))
    print("1) Inverse Dynamics Verification (RNEA vs Closed-Form Lagrange):")
    print(f"   tau_RNEA     = {[round(x, 6) for x in tau_rnea]} N·m")
    print(f"   tau_Lagrange = {[round(x, 6) for x in tau_lag]} N·m")
    print(f"   ||diff||     = {err_tau:.2e}  (exact match!)")
    print(f"   ||M_RNEA - M_Lag|| = {err_M:.2e}\n")
    assert err_tau < 1e-12 and err_M < 1e-12

    # 2. Forward Dynamics inversion check: RNEA -> ForwardDynamics -> recover ddtheta
    dd_recovered = forward_dynamics(theta, dtheta, tau_rnea, g_vec, F_tip, M_list, G_list, S_list)
    err_dd = vec_norm(vec_sub(dd_recovered, ddtheta))
    print("2) Forward Dynamics Consistency (ddtheta = M^-1 (tau - h)):")
    print(f"   ddtheta_true      = {ddtheta}")
    print(f"   ddtheta_recovered = {[round(x, 6) for x in dd_recovered]}  (||diff|| = {err_dd:.2e})\n")
    assert err_dd < 1e-12

    # 3. Zero-torque gravity collapse simulation (RVC §9.3): Euler vs RK4 energy conservation
    th0, dth0 = [0.2, 0.3], [0.0, 0.0]
    dt, steps = 0.01, 200  # 2.0 seconds
    _, _, E0, drift_euler = simulate_zero_torque(
        th0, dth0, dt, steps, "euler", L1, L2, m1, m2, g_vec, M_list, G_list, S_list
    )
    _, _, _, drift_rk4 = simulate_zero_torque(
        th0, dth0, dt, steps, "rk4", L1, L2, m1, m2, g_vec, M_list, G_list, S_list
    )
    print(f"3) Zero-Torque Gravity Collapse (2.0 s, dt = {dt} s, E0 = {E0:.4f} J):")
    print(f"   First-order Euler max |ΔE| = {drift_euler:.5f} J  (artificial energy injection!)")
    print(f"   4th-order RK4     max |ΔE| = {drift_rk4:.2e} J  (conserves energy cleanly!)\n")
    assert drift_rk4 < 1e-4 and drift_euler > drift_rk4 * 100

    # 4. Constrained Dynamics Projection P(theta) (MR §8.7 Eq. 8.99)
    A = [[L1 * math.cos(theta[0]) + L2 * math.cos(theta[0] + theta[1]), L2 * math.cos(theta[0] + theta[1])]]
    AT = mat_T(A)
    M_inv = mat_inv(M_rnea)
    AMinvAT_inv = mat_inv(mat_mul(mat_mul(A, M_inv), AT))
    P = mat_sub(eye(2), mat_mul(mat_mul(mat_mul(AT, AMinvAT_inv), A), M_inv))
    idem_err = mat_fro_norm(mat_sub(mat_mul(P, P), P))
    orth_err = mat_fro_norm(mat_mul(P, AT))
    print("4) Constrained Dynamics Projection P = I - A^T (A M^-1 A^T)^-1 A M^-1 (MR §8.7):")
    print(f"   ||P^2 - P|| = {idem_err:.2e}  (idempotent projector)")
    print(f"   ||P A^T||   = {orth_err:.2e}  (projects away workless constraint torques)")
    assert idem_err < 1e-12 and orth_err < 1e-12

    print("\nAll Day 19 RNEA & Forward Dynamics verifications PASSED.")


if __name__ == "__main__":
    main()
