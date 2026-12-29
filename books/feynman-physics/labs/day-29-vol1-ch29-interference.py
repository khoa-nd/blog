#!/usr/bin/env python3
"""
Day 29 Physics Lab — Interference (Vol. I, Ch. 29)
Standard-library verification of:
  1. Retarded wave snapshot reversal, k = omega/c, and cone energy-flux invariance (Secs. 29-1..29-3)
  2. Two-dipole radio beaming: Hawaii broadside, Alberta end-fire, and lambda/4 cardioid (Sec. 29-4)
  3. 2-dipole (10*lambda) vs. 6-dipole (2*lambda spacing) array & grating-lobe elimination (Figs. 29-7, 29-8)
  4. Three-way verification of wave addition: time series, rotating vectors, complex algebra & Eq. (29.16)
"""

import cmath
import math


def experiment_1_wave_and_cone():
    print("=" * 72)
    print("EXPERIMENT 1: Retarded Snapshot Reversal & Cone Energy Flux (Secs. 29-1..3)")
    print("=" * 72)
    c = 3.0e8
    freq = 3.0e8  # 300 MHz -> lambda = 1.0 m
    lam = c / freq
    omega = 2.0 * math.pi * freq
    k = 2.0 * math.pi / lam
    print(f"Wave constants: nu = {freq/1e6:.1f} MHz, lambda = {lam:.3f} m")
    print(f"Check k = omega/c: k = {k:.6f} rad/m, omega/c = {omega/c:.6f} rad/m (err = {abs(k - omega/c):.2e})")

    # Asymmetric acceleration pulse a(tau): fast rise (0..1 ns), slow exponential tail (1..6 ns)
    def accel_pulse(tau_ns):
        if tau_ns < 0.0:
            return 0.0
        if tau_ns < 1.0:
            return tau_ns
        return math.exp(-(tau_ns - 1.0) / 1.5)

    # Snapshot at t = 10 ns: leading edge is at r = c*t = 3.0 m, peak (tau=1 ns) is at r = 2.7 m,
    # slow tail (tau=4 ns) is closer to source at r = 1.8 m -> spatially REVERSED!
    t_ns = 10.0
    r_samples = [1.5, 1.8, 2.4, 2.7, 2.85, 3.0, 3.15]
    print("\nSnapshot at t = 10 ns (1/r ignored, showing spatial reversal of a(t - r/c)):")
    for r in r_samples:
        tau_ns = t_ns - (r / c) * 1e9
        val = accel_pulse(tau_ns)
        bar = "#" * int(round(val * 24))
        print(f"  r = {r:4.2f} m  (retarded tau = {tau_ns:5.2f} ns) -> E_rel = {val:5.3f} | {bar}")

    # Cone energy flux: I(r) = I0 / r^2, Area(r) = Omega * r^2 => Power = I(r) * Area(r) = const
    solid_angle = 0.05  # steradians
    e_ref = 10.0  # V/m at r = 1 m
    print("\nCone energy flux invariance (E ~ 1/r, I ~ E^2 ~ 1/r^2, Area ~ r^2):")
    fluxes = []
    for r in (1.0, 10.0, 100.0, 1000.0):
        e_field = e_ref / r
        intensity = e_field ** 2
        area = solid_angle * (r ** 2)
        flux = intensity * area
        fluxes.append(flux)
        print(f"  r = {r:6.1f} m -> E = {e_field:8.4f}, I ~ E^2 = {intensity:10.6f}, Area = {area:8.2f} -> Flux = {flux:.6f}")
    assert max(fluxes) - min(fluxes) < 1e-12


def two_dipole_intensity(theta_deg, d_over_lam, alpha_rad):
    """Eqs. (29.16)-(29.17) for equal unit-amplitude dipoles: I/I0 = 2 + 2 cos(alpha + 2*pi*(d/lam)*sin(theta))."""
    phi = alpha_rad + 2.0 * math.pi * d_over_lam * math.sin(math.radians(theta_deg))
    return 2.0 + 2.0 * math.cos(phi)


def experiment_2_two_dipole_beaming():
    print("\n" + "=" * 72)
    print("EXPERIMENT 2: Two-Dipole Radio Beaming & Asymmetric Cardioid (Sec. 29-4)")
    print("=" * 72)
    configs = [
        ("Fig. 29-5a: Hawaii Broadside  (d=0.50*lam, alpha=0 deg)", 0.5, 0.0),
        ("Fig. 29-5b: Alberta End-Fire  (d=0.50*lam, alpha=180 deg)", 0.5, math.pi),
        ("Fig. 29-6 : One-Way Cardioid  (d=0.25*lam, alpha=-90 deg)", 0.25, -math.pi / 2.0),
    ]
    angles = [(-90, "S (Easter Isl.)"), (0, "W/E (Hawaii)"), (30, "30 deg"), (90, "N (Alberta)")]
    for label, d_lam, alpha in configs:
        print(f"\n{label}:")
        row = []
        for deg, name in angles:
            val = two_dipole_intensity(deg, d_lam, alpha)
            row.append(f"{name}: {val:5.3f}")
        print("  " + " | ".join(row))
    # Verify exact benchmark values from Sec. 29-4 and 29-5
    assert abs(two_dipole_intensity(0, 0.5, 0.0) - 4.0) < 1e-12
    assert abs(two_dipole_intensity(30, 0.5, 0.0) - 2.0) < 1e-12
    assert abs(two_dipole_intensity(90, 0.5, 0.0) - 0.0) < 1e-12
    assert abs(two_dipole_intensity(30, 0.5, math.pi) - 2.0) < 1e-12
    assert abs(two_dipole_intensity(90, 0.25, -math.pi / 2.0) - 4.0) < 1e-12
    assert abs(two_dipole_intensity(-90, 0.25, -math.pi / 2.0) - 0.0) < 1e-12
    assert abs(two_dipole_intensity(0, 0.25, -math.pi / 2.0) - 2.0) < 1e-12


def n_dipole_intensity(theta_deg, n_antennas, spacing_lam, alpha_step=0.0):
    """Exact complex sum |sum_{m=0}^{N-1} exp(i * m * (alpha_step + 2*pi*spacing*sin(theta)))|^2."""
    dphi = alpha_step + 2.0 * math.pi * spacing_lam * math.sin(math.radians(theta_deg))
    total = sum(cmath.exp(1j * m * dphi) for m in range(n_antennas))
    return abs(total) ** 2


def experiment_3_multidipole_and_grating_lobes():
    print("\n" + "=" * 72)
    print("EXPERIMENT 3: 2-Dipole (10*lam) vs. 6-Dipole (2*lam) & Grating Lobes")
    print("=" * 72)
    first_null_2 = math.degrees(math.asin(0.5 / 10.0))
    first_side_2 = math.degrees(math.asin(1.0 / 10.0))
    print(f"2 dipoles at 10*lam (Fig. 29-7): peak(0 deg) = {n_dipole_intensity(0, 2, 10.0):.2f}")
    print(f"  First null at theta = {first_null_2:.3f} deg -> I = {n_dipole_intensity(first_null_2, 2, 10.0):.2e}")
    print(f"  Full-strength side lobe at theta = {first_side_2:.3f} deg -> I = {n_dipole_intensity(first_side_2, 2, 10.0):.2f} (100% of peak!)")

    # 6 dipoles spaced every 2*lam (total aperture still 10*lam, Fig. 29-8)
    first_null_6 = math.degrees(math.asin(1.0 / (6 * 2.0)))
    grating_lobe_6 = math.degrees(math.asin(1.0 / 2.0))
    # Scan minor lobes between first null and 25 deg
    max_minor = max(
        n_dipole_intensity(deg / 10.0, 6, 2.0)
        for deg in range(int(first_null_6 * 10) + 1, 250)
    )
    print(f"\n6 dipoles every 2*lam (total span 10*lam, Fig. 29-8):")
    print(f"  Main beam at 0 deg      -> I = {n_dipole_intensity(0.0, 6, 2.0):.2f} (= 6^2 = 36)")
    print(f"  First null at {first_null_6:.3f} deg -> I = {n_dipole_intensity(first_null_6, 6, 2.0):.2e}")
    print(f"  Largest minor lobe (<25 deg) -> I = {max_minor:.3f} ({100*max_minor/36:.2f}% of peak)")
    print(f"  GRATING LOBE at {grating_lobe_6:.2f} deg -> I = {n_dipole_intensity(grating_lobe_6, 6, 2.0):.2f} (all 6 in phase again!)")

    # Eliminate grating lobes: keep spacing d < lambda (e.g., 13 dipoles every 0.85*lam, span 10.2*lam)
    n_dense, d_dense = 13, 0.85
    peak_dense = n_dipole_intensity(0.0, n_dense, d_dense)
    first_null_dense = math.degrees(math.asin(1.0 / (n_dense * d_dense)))
    max_off_axis = max(
        n_dipole_intensity(deg / 10.0, n_dense, d_dense)
        for deg in range(int(first_null_dense * 10) + 1, 901)
    )
    print(f"\n13 dipoles every 0.85*lam (< 1*lam, span 10.2*lam):")
    print(f"  Main beam = {peak_dense:.1f}, max side lobe across ALL 5..90 deg = {max_off_axis:.3f} ({100*max_off_axis/peak_dense:.2f}% of peak) -> NO grating lobes!")
    assert abs(n_dipole_intensity(30.0, 6, 2.0) - 36.0) < 1e-10
    assert max_off_axis < 0.06 * peak_dense


def experiment_4_phasor_and_complex_algebra():
    print("\n" + "=" * 72)
    print("EXPERIMENT 4: Three-Way Wave Addition Verification (Sec. 29-5, Eq. 29.16)")
    print("=" * 72)
    a1, a2 = 3.0, 5.0
    phi1, phi2 = math.radians(25.0), math.radians(110.0)

    # Method 1: Brute-force time-series peak over one cycle
    n_steps = 20000
    peak_time = max(
        abs(a1 * math.cos(2 * math.pi * i / n_steps + phi1) + a2 * math.cos(2 * math.pi * i / n_steps + phi2))
        for i in range(n_steps)
    )

    # Method 2: Geometrical vector (parallelogram) addition
    rx = a1 * math.cos(phi1) + a2 * math.cos(phi2)
    ry = a1 * math.sin(phi1) + a2 * math.sin(phi2)
    ar_geom = math.hypot(rx, ry)
    phir_geom = math.degrees(math.atan2(ry, rx))

    # Method 3: Complex numbers R_hat = A1*e^(i*phi1) + A2*e^(i*phi2)
    z = a1 * cmath.exp(1j * phi1) + a2 * cmath.exp(1j * phi2)
    ar_sq_complex = (z * z.conjugate()).real
    ar_complex = math.sqrt(ar_sq_complex)

    # Method 4: Closed-form Eq. (29.16)
    ar_sq_eq = a1 ** 2 + a2 ** 2 + 2.0 * a1 * a2 * math.cos(phi2 - phi1)
    ar_eq = math.sqrt(ar_sq_eq)
    interference_term = 2.0 * a1 * a2 * math.cos(phi2 - phi1)

    print(f"Inputs: A1 = {a1}, phi1 = 25 deg | A2 = {a2}, phi2 = 110 deg (delta_phi = 85 deg)")
    print(f"  Time-series peak A_R   = {peak_time:.8f}")
    print(f"  Vector sum A_R         = {ar_geom:.8f}  (resultant phase = {phir_geom:.3f} deg)")
    print(f"  Complex |R_hat|        = {ar_complex:.8f}  (|R_hat|^2 = {ar_sq_complex:.8f})")
    print(f"  Eq. (29.16) sqrt(...)  = {ar_eq:.8f}  (A1^2+A2^2 = {a1**2+a2**2:.2f}, interference term = {interference_term:+.4f})")
    assert abs(ar_geom - ar_complex) < 1e-12
    assert abs(ar_complex - ar_eq) < 1e-12
    assert abs(peak_time - ar_eq) < 1e-6
    print("\nAll four interference verifications passed cleanly.")


if __name__ == "__main__":
    experiment_1_wave_and_cone()
    experiment_2_two_dipole_beaming()
    experiment_3_multidipole_and_grating_lobes()
    experiment_4_phasor_and_complex_algebra()
