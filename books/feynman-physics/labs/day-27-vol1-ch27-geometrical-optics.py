#!/usr/bin/env python3
"""
Day 27 Simulation Lab: Geometrical Optics (Vol. I, Ch. 27)
==========================================================
Standard-library numerical lab exploring:
  1. Paraxial sagitta approximation: sqrt(s^2 + h^2) - s vs h^2 / (2s)
  2. Exact 2D Snell's-law ray tracing through a biconvex spherical lens
     - Comparison with thin-lens Lensmaker's formula & Newtonian xx' = f^2
     - Spherical aberration (longitudinal focus shift vs ray height h)
     - Chromatic aberration across Red, Green, and Violet wavelengths
  3. Wave-period aberration tolerance (Delta_t * nu < 1 period)
  4. Resolving power limit D > lambda / (n * sin(theta)) across instruments

Run:
  python3 day-27-vol1-ch27-geometrical-optics.py
"""
import math


def paraxial_sagitta_table() -> None:
    print("1. PARAXIAL APPROXIMATION: exact (sqrt(s^2 + h^2) - s) vs h^2 / (2s)")
    print("-" * 72)
    print(f"{'h / s':>8} | {'Exact Delta/s':>14} | {'h^2/(2s^2)':>14} | {'Rel. Error (%)':>14}")
    print("-" * 72)
    for ratio in (0.01, 0.05, 0.10, 0.20, 0.35, 0.50):
        exact = math.sqrt(1.0 + ratio * ratio) - 1.0
        approx = 0.5 * ratio * ratio
        rel_err = abs(approx - exact) / exact * 100.0
        print(f"{ratio:8.2f} | {exact:14.8f} | {approx:14.8f} | {rel_err:13.4f}%")
    print()


def trace_parallel_ray_biconvex(
    h: float, n: float, R1: float = 100.0, R2: float = -100.0, center_thickness: float = 12.0
) -> tuple[float, float]:
    """
    Exact 2D Snell's-law ray trace of a horizontal ray at height h > 0
    through a symmetric biconvex spherical lens centered at x = 0.

    Front spherical surface: vertex at x1 = -T/2, center at cx1 = x1 + R1 (R1 > 0).
    Back spherical surface:  vertex at x2 = +T/2, center at cx2 = x2 + R2 (R2 < 0).

    Returns (x_focus, optical_path_to_paraxial_focus) where x_focus is the
    axial intercept after the lens, measured from x = 0.
    """
    x1_v = -center_thickness / 2.0
    x2_v = +center_thickness / 2.0
    cx1 = x1_v + R1
    cx2 = x2_v + R2

    # Hit point on front sphere: (x - cx1)^2 + h^2 = R1^2 (left hemisphere)
    dx1 = math.sqrt(R1 * R1 - h * h)
    px1 = cx1 - dx1
    py1 = h

    # Outward normal at front surface points from center toward surface: (-dx1/R1, h/R1)
    # Incident horizontal ray (1, 0) makes angle theta1 with inward normal (+dx1/R1, -h/R1)
    sin_t1 = h / R1
    theta1 = math.asin(sin_t1)
    sin_t2 = sin_t1 / n
    theta2 = math.asin(sin_t2)

    # Refracted ray direction inside glass bends downward by (theta1 - theta2)
    alpha = -(theta1 - theta2)  # angle relative to +x axis (negative = downward)
    ux = math.cos(alpha)
    uy = math.sin(alpha)

    # Intersect ray (px1 + t*ux, py1 + t*uy) with back sphere (x - cx2)^2 + y^2 = R2^2
    rx = px1 - cx2
    ry = py1
    b = 2.0 * (rx * ux + ry * uy)
    c = rx * rx + ry * ry - R2 * R2
    disc = b * b - 4.0 * c
    # Take the forward intersection on the right hemisphere (larger t)
    t_glass = (-b + math.sqrt(disc)) / 2.0
    px2 = px1 + t_glass * ux
    py2 = py1 + t_glass * uy

    # Outward normal at back surface (from cx2 to (px2, py2)):
    nx2 = (px2 - cx2) / abs(R2)
    ny2 = py2 / abs(R2)
    # Normal angle from +x axis (pointing right and slightly up for py2 > 0)
    phi_n2 = math.atan2(ny2, nx2)
    # Incident angle relative to outward normal
    theta3 = alpha - phi_n2
    sin_t4 = n * math.sin(theta3)
    if abs(sin_t4) >= 1.0:
        raise ValueError("Total internal reflection at back surface")
    theta4 = math.asin(sin_t4)
    beta = phi_n2 + theta4  # exiting ray angle relative to +x axis

    # Axial intercept y = 0: py2 + t_out * sin(beta) = 0
    t_out = -py2 / math.sin(beta)
    x_focus = px2 + t_out * math.cos(beta)

    # Compute exact optical path length from reference plane x = -20 to axial plane x = x_f_paraxial
    # Return also path to its own focus; we evaluate OPL to paraxial focus in caller
    return x_focus, (px1 - (-20.0)) + n * t_glass + math.hypot(x_focus - px2, -py2)


def lens_opl_to_plane(
    h: float, n: float, x_target: float, R1: float = 100.0, R2: float = -100.0, center_thickness: float = 12.0
) -> float:
    """Exact optical path length from x_ref=-20 to axial point (x_target, 0) via ray at height h."""
    if h == 0.0:
        x1_v = -center_thickness / 2.0
        x2_v = +center_thickness / 2.0
        return (x1_v - (-20.0)) + n * center_thickness + (x_target - x2_v)

    x1_v = -center_thickness / 2.0
    x2_v = +center_thickness / 2.0
    cx1 = x1_v + R1
    cx2 = x2_v + R2
    dx1 = math.sqrt(R1 * R1 - h * h)
    px1, py1 = cx1 - dx1, h
    theta1 = math.asin(h / R1)
    theta2 = math.asin(math.sin(theta1) / n)
    alpha = -(theta1 - theta2)
    ux, uy = math.cos(alpha), math.sin(alpha)
    rx, ry = px1 - cx2, py1
    b = 2.0 * (rx * ux + ry * uy)
    c = rx * rx + ry * ry - R2 * R2
    t_glass = (-b + math.sqrt(b * b - 4.0 * c)) / 2.0
    px2, py2 = px1 + t_glass * ux, py1 + t_glass * uy
    return (px1 - (-20.0)) + n * t_glass + math.hypot(x_target - px2, -py2)


def spherical_and_chromatic_aberration() -> None:
    R1, R2, T = 100.0, -100.0, 12.0
    n_green = 1.519  # BK7 crown glass at 550 nm (green)
    f_thin = 1.0 / ((n_green - 1.0) * (1.0 / R1 - 1.0 / R2))
    # Thick-lens exact paraxial back focal distance from x = 0:
    x_paraxial, _ = trace_parallel_ray_biconvex(1e-4, n_green, R1, R2, T)

    print("2. SPHERICAL ABERRATION & WAVE-PERIOD TOLERANCE (BK7 Biconvex Lens)")
    print(f"   R1 = +{R1:.0f} mm, R2 = {R2:.0f} mm, T = {T:.0f} mm, n(550 nm) = {n_green:.3f}")
    print(f"   Thin-lens Lensmaker f = {f_thin:.2f} mm | Thick paraxial focus x_f = {x_paraxial:.2f} mm")
    print("-" * 78)
    print(f"{'Height h (mm)':>14} | {'Axial Focus (mm)':>16} | {'Shift dx (mm)':>14} | {'OPL err (waves)':>16}")
    print("-" * 78)
    lam_mm = 550e-6  # 550 nm in mm
    opl0 = lens_opl_to_plane(0.0, n_green, x_paraxial, R1, R2, T)
    for h in (1.0, 4.0, 8.0, 12.0, 18.0, 25.0):
        xf, _ = trace_parallel_ray_biconvex(h, n_green, R1, R2, T)
        opl_h = lens_opl_to_plane(h, n_green, x_paraxial, R1, R2, T)
        wave_err = abs(opl_h - opl0) / lam_mm
        status = "OK (<1 wave)" if wave_err < 1.0 else "aberrated"
        print(f"{h:14.1f} | {xf:16.3f} | {xf - x_paraxial:14.3f} | {wave_err:9.2f} ({status})")
    print()

    # Chromatic aberration using BK7 dispersion (Red 656nm, Green 550nm, Violet 436nm)
    print("3. CHROMATIC ABERRATION (Different Indices n(lambda) -> Different Foci)")
    print("-" * 72)
    print(f"{'Color':>10} | {'Wavelength':>10} | {'Index n':>8} | {'Paraxial Focus (mm)':>20}")
    print("-" * 72)
    colors = [
        ("Red (C)", 656, 1.5143),
        ("Green (e)", 550, 1.5187),
        ("Blue (F)", 486, 1.5224),
        ("Violet (g)", 436, 1.5267),
    ]
    foci = {}
    for label, wl, n_c in colors:
        xf, _ = trace_parallel_ray_biconvex(1e-3, n_c, R1, R2, T)
        foci[label] = xf
        print(f"{label:>10} | {wl:7d} nm | {n_c:8.4f} | {xf:20.3f}")
    spread = foci["Red (C)"] - foci["Violet (g)"]
    print(f"   Longitudinal chromatic spread (Red - Violet) = {spread:.3f} mm")
    print()


def newtonian_conjugate_check() -> None:
    print("4. NEWTONIAN LENS LAW (x * x' = f^2) & MAGNIFICATION (y'/y = f/x = x'/f)")
    print("-" * 76)
    f = 50.0  # mm
    print(f"   Thin lens focal length f = {f:.1f} mm  (s = x + f, s' = x' + f)")
    print(f"{'s (mm)':>8} | {'s\' (mm)':>9} | {'x (mm)':>8} | {'x\' (mm)':>9} | {'x*x\'/f^2':>9} | {'Mag y\'/y':>9} | {'Image Type'}")
    print("-" * 76)
    for s in (200.0, 100.0, 75.0, 60.0, 40.0, 25.0):
        s_prime = 1.0 / (1.0 / f - 1.0 / s)
        x = s - f
        x_prime = s_prime - f
        ratio = (x * x_prime) / (f * f)
        mag = -s_prime / s
        kind = "Real, inverted" if s_prime > 0 else "Virtual, upright"
        assert math.isclose(ratio, 1.0, rel_tol=1e-9), "Newtonian identity failed!"
        print(f"{s:8.1f} | {s_prime:9.2f} | {x:8.1f} | {x_prime:9.2f} | {ratio:9.5f} | {mag:9.2f}x | {kind}")
    print()


def resolving_power_table() -> None:
    print("5. RESOLVING POWER LIMIT: D_min = lambda / (n * sin(theta))")
    print("-" * 76)
    print(f"{'Instrument Setup':<34} | {'lambda (nm)':>11} | {'NA = n sin(th)':>14} | {'D_min (nm)':>10}")
    print("-" * 76)
    setups = [
        ("Standard Air Objective (th=30°)", 550.0, 1.00 * math.sin(math.radians(30))),
        ("Wide Air Objective (th=60°)", 550.0, 1.00 * math.sin(math.radians(60))),
        ("Oil Immersion Green (n=1.52, 65°)", 550.0, 1.52 * math.sin(math.radians(65))),
        ("Oil Immersion Violet (n=1.52, 65°)", 405.0, 1.52 * math.sin(math.radians(65))),
        ("Deep-UV Lithography (193nm, Water)", 193.0, 1.44 * math.sin(math.radians(70))),
    ]
    for name, lam, na in setups:
        d_min = lam / na
        print(f"{name:<34} | {lam:11.1f} | {na:14.3f} | {d_min:10.1f}")
    # Telescope angular resolution check: theta_min ~ lambda / D
    lam_vis = 550e-9
    for label, diam in [("Human Eye (pupil 5 mm)", 0.005), ("Amateur Scope (20 cm)", 0.20), ("Hubble Space Telescope (2.4 m)", 2.4)]:
        ang_arcsec = (lam_vis / diam) * (180.0 / math.pi) * 3600.0
        print(f"   Telescope angular limit ({label}): {ang_arcsec:.3f} arcsec")
    print()


def main() -> None:
    print("=" * 78)
    print("GEOMETRICAL OPTICS — NUMERICAL RAY-TRACING & RESOLUTION LAB")
    print("=" * 78)
    paraxial_sagitta_table()
    spherical_and_chromatic_aberration()
    newtonian_conjugate_check()
    resolving_power_table()
    print("All optical self-checks passed cleanly.")


if __name__ == "__main__":
    main()
