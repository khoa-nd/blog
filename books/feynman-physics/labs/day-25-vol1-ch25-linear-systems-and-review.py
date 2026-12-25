#!/usr/bin/env python3
"""Day 25 Lab — Linear Systems and Review: Superposition, Green's Functions & Analog Circuits.

Standard-library numerical companion to Vol. I, Chapter 25 ("Linear Systems and Review"):
  1. Superposition & AM radio tuning (780 kHz vs. 550 kHz): verifying L(x_a + x_b) = F_a + F_b
     and computing high-Q station selectivity across capacitor dial settings
  2. Green's function impulse convolution vs. direct RK4 for a square-pulse hammer force
  3. Linear viscous friction (constant geometric cycle ratio a^n) vs. nonlinear dry sliding
     friction (linear drop, superposition breakdown) and large-angle pendulum nonlinearity
  4. Mechanical-electrical analog computer (car suspension over a bumpy road) plus
     series/parallel complex impedance reduction and Kirchhoff's laws verification
"""
import cmath
import math


def rk4_forced(force_fn, x0: float, v0: float, m: float, gamma: float, w0: float, dt: float, n_steps: int):
    """Integrate m*(x'' + gamma*x' + w0^2*x) = force_fn(t) via 4th-order Runge-Kutta."""
    def deriv(t: float, x: float, v: float):
        return v, (force_fn(t) / m) - gamma * v - (w0 ** 2) * x

    x, v = x0, v0
    out = [(0.0, x, v)]
    for i in range(n_steps):
        t = i * dt
        k1x, k1v = deriv(t, x, v)
        k2x, k2v = deriv(t + 0.5 * dt, x + 0.5 * dt * k1x, v + 0.5 * dt * k1v)
        k3x, k3v = deriv(t + 0.5 * dt, x + 0.5 * dt * k2x, v + 0.5 * dt * k2v)
        k4x, k4v = deriv(t + dt, x + dt * k3x, v + dt * k3v)
        x += (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        v += (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
        out.append(((i + 1) * dt, x, v))
    return out


def demo_superposition_and_radio() -> None:
    print("=" * 76)
    print("1. SUPERPOSITION & AM RADIO TUNING (Sec. 25-1 & 25-2)")
    print("=" * 76)
    # Scaled frequencies representing 780 kHz and 550 kHz stations
    fa, fb = 780.0, 550.0
    wa, wb = 2.0 * math.pi * (fa / 100.0), 2.0 * math.pi * (fb / 100.0)
    m = 1.0
    w0 = wa  # tuned to 780 kHz
    Q = 40.0
    gamma = w0 / Q

    Fa = lambda t: math.cos(wa * t)
    Fb = lambda t: math.cos(wb * t)
    Fab = lambda t: Fa(t) + Fb(t)

    dt = 0.002
    n_steps = 1200
    xa = rk4_forced(Fa, 0.0, 0.0, m, gamma, w0, dt, n_steps)
    xb = rk4_forced(Fb, 0.0, 0.0, m, gamma, w0, dt, n_steps)
    xab = rk4_forced(Fab, 0.0, 0.0, m, gamma, w0, dt, n_steps)

    max_super_err = max(abs(xab[i][1] - (xa[i][1] + xb[i][1])) for i in range(len(xab)))
    print(f"Linearity check max|x(Fa+Fb) - [x(Fa)+x(Fb)]| over {n_steps} RK4 steps: {max_super_err:.3e}")
    assert max_super_err < 1e-12

    print("\nTuning variable capacitor C shifts natural frequency f0 (Q = 40):")
    print(f"{'Dial f0 (kHz)':>14} | {'|x_a| @ 780kHz':>15} | {'|x_b| @ 550kHz':>15} | {'Selectivity':>16}")
    print("-" * 68)
    for f_dial in (780.0, 665.0, 550.0):
        w_dial = 2.0 * math.pi * (f_dial / 100.0)
        g_dial = w_dial / Q
        amp_a = 1.0 / abs(w_dial ** 2 - wa ** 2 + 1j * g_dial * wa)
        amp_b = 1.0 / abs(w_dial ** 2 - wb ** 2 + 1j * g_dial * wb)
        if f_dial == 780.0:
            label = f"780 wins {amp_a / amp_b:5.1f}x"
        elif f_dial == 550.0:
            label = f"550 wins {amp_b / amp_a:5.1f}x"
        else:
            label = "Silence (both low)"
        print(f"{f_dial:14.1f} | {amp_a:15.5f} | {amp_b:15.5f} | {label:>16}")
    print()


def demo_greens_function_convolution() -> None:
    print("=" * 76)
    print("2. GREEN'S FUNCTION IMPULSE CONVOLUTION VS. DIRECT ODE (Sec. 25-2)")
    print("=" * 76)
    # Rectangular force pulse (Fig. 25-4): F(t) = 1.0 for 0 <= t <= 1.2, else 0.0
    m = 1.0
    w0 = 4.0
    gamma = 0.8
    wg = math.sqrt(w0 ** 2 - 0.25 * gamma ** 2)
    T_pulse = 1.2

    def pulse_force(t: float) -> float:
        return 1.0 if 0.0 <= t <= T_pulse else 0.0

    def green_fn(dt_lag: float) -> float:
        """Unit-impulse response G(tau): x(0)=0, v(0)=1/m."""
        if dt_lag <= 0.0:
            return 0.0
        return (1.0 / (m * wg)) * math.exp(-0.5 * gamma * dt_lag) * math.sin(wg * dt_lag)

    dt = 0.005
    n_steps = 800  # t in [0, 4.0]
    rk4_traj = rk4_forced(pulse_force, 0.0, 0.0, m, gamma, w0, dt, n_steps)

    # Approximate F(t) as a train of N hammer blows of width dtau (midpoint rule)
    dtau = 0.005
    n_impulses = int(round(T_pulse / dtau))
    sample_times = [0.4, 0.8, 1.2, 1.8, 2.6, 3.6]
    print(f"Rectangular force pulse F=1 on [0, {T_pulse}s] broken into {n_impulses} hammer impulses:")
    print(f"{'t (s)':>6} | {'RK4 x(t)':>12} | {'Green Sum x(t)':>15} | {'|Error|':>11}")
    print("-" * 54)
    for ts in sample_times:
        idx = int(round(ts / dt))
        x_rk4 = rk4_traj[idx][1]
        x_green = 0.0
        for k in range(n_impulses):
            tau = (k + 0.5) * dtau
            if tau < ts:
                x_green += green_fn(ts - tau) * 1.0 * dtau
        err = abs(x_rk4 - x_green)
        assert err < 2e-4
        print(f"{ts:6.2f} | {x_rk4:12.6f} | {x_green:15.6f} | {err:11.3e}")
    print("Conclusion: Any force F(t) is just a succession of hammer blows whose damped")
    print("            rings add linearly — the Green's function convolution integral.\n")


def demo_viscous_vs_dry_friction() -> None:
    print("=" * 76)
    print("3. LINEAR VISCOUS DAMPING (a^n) VS. NONLINEAR DRY FRICTION (Sec. 25-3)")
    print("=" * 76)
    w0 = 2.0 * math.pi  # Period T = 1.0 s
    gamma = 0.210721    # exp(-gamma*T/2) = 0.9000 per cycle!
    dt = 0.001
    n_steps = 5200

    # Viscous (linear) damping
    visc = rk4_forced(lambda t: 0.0, 1.0, 0.0, 1.0, gamma, w0, dt, n_steps)

    # Dry Coulomb sliding friction: x'' + w0^2 x = -mu_k * sign(v) (nonlinear!)
    mu_k = 1.8

    def sim_dry(x0: float):
        x, v = x0, 0.0
        out = [(0.0, x, v)]
        for i in range(n_steps):
            def f_dry(xx: float, vv: float):
                if abs(vv) < 1e-6 and abs(-(w0 ** 2) * xx) <= mu_k:
                    return 0.0, 0.0  # stuck by static friction!
                sgn = 1.0 if vv > 0 else (-1.0 if vv < 0 else (-1.0 if xx > 0 else 1.0))
                return vv, -(w0 ** 2) * xx - mu_k * sgn

            k1x, k1v = f_dry(x, v)
            k2x, k2v = f_dry(x + 0.5 * dt * k1x, v + 0.5 * dt * k1v)
            k3x, k3v = f_dry(x + 0.5 * dt * k2x, v + 0.5 * dt * k2v)
            k4x, k4v = f_dry(x + dt * k3x, v + dt * k3v)
            x += (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
            v += (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
            out.append(((i + 1) * dt, x, v))
        return out

    dry1 = sim_dry(1.0)
    dry2 = sim_dry(2.0)

    def find_peaks(traj):
        peaks = [traj[0][1]]
        for i in range(1, len(traj) - 1):
            if traj[i][1] > traj[i - 1][1] and traj[i][1] >= traj[i + 1][1] and traj[i][1] > 0.02:
                peaks.append(traj[i][1])
                if len(peaks) == 5:
                    break
        return peaks

    vp = find_peaks(visc)
    dp = find_peaks(dry1)

    print("Cycle-by-cycle positive peaks (T ≈ 1.0 s):")
    print(f"{'Cycle':>5} | {'Viscous Peak':>12} | {'Ratio A_n/A_{n-1}':>17} | {'Dry Peak':>10} | {'Drop A_{n-1}-A_n':>16}")
    print("-" * 70)
    for k in range(min(len(vp), len(dp))):
        ratio = f"{vp[k] / vp[k - 1]:.4f}" if k > 0 else "  —   "
        drop = f"{dp[k - 1] - dp[k]:.4f}" if k > 0 else "  —   "
        print(f"{k:5d} | {vp[k]:12.5f} | {ratio:>17} | {dp[k]:10.5f} | {drop:>16}")

    # Verify scaling law breaks for dry friction: dry(2*x0) != 2*dry(x0)
    idx_check = 2000  # t = 2.0 s
    scale_mismatch = abs(dry2[idx_check][1] - 2.0 * dry1[idx_check][1])
    print(f"\nScaling test at t=2.0s: dry(2*x0)={dry2[idx_check][1]:.4f} vs 2*dry(x0)={2*dry1[idx_check][1]:.4f}")
    print(f"Mismatch = {scale_mismatch:.4f} (> 0 proves dry friction is NONLINEAR!).\n")
    assert scale_mismatch > 0.1


def demo_analog_computer_and_impedances() -> None:
    print("=" * 76)
    print("4. CAR-SUSPENSION ANALOG COMPUTER & IMPEDANCE NETWORKS (Sec. 25-4 & 25-5)")
    print("=" * 76)
    # Mechanical quarter-car wheel + spring + shock absorber hitting a smooth road bump
    m = 250.0       # kg  <-> L = 250 mH (scaled 1:1000 in SI -> exact normalized ratio)
    k = 16000.0     # N/m <-> 1/C = 16000 F^-1 -> C = 62.5 uF
    b = 1800.0      # N*s/m (shock absorber) <-> R = 1800 ohm
    L, R, C = m, b, 1.0 / k
    w0_mech = math.sqrt(k / m)
    w0_elec = 1.0 / math.sqrt(L * C)
    assert abs(w0_mech - w0_elec) < 1e-12

    bump = lambda t: 2000.0 * math.sin(math.pi * t / 0.25) if 0.0 <= t <= 0.25 else 0.0
    mech = rk4_forced(bump, 0.0, 0.0, m, b / m, w0_mech, 0.002, 400)
    elec = rk4_forced(bump, 0.0, 0.0, L, R / L, w0_elec, 0.002, 400)
    max_diff = max(abs(mech[i][1] - elec[i][1]) for i in range(len(mech)))
    peak_x = max(abs(pt[1]) for pt in mech)
    print(f"Analog mapping: m={m} kg <-> L={L} H, b={b} N·s/m <-> R={R} Ω, k={k} N/m <-> 1/C")
    print(f"Peak wheel displacement over 0.25s road bump: {peak_x:.4f} m (= peak charge q in C)")
    print(f"Max discrepancy |x_mech(t) - q_elec(t)| across 400 steps: {max_diff:.3e}")
    assert max_diff < 1e-12

    # Complex Impedance: Z1 = R1 + i*w*L1 in series with (Z2 || Z3) where Z2 = R2, Z3 = 1/(i*w*C3)
    w = 1000.0
    V_in = 12.0 + 0j
    Z1 = 50.0 + 1j * w * 0.04            # 50 + 40j ohm
    Z2 = 100.0 + 0j                      # 100 ohm
    Z3 = 1.0 / (1j * w * 10e-6)          # -100j ohm
    Z_par = 1.0 / (1.0 / Z2 + 1.0 / Z3)  # Eq. (25.17): parallel combination
    Z_tot = Z1 + Z_par                   # Eq. (25.16): series combination

    I_tot = V_in / Z_tot
    V1 = I_tot * Z1
    V_par = I_tot * Z_par
    I2 = V_par / Z2
    I3 = V_par / Z3

    # Verify Kirchhoff's Laws: (1) Junction: I_tot - I2 - I3 = 0; (2) Loop: V_in - V1 - V_par = 0
    kcl_err = abs(I_tot - (I2 + I3))
    kvl_err = abs(V_in - (V1 + V_par))
    assert kcl_err < 1e-14 and kvl_err < 1e-14
    print(f"\nSeries-Parallel Impedance Network at ω = {w:.0f} rad/s, V = 12 V:")
    print(f"  Z1 = {Z1.real:.1f} + {Z1.imag:.1f}i Ω,  Z2 || Z3 = {Z_par.real:.1f} {Z_par.imag:+.1f}i Ω")
    print(f"  Z_total = {Z_tot.real:.1f} {Z_tot.imag:+.1f}i Ω  (|Z| = {abs(Z_tot):.2f} Ω)")
    print(f"  |I_total| = {abs(I_tot)*1000:.2f} mA,  |I2| = {abs(I2)*1000:.2f} mA,  |I3| = {abs(I3)*1000:.2f} mA")
    print(f"  Kirchhoff Junction error = {kcl_err:.2e} A,  Loop error = {kvl_err:.2e} V (EXACT)")


if __name__ == "__main__":
    demo_superposition_and_radio()
    demo_greens_function_convolution()
    demo_viscous_vs_dry_friction()
    demo_analog_computer_and_impedances()
    print("\nAll Day 25 numerical checks passed.")
