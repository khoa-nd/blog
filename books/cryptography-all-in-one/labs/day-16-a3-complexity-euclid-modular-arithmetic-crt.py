#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 16 Red/Blue Hacker Lab
Number-Theory Alchemy: Extended Euclid, Square-and-Multiply, Garner-CRT & Bellcore Fault Attack

Standard library ONLY (no third-party dependencies).
Demonstrates:
  1. Iterative Extended Euclidean Algorithm (Bezout identity X*a + Y*b = gcd(a, b))
     and modular inverse in Z_N* with step-bound verification (<= 2*bit_length(b)).
  2. Square-and-Multiply modular exponentiation counting squarings & multiplies
     (illustrating why RSA picks low Hamming-weight e = 65537 = 2^16 + 1).
  3. Garner's CRT recombination & live speedup benchmark: Direct RSA vs. CRT-RSA.
  4. [RED]  Bellcore Fault Attack (Boneh-DeMillo-Lipton): 1-bit glitch in s_q
            factors a 512-bit RSA modulus in < 1 ms via gcd(s'^e - m, N).
  5. [BLUE] Post-sign verification gate (s^e == m mod N) defeating fault leakage.
"""

from __future__ import annotations

import math
import secrets
import time


# ---------------------------------------------------------------------------
# 1. Extended Euclidean Algorithm & Modular Inverse (KL Alg. B.10 / PC §11.3.5)
# ---------------------------------------------------------------------------

def egcd(a: int, b: int) -> tuple[int, int, int, int]:
    """Return (g, x, y, steps) with a*x + b*y == g == gcd(a, b)."""
    old_r, r = a, b
    old_s, s = 1, 0
    old_t, t = 0, 1
    steps = 0
    while r != 0:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_s, s = s, old_s - q * s
        old_t, t = t, old_t - q * t
        steps += 1
    return old_r, old_s, old_t, steps


def modinv(a: int, n: int) -> int:
    """Compute a^{-1} mod n via Extended Euclid, raising ValueError if not in Z_n*."""
    g, x, _, _ = egcd(a % n, n)
    if g != 1:
        raise ValueError(f"{a} is NOT invertible mod {n}: gcd({a}, {n}) = {g}")
    return x % n


# ---------------------------------------------------------------------------
# 2. Square-and-Multiply Modular Exponentiation (KL Alg. B.13)
# ---------------------------------------------------------------------------

def modexp_instrumented(base: int, exp: int, mod: int) -> tuple[int, int, int]:
    """Compute (base**exp mod mod, squarings, multiplies) via binary square-and-multiply."""
    result = 1
    x = base % mod
    e = exp
    squarings = 0
    multiplies = 0
    while e > 0:
        if e & 1:
            result = (result * x) % mod
            multiplies += 1
        e >>= 1
        if e > 0:
            x = (x * x) % mod
            squarings += 1
    return result, squarings, multiplies


# ---------------------------------------------------------------------------
# 3. Garner's Formula & CRT-Accelerated Modular Exponentiation (PC §13.2)
# ---------------------------------------------------------------------------

def garner_recombine(xp: int, xq: int, p: int, q: int, qinv_mod_p: int | None = None) -> int:
    """Recombine (xp mod p, xq mod q) -> unique x in [0, p*q - 1] via Garner's formula."""
    if qinv_mod_p is None:
        qinv_mod_p = modinv(q, p)
    t = ((xp - xq) * qinv_mod_p) % p
    return t * q + xq


def rsa_sign_crt(
    m: int, p: int, q: int, dp: int, dq: int, qinv_mod_p: int, inject_fault: bool = False
) -> int:
    """Compute m^d mod (p*q) via CRT + Garner's formula, with optional 1-bit glitch in s_q."""
    sp = pow(m % p, dp, p)
    sq = pow(m % q, dq, q)
    if inject_fault:
        # Simulate a single-bit transient hardware/voltage fault in the mod-q branch
        sq ^= 1
    return garner_recombine(sp, sq, p, q, qinv_mod_p)


def rsa_sign_crt_protected(
    m: int, n: int, e: int, p: int, q: int, dp: int, dq: int, qinv_mod_p: int,
    inject_fault: bool = False,
) -> int:
    """BLUE defense: verify s^e == m (mod N) before releasing the CRT signature."""
    s = rsa_sign_crt(m, p, q, dp, dq, qinv_mod_p, inject_fault=inject_fault)
    if pow(s, e, n) != (m % n):
        raise RuntimeError("FAULT DETECTED: s^e != m (mod N) — signature suppressed!")
    return s


# ---------------------------------------------------------------------------
# Minimal Stdlib Prime Generator (Miller-Rabin) for Lab Keypairs
# ---------------------------------------------------------------------------

def is_probable_prime(n: int, rounds: int = 24) -> bool:
    if n < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for sp in small_primes:
        if n == sp:
            return True
        if n % sp == 0:
            return False
    d = n - 1
    s = 0
    while (d & 1) == 0:
        d >>= 1
        s += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def gen_prime(bits: int) -> int:
    while True:
        cand = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if is_probable_prime(cand):
            return cand


def gen_rsa_crt_key(bits: int = 512, e: int = 65537) -> dict[str, int]:
    half = bits // 2
    while True:
        p = gen_prime(half)
        q = gen_prime(half)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if math.gcd(e, phi) == 1:
            d = modinv(e, phi)
            return {
                "n": p * q,
                "e": e,
                "d": d,
                "p": p,
                "q": q,
                "dp": d % (p - 1),
                "dq": d % (q - 1),
                "qinv": modinv(q, p),
            }


def main() -> None:
    print("=" * 72)
    print("DAY 16 LAB: EXTENDED EUCLID, GARNER-CRT & BELLCORE FAULT ATTACK")
    print("=" * 72)

    # 1. Extended Euclid & Z_N*
    a, n = 65537, 3120  # RSA e=65537 mod phi(3233)=60*52=3120
    g, x, y, steps = egcd(a, n)
    inv = x % n
    assert g == 1 and (a * x + n * y == g) and (a * inv) % n == 1
    assert inv == pow(a, -1, n)
    assert steps <= 2 * n.bit_length()
    print(f"[MATH] egcd({a}, {n}): g={g}, inv={inv} ({steps} steps <= 2*||{n}||={2*n.bit_length()})")

    # Show non-invertible zero-divisor example (KL Ex. 9.6)
    try:
        modinv(2, 24)
    except ValueError as err:
        print(f"[MATH] Zero-divisor check: {err}")

    # 2. Square-and-Multiply operation count
    res_e, sq_e, mul_e = modexp_instrumented(42, 65537, 3233)
    assert res_e == pow(42, 65537, 3233)
    print(f"[MATH] 42^65537 mod 3233 = {res_e} using {sq_e} squarings + {mul_e} multiplies (HW=2)")

    # 3. Han Xin's Classic Riddle (mod 3, 5, 7) via iterated Garner
    x_3_5 = garner_recombine(2, 3, 3, 5)          # x == 2 (mod 3), 3 (mod 5) -> 8 (mod 15)
    han_xin = garner_recombine(x_3_5, 2, 15, 7)   # x == 8 (mod 15), 2 (mod 7) -> 23 (mod 105)
    assert han_xin == 23 and (han_xin % 3, han_xin % 5, han_xin % 7) == (2, 3, 2)
    print(f"[LORE] Han Xin CRT: (mod 3,5,7) = (2,3,2) -> unique x = {han_xin} (mod 105)")

    # 4. CRT Speedup Benchmark (1024-bit RSA keypair)
    key = gen_rsa_crt_key(bits=1024)
    m = secrets.randbelow(key["n"] - 2) + 2

    trials = 8
    t0 = time.perf_counter()
    s_direct = 0
    for _ in range(trials):
        s_direct = pow(m, key["d"], key["n"])
    t_direct = time.perf_counter() - t0

    t1 = time.perf_counter()
    s_crt = 0
    for _ in range(trials):
        s_crt = rsa_sign_crt(m, key["p"], key["q"], key["dp"], key["dq"], key["qinv"])
    t_crt = time.perf_counter() - t1

    assert s_direct == s_crt
    speedup = t_direct / t_crt if t_crt > 0 else 0.0
    print(
        f"[PERF] 1024-bit RSA ({trials} signs): direct={t_direct*1e3:.2f} ms, "
        f"Garner-CRT={t_crt*1e3:.2f} ms -> {speedup:.2f}x speedup (exact match!)"
    )

    # 5. [RED] Bellcore CRT Fault Attack on 1024-bit RSA
    s_faulty = rsa_sign_crt(
        m, key["p"], key["q"], key["dp"], key["dq"], key["qinv"], inject_fault=True
    )
    t_atk = time.perf_counter()
    leaked_p = math.gcd(pow(s_faulty, key["e"], key["n"]) - m, key["n"])
    atk_ms = (time.perf_counter() - t_atk) * 1e3
    assert leaked_p == key["p"]
    leaked_q = key["n"] // leaked_p
    assert leaked_p * leaked_q == key["n"]
    print(
        f"[RED ] Bellcore 1-bit glitch in s_q -> gcd(s'^e - m, N) factored 1024-bit N "
        f"in {atk_ms:.3f} ms! Recovered 512-bit p = 0x{leaked_p:x}"[:104] + "..."
    )

    # 6. [BLUE] Post-Sign Verification Countermeasure
    try:
        rsa_sign_crt_protected(
            m, key["n"], key["e"], key["p"], key["q"], key["dp"], key["dq"], key["qinv"],
            inject_fault=True,
        )
        raise AssertionError("Fault should have been caught!")
    except RuntimeError as exc:
        print(f"[BLUE] Protected CRT signer: {exc}")

    # Healthy signature passes verification cleanly
    s_ok = rsa_sign_crt_protected(
        m, key["n"], key["e"], key["p"], key["q"], key["dp"], key["dq"], key["qinv"],
        inject_fault=False,
    )
    assert s_ok == s_direct
    print("[BLUE] Healthy CRT signature passed s^e == m (mod N) check and released safely.")


if __name__ == "__main__":
    main()
