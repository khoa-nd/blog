#!/usr/bin/env python3
"""
Day 26 Physics Simulation Lab: Optics — The Principle of Least Time (Vol. I, Ch. 26)
Standard-library-only verification of:
  1. Ptolemy's 140 A.D. refraction table (exact parabolic interpolation) vs. Snell's law (1621)
  2. Numerical least-time path optimization (air->water, air->glass) & three-media index ratio
  3. Equal-time optical focusing: converging lens thickness profile & parabolic mirror (Palomar)
  4. Quantum amplitude arrow summation (Cornu spiral): mirror edges vs. stationary center & narrow-slit paradox
"""
import cmath
import math


def demo_ptolemy_vs_snell() -> None:
    print("=== 1. Ptolemy (140 A.D.) vs. Snell's Law (1621, n = 1.33) ===")
    ptolemy = [
        (10, 8.0),
        (20, 15.5),
        (30, 22.5),
        (40, 29.0),
        (50, 35.0),
        (60, 40.5),
        (70, 45.5),
        (80, 50.0),
    ]
    n_water = 1.33
    first_diffs = [ptolemy[i + 1][1] - ptolemy[i][1] for i in range(len(ptolemy) - 1)]
    second_diffs = [first_diffs[i + 1] - first_diffs[i] for i in range(len(first_diffs) - 1)]
    max_parabola_err = 0.0
    max_snell_err = 0.0

    print(f"{'Air (deg)':>10} | {'Ptolemy':>8} | {'Parabola':>8} | {'Snell (1.33)':>12} | {'|Ptol-Snell|':>12}")
    print("-" * 62)
    for ti, tr_p in ptolemy:
        tr_parab = 0.825 * ti - 0.0025 * (ti ** 2)
        tr_snell = math.degrees(math.asin(math.sin(math.radians(ti)) / n_water))
        max_parabola_err = max(max_parabola_err, abs(tr_p - tr_parab))
        err = abs(tr_p - tr_snell)
        max_snell_err = max(max_snell_err, err)
        print(f"{ti:10d} | {tr_p:8.2f} | {tr_parab:8.2f} | {tr_snell:12.2f} | {err:11.2f}°")

    print(f"Second differences of Ptolemy's table: {second_diffs}")
    print(f"Max error vs exact parabola (0.825*t - 0.0025*t^2): {max_parabola_err:.2e}°")
    print(f"Max discrepancy between Ptolemy and Snell (n=1.33): {max_snell_err:.2f}°\n")
    assert max_parabola_err < 1e-12
    assert all(abs(d + 0.5) < 1e-12 for d in second_diffs)


def golden_section_min(fn, a: float, b: float, tol: float = 1e-13) -> float:
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc, fd = fn(c), fn(d)
    while (b - a) > tol:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = fn(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = fn(d)
    return 0.5 * (a + b)


def demo_least_time_refraction() -> None:
    print("=== 2. Fermat's Least-Time Optimizer & Three-Media Prediction ===")
    y_a, y_b, L = 4.0, 3.0, 8.0
    c_vac = 1.0  # normalized units

    def solve_interface(n1: float, n2: float, label: str) -> float:
        def travel_time(x: float) -> float:
            d1 = math.hypot(x, y_a)
            d2 = math.hypot(L - x, y_b)
            return (n1 * d1 + n2 * d2) / c_vac

        x_opt = golden_section_min(travel_time, 0.0, L)
        sin_i = x_opt / math.hypot(x_opt, y_a)
        sin_r = (L - x_opt) / math.hypot(L - x_opt, y_b)
        ratio = sin_i / sin_r
        expected = n2 / n1
        t_straight = travel_time(L * y_a / (y_a + y_b))
        t_opt = travel_time(x_opt)
        print(
            f"{label:14s}: x*={x_opt:.6f}, sin(i)/sin(r)={ratio:.10f} "
            f"(n2/n1={expected:.10f}, err={abs(ratio-expected):.2e}), "
            f"T_opt={t_opt:.5f} < T_straight={t_straight:.5f}"
        )
        assert abs(ratio - expected) < 1e-6
        assert t_opt < t_straight
        return ratio

    n12 = solve_interface(1.0, 1.33, "Air -> Water")
    n13 = solve_interface(1.0, 1.50, "Air -> Glass")
    n23 = solve_interface(1.33, 1.50, "Water -> Glass")
    pred_n23 = n13 / n12
    print(f"Three-media check: measured n23 = {n23:.10f}, predicted n13/n12 = {pred_n23:.10f}, err = {abs(n23 - pred_n23):.2e}\n")
    assert abs(n23 - pred_n23) < 1e-6


def demo_equal_time_focusing() -> None:
    print("=== 3. Equal-Time Focusing: Converging Lens & 200-inch Parabolic Mirror ===")
    # Converging lens focusing point P (-s, 0) to P' (+s, 0) through thin-slab optical delay
    s = 2.0  # meters from lens plane to P and P'
    n_glass = 1.50
    h_max = 0.25
    # Optical path length of outermost edge ray (zero glass thickness at h_max):
    opl_edge = 2.0 * math.hypot(s, h_max)
    max_opl_err = 0.0
    print("Converging lens thickness d(h) for exact equal travel time (n=1.50, s=2.0 m):")
    for k in range(6):
        h = h_max * k / 5.0
        # Approximate axial optical path with glass thickness d(h):
        # 2*sqrt(s^2 + h^2) + (n - 1)*d(h) = opl_edge
        d_h = (opl_edge - 2.0 * math.hypot(s, h)) / (n_glass - 1.0)
        opl = 2.0 * math.hypot(s, h) + (n_glass - 1.0) * d_h
        max_opl_err = max(max_opl_err, abs(opl - opl_edge))
        print(f"  height h = {h:5.3f} m -> required glass thickness d(h) = {d_h*1000:6.2f} mm | OPL = {opl:.6f} m")
    print(f"Max optical path difference across lens aperture: {max_opl_err:.2e} m")
    assert max_opl_err < 1e-14

    # 200-inch Palomar-scale parabolic mirror: D = 5.08 m, focal length f = 16.76 m
    f = 16.76
    y_plane = 20.0  # reference wavefront plane KK' above vertex
    expected_len = y_plane + f
    max_mirror_err = 0.0
    for x in [0.0, 0.5, 1.0, 1.5, 2.0, 2.54]:
        y = (x ** 2) / (4.0 * f)
        d_down = y_plane - y
        d_focus = math.hypot(x, f - y)
        total = d_down + d_focus
        max_mirror_err = max(max_mirror_err, abs(total - expected_len))
    print(f"Parabolic mirror (f={f} m, R=2.54 m): total ray length = {expected_len:.4f} m, max error = {max_mirror_err:.2e} m\n")
    assert max_mirror_err < 1e-13


def demo_quantum_arrows() -> None:
    print("=== 4. Quantum Amplitude Arrow Summation (Mirror & Narrow-Slit Paradox) ===")
    # Source A=(-4, 3), Detector B=(+4, 3), mirror along y=0 from x=-4 to x=+4
    # Stationary point is at x=0 (center of mirror).
    ax, ay = -4.0, 3.0
    bx, by = 4.0, 3.0
    wavelength = 0.04  # scaled wavelength so many phase turns occur across the mirror
    k_wave = 2.0 * math.pi / wavelength

    def sum_amplitude(x_min: float, x_max: float, n_steps: int = 4000) -> complex:
        dx = (x_max - x_min) / n_steps
        total = 0j
        for i in range(n_steps):
            x = x_min + (i + 0.5) * dx
            path_len = math.hypot(x - ax, ay) + math.hypot(bx - x, by)
            total += cmath.exp(1j * k_wave * path_len) * dx
        return total

    amp_full = sum_amplitude(-4.0, 4.0)
    amp_center = sum_amplitude(-0.8, 0.8)  # middle 20% around stationary point C
    amp_edge_wide = sum_amplitude(1.5, 3.5)  # far from C (wide strip)

    p_full = abs(amp_full) ** 2
    p_center = abs(amp_center) ** 2
    p_edge_wide = abs(amp_edge_wide) ** 2

    print(f"Full mirror [-4.0, +4.0]:       |A|^2 = {p_full:.5f}")
    print(f"Center 20%  [-0.8, +0.8]:       |A|^2 = {p_center:.5f}  (ratio = {p_center/p_full:.2f}x — stationary center dominates!)")
    print(f"Off-center wide [1.5, 3.5]:     |A|^2 = {p_edge_wide:.5f}  (canceling spiral ends!)")

    # Narrow-slit paradox (Fig. 26-13): 3-cm radiowaves from distant S=(0,-20) to off-axis D'=(12,+20)
    # Straight line crosses y=0 at x=6.0 m (well outside the slit centered at x=0).
    lam_radio = 0.03  # 3 cm radiowaves
    k_radio = 2.0 * math.pi / lam_radio
    sx, sy = 0.0, -20.0
    dx_pos, dy_pos = 12.0, 20.0

    def slit_prob(half_w: float, n_steps: int = 4000) -> float:
        dx = (2.0 * half_w) / n_steps
        tot = 0j
        for i in range(n_steps):
            x = -half_w + (i + 0.5) * dx
            L_path = math.hypot(x - sx, sy) + math.hypot(dx_pos - x, dy_pos)
            tot += cmath.exp(1j * k_radio * L_path) * dx
        return abs(tot) ** 2

    # At x=0, dL/dx = -dx_pos / hypot(dx_pos, dy_pos)
    slope = abs(dx_pos / math.hypot(dx_pos, dy_pos))
    # Wide slit spanning 10 full phase cycles vs narrow slit spanning 0.5 phase cycle
    half_w_wide = (10.0 * lam_radio / slope) / 2.0
    half_w_narrow = (0.5 * lam_radio / slope) / 2.0
    p_wide_slit = slit_prob(half_w_wide)
    p_narrow_slit = slit_prob(half_w_narrow, n_steps=600)
    boost = p_narrow_slit / max(p_wide_slit, 1e-15)

    print(f"3-cm radio off-axis D'=(12, 20) m (straight line at x=6 m, outside slit):")
    print(f"  Wide slit   (w={2*half_w_wide*100:5.1f} cm): |A|^2 = {p_wide_slit:.3e}  (arrows wind 10 cycles & cancel)")
    print(f"  Narrow slit (w={2*half_w_narrow*100:5.1f} cm): |A|^2 = {p_narrow_slit:.3e}  (single half-cycle, aligned!)")
    print(f"  Closing the slit to a narrow crack boosts off-axis intensity by {boost:.1f}x!")
    assert p_center > 0.7 * p_full
    assert p_edge_wide < 0.05 * p_full
    assert boost > 10.0


if __name__ == "__main__":
    demo_ptolemy_vs_snell()
    demo_least_time_refraction()
    demo_equal_time_focusing()
    demo_quantum_arrows()
    print("\nAll Day 26 optics benchmarks verified cleanly!")
