#!/usr/bin/env python3
"""
Day 06 Lab — Angular Velocity, so(3) & Exponential Coordinates of Rotation (Rodrigues)
Pure Python (stdlib `math` only — zero external dependencies).
First-Principles synthesis of:
  - Modern Robotics (Lynch & Park), §3.2.2–3.2.3
  - Robotics, Vision and Control (Peter Corke), §3.2

Run: python3 day-06-p02-angular-velocity-so3-rodrigues.py
"""

import math


def eye3() -> list[list[float]]:
    return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def matmul(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def matvec(M: list[list[float]], v: list[float]) -> list[float]:
    return [sum(M[i][k] * v[k] for k in range(3)) for i in range(3)]


def transpose(M: list[list[float]]) -> list[list[float]]:
    return [[M[j][i] for j in range(3)] for i in range(3)]


def mat_add(A: list[list[float]], B: list[list[float]], sB: float = 1.0) -> list[list[float]]:
    return [[A[i][j] + sB * B[i][j] for j in range(3)] for i in range(3)]


def frob_norm(M: list[list[float]]) -> float:
    return math.sqrt(sum(M[i][j] ** 2 for i in range(3) for j in range(3)))


def vec_norm(v: list[float]) -> float:
    return math.sqrt(sum(x * x for x in v))


def cross(a: list[float], b: list[float]) -> list[float]:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def det3(M: list[list[float]]) -> float:
    return (
        M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1])
        - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
        + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0])
    )


def skew(w: list[float]) -> list[list[float]]:
    """Map 3-vector w to 3x3 skew-symmetric matrix [w] in so(3) (RVC: skew(w))."""
    wx, wy, wz = w
    return [[0.0, -wz, wy], [wz, 0.0, -wx], [-wy, wx, 0.0]]


def vex(S: list[list[float]]) -> list[float]:
    """Inverse of skew: map 3x3 skew-symmetric matrix to 3-vector (RVC: vex(S))."""
    return [0.5 * (S[2][1] - S[1][2]), 0.5 * (S[0][2] - S[2][0]), 0.5 * (S[1][0] - S[0][1])]


def rodrigues_exp(w_hat: list[float], theta: float) -> list[list[float]]:
    """Matrix exponential exp([w_hat] * theta) via Rodrigues' formula (MR Eq. 3.51)."""
    n = vec_norm(w_hat)
    if n < 1e-12 or abs(theta) < 1e-12:
        return eye3()
    u = [x / n for x in w_hat]
    K = skew(u)
    K2 = matmul(K, K)
    s, c = math.sin(theta), 1.0 - math.cos(theta)
    I = eye3()
    return [[I[i][j] + s * K[i][j] + c * K2[i][j] for j in range(3)] for i in range(3)]


def so3_log(R: list[list[float]]) -> list[list[float]]:
    """Matrix logarithm log(R) = [w_hat] * theta in so(3) using MR 3-case algorithm (Eq. 3.58–3.61)."""
    if frob_norm(mat_add(R, eye3(), -1.0)) < 1e-9:
        return [[0.0] * 3 for _ in range(3)]
    tr = R[0][0] + R[1][1] + R[2][2]
    cos_theta = max(-1.0, min(1.0, (tr - 1.0) / 2.0))
    if abs(cos_theta + 1.0) < 1e-7:
        # Singularity theta = pi: extract axis from largest diagonal entry of I + R
        diag = [R[0][0], R[1][1], R[2][2]]
        idx = diag.index(max(diag))
        col = [R[r][idx] + (1.0 if r == idx else 0.0) for r in range(3)]
        scale = math.sqrt(2.0 * (1.0 + R[idx][idx]))
        w_hat = [x / scale for x in col]
        return [[math.pi * v for v in row] for row in skew(w_hat)]
    theta = math.acos(cos_theta)
    factor = theta / (2.0 * math.sin(theta))
    return [[factor * (R[i][j] - R[j][i]) for j in range(3)] for i in range(3)]


def trnorm(R: list[list[float]]) -> list[list[float]]:
    """Re-orthonormalize a drifted rotation matrix via cross-product repair (RVC §3.2.3 trnorm)."""
    c3 = [R[0][2], R[1][2], R[2][2]]
    c2 = [R[0][1], R[1][1], R[2][1]]
    c1 = cross(c2, c3)
    c2 = cross(c3, c1)
    cols = [[x / vec_norm(c) for x in c] for c in (c1, c2, c3)]
    return [[cols[j][i] for j in range(3)] for i in range(3)]


def ortho_err(R: list[list[float]]) -> float:
    return frob_norm(mat_add(matmul(transpose(R), R), eye3(), -1.0))


def fmt_mat(M: list[list[float]]) -> str:
    return "\n".join("  [ " + " ".join(f"{v:7.4f}" for v in row) + " ]" for row in M)


def main() -> None:
    print("=== 1. Verify [w_hat]^3 = -[w_hat] & MR Example 3.12 ===")
    w1 = [0.0, math.sqrt(3.0) / 2.0, 0.5]  # (0, 0.866, 0.5)
    theta1 = math.radians(30.0)
    K1 = skew(w1)
    K1_cube = matmul(matmul(K1, K1), K1)
    assert frob_norm(mat_add(K1_cube, K1, 1.0)) < 1e-12, "Cayley-Hamilton identity failed!"
    R312 = rodrigues_exp(w1, theta1)
    print("R (MR Example 3.12):\n" + fmt_mat(R312))
    log_vec = vex(so3_log(R312))
    expected = [x * theta1 for x in w1]
    print("Recovered exp coords:", [round(x, 4) for x in log_vec], "| expected:", [round(x, 4) for x in expected])
    assert vec_norm([a - b for a, b in zip(log_vec, expected)]) < 1e-10

    print("\n=== 2. Verify Matrix Logarithm Singularity Branch (theta = pi) ===")
    w_pi = [1.0 / 3.0, -2.0 / 3.0, 2.0 / 3.0]
    R_pi = rodrigues_exp(w_pi, math.pi)
    w_rec = [x / math.pi for x in vex(so3_log(R_pi))]
    R_rebuilt = rodrigues_exp(w_rec, math.pi)
    tr_pi = R_pi[0][0] + R_pi[1][1] + R_pi[2][2]
    diff_pi = frob_norm(mat_add(R_rebuilt, R_pi, -1.0))
    print(f"tr(R_pi) = {tr_pi:.6f} | ||R_rebuilt - R_pi||_F = {diff_pi:.2e}")
    assert diff_pi < 1e-10

    print("\n=== 3. Verify Space vs. Body Angular Velocity (MR Prop. 3.8 & 3.9) ===")
    w_b = [0.8, 1.2, 1.5]
    R_dot = matmul(R312, skew(w_b))
    w_s_from_rdot = vex(matmul(R_dot, transpose(R312)))
    w_s_from_rot = matvec(R312, w_b)
    print("w_s via R_dot @ R^T:", [round(x, 4) for x in w_s_from_rdot])
    print("w_s via R @ w_b    :", [round(x, 4) for x in w_s_from_rot])
    assert vec_norm([a - b for a, b in zip(w_s_from_rdot, w_s_from_rot)]) < 1e-12

    print("\n=== 4. Infinitesimal Rotations Commute (RVC §3.2.2) ===")
    Rx = rodrigues_exp([1.0, 0.0, 0.0], 0.001)
    Ry = rodrigues_exp([0.0, 1.0, 0.0], 0.002)
    Rz = rodrigues_exp([0.0, 0.0, 1.0], 0.003)
    diff_inf = frob_norm(mat_add(matmul(matmul(Rx, Ry), Rz), matmul(matmul(Ry, Rx), Rz), -1.0))
    print(f"||Rx(0.001)Ry(0.002)Rz(0.003) - RyRxRz||_F = {diff_inf:.2e}")
    assert diff_inf < 1e-5

    print("\n=== 5. Strapdown IMU Attitude Integration (RVC §3.2.3 vs Lie-Group exp) ===")
    dt = 0.05
    steps = 100
    R_euler = eye3()
    R_euler_norm = eye3()
    R_lie = eye3()
    for k in range(steps):
        t = k * dt
        w = [0.5 * math.sin(t), 1.0 * math.sin(0.6 * t), 1.5 * math.cos(0.4 * t)]
        step_e = mat_add(eye3(), skew(w), dt)
        R_euler = matmul(R_euler, step_e)
        R_euler_norm = trnorm(matmul(R_euler_norm, step_e))
        w_mag = vec_norm(w)
        R_lie = matmul(R_lie, rodrigues_exp(w, w_mag * dt))

    print(f"After {steps} steps (dt={dt}s):")
    print(f"  Raw Euler     ||R^T R - I|| = {ortho_err(R_euler):.6f}  | det = {det3(R_euler):.6f}")
    print(f"  Euler+trnorm  ||R^T R - I|| = {ortho_err(R_euler_norm):.2e}  | det = {det3(R_euler_norm):.6f}")
    print(f"  Lie-group exp ||R^T R - I|| = {ortho_err(R_lie):.2e}  | det = {det3(R_lie):.6f}")
    assert ortho_err(R_lie) < 1e-12
    print("\nAll Day 06 first-principles checks passed!")


if __name__ == "__main__":
    main()
