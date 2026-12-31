#!/usr/bin/env python3
"""
Cryptography - All-in-one | Day 21 Lab
ElGamal & The KEM/DEM Pact: Malleability, Subgroup Traps & IND-CCA2 DHIES

Pure Python 3 standard-library lab demonstrating:
  1. Katz & Lindell Example 12.17 verification + Textbook ElGamal malleability
     (auction bid scaling and 1-query CCA decryption oracle break).
  2. Small-subgroup confinement key-bit leak when Decaps omits the c in G check.
  3. Full IND-CCA2 DHIES hybrid encryption (Hashed ElGamal KEM + EtM AEAD DEM)
     and verification that every active tampering vector aborts cleanly.
"""

import hashlib
import hmac
import secrets
import struct

# 128-bit verified safe prime p = 2q + 1 (both p and q are prime).
# Subgroup G of quadratic residues mod p has prime order q = (p - 1) // 2.
P_128 = 170141183460469231731687303715884114527  # prime (127-bit)
Q_128 = (P_128 - 1) // 2                          # 85070591730234615865843651857942057263 (prime)
G_128 = 4                                         # 2^2 mod p -> generator of QR subgroup G


def is_probable_prime(n: int, rounds: int = 24) -> bool:
    """Deterministic-style Miller-Rabin primality check."""
    if n < 2:
        return False
    for small in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n == small:
            return True
        if n % small == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def in_qr_subgroup(elem: int, p: int, q: int) -> bool:
    """Verify elem is a non-trivial element of the prime-order subgroup G."""
    return 1 < elem < p and pow(elem, q, p) == 1


# ============================================================================
# ACT I: TEXTBOOK ELGAMAL & MULTIPLICATIVE MALLEABILITY (KL 12.4.1 & 12.4.4)
# ============================================================================

def elgamal_encrypt(p: int, q: int, g: int, h: int, m: int, y: int | None = None):
    if y is None:
        y = secrets.randbelow(q - 1) + 1
    c1 = pow(g, y, p)
    c2 = (pow(h, y, p) * m) % p
    return c1, c2


def elgamal_decrypt(p: int, x: int, c1: int, c2: int) -> int:
    s = pow(c1, x, p)
    return (c2 * pow(s, -1, p)) % p


def act1_elgamal_malleability() -> None:
    print("=" * 72)
    print("ACT I: Textbook ElGamal (KL Ex. 12.17) & CCA Malleability Exploits")
    print("=" * 72)

    # 1. Exact verification of Katz & Lindell 3E Example 12.17
    p_ex, q_ex, g_ex, x_ex = 167, 83, 4, 37
    h_ex = pow(g_ex, x_ex, p_ex)
    assert h_ex == 76
    c1_ex, c2_ex = elgamal_encrypt(p_ex, q_ex, g_ex, h_ex, m=65, y=71)
    assert (c1_ex, c2_ex) == (132, 44)
    assert elgamal_decrypt(p_ex, x_ex, c1_ex, c2_ex) == 65
    print(f"[KL Ex. 12.17] p=167, q=83, g=4, h=76, Enc(65, y=71)=({c1_ex}, {c2_ex}) -> Dec=65 [OK]")

    # 2. 128-bit safe-prime group: Auction bid scaling + 1-query CCA oracle
    assert is_probable_prime(P_128) and is_probable_prime(Q_128)
    assert in_qr_subgroup(G_128, P_128, Q_128)

    sk_x = secrets.randbelow(Q_128 - 2) + 2
    pk_h = pow(G_128, sk_x, P_128)

    # Encode a secret bid into the quadratic residue subgroup G (square mod p)
    raw_bid = 5000
    m_group = pow(raw_bid, 2, P_128)  # guaranteed in G
    assert in_qr_subgroup(m_group, P_128, Q_128)
    c1, c2 = elgamal_encrypt(P_128, Q_128, G_128, pk_h, m_group)

    # Exploit A: Homomorphic bid forgery without knowing m_group
    alpha = pow(3, 2, P_128)  # alpha = 9 in G
    forged_c = (c1, (c2 * alpha) % P_128)
    assert forged_c != (c1, c2)
    decrypted_forged = elgamal_decrypt(P_128, sk_x, *forged_c)
    assert decrypted_forged == (m_group * alpha) % P_128
    print(f"[Malleability] Forged Enc(9 * m) without sk -> Dec matches 9*m [BROKEN]")

    # Exploit B: 1-query IND-CCA2 oracle breaks secrecy completely
    def cca_decryption_oracle(q_c1: int, q_c2: int) -> int:
        if (q_c1, q_c2) == (c1, c2):
            raise PermissionError("Oracle forbids querying the challenge ciphertext!")
        return elgamal_decrypt(P_128, sk_x, q_c1, q_c2)

    factor = pow(2, 2, P_128)  # 4 in G
    oracle_out = cca_decryption_oracle(c1, (c2 * factor) % P_128)
    recovered_m = (oracle_out * pow(factor, -1, P_128)) % P_128
    assert recovered_m == m_group
    print(f"[CCA Oracle]   1 query Dec(c1, 4*c2) / 4 recovered exact hidden m [BROKEN]")

    # Exploit C: Ciphertext re-randomization
    r = secrets.randbelow(Q_128 - 1) + 1
    rerand = ((c1 * pow(G_128, r, P_128)) % P_128, (c2 * pow(pk_h, r, P_128)) % P_128)
    assert rerand != (c1, c2) and elgamal_decrypt(P_128, sk_x, *rerand) == m_group
    print(f"[Re-randomize] Fresh ciphertext (c1*g^r, c2*h^r) decrypts to same m [OK]\n")


# ============================================================================
# ACT II: SMALL-SUBGROUP CONFINEMENT LEAK ON UNCHECKED DH-KEM (KL 12.4.4)
# ============================================================================

def kdf_dhies(c_kem: int, shared_secret: int) -> tuple[bytes, bytes]:
    """Derive independent (k_enc, k_mac) bound to both c_kem and shared secret."""
    blob = c_kem.to_bytes(16, "big") + shared_secret.to_bytes(16, "big")
    k_enc = hashlib.sha256(b"DHIES-ENC|" + blob).digest()
    k_mac = hashlib.sha256(b"DHIES-MAC|" + blob).digest()
    return k_enc, k_mac


def act2_small_subgroup_leak() -> None:
    print("=" * 72)
    print("ACT II: Small-Subgroup Confinement Leak (Missing c in G Guard)")
    print("=" * 72)

    sk_x = secrets.randbelow(Q_128 - 2) + 2
    evil_c = P_128 - 1  # -1 mod p has order 2 (NOT in prime-order subgroup G!)
    assert pow(evil_c, 2, P_128) == 1 and not in_qr_subgroup(evil_c, P_128, Q_128)

    # Vulnerable receiver omits `in_qr_subgroup(c, p, q)`
    def vulnerable_decaps(c_in: int) -> tuple[bytes, bytes]:
        ss = pow(c_in, sk_x, P_128)  # (-1)^x mod p is either 1 or p-1!
        return kdf_dhies(c_in, ss)

    # Mallory probes with MAC forged under candidate ss = 1 (x even)
    victim_k_enc, victim_k_mac = vulnerable_decaps(evil_c)
    _, mac_if_even = kdf_dhies(evil_c, 1)
    _, mac_if_odd = kdf_dhies(evil_c, P_128 - 1)

    leaked_lsb = 0 if hmac.compare_digest(victim_k_mac, mac_if_even) else 1
    assert leaked_lsb == (sk_x & 1)
    print(f"[Subgroup Trap] Sent c = p - 1 (order 2). True x LSB = {sk_x & 1}, "
          f"leaked LSB = {leaked_lsb} [SECRET BIT LEAKED]\n")


# ============================================================================
# ACT III: IND-CCA2 DHIES HYBRID ENCRYPTION (KL Construction 12.19 & 12.23)
# ============================================================================

def ctr_sha256_xor(key: bytes, nonce: bytes, data: bytes) -> bytes:
    """Stdlib CTR-mode stream cipher built from SHA-256 PRF."""
    out = bytearray(len(data))
    counter = 0
    for offset in range(0, len(data), 32):
        block = hashlib.sha256(key + nonce + struct.pack(">Q", counter)).digest()
        chunk = data[offset:offset + 32]
        for i, b in enumerate(chunk):
            out[offset + i] = b ^ block[i]
        counter += 1
    return bytes(out)


def dhies_encrypt(p: int, q: int, g: int, pk_h: int, plaintext: bytes) -> tuple[int, bytes, bytes, bytes]:
    """IND-CCA2 DHIES: Hashed ElGamal KEM + Encrypt-then-MAC DEM."""
    y = secrets.randbelow(q - 1) + 1
    c_kem = pow(g, y, p)
    ss = pow(pk_h, y, p)
    k_enc, k_mac = kdf_dhies(c_kem, ss)

    nonce = secrets.token_bytes(16)
    c_dem = ctr_sha256_xor(k_enc, nonce, plaintext)
    # Authenticate KEM ciphertext + nonce + DEM ciphertext (full domain binding)
    tag = hmac.new(k_mac, c_kem.to_bytes(16, "big") + nonce + c_dem, hashlib.sha256).digest()
    return c_kem, nonce, c_dem, tag


def dhies_decrypt(p: int, q: int, sk_x: int, ct: tuple[int, bytes, bytes, bytes]) -> bytes | None:
    """Strict IND-CCA2 decapsulation: Guard c in G -> Derive -> Verify MAC -> Decrypt."""
    c_kem, nonce, c_dem, tag = ct
    # Step 0 (Mandatory): Subgroup membership validation
    if not in_qr_subgroup(c_kem, p, q):
        return None
    ss = pow(c_kem, sk_x, p)
    k_enc, k_mac = kdf_dhies(c_kem, ss)
    expected_tag = hmac.new(k_mac, c_kem.to_bytes(16, "big") + nonce + c_dem, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        return None
    return ctr_sha256_xor(k_enc, nonce, c_dem)


def act3_dhies_cca2_vault() -> None:
    print("=" * 72)
    print("ACT III: Full IND-CCA2 DHIES Hybrid Vault (KEM + EtM DEM)")
    print("=" * 72)

    sk_x = secrets.randbelow(Q_128 - 2) + 2
    pk_h = pow(G_128, sk_x, P_128)
    secret_scroll = (
        b"Arbitrary-length bulk payload: KEM/DEM achieves asymmetric distribution "
        b"at symmetric throughput with full IND-CCA2 non-malleability."
    )

    c_kem, nonce, c_dem, tag = dhies_encrypt(P_128, Q_128, G_128, pk_h, secret_scroll)
    recovered = dhies_decrypt(P_128, Q_128, sk_x, (c_kem, nonce, c_dem, tag))
    assert recovered == secret_scroll
    print(f"[Honest Round-Trip] Decrypted {len(recovered)} bytes cleanly [PASS]")

    # Attack 1: Flip 1 bit in DEM ciphertext
    tampered_dem = bytearray(c_dem)
    tampered_dem[-1] ^= 0x01
    assert dhies_decrypt(P_128, Q_128, sk_x, (c_kem, nonce, bytes(tampered_dem), tag)) is None
    print("[Tamper 1 · DEM Bit-Flip]      Rejected -> perp (MAC mismatch) [PASS]")

    # Attack 2: Malleate KEM ciphertext (c_kem * g mod p)
    tampered_kem = (c_kem * G_128) % P_128
    assert dhies_decrypt(P_128, Q_128, sk_x, (tampered_kem, nonce, c_dem, tag)) is None
    print("[Tamper 2 · KEM Re-Randomize]  Rejected -> perp (key + MAC fail) [PASS]")

    # Attack 3: Order-2 subgroup injection (c_kem = p - 1)
    assert dhies_decrypt(P_128, Q_128, sk_x, (P_128 - 1, nonce, c_dem, tag)) is None
    print("[Tamper 3 · Order-2 c = p - 1] Blocked at c in G guard -> perp [PASS]")

    # Attack 4: Trivial identity element (c_kem = 1)
    assert dhies_decrypt(P_128, Q_128, sk_x, (1, nonce, c_dem, tag)) is None
    print("[Tamper 4 · Identity c = 1]    Blocked at c in G guard -> perp [PASS]")

    print("\nALL DAY 21 CRYPTOGRAPHIC ASSERTIONS PASSED.")


if __name__ == "__main__":
    act1_elgamal_malleability()
    act2_small_subgroup_leak()
    act3_dhies_cca2_vault()
