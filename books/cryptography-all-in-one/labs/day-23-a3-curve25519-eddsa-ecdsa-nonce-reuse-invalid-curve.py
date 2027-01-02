#!/usr/bin/env python3
"""
Day 23 Hacker Lab · Curves in Combat:
  1. Red Team: Sony PS3 ECDSA Nonce-Reuse Private Key Recovery (real secp256k1)
  2. Red Team: Invalid-Curve Attack + CRT Static Key Extraction on Naive ECDH
  3. Blue Team: RFC 7748 X25519 Constant-Time Montgomery Ladder (official test vector)
               + Deterministic Nonce Generation (defeating ECDSA nonce reuse)

Pure Python 3 standard library only — zero third-party dependencies.
"""

import hashlib
import hmac
import math

# =============================================================================
# PART 1: RED TEAM — SONY PS3 ECDSA NONCE-REUSE EXPLOIT (REAL secp256k1)
# =============================================================================

P_SECP = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N_SECP = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
GX_SECP = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY_SECP = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
G_SECP = (GX_SECP, GY_SECP)


def ec_add(P, Q, a, p):
    """Short Weierstrass point addition over F_p. Notice: b NEVER appears here!"""
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)


def ec_mul(k, P, a, p):
    """Double-and-add scalar multiplication k * P on y^2 = x^3 + a*x + b (mod p)."""
    res = None
    addend = P
    while k > 0:
        if k & 1:
            res = ec_add(res, addend, a, p)
        addend = ec_add(addend, addend, a, p)
        k >>= 1
    return res


def ecdsa_sign(priv_d, msg: bytes, nonce_k: int):
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    R = ec_mul(nonce_k, G_SECP, 0, P_SECP)
    r = R[0] % N_SECP
    s = (pow(nonce_k, -1, N_SECP) * (z + r * priv_d)) % N_SECP
    return (r, s, z)


def ecdsa_verify(pub_Q, msg: bytes, sig):
    r, s = sig
    if not (1 <= r < N_SECP and 1 <= s < N_SECP):
        return False
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    w = pow(s, -1, N_SECP)
    u1 = (z * w) % N_SECP
    u2 = (r * w) % N_SECP
    X = ec_add(ec_mul(u1, G_SECP, 0, P_SECP), ec_mul(u2, pub_Q, 0, P_SECP), 0, P_SECP)
    return X is not None and (X[0] % N_SECP) == r


def recover_privkey_from_reused_nonce(sig1, z1, sig2, z2, n=N_SECP):
    """Recover ECDSA private key d from two signatures sharing the same r (same k)."""
    r1, s1 = sig1
    r2, s2 = sig2
    assert r1 == r2, "Signatures do not share r (nonce was not reused)!"
    k = ((z1 - z2) * pow(s1 - s2, -1, n)) % n
    d = ((s1 * k - z1) * pow(r1, -1, n)) % n
    return k, d


# =============================================================================
# PART 2: RED TEAM — INVALID-CURVE ATTACK + CRT KEY EXTRACTION ON NAIVE ECDH
# =============================================================================

def point_order(P, a, p, max_ord=200):
    Q = P
    for m in range(1, max_ord + 1):
        if Q is None:
            return m
        Q = ec_add(Q, P, a, p)
    return None


def find_impostor_subgroup_points(a, b_real, p, target_primes):
    """
    Find points P_i on IMPOSTOR curves E_{a, b'} (b' != b_real) whose order is
    a small prime m_i. Because ec_add ignores b, an unvalidated ECDH oracle
    computes d * P_i right inside the attacker's weak subgroup!
    """
    found = {}
    for b_fake in range(1, p):
        if b_fake == b_real:
            continue
        for x in range(p):
            rhs = (x * x * x + a * x + b_fake) % p
            # Euler criterion for square root mod p (p % 4 == 3)
            y = pow(rhs, (p + 1) // 4, p)
            if (y * y) % p != rhs:
                continue
            P = (x, y)
            ord_p = point_order(P, a, p, max_ord=max(target_primes) + 1)
            if ord_p in target_primes and ord_p not in found:
                found[ord_p] = (b_fake, P)
                if len(found) == len(target_primes):
                    return found
    return found


def crt(residues, moduli):
    """Chinese Remainder Theorem solver for pairwise coprime moduli."""
    M = math.prod(moduli)
    total = 0
    for r_i, m_i in zip(residues, moduli):
        M_i = M // m_i
        y_i = pow(M_i, -1, m_i)
        total = (total + r_i * M_i * y_i) % M
    return total, M


# =============================================================================
# PART 3: BLUE TEAM — RFC 7748 X25519 CONSTANT-TIME MONTGOMERY LADDER
# =============================================================================

P_25519 = (1 << 255) - 19
A24_25519 = 121665  # (486662 - 2) // 4


def cswap(swap, x_2, x_3):
    """Branchless conditional swap (mirrors constant-time C/asm implementations)."""
    dummy = (0 - swap) & (x_2 ^ x_3)
    return x_2 ^ dummy, x_3 ^ dummy


def clamp_scalar(k_bytes: bytes) -> int:
    k = bytearray(k_bytes)
    k[0] &= 248        # Clear lowest 3 bits -> multiple of cofactor 8 (kills torsion)
    k[31] &= 127       # Clear bit 255
    k[31] |= 64        # Set bit 254 -> fixed bit-length prevents timing leaks
    return int.from_bytes(k, "little")


def x25519(scalar_bytes: bytes, u_bytes: bytes) -> bytes:
    """RFC 7748 §5 X25519 x-only Montgomery ladder over F_{2^255 - 19}."""
    k = clamp_scalar(scalar_bytes)
    u_arr = bytearray(u_bytes)
    u_arr[31] &= 127   # Mask MSB per RFC 7748
    u = int.from_bytes(u_arr, "little") % P_25519

    x_1 = u
    x_2, z_2 = 1, 0
    x_3, z_3 = u, 1
    swap = 0

    for t in range(254, -1, -1):
        k_t = (k >> t) & 1
        swap ^= k_t
        x_2, x_3 = cswap(swap, x_2, x_3)
        z_2, z_3 = cswap(swap, z_2, z_3)
        swap = k_t

        A = (x_2 + z_2) % P_25519
        AA = (A * A) % P_25519
        B = (x_2 - z_2) % P_25519
        BB = (B * B) % P_25519
        E = (AA - BB) % P_25519
        C = (x_3 + z_3) % P_25519
        D = (x_3 - z_3) % P_25519
        DA = (D * A) % P_25519
        CB = (C * B) % P_25519
        x_3 = pow(DA + CB, 2, P_25519)
        z_3 = (x_1 * pow(DA - CB, 2, P_25519)) % P_25519
        x_2 = (AA * BB) % P_25519
        z_2 = (E * (AA + A24_25519 * E)) % P_25519

    x_2, x_3 = cswap(swap, x_2, x_3)
    z_2, z_3 = cswap(swap, z_2, z_3)
    res = (x_2 * pow(z_2, P_25519 - 2, P_25519)) % P_25519
    return res.to_bytes(32, "little")


def deterministic_nonce(priv_d: int, msg: bytes, n=N_SECP) -> int:
    """EdDSA / RFC-6979-inspired deterministic nonce binding privkey + message."""
    key = priv_d.to_bytes(32, "big")
    digest = hmac.new(key, b"eddsa-nonce-v1|" + msg, hashlib.sha256).digest()
    return (int.from_bytes(digest, "big") % (n - 1)) + 1


def main():
    print("=" * 72)
    print("DAY 23 HACKER LAB · CURVES IN COMBAT (ECDSA, INVALID CURVES & X25519)")
    print("=" * 72)

    # 1. Sony PS3 ECDSA Nonce Reuse Attack on real secp256k1
    print("\n[1] RED TEAM · Sony PS3 ECDSA Nonce-Reuse Attack (secp256k1)")
    victim_d = 0x5053335F4D41535445525F4B45595F323031305F4641494C30564552464C4F57
    victim_Q = ec_mul(victim_d, G_SECP, 0, P_SECP)
    reused_k = 0x0000000000000000000000000000000000000000000000000000000000000004

    m1 = b"PS3 Firmware v3.55 Official Bootloader"
    m2 = b"PS3 Firmware v3.56 Security Patch"
    r1, s1, z1 = ecdsa_sign(victim_d, m1, reused_k)
    r2, s2, z2 = ecdsa_sign(victim_d, m2, reused_k)

    assert ecdsa_verify(victim_Q, m1, (r1, s1))
    assert ecdsa_verify(victim_Q, m2, (r2, s2))
    print(f"  Sig 1 r = {r1:#066x}")
    print(f"  Sig 2 r = {r2:#066x}  <-- IDENTICAL r DETECTED!")

    k_rec, d_rec = recover_privkey_from_reused_nonce((r1, s1), z1, (r2, s2), z2)
    assert k_rec == reused_k and d_rec == victim_d
    print(f"  Recovered nonce k = {k_rec}")
    print(f"  Recovered priv  d = {d_rec:#066x}")
    print(f"  Matches victim  d = {d_rec == victim_d} (FULL KEY COMPROMISE!)")

    # 2. Invalid-Curve Attack + CRT on Naive ECDH
    print("\n[2] RED TEAM · Invalid-Curve Attack + CRT Key Extraction")
    p_toy, a_toy, b_real = 1019, 2, 7  # p ≡ 3 (mod 4)
    bob_secret = 743  # Static ECDH secret key (< 5 * 7 * 11 * 13 = 5005)
    target_primes = [5, 7, 11, 13]
    impostors = find_impostor_subgroup_points(a_toy, b_real, p_toy, target_primes)

    def vulnerable_ecdh_oracle(P_in):
        # BUG: Never checks whether y^2 == x^3 + a*x + b_real (mod p_toy)!
        return ec_mul(bob_secret, P_in, a_toy, p_toy)

    def hardened_ecdh_oracle(P_in):
        x, y = P_in
        if (y * y - (x * x * x + a_toy * x + b_real)) % p_toy != 0:
            raise ValueError("REJECTED: Point not on target curve E_{a,b}!")
        return ec_mul(bob_secret, P_in, a_toy, p_toy)

    residues, moduli = [], []
    for m_i in target_primes:
        b_fake, P_i = impostors[m_i]
        shared = vulnerable_ecdh_oracle(P_i)
        # Brute-force d mod m_i in at most m_i steps!
        d_mod = next(c for c in range(m_i) if ec_mul(c, P_i, a_toy, p_toy) == shared)
        residues.append(d_mod)
        moduli.append(m_i)
        print(f"  Impostor b'={b_fake:3d} (ord={m_i:2d}), P={P_i} -> leaked d ≡ {d_mod} (mod {m_i})")

    recovered_bob, modulus_M = crt(residues, moduli)
    assert recovered_bob == bob_secret
    print(f"  CRT Reconstruction mod {modulus_M}: d_B = {recovered_bob} (exact match: {recovered_bob == bob_secret})")

    # Verify hardened oracle blocks the impostor point immediately
    _, sample_bad_pt = impostors[target_primes[0]]
    try:
        hardened_ecdh_oracle(sample_bad_pt)
        raise AssertionError("Hardened oracle should have rejected impostor point!")
    except ValueError as err:
        print(f"  Hardened Oracle check -> {err}")

    # 3. Blue Team: RFC 7748 §6.1 X25519 Test Vector & Deterministic Nonce
    print("\n[3] BLUE TEAM · RFC 7748 X25519 Montgomery Ladder + Deterministic Nonce")
    alice_priv = bytes.fromhex(
        "77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a"
    )
    bob_priv = bytes.fromhex(
        "5dab087e624a8a4b79e17f8b83800ee66f3bb1292618b6fd1c2f8b27ff88e0eb"
    )
    base_u = (9).to_bytes(32, "little")

    alice_pub = x25519(alice_priv, base_u)
    bob_pub = x25519(bob_priv, base_u)
    shared_ab = x25519(alice_priv, bob_pub)
    shared_ba = x25519(bob_priv, alice_pub)

    expected_shared = "4a5d9d5ba4ce2de1728e3bf480350f25e07e21c947d19e3376f09b3c1e161742"
    assert shared_ab == shared_ba
    assert shared_ab.hex() == expected_shared
    print(f"  Alice Pub (X25519) : {alice_pub.hex()[:32]}...")
    print(f"  Bob   Pub (X25519) : {bob_pub.hex()[:32]}...")
    print(f"  Shared Secret      : {shared_ab.hex()}")
    print(f"  RFC 7748 §6.1 Match: {shared_ab.hex() == expected_shared} (EXACT MATCH!)")

    k_det1 = deterministic_nonce(victim_d, m1)
    k_det2 = deterministic_nonce(victim_d, m2)
    r_d1, _, _ = ecdsa_sign(victim_d, m1, k_det1)
    r_d2, _, _ = ecdsa_sign(victim_d, m2, k_det2)
    assert r_d1 != r_d2
    print(f"  Deterministic Nonce Defense -> r1 != r2 ({r_d1 != r_d2}), immune to PRNG reuse!")
    print("\nALL CRYPTOGRAPHIC EXPLOITS & DEFENSES VERIFIED CLEANLY.")


if __name__ == "__main__":
    main()
