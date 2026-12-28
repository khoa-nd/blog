#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 18 Hacker Lab
Mixing Arcane Paint: Diffie-Hellman, Discrete Logs & The Logjam Trap

Synthesizes:
  - Katz & Lindell 3E (§9.3, §11.1–11.3): Cyclic groups, DDH/CDH/DLP, Subgroup DH
  - Ferguson & Schneier (Ch. 12): Safe primes, subgroup validation, Lim-Lee attack
  - Jean-Philippe Aumasson (Ch. 11): MITM, raw-secret bit bias, CVE-2016-0701, Logjam
  - Stanford CS255 (Lecture 10): Finite cyclic groups & key exchange

Python 3 standard library only (no third-party dependencies).
"""

import hashlib
import hmac
import math
import secrets
import time


# =============================================================================
# Core Modular Arithmetic & Primality Helpers
# =============================================================================

def is_probable_prime(n: int, rounds: int = 32) -> bool:
    """Miller-Rabin primality test with small-prime pre-filter."""
    if n < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for sp in small_primes:
        if n == sp:
            return True
        if n % sp == 0:
            return False
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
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


def hkdf_sha256(ikm: bytes, info: bytes = b"cryptex-dh-day18", length: int = 32) -> bytes:
    """Minimal RFC 5869 HKDF-SHA256 to extract uniform symmetric key material."""
    prk = hmac.new(b"\x00" * 32, ikm, hashlib.sha256).digest()
    okm = b""
    t = b""
    counter = 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([counter]), hashlib.sha256).digest()
        okm += t
        counter += 1
    return okm[:length]


def int_to_bytes(x: int) -> bytes:
    return x.to_bytes(max(1, (x.bit_length() + 7) // 8), "big")


def legendre_symbol(a: int, p: int) -> int:
    """Euler's criterion: +1 if quadratic residue mod p, -1 if non-residue."""
    r = pow(a, (p - 1) // 2, p)
    return -1 if r == p - 1 else r


def crt_combine(residues: list[int], moduli: list[int]) -> tuple[int, int]:
    """Chinese Remainder Theorem for pairwise coprime moduli (Day 16 bridge)."""
    M = 1
    for m in moduli:
        M *= m
    total = 0
    for r_i, m_i in zip(residues, moduli):
        M_i = M // m_i
        inv = pow(M_i, -1, m_i)
        total = (total + r_i * M_i * inv) % M
    return total, M


# =============================================================================
# LAB 1 (BLUE TEAM): Safe-Prime Subgroup DH & Raw-Secret Bit Bias (SC p. 215)
# =============================================================================

def demo_safe_prime_dh_and_bias() -> None:
    print("=" * 72)
    print("[1] BLUE TEAM: Safe-Prime Subgroup DH + Raw Secret Bit Bias (SC p.215)")
    print("=" * 72)

    # First: reproduce Serious Cryptography Ch.11 raw-bit bias in Z_13*
    p_tiny = 13
    msb_zeros = sum(1 for x in range(1, p_tiny) if (x >> 3) == 0)
    msb_ones = (p_tiny - 1) - msb_zeros
    print(f"Raw Z_13* 4-bit encoding: MSB=0 in {msb_zeros}/12 ({msb_zeros/12:.1%}), "
          f"MSB=1 in {msb_ones}/12 ({msb_ones/12:.1%}); 1101..1111 NEVER appear!")

    # Generate a genuine 96-bit safe prime p = 2q + 1 (fast for lab; use >=2048-bit in prod)
    t0 = time.perf_counter()
    trials = 0
    while True:
        trials += 1
        q = secrets.randbits(95) | (1 << 94) | 1
        if q % 3 == 1:
            # If q ≡ 1 (mod 3), then 2q + 1 ≡ 0 (mod 3), skip instantly!
            continue
        p = 2 * q + 1
        if is_probable_prime(q, 24) and is_probable_prime(p, 24):
            break
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # Pick generator of prime-order subgroup G_q: g = alpha^2 mod p (PC §12.5)
    while True:
        alpha = secrets.randbelow(p - 3) + 2
        g = pow(alpha, 2, p)
        if g not in (1, p - 1):
            assert pow(g, q, p) == 1
            break

    # Run validated Subgroup Diffie-Hellman (PC Fig 12.3)
    a = secrets.randbelow(q - 2) + 1
    b = secrets.randbelow(q - 2) + 1
    A = pow(g, a, p)
    B = pow(g, b, p)

    # Mandatory subgroup membership checks
    assert 1 < A < p and pow(A, q, p) == 1, "Invalid peer share A"
    assert 1 < B < p and pow(B, q, p) == 1, "Invalid peer share B"

    shared_a = pow(B, a, p)
    shared_b = pow(A, b, p)
    assert shared_a == shared_b

    key_a = hkdf_sha256(int_to_bytes(shared_a))
    key_b = hkdf_sha256(int_to_bytes(shared_b))
    assert key_a == key_b

    print(f"Hunted 96-bit safe prime p=2q+1 in {trials} trials ({elapsed_ms:.1f} ms)")
    print(f"  p = 0x{p:x}  |  g (order q) = 0x{g:x}")
    print(f"  Subgroup checks passed: 1 < A,B < p and A^q ≡ B^q ≡ 1 (mod p)")
    print(f"  HKDF-SHA256 Session Key: {key_a.hex()[:32]}...")


# =============================================================================
# LAB 2 (RED TEAM): Breaking DDH in Full Z_p* via Legendre Symbol (PC §12.5)
# =============================================================================

def demo_legendre_ddh_break() -> None:
    print("\n" + "=" * 72)
    print("[2] RED TEAM: Breaking DDH in Full Z_p* with Legendre Symbol")
    print("=" * 72)

    # Safe prime p = 2q + 1 = 10007 (q = 5003 is prime); primitive root g = 5 generates ALL of Z_p*
    p, q, g_full = 10007, 5003, 5
    assert pow(g_full, 2, p) != 1 and pow(g_full, q, p) == p - 1  # confirms order(g_full) = 2q

    def ddh_distinguisher(g: int, A: int, B: int, T: int) -> int:
        """
        Predicts Legendre(g^(ab)) from Legendre(A) & Legendre(B):
        In full Z_p*, g^x is a square iff x is even.
        So g^(ab) is a non-square iff BOTH a and b are odd!
        Returns 1 ('real DH') if T matches predicted quadratic residuosity, else 0.
        """
        a_odd = legendre_symbol(A, p) == -1
        b_odd = legendre_symbol(B, p) == -1
        expected_qr = -1 if (a_odd and b_odd) else 1
        return 1 if legendre_symbol(T, p) == expected_qr else 0

    trials = 1000
    correct_full = 0
    for _ in range(trials):
        a = secrets.randbelow(p - 1)
        b = secrets.randbelow(p - 1)
        is_real = secrets.randbelow(2)
        T = pow(g_full, a * b, p) if is_real else pow(g_full, secrets.randbelow(p - 1), p)
        guess = ddh_distinguisher(g_full, pow(g_full, a, p), pow(g_full, b, p), T)
        if guess == is_real:
            correct_full += 1

    # Now switch to prime-order subgroup G_q using g_sub = g_full^2 mod p
    g_sub = pow(g_full, 2, p)
    correct_sub = 0
    for _ in range(trials):
        a = secrets.randbelow(q)
        b = secrets.randbelow(q)
        is_real = secrets.randbelow(2)
        T = pow(g_sub, a * b, p) if is_real else pow(g_sub, secrets.randbelow(q), p)
        guess = ddh_distinguisher(g_sub, pow(g_sub, a, p), pow(g_sub, b, p), T)
        if guess == is_real:
            correct_sub += 1

    adv_full = abs(correct_full / trials - 0.5)
    adv_sub = abs(correct_sub / trials - 0.5)
    print(f"Full Z_{p}* (g={g_full}, order 2q): Distinguisher accuracy = "
          f"{correct_full}/{trials} ({correct_full/trials:.1%}, advantage ~{adv_full:.2f}) -> DDH BROKEN!")
    print(f"Subgroup G_{q} (g={g_sub}, order q): Distinguisher accuracy = "
          f"{correct_sub}/{trials} ({correct_sub/trials:.1%}, advantage ~{adv_sub:.2f}) -> Legendre leak ELIMINATED!")


# =============================================================================
# LAB 3 (RED TEAM): Active MITM on Anonymous Diffie-Hellman (SC Fig 11-3)
# =============================================================================

def demo_mitm_anonymous_dh() -> None:
    print("\n" + "=" * 72)
    print("[3] RED TEAM: Active Man-in-the-Middle on Anonymous Diffie-Hellman")
    print("=" * 72)

    p, q, g = 2003, 1001, 4  # toy group for transparent trace
    # Actually let's use a genuine safe prime p = 2039 (q = 1019 prime), g = 4 (order 1019)
    p, q, g = 2039, 1019, 4
    assert is_probable_prime(p) and is_probable_prime(q) and pow(g, q, p) == 1

    a, b = 317, 742
    c, d = 555, 888  # Mallory's two forged exponents

    A = pow(g, a, p)
    B = pow(g, b, p)
    # Mallory intercepts A and B, sending C=g^c to Bob and D=g^d to Alice
    C = pow(g, c, p)
    D = pow(g, d, p)

    k_alice = hkdf_sha256(int_to_bytes(pow(D, a, p)))
    k_mallory_a = hkdf_sha256(int_to_bytes(pow(A, d, p)))
    k_bob = hkdf_sha256(int_to_bytes(pow(C, b, p)))
    k_mallory_b = hkdf_sha256(int_to_bytes(pow(B, c, p)))

    assert k_alice == k_mallory_a and k_bob == k_mallory_b and k_alice != k_bob

    # Simple XOR stream mask from HKDF key for illustration
    plaintext = b"TRANSFER 100 GOLD TO BOB"
    ct_from_alice = bytes(x ^ y for x, y in zip(plaintext, k_alice))
    intercepted = bytes(x ^ y for x, y in zip(ct_from_alice, k_mallory_a))
    tampered = intercepted.replace(b"BOB", b"EVE")
    ct_to_bob = bytes(x ^ y for x, y in zip(tampered, k_mallory_b))
    received_by_bob = bytes(x ^ y for x, y in zip(ct_to_bob, k_bob))

    print(f"Alice sends A={A} -> Mallory swaps C={C} -> Bob | Bob sends B={B} -> Mallory swaps D={D} -> Alice")
    print(f"Alice key == Mallory_A ({k_alice.hex()[:12]}...)  !=  Bob key == Mallory_B ({k_bob.hex()[:12]}...)")
    print(f"Alice plaintext : {plaintext.decode()}")
    print(f"Mallory read    : {intercepted.decode()}")
    print(f"Bob decrypted   : {received_by_bob.decode()}  [COMPROMISED SILENTLY!]")


# =============================================================================
# LAB 4 (RED/BLUE): Lim-Lee Small-Subgroup Confinement + CRT Recovery (PC §12.9)
# =============================================================================

def demo_lim_lee_small_subgroup_attack() -> None:
    print("\n" + "=" * 72)
    print("[4] RED/BLUE: Lim-Lee Small-Subgroup Attack + CRT Key Recovery (CVE-2016-0701)")
    print("=" * 72)

    # Construct an UNSAFE prime p = 1 + 2 * q * (product of small odd primes)
    # where p-1 has many small prime factors enabling full recovery of a 24-bit static secret x!
    small_factors = [3, 5, 7, 11, 13, 17, 19, 23, 29]  # product = 3,234,846,615 (> 2^31)
    smooth_prod = math.prod(small_factors)

    # Find a prime q (~24 bits) such that p = 1 + 2 * q * smooth_prod is prime
    q = 16_777_259  # 25-bit prime start
    while True:
        if is_probable_prime(q, 16):
            p = 1 + 2 * q * smooth_prod
            if is_probable_prime(p, 16):
                break
        q += 2

    # Honest subgroup generator g of order q
    cofactor = (p - 1) // q
    g = 1
    for alpha in range(2, 100):
        cand = pow(alpha, cofactor, p)
        if cand != 1:
            g = cand
            break
    assert pow(g, q, p) == 1

    # Victim Alice holds a 24-bit reused/static private exponent x in [1, q-1]
    secret_x = secrets.randbelow(q - 2) + 1

    def vulnerable_victim_oracle(peer_Y: int) -> bytes:
        """BUG (PC §12.9 / CVE-2016-0701): skips Y^q == 1 mod p check!"""
        shared = pow(peer_Y, secret_x, p)
        return hmac.new(int_to_bytes(shared), b"key-confirm", hashlib.sha256).digest()

    def patched_victim_check(peer_Y: int) -> bool:
        """BLUE TEAM FIX (PC Fig 12.3): enforce 1 < Y < p and Y^q ≡ 1 (mod p)."""
        return (1 < peer_Y < p) and (pow(peer_Y, q, p) == 1)

    # Mallory queries each small subgroup d_i to learn (x mod d_i)
    recovered_residues = []
    used_moduli = []
    total_guesses = 0

    for d_i in small_factors:
        # Craft element h_i of exact order d_i
        h_i = 1
        for base in range(2, 200):
            cand = pow(base, (p - 1) // d_i, p)
            if cand != 1:
                h_i = cand
                break
        assert pow(h_i, d_i, p) == 1

        # Blue-team check would reject h_i immediately!
        assert not patched_victim_check(h_i), "Patched check must reject subgroup element"

        # Query vulnerable victim
        tag = vulnerable_victim_oracle(h_i)

        # Brute-force r in {0, ..., d_i - 1}
        found_r = None
        for r in range(d_i):
            total_guesses += 1
            guess_shared = pow(h_i, r, p)
            guess_tag = hmac.new(int_to_bytes(guess_shared), b"key-confirm", hashlib.sha256).digest()
            if hmac.compare_digest(guess_tag, tag):
                found_r = r
                break
        assert found_r is not None
        recovered_residues.append(found_r)
        used_moduli.append(d_i)

    # Stitch full secret x via CRT (Day 16!)
    x_recovered, M = crt_combine(recovered_residues, used_moduli)
    assert x_recovered == secret_x, "CRT recovery failed!"

    print(f"Unsafe prime p = 1 + 2*q*({'*'.join(map(str, small_factors))})  ({p.bit_length()} bits)")
    print(f"Victim secret x ({secret_x.bit_length()} bits) : {secret_x}")
    print(f"Subgroup residues learned : {list(zip(used_moduli, recovered_residues))}")
    print(f"CRT recovered x           : {x_recovered}  (EXACT MATCH in just {total_guesses} offline guesses!)")
    print(f"Brute-force search space collapsed from {q:,} -> {total_guesses} steps ({q / total_guesses:,.0f}x speedup!)")
    print(f"Blue-Team Defense (1 < Y < p and Y^q ≡ 1 mod p): BLOCKED 9/9 malicious subgroup elements!")


if __name__ == "__main__":
    demo_safe_prime_dh_and_bias()
    demo_legendre_ddh_break()
    demo_mitm_anonymous_dh()
    demo_lim_lee_small_subgroup_attack()
    print("\nAll Day 18 Cryptex labs executed and verified cleanly.")
