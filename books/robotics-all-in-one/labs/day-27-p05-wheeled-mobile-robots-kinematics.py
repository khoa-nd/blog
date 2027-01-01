"""
Day 27 Lab: Wheeled Mobile Robots — Omni, Mecanum, Diff-Drive & Bicycle Models
Synthesizing Modern Robotics (Ch. 13.1–13.3.1) & Robotics, Vision and Control (Ch. 4.1–4.2).

Zero external dependencies (pure Python standard library).
Run:
    python3 day-27-p05-wheeled-mobile-robots-kinematics.py
"""
import math


def mat_vec(M: list[list[float]], v: list[float]) -> list[float]:
    return [sum(row[j] * v[j] for j in range(len(v))) for row in M]


# =============================================================================
# 1. OMNIDIRECTIONAL KINEMATICS: u = H(0) V_b (MR §13.2.1, Eq. 13.6–13.10)
# =============================================================================
def wheel_row_h0(r: float, beta: float, x_i: float, y_i: float, gamma: float) -> list[float]:
    """Single row h_i(0) mapping body twist V_b = [omega_bz, v_bx, v_by] to wheel speed u_i."""
    c = math.cos(gamma)
    s_bg = math.sin(beta + gamma)
    c_bg = math.cos(beta + gamma)
    scale = 1.0 / (r * c)
    return [scale * (x_i * s_bg - y_i * c_bg), scale * c_bg, scale * s_bg]


def omni3_H0(r: float, d: float) -> list[list[float]]:
    """3-omniwheel chassis matrix H(0) (MR Eq. 13.9)."""
    s3 = math.sqrt(3.0) / 2.0
    return [
        [-d / r,  1.0 / r,  0.0],
        [-d / r, -0.5 / r, -s3 / r],
        [-d / r, -0.5 / r,  s3 / r],
    ]


def mecanum4_H0(r: float, ell: float, w: float) -> list[list[float]]:
    """4-mecanum chassis matrix H(0) (MR Eq. 13.10, KUKA youBot geometry)."""
    c = ell + w
    return [
        [-c / r, 1.0 / r, -1.0 / r],
        [ c / r, 1.0 / r,  1.0 / r],
        [ c / r, 1.0 / r, -1.0 / r],
        [-c / r, 1.0 / r,  1.0 / r],
    ]


def mecanum4_pseudoinverse(u: list[float], r: float, ell: float, w: float) -> list[float]:
    """Analytical least-squares inverse V_b = H(0)^+ u for symmetric 4-mecanum chassis."""
    c = ell + w
    u1, u2, u3, u4 = u
    omega_bz = (r / (4.0 * c)) * (-u1 + u2 + u3 - u4)
    v_bx = (r / 4.0) * (u1 + u2 + u3 + u4)
    v_by = (r / 4.0) * (-u1 + u2 - u3 + u4)
    return [omega_bz, v_bx, v_by]


# =============================================================================
# 2. NONHOLONOMIC MODELS: DIFF-DRIVE & BICYCLE / ACKERMANN (MR §13.3.1, RVC §4.2)
# =============================================================================
def diff_drive_inverse(v: float, omega: float, r: float, d: float) -> tuple[float, float]:
    """Map canonical (v, omega) to left/right wheel angular speeds (u_L, u_R)."""
    return (v - omega * d) / r, (v + omega * d) / r


def diff_drive_forward(u_L: float, u_R: float, r: float, d: float) -> tuple[float, float]:
    """Map wheel speeds (u_L, u_R) to canonical (v, omega)."""
    v = 0.5 * r * (u_R + u_L)
    omega = (r / (2.0 * d)) * (u_R - u_L)
    return v, omega


def ackermann_angles(psi: float, L: float, track_W: float) -> tuple[float, float]:
    """Compute inner and outer front wheel steering angles sharing one ICR."""
    if abs(psi) < 1e-9:
        return 0.0, 0.0
    sign = 1.0 if psi > 0 else -1.0
    R_center = L / math.tan(abs(psi))
    psi_in = sign * math.atan2(L, R_center - 0.5 * track_W)
    psi_out = sign * math.atan2(L, R_center + 0.5 * track_W)
    return psi_in, psi_out


def reference_point_inverse(phi: float, x_r: float, y_r: float, v_px: float, v_py: float) -> tuple[float, float]:
    """MR Eq. 13.21: map desired world velocity of off-axle point P(x_r, y_r) to (v, omega)."""
    if abs(x_r) < 1e-9:
        raise ValueError("Singularity: x_r = 0 lies on the non-steerable wheel axle.")
    c, s = math.cos(phi), math.sin(phi)
    v = ((x_r * c - y_r * s) * v_px + (x_r * s + y_r * c) * v_py) / x_r
    omega = (-s * v_px + c * v_py) / x_r
    return v, omega


# =============================================================================
# 3. RVC §4.2.4 POLAR POSE CONTROLLER FOR BICYCLE MODEL (sl_drivepose)
# =============================================================================
def wrap_pi(angle: float) -> float:
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def simulate_polar_pose_control(
    q0: tuple[float, float, float],
    q_goal: tuple[float, float, float],
    L: float = 1.0,
    k_rho: float = 3.0,
    k_alpha: float = 8.0,
    k_beta: float = -1.5,
    dt: float = 0.01,
    steps: int = 1200,
) -> tuple[list[tuple[float, float, float]], float]:
    """
    Simulate bicycle robot driving from q0=(x,y,phi) to q_goal=(x*,y*,phi*)
    using RVC §4.2.4 polar coordinates (rho, alpha, beta).
    Stability condition: k_rho > 0, k_beta < 0, k_alpha - k_rho > 0.
    """
    assert k_rho > 0 and k_beta < 0 and (k_alpha - k_rho) > 0, "Unstable polar gains!"
    x, y, phi = q0
    xg, yg, phig = q_goal
    traj = [(x, y, phi)]
    max_pfaffian_err = 0.0

    dx0, dy0 = xg - x, yg - y
    alpha0 = wrap_pi(math.atan2(dy0, dx0) - phi)
    direction = 1.0 if -math.pi / 2.0 < alpha0 <= math.pi / 2.0 else -1.0

    for _ in range(steps):
        dx = xg - x
        dy = yg - y
        rho = math.hypot(dx, dy)
        if rho < 1e-3 and abs(wrap_pi(phig - phi)) < 1e-3:
            break

        if direction > 0:
            alpha = wrap_pi(math.atan2(dy, dx) - phi)
            beta = wrap_pi(phig - phi - alpha)
        else:
            alpha = wrap_pi(math.atan2(-dy, -dx) - phi)
            beta = wrap_pi(phig - phi - alpha)

        v = direction * min(k_rho * rho, 2.0)
        omega = k_alpha * alpha + k_beta * beta
        phi_dot = omega

        x_dot = v * math.cos(phi)
        y_dot = v * math.sin(phi)
        max_pfaffian_err = max(max_pfaffian_err, abs(x_dot * math.sin(phi) - y_dot * math.cos(phi)))

        x += x_dot * dt
        y += y_dot * dt
        phi = wrap_pi(phi + phi_dot * dt)
        traj.append((x, y, phi))

    return traj, max_pfaffian_err


def main() -> None:
    print("=== 1. Omnidirectional Mecanum & 3-Omni Kinematics (MR §13.2) ===")
    r, ell, w = 0.05, 0.235, 0.15  # KUKA youBot-like dimensions
    H_mec = mecanum4_H0(r, ell, w)
    for label, Vb in [
        ("Forward +x  (0, 0.5, 0) ", [0.0, 0.5, 0.0]),
        ("Strafe  +y  (0, 0, 0.5) ", [0.0, 0.0, 0.5]),
        ("Spin CCW    (1.0, 0, 0) ", [1.0, 0.0, 0.0]),
    ]:
        u = mat_vec(H_mec, Vb)
        Vb_rec = mecanum4_pseudoinverse(u, r, ell, w)
        assert all(abs(a - b) < 1e-12 for a, b in zip(Vb, Vb_rec))
        print(f"  {label} -> u = {[round(x, 2) for x in u]} rad/s")

    # Verify general row formula matches Eq. 13.10 for Wheel 1 (x=+l, y=+w, beta=0, gamma=-pi/4)
    row1 = wheel_row_h0(r, 0.0, ell, w, -math.pi / 4.0)
    assert all(abs(a - b) < 1e-12 for a, b in zip(row1, H_mec[0]))
    H_omni = omni3_H0(r=0.05, d=0.20)
    # Determinant of 3x3 H_omni != 0 proves rank 3
    det_omni = (
        H_omni[0][0] * (H_omni[1][1] * H_omni[2][2] - H_omni[1][2] * H_omni[2][1])
        - H_omni[0][1] * (H_omni[1][0] * H_omni[2][2] - H_omni[1][2] * H_omni[2][0])
        + H_omni[0][2] * (H_omni[1][0] * H_omni[2][1] - H_omni[1][1] * H_omni[2][0])
    )
    assert abs(det_omni) > 1e-6
    print(f"  3-Omni det(H(0)) = {det_omni:.2f} != 0 -> full rank 3!")

    print("\n=== 2. Differential-Drive & Ackermann Steering Geometry ===")
    u_L, u_R = diff_drive_inverse(v=0.6, omega=0.8, r=0.05, d=0.20)
    v_chk, w_chk = diff_drive_forward(u_L, u_R, r=0.05, d=0.20)
    assert abs(v_chk - 0.6) < 1e-12 and abs(w_chk - 0.8) < 1e-12
    print(f"  Diff-drive (v=0.6, w=0.8) -> u_L={u_L:.2f}, u_R={u_R:.2f} rad/s")

    psi_deg = 25.0
    psi = math.radians(psi_deg)
    L, W = 2.6, 1.5
    R1 = L / math.tan(psi)
    psi_in, psi_out = ackermann_angles(psi, L, W)
    cot_diff = (1.0 / math.tan(psi_out)) - (1.0 / math.tan(psi_in))
    assert abs(cot_diff - W / L) < 1e-12
    print(
        f"  Ackermann (L={L}m, W={W}m, psi={psi_deg} deg): R1={R1:.2f}m, "
        f"psi_in={math.degrees(psi_in):.2f} deg, psi_out={math.degrees(psi_out):.2f} deg"
    )

    print("\n=== 3. Off-Axle Sensor Point P(x_r, y_r) Inversion (MR Eq. 13.21) ===")
    v_p, w_p = reference_point_inverse(phi=0.4, x_r=0.30, y_r=0.0, v_px=0.5, v_py=0.2)
    print(f"  Desired v_P=(0.5, 0.2) at phi=0.4 rad -> canonical (v={v_p:.3f} m/s, w={w_p:.3f} rad/s)")

    print("\n=== 4. RVC §4.2.4 Polar Pose Control (Bicycle Model) ===")
    traj, pfaff_err = simulate_polar_pose_control(
        q0=(8.0, 5.0, math.pi / 2.0),
        q_goal=(5.0, 5.0, math.pi / 2.0),
    )
    xf, yf, phif = traj[-1]
    pos_err = math.hypot(xf - 5.0, yf - 5.0)
    ang_err = abs(wrap_pi(phif - math.pi / 2.0))
    print(f"  Start (8.0, 5.0, 90 deg) -> End ({xf:.3f}, {yf:.3f}, {math.degrees(phif):.2f} deg)")
    print(f"  Final pos_err = {pos_err:.4f} m, ang_err = {math.degrees(ang_err):.3f} deg")
    print(f"  Max Pfaffian no-lateral-slip residual |x_dot sin(phi) - y_dot cos(phi)| = {pfaff_err:.2e}")
    assert pos_err < 0.05 and ang_err < 0.05 and pfaff_err < 1e-12
    print("\nAll Day 27 kinematic & control checks PASSED!")


if __name__ == "__main__":
    main()
