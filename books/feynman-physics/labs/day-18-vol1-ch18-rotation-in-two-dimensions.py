#!/usr/bin/env python3
"""Day 18 Simulation Lab: Rotation in Two Dimensions (Vol. I, Ch. 18).

Standard-library verification of:
  1. Center-of-mass parabola for a tumbling asymmetric two-mass baton + recoil of a rocket.
  2. Three equivalent torque formulas (x*Fy - y*Fx, r*F_t, F*lever_arm) and axis-invariance
     of zero net torque when net force is zero (static equilibrium theorem).
  3. Conservation of angular momentum L = m(x*vy - y*vx) and Kepler's equal-areas law
     (dA/dt = L / 2m) via symplectic leapfrog integration of an eccentric 1/r^2 orbit.
  4. Moment of inertia I = sum(m_i * r_i^2): falling-weight rotor acceleration (Fig. 18-4)
     and turntable spin-up (I1 * omega1 = I2 * omega2) with internal radial work.
"""
import math


def torque_2d(pos: tuple[float, float], force: tuple[float, float]) -> float:
    """Compute scalar 2D torque tau = x*Fy - y*Fx about the origin."""
    x, y = pos
    fx, fy = force
    return x * fy - y * fx


def angular_momentum_2d(mass: float, pos: tuple[float, float], vel: tuple[float, float]) -> float:
    """Compute scalar 2D angular momentum L = m*(x*vy - y*vx) about the origin."""
    x, y = pos
    vx, vy = vel
    return mass * (x * vy - y * vx)


def main() -> None:
    print("=" * 76)
    print("DAY 18 SIMULATION LAB — ROTATION IN TWO DIMENSIONS (VOL. I, CH. 18)")
    print("=" * 76)

    # 1. Center of Mass: tumbling asymmetric baton + isolated rocket recoil
    print("\n[1] Center-of-Mass Parabola (Tumbling Baton) & Isolated Rocket")
    m1, m2 = 3.0, 1.0  # kg (asymmetric baton, total length L = 1.2 m)
    M = m1 + m2
    L_rod = 1.2
    # Distances from CM: m1*d1 = m2*d2 => d1 = 0.3 m, d2 = 0.9 m
    d1 = L_rod * (m2 / M)
    d2 = L_rod * (m1 / M)
    g = 9.8
    vx0, vy0 = 4.0, 7.0
    omega0 = 8.0  # rad/s spin rate

    max_cm_err = 0.0
    for step in range(11):
        t = step * 0.14
        # Analytic CM trajectory
        rx_true = vx0 * t
        ry_true = vy0 * t - 0.5 * g * t * t
        theta = omega0 * t
        # Positions of mass 1 and mass 2 spinning wildly around CM
        x1, y1 = rx_true - d1 * math.cos(theta), ry_true - d1 * math.sin(theta)
        x2, y2 = rx_true + d2 * math.cos(theta), ry_true + d2 * math.sin(theta)
        # Reconstruct CM from individual masses
        rx = (m1 * x1 + m2 * x2) / M
        ry = (m1 * y1 + m2 * y2) / M
        err = math.hypot(rx - rx_true, ry - ry_true)
        max_cm_err = max(max_cm_err, err)
        if step in (0, 5, 10):
            print(
                f"  t={t:4.2f}s | m1=({x1:+5.2f},{y1:+5.2f})  m2=({x2:+5.2f},{y2:+5.2f})"
                f"  -> CM=({rx:+5.2f},{ry:+5.2f})"
            )
    assert max_cm_err < 1e-12, f"CM parabola mismatch: {max_cm_err}"
    print(f"  Max CM parabola deviation across tumbling flight: {max_cm_err:.2e} m  [OK]")

    # Isolated rocket: eject 20% mass at exhaust speed v_ex = -500 m/s
    m_ship, m_gas = 800.0, 200.0
    v_gas = -500.0
    v_ship = -(m_gas * v_gas) / m_ship
    cm_vel = (m_ship * v_ship + m_gas * v_gas) / (m_ship + m_gas)
    assert abs(cm_vel) < 1e-12
    print(f"  Rocket recoil: gas={v_gas:+.1f} m/s, ship={v_ship:+.1f} m/s -> total CM vel={cm_vel:.2e} m/s  [OK]")

    # 2. Three Equivalent Torque Formulas & Static Equilibrium Axis-Invariance
    print("\n[2] Three Equivalent Torque Forms & Equilibrium Axis-Invariance")
    pos = (3.0, 4.0)  # r = 5.0 m
    force = (-2.0, 6.0)  # N
    r = math.hypot(*pos)
    f_mag = math.hypot(*force)
    # Form A: algebraic x*Fy - y*Fx
    tau_alg = torque_2d(pos, force)
    # Form B: r * F_tangential (t_hat = (-y/r, x/r))
    f_tan = (-pos[1] / r) * force[0] + (pos[0] / r) * force[1]
    tau_tan = r * f_tan
    # Form C: F * signed lever arm (distance from origin to line of action of F)
    lever_arm = (pos[0] * force[1] - pos[1] * force[0]) / f_mag
    tau_lever = f_mag * lever_arm
    assert abs(tau_alg - tau_tan) < 1e-12 and abs(tau_alg - tau_lever) < 1e-12
    print(f"  pos={pos}, F={force}:")
    print(f"    x*Fy - y*Fx = {tau_alg:+.4f} N*m | r*F_t = {tau_tan:+.4f} N*m | F*d_perp = {tau_lever:+.4f} N*m  [OK]")

    # Equilibrium check: 3 forces with sum(F)=0 and sum(tau_O)=0
    eq_forces = [
        ((0.0, 0.0), (0.0, 12.0)),    # left support
        ((6.0, 0.0), (0.0, 8.0)),     # right support
        ((2.4, 1.5), (0.0, -20.0)),   # off-center load (2.4 * 20 = 6.0 * 8 = 48)
    ]
    fx_sum = sum(f[0] for _, f in eq_forces)
    fy_sum = sum(f[1] for _, f in eq_forces)
    assert abs(fx_sum) < 1e-12 and abs(fy_sum) < 1e-12
    for pivot in [(0.0, 0.0), (2.4, 0.0), (-5.0, 11.0), (100.0, -42.0)]:
        tau_p = sum(torque_2d((p[0] - pivot[0], p[1] - pivot[1]), f) for p, f in eq_forces)
        assert abs(tau_p) < 1e-10
    print("  Equilibrium theorem verified: sum(F)=0 & sum(tau_O)=0 => sum(tau)=0 about ANY axis!  [OK]")

    # 3. Kepler's Equal Areas via Symplectic Leapfrog Integration (e = 0.6)
    print("\n[3] Central Force, Angular Momentum L & Kepler's Equal Areas (e = 0.6)")
    GM = 1.0
    m_p = 1.0
    e = 0.6
    r_peri = 1.0 - e  # 0.4 AU
    v_peri = math.sqrt(GM * (1.0 + e) / r_peri)  # 2.0 AU/time
    x, y = r_peri, 0.0
    vx, vy = 0.0, v_peri
    L0 = angular_momentum_2d(m_p, (x, y), (vx, vy))
    dt = 0.0005

    # Half-step velocity kickoff for leapfrog
    r0 = math.hypot(x, y)
    vx -= 0.5 * dt * GM * x / (r0 ** 3)
    vy -= 0.5 * dt * GM * y / (r0 ** 3)

    area_peri = 0.0
    area_aph = 0.0
    max_L_drift = 0.0
    window = 400  # dt * 400 = 0.20 time units
    total_steps = 12566  # ~1 full orbit (T = 2*pi for a=1, GM=1)

    for step in range(total_steps):
        x_old, y_old = x, y
        x += vx * dt
        y += vy * dt
        r_now = math.hypot(x, y)
        ax = -GM * x / (r_now ** 3)
        ay = -GM * y / (r_now ** 3)
        # Synchronized velocity for L check before completing full kick
        vx_sync = vx + 0.5 * dt * ax
        vy_sync = vy + 0.5 * dt * ay
        L_now = angular_momentum_2d(m_p, (x, y), (vx_sync, vy_sync))
        max_L_drift = max(max_L_drift, abs(L_now - L0))
        # Swept triangle area = 0.5 * |x_old * y - y_old * x|
        dA = 0.5 * abs(x_old * y - y_old * x)
        if step < window:
            area_peri += dA
        if 6100 <= step < 6100 + window:
            area_aph += dA
        vx += ax * dt
        vy += ay * dt

    expected_area = (L0 / (2.0 * m_p)) * (window * dt)
    print(f"  L0 = {L0:.6f}, max |L(t) - L0| over full orbit = {max_L_drift:.2e}")
    print(f"  Area swept in dt=0.20 near perihelion: {area_peri:.6f}")
    print(f"  Area swept in dt=0.20 near aphelion:   {area_aph:.6f}  (theory L*dt/2m = {expected_area:.6f})")
    assert max_L_drift < 1e-10
    assert abs(area_peri - expected_area) < 1e-4 and abs(area_aph - expected_area) < 1e-4
    print("  Kepler's Second Law (dA/dt = L / 2m) verified to 4+ decimal places!  [OK]")

    # 4. Falling-Weight Rotor (Fig. 18-4) & Turntable Spin-Up (I1*w1 = I2*w2)
    print("\n[4] Moment of Inertia I = sum(m*r^2): Fig. 18-4 Rotor & Turntable Spin-Up")
    M_hang = 0.50   # kg hanging weight
    m_slide = 0.80  # kg each of two sliding masses on crossbar
    I_axle = 0.005  # kg*m^2 bare rod/axle
    a_pulley = 0.04 # m axle string radius

    print(f"  Hanging mass M={M_hang} kg, axle radius a={a_pulley} m, 2 sliding masses m={m_slide} kg each:")
    for r_pos in (0.10, 0.25, 0.45):
        I_tot = I_axle + 2.0 * m_slide * (r_pos ** 2)
        # Equations: M*g - T = M*a_drop, T*a = I*alpha, a_drop = a*alpha
        # => a_drop = M*g / (M + I / a^2)
        a_drop = (M_hang * g) / (M_hang + I_tot / (a_pulley ** 2))
        alpha = a_drop / a_pulley
        t_1m = math.sqrt(2.0 * 1.0 / a_drop)
        print(
            f"    r={r_pos:4.2f} m -> I={I_tot:6.4f} kg*m^2 | a_drop={a_drop:6.3f} m/s^2"
            f" | alpha={alpha:6.2f} rad/s^2 | 1m drop={t_1m:4.2f} s"
        )

    # Turntable spin-up: person + 2x 2.0 kg weights pulled from 0.70 m to 0.20 m
    I_body = 0.90  # kg*m^2 torso + turntable
    m_hand = 2.0   # kg in each hand
    r_out, r_in = 0.70, 0.20
    omega_1 = 2.0  # rad/s
    I_1 = I_body + 2.0 * m_hand * (r_out ** 2)
    I_2 = I_body + 2.0 * m_hand * (r_in ** 2)
    L_const = I_1 * omega_1
    omega_2 = L_const / I_2
    ke_1 = 0.5 * I_1 * (omega_1 ** 2)
    ke_2 = 0.5 * I_2 * (omega_2 ** 2)
    assert abs(I_1 * omega_1 - I_2 * omega_2) < 1e-12
    print("\n  Frictionless Turntable Spin-Up (zero external torque):")
    print(f"    Arms out (r={r_out}m): I1={I_1:.3f} kg*m^2, w1={omega_1:.2f} rad/s, L={L_const:.3f}, KE1={ke_1:.2f} J")
    print(f"    Arms in  (r={r_in}m): I2={I_2:.3f} kg*m^2, w2={omega_2:.2f} rad/s, L={I_2*omega_2:.3f}, KE2={ke_2:.2f} J")
    print(f"    Speedup factor = {omega_2/omega_1:.2f}x | Extra KE = +{ke_2-ke_1:.2f} J (from your muscles pulling inward!)")
    print("=" * 76)


if __name__ == "__main__":
    main()
