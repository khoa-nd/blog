#!/usr/bin/env python3
"""Day 15 Lab: Average-Case Complexity, One-Way & Trap-Door Functions (§4.4-4.5).

Companion lab for Avi Wigderson's *Mathematics and Computation* (2019), pp. 43-47.
Standard library only. Demonstrates:
  1. Why naive expected polynomial time breaks under quadratic slowdown T(x) -> T(x)^2
     (motivating Levin's robust definition of distP).
  2. Needham's one-way password vault using Diffie-Hellman / John Gill's modular
     exponentiation permutation ME_{p,g}(x) = g^(x-1) mod p (Conjecture 4.8).
  3. RSA's trap-door permutation MP_{N,c}(x) = x^c mod N (Conjecture 4.9), contrasting
     trap-door decryption via (p, q) -> d against blind brute-force inversion.
"""

from __future__ import annotations

import math
import random
import time


def mod_pow_counted(base: int, exp: int, mod: int) -> tuple[int, int]:
    """Repeated squaring (Wigderson fn. 11, p. 45), returning (value, multiplications)."""
    result = 1
    b = base % mod
    e = exp
    ops = 0
    while e > 0:
        if e & 1:
            result = (result * b) % mod
            ops += 1
        e >>= 1
        if e > 0:
            b = (b * b) % mod
            ops += 1
    return result, ops


def demo_expected_time_fragility() -> None:
    """Show E[T] = O(n) while E[T^2] = Omega(2^n) on a 2^-n worst-case sliver."""
    print("=" * 72)
    print("PART 1: Why Naive 'Expected Polynomial Time' Is Not Robust (§4.4)")
    print("=" * 72)
    print("Suppose T(x) = n on (1 - 2^-n) of inputs, and T(x) = 2^n on a 2^-n sliver.")
    print(f"{'n':>4} | {'E[T(x)] (orig)':>16} | {'E[T(x)^2] (squared)':>22} | {'Blowup E[T^2]/E[T]^2':>20}")
    print("-" * 72)
    for n in (4, 8, 12, 16, 20):
        p_bad = 2.0 ** (-n)
        exp_t = (1.0 - p_bad) * n + p_bad * (2.0 ** n)
        exp_t2 = (1.0 - p_bad) * (n ** 2) + p_bad * (4.0 ** n)
        ratio = exp_t2 / (exp_t ** 2)
        print(f"{n:>4} | {exp_t:>16.2f} | {exp_t2:>22.2f} | {ratio:>19.1f}x")
    print(
        "\nTakeaway: E[T] stays linear (n + 1), yet a mere quadratic simulation T -> T^2\n"
        "blows E[T^2] up exponentially (~2^n)! That is why Levin invented distP.\n"
    )


def demo_needham_me_vault() -> None:
    """Needham's 1960s password file powered by ME_{p,g}(x) = g^(x-1) mod p."""
    print("=" * 72)
    print("PART 2: Needham's Password Vault & Modular Exponentiation ME (§4.5)")
    print("=" * 72)
    # Safe prime p = 2q + 1 (here q = 100003 is prime, p = 200007? No, check p = 2*50021+1 = 100043).
    # Use safe prime p = 104729? Wait: 2*52363+1 = 104727 (div by 3).
    # Safe prime p = 200003: (p-1)/2 = 100001 = 11*9091. Let's use verified safe prime p = 100019?
    # Better: p = 2 * 29989 + 1 = 59979 (no). Verified safe prime: q = 50051 (no), q = 10007 -> p = 20015 (no).
    # q = 100043 -> p = 200087 (let's verify small safe prime programmatically).
    def is_prime(k: int) -> bool:
        if k < 2:
            return False
        for d in range(2, math.isqrt(k) + 1):
            if k % d == 0:
                return False
        return True

    q = next(cand for cand in range(50000, 60000) if is_prime(cand) and is_prime(2 * cand + 1))
    p = 2 * q + 1  # Safe prime: p - 1 = 2q has only two prime factors!
    # Find generator g of Z_p^* (g^2 != 1 and g^q != 1 mod p)
    g = next(cand for cand in range(2, p) if pow(cand, 2, p) != 1 and pow(cand, q, p) != 1)

    rng = random.Random(42)
    users = {
        "alice": rng.randint(1000, p - 1),
        "bob": rng.randint(1000, p - 1),
        "carol": rng.randint(1000, p - 1),
    }

    # Publicly readable password file stores ONLY (user, y_i = ME_{p,g}(x_i))
    vault: dict[str, int] = {}
    for user, x in users.items():
        y, ops = mod_pow_counted(g, x - 1, p)
        vault[user] = y
        print(f"  Register {user:<5}: stored y = {g}^(x-1) mod {p} = {y:<6} ({ops} mod-muls)")

    # Login verification: fast!
    guess_ok = users["alice"]
    guess_bad = (users["alice"] + 1) % (p - 1) or 1
    y_ok, ops_ok = mod_pow_counted(g, guess_ok - 1, p)
    y_bad, _ = mod_pow_counted(g, guess_bad - 1, p)
    print(f"\n  Login check (alice, valid)  : ME(z) == vault['alice'] -> {y_ok == vault['alice']} ({ops_ok} ops)")
    print(f"  Login check (alice, wrong)  : ME(z) == vault['alice'] -> {y_bad == vault['alice']}")

    # Adversary steals the vault and tries to invert y_alice by brute force (discrete log)
    target_y = vault["alice"]
    t0 = time.perf_counter()
    cur = 1  # g^0 = ME(1)
    recovered_x = None
    steps = 0
    for x_try in range(1, p):
        steps += 1
        if cur == target_y:
            recovered_x = x_try
            break
        cur = (cur * g) % p
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(
        f"  Stolen-file attack (brute force): recovered x={recovered_x} in {steps:,} steps "
        f"({elapsed_ms:.2f} ms) vs. {ops_ok} ops forward!"
    )
    print("  Note: At 2048-bit safe primes, forward takes ~3,000 ops; discrete log takes >2^110 ops.\n")


def demo_rsa_trapdoor() -> None:
    """RSA modular powering MP_{N,c}(x) = x^c mod N with trap-door (p, q) -> d."""
    print("=" * 72)
    print("PART 3: RSA Trap-Door Permutation MP_{N,c}(x) = x^c mod N (§4.5)")
    print("=" * 72)
    # Toy primes so we can watch both trap-door decryption and blind inversion live
    p, q = 1009, 1013
    n_mod = p * q
    phi_n = (p - 1) * (q - 1)
    c = 65537
    assert math.gcd(c, phi_n) == 1
    d = pow(c, -1, phi_n)  # Secret trap-door computed from p and q

    message_x = 314159
    cipher_y, enc_ops = mod_pow_counted(message_x, c, n_mod)
    plain_x, dec_ops = mod_pow_counted(cipher_y, d, n_mod)

    print(f"  Public key  (N, c)   = ({n_mod:,}, {c})   [published to the whole world]")
    print(f"  Secret trap-door     = (p={p}, q={q}) -> d={d:,}")
    print(f"  Encrypt x={message_x:,} -> y = x^c mod N = {cipher_y:,} ({enc_ops} mod-muls)")
    print(f"  Decrypt with trap-door: y^d mod N = {plain_x:,} ({dec_ops} mod-muls, match={plain_x == message_x})")

    # Adversary without (p, q) scans x = 1, 2, ... checking x^c mod N == y
    t0 = time.perf_counter()
    tries = 0
    found = None
    for cand in range(1, n_mod):
        tries += 1
        if pow(cand, c, n_mod) == cipher_y:
            found = cand
            break
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(
        f"  Blind inversion (no p,q): found x={found:,} after {tries:,} modular powers "
        f"({elapsed_ms:.1f} ms) vs. {dec_ops} mod-muls with trap-door!"
    )
    print("  Without trap-door: exponential barrier. With (p, q): instant backdoor.\n")


if __name__ == "__main__":
    demo_expected_time_fragility()
    demo_needham_me_vault()
    demo_rsa_trapdoor()
