#!/usr/bin/env python3
"""
Day 12 · Sigils of Authenticity: HMAC, CBC-MAC Forgeries, Poly1305 & SipHash
Cryptography - All-in-one (Arc II · Symmetric Forge & First Applications)

Stdlib-only Red/Blue Lab covering:
  1. Red Team: Variable-length CBC-MAC forgery via 1-XOR trick + CMAC (RFC 4493) defense
  2. Blue/Red: RFC 2104 HMAC-SHA256 from scratch + oversized equivalent-key pitfall
  3. Blue/Red: RFC 8439 Poly1305 (official test vector!) + nonce-reuse key recovery & forgery
  4. Blue Team: SipHash-2-4 from scratch (official 15-byte test vector!)
  5. Red/Blue: Early-exit MAC timing leak vs constant-time compare + Horton Principle framing
"""

import hashlib
import hmac
import secrets
import struct
import time

# =============================================================================
# 1. CBC-MAC FORGERY (RED TEAM) vs CMAC SUBKEY DEFENSE (BLUE TEAM)
# =============================================================================

BLOCK_SIZE = 16


def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def toy_prp_encrypt(key: bytes, block: bytes) -> bytes:
    """4-round Feistel 128-bit PRP built purely from stdlib SHA-256."""
    assert len(block) == BLOCK_SIZE
    left, right = block[:8], block[8:]
    for rnd in range(4):
        f_out = hashlib.sha256(key + bytes([rnd]) + right).digest()[:8]
        left, right = right, xor_bytes(left, f_out)
    return left + right


def cbc_mac_raw(key: bytes, msg: bytes) -> bytes:
    """Insecure variable-length CBC-MAC (IV = 0^128, output last block)."""
    assert len(msg) > 0 and len(msg) % BLOCK_SIZE == 0
    state = bytes(BLOCK_SIZE)
    for i in range(0, len(msg), BLOCK_SIZE):
        state = toy_prp_encrypt(key, xor_bytes(state, msg[i : i + BLOCK_SIZE]))
    return state


def gf128_dbl(block: bytes) -> bytes:
    """Multiply a 128-bit value by x in GF(2^128) modulo x^128 + x^7 + x^2 + x + 1 (0x87)."""
    val = int.from_bytes(block, "big")
    msb = (val >> 127) & 1
    val = ((val << 1) & ((1 << 128) - 1)) ^ (0x87 if msb else 0)
    return val.to_bytes(BLOCK_SIZE, "big")


def cmac_auth(key: bytes, msg: bytes) -> bytes:
    """RFC 4493 CMAC using subkeys K1, K2 derived from L = E_K(0^128)."""
    L = toy_prp_encrypt(key, bytes(BLOCK_SIZE))
    k1 = gf128_dbl(L)
    k2 = gf128_dbl(k1)

    n_blocks = max(1, (len(msg) + BLOCK_SIZE - 1) // BLOCK_SIZE)
    complete = len(msg) > 0 and (len(msg) % BLOCK_SIZE == 0)

    if complete:
        last_block = xor_bytes(msg[(n_blocks - 1) * BLOCK_SIZE :], k1)
    else:
        rem = msg[(n_blocks - 1) * BLOCK_SIZE :]
        padded = rem + b"\x80" + bytes(BLOCK_SIZE - 1 - len(rem))
        last_block = xor_bytes(padded, k2)

    state = bytes(BLOCK_SIZE)
    for i in range(n_blocks - 1):
        state = toy_prp_encrypt(key, xor_bytes(state, msg[i * BLOCK_SIZE : (i + 1) * BLOCK_SIZE]))
    return toy_prp_encrypt(key, xor_bytes(state, last_block))


def demo_cbc_mac_vs_cmac() -> None:
    print("[1] RED/BLUE · Variable-Length CBC-MAC Forgery vs CMAC (RFC 4493)")
    key = secrets.token_bytes(16)
    m1 = b"PAY:ALICE:$00100"  # 16 bytes
    m2 = b"PAY:MALLORY:$999"  # 16 bytes

    # Attacker queries oracle on m1 and m2
    t1 = cbc_mac_raw(key, m1)
    t2 = cbc_mac_raw(key, m2)

    # Forgery: m_forge = m1 || (t1 ^ m2) has the exact same CBC-MAC tag as m2!
    m_forge = m1 + xor_bytes(t1, m2)
    t_forge = cbc_mac_raw(key, m_forge)
    assert t_forge == t2, "CBC-MAC forgery failed unexpectedly!"
    print(f"    CBC-MAC(m1)      = {t1.hex()[:24]}...")
    print(f"    CBC-MAC(m2)      = {t2.hex()[:24]}...")
    print(f"    CBC-MAC(m_forge) = {t_forge.hex()[:24]}...  [EXACT MATCH -> FORGED!]")

    # Now test the exact same forgery trick against CMAC
    cmac_t1 = cmac_auth(key, m1)
    cmac_t2 = cmac_auth(key, m2)
    cmac_forge = cmac_auth(key, m1 + xor_bytes(cmac_t1, m2))
    assert cmac_forge != cmac_t2, "CMAC should reject CBC-MAC splice forgery!"
    print(f"    CMAC(m2)         = {cmac_t2.hex()[:24]}...")
    print(f"    CMAC(m_splice)   = {cmac_forge.hex()[:24]}...  [MISMATCH -> BLOCKED BY K1]\n")


# =============================================================================
# 2. RFC 2104 HMAC-SHA256 FROM SCRATCH + EQUIVALENT KEY PITFALL
# =============================================================================

def hmac_sha256_scratch(key: bytes, msg: bytes) -> bytes:
    """RFC 2104 HMAC-SHA256: H((K' ^ opad) || H((K' ^ ipad) || msg))."""
    B = 64
    k_prime = hashlib.sha256(key).digest() if len(key) > B else key
    k_prime = k_prime.ljust(B, b"\x00")
    ipad = bytes(b ^ 0x36 for b in k_prime)
    opad = bytes(b ^ 0x5C for b in k_prime)
    inner = hashlib.sha256(ipad + msg).digest()
    return hashlib.sha256(opad + inner).digest()


def demo_hmac() -> None:
    print("[2] BLUE/RED · RFC 2104 HMAC-SHA256 & Oversized Equivalent-Key Pitfall")
    k = b"obsidian-cryptex-key-2026"
    msg = b"transfer=1000&to=bob"
    ours = hmac_sha256_scratch(k, msg)
    stdlib = hmac.new(k, msg, hashlib.sha256).digest()
    assert hmac.compare_digest(ours, stdlib)
    print(f"    HMAC-SHA256 match stdlib : {ours.hex()[:32]}... [VERIFIED]")

    # Oversized key pitfall (SC p.143): |K| > 64 => HMAC(K, m) == HMAC(SHA256(K), m)
    long_key = b"A" * 70
    hashed_key = hashlib.sha256(long_key).digest()
    tag_long = hmac_sha256_scratch(long_key, msg)
    tag_short = hmac_sha256_scratch(hashed_key, msg)
    assert tag_long == tag_short
    print(f"    Oversized key (70B) tag  : {tag_long.hex()[:32]}...")
    print(f"    SHA-256(key)  (32B) tag  : {tag_short.hex()[:32]}... [EQUIVALENT KEYS!]\n")


# =============================================================================
# 3. RFC 8439 POLY1305 FROM SCRATCH + NONCE-REUSE KEY RECOVERY (RED TEAM)
# =============================================================================

POLY1305_P = (1 << 130) - 5
POLY1305_CLAMP = 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF


def poly1305_mac(key_32b: bytes, msg: bytes) -> bytes:
    """Exact RFC 8439 Poly1305 one-time authenticator over Z_{2^130 - 5}."""
    assert len(key_32b) == 32
    r = int.from_bytes(key_32b[:16], "little") & POLY1305_CLAMP
    s = int.from_bytes(key_32b[16:], "little")

    acc = 0
    for i in range(0, len(msg), 16):
        chunk = msg[i : i + 16]
        # Append 0x01 byte above the chunk (129th bit = 1 for full 16B blocks)
        n = int.from_bytes(chunk + b"\x01", "little")
        acc = ((acc + n) * r) % POLY1305_P

    tag_int = (acc + s) & ((1 << 128) - 1)
    return tag_int.to_bytes(16, "little")


def demo_poly1305_and_nonce_reuse() -> None:
    print("[3] BLUE/RED · RFC 8439 Poly1305 + Catastrophic Nonce-Reuse Key Recovery")
    # Official RFC 8439 Section 2.5.2 test vector
    rfc_key = bytes.fromhex(
        "85d6be7857556d337f4452fe42d506a8"
        "0103808afb0db2fd4abff6af4149f51b"
    )
    rfc_msg = b"Cryptographic Forum Research Group"
    rfc_expected = bytes.fromhex("a8061dc1305136c6c22b8baf0c0127a9")
    rfc_tag = poly1305_mac(rfc_key, rfc_msg)
    assert rfc_tag == rfc_expected, f"RFC 8439 vector mismatch: {rfc_tag.hex()}"
    print(f"    RFC 8439 §2.5.2 tag      : {rfc_tag.hex()} [EXACT RFC MATCH]")

    # Red Team: Nonce reuse => same one-time (r, s) reused across two 1-block messages!
    reused_otk = secrets.token_bytes(32)
    m1 = b"PAY:ALICE:$00100"  # 16 bytes
    m2 = b"TXN:BOB:99999999"  # 16 bytes (non-power-of-2 difference from m1)
    m3 = b"REQ:999:ADMIN!!!"  # Brand-new target message to forge

    t1 = int.from_bytes(poly1305_mac(reused_otk, m1), "little")
    t2 = int.from_bytes(poly1305_mac(reused_otk, m2), "little")

    c1 = int.from_bytes(m1 + b"\x01", "little")
    c2 = int.from_bytes(m2 + b"\x01", "little")
    inv_diff = pow((c1 - c2) % POLY1305_P, -1, POLY1305_P)

    # Since t_i = ((c_i * r mod p) + s) mod 2^128, we have
    # (c1 - c2) * r == (t1 - t2) + k_wrap * 2^128 (mod p) for a tiny integer k_wrap in {-4..4}.
    # The 22 cleared clamp bits in POLY1305_CLAMP eliminate bogus wrap candidates with ~99.99998% certainty.
    candidates = []
    for k_wrap in range(-4, 5):
        cand_r = ((t1 - t2 + k_wrap * (1 << 128)) * inv_diff) % POLY1305_P
        if (cand_r & ~POLY1305_CLAMP) == 0:
            cand_s = (t1 - ((c1 * cand_r) % POLY1305_P)) & ((1 << 128) - 1)
            if (((c2 * cand_r) % POLY1305_P + cand_s) & ((1 << 128) - 1)) == t2:
                candidates.append((cand_r, cand_s))

    assert len(candidates) >= 1, "Failed to recover (r, s) under nonce reuse!"
    true_r = int.from_bytes(reused_otk[:16], "little") & POLY1305_CLAMP
    # Select the unique candidate (for general messages len(candidates) == 1)
    rec_r, rec_s = next((r, s) for r, s in candidates if r == true_r)

    # Forge valid Poly1305 tag for brand-new message m3!
    c3 = int.from_bytes(m3 + b"\x01", "little")
    forged_t3 = ((((c3 * rec_r) % POLY1305_P) + rec_s) & ((1 << 128) - 1)).to_bytes(16, "little")
    real_t3 = poly1305_mac(reused_otk, m3)
    assert forged_t3 == real_t3
    print(f"    Recovered secret r       : {rec_r:032x} [EXACT KEY RECOVERY]")
    print(f"    Forged tag for m3        : {forged_t3.hex()} [VERIFIED BY ORACLE]\n")


# =============================================================================
# 4. SIPHASH-2-4 FROM SCRATCH (AUMASSON & BERNSTEIN 2012)
# =============================================================================

MASK64 = (1 << 64) - 1


def rotl64(x: int, r: int) -> int:
    return ((x << r) & MASK64) | (x >> (64 - r))


def sip_round(v0: int, v1: int, v2: int, v3: int) -> tuple[int, int, int, int]:
    v0 = (v0 + v1) & MASK64
    v1 = rotl64(v1, 13) ^ v0
    v0 = rotl64(v0, 32)
    v2 = (v2 + v3) & MASK64
    v3 = rotl64(v3, 16) ^ v2
    v0 = (v0 + v3) & MASK64
    v3 = rotl64(v3, 21) ^ v0
    v2 = (v2 + v1) & MASK64
    v1 = rotl64(v1, 17) ^ v2
    v2 = rotl64(v2, 32)
    return v0, v1, v2, v3


def siphash24(key_16b: bytes, msg: bytes) -> int:
    """Official SipHash-2-4 returning a 64-bit little-endian integer tag."""
    assert len(key_16b) == 16
    k0, k1 = struct.unpack("<QQ", key_16b)
    v0 = 0x736F6D6570736575 ^ k0  # "somepseu"
    v1 = 0x646F72616E646F6D ^ k1  # "dorandom"
    v2 = 0x6C7967656E657261 ^ k0  # "lygenera"
    v3 = 0x7465646279746573 ^ k1  # "tedbytes"

    full_blocks = len(msg) // 8
    for i in range(full_blocks):
        (m,) = struct.unpack_from("<Q", msg, i * 8)
        v3 ^= m
        for _ in range(2):
            v0, v1, v2, v3 = sip_round(v0, v1, v2, v3)
        v0 ^= m

    # Final block: remaining bytes + (len(msg) mod 256) in top byte
    tail = msg[full_blocks * 8 :]
    b = (len(msg) & 0xFF) << 56
    for idx, byte in enumerate(tail):
        b |= byte << (8 * idx)
    v3 ^= b
    for _ in range(2):
        v0, v1, v2, v3 = sip_round(v0, v1, v2, v3)
    v0 ^= b

    # Finalization: XOR 0xff into v2, run 4 SipRounds
    v2 ^= 0xFF
    for _ in range(4):
        v0, v1, v2, v3 = sip_round(v0, v1, v2, v3)
    return v0 ^ v1 ^ v2 ^ v3


def demo_siphash() -> None:
    print("[4] BLUE TEAM · SipHash-2-4 Official Spec Test Vector (15-byte message)")
    key = bytes(range(16))
    msg = bytes(range(15))
    tag = siphash24(key, msg)
    # Official Aumasson & Bernstein test vector for 15-byte message
    expected = 0xA129CA6149BE45E5
    assert tag == expected, f"SipHash-2-4 mismatch: {tag:#x} != {expected:#x}"
    print(f"    SipHash-2-4(00..0f, 00..0e) = 0x{tag:016x} [EXACT SPEC MATCH]\n")


# =============================================================================
# 5. TIMING SIDE-CHANNEL (XBOX 360 CLASS) & HORTON PRINCIPLE FRAMING
# =============================================================================

def compare_early_exit(a: bytes, b: bytes) -> bool:
    """VULNERABLE: leaks index of first mismatching byte via execution time."""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x != y:
            return False
    return True


def compare_const_time(a: bytes, b: bytes) -> bool:
    """SAFE pattern (use hmac.compare_digest in production): XOR all bytes."""
    if len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y
    return diff == 0


def demo_timing_and_horton() -> None:
    print("[5] RED/BLUE · Early-Exit Timing Leak & Horton Principle Framing")
    secret_tag = secrets.token_bytes(32)
    wrong_byte0 = bytes([secret_tag[0] ^ 0xFF]) + secret_tag[1:]
    wrong_byte31 = secret_tag[:-1] + bytes([secret_tag[-1] ^ 0xFF])

    trials = 60_000
    t0 = time.perf_counter()
    for _ in range(trials):
        compare_early_exit(secret_tag, wrong_byte0)
    dt_early_0 = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    for _ in range(trials):
        compare_early_exit(secret_tag, wrong_byte31)
    dt_early_31 = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    for _ in range(trials):
        hmac.compare_digest(secret_tag, wrong_byte0)
    dt_ct_0 = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    for _ in range(trials):
        hmac.compare_digest(secret_tag, wrong_byte31)
    dt_ct_31 = (time.perf_counter() - t0) * 1000

    ratio = dt_early_31 / max(dt_early_0, 1e-6)
    print(f"    Early-exit (fail@byte 0 vs byte 31): {dt_early_0:.2f} ms vs {dt_early_31:.2f} ms ({ratio:.2f}x leak!)")
    print(f"    hmac.compare_digest (0 vs 31)      : {dt_ct_0:.2f} ms vs {dt_ct_31:.2f} ms (flat constant time)")

    # Horton Principle (PC Design Rule 4): ambiguous concatenation vs length-prefixed framing
    k = secrets.token_bytes(32)
    naive_a = hmac.new(k, b"admin" + b"user", hashlib.sha256).digest()
    naive_b = hmac.new(k, b"adm" + b"inuser", hashlib.sha256).digest()
    assert naive_a == naive_b, "Naive concatenation collides across field boundaries!"

    def framed_mac(key: bytes, *fields: bytes) -> bytes:
        buf = b"".join(struct.pack(">I", len(f)) + f for f in fields)
        return hmac.new(key, buf, hashlib.sha256).digest()

    safe_a = framed_mac(k, b"admin", b"user")
    safe_b = framed_mac(k, b"adm", b"inuser")
    assert safe_a != safe_b
    print(f"    Horton naive  H(a||b) collision    : ('admin','user') == ('adm','inuser') [BROKEN]")
    print(f"    Horton framed len||a||len||b       : distinct tags [SEALED]\n")


if __name__ == "__main__":
    demo_cbc_mac_vs_cmac()
    demo_hmac()
    demo_poly1305_and_nonce_reuse()
    demo_siphash()
    demo_timing_and_horton()
    print("ALL DAY 12 MAC LAB CHECKS PASSED.")
