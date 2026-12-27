#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 17 Python Hacker Lab
Hunting Giant Primes: Fermat, Miller-Rabin & The Factoring/RSA Trapdoor

Synthesizes:
  - Katz & Lindell (3E) §9.2: Prime generation, Miller-Rabin, Factoring & RSA Assumptions,
    and Theorem 9.50 / Corollary 9.51 (knowing d factors N via nontrivial sqrt(1)).
  - Ferguson & Schneier (Practical Cryptography) §11.4: Small-prime sieve + 64-round
    Rabin-Miller for 2^-128 error even on adversarial inputs.
  - Jean-Philippe Aumasson (Serious Cryptography) Ch. 9: Factoring complexity & Z_p* groups.
  - Stanford CS255 Lecture 9: Arithmetic modulo primes & finite cyclic groups.

Pure Python 3 standard library only.
"""

from __future__ import annotations

import math
import secrets
import time


# ---------------------------------------------------------------------------
# 1. Small-Prime Sieve (Practical Cryptography §11.4)
# ---------------------------------------------------------------------------

def sieve_small_primes(limit: int = 1000) -> list[int]:
    """Return all primes <= limit via Sieve of Eratosthenes."""
    is_p = [True] * (limit + 1)
    is_p[0] = is_p[1] = False
    for p in range(2, int(limit**0.5) + 1):
        if is_p[p]:
            for mult in range(p * p, limit + 1, p):
                is_p[mult] = False
    return [i for i, flag in enumerate(is_p) if flag]


SMALL_PRIMES = sieve_small_primes(1000)


# ---------------------------------------------------------------------------
# 2. Fermat Test vs. Miller-Rabin Strong-Witness Test (KL §9.2.2, PC §11.4.1)
# ---------------------------------------------------------------------------

def fermat_witness(n: int, a: int) -> bool:
    """Return True if base `a` proves `n` is composite via Fermat's Little Theorem."""
    return pow(a, n - 1, n) != 1


def miller_rabin_chain(n: int, a: int) -> tuple[bool, int, int, list[int], int | None]:
    """
    Run one Miller-Rabin round for odd n >= 3 and base a in [2, n-2].
    Writes n - 1 = 2^r * u with u odd, then computes v_i = a^(2^i * u) mod n.

    Returns:
      (is_strong_witness, r, u, chain, nontrivial_sqrt_of_1)
    """
    u = n - 1
    r = 0
    while u % 2 == 0:
        u //= 2
        r += 1

    v = pow(a, u, n)
    chain = [v]
    if v == 1 or v == n - 1:
        return (False, r, u, chain, None)

    for _ in range(r - 1):
        prev = v
        v = pow(v, 2, n)
        chain.append(v)
        if v == n - 1:
            return (False, r, u, chain, None)
        if v == 1:
            # prev^2 == 1 (mod n) yet prev != +-1 (mod n): nontrivial sqrt(1)!
            return (True, r, u, chain, prev)

    # Final square to a^(n-1) mod n for diagnostic trace
    final_v = pow(v, 2, n)
    chain.append(final_v)
    nontrivial = v if (final_v == 1 and v != 1 and v != n - 1) else None
    return (True, r, u, chain, nontrivial)


def is_prime_miller_rabin(n: int, rounds: int = 64) -> bool:
    """
    Two-stage primality test per PC §11.4:
      Stage 1: Trial division by all primes <= 1000 (eliminates >80% of random composites).
      Stage 2: `rounds` independent random Miller-Rabin bases (64 rounds => error <= 2^-128
               even against adversarially constructed composites).
    """
    if n < 2:
        return False
    for p in SMALL_PRIMES:
        if n == p:
            return True
        if n % p == 0:
            return False

    u = n - 1
    r = 0
    while u % 2 == 0:
        u //= 2
        r += 1

    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2  # uniform in [2, n - 2]
        v = pow(a, u, n)
        if v == 1 or v == n - 1:
            continue
        for _ in range(r - 1):
            v = pow(v, 2, n)
            if v == n - 1:
                break
        else:
            return False
    return True


def generate_random_prime(bit_length: int, rounds: int = 64) -> tuple[int, dict[str, int]]:
    """
    Generate a cryptographically random prime of exact bit length `bit_length`
    (MSB = 1 per KL Alg. 9.34, LSB = 1 odd per PC §11.4).
    """
    assert bit_length >= 16, "Use bit_length >= 16"
    max_attempts = 100 * bit_length
    stats = {"candidates": 0, "sieve_rejected": 0, "mr_rejected": 0}

    for _ in range(max_attempts):
        stats["candidates"] += 1
        cand = secrets.randbits(bit_length)
        cand |= (1 << (bit_length - 1)) | 1  # enforce exact bit_length and oddness

        if any(cand % p == 0 and cand != p for p in SMALL_PRIMES):
            stats["sieve_rejected"] += 1
            continue

        if is_prime_miller_rabin(cand, rounds=rounds):
            return cand, stats
        stats["mr_rejected"] += 1

    raise RuntimeError("Exceeded max_attempts without finding a prime")


# ---------------------------------------------------------------------------
# 3. GenRSA & KL Corollary 9.51: Knowing (N, e, d) Factors N in Poly-Time!
# ---------------------------------------------------------------------------

def gen_rsa(prime_bits: int = 256, e: int = 65537) -> tuple[int, int, int, int, int]:
    """Generate an RSA modulus N = p*q with public e and private d = e^-1 mod phi(N)."""
    while True:
        p, _ = generate_random_prime(prime_bits)
        q, _ = generate_random_prime(prime_bits)
        if p == q:
            continue
        phi_n = (p - 1) * (q - 1)
        if math.gcd(e, phi_n) == 1:
            d = pow(e, -1, phi_n)
            return p * q, e, d, p, q


def factor_from_rsa_private_key(n: int, e: int, d: int, max_trials: int = 64) -> tuple[int, int, int]:
    """
    Katz & Lindell Theorem 9.50 & Corollary 9.51:
    Given ONLY (N, e, d) with e*d == 1 (mod phi(N)), recover factors (p, q) of N
    with probability >= 1/2 per trial using nontrivial square roots of 1 mod N.
    """
    k = e * d - 1  # nonzero multiple of phi(N)
    v = k
    s = 0
    while v % 2 == 0:
        v //= 2
        s += 1

    for trial in range(1, max_trials + 1):
        x = secrets.randbelow(n - 3) + 2
        g = math.gcd(x, n)
        if 1 < g < n:
            return g, n // g, trial

        y = pow(x, v, n)
        if y == 1 or y == n - 1:
            continue

        for _ in range(s):
            next_y = pow(y, 2, n)
            if next_y == 1:
                if y != n - 1:
                    # Found nontrivial square root of 1 mod N!
                    factor = math.gcd(y - 1, n)
                    if 1 < factor < n:
                        return factor, n // factor, trial
                break
            y = next_y

    raise RuntimeError("Failed to factor N within max_trials")


# ---------------------------------------------------------------------------
# 4. Cyclic Group Z_p* Generators (SC Ch. 9 & CS255 Lecture 9)
# ---------------------------------------------------------------------------

def find_generators_zp_star(p: int) -> list[int]:
    """Find all primitive generators of the cyclic group Z_p* for small prime p."""
    order = p - 1
    # Distinct prime factors of p - 1
    rem = order
    prime_factors: list[int] = []
    f = 2
    while f * f <= rem:
        if rem % f == 0:
            prime_factors.append(f)
            while rem % f == 0:
                rem //= f
        f += 1
    if rem > 1:
        prime_factors.append(rem)

    generators = []
    for g in range(2, p):
        if all(pow(g, order // pf, p) != 1 for pf in prime_factors):
            generators.append(g)
    return generators


# ---------------------------------------------------------------------------
# Demo Runner
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 72)
    print("DAY 17 LAB · HUNTING GIANT PRIMES, MILLER-RABIN & RSA TRAPDOOR")
    print("=" * 72)

    # --- PART 1: Carmichael Numbers Defeat Fermat, Caught by Miller-Rabin ---
    print("\n[1] CARMICHAEL AMBUSH: FERMAT VS. MILLER-RABIN")
    for carmichael in (561, 1729):
        coprimes = [a for a in range(2, carmichael - 1) if math.gcd(a, carmichael) == 1]
        fermat_liars = sum(1 for a in coprimes if not fermat_witness(carmichael, a))
        mr_liars = sum(1 for a in coprimes if not miller_rabin_chain(carmichael, a)[0])
        is_w, r, u, chain, ntsqrt = miller_rabin_chain(carmichael, 2)
        cracked = math.gcd(ntsqrt - 1, carmichael) if ntsqrt else None
        print(f"  N = {carmichael} (N-1 = 2^{r} * {u}):")
        print(f"    Fermat liars in Z_N* : {fermat_liars}/{len(coprimes)} (100.0% fooled!)")
        print(f"    Miller-Rabin liars   : {mr_liars}/{len(coprimes)} ({100.0 * mr_liars / len(coprimes):.2f}% <= 25% bound)")
        print(f"    Base a=2 chain       : {chain} -> strong witness={is_w}")
        if ntsqrt is not None:
            print(f"    Nontrivial sqrt(1)   : {ntsqrt} -> gcd({ntsqrt}-1, {carmichael}) = {cracked} (FACTORED!)")
        assert fermat_liars == len(coprimes), "Carmichael number must fool Fermat for all coprimes"
        assert mr_liars / len(coprimes) <= 0.25, "Miller-Rabin liar ratio must be <= 1/4"

    # --- PART 2: Cryptographic Prime Hunting (PC §11.4 + KL Alg. 9.34) ---
    print("\n[2] HUNTING A 512-BIT CRYPTOGRAPHIC PRIME (Sieve <=1000 + 64-Round MR)")
    t0 = time.perf_counter()
    prime_512, stats = generate_random_prime(512, rounds=64)
    dt_ms = (time.perf_counter() - t0) * 1000
    expected_odd_tries = 512 * math.log(2) / 2  # ~177 odd tries by Prime Number Theorem
    print(f"  Found 512-bit prime in {dt_ms:.1f} ms (exact bits: {prime_512.bit_length()})")
    print(f"  Candidates tested   : {stats['candidates']} (PNT avg for odd 512-bit: ~{expected_odd_tries:.0f})")
    print(f"  Rejected by sieve   : {stats['sieve_rejected']} ({100.0 * stats['sieve_rejected'] / max(1, stats['candidates']):.1f}%)")
    print(f"  Rejected by MR      : {stats['mr_rejected']}")
    print(f"  Prime (hex prefix)  : 0x{prime_512:x}"[:54] + "...")
    assert prime_512.bit_length() == 512 and is_prime_miller_rabin(prime_512, rounds=64)

    # --- PART 3: GenRSA + KL Corollary 9.51 (d -> Factoring Reduction) ---
    print("\n[3] GEN-RSA (512-BIT MODULUS) & KL COROLLARY 9.51 KEY-TO-FACTORING REDUCTION")
    n, e, d, true_p, true_q = gen_rsa(prime_bits=256, e=65537)
    msg = 0xDEADBEEF_CAFEBABE
    ct = pow(msg, e, n)
    pt = pow(ct, d, n)
    assert pt == msg, "RSA trapdoor inversion failed!"
    print(f"  Generated {n.bit_length()}-bit RSA modulus N = p * q (e = {e})")
    print(f"  Forward permutation : y = x^e mod N -> 0x{ct:x}"[:62] + "...")
    print(f"  Trapdoor inversion  : y^d mod N == x -> MATCH (0x{pt:x})")

    t1 = time.perf_counter()
    rec_p, rec_q, trials = factor_from_rsa_private_key(n, e, d)
    dt_fact_ms = (time.perf_counter() - t1) * 1000
    assert {rec_p, rec_q} == {true_p, true_q}, "Recovered factors do not match true primes!"
    print(f"  [RED REDUCTION] Erased (p, q); fed ONLY (N, e, d) into Theorem 9.50 extractor:")
    print(f"    Recovered exact secret primes in {trials} trial(s) ({dt_fact_ms:.2f} ms)!")
    print(f"    p * q == N verified -> {rec_p * rec_q == n}")

    # --- PART 4: Bridge to Day 18 — Finite Cyclic Group Z_23* ---
    print("\n[4] BRIDGE TO DAY 18: CYCLIC GROUP Z_23* GENERATORS (SC Ch.9 / CS255 L9)")
    p_small = 23
    gens = find_generators_zp_star(p_small)
    g0 = gens[0]
    orbit = [pow(g0, k, p_small) for k in range(1, p_small)]
    assert sorted(orbit) == list(range(1, p_small))
    print(f"  Z_{p_small}* order = {p_small - 1}; generators = {gens} (count = phi({p_small-1}) = {len(gens)})")
    print(f"  Powers of g={g0} mod {p_small}: {orbit[:11]} ...")
    print("\nALL DAY 17 CHECKS PASSED.")


if __name__ == "__main__":
    main()
