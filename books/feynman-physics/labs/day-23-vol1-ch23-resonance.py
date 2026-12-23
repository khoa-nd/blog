#!/usr/bin/env python3
"""
Day 23 Hands-On Lab: Resonance, Complex Phasors, and RLC Impedance
(Volume I, Chapter 23 — Standard Library Only)

Verifies four core mechanisms of driven damped resonance:
  1. Complex phasor algebra vs. RK4 time-domain simulation (+ nonlinearity failure check)
  2. Resonance peak, phase lag (-90 deg at w = w0), FWHM = gamma, and Q = w0 / gamma
  3. Series RLC complex impedance Z(w) = R + i*w*L + 1/(i*w*C) and Q-fold reactive voltage
  4. Universal resonance scale ladder (Krakatoa atmosphere to Mossbauer Q = 10^10)
"""

import cmath
import math


def complex_response(omega: float, omega0: float, gamma: float, mass: float = 1.0) -> complex:
    """Exact complex response R(w) = 1 / [m * (w0^2 - w^2 + i*gamma*w)]."""
    return 1.0 / (mass * ((omega0**2 - omega**2) + 1j * gamma * omega))


def rk4_forced_oscillator(
    omega: float,
    omega0: float,
    gamma: float,
    f0: float = 1.0,
    mass: float = 1.0,
    cycles: int = 45,
    steps_per_cycle: int = 400,
):
    """Integrate x'' + gamma*x' + w0^2*x = (F0/m)*cos(w*t) with RK4; return steady-state (amp, phase_deg)."""
    period = 2.0 * math.pi / omega
    dt = period / steps_per_cycle
    x, v, t = 0.0, 0.0, 0.0

    def accel(time: float, pos: float, vel: float) -> float:
        return (f0 / mass) * math.cos(omega * time) - gamma * vel - (omega0**2) * pos

    total_steps = cycles * steps_per_cycle
    sample_start = (cycles - 2) * steps_per_cycle
    xs, ts = [], []

    for step in range(total_steps):
        if step >= sample_start:
            xs.append(x)
            ts.append(t)
        k1x = v
        k1v = accel(t, x, v)
        k2x = v + 0.5 * dt * k1v
        k2v = accel(t + 0.5 * dt, x + 0.5 * dt * k1x, v + 0.5 * dt * k1v)
        k3x = v + 0.5 * dt * k2v
        k3v = accel(t + 0.5 * dt, x + 0.5 * dt * k2x, v + 0.5 * dt * k2v)
        k4x = v + dt * k3v
        k4v = accel(t + dt, x + dt * k3x, v + dt * k3v)
        x += (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        v += (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
        t += dt

    # Project steady-state x(t) onto cos(wt) and sin(wt) to extract exact amplitude & phase lag
    n = len(xs)
    c_proj = (2.0 / n) * sum(xi * math.cos(omega * ti) for xi, ti in zip(xs, ts))
    s_proj = (2.0 / n) * sum(xi * math.sin(omega * ti) for xi, ti in zip(xs, ts))
    # Since A cos(wt + theta) = (A cos theta) cos(wt) - (A sin theta) sin(wt)
    amp = math.hypot(c_proj, s_proj)
    theta = math.atan2(-s_proj, c_proj)
    if theta > 0.0:
        theta -= 2.0 * math.pi
    return amp, math.degrees(theta)


def demo_part1_phasor_vs_rk4():
    print("=" * 74)
    print("PART 1: Complex Phasor Formula vs. RK4 Time-Domain Integration (Q = 5)")
    print("=" * 74)
    omega0, gamma, f0, mass = 1.0, 0.2, 1.0, 1.0  # Q = w0 / gamma = 5
    print(f"{'w/w0':>6} | {'|R| exact':>10} {'|R| RK4':>10} | {'theta exact':>12} {'theta RK4':>11}")
    print("-" * 74)
    for ratio in (0.4, 0.8, 0.95, 1.0, 1.05, 1.2, 1.6):
        w = ratio * omega0
        R = complex_response(w, omega0, gamma, mass)
        rho_exact = abs(R) * f0
        theta_exact = math.degrees(cmath.phase(R))
        rho_rk4, theta_rk4 = rk4_forced_oscillator(w, omega0, gamma, f0, mass)
        print(
            f"{ratio:6.2f} | {rho_exact:10.5f} {rho_rk4:10.5f} | "
            f"{theta_exact:11.2f}° {theta_rk4:10.2f}°"
        )

    # Nonlinearity trap check: Re((xr + i*xi)^2) != xr^2
    z = complex(math.cos(0.7), math.sin(0.7))
    real_sq = z.real**2
    complex_sq_real_part = (z**2).real
    print(
        f"\nLinearity check at t=0.7: (Re z)^2 = {real_sq:.4f}, "
        f"but Re(z^2) = x_r^2 - x_i^2 = {complex_sq_real_part:.4f} (artificial x_i contaminates!)"
    )


def demo_part2_lorentzian_fwhm():
    print("\n" + "=" * 74)
    print("PART 2: Resonance Curve rho^2(w), FWHM = gamma, and Q = w0 / gamma")
    print("=" * 74)
    for Q in (5.0, 50.0):
        omega0 = 1.0
        gamma = omega0 / Q
        # Scan finely around omega0
        n_pts = 4000
        w_min, w_max = 0.01, 2.0
        ws = [w_min + (w_max - w_min) * k / n_pts for k in range(n_pts + 1)]
        rho2 = [abs(complex_response(w, omega0, gamma)) ** 2 for w in ws]
        peak_idx = max(range(len(rho2)), key=lambda i: rho2[i])
        peak_val = rho2[peak_idx]
        half = 0.5 * peak_val
        above = [w for w, val in zip(ws, rho2) if val >= half]
        fwhm_exact = above[-1] - above[0]
        print(
            f"Q = {Q:4.1f} (gamma = {gamma:.4f}) -> peak at w/w0 = {ws[peak_idx]:.4f}, "
            f"measured FWHM = {fwhm_exact:.4f} (Lorentzian gamma = {gamma:.4f}, "
            f"ratio = {fwhm_exact / gamma:.4f})"
        )

    print("\nASCII Resonance Curve rho^2(w) for Q = 5 (normalized to peak = 1.00):")
    omega0, gamma = 1.0, 0.2
    peak = abs(complex_response(omega0, omega0, gamma)) ** 2
    for step in range(4, 17):
        w = step * 0.1
        val = (abs(complex_response(w, omega0, gamma)) ** 2) / peak
        bar = "█" * int(round(val * 40))
        mark = " <-- resonance (theta = -90°)" if abs(w - 1.0) < 1e-9 else ""
        print(f"  w/w0 = {w:4.1f} | {val:5.3f} | {bar}{mark}")


def demo_part3_rlc_impedance():
    print("\n" + "=" * 74)
    print("PART 3: Series RLC Complex Impedance Z(w) = R + i*w*L + 1/(i*w*C)")
    print("=" * 74)
    L = 10e-3   # 10 mH (analog of mass m)
    C = 1.0e-6  # 1 uF  (1/C is analog of spring k)
    R = 20.0    # 20 ohm (analog of damping c = m*gamma)
    V0 = 10.0   # 10 V drive amplitude
    w0 = 1.0 / math.sqrt(L * C)
    gamma = R / L
    Q = w0 / gamma
    print(f"L = {L*1e3:.1f} mH, C = {C*1e6:.1f} uF, R = {R:.1f} ohm -> w0 = {w0:.0f} rad/s, Q = {Q:.1f}")
    print(f"{'w/w0':>6} | {'|Z| (ohm)':>10} {'|I| (mA)':>10} {'Phase I':>9} | {'|V_L| (V)':>10} {'|V_C| (V)':>10}")
    print("-" * 74)
    for ratio in (0.5, 0.8, 0.95, 1.0, 1.05, 1.2, 2.0):
        w = ratio * w0
        Z_L = 1j * w * L
        Z_C = 1.0 / (1j * w * C)
        Z = R + Z_L + Z_C
        I = V0 / Z
        V_L = abs(I * Z_L)
        V_C = abs(I * Z_C)
        phi_I = math.degrees(cmath.phase(I))
        print(f"{ratio:6.2f} | {abs(Z):10.2f} {abs(I)*1e3:10.1f} {phi_I:8.1f}° | {V_L:10.2f} {V_C:10.2f}")
    print(f"At w = w0: V_L and V_C each reach Q * V0 = {Q * V0:.1f} V, 180° out of phase so they cancel!")


def demo_part4_universal_scales():
    print("\n" + "=" * 74)
    print("PART 4: Universal Resonance Scale Ladder (Atmosphere to Subatomic)")
    print("=" * 74)
    # Krakatoa atmospheric oscillation check
    T_lunar = 12.42  # hours (M2 lunar tide)
    T_model = 10.0 + 20.0 / 60.0  # 10 h 20 min predicted from tidal amplitude + phase
    T_krakatoa = 10.5  # 10.5 h measured after 1883 eruption
    print(
        f"Earth atmosphere: M2 drive T = {T_lunar:.2f} h | Tidal fit T0 = {T_model:.2f} h | "
        f"1883 Krakatoa pulse = {T_krakatoa:.2f} h (diff = {abs(T_model - T_krakatoa)/T_krakatoa*100:.1f}%)"
    )

    # Mossbauer ultra-high-Q nuclear resonance (E0 = 100 keV, width = 1e-5 eV)
    E0_eV = 1.0e5
    gamma_eV = 1.0e-5
    Q_moss = E0_eV / gamma_eV
    c_cm_s = 2.99792458e10
    v_doppler_cm_s = c_cm_s / Q_moss
    print(
        f"Mossbauer gamma-ray: E0 = {E0_eV:.0e} eV, width = {gamma_eV:.0e} eV -> "
        f"Q = {Q_moss:.1e}, FWHM Doppler speed v = c/Q = {v_doppler_cm_s:.2f} cm/s"
    )
    print(
        "Same dimensionless Lorentzian L(u) = 1 / (1 + 4*u^2), where u = (w - w0)/gamma:\n"
        "  u = 0.0 -> L = 1.000 (peak)\n"
        "  u = +/-0.5 -> L = 0.500 (half-max, full width = 1.0 * gamma)\n"
        "  u = +/-2.0 -> L = 0.059 (far wings)"
    )


if __name__ == "__main__":
    demo_part1_phasor_vs_rk4()
    demo_part2_lorentzian_fwhm()
    demo_part3_rlc_impedance()
    demo_part4_universal_scales()
