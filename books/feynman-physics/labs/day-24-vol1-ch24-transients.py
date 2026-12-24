#!/usr/bin/env python3
"""Day 24 Lab — Transients: Energy Ring-Down, Complex Roots & RLC Switching.

Standard-library numerical companion to Vol. I, Chapter 24 ("Transients"):
  1. Phasor mean-square theorem vs. naive Re(A^2) pitfall & Q-factor check
  2. RK4 simulation verifying energy decays as exp(-gamma*t) while amplitude
     decays half as fast as exp(-gamma*t/2), and matching exact Eq. (24.22)
  3. Complex root bifurcation (underdamped -> critical -> overdamped) &
     settling-time race proving why critical damping beats heavy resistance
  4. RLC switch-closing transient V_L(t) across four resistance regimes
"""
import cmath
import math


def demo_phasor_power_and_q() -> None:
    print("=" * 72)
    print("1. PHASOR MEAN-SQUARE THEOREM, POWER BALANCE & Q FACTOR (Sec. 24-1)")
    print("=" * 72)
    m = 1.0
    w0 = 10.0
    gamma = 0.5  # Q_res = w0 / gamma = 20
    F0 = 2.0

    # Demonstrate why Re(A^2) != [Re(A)]^2 using a sample complex phasor
    A_hat = 3.0 * cmath.exp(1j * 0.7)
    steps = 4000
    w = 10.0
    T = 2.0 * math.pi / w
    dt = T / steps
    avg_true_sq = 0.0
    avg_wrong_sq = 0.0
    for k in range(steps):
        t = k * dt
        z = A_hat * cmath.exp(1j * w * t)
        avg_true_sq += (z.real ** 2) / steps
        avg_wrong_sq += ((z ** 2).real) / steps

    theorem_val = 0.5 * (abs(A_hat) ** 2)
    print(f"Sample phasor A_hat = 3.0 * exp(0.7i):")
    print(f"  True  <[Re(A)]^2> = {avg_true_sq:.6f}   (Theorem 1/2 |A|^2 = {theorem_val:.6f})")
    print(f"  Wrong <Re(A^2)>   = {avg_wrong_sq:.6f}   (oscillates around 0, loses all DC energy!)")
    print()

    print(f"Forced oscillator (m={m}, w0={w0}, gamma={gamma}, F0={F0}):")
    print(f"{'w':>6} | {'|x_hat|':>9} | {'<P_in>':>9} | {'<E_stored>':>10} | {'Q(w)':>8} | {'w0/gamma':>8}")
    print("-" * 64)
    for w_drive in (6.0, 9.0, 10.0, 11.0, 15.0):
        denom = m * (w0 ** 2 - w_drive ** 2 + 1j * gamma * w_drive)
        x_hat = F0 / denom
        v_hat = 1j * w_drive * x_hat
        x_sq_avg = 0.5 * (abs(x_hat) ** 2)
        v_sq_avg = 0.5 * (abs(v_hat) ** 2)
        P_avg = gamma * m * v_sq_avg
        E_avg = 0.5 * m * v_sq_avg + 0.5 * m * (w0 ** 2) * x_sq_avg
        work_per_cycle = P_avg * (2.0 * math.pi / w_drive)
        Q_w = 2.0 * math.pi * E_avg / work_per_cycle
        Q_formula = (w_drive ** 2 + w0 ** 2) / (2.0 * gamma * w_drive)
        assert abs(Q_w - Q_formula) < 1e-10
        print(f"{w_drive:6.1f} | {abs(x_hat):9.4f} | {P_avg:9.4f} | {E_avg:10.4f} | {Q_w:8.3f} | {w0/gamma:8.3f}")
    print()


def rk4_free_oscillator(x0: float, v0: float, w0: float, gamma: float, dt: float, n_steps: int):
    """Integrate x'' + gamma*x' + w0^2*x = 0 with 4th-order Runge-Kutta."""
    def deriv(x: float, v: float):
        return v, -gamma * v - (w0 ** 2) * x

    x, v = x0, v0
    out = [(0.0, x, v)]
    for i in range(1, n_steps + 1):
        k1x, k1v = deriv(x, v)
        k2x, k2v = deriv(x + 0.5 * dt * k1x, v + 0.5 * dt * k1v)
        k3x, k3v = deriv(x + 0.5 * dt * k2x, v + 0.5 * dt * k2v)
        k4x, k4v = deriv(x + dt * k3x, v + dt * k3v)
        x += (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        v += (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
        out.append((i * dt, x, v))
    return out


def exact_underdamped(t: float, x0: float, v0: float, w0: float, gamma: float) -> float:
    """Exact transient solution Eq. (24.22) for gamma < 2*w0."""
    wg = math.sqrt(w0 ** 2 - 0.25 * gamma ** 2)
    env = math.exp(-0.5 * gamma * t)
    return env * (x0 * math.cos(wg * t) + ((v0 + 0.5 * gamma * x0) / wg) * math.sin(wg * t))


def demo_energy_vs_amplitude_decay() -> None:
    print("=" * 72)
    print("2. ENERGY RING-DOWN exp(-gamma*t) vs. AMPLITUDE exp(-gamma*t/2)")
    print("=" * 72)
    w0 = 2.0 * math.pi  # 1 Hz natural frequency
    gamma = 0.4         # Q = w0 / gamma ~ 15.7
    x0, v0 = 1.0, 0.0
    dt = 0.001
    traj = rk4_free_oscillator(x0, v0, w0, gamma, dt, 8000)

    E0 = 0.5 * (v0 ** 2) + 0.5 * (w0 ** 2) * (x0 ** 2)
    max_err = 0.0
    for t, x, _ in traj:
        max_err = max(max_err, abs(x - exact_underdamped(t, x0, v0, w0, gamma)))

    print(f"Max |RK4 - Exact Eq.(24.22)| over 8 seconds: {max_err:.2e}")
    print(f"Shifted frequency w_gamma/w0 = {math.sqrt(1 - (gamma / (2 * w0))**2):.6f}")
    print(f"{'t (s)':>6} | {'E(t)/E0':>10} | {'exp(-g*t)':>10} | {'|x_env|':>10} | {'exp(-g*t/2)':>11}")
    print("-" * 60)
    wg = math.sqrt(w0 ** 2 - 0.25 * gamma ** 2)
    for cycle in range(0, 7):
        t_peak = cycle * (2.0 * math.pi / wg)
        idx = int(round(t_peak / dt))
        t, x, v = traj[idx]
        E = 0.5 * (v ** 2) + 0.5 * (w0 ** 2) * (x ** 2)
        print(
            f"{t:6.2f} | {E / E0:10.5f} | {math.exp(-gamma * t):10.5f} | "
            f"{abs(x):10.5f} | {math.exp(-0.5 * gamma * t):11.5f}"
        )
    print("Notice: At t = 2.5 s (gamma*t = 1), Energy drops to 1/e = 0.368 while")
    print("        Amplitude drops only to 1/sqrt(e) = 0.607 (half the decay rate!).")
    print()


def demo_damping_regimes_and_settling() -> None:
    print("=" * 72)
    print("3. COMPLEX FREQUENCY BIFURCATION & SETTLING-TIME RACE (Sec. 24-3)")
    print("=" * 72)
    w0 = 5.0
    x0, v0 = 1.0, 0.0
    dt = 0.001
    cases = [
        ("High-Q underdamped", 0.5),
        ("Moderate underdamped", 3.0),
        ("CRITICAL (gamma = 2*w0)", 10.0),
        ("Overdamped (2x critical)", 20.0),
        ("Heavy overdamped (4x)", 40.0),
    ]
    print(f"{'Regime':<25} | {'gamma':>5} | {'Roots i*alpha (decay +/- i*w)':<30} | {'t_settle(1%)':>12}")
    print("-" * 82)
    for label, gamma in cases:
        disc = 0.25 * gamma ** 2 - w0 ** 2
        if disc < -1e-9:
            wg = math.sqrt(-disc)
            root_str = f"-{0.5*gamma:.2f} +/- {wg:.2f}i"
        elif abs(disc) <= 1e-9:
            root_str = f"-{0.5*gamma:.2f} (double real)"
        else:
            s = math.sqrt(disc)
            r_fast = 0.5 * gamma + s
            r_slow = 0.5 * gamma - s
            root_str = f"-{r_fast:.2f}, -{r_slow:.2f} (real)"

        traj = rk4_free_oscillator(x0, v0, w0, gamma, dt, 15000)
        # Last time |x(t)| exceeds 1% of x0
        t_settle = 0.0
        for t, x, _ in traj:
            if abs(x) > 0.01 * abs(x0):
                t_settle = t
        print(f"{label:<25} | {gamma:5.1f} | {root_str:<30} | {t_settle:10.3f} s")
    print("Result: Critical damping (gamma = 2*w0) settles FASTEST! Adding more")
    print("        resistance creates a sluggish slow root -(gamma/2 - sqrt(gamma^2/4 - w0^2)).")
    print()


def demo_rlc_oscilloscope_transient() -> None:
    print("=" * 72)
    print("4. RLC SWITCH-CLOSING OSCILLOSCOPE TRANSIENT V_L(t) (Figs. 24-3..6)")
    print("=" * 72)
    # Series RLC with step voltage V0 applied at t = 0: q(0)=0, I(0)=0.
    # L*I'' + R*I' + (1/C)*I = 0 with I(0)=0, I'(0)=V0/L -> V_L(t) = L*I'(t).
    L = 0.01       # 10 mH
    C = 1e-6       # 1 uF -> w0 = 1/sqrt(LC) = 10,000 rad/s
    V0 = 10.0      # 10 V step
    w0 = 1.0 / math.sqrt(L * C)
    R_crit = 2.0 * math.sqrt(L / C)  # 200 Ohm
    print(f"Circuit: L = {L*1e3:.0f} mH, C = {C*1e6:.0f} uF, w0 = {w0:.0f} rad/s, R_crit = {R_crit:.0f} Ohm")
    print()
    for fig_label, R in [
        ("Fig. 24-3 (High Q)", 12.0),
        ("Fig. 24-4 (Med Q)", 45.0),
        ("Fig. 24-5 (Low Q)", 110.0),
        ("Fig. 24-6 (Overdamped)", 320.0),
    ]:
        gamma = R / L
        Q = w0 / gamma
        # Integrate I(t) with I(0)=0, I'(0)=V0/L; inductor voltage V_L = L * I'
        dt = 1e-6
        traj = rk4_free_oscillator(0.0, V0 / L, w0, gamma, dt, 1500)
        v_min = min(L * dI for _, _, dI in traj)
        # Count zero crossings of V_L(t) after t=0
        crossings = 0
        prev_v = L * traj[0][2]
        for _, _, dI in traj[1:]:
            cur_v = L * dI
            if prev_v * cur_v < 0:
                crossings += 1
            prev_v = cur_v
        print(
            f"  {fig_label:<24} | R = {R:5.1f} Ohm | Q = {Q:5.2f} | "
            f"V_L(0+) = {V0:4.1f} V | V_L_min = {v_min:6.2f} V | zero-crossings = {crossings}"
        )
    print("\nNote: Even in Fig. 24-6 (overdamped), V_L(t) is the DIFFERENCE of two")
    print("      exponentials, so it crosses zero ONCE (dipping slightly negative)")
    print("      because integral_0^inf V_L(t) dt = L * [I(inf) - I(0)] = 0!")


if __name__ == "__main__":
    demo_phasor_power_and_q()
    demo_energy_vs_amplitude_decay()
    demo_damping_regimes_and_settling()
    demo_rlc_oscilloscope_transient()
