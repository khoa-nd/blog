#!/usr/bin/env python3
"""
Day 20 Lab — 3D Torques, Gyroscopic Precession, Nutation & Principal Axes
Volume I, Chapter 20: Rotation in Space

Standard-library Python simulation verifying:
  1. 3D torque rotation law (Eqs. 20.5-20.8) & polar vs. axial parity test
  2. Swivel-chair bicycle wheel conservation of vertical angular momentum
  3. Exact RK4 symmetric-top gyroscope: release-from-rest cycloidal nutation,
     steady precession rate Omega = Mgl / L_s, and required mean dip angle
  4. Lopsided wheel on a shaft: L not parallel to omega, bearing torque,
     and Principal Axes energy formula K = 1/2 (A wx^2 + B wy^2 + C wz^2)
"""
from __future__ import annotations

import math
from typing import Tuple

Vec3 = Tuple[float, float, float]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a: Vec3) -> float:
    return math.sqrt(dot(a, a))


def rotate_z(v: Vec3, theta: float) -> Vec3:
    c, s = math.cos(theta), math.sin(theta)
    return (v[0] * c + v[1] * s, -v[0] * s + v[1] * c, v[2])


def verify_torque_vector_and_parity() -> None:
    print("=== 1. 3D Torque Rotation Law & Polar vs. Axial Parity ===")
    r: Vec3 = (1.4, -0.8, 2.1)
    F: Vec3 = (-3.0, 4.5, 1.2)
    tau = cross(r, F)

    # Rotate coordinate axes around z by theta = 37 degrees (Eqs. 20.3-20.8)
    theta = math.radians(37.0)
    r_p = rotate_z(r, theta)
    F_p = rotate_z(F, theta)
    tau_from_rotated_rF = cross(r_p, F_p)
    tau_rotated_directly = rotate_z(tau, theta)
    err = norm(tuple(a - b for a, b in zip(tau_from_rotated_rF, tau_rotated_directly)))
    print(f"  tau in Joe's frame         = ({tau[0]:+.4f}, {tau[1]:+.4f}, {tau[2]:+.4f})")
    print(f"  r' x F' in Moe's frame     = ({tau_from_rotated_rF[0]:+.4f}, {tau_from_rotated_rF[1]:+.4f}, {tau_from_rotated_rF[2]:+.4f})")
    print(f"  Rotated tau directly       = ({tau_rotated_directly[0]:+.4f}, {tau_rotated_directly[1]:+.4f}, {tau_rotated_directly[2]:+.4f})")
    print(f"  Transformation match error = {err:.2e}")

    # Spatial inversion (mirror parity): r -> -r, F -> -F
    r_inv = (-r[0], -r[1], -r[2])
    F_inv = (-F[0], -F[1], -F[2])
    tau_inv = cross(r_inv, F_inv)
    parity_diff = norm(tuple(a - b for a, b in zip(tau, tau_inv)))
    print(f"  Spatial inversion test: r -> -r (polar flips), tau_inv == +tau (axial invariant!), diff = {parity_diff:.2e}")
    print()


def verify_swivel_chair() -> None:
    print("=== 2. Swivel-Chair Bicycle Wheel (Conservation of L_z) ===")
    I_wheel = 0.12     # kg*m^2 about wheel axle
    omega_wheel = 40.0 # rad/s spin
    I_chair = 2.40     # kg*m^2 (person + swivel chair about vertical axis)
    L_wheel = I_wheel * omega_wheel

    print(f"  Wheel spin L_0 = {L_wheel:.2f} kg*m^2/s | Chair+person I_z = {I_chair:.2f} kg*m^2")
    for deg in (0, 30, 60, 90, 180):
        # Tilt axle from horizontal (0 deg) toward +z (90 deg) and upside-down (-z at 180 deg relative to vertical tilt)
        # Here alpha = angle above horizontal: 0 -> horizontal, 90 -> up (+z), -90 -> down (-z)
        alpha = math.radians(deg if deg <= 90 else -90)
        label = f"{deg:3d} deg (vertical +z)" if deg == 90 else (
            "flip to -z" if deg == 180 else f"{deg:3d} deg above horiz"
        )
        L_wheel_z = L_wheel * math.sin(alpha)
        omega_chair = -L_wheel_z / I_chair
        L_total_z = L_wheel_z + I_chair * omega_chair
        print(f"    Axle {label:20s}: L_wheel,z = {L_wheel_z:+6.3f}, omega_chair = {omega_chair:+6.3f} rad/s, L_tot,z = {L_total_z:+.2e}")
    print()


def simulate_gyroscope_nutation() -> None:
    print("=== 3. Exact Symmetric-Top Gyroscope: Precession & Cycloidal Nutation ===")
    # Symmetric top pivoted at O: spin moment I_s along axle, transverse I_t about pivot
    M = 0.50          # kg
    g = 9.81          # m/s^2
    l = 0.08          # m (pivot to CM)
    I_s = 0.0012      # kg*m^2 (spin inertia about symmetry axis)
    I_t = 0.0040      # kg*m^2 (transverse inertia about pivot O)
    omega_s = 120.0   # rad/s (rapid spin rate)

    # Conserved spin angular momentum along symmetry axis: L_3 = I_s * omega_3
    L_3 = I_s * omega_s
    # Release from rest horizontally: theta(0) = pi/2, theta_dot(0) = 0, phi_dot(0) = 0
    # Conserved vertical angular momentum: L_z = I_t * sin^2(theta) * phi_dot + L_3 * cos(theta) = 0
    L_z = 0.0
    Omega_steady = (M * g * l) / L_3
    dip_theory = (I_t * Omega_steady) / L_3  # small-angle dip: cos(theta_avg) ~ I_t * Omega / L_3

    def phi_dot_of(theta: float) -> float:
        s = math.sin(theta)
        return (L_z - L_3 * math.cos(theta)) / (I_t * s * s)

    def deriv(state: Tuple[float, float, float]) -> Tuple[float, float, float]:
        theta, v_theta, _phi = state
        s = math.sin(theta)
        c = math.cos(theta)
        pdot = (L_z - L_3 * c) / (I_t * s * s)
        # Exact Euler-Lagrange equation for theta:
        # I_t * theta_ddot = I_t * sin(theta)cos(theta) * phi_dot^2 - L_3 * sin(theta) * phi_dot + M g l sin(theta)
        a_theta = (I_t * s * c * pdot * pdot - L_3 * s * pdot + M * g * l * s) / I_t
        return (v_theta, a_theta, pdot)

    def total_energy(theta: float, v_theta: float) -> float:
        pdot = phi_dot_of(theta)
        K_nut = 0.5 * I_t * (v_theta * v_theta + (math.sin(theta) * pdot) ** 2)
        K_spin = 0.5 * L_3 * L_3 / I_s
        U_grav = M * g * l * math.cos(theta)
        return K_nut + K_spin + U_grav

    theta = math.pi / 2.0
    v_theta = 0.0
    phi = 0.0
    E0 = total_energy(theta, v_theta)

    dt = 0.0002
    steps = 10000  # 2.0 seconds total
    max_dip = 0.0
    sum_dip = 0.0
    max_pdot = 0.0
    max_E_err = 0.0

    for _ in range(steps):
        s0 = (theta, v_theta, phi)
        k1 = deriv(s0)
        s1 = tuple(s0[i] + 0.5 * dt * k1[i] for i in range(3))
        k2 = deriv(s1)
        s2 = tuple(s0[i] + 0.5 * dt * k2[i] for i in range(3))
        k3 = deriv(s2)
        s3 = tuple(s0[i] + dt * k3[i] for i in range(3))
        k4 = deriv(s3)
        theta += (dt / 6.0) * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        v_theta += (dt / 6.0) * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        phi += (dt / 6.0) * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])

        dip = theta - math.pi / 2.0
        max_dip = max(max_dip, dip)
        sum_dip += dip
        max_pdot = max(max_pdot, phi_dot_of(theta))
        max_E_err = max(max_E_err, abs(total_energy(theta, v_theta) - E0))

    avg_dip = sum_dip / steps
    avg_pdot = phi / (steps * dt)
    print(f"  Steady precession theory Omega = Mgl/L_s = {Omega_steady:.4f} rad/s")
    print(f"  Simulated mean precession <phi_dot>      = {avg_pdot:.4f} rad/s")
    print(f"  Cycloid peak precession max(phi_dot)     = {max_pdot:.4f} rad/s (~2x Omega!)")
    print(f"  Mean dip angle (must dip to go around!): simulated = {math.degrees(avg_dip):.3f} deg | theory = {math.degrees(dip_theory):.3f} deg")
    print(f"  Peak nutation dip = {math.degrees(max_dip):.3f} deg (~2x mean dip!) | max |dE| = {max_E_err:.2e} J")
    print()


def verify_lopsided_wheel_principal_axes() -> None:
    print("=== 4. Lopsided Wheel on a Shaft & Principal Axes ===")
    # Uniform circular disc: M = 2.0 kg, R = 0.25 m
    # Principal moments about CM:
    #   I_1 (axis normal to disc)   = 1/2 M R^2
    #   I_2 (diameter in disc plane) = 1/4 M R^2  (by Perpendicular-Axis Theorem!)
    M, R = 2.0, 0.25
    I1 = 0.5 * M * R * R
    I2 = 0.25 * M * R * R
    omega_mag = 20.0  # rad/s about fixed shaft (z-axis)

    print(f"  Uniform disc (M={M} kg, R={R} m): Principal moments I_1 = {I1:.5f}, I_2 = {I2:.5f} kg*m^2")
    for tilt_deg in (0, 15, 30, 45, 60, 90):
        alpha = math.radians(tilt_deg)
        # In disc's principal frame: shaft axis omega makes angle alpha with normal e1
        w1 = omega_mag * math.cos(alpha)
        w2 = omega_mag * math.sin(alpha)
        L1 = I1 * w1
        L2 = I2 * w2

        # Angle between L and omega
        dot_wL = w1 * L1 + w2 * L2
        angle_L_w = math.degrees(math.acos(max(-1.0, min(1.0, dot_wL / (norm((w1, w2, 0.0)) * norm((L1, L2, 0.0)))))))
        # Bearing torque magnitude |tau| = |omega x L| = |w1*L2 - w2*L1|
        tau_bearing = abs(w1 * L2 - w2 * L1)
        tau_formula = 0.5 * abs(I1 - I2) * omega_mag**2 * math.sin(2.0 * alpha)
        # Rotational kinetic energy Eq. (20.17): K = 1/2 (I1 w1^2 + I2 w2^2) == 1/2 omega . L
        K_principal = 0.5 * (I1 * w1**2 + I2 * w2**2)
        K_dot = 0.5 * dot_wL
        print(
            f"    Tilt {tilt_deg:2d} deg: angle(L,w) = {angle_L_w:5.2f} deg | "
            f"|tau_bearing| = {tau_bearing:6.3f} N*m (exact {tau_formula:6.3f}) | "
            f"K = {K_principal:6.3f} J (err={abs(K_principal - K_dot):.1e})"
        )


if __name__ == "__main__":
    verify_torque_vector_and_parity()
    verify_swivel_chair()
    simulate_gyroscope_nutation()
    verify_lopsided_wheel_principal_axes()
