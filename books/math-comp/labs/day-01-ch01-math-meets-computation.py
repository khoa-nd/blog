#!/usr/bin/env python3
"""
Day 01 Hands-On Lab: On the Interactions of Math and Computation
Companion to Avi Wigderson's *Mathematics and Computation* (Ch. 1, Sec. 1.1).

Two real-world experiments you can run locally (standard library only):
  1. The 1,000-Digit Lock Paradox (Factoring vs. Multiplying):
     Measure how fast Python multiplies two primes vs. how rapidly trial
     division explodes as digit count grows.
  2. Gauss's 1805 Asteroid Trick (Naive DFT vs. Fast Fourier Transform):
     Compare O(N^2) brute-force frequency analysis against O(N log N)
     recursive FFT on a multi-tone signal.
"""

import cmath
import math
import random
import time


def is_probable_prime(n: int, k: int = 12) -> bool:
    """Miller-Rabin primality test (fast probabilistic check)."""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29):
        if n == p:
            return True
        if n % p == 0:
            return False
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(k):
        a = random.randrange(2, n - 1)
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def random_prime(bits: int) -> int:
    while True:
        candidate = random.getrandbits(bits) | (1 << (bits - 1)) | 1
        if is_probable_prime(candidate):
            return candidate


def trial_factor(n: int) -> tuple[int, int]:
    """Recover p from N = p * q by naive trial division."""
    if n % 2 == 0:
        return 2, n // 2
    f = 3
    limit = math.isqrt(n)
    while f <= limit:
        if n % f == 0:
            return f, n // f
        f += 2
    return 1, n


def experiment_factoring_asymmetry() -> None:
    print("=" * 68)
    print("EXPERIMENT 1: Easy Forward (Multiply) vs. Brutal Reverse (Factor)")
    print("=" * 68)
    print(f"{'Prime bits':>10} | {'N digits':>8} | {'Multiply (us)':>14} | {'Trial Factor (ms)':>18}")
    print("-" * 68)

    random.seed(2019)
    for bits in (12, 16, 20, 24, 27):
        p = random_prime(bits)
        q = random_prime(bits)

        t0 = time.perf_counter()
        n = 0
        for _ in range(2000):
            n = p * q
        mul_us = ((time.perf_counter() - t0) / 2000) * 1e6

        t1 = time.perf_counter()
        fp, fq = trial_factor(n)
        fac_ms = (time.perf_counter() - t1) * 1e3
        assert fp * fq == n

        print(f"{bits:>10} | {len(str(n)):>8} | {mul_us:>14.3f} | {fac_ms:>18.3f}")

    # Now multiply two 500-bit primes (~301-digit RSA-style product)
    big_p = random_prime(500)
    big_q = random_prime(500)
    t0 = time.perf_counter()
    big_n = big_p * big_q
    big_mul_us = (time.perf_counter() - t0) * 1e6
    print("-" * 68)
    print(f"Multiplying two 500-bit primes -> {len(str(big_n))}-digit N took {big_mul_us:.2f} us.")
    print("Trial-dividing sqrt(N) ~ 10^150 candidates is physically impossible in our universe.")


def dft_naive(x: list[complex]) -> list[complex]:
    n = len(x)
    out = []
    for k in range(n):
        total = 0j
        for t in range(n):
            total += x[t] * cmath.exp(-2j * math.pi * k * t / n)
        out.append(total)
    return out


def fft_cooley_tukey(x: list[complex]) -> list[complex]:
    """Gauss (1805) / Cooley-Tukey (1965) O(N log N) divide-and-conquer FFT."""
    n = len(x)
    if n <= 1:
        return x
    even = fft_cooley_tukey(x[0::2])
    odd = fft_cooley_tukey(x[1::2])
    factor = [cmath.exp(-2j * math.pi * k / n) * odd[k] for k in range(n // 2)]
    return [even[k] + factor[k] for k in range(n // 2)] + [
        even[k] - factor[k] for k in range(n // 2)
    ]


def experiment_gauss_fft() -> None:
    print("\n" + "=" * 68)
    print("EXPERIMENT 2: Gauss's 1805 FFT vs. Brute-Force DFT (Signal Speedup)")
    print("=" * 68)
    print(f"{'N samples':>10} | {'Naive DFT (ms)':>15} | {'FFT (ms)':>12} | {'Speedup':>10}")
    print("-" * 68)

    for n in (64, 128, 256, 512, 1024):
        signal = [
            complex(
                math.sin(2 * math.pi * 5 * t / n) + 0.5 * math.cos(2 * math.pi * 19 * t / n),
                0.0,
            )
            for t in range(n)
        ]

        t0 = time.perf_counter()
        res_dft = dft_naive(signal)
        dft_ms = (time.perf_counter() - t0) * 1e3

        t1 = time.perf_counter()
        res_fft = fft_cooley_tukey(signal)
        fft_ms = (time.perf_counter() - t1) * 1e3

        max_err = max(abs(a - b) for a, b in zip(res_dft, res_fft))
        assert max_err < 1e-8
        speedup = dft_ms / max(fft_ms, 1e-9)
        print(f"{n:>10} | {dft_ms:>15.3f} | {fft_ms:>12.3f} | {speedup:>9.1f}x")


if __name__ == "__main__":
    experiment_factoring_asymmetry()
    experiment_gauss_fft()
