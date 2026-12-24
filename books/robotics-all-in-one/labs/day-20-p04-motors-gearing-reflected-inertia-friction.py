#!/usr/bin/env python3
"""
Day 20 Lab — Actuators, DC Motors, Gearing, Reflected Inertia & Friction
Synthesizes Modern Robotics §8.9 (Lynch & Park) & RVC §9.2 (Peter Corke).
Zero external dependencies (pure Python stdlib) so it runs anywhere out of the box.

Run:
    python3 day-20-p04-motors-gearing-reflected-inertia-friction.py
"""
import math


# ---------------------------------------------------------------------------
# 1. DC MOTOR ELECTROMECHANICS & GEARING (MR §8.9.1)
# ---------------------------------------------------------------------------
class DCMotor:
    """First-principles DC motor model from IV = tau*w + I^2*R + L*I*dI/dt."""

    def __init__(self, V_max: float, R: float, k_t: float, tau_cont: float, I_rotor: float):
        self.V_max = V_max          # [V] max amplifier voltage
        self.R = R                  # [Ohm] winding resistance
        self.k_t = k_t              # [N·m/A] == [V·s/rad] in SI units
        self.tau_cont = tau_cont    # [N·m] continuous thermal torque limit
        self.I_rotor = I_rotor      # [kg·m^2] rotor inertia about spin axis

    @property
    def w_no_load(self) -> float:
        return self.V_max / self.k_t

    @property
    def tau_stall(self) -> float:
        return self.k_t * self.V_max / self.R

    def steady_state_speed(self, V: float, tau_m: float) -> float:
        """Steady-state (dI/dt = 0) angular speed w_m = V/k_t - (R/k_t^2)*tau_m."""
        return (V / self.k_t) - (self.R / (self.k_t ** 2)) * tau_m

    def power_balance(self, V: float, tau_m: float):
        """Return (P_elec, P_mech, P_heat) to verify P_elec == P_mech + P_heat."""
        I = tau_m / self.k_t
        w_m = self.steady_state_speed(V, tau_m)
        P_elec = I * V
        P_mech = tau_m * w_m
        P_heat = (I ** 2) * self.R
        return P_elec, P_mech, P_heat

    def geared_envelope(self, G: float, eta: float = 1.0):
        """Map motor speed-torque curve across a G:1 gearhead of efficiency eta."""
        w_out = self.w_no_load / G
        tau_stall_out = eta * G * self.tau_stall
        tau_cont_out = eta * G * self.tau_cont
        # Peak mechanical power occurs at half no-load speed & half stall torque
        P_max_out = 0.25 * w_out * tau_stall_out
        I_reflected = (G ** 2) * self.I_rotor
        return {
            "w_no_load_out": w_out,
            "tau_stall_out": tau_stall_out,
            "tau_cont_out": tau_cont_out,
            "P_max_out": P_max_out,
            "I_reflected": I_reflected,
        }


# ---------------------------------------------------------------------------
# 2. GEARED 2R ARM MASS MATRIX FROM FIRST-PRINCIPLES KINETIC ENERGY (MR §8.9.2)
# ---------------------------------------------------------------------------
def mass_matrix_2r_geared(
    theta2: float,
    G: float,
    L1: float = 1.0,
    L2: float = 1.0,
    m1: float = 1.0,
    m2: float = 1.0,
    m_motor: float = 1.0,
    I_stator: float = 0.005,
    I_rotor: float = 0.00125,
):
    """
    Exact mass matrix M(theta) for the MR §8.9.2 2R arm with geared motors at joints 1 & 2.

    Kinetic energy components:
      - Link 1 point mass m1 at L1:               1/2 * m1 * L1^2 * th1_dot^2
      - Motor 2 housing (mass m_motor at L1):     1/2 * m_motor * L1^2 * th1_dot^2
      - Motor 2 stator rotation (at th1_dot):     1/2 * I_stator * th1_dot^2
      - Link 2 point mass m2 at tip:              1/2 * m2 * (L1^2*th1_d^2 + L2^2*(th1_d+th2_d)^2 + 2*L1*L2*c2*th1_d*(th1_d+th2_d))
      - Rotor 1 spin (at G * th1_dot):            1/2 * I_rotor * (G * th1_dot)^2
      - Rotor 2 spin (at th1_dot + G * th2_dot):  1/2 * I_rotor * (th1_dot + G * th2_dot)^2
    """
    c2 = math.cos(theta2)
    m11 = (
        (m1 + m_motor + m2) * (L1 ** 2)
        + m2 * (L2 ** 2)
        + 2.0 * m2 * L1 * L2 * c2
        + I_stator
        + (G ** 2) * I_rotor
        + I_rotor
    )
    m12 = m2 * (L2 ** 2) + m2 * L1 * L2 * c2 + G * I_rotor
    m22 = m2 * (L2 ** 2) + (G ** 2) * I_rotor
    coupling = abs(m12) / math.sqrt(m11 * m22)
    return [[m11, m12], [m12, m22]], coupling


# ---------------------------------------------------------------------------
# 3. NONLINEAR JOINT FRICTION MODELS (MR Fig. 8.13 & RVC §9.2.1)
# ---------------------------------------------------------------------------
def friction_torque(
    q_dot: float,
    b_viscous: float,
    fc_pos: float,
    fc_neg: float | None = None,
    fs_static: float | None = None,
    v_stribeck: float = 0.25,
) -> float:
    """
    Unified velocity-dependent joint friction model:
      - Viscous:              fc_pos = fc_neg = 0
      - Symmetric Coulomb:    fc_neg = -fc_pos
      - Asymmetric (RVC):     fc_pos > 0, fc_neg < 0 (e.g., Puma 560 Link 2)
      - Stribeck (MR 8.13f):  fs_static > fc_pos decays exponentially with v_stribeck
    """
    if fc_neg is None:
        fc_neg = -fc_pos
    if abs(q_dot) < 1e-9:
        return 0.0
    if q_dot > 0.0:
        fc = fc_pos
        if fs_static is not None and fs_static > fc:
            fc = fc + (fs_static - fc) * math.exp(-((q_dot / v_stribeck) ** 2))
        return fc + b_viscous * q_dot
    else:
        fc_abs = abs(fc_neg)
        if fs_static is not None and fs_static > fc_abs:
            fc_abs = fc_abs + (fs_static - fc_abs) * math.exp(-((q_dot / v_stribeck) ** 2))
        return -fc_abs + b_viscous * q_dot


def simulate_geared_joint_backdrive(
    G: float,
    I_link: float,
    I_rotor: float,
    b_motor: float,
    tau_ext_hand: float,
    dt: float = 0.002,
    steps: int = 500,
):
    """
    Simulate an unpowered joint pushed manually by an external torque tau_ext_hand.
    Effective link-side inertia = I_link + G^2 * I_rotor;
    Effective link-side viscous damping = G^2 * b_motor.
    """
    I_eff = I_link + (G ** 2) * I_rotor
    b_eff = (G ** 2) * b_motor
    q, qd = 0.0, 0.0

    def deriv(vel):
        return (tau_ext_hand - b_eff * vel) / I_eff

    for _ in range(steps):
        k1 = deriv(qd)
        k2 = deriv(qd + 0.5 * dt * k1)
        k3 = deriv(qd + 0.5 * dt * k2)
        k4 = deriv(qd + dt * k3)
        q += dt * (qd + (dt / 6.0) * (k1 + k2 + k3))
        qd += (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
    return q, qd, I_eff, b_eff


def main():
    print("=" * 72)
    print("DAY 20 LAB: DC MOTORS, GEARING, REFLECTED INERTIA (G^2) & FRICTION")
    print("=" * 72)

    # --- Experiment 1: DC Motor Power Balance & Gearing ---
    motor = DCMotor(V_max=24.0, R=0.64, k_t=0.04, tau_cont=0.60, I_rotor=0.00125)
    print("\n[1] DC Motor Electromechanical Power Balance (MR Eq. 8.102)")
    print(f"    w_no_load = {motor.w_no_load:.1f} rad/s | tau_stall = {motor.tau_stall:.2f} N·m")
    for frac in (0.0, 0.25, 0.50, 0.75, 1.0):
        tau_m = frac * motor.tau_stall
        P_e, P_m, P_h = motor.power_balance(motor.V_max, tau_m)
        assert abs(P_e - (P_m + P_h)) < 1e-10, "Power balance violated!"
        print(f"    tau={tau_m:4.2f} N·m -> P_elec={P_e:6.1f} W = P_mech({P_m:5.1f} W) + P_heat({P_h:5.1f} W)")

    print("\n    Geared Envelope (eta = 0.90):")
    for G in (1, 10, 100):
        env = motor.geared_envelope(G=G, eta=0.90 if G > 1 else 1.0)
        print(
            f"    G={G:3d}:1 | w_out={env['w_no_load_out']:6.1f} rad/s | "
            f"tau_stall={env['tau_stall_out']:6.1f} N·m | I_ref={env['I_reflected']:7.4f} kg·m^2"
        )

    # --- Experiment 2: Exact Verification of MR §8.9.2 2R Mass Matrix ---
    print("\n[2] MR §8.9.2 Geared 2R Arm Mass Matrix & Diagonal Dominance (theta2 = 0)")
    for G, expected in [
        (10, (4.13125 + 2.0, 1.0125 + 1.0, 1.125)),
        (100, (16.50625 + 2.0, 1.125 + 1.0, 13.5)),
    ]:
        M, coupling = mass_matrix_2r_geared(theta2=0.0, G=G)
        assert abs(M[0][0] - expected[0]) < 1e-6
        assert abs(M[0][1] - expected[1]) < 1e-6
        assert abs(M[1][1] - expected[2]) < 1e-6
        print(
            f"    G={G:3d}: M(0)=[[{M[0][0]:6.3f}, {M[0][1]:5.3f}], "
            f"[{M[1][0]:5.3f}, {M[1][1]:6.3f}]] | coupling={coupling:.3f}"
        )

    # --- Experiment 3: RVC §9.2 Puma 560 Link 2 Real Hardware Audit ---
    print("\n[3] RVC §9.2 Puma 560 Link 2 Hardware Parameters")
    G_p = 107.815
    Jm_p = 0.000200      # kg·m^2 (motor side)
    Bm_p = 0.000817      # N·m·s/rad (motor side)
    Tc_pos, Tc_neg = 0.126, -0.071  # N·m (motor side, asymmetric!)
    I_ref_p = (G_p ** 2) * Jm_p
    M22_link_min, M22_link_max = 1.40, 2.90  # representative link-side inertia range [kg·m^2]
    J_tot_min = Jm_p + M22_link_min / (G_p ** 2)
    J_tot_max = Jm_p + M22_link_max / (G_p ** 2)
    # Link-side friction at +1 rad/s and -1 rad/s
    tau_f_pos_link = G_p * friction_torque(+1.0 * G_p, Bm_p, Tc_pos, Tc_neg)
    tau_f_neg_link = G_p * friction_torque(-1.0 * G_p, Bm_p, Tc_pos, Tc_neg)
    print(f"    G = {G_p} | Link-side reflected rotor inertia G^2*Jm = {I_ref_p:.3f} kg·m^2")
    print(f"    Motor-side total inertia variation: [{J_tot_min*1e6:.1f}, {J_tot_max*1e6:.1f}] x 10^-6 kg·m^2")
    print(f"    Asymmetric link-side friction @ ±1 rad/s: +{tau_f_pos_link:.2f} N·m vs {tau_f_neg_link:.2f} N·m")
    assert tau_f_pos_link > abs(tau_f_neg_link), "Puma Link 2 positive Coulomb friction should exceed negative!"

    # --- Experiment 4: Backdrivability Test (Manual Push of 5 N·m for 1.0 s) ---
    print("\n[4] Backdrivability Test: 5 N·m Hand Push on Unpowered Joint for 1.0 s")
    results = []
    for G in (1, 10, 100):
        q_end, qd_end, I_eff, b_eff = simulate_geared_joint_backdrive(
            G=G, I_link=0.25, I_rotor=0.0005, b_motor=0.0005, tau_ext_hand=5.0
        )
        results.append(q_end)
        print(
            f"    G={G:3d}:1 | I_eff={I_eff:6.3f} kg·m^2 | b_eff={b_eff:6.3f} N·m·s/rad "
            f"| displaced = {math.degrees(q_end):7.2f} deg (final w={qd_end:.2f} rad/s)"
        )
    assert results[0] > results[1] > results[2], "Higher G must dramatically reduce backdrivability!"

    print("\nAll first-principles actuator, gearing, reflected inertia & friction checks PASSED!")


if __name__ == "__main__":
    main()
