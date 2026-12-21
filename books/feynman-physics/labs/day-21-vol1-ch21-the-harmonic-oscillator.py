#!/usr/bin/env python3
"""
Day 21 Lab — The Harmonic Oscillator: Isochronism, Circular Projection, Energy & Forced Resonance
Volume I, Chapter 21: The Harmonic Oscillator

Standard-library Python simulation verifying:
  1. Leapfrog numerical integration of d^2x/dt^2 = -x vs. exact x = cos(t)
     (first zero crossing near t = 1.570 vs. pi/2 = 1.570796) and amplitude-independent period
  2. Uniform circular motion shadow equivalence: x = R cos(omega_0 t + Delta), a_x = -omega_0^2 x
  3. Initial conditions (x_0, v_0) -> (A, B, a, Delta), exact energy conservation E = T + U = 1/2 k a^2,
     a^2 energy scaling, and 50/50 time-average energy split <T> = <U> = E/2
  4. Forced oscillator m x'' + k x = F_0 cos(omega t): steady-state amplitude C = (F_0/m)/(omega_0^2 - omega^2),
     in-phase vs. 180-deg phase inversion across omega_0, transient beats, and resonant growth
"""
from __future__ import annotations

import math


def leapfrog_zero_crossing(x0: float, k: float, m: float, dt: float = 0.1) -> float:
    """Half-step (leapfrog) integrator from rest at x = x0, returning first zero crossing time."""
    w2 = k / m
    t = 0.0
    x = x0
    # Kick velocity backward/forward by half step: v(dt/2) = v(0) + (dt/2) * a(0)
    v_half = -w2 * x * (0.5 * dt)
    while t < 20.0:
        x_next = x + v_half * dt
        t_next = t + dt
        if x > 0.0 and x_next <= 0.0:
            # Linear interpolation for exact crossing instant
            frac = x / (x - x_next)
            return t + frac * dt
        x = x_next
        t = t_next
        v_half += (-w2 * x) * dt
    return float("nan")


def verify_isochronism_and_leapfrog() -> None:
    print("=== 1. Numerical Leapfrog vs. Exact cos(t) & Isochronism ===")
    t_zero_coarse = leapfrog_zero_crossing(x0=1.0, k=1.0, m=1.0, dt=0.1)
    t_zero_fine = leapfrog_zero_crossing(x0=1.0, k=1.0, m=1.0, dt=0.005)
    exact_zero = math.pi / 2.0
    print(f"  Unit oscillator (k/m = 1): exact first zero = pi/2 = {exact_zero:.6f} s (period = {2*math.pi:.6f} s)")
    print(f"  Leapfrog (dt = 0.100):     first zero = {t_zero_coarse:.6f} s (4x = {4*t_zero_coarse:.4f} s)")
    print(f"  Leapfrog (dt = 0.005):     first zero = {t_zero_fine:.6f} s (error = {abs(t_zero_fine - exact_zero):.2e} s)")

    k, m = 16.0, 1.0
    exact_T = 2.0 * math.pi * math.sqrt(m / k)
    print(f"\n  Isochronism test (k = {k:.1f} N/m, m = {m:.1f} kg, exact T = {exact_T:.6f} s):")
    for amp in (0.5, 1.0, 2.0, 5.0):
        T_num = 4.0 * leapfrog_zero_crossing(x0=amp, k=k, m=m, dt=0.002)
        print(f"    Initial stretch x_0 = {amp:4.1f} m -> period T = {T_num:.6f} s (diff = {abs(T_num - exact_T):.2e} s)")
    print()


def verify_circular_projection() -> None:
    print("=== 2. Uniform Circular Motion Shadow Equivalence ===")
    k, m = 9.0, 1.0
    w0 = math.sqrt(k / m)
    R = 1.4
    delta = 0.35
    max_ax_err = 0.0
    for step in range(200):
        t = step * 0.02
        theta = w0 * t + delta
        x = R * math.cos(theta)
        # Centripetal acceleration has magnitude w0^2 * R toward origin -> x-component = -w0^2 * R * cos(theta)
        ax_circle = -(w0 * w0) * R * math.cos(theta)
        ax_spring = -(k / m) * x
        max_ax_err = max(max_ax_err, abs(ax_circle - ax_spring))
    print(f"  Radius R = {R:.2f} m, omega_0 = {w0:.2f} rad/s, phase shift Delta = {delta:.2f} rad")
    print(f"  Max |a_x(circle shadow) - (-k/m) x(spring)| over 200 samples = {max_ax_err:.2e}")
    print()


def verify_initial_conditions_and_energy() -> None:
    print("=== 3. Initial Conditions (x_0, v_0) & Conservation of Energy ===")
    k, m = 25.0, 1.0
    w0 = math.sqrt(k / m)
    x0, v0 = 0.60, 4.00  # m, m/s
    A = x0
    B = v0 / w0
    a = math.hypot(A, B)
    delta = math.atan2(-B, A)  # x = a cos(w0 t + delta) = a cos(delta) cos(w0 t) - a sin(delta) sin(w0 t)
    E_theory = 0.5 * k * a * a

    N = 1000
    T_period = 2.0 * math.pi / w0
    sum_T = 0.0
    sum_U = 0.0
    max_E_err = 0.0
    for i in range(N):
        t = (i / N) * T_period
        x = a * math.cos(w0 * t + delta)
        v = -a * w0 * math.sin(w0 * t + delta)
        U = 0.5 * k * x * x
        T = 0.5 * m * v * v
        sum_U += U
        sum_T += T
        max_E_err = max(max_E_err, abs((T + U) - E_theory))

    avg_T = sum_T / N
    avg_U = sum_U / N
    E_double = 0.5 * k * (2.0 * a) ** 2
    print(f"  Start (x_0 = {x0:.2f} m, v_0 = {v0:.2f} m/s) with w_0 = {w0:.1f} rad/s:")
    print(f"    A = {A:.3f} m, B = v_0/w_0 = {B:.3f} m -> amplitude a = {a:.4f} m, Delta = {math.degrees(delta):+.2f} deg")
    print(f"    Constant total energy E = 1/2 k a^2 = {E_theory:.4f} J (max drift = {max_E_err:.2e} J)")
    print(f"    Cycle averages: <T> = {avg_T:.4f} J ({100*avg_T/E_theory:.1f}%), <U> = {avg_U:.4f} J ({100*avg_U/E_theory:.1f}%)")
    print(f"    Amplitude scaling check: 2x amplitude -> E = {E_double:.4f} J (ratio = {E_double/E_theory:.1f}x)")
    print()


def rk4_forced(w0: float, w: float, f0_over_m: float, x0: float, v0: float, t_end: float, dt: float = 0.002) -> tuple[float, float]:
    """Integrate x'' + w0^2 x = (F0/m) cos(w t) with RK4; return (x_end, max_|x|)."""
    x, v = x0, v0
    t = 0.0
    max_abs = abs(x)
    steps = int(round(t_end / dt))
    for _ in range(steps):
        def acc(tt: float, xx: float) -> float:
            return f0_over_m * math.cos(w * tt) - (w0 * w0) * xx

        k1x, k1v = v, acc(t, x)
        k2x, k2v = v + 0.5 * dt * k1v, acc(t + 0.5 * dt, x + 0.5 * dt * k1x)
        k3x, k3v = v + 0.5 * dt * k2v, acc(t + 0.5 * dt, x + 0.5 * dt * k2x)
        k4x, k4v = v + dt * k3v, acc(t + dt, x + dt * k3x)
        x += (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        v += (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
        t += dt
        if abs(x) > max_abs:
            max_abs = abs(x)
    return x, max_abs


def verify_forced_oscillator() -> None:
    print("=== 4. Forced Oscillator: Phase Flip, Steady-State & Resonance ===")
    w0 = 4.0      # rad/s
    f0_m = 8.0    # N/kg (F_0 / m)
    print(f"  Natural frequency w_0 = {w0:.1f} rad/s, F_0/m = {f0_m:.1f} m/s^2")
    print(f"  {'w/w_0':>6s} | {'C = (F0/m)/(w0^2-w^2)':>22s} | {'Phase vs Force':>16s} | {'RK4 Steady-State Err':>20s}")
    print("  " + "-" * 74)
    for ratio in (0.25, 0.50, 0.85, 0.95, 1.05, 1.25, 2.00):
        w = ratio * w0
        C = f0_m / (w0 * w0 - w * w)
        phase_str = "0 deg (in phase)" if C > 0 else "180 deg (opposite)"
        t_test = 6.0
        x_num, _ = rk4_forced(w0, w, f0_m, x0=C, v0=0.0, t_end=t_test, dt=0.002)
        x_exact = C * math.cos(w * t_test)
        err = abs(x_num - x_exact)
        print(f"  {ratio:6.2f} | {C:+22.4f} | {phase_str:>16s} | {err:20.2e}")

    # Exact resonance w = w0 starting from rest: analytical x(t) = (F0/(2 m w0)) * t * sin(w0 t)
    t_res = 10.0
    x_res, max_res = rk4_forced(w0, w0, f0_m, x0=0.0, v0=0.0, t_end=t_res, dt=0.002)
    x_res_exact = (f0_m / (2.0 * w0)) * t_res * math.sin(w0 * t_res)
    print(f"\n  Exact Resonance (w = w_0 = {w0:.1f} rad/s, from rest over t = {t_res:.1f} s):")
    print(f"    Envelope grows linearly: max |x| reaches {max_res:.3f} m (envelope F0*t/(2*m*w0) = {(f0_m*t_res)/(2*w0):.3f} m)")
    print(f"    RK4 x(10s) = {x_res:+.5f} m vs. exact (F0/2mw0) t sin(w0 t) = {x_res_exact:+.5f} m (err = {abs(x_res-x_res_exact):.2e})")


def main() -> None:
    verify_isochronism_and_leapfrog()
    verify_circular_projection()
    verify_initial_conditions_and_energy()
    verify_forced_oscillator()


if __name__ == "__main__":
    main()
