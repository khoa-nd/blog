#!/usr/bin/env python3
"""
Day 02 Hands-On Lab — Degrees of Freedom, Robot Joints & Grübler's Formula
Source: Lynch & Park, Modern Robotics (§2.1–2.2)

Pure Python standard library (zero external dependencies). Demonstrates:
  1. First-principles derivation of rigid-body DOF (3 in 2D, 6 in 3D) from the
     exact rank of the pairwise distance-constraint Jacobian — including why a
     4th rigid point adds 0 new DOF.
  2. General Grübler's formula evaluator verifying every planar & spatial
     mechanism in MR §2.2 (open chains, 4-bar, slider-crank, 5-bar, Stephenson
     & Watt 6-bars, overlapping pins, parallelogram trap, Delta robot, and
     Stewart-Gough UPS vs. SPS).
  3. Planar 4-bar closed-chain loop-closure solver (1-DOF motion sweep).
"""
from __future__ import annotations

import math
from typing import Iterable, List, Sequence, Tuple


JOINT_DOF = {
    "R": 1,   # Revolute
    "P": 1,   # Prismatic
    "H": 1,   # Helical
    "C": 2,   # Cylindrical
    "U": 2,   # Universal
    "S": 3,   # Spherical
    "RP": 2,  # Compound Revolute-Prismatic pair
}


def matrix_rank(matrix: Sequence[Sequence[float]], tol: float = 1e-9) -> int:
    """Compute exact numerical matrix rank via Gaussian elimination with partial pivoting."""
    if not matrix or not matrix[0]:
        return 0
    M: List[List[float]] = [list(map(float, row)) for row in matrix]
    n_rows, n_cols = len(M), len(M[0])
    rank = 0
    for col in range(n_cols):
        if rank >= n_rows:
            break
        pivot_row = max(range(rank, n_rows), key=lambda r: abs(M[r][col]))
        if abs(M[pivot_row][col]) <= tol:
            continue
        M[rank], M[pivot_row] = M[pivot_row], M[rank]
        pivot = M[rank][col]
        for r in range(rank + 1, n_rows):
            factor = M[r][col] / pivot
            if abs(factor) > tol:
                for c in range(col, n_cols):
                    M[r][c] -= factor * M[rank][c]
        rank += 1
    return rank


def rigid_body_dof_from_points(points: Sequence[Sequence[float]]) -> Tuple[int, int, int]:
    """Compute DOF = (total point coords) - rank(J_distance) for a rigid cloud of points.

    Each pair (i, j) enforces ||p_i - p_j||^2 = d_ij^2, whose differential is
    2 (p_i - p_j)^T (dp_i - dp_j) = 0.
    """
    n_pts = len(points)
    dim = len(points[0])
    total_vars = n_pts * dim
    rows: List[List[float]] = []
    for i in range(n_pts):
        for j in range(i + 1, n_pts):
            row = [0.0] * total_vars
            for k in range(dim):
                diff = float(points[i][k]) - float(points[j][k])
                row[i * dim + k] = 2.0 * diff
                row[j * dim + k] = -2.0 * diff
            rows.append(row)
    indep_constraints = matrix_rank(rows)
    return total_vars - indep_constraints, total_vars, indep_constraints


def grubler_dof(m: int, N: int, joints: Iterable[str]) -> Tuple[int, int, int]:
    """Evaluate Grübler's formula: dof = m*(N - 1 - J) + sum(f_i).

    Returns (dof, body_freedoms, total_joint_constraints).
    """
    if m not in (3, 6):
        raise ValueError("m must be 3 (planar) or 6 (spatial)")
    joint_list = list(joints)
    J = len(joint_list)
    freedoms = [JOINT_DOF[j] for j in joint_list]
    body_freedoms = m * (N - 1)
    joint_constraints = sum(m - f for f in freedoms)
    dof = m * (N - 1 - J) + sum(freedoms)
    assert dof == body_freedoms - joint_constraints
    return dof, body_freedoms, joint_constraints


def solve_four_bar_angles(
    L1: float, L2: float, L3: float, L4: float, theta2: float
) -> Tuple[float, float]:
    """Analytic loop-closure solver for a planar 4-bar linkage (1 DOF driven by theta2).

    Ground link L1 lies on +x from (0,0) to (L1,0).
    Returns (theta3, theta4) in radians for the elbow-up assembly branch.
    """
    bx, by = L2 * math.cos(theta2), L2 * math.sin(theta2)
    dx, dy = L1, 0.0
    vx, vy = dx - bx, dy - by
    dist = math.hypot(vx, vy)
    if dist > L3 + L4 or dist < abs(L3 - L4):
        raise ValueError("Four-bar linkage cannot close at this crank angle.")

    a = (L3**2 - L4**2 + dist**2) / (2.0 * dist)
    h = math.sqrt(max(0.0, L3**2 - a**2))
    px = bx + a * vx / dist
    py = by + a * vy / dist
    cx = px - h * vy / dist
    cy = py + h * vx / dist

    theta3 = math.atan2(cy - by, cx - bx)
    theta4 = math.atan2(cy - dy, cx - dx)
    res_x = L2 * math.cos(theta2) + L3 * math.cos(theta3) - L4 * math.cos(theta4) - L1
    res_y = L2 * math.sin(theta2) + L3 * math.sin(theta3) - L4 * math.sin(theta4)
    assert math.hypot(res_x, res_y) < 1e-10
    return theta3, theta4


def main() -> None:
    print("=" * 68)
    print("PART 1: FIRST-PRINCIPLES RIGID-BODY DOF (DISTANCE JACOBIAN RANK)")
    print("=" * 68)
    cases = [
        ("2D coin (3 noncollinear pts)", [[0, 0], [1, 0], [0.3, 0.9]]),
        ("2D coin (4 pts — 1 redundant eq)", [[0, 0], [1, 0], [0.3, 0.9], [0.7, 0.4]]),
        ("3D coin (3 noncollinear pts)", [[0, 0, 0], [1, 0, 0], [0.3, 0.9, 0.2]]),
        ("3D coin (4 noncoplanar pts)", [[0, 0, 0], [1, 0, 0], [0.3, 0.9, 0.2], [0.4, 0.3, 1.1]]),
    ]
    for name, pts in cases:
        dof, n_vars, rank = rigid_body_dof_from_points(pts)
        print(f"  {name:<34} -> {n_vars:2d} vars - {rank:2d} indep. eqs = {dof} DOF")

    print("\n" + "=" * 68)
    print("PART 2: GRÜBLER'S FORMULA ON MODERN ROBOTICS (§2.2) MECHANISMS")
    print("=" * 68)
    mechanisms = [
        ("4-bar linkage (Ex 2.3)", 3, 4, ["R"] * 4, 1),
        ("Slider-crank way i (Ex 2.3)", 3, 4, ["R"] * 3 + ["P"], 1),
        ("Slider-crank way ii (Ex 2.3)", 3, 3, ["R"] * 2 + ["RP"], 1),
        ("6R planar serial chain (Ex 2.4)", 3, 7, ["R"] * 6, 6),
        ("5-bar planar linkage (Ex 2.4)", 3, 5, ["R"] * 5, 2),
        ("Stephenson / Watt 6-bar (Ex 2.4)", 3, 6, ["R"] * 7, 1),
        ("Overlapping pin way i (Ex 2.5)", 3, 8, ["R"] * 8 + ["P"], 3),
        ("Overlapping pin way ii (Ex 2.5)", 3, 7, ["R"] * 7 + ["RP"], 3),
        ("Parallelogram trap (Ex 2.6)*", 3, 5, ["R"] * 6, 0),
        ("Delta robot (Ex 2.7)**", 6, 17, ["R"] * 9 + ["S"] * 12, 15),
        ("Stewart-Gough 6-UPS (Ex 2.8)", 6, 14, ["U"] * 6 + ["P"] * 6 + ["S"] * 6, 6),
        ("Stewart-Gough 6-SPS (Ex 2.8)**", 6, 14, ["S"] * 6 + ["P"] * 6 + ["S"] * 6, 12),
    ]
    for name, m, N, joints, expected in mechanisms:
        dof, bf, jc = grubler_dof(m, N, joints)
        assert dof == expected, f"Mismatch on {name}: got {dof}, expected {expected}"
        print(f"  {name:<33} | m={m} N={N:2d} J={len(joints):2d} | {bf:2d}-{jc:2d} = {dof:2d} DOF")

    print("  *  Parallelogram: Grübler=0 (lower bound), actual=1 (redundant constraint).")
    print("  ** Delta (3 ext + 12 rod spins) & 6-SPS (6 ext + 6 leg spins) have internal DOF.")

    print("\n" + "=" * 68)
    print("PART 3: 1-DOF PLANAR 4-BAR LOOP-CLOSURE SWEEP (L = [4, 1.5, 3.5, 3])")
    print("=" * 68)
    for deg in (0, 60, 120, 180, 240, 300):
        t3, t4 = solve_four_bar_angles(4.0, 1.5, 3.5, 3.0, math.radians(deg))
        print(
            f"  crank theta2 = {deg:3d} deg  ->  "
            f"coupler theta3 = {math.degrees(t3):+6.1f} deg, "
            f"rocker theta4 = {math.degrees(t4):+6.1f} deg"
        )


if __name__ == "__main__":
    main()
