#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 13 Hacker Lab
The Twin Seal (AEAD): Encrypt-then-MAC, AES-GCM & Forbidden Nonce Reuse

Pure Python 3 standard-library-only lab demonstrating:
  1. Exact NIST SP 800-38D GF(2^128) carry-less arithmetic & GHASH engine
  2. The Forbidden Attack (Joux 2006): recovering secret GHASH key H from
     a single repeated AES-GCM nonce and forging arbitrary valid (A, C, T)
  3. Generic composition pitfalls: Encrypt-and-MAC equality leaks, the
     Katz & Lindell shared-key catastrophe (F_k + F_k^-1), and secure EtM
  4. Nonce-Misuse-Resistant AEAD via Synthetic IV (SIV) construction

Run:
  python3 day-13-a2-aead-etm-aes-gcm-and-nonce-misuse.py
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import struct


# =============================================================================
# 1. EXACT NIST SP 800-38D GF(2^128) ARITHMETIC & GHASH
#    Irreducible polynomial: x^128 + x^7 + x^2 + x + 1
#    NIST bit-reflected representation: MSB (bit 127) represents x^0 = 1.
# =============================================================================
GCM_R = 0xE1 << 120  # Reduction constant: 11100001 || 0^120
GF_ONE = 1 << 127    # Multiplicative identity (polynomial 1) in NIST bit order


def gf128_mul(x: int, y: int) -> int:
    """Multiply two 128-bit elements in GF(2^128) using NIST SP 800-38D bit order."""
    z = 0
    v = y
    for i in range(127, -1, -1):
        if (x >> i) & 1:
            z ^= v
        lsb = v & 1
        v >>= 1
        if lsb:
            v ^= GCM_R
    return z


def gf128_pow(base: int, exp: int) -> int:
    """Square-and-multiply exponentiation in GF(2^128)."""
    result = GF_ONE
    cur = base
    while exp > 0:
        if exp & 1:
            result = gf128_mul(result, cur)
        cur = gf128_mul(cur, cur)
        exp >>= 1
    return result


def gf128_inv(x: int) -> int:
    """Multiplicative inverse in GF(2^128) via Fermat: x^(2^128 - 2)."""
    if x == 0:
        raise ZeroDivisionError("0 has no inverse in GF(2^128)")
    return gf128_pow(x, (1 << 128) - 2)


def gf128_sqrt(x: int) -> int:
    """Exact square root in GF(2^128): Frobenius inverse x^(2^127) (127 squarings)."""
    cur = x
    for _ in range(127):
        cur = gf128_mul(cur, cur)
    return cur


def bytes_to_gf(b: bytes) -> int:
    assert len(b) == 16
    return int.from_bytes(b, "big")


def gf_to_bytes(x: int) -> bytes:
    return x.to_bytes(16, "big")


def ghash(h_int: int, aad: bytes, ct: bytes) -> bytes:
    """Exact NIST SP 800-38D GHASH_H(A, C)."""
    def pad16(data: bytes) -> bytes:
        rem = len(data) % 16
        return data if rem == 0 else data + b"\x00" * (16 - rem)

    y = 0
    for buf in (pad16(aad), pad16(ct)):
        for i in range(0, len(buf), 16):
            blk = bytes_to_gf(buf[i : i + 16])
            y = gf128_mul(y ^ blk, h_int)

    # Final length block: 64-bit big-endian bit-lengths of A and C
    len_blk = struct.pack(">QQ", len(aad) * 8, len(ct) * 8)
    y = gf128_mul(y ^ bytes_to_gf(len_blk), h_int)
    return gf_to_bytes(y)


# =============================================================================
# 2. STDLIB-ONLY 128-BIT FEISTEL PRP (DROP-IN FOR AES IN GCM / KL EXAMPLES)
#    Gives a real invertible 128-bit block cipher without third-party packages.
# =============================================================================
class ToyPRP128:
    """4-round balanced Feistel 128-bit PRP backed by SHA-256."""

    def __init__(self, key: bytes) -> None:
        self.key = key

    def _f(self, rnd: int, half: bytes) -> bytes:
        return hashlib.sha256(self.key + bytes([rnd]) + half).digest()[:8]

    def encrypt_block(self, block: bytes) -> bytes:
        assert len(block) == 16
        L, R = block[:8], block[8:]
        for rnd in range(4):
            f_out = self._f(rnd, R)
            L, R = R, bytes(a ^ b for a, b in zip(L, f_out))
        return L + R

    def decrypt_block(self, block: bytes) -> bytes:
        assert len(block) == 16
        L, R = block[:8], block[8:]
        for rnd in range(3, -1, -1):
            f_out = self._f(rnd, L)
            L, R = bytes(a ^ b for a, b in zip(R, f_out)), L
        return L + R


def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


# =============================================================================
# 3. GCM-MODE AEAD (EXACT SP 800-38D STRUCTURE + GHASH OVER GF(2^128))
# =============================================================================
class GCMMode:
    """NIST SP 800-38D GCM using a 128-bit PRP and exact GF(2^128) GHASH."""

    def __init__(self, key: bytes) -> None:
        self.prp = ToyPRP128(key)
        self.H = bytes_to_gf(self.prp.encrypt_block(b"\x00" * 16))

    @staticmethod
    def _j0(nonce: bytes) -> bytes:
        assert len(nonce) == 12, "96-bit nonce required for fast J0 = N || 0^31 || 1"
        return nonce + struct.pack(">I", 1)

    def _ctr_crypt(self, j0: bytes, data: bytes) -> bytes:
        prefix = j0[:12]
        ctr = struct.unpack(">I", j0[12:])[0]
        out = bytearray()
        for off in range(0, len(data), 16):
            ctr = (ctr + 1) & 0xFFFFFFFF  # Encryption starts at inc32(J0) = N || 2
            ks = self.prp.encrypt_block(prefix + struct.pack(">I", ctr))
            chunk = data[off : off + 16]
            out.extend(xor_bytes(chunk, ks[: len(chunk)]))
        return bytes(out)

    def seal(self, nonce: bytes, aad: bytes, plaintext: bytes) -> tuple[bytes, bytes]:
        j0 = self._j0(nonce)
        ct = self._ctr_crypt(j0, plaintext)
        s_mask = self.prp.encrypt_block(j0)
        tag = xor_bytes(ghash(self.H, aad, ct), s_mask)
        return ct, tag

    def open(self, nonce: bytes, aad: bytes, ct: bytes, tag: bytes) -> bytes:
        j0 = self._j0(nonce)
        s_mask = self.prp.encrypt_block(j0)
        expected_tag = xor_bytes(ghash(self.H, aad, ct), s_mask)
        if not hmac.compare_digest(tag, expected_tag):
            raise ValueError("GCM authentication failed (⊥)")
        return self._ctr_crypt(j0, ct)


# =============================================================================
# 4. MISSION 1 & 2: VERIFY GF(2^128) & EXECUTE THE FORBIDDEN ATTACK (JOUX 2006)
# =============================================================================
def mission_forbidden_attack() -> None:
    print("=" * 72)
    print("MISSION 1 & 2 · GF(2^128) GHASH & THE FORBIDDEN NONCE-REUSE ATTACK")
    print("=" * 72)

    # Sanity-check exact GF(2^128) field axioms
    a = bytes_to_gf(secrets.token_bytes(16))
    b = bytes_to_gf(secrets.token_bytes(16))
    c = bytes_to_gf(secrets.token_bytes(16))
    assert gf128_mul(a, gf128_inv(a)) == GF_ONE, "Inverse check failed"
    assert gf128_mul(a ^ b, c) == (gf128_mul(a, c) ^ gf128_mul(b, c)), "Distributivity failed"
    assert gf128_sqrt(gf128_mul(a, a)) == a, "Frobenius sqrt check failed"
    print("[OK] GF(2^128) field axioms verified: a*a^-1 = 1, distributive, sqrt(a^2) = a.")

    # Victim creates a GCM session and accidentally reuses a 96-bit nonce!
    master_key = secrets.token_bytes(16)
    gcm = GCMMode(master_key)
    reused_nonce = b"\xde\xad\xbe\xef" + b"\x00" * 8
    aad = b"hdr:v1|role=user"  # 16 bytes (same AAD for both packets)

    p1 = b"PAY:$00010->ALIC"  # 16-byte plaintext #1
    p2 = b"PAY:$00025->BOB!"  # 16-byte plaintext #2

    c1, t1 = gcm.seal(reused_nonce, aad, p1)
    c2, t2 = gcm.seal(reused_nonce, aad, p2)

    # Attacker only observes (reused_nonce, aad, c1, t1) and (reused_nonce, aad, c2, t2)
    # Algebra:
    #   GHASH(H, A, C) = A*H^3 ^ C*H^2 ^ L*H
    #   T1 ^ T2 = (A^A)*H^3 ^ (C1^C2)*H^2 ^ (L^L)*H ^ (S^S) = (C1 ^ C2) * H^2
    delta_t = bytes_to_gf(xor_bytes(t1, t2))
    delta_c = bytes_to_gf(xor_bytes(c1, c2))
    h_squared = gf128_mul(delta_t, gf128_inv(delta_c))
    recovered_h = gf128_sqrt(h_squared)

    print(f"Victim true GHASH key H     : {gcm.H:032x}")
    print(f"Attacker recovered H (127sq): {recovered_h:032x}")
    assert recovered_h == gcm.H, "Failed to recover GHASH key H!"
    print("[PWN] Exact 128-bit GHASH authentication key H recovered with ZERO brute force!")

    # Step 2: Recover the per-nonce tag mask E_K(J0) = T1 ^ GHASH(H, A, C1)
    recovered_s_mask = xor_bytes(t1, ghash(recovered_h, aad, c1))

    # Step 3: Forge a brand-new privileged packet (even changing AAD and plaintext!)
    # Knowing P1 gives keystream KS = C1 ^ P1 for block 1 under this reused nonce.
    keystream_b1 = xor_bytes(c1, p1)
    evil_aad = b"hdr:v1|role=ROOT"
    evil_pt = b"PAY:$99999->EVE!"
    evil_ct = xor_bytes(evil_pt, keystream_b1)
    forged_tag = xor_bytes(ghash(recovered_h, evil_aad, evil_ct), recovered_s_mask)

    # Victim attempts to verify and decrypt the attacker's forged packet
    decrypted = gcm.open(reused_nonce, evil_aad, evil_ct, forged_tag)
    assert decrypted == evil_pt
    print(f"[FORGED] Victim ACCEPTED forged AAD={evil_aad!r}, PT={decrypted!r}!")
    print(f"         Forged tag: {forged_tag.hex()}\n")


# =============================================================================
# 5. MISSION 3: COMPOSITION SHOWDOWN (E&M LEAK, SHARED-KEY TRAP, SECURE EtM)
# =============================================================================
def mission_composition_showdown() -> None:
    print("=" * 72)
    print("MISSION 3 · E&M LEAKS, KL SHARED-KEY TRAP & SECURE ENCRYPT-THEN-MAC")
    print("=" * 72)

    # (A) Encrypt-and-MAC with deterministic MAC breaks CPA indistinguishability
    k_mac = secrets.token_bytes(32)
    m_attack = b"LAUNCH_MISSILES"
    t_a = hmac.new(k_mac, m_attack, hashlib.sha256).digest()[:16]
    t_b = hmac.new(k_mac, m_attack, hashlib.sha256).digest()[:16]
    assert t_a == t_b
    print(f"[E&M FAIL] Deterministic tag repeats on identical plaintext: {t_a.hex()} == {t_b.hex()}")

    # (B) Katz & Lindell §5.3.1 counterexample: reusing ONE key for Enc and MAC!
    #     Enc_k(m) = F_k(m || r)  [CPA-secure for 8-byte m + 8-byte random r]
    #     Mac_k(c) = F_k^-1(c)    [strongly unforgeable fixed-length MAC]
    shared_k = secrets.token_bytes(16)
    prp = ToyPRP128(shared_k)
    secret_msg = b"TOPSECRT"  # 8 bytes
    rand_pad = secrets.token_bytes(8)
    c_shared = prp.encrypt_block(secret_msg + rand_pad)
    t_shared = prp.decrypt_block(c_shared)  # Mac_k(c) = F_k^-1(F_k(m||r)) = m||r!
    assert t_shared[:8] == secret_msg
    print(f"[KEY-REUSE FAIL] EtM with k_E == k_M leaked plaintext in tag: {t_shared[:8]!r}")

    # (C) Production-grade Encrypt-then-MAC with domain-separated keys & AAD framing
    master = secrets.token_bytes(32)
    k_enc = hmac.new(master, b"etm-v1-enc", hashlib.sha256).digest()[:16]
    k_auth = hmac.new(master, b"etm-v1-mac", hashlib.sha256).digest()
    enc_prp = ToyPRP128(k_enc)

    def etm_seal(nonce: bytes, aad: bytes, pt: bytes) -> tuple[bytes, bytes]:
        # AES-CTR style keystream from 12-byte nonce + 4-byte counter
        out = bytearray()
        for idx, off in enumerate(range(0, len(pt), 16), start=1):
            ks = enc_prp.encrypt_block(nonce + struct.pack(">I", idx))
            chunk = pt[off : off + 16]
            out.extend(xor_bytes(chunk, ks[: len(chunk)]))
        ct = bytes(out)
        # Horton Principle framing: unambiguous lengths for nonce, AAD, and ciphertext
        mac_input = struct.pack(">III", len(nonce), len(aad), len(ct)) + nonce + aad + ct
        tag = hmac.new(k_auth, mac_input, hashlib.sha256).digest()
        return ct, tag

    def etm_open(nonce: bytes, aad: bytes, ct: bytes, tag: bytes) -> bytes:
        mac_input = struct.pack(">III", len(nonce), len(aad), len(ct)) + nonce + aad + ct
        expected = hmac.new(k_auth, mac_input, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            raise ValueError("EtM rejected BEFORE decryption (⊥)")
        out = bytearray()
        for idx, off in enumerate(range(0, len(ct), 16), start=1):
            ks = enc_prp.encrypt_block(nonce + struct.pack(">I", idx))
            chunk = ct[off : off + 16]
            out.extend(xor_bytes(chunk, ks[: len(chunk)]))
        return bytes(out)

    nonce = secrets.token_bytes(12)
    ct, tag = etm_seal(nonce, b"seq=42|dir=A->B", b"Vault key rotates at dawn.")
    assert etm_open(nonce, b"seq=42|dir=A->B", ct, tag) == b"Vault key rotates at dawn."

    # Active adversary flips 1 bit in ciphertext and 1 bit in AAD -> both rejected before Dec!
    tampered_ct = bytes([ct[0] ^ 1]) + ct[1:]
    rejected = 0
    for test_aad, test_ct in [(b"seq=42|dir=A->B", tampered_ct), (b"seq=42|dir=B->A", ct)]:
        try:
            etm_open(nonce, test_aad, test_ct, tag)
        except ValueError:
            rejected += 1
    assert rejected == 2
    print("[EtM OK] Independent-key EtM verified valid packet and rejected both tampered CT & AAD.\n")


# =============================================================================
# 6. MISSION 4: NONCE-MISUSE-RESISTANT AEAD (SYNTHETIC IV / SIV)
# =============================================================================
def mission_siv_misuse_resistance() -> None:
    print("=" * 72)
    print("MISSION 4 · SYNTHETIC IV (SIV): SURVIVING REPEATED NONCES")
    print("=" * 72)

    k1_prf = secrets.token_bytes(32)
    k2_enc = secrets.token_bytes(16)
    prp = ToyPRP128(k2_enc)

    def siv_ctr(siv_16: bytes, data: bytes) -> bytes:
        # Clear top bits like RFC 5297 convention or increment 128-bit counter
        ctr_int = int.from_bytes(siv_16, "big")
        out = bytearray()
        for idx, off in enumerate(range(0, len(data), 16)):
            blk = ((ctr_int + idx) % (1 << 128)).to_bytes(16, "big")
            ks = prp.encrypt_block(blk)
            chunk = data[off : off + 16]
            out.extend(xor_bytes(chunk, ks[: len(chunk)]))
        return bytes(out)

    def siv_seal(nonce: bytes, aad: bytes, pt: bytes) -> tuple[bytes, bytes]:
        # Pass 1 (requires full plaintext in memory -> non-streamable):
        # Compute Synthetic IV T = PRF(K1, len-framed(N, A, P))
        framed = struct.pack(">III", len(nonce), len(aad), len(pt)) + nonce + aad + pt
        siv = hmac.new(k1_prf, framed, hashlib.sha256).digest()[:16]
        # Pass 2: Encrypt P using SIV as the CTR initial value!
        ct = siv_ctr(siv, pt)
        return siv, ct

    def siv_open(nonce: bytes, aad: bytes, siv: bytes, ct: bytes) -> bytes:
        pt = siv_ctr(siv, ct)
        framed = struct.pack(">III", len(nonce), len(aad), len(pt)) + nonce + aad + pt
        expected = hmac.new(k1_prf, framed, hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(siv, expected):
            raise ValueError("SIV authentication failed (⊥)")
        return pt

    same_nonce = b"\x00" * 12  # Worst-case all-zero repeated nonce!
    aad = b"session=99"
    m1 = b"ATTACK AT DAWN! "
    m2 = b"ATTACK AT DUSK! "  # Shares 11-byte prefix with m1!

    siv1, c1 = siv_seal(same_nonce, aad, m1)
    siv2, c2 = siv_seal(same_nonce, aad, m2)
    siv1_dup, c1_dup = siv_seal(same_nonce, aad, m1)

    assert siv_open(same_nonce, aad, siv1, c1) == m1
    assert siv_open(same_nonce, aad, siv2, c2) == m2
    # Crucial MRAE property: identical prefix does NOT produce identical ciphertext prefix!
    assert c1[:11] != c2[:11]
    assert xor_bytes(c1, c2) != xor_bytes(m1, m2)
    # Only exact duplicate (N, A, P) produces equal output:
    assert (siv1, c1) == (siv1_dup, c1_dup)

    print(f"Repeated nonce N=0^96 with 11-byte shared plaintext prefix:")
    print(f"  C1 = {c1.hex()}  (SIV1={siv1.hex()[:16]}...)")
    print(f"  C2 = {c2.hex()}  (SIV2={siv2.hex()[:16]}...)")
    print(f"  C1 ^ C2 = {xor_bytes(c1, c2).hex()}  !=  P1 ^ P2 = {xor_bytes(m1, m2).hex()}")
    print("[SIV OK] Zero keystream reuse, zero prefix leak, zero H key recovery!")


if __name__ == "__main__":
    mission_forbidden_attack()
    mission_composition_showdown()
    mission_siv_misuse_resistance()
    print("\nALL DAY 13 AEAD RED/BLUE MISSIONS PASSED.")
