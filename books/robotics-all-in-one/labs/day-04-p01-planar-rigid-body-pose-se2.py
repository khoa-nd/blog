#!/usr/bin/env python3
"""
Robotics All-in-One — Day 04 Lab:
2D Rigid-Body Pose, Relative Frames, SE(2) Composition & Planar Screw Motion
Synthesizes Modern Robotics (Lynch & Park §3.1) & Robotics, Vision and Control (Peter Corke §2.1).
Pure Python standard library (zero external dependencies).
"""

import math


def se2(x: float, y: float, theta: float) -> list[list[float]]:
    """3x3 homogeneous transformation matrix T in SE(2)."""
    c, s = math.cos(theta), math.sin(theta)
    return [
        [c, -s, float(x)],
        [s,  c, float(y)],
        [0.0, 0.0, 1.0],
    ]


def matmul3(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
    """Multiply two 3x3 matrices."""
    return [
        [sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)]
        for i in range(3)
    ]


def se2_inv(T: list[list[float]]) -> list[list[float]]:
    """Fast analytical inverse of T = [R, p; 0, 1] in SE(2): T^-1 = [R^T, -R^T p; 0, 1]."""
    c, s = T[0][0], T[1][0]
    px, py = T[0][2], T[1][2]
    return [
        [ c, s, -(c * px + s * py)],
        [-s, c, -(-s * px + c * py)],
        [0.0, 0.0, 1.0],
    ]


def homtrans(T: list[list[float]], pt: tuple[float, float]) -> tuple[float, float]:
    """Transform a 2D Euclidean point using a 3x3 SE(2) matrix (e2h -> multiply -> h2e)."""
    x, y = pt
    return (
        T[0][0] * x + T[0][1] * y + T[0][2],
        T[1][0] * x + T[1][1] * y + T[1][2],
    )


def allclose_mat(A: list[list[float]], B: list[list[float]], tol: float = 1e-9) -> bool:
    return all(abs(A[i][j] - B[i][j]) < tol for i in range(3) for j in range(3))


def planar_screw_from_se2(T: list[list[float]]):
    """
    Extract planar screw parameters from T = (R(beta), p) in SE(2) (MR §3.1 Fig. 3.5):
      - beta: rotation angle (rad)
      - center s = (I - R)^-1 p: fixed center of rotation (None if pure translation)
      - screw axis S = (omega, vx, vy) and distance theta
    """
    c, s_ang = T[0][0], T[1][0]
    px, py = T[0][2], T[1][2]
    beta = math.atan2(s_ang, c)
    if abs(beta) < 1e-10:
        dist = math.hypot(px, py)
        v = (px / dist, py / dist) if dist > 1e-12 else (0.0, 0.0)
        return 0.0, None, (0.0, v[0], v[1]), dist

    # Solve (I - R) s = p in closed form; det(I - R) = 2 - 2 cos(beta)
    det = 2.0 - 2.0 * c
    sx = ((1.0 - c) * px - s_ang * py) / det
    sy = (s_ang * px + (1.0 - c) * py) / det
    # Unit angular velocity omega = 1 about s moves the origin at v = (s_y, -s_x)
    S = (1.0, sy, -sx)
    return beta, (sx, sy), S, beta


def exp_se2(S: tuple[float, float, float], theta: float) -> list[list[float]]:
    """Closed-form matrix exponential exp([S] * theta) on SE(2)."""
    omega, vx, vy = S
    if abs(omega) < 1e-10:
        return se2(vx * theta, vy * theta, 0.0)
    ang = omega * theta
    c, s_ang = math.cos(ang), math.sin(ang)
    px = (s_ang * vx - (1.0 - c) * vy) / omega
    py = ((1.0 - c) * vx + s_ang * vy) / omega
    return se2(px, py, ang)


def main() -> None:
    print("=== 1. RVC §2.1: SE(2) Composition & Non-Commutativity ===")
    T1 = se2(1.0, 2.0, math.radians(30.0))
    T2 = se2(2.0, 1.0, 0.0)
    T3 = matmul3(T1, T2)
    T4 = matmul3(T2, T1)

    print(f"T3 = T1 @ T2 -> origin = ({T3[0][2]:.4f}, {T3[1][2]:.4f}), theta = {math.degrees(math.atan2(T3[1][0], T3[0][0])):.1f} deg")
    print(f"T4 = T2 @ T1 -> origin = ({T4[0][2]:.4f}, {T4[1][2]:.4f}), theta = {math.degrees(math.atan2(T4[1][0], T4[0][0])):.1f} deg")
    assert not allclose_mat(T3, T4), "SE(2) composition must be non-commutative!"

    # Verify analytical inverse & transform world point P = (3, 2)
    T1_inv = se2_inv(T1)
    assert allclose_mat(matmul3(T1, T1_inv), se2(0.0, 0.0, 0.0)), "Analytical inverse failed!"
    P_world = (3.0, 2.0)
    P_in_1 = homtrans(T1_inv, P_world)
    P_in_2 = homtrans(se2_inv(T2), P_world)
    print(f"Point P=(3,2) in frame {{1}}: ({P_in_1[0]:.4f}, {P_in_1[1]:.4f})  [RVC: (1.7321, -1.0000)]")
    print(f"Point P=(3,2) in frame {{2}}: ({P_in_2[0]:.4f}, {P_in_2[1]:.4f})  [RVC: (1.0000,  1.0000)]")
    assert math.isclose(P_in_1[0], math.sqrt(3.0), abs_tol=1e-9) and math.isclose(P_in_1[1], -1.0, abs_tol=1e-9)
    assert math.isclose(P_in_2[0], 1.0, abs_tol=1e-9) and math.isclose(P_in_2[1], 1.0, abs_tol=1e-9)

    print("\n=== 2. RVC §2.1 Fig. 2.5: Pose-Graph Loop Closure ===")
    T_OF = se2(0.5, 4.0, math.radians(-45.0))
    T_OR = se2(3.5, 1.5, math.radians(20.0))
    T_FR = matmul3(se2_inv(T_OF), T_OR)
    assert allclose_mat(matmul3(T_OF, T_FR), T_OR), "Pose-graph loop closure failed!"
    print(f"^F T_R origin = ({T_FR[0][2]:.3f}, {T_FR[1][2]:.3f}), angle = {math.degrees(math.atan2(T_FR[1][0], T_FR[0][0])):.1f} deg")

    print("\n=== 3. MR §3.1 Fig. 3.5: Rigid Displacement vs. Planar Screw Motion ===")
    T_disp = se2(2.0, 2.0, math.pi / 2.0)
    T_c = se2(3.0, 1.0, math.pi)
    T_c_prime = matmul3(T_disp, T_c)
    print(f"Frame {{c}} displaced to {{c'}}: origin = ({T_c_prime[0][2]:.1f}, {T_c_prime[1][2]:.1f})  [MR Fig. 3.5: (1.0, 5.0)]")
    assert math.isclose(T_c_prime[0][2], 1.0, abs_tol=1e-9) and math.isclose(T_c_prime[1][2], 5.0, abs_tol=1e-9)

    beta, center_s, S, theta = planar_screw_from_se2(T_disp)
    T_reconstructed = exp_se2(S, theta)
    print(f"Screw center s = ({center_s[0]:.2f}, {center_s[1]:.2f}), beta = {math.degrees(beta):.1f} deg")
    print(f"Screw axis S = (omega, vx, vy) = ({S[0]:.2f}, {S[1]:.2f}, {S[2]:.2f}), S*theta = ({S[0]*theta:.4f}, {S[1]*theta:.4f}, {S[2]*theta:.4f})")
    assert math.isclose(center_s[0], 0.0, abs_tol=1e-9) and math.isclose(center_s[1], 2.0, abs_tol=1e-9)
    assert allclose_mat(T_reconstructed, T_disp)
    print("All SE(2) composition, inverse, pose-graph, and planar screw checks passed!")


if __name__ == "__main__":
    main()
