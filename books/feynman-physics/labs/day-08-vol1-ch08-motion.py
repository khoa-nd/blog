#!/usr/bin/env python3
"""
Feynman Lectures on Physics — Vol. I, Ch. 8: Motion
Hands-On Python Simulation Lab (Standard Library Only)

Explores four core ideas from Feynman's Chapter 8:
  1. Shrinking Delta-t: Secant slope -> Instantaneous velocity ds/dt for s = 16 t^2
  2. Feynman's Greek Balloon Challenge: Related rates (dV/dt = 100 cm^3/s -> dr/dt)
  3. Distance as an Integral: Riemann sums for v = 32t and non-elementary v = 32*exp(-0.1*t^2)
  4. 2D Compound Motion: Orthogonal velocity components & parabolic path y = -(g / 2u^2) x^2
"""

import math


def secant_derivative_demo(t0: float = 5.0) -> None:
    """Reproduce Feynman's falling-ball velocity limit at t0 = 5 s (s = 16 t^2)."""
    s = lambda t: 16.0 * t * t
    exact_v = 32.0 * t0

    print("=== 1. Shrinking dt: Falling Ball s(t) = 16 t^2 at t0 = 5.0 s ===")
    prev_secant = (s(t0) - s(t0 - 1.0)) / 1.0
    print(f"  Backward 5th-second average (4s -> 5s): {prev_secant:10.4f} ft/s (underestimates)")
    print(f"  {'dt (s)':>12} | {'ds (ft)':>14} | {'ds/dt (ft/s)':>14} | {'error (16*dt)':>14}")
    print("  " + "-" * 62)
    for dt in (1.0, 0.1, 0.01, 0.001, 1e-6):
        ds = s(t0 + dt) - s(t0)
        approx_v = ds / dt
        err = approx_v - exact_v
        print(f"  {dt:12.6g} | {ds:14.6f} | {approx_v:14.6f} | {err:14.6e}")
    print(f"  Exact derivative ds/dt = 32*t0 = {exact_v:.6f} ft/s\n")


def greek_balloon_demo(dV_dt: float = 100.0, volume: float = 1000.0) -> None:
    """Solve Feynman's Section 8-2 Greek balloon inflation puzzle."""
    r = (3.0 * volume / (4.0 * math.pi)) ** (1.0 / 3.0)
    dr_dt_exact = dV_dt / (4.0 * math.pi * r * r)

    # Verify numerically with a tiny time step dt = 1e-6 s
    dt = 1e-6
    r_next = (3.0 * (volume + dV_dt * dt) / (4.0 * math.pi)) ** (1.0 / 3.0)
    dr_dt_num = (r_next - r) / dt

    print("=== 2. Feynman's Greek Balloon Challenge (Related Rates) ===")
    print(f"  Given: dV/dt = {dV_dt:.1f} cm^3/s at V = {volume:.1f} cm^3")
    print(f"  Radius r = (3V / 4pi)^(1/3) = {r:.6f} cm")
    print(f"  Exact dr/dt = (dV/dt) / (4pi r^2) = {dr_dt_exact:.6f} cm/s")
    print(f"  Finite-diff dr/dt (dt=1e-6 s)     = {dr_dt_num:.6f} cm/s")
    print(f"  Check: at 8x volume (2x radius), dr/dt drops by 4x to {dr_dt_exact/4:.6f} cm/s\n")


def riemann_integral_demo(t_end: float = 5.0) -> None:
    """Compare Riemann sums for v = 32t (exact 400 ft) and non-elementary Gaussian velocity."""
    print("=== 3. Distance as an Integral: s = sum(v(t_i) * dt) ===")
    exact_fall = 16.0 * t_end * t_end
    print(f"  A) Falling ball v(t) = 32t on [0, {t_end}s] (exact s = {exact_fall:.2f} ft):")
    print(f"  {'N steps':>10} | {'dt (s)':>8} | {'Left sum (ft)':>14} | {'Midpoint (ft)':>14} | {'Left err':>10}")
    print("  " + "-" * 66)
    for n in (5, 50, 500, 5000):
        dt = t_end / n
        left_sum = sum(32.0 * (i * dt) * dt for i in range(n))
        mid_sum = sum(32.0 * ((i + 0.5) * dt) * dt for i in range(n))
        print(f"  {n:10d} | {dt:8.4f} | {left_sum:14.4f} | {mid_sum:14.4f} | {left_sum - exact_fall:10.4f}")

    # Non-elementary integral: v(t) = 32 * exp(-0.1 * t^2)
    print("\n  B) Non-elementary speed v(t) = 32 * exp(-0.1 t^2) on [0, 5s]:")
    for n in (10, 100, 1000, 10000):
        dt = t_end / n
        mid = sum(32.0 * math.exp(-0.1 * ((i + 0.5) * dt) ** 2) * dt for i in range(n))
        print(f"    N={n:5d} (dt={dt:7.4f}s) -> distance = {mid:.6f} ft")
    print("  (No elementary antiderivative exists, yet finer dt converges effortlessly!)\n")


def projectile_2d_demo(u: float = 40.0, g: float = 32.0) -> None:
    """Verify 2D orthogonal decomposition and parabolic path y = -(g / 2u^2) x^2."""
    print(f"=== 4. 2D Compound Motion (u = {u:.1f} ft/s, g = {g:.1f} ft/s^2) ===")
    print(f"  {'t (s)':>6} | {'x=ut (ft)':>10} | {'y=-gt^2/2':>10} | {'parabola y(x)':>13} | {'v=sqrt(vx^2+vy^2)':>17}")
    print("  " + "-" * 68)
    for step in range(6):
        t = float(step)
        x = u * t
        y = -0.5 * g * t * t
        y_parabola = -(g / (2.0 * u * u)) * x * x
        vx = u
        vy = -g * t
        speed = math.hypot(vx, vy)
        assert math.isclose(y, y_parabola, rel_tol=1e-12, abs_tol=1e-12)
        print(f"  {t:6.1f} | {x:10.2f} | {y:10.2f} | {y_parabola:13.2f} | {speed:14.2f} ft/s")
    print("  Verified: x(t) and y(t) are completely independent, yet eliminate t -> exact parabola!\n")


if __name__ == "__main__":
    secant_derivative_demo()
    greek_balloon_demo()
    riemann_integral_demo()
    projectile_2d_demo()
