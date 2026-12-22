#!/usr/bin/env python3
"""
Day 22 — Vol. I, Ch. 22: Algebra — Interactive Simulation Lab
=============================================================
Reconstructs logarithms, the natural base e, complex imaginary powers 10^(i*s),
the algebraic discovery of pi/2, and Euler's formula e^(i*theta) = cos(theta) + i*sin(theta)
purely from integer arithmetic and ten successive square roots of 10.

Standard library only (math, cmath). Run with:
    python3 day-22-vol1-ch22-algebra.py
"""
import cmath
import math


def heron_sqrt(value: float, iterations: int = 20) -> float:
    """Compute sqrt(value) via Heron's averaging method (Ch. 22 Footnote 1)."""
    guess = value / 2.0 if value > 1.0 else 1.0
    for _ in range(iterations):
        guess = 0.5 * (guess + value / guess)
    return guess


def build_sqrt_table(levels: int = 10) -> list[tuple[int, float, float, float]]:
    """
    Build Table 22-1: ten successive square roots of 10.
    Returns rows of (k, s = 1/2^k, val = 10^s, excess_ratio = (10^s - 1)/s).
    """
    rows = []
    val = 10.0
    for k in range(0, levels + 1):
        s = 1.0 / (2 ** k)
        excess_ratio = (val - 1.0) / s
        rows.append((k, s, val, excess_ratio))
        val = heron_sqrt(val)
    return rows


def extrapolate_ln10(rows: list[tuple[int, float, float, float]]) -> float:
    """
    Estimate lim_{s->0} (10^s - 1)/s using the geometric halving of successive
    differences (the lecture's "only 26 more to go" trick).
    """
    last_ratio = rows[-1][3]
    prev_ratio = rows[-2][3]
    last_diff = prev_ratio - last_ratio
    # Sum of geometric tail (1/2 + 1/4 + 1/8 + ...) * last_diff = last_diff
    return last_ratio - last_diff


def log10_via_table(x: float, rows: list[tuple[int, float, float, float]], ln10_est: float) -> tuple[float, list[int], float]:
    """
    Compute log10(x) for x in [1, 10) using only Table 22-1 (k = 1..10)
    plus the linear infinitesimal tail 10^(delta/1024) ~ 1 + ln10 * delta/1024.
    """
    rem = x
    used_units = []  # units of 1/1024
    denom = 2 ** (len(rows) - 1)  # 1024
    for k, _s, val, _ratio in rows[1:]:
        if rem >= val:
            rem /= val
            used_units.append(denom // (2 ** k))
    # Linear tail: rem ~ 1 + ln10_est * (delta / 1024)
    delta = (rem - 1.0) * denom / ln10_est
    log_val = (sum(used_units) + delta) / denom
    return log_val, used_units, delta


def pow10_via_table(p: float, rows: list[tuple[int, float, float, float]], ln10_est: float) -> float:
    """Compute 10^p for p in [0, 1) by binary decomposition in 1024ths."""
    denom = 2 ** (len(rows) - 1)
    units_left = p * denom
    prod = 1.0
    for k, _s, val, _ratio in rows[1:]:
        step = denom // (2 ** k)
        if units_left >= step:
            prod *= val
            units_left -= step
    # Remainder units_left < 1
    prod *= 1.0 + ln10_est * (units_left / denom)
    return prod


def build_imag_square_table(ln10_est: float, levels: int = 10) -> list[tuple[int, complex]]:
    """
    Build Table 22-3: reverse the square-root ladder by starting at
    10^(i/1024) ~ 1 + i * ln10 / 1024 and squaring repeatedly.
    Returns list of (m, z) where z ~ 10^(i * m / 1024) for m = 1, 2, 4, ..., 1024.
    """
    denom = 2 ** levels
    z = complex(1.0, ln10_est / denom)
    table = []
    for j in range(levels + 1):
        m = 2 ** j
        table.append((m, z))
        z = z * z
    return table


def solve_log10_i(imag_table: list[tuple[int, complex]], ln10_est: float) -> float:
    """
    Reproduce the lecture's greedy rotation to drive the real part of 10^(i*s) to 0
    (reaching +i) using conjugate multiplication for overshoot corrections.
    Returns s such that 10^(i*s) = i, so log10(i) = i*s.
    """
    denom = imag_table[-1][0]  # 1024
    # Start near +i by greedily multiplying/dividing by table powers of 2
    current = complex(1.0, 0.0)
    total_units = 0.0

    for m, z in reversed(imag_table[:-1]):  # 512, 256, 128, ..., 1
        # Try multiplying by z (advance angle) or by conj(z) (retreat angle)
        cand_add = current * z
        cand_sub = current * z.conjugate()
        # Goal: maximize imaginary part while driving real part -> 0 (target = 0 + 1j)
        if abs(cand_add - 1j) < abs(current - 1j):
            current = cand_add
            total_units += m
        elif abs(cand_sub - 1j) < abs(current - 1j):
            current = cand_sub
            total_units -= m

    # Linear tail: current ~ i * (1 - i * eps) = eps + i => residual angle = current.real
    # Since 10^(i*delta/1024) rotates by ln10 * delta / 1024:
    delta = (current.real / current.imag) * denom / ln10_est
    total_units += delta
    return total_units / denom


def main() -> None:
    print("=== PART 1: TABLE 22-1 — TEN SUCCESSIVE SQUARE ROOTS OF 10 ===")
    rows = build_sqrt_table(10)
    print(f"{'k':>2} | {'s = 1/2^k':>10} | {'10^s':>12} | {'(10^s - 1)/s':>13}")
    print("-" * 47)
    for k, s, val, ratio in rows:
        print(f"{k:>2} | {s:>10.6f} | {val:>12.7f} | {ratio:>13.6f}")

    ln10_est = extrapolate_ln10(rows)
    print(f"\nExtrapolated ln(10) from table tail : {ln10_est:.6f}")
    print(f"Exact math.log(10)                  : {math.log(10):.6f}")
    print(f"Relative error                      : {abs(ln10_est - math.log(10)) / math.log(10):.3e}")

    print("\n=== PART 2: BRIGGS LOGARITHMS & DISCOVERING NATURAL BASE e ===")
    for target in (2.0, 3.0, 5.0, 7.0):
        est, units, delta = log10_via_table(target, rows, ln10_est)
        exact = math.log10(target)
        u_str = " + ".join(str(u) for u in units)
        print(
            f"log10({target:.0f}) = ({u_str} + {delta:.3f}) / 1024 = {est:.6f} "
            f"(exact: {exact:.6f}, err: {abs(est - exact):.2e})"
        )

    e_est = pow10_via_table(1.0 / ln10_est, rows, ln10_est)
    print(f"\nNatural base e = 10^(1/ln10) via table : {e_est:.6f}")
    print(f"Exact math.e                           : {math.e:.6f}")
    print(f"Relative error                         : {abs(e_est - math.e) / math.e:.3e}")

    print("\n=== PART 3: TABLE 22-3 — IMAGINARY POWERS 10^(i*m/1024) ===")
    imag_table = build_imag_square_table(ln10_est, 10)
    print(f"{'m/1024':>9} | {'Real x':>10} | {'Imag y':>10} | {'x^2 + y^2':>10}")
    print("-" * 49)
    for m, z in imag_table:
        print(f"{m:>4}/1024 | {z.real:>10.6f} | {z.imag:>10.6f} | {z.real**2 + z.imag**2:>10.6f}")

    s_i = solve_log10_i(imag_table, ln10_est)
    alg_pi_over_2 = ln10_est * s_i
    print(f"\nSolved log10(i) / i              = {s_i:.6f}  (exact pi/(2 ln 10) = {math.pi / (2 * math.log(10)):.6f})")
    print(f"Algebraic pi/2 = ln(10) * s_i    = {alg_pi_over_2:.6f}  (exact pi/2        = {math.pi / 2:.6f})")
    print(f"Algebraic pi   = 2 * ln(10)*s_i  = {2 * alg_pi_over_2:.6f}  (exact pi          = {math.pi:.6f})")

    print("\n=== PART 4: EULER'S JEWEL & ALGEBRAIC CLOSURE CHECKS ===")
    for label, theta in [("0", 0.0), ("pi/4", math.pi / 4), ("pi/2", math.pi / 2), ("pi", math.pi), ("2*pi", 2 * math.pi)]:
        lhs = cmath.exp(1j * theta)
        rhs = complex(math.cos(theta), math.sin(theta))
        diff = abs(lhs - rhs)
        print(f"theta = {label:>4} : e^(i*theta) = {lhs.real:+.5f} {lhs.imag:+.5f}i  |diff| = {diff:.2e}")

    # Closure examples mentioned in Sec. 22-5: sqrt(i) and i^i
    sqrt_i = cmath.exp(1j * math.pi / 4)
    i_to_i = (1j) ** (1j)
    print(f"\nsqrt(i) = e^(i*pi/4) = {sqrt_i.real:.6f} + {sqrt_i.imag:.6f}i  (check: (sqrt_i)^2 = {(sqrt_i**2).real:+.1e} {(sqrt_i**2).imag:+.6f}i)")
    print(f"i^i     = (e^(i*pi/2))^i = e^(-pi/2) = {i_to_i.real:.6f} {i_to_i.imag:+.1e}i  (purely REAL!)")


if __name__ == "__main__":
    main()
