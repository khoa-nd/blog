#!/usr/bin/env python3
"""
Day 30 Simulation Lab — Vol. I, Chapter 30: Diffraction
Pure standard-library numerical verification of:
  1. N-oscillator phasor polygon, 4/(9*pi^2) side lobe, and 2*pi*n*I0 area law (Eq. 30.3)
  2. Grating resolving power (Sodium D doublet, Rayleigh dip, Delta_nu = 1/T) (Eq. 30.9)
  3. Cornu's spiral & straight-edge shadow intensity (exact 1/4 edge & 1.37 overshoot) (Sec. 30-6)
  4. Oscillating charge sheet tapered-spiral integral -> velocity law (Eqs. 30.15-30.19)
"""
import cmath
import math


def n_oscillator_intensity(n: int, phi: float) -> float:
    """Exact Eq. (30.3): I / I0 = sin^2(n*phi/2) / sin^2(phi/2)."""
    half = 0.5 * phi
    denom = math.sin(half)
    if abs(denom) < 1e-12:
        return float(n * n)
    num = math.sin(0.5 * n * phi)
    return (num / denom) ** 2


def n_oscillator_direct_sum(n: int, phi: float) -> float:
    """Direct complex phasor polygon sum |sum_{k=0}^{n-1} e^{i*k*phi}|^2."""
    total = sum(cmath.exp(1j * k * phi) for k in range(n))
    return abs(total) ** 2


def simpson_integrate(fn, a: float, b: float, steps: int = 2000):
    """Composite Simpson's rule for real or complex functions."""
    if steps % 2 == 1:
        steps += 1
    h = (b - a) / steps
    acc = fn(a) + fn(b)
    for i in range(1, steps):
        w = 4.0 if i % 2 == 1 else 2.0
        acc += w * fn(a + i * h)
    return acc * (h / 3.0)


def fresnel_cs(v: float, steps: int = 800) -> tuple[float, float]:
    """Fresnel integrals C(v) and S(v) tracing Cornu's spiral."""
    if abs(v) < 1e-12:
        return 0.0, 0.0
    sign = 1.0 if v >= 0 else -1.0
    u_max = abs(v)
    c_val = simpson_integrate(lambda u: math.cos(0.5 * math.pi * u * u), 0.0, u_max, steps)
    s_val = simpson_integrate(lambda u: math.sin(0.5 * math.pi * u * u), 0.0, u_max, steps)
    return sign * c_val, sign * s_val


def straight_edge_intensity(v: float) -> float:
    """
    Normalized intensity I(v)/I_0 near a straight-edge shadow.
    v > 0: illuminated region; v = 0: geometrical shadow edge; v < 0: inside shadow.
    Full unobstructed chord from (-0.5, -0.5) to (+0.5, +0.5) has |chord|^2 = 2.
    """
    c_v, s_v = fresnel_cs(v, steps=600)
    dx = 0.5 + c_v
    dy = 0.5 + s_v
    return 0.5 * (dx * dx + dy * dy)


def run_lab() -> None:
    print("=" * 72)
    print("VOL. I, CHAPTER 30: DIFFRACTION — NUMERICAL VERIFICATION LAB")
    print("=" * 72)

    # 1. N-oscillator polygon, side lobe, and total area law
    print("\n[1] N-Oscillator Resultant & Side-Lobe Check (Eq. 30.3)")
    n = 60
    phi_zero = 2.0 * math.pi / n
    phi_side = 3.0 * math.pi / n
    i_max_formula = n_oscillator_intensity(n, 0.0)
    i_max_sum = n_oscillator_direct_sum(n, 0.0)
    i_zero = n_oscillator_intensity(n, phi_zero)
    i_side = n_oscillator_intensity(n, phi_side)
    asymptotic_ratio = 4.0 / (9.0 * math.pi * math.pi)
    area = simpson_integrate(lambda p: n_oscillator_intensity(n, p), 0.0, 2.0 * math.pi, steps=4000)

    print(f"  n = {n} equal oscillators:")
    print(f"  Peak at phi=0          : formula = {i_max_formula:.2f}, polygon sum = {i_max_sum:.2f} (n^2 = {n*n})")
    print(f"  First null (phi=2pi/n) : I/I0    = {i_zero:.3e} (polygon closes into a full circle)")
    print(f"  First side lobe (3pi/n): I/I_max = {i_side / i_max_formula:.5f}  vs. 4/(9*pi^2) = {asymptotic_ratio:.5f}")
    print(f"  Area int_0^(2pi) I dphi: numeric = {area:.4f}  vs. 2*pi*n*I0 = {2*math.pi*n:.4f}")

    # 2. Diffraction grating resolving power (Sodium D doublet)
    print("\n[2] Grating Resolving Power & Time-Bandwidth Equivalence (Eq. 30.9)")
    lam1, lam2 = 589.0e-9, 589.6e-9  # Sodium D2 / D1 lines (meters)
    d_lam = lam2 - lam1
    r_needed = lam1 / d_lam
    m = 1
    n_lines = int(round(r_needed / m))
    c_light = 2.99792458e8
    # At Rayleigh criterion, Delta = m * n * lam1 => extreme path delay T = Delta / c
    t_extreme = (m * n_lines * lam1) / c_light
    delta_nu = c_light * d_lam / (lam1 * lam2)
    # Check Rayleigh midpoint dip for two equal sinc^2 patterns separated by Phi = 2*pi
    sinc2 = lambda x: 1.0 if abs(x) < 1e-12 else (math.sin(x) / x) ** 2
    peak_combined = sinc2(0.0) + sinc2(math.pi)
    mid_combined = sinc2(0.5 * math.pi) + sinc2(-0.5 * math.pi)
    print(f"  Sodium D doublet       : lam1 = {lam1*1e9:.1f} nm, lam2 = {lam2*1e9:.1f} nm")
    print(f"  Required R = lam/d_lam : {r_needed:.1f} -> m*n = {m} * {n_lines} rulings")
    print(f"  Rayleigh dip ratio     : midpoint / peak = {mid_combined / peak_combined:.4f} (8/pi^2 = {8/math.pi**2:.4f})")
    print(f"  Universal law d_nu*T   : d_nu = {delta_nu/1e11:.3f}e11 Hz, 1/T = {(1/t_extreme)/1e11:.3f}e11 Hz, product = {delta_nu*t_extreme:.4f}")

    # 3. Cornu's spiral & straight-edge diffraction
    print("\n[3] Cornu's Spiral & Straight-Edge Shadow Profile (Sec. 30-6)")
    samples = [(-2.0, "Deep shadow"), (-1.0, "Shadow"), (0.0, "Geometric edge"),
               (1.217, "First bright overshoot"), (1.873, "First bright trough"), (3.5, "Far bright")]
    for v, label in samples:
        c_v, s_v = fresnel_cs(v)
        iv = straight_edge_intensity(v)
        print(f"  v = {v:+6.3f} ({label:<22}): C={c_v:+.4f}, S={s_v:+.4f} -> I/I0 = {iv:.4f}")

    # 4. Oscillating charge plane spiral integral (Eqs. 30.15-30.19)
    print("\n[4] Oscillating Charge Sheet: Tapered Spiral Convergence (Eqs. 30.15-30.19)")
    k = 2.0 * math.pi  # lambda = 1.0 unit
    z = 2.35           # arbitrary observation height z
    exact_center = (1.0 / (1j * k)) * cmath.exp(-1j * k * z)
    print(f"  Exact spiral center (1/(ik))*e^(-ikz) = {exact_center.real:+.5f} {exact_center.imag:+.5f}j  (|A| = {abs(exact_center):.5f})")
    for gamma in (0.20, 0.05, 0.01):
        r_max = z + 14.0 / gamma
        steps = max(4000, int((r_max - z) * 40))
        num_int = simpson_integrate(
            lambda r: math.exp(-gamma * (r - z)) * cmath.exp(-1j * k * r),
            z,
            r_max,
            steps=steps,
        )
        err = abs(num_int - exact_center)
        phase_lag_deg = math.degrees(cmath.phase(num_int / cmath.exp(-1j * k * z)))
        print(f"  taper gamma={gamma:.2f}: numeric = {num_int.real:+.5f} {num_int.imag:+.5f}j  err = {err:.5f}  phase shift = {phase_lag_deg:+.2f} deg")
    print("  -> As taper -> 0+, integral locks to -i/(k) * e^(-ikz): 90 deg lag turns")
    print("     charge acceleration (-w^2 x0) into retarded velocity (i*w*x0) with NO 1/z decay!")


if __name__ == "__main__":
    run_lab()
