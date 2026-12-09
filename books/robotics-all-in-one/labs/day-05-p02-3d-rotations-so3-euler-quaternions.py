#!/usr/bin/env python3
"""
Day 05 Lab — 3D Rotations: SO(3), Euler Angles, Gimbal Lock & Unit Quaternions
Pure Python (stdlib `math` only — zero external dependencies).
First-Principles synthesis of:
  - Modern Robotics (Lynch & Park), §3.2.1 & Appendix B
  - Robotics, Vision and Control (Peter Corke), §2.2.1

Run: python3 day-05-p02-3d-rotations-so3-euler-quaternions.py
"""
import math


def rotx(th: float) -> list[list[float]]:
    c, s = math.cos(th), math.sin(th)
    return [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]]


def roty(th: float) -> list[list[float]]:
    c, s = math.cos(th), math.sin(th)
    return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]


def rotz(th: float) -> list[list[float]]:
    c, s = math.cos(th), math.sin(th)
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def matmul(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def matvec(R: list[list[float]], v: list[float]) -> list[float]:
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


def transpose(R: list[list[float]]) -> list[list[float]]:
    return [[R[j][i] for j in range(3)] for i in range(3)]


def det3(R: list[list[float]]) -> float:
    return (
        R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1])
        - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0])
        + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0])
    )


def allclose_mat(A: list[list[float]], B: list[list[float]], tol: float = 1e-9) -> bool:
    return all(abs(A[i][j] - B[i][j]) < tol for i in range(3) for j in range(3))


def allclose_vec(a: list[float], b: list[float], tol: float = 1e-9) -> bool:
    return all(abs(x - y) < tol for x, y in zip(a, b))


def is_so3(R: list[list[float]], tol: float = 1e-9) -> bool:
    """Verify R^T R = I and det(R) = +1 (MR Def. 3.1)."""
    eye = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    return allclose_mat(matmul(transpose(R), R), eye, tol) and abs(det3(R) - 1.0) < tol


def zyx_euler_to_R(alpha: float, beta: float, gamma: float) -> list[list[float]]:
    """Body-fixed ZYX Euler = Space-fixed XYZ Roll-Pitch-Yaw (MR Eq. B.1 & B.8)."""
    return matmul(matmul(rotz(alpha), roty(beta)), rotx(gamma))


def R_to_zyx_euler(R: list[list[float]]) -> tuple[float, float, float]:
    """MR Algorithm B.1.1: extract ZYX Euler angles (alpha, beta, gamma)."""
    r31 = max(-1.0, min(1.0, R[2][0]))
    if abs(r31 + 1.0) < 1e-9:  # beta = +pi/2 (gimbal lock)
        return 0.0, math.pi / 2.0, math.atan2(R[0][1], R[1][1])
    if abs(r31 - 1.0) < 1e-9:  # beta = -pi/2 (gimbal lock)
        return 0.0, -math.pi / 2.0, -math.atan2(R[0][1], R[1][1])
    beta = math.atan2(-r31, math.hypot(R[0][0], R[1][0]))
    alpha = math.atan2(R[1][0], R[0][0])
    gamma = math.atan2(R[2][1], R[2][2])
    return alpha, beta, gamma


def axis_angle_to_quat(axis: list[float], theta: float) -> list[float]:
    """MR Eq. B.9 / RVC Eq. 2.18: q = [cos(theta/2), w_hat * sin(theta/2)]."""
    norm = math.sqrt(sum(x * x for x in axis))
    w = [x / norm for x in axis]
    s = math.sin(theta / 2.0)
    return [math.cos(theta / 2.0), w[0] * s, w[1] * s, w[2] * s]


def quat_mul(q: list[float], p: list[float]) -> list[float]:
    """Hamilton product q (x) p (MR Eq. B.15 / RVC §2.2.1.6)."""
    q0, q1, q2, q3 = q
    p0, p1, p2, p3 = p
    return [
        q0 * p0 - q1 * p1 - q2 * p2 - q3 * p3,
        q0 * p1 + p0 * q1 + q2 * p3 - q3 * p2,
        q0 * p2 + p0 * q2 - q1 * p3 + q3 * p1,
        q0 * p3 + p0 * q3 + q1 * p2 - q2 * p1,
    ]


def quat_conj(q: list[float]) -> list[float]:
    return [q[0], -q[1], -q[2], -q[3]]


def quat_to_R(q: list[float]) -> list[list[float]]:
    """MR Eq. B.12: unit quaternion q = (q0, q1, q2, q3) -> R in SO(3)."""
    n = math.sqrt(sum(c * c for c in q))
    q0, q1, q2, q3 = [c / n for c in q]
    return [
        [q0*q0 + q1*q1 - q2*q2 - q3*q3, 2*(q1*q2 - q0*q3),             2*(q0*q2 + q1*q3)],
        [2*(q0*q3 + q1*q2),             q0*q0 - q1*q1 + q2*q2 - q3*q3, 2*(q2*q3 - q0*q1)],
        [2*(q1*q3 - q0*q2),             2*(q0*q1 + q2*q3),             q0*q0 - q1*q1 - q2*q2 + q3*q3],
    ]


def R_to_quat(R: list[list[float]]) -> list[float]:
    """Numerically stable Shepperd / MR Eq. B.10-B.11 extraction."""
    tr = R[0][0] + R[1][1] + R[2][2]
    if tr > 0.0:
        s = 2.0 * math.sqrt(1.0 + tr)
        return [0.25 * s, (R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s]
    diag = [R[0][0], R[1][1], R[2][2]]
    i = diag.index(max(diag))
    if i == 0:
        s = 2.0 * math.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2])
        return [(R[2][1] - R[1][2]) / s, 0.25 * s, (R[0][1] + R[1][0]) / s, (R[0][2] + R[2][0]) / s]
    if i == 1:
        s = 2.0 * math.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2])
        return [(R[0][2] - R[2][0]) / s, (R[0][1] + R[1][0]) / s, 0.25 * s, (R[1][2] + R[2][1]) / s]
    s = 2.0 * math.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1])
    return [(R[1][0] - R[0][1]) / s, (R[0][2] + R[2][0]) / s, (R[1][2] + R[2][1]) / s, 0.25 * s]


def quat_rotate_vec(q: list[float], v: list[float]) -> list[float]:
    """RVC §2.2.1.6: v' = q (x) (0, v) (x) q*."""
    return quat_mul(quat_mul(q, [0.0, v[0], v[1], v[2]]), quat_conj(q))[1:]


def fmt_mat(R: list[list[float]]) -> str:
    return "\n".join("  [" + ", ".join(f"{x:7.4f}" for x in row) + "]" for row in R)


def main() -> None:
    print("=== 1. SO(3) Non-Commutativity (RVC Fig. 2.11) ===")
    R_xy = matmul(rotx(math.pi / 2), roty(math.pi / 2))
    R_yx = matmul(roty(math.pi / 2), rotx(math.pi / 2))
    assert is_so3(R_xy) and is_so3(R_yx)
    print("Rx(90) @ Ry(90):\n" + fmt_mat(R_xy))
    print("Ry(90) @ Rx(90):\n" + fmt_mat(R_yx))
    print("Equal?", allclose_mat(R_xy, R_yx))

    print("\n=== 2. Fixed-Frame vs Body-Frame Rotation (MR Fig. 3.9) ===")
    R_sb = roty(math.pi / 2)
    R_op = rotz(math.pi / 2)
    R_fixed = matmul(R_op, R_sb)  # Premultiply: rotate about fixed {s} z-axis
    R_body = matmul(R_sb, R_op)   # Postmultiply: rotate about body {b} z-axis
    print("Fixed-frame R @ R_sb x_b =", [round(x, 3) for x in [R_fixed[0][0], R_fixed[1][0], R_fixed[2][0]]])
    print("Body-frame  R_sb @ R x_b =", [round(x, 3) for x in [R_body[0][0], R_body[1][0], R_body[2][0]]])

    print("\n=== 3. Gimbal Lock Singularity at beta = +90 deg (MR App. B.1) ===")
    R_lock_1 = zyx_euler_to_R(math.radians(50), math.radians(90), math.radians(30))
    R_lock_2 = zyx_euler_to_R(math.radians(85), math.radians(90), math.radians(65))
    assert allclose_mat(R_lock_1, R_lock_2)
    a, b, g = R_to_zyx_euler(R_lock_1)
    print(f"R(50,90,30) == R(85,90,65)? {allclose_mat(R_lock_1, R_lock_2)} (only alpha - gamma = 20 deg matters!)")
    print(f"Inverse recovery picks alpha=0: ({math.degrees(a):.1f}, {math.degrees(b):.1f}, {math.degrees(g):.1f}) deg")

    print("\n=== 4. Unit Quaternions S^3: Double Cover, Composition & Vector Rotation ===")
    R_rvc = matmul(matmul(rotx(0.1), roty(0.2)), rotz(0.3))
    q = R_to_quat(R_rvc)
    q_norm = math.sqrt(sum(c * c for c in q))
    print(f"RVC rpy2r(0.1,0.2,0.3) -> q = {q[0]:.5f} <{q[1]:.5f}, {q[2]:.5f}, {q[3]:.5f}>, ||q||={q_norm:.6f}")
    assert allclose_mat(quat_to_R(q), R_rvc)
    assert allclose_mat(quat_to_R([-c for c in q]), R_rvc), "Double cover q and -q must map to identical R!"

    q1 = axis_angle_to_quat([1.0, 0.0, 0.0], math.pi / 2)
    q2 = axis_angle_to_quat([0.0, 1.0, 0.0], math.pi / 2)
    assert allclose_mat(quat_to_R(quat_mul(q1, q2)), R_xy)

    v = [1.0, 0.0, 0.0]
    v_q = quat_rotate_vec(q, v)
    v_R = matvec(R_rvc, v)
    assert allclose_vec(v_q, v_R)
    print("v_rotated via q (x) v (x) q* =", [round(x, 4) for x in v_q], "matches R @ v!")
    print("\nAll Day 05 SO(3), Gimbal Lock, and Unit Quaternion checks PASSED!")


if __name__ == "__main__":
    main()
