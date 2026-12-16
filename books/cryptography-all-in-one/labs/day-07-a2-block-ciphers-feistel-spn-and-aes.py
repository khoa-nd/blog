#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 07 Lab
The Cipher Forge: Feistel Labyrinths, SPNs & AES Internals

Python 3 standard-library-only lab demonstrating:
  1. Pure-Python FIPS-197 AES-128 built algebraically over GF(2^8) = F_2[x]/(x^8+x^4+x^3+x+1)
     and verified against official NIST test vectors.
  2. Blue-Team Avalanche & Component Ablation Audit (proving why ShiftRows and MixColumns
     are indispensable against 32-bit column and 8-bit byte codebook attacks).
  3. Red-Team Cryptanalysis:
       - 2-Round Feistel PRP Distinguisher (non-invertible SHA-256 F function!)
       - Biryukov-Wagner Slide Attack on an identical-round 64-round toy cipher
       - Reversing AES KeyExpansion from Round Key K_10 back to Master Key K_0
"""

from __future__ import annotations

import hashlib
import secrets


# =============================================================================
# 1. ALGEBRAIC AES-128 ENGINE OVER GF(2^8) (NIST FIPS-197)
# =============================================================================

def gf_mul(a: int, b: int) -> int:
    """Multiply two bytes in GF(2^8) modulo x^8 + x^4 + x^3 + x + 1 (0x11B)."""
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def gf_inv(a: int) -> int:
    """Multiplicative inverse in GF(2^8) via a^254 (with 0 -> 0)."""
    if a == 0:
        return 0
    res, base, exp = 1, a, 254
    while exp:
        if exp & 1:
            res = gf_mul(res, base)
        base = gf_mul(base, base)
        exp >>= 1
    return res


def _rotl8(x: int, r: int) -> int:
    return ((x << r) | (x >> (8 - r))) & 0xFF


def build_aes_sboxes() -> tuple[list[int], list[int]]:
    """Derive AES S-box and inverse S-box directly from GF(2^8) inverse + affine map."""
    sbox = [0] * 256
    inv_sbox = [0] * 256
    for x in range(256):
        inv = gf_inv(x)
        y = inv ^ _rotl8(inv, 1) ^ _rotl8(inv, 2) ^ _rotl8(inv, 3) ^ _rotl8(inv, 4) ^ 0x63
        sbox[x] = y
        inv_sbox[y] = x
    return sbox, inv_sbox


SBOX, INV_SBOX = build_aes_sboxes()
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def add_round_key(state: list[int], rk: list[int]) -> list[int]:
    return [s ^ k for s, k in zip(state, rk)]


def sub_bytes(state: list[int], inv: bool = False) -> list[int]:
    box = INV_SBOX if inv else SBOX
    return [box[b] for b in state]


def shift_rows(state: list[int], inv: bool = False) -> list[int]:
    """AES column-major 4x4 state: state[row + 4*col]."""
    out = [0] * 16
    for r in range(4):
        for c in range(4):
            src_c = (c - r) % 4 if inv else (c + r) % 4
            out[r + 4 * c] = state[r + 4 * src_c]
    return out


def mix_columns(state: list[int], inv: bool = False) -> list[int]:
    """MDS linear diffusion over GF(2^8) with branch number 5."""
    out = [0] * 16
    mat = (
        [[14, 11, 13, 9], [9, 14, 11, 13], [13, 9, 14, 11], [11, 13, 9, 14]]
        if inv
        else [[2, 3, 1, 1], [1, 2, 3, 1], [1, 1, 2, 3], [3, 1, 1, 2]]
    )
    for c in range(4):
        col = [state[r + 4 * c] for r in range(4)]
        for r in range(4):
            val = 0
            for j in range(4):
                val ^= gf_mul(mat[r][j], col[j])
            out[r + 4 * c] = val
    return out


def key_expansion(key: bytes) -> list[list[int]]:
    """Expand 16-byte AES-128 key into 11 round keys (44 x 4-byte words)."""
    assert len(key) == 16
    words = [list(key[i : i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        temp = words[i - 1][:]
        if i % 4 == 0:
            temp = [SBOX[b] for b in temp[1:] + temp[:1]]
            temp[0] ^= RCON[i // 4 - 1]
        words.append([a ^ b for a, b in zip(words[i - 4], temp)])
    return [sum(words[4 * r : 4 * (r + 1)], []) for r in range(11)]


def aes128_encrypt(
    key: bytes,
    pt: bytes,
    *,
    use_shift_rows: bool = True,
    use_mix_columns: bool = True,
    trace: bool = False,
) -> bytes | tuple[bytes, list[bytes]]:
    assert len(key) == 16 and len(pt) == 16
    rks = key_expansion(key)
    st = add_round_key(list(pt), rks[0])
    history = [bytes(st)]
    for r in range(1, 11):
        st = sub_bytes(st)
        if use_shift_rows:
            st = shift_rows(st)
        if r < 10 and use_mix_columns:
            st = mix_columns(st)
        st = add_round_key(st, rks[r])
        history.append(bytes(st))
    return (bytes(st), history) if trace else bytes(st)


def aes128_decrypt(key: bytes, ct: bytes) -> bytes:
    assert len(key) == 16 and len(ct) == 16
    rks = key_expansion(key)
    st = add_round_key(list(ct), rks[10])
    for r in range(9, -1, -1):
        st = shift_rows(st, inv=True)
        st = sub_bytes(st, inv=True)
        st = add_round_key(st, rks[r])
        if r > 0:
            st = mix_columns(st, inv=True)
    return bytes(st)


def hamming_bits(a: bytes, b: bytes) -> int:
    return sum((x ^ y).bit_count() for x, y in zip(a, b))


# =============================================================================
# 2. RED-TEAM DEMO A: 2-ROUND FEISTEL DISTINGUISHER (KL §7.2.2)
# =============================================================================

def feistel_f(round_key: bytes, half: bytes) -> bytes:
    """Deliberately non-invertible PRF round function (truncated SHA-256)."""
    return hashlib.sha256(round_key + half).digest()[:4]


def feistel_encrypt(keys: list[bytes], block: bytes) -> bytes:
    l_half, r_half = block[:4], block[4:]
    for k in keys:
        f_out = feistel_f(k, r_half)
        l_half, r_half = r_half, bytes(a ^ b for a, b in zip(l_half, f_out))
    return l_half + r_half


def feistel_decrypt(keys: list[bytes], block: bytes) -> bytes:
    """Inverts any Feistel network by calling F FORWARD in reverse key order."""
    l_half, r_half = block[:4], block[4:]
    for k in reversed(keys):
        prev_r = l_half
        f_out = feistel_f(k, prev_r)
        prev_l = bytes(a ^ b for a, b in zip(r_half, f_out))
        l_half, r_half = prev_l, prev_r
    return l_half + r_half


# =============================================================================
# 3. RED-TEAM DEMO B: SLIDE ATTACK ON IDENTICAL-ROUND CIPHER (SC Ch.4)
# =============================================================================

def toy_round(state: int, rk: int) -> int:
    """16-bit SPN round with identical round key (vulnerable to slide attacks!)."""
    x = state ^ rk
    hi, lo = SBOX[(x >> 8) & 0xFF], SBOX[x & 0xFF]
    # Bit-level rotate by 3 across 16 bits
    y = ((hi << 8) | lo)
    return ((y << 3) | (y >> 13)) & 0xFFFF


def inv_toy_linear_sbox(y: int) -> int:
    """Invert rotation + S-box to recover (state ^ rk)."""
    unrot = ((y >> 3) | (y << 13)) & 0xFFFF
    hi, lo = INV_SBOX[(unrot >> 8) & 0xFF], INV_SBOX[unrot & 0xFF]
    return (hi << 8) | lo


def toy_identical_rounds_encrypt(pt: int, rk: int, rounds: int = 64) -> int:
    st = pt
    for _ in range(rounds):
        st = toy_round(st, rk)
    return st


# =============================================================================
# 4. RED-TEAM DEMO C: REVERSING AES KEY EXPANSION FROM K_10 (SC Ch.4)
# =============================================================================

def invert_aes128_key_schedule(rk10: list[int]) -> bytes:
    """Given ONLY final round key K_10, deterministically recover master key K_0."""
    words = [rk10[4 * j : 4 * (j + 1)] for j in range(4)]
    for r in range(10, 0, -1):
        w3_prev = [a ^ b for a, b in zip(words[3], words[2])]
        w2_prev = [a ^ b for a, b in zip(words[2], words[1])]
        w1_prev = [a ^ b for a, b in zip(words[1], words[0])]
        # Recompute g(w3_prev) to recover w0_prev
        g = [SBOX[b] for b in w3_prev[1:] + w3_prev[:1]]
        g[0] ^= RCON[r - 1]
        w0_prev = [a ^ b for a, b in zip(words[0], g)]
        words = [w0_prev, w1_prev, w2_prev, w3_prev]
    return bytes(sum(words, []))


def main() -> None:
    print("=" * 72)
    print("DAY 07 LAB · THE CIPHER FORGE: FEISTEL, SPNs & AES INTERNALS")
    print("=" * 72)

    # 1. Verify Pure-Python AES-128 against NIST FIPS-197 Appendix C.1
    nist_key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    nist_pt = bytes.fromhex("00112233445566778899aabbccddeeff")
    expected_ct = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
    actual_ct = aes128_encrypt(nist_key, nist_pt)
    recovered_pt = aes128_decrypt(nist_key, actual_ct)
    assert actual_ct == expected_ct, f"AES mismatch: {actual_ct.hex()}"
    assert recovered_pt == nist_pt, "AES decryption mismatch!"
    print("\n[1] NIST FIPS-197 AES-128 Algebraic Engine (GF(2^8))")
    print(f"    S-box(0x00)=0x{SBOX[0]:02x}, S-box(0x53)=0x{SBOX[0x53]:02x} (matches FIPS-197)")
    print(f"    Key : {nist_key.hex()}")
    print(f"    PT  : {nist_pt.hex()}")
    print(f"    CT  : {actual_ct.hex()}  [VERIFIED == NIST C.1]")
    print(f"    DEC : {recovered_pt.hex()}  [EXACT INVERSE]")

    # 2. Avalanche & Ablation Audit
    pt_flip = bytes([nist_pt[0] ^ 0x01]) + nist_pt[1:]
    _, h_full_a = aes128_encrypt(nist_key, nist_pt, trace=True)
    _, h_full_b = aes128_encrypt(nist_key, pt_flip, trace=True)
    _, h_noshift_a = aes128_encrypt(nist_key, nist_pt, use_shift_rows=False, trace=True)
    _, h_noshift_b = aes128_encrypt(nist_key, pt_flip, use_shift_rows=False, trace=True)
    _, h_nomix_a = aes128_encrypt(nist_key, nist_pt, use_mix_columns=False, trace=True)
    _, h_nomix_b = aes128_encrypt(nist_key, pt_flip, use_mix_columns=False, trace=True)

    print("\n[2] Blue-Team Avalanche & Component Ablation (1-bit input flip)")
    print("    Round | Full AES (bits/bytes) | No ShiftRows      | No MixColumns")
    print("    ------+-----------------------+-------------------+------------------")
    for r in (0, 1, 2, 3, 5, 10):
        bf = hamming_bits(h_full_a[r], h_full_b[r])
        yf = sum(x != y for x, y in zip(h_full_a[r], h_full_b[r]))
        bs = hamming_bits(h_noshift_a[r], h_noshift_b[r])
        ys = sum(x != y for x, y in zip(h_noshift_a[r], h_noshift_b[r]))
        bm = hamming_bits(h_nomix_a[r], h_nomix_b[r])
        ym = sum(x != y for x, y in zip(h_nomix_a[r], h_nomix_b[r]))
        print(f"     R{r:02d}  | {bf:3d} bits ({yf:2d}/16 B)   | {bs:3d} bits ({ys:2d}/16 B) | {bm:3d} bits ({ym:2d}/16 B)")
    assert sum(x != y for x, y in zip(h_noshift_a[10], h_noshift_b[10])) <= 4
    assert sum(x != y for x, y in zip(h_nomix_a[10], h_nomix_b[10])) == 1
    print("    -> Ablation proved: No ShiftRows leaks 4 independent 32-bit columns;")
    print("       No MixColumns leaks 16 independent 1-byte substitution tables!")

    # 3. 2-Round Feistel Invertibility + Distinguisher
    fkeys = [secrets.token_bytes(16), secrets.token_bytes(16)]
    p1 = b"\xaa\xbb\xcc\xdd\x11\x22\x33\x44"
    p2 = b"\x00\x11\x22\x33\x11\x22\x33\x44"  # Same R0 = 11223344!
    c1 = feistel_encrypt(fkeys, p1)
    c2 = feistel_encrypt(fkeys, p2)
    assert feistel_decrypt(fkeys, c1) == p1
    lhs = bytes(a ^ b for a, b in zip(c1[:4], c2[:4]))
    rhs = bytes(a ^ b for a, b in zip(p1[:4], p2[:4]))
    assert lhs == rhs
    print("\n[3] Red-Team A · 2-Round Feistel Distinguisher (Non-Invertible SHA-256 F)")
    print(f"    Invertible with one-way F? YES (Dec(Enc(P1)) == P1)")
    print(f"    Shared R0 = 11223344 -> L2^L2' = {lhs.hex()} == L0^L0' = {rhs.hex()} (Pr = 1!)")

    # 4. Slide Attack on 64 Identical Rounds
    secret_rk = secrets.randbelow(0x10000)
    # Birthday bound for 16-bit block is 2^8 = 256; collect pairs until a slid pair hits
    pairs: dict[int, int] = {}
    recovered_rk = None
    while recovered_rk is None:
        target = len(pairs) + 512
        while len(pairs) < target:
            pt = secrets.randbelow(0x10000)
            if pt not in pairs:
                pairs[pt] = toy_identical_rounds_encrypt(pt, secret_rk, rounds=64)
        pts = list(pairs.items())
        for i, (p_a, c_a) in enumerate(pts):
            for j, (p_b, c_b) in enumerate(pts):
                if i == j:
                    continue
                # If (p_a, p_b) is a slid pair: R(p_a)=p_b AND R(c_a)=c_b
                cand_k = inv_toy_linear_sbox(p_b) ^ p_a
                if toy_round(c_a, cand_k) == c_b:
                    test_p, test_c = pts[(i + 1) % len(pts)]
                    if toy_identical_rounds_encrypt(test_p, cand_k, rounds=64) == test_c:
                        recovered_rk = cand_k
                        break
            if recovered_rk is not None:
                break
    assert recovered_rk == secret_rk, "Slide attack failed to recover key!"
    print("\n[4] Red-Team B · Slide Attack Against 64 Identical Rounds")
    print(f"    Rounds: 64 | Known pairs sampled: {len(pairs)} (birthday bound ~2^8 = 256)")
    print(f"    Secret K = 0x{secret_rk:04x}  |  Recovered via slid pair = 0x{recovered_rk:04x} [BROKEN]")

    # 5. Reversing AES KeyExpansion from Round Key K_10
    rand_master = secrets.token_bytes(16)
    all_rks = key_expansion(rand_master)
    recovered_master = invert_aes128_key_schedule(all_rks[10])
    assert recovered_master == rand_master
    print("\n[5] Red-Team C · Reversing AES-128 KeyExpansion from Leaked K_10")
    print(f"    Leaked K_10   : {bytes(all_rks[10]).hex()}")
    print(f"    Recovered K_0 : {recovered_master.hex()}")
    print(f"    Actual    K_0 : {rand_master.hex()}  [100% RECOVERED]")
    print("\nAll Day 07 verifications passed cleanly.")


if __name__ == "__main__":
    main()
