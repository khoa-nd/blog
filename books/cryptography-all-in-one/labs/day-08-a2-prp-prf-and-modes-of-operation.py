#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 08 Hacker Lab
PRPs, PRFs & Modes of Operation: ECB Penguins to Random CTR

Synthesizes:
  - Katz & Lindell (3E) §3.5–3.6 (PRFs, PRPs, Switching Lemma, Chained CBC CPA Break, CTR)
  - Practical Cryptography Ch. 5 (IV Hygiene, CBC vs CTR, §5.8 Collision Leakage)
  - Serious Cryptography Ch. 4 (ECB Tux Penguin, PKCS#7 Padding, Nonce Uniqueness)
  - Stanford CS255 Lecture 4 (PRP/PRF Switching Lemma & IND-CPA Modes)

Standard-library-only Python 3 (no external packages required).
"""

import hashlib
import math
import secrets
import struct


# ==============================================================================
# 0. COMPACT PURE-PYTHON AES-128 PRP (NIST FIPS-197, Encrypt + Decrypt)
# ==============================================================================

def _gf_mul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = ((a << 1) & 0xFF) ^ (0x1B if hi else 0)
        b >>= 1
    return p


def _gf_inv(a: int) -> int:
    if a == 0:
        return 0
    r, b, e = 1, a, 254
    while e:
        if e & 1:
            r = _gf_mul(r, b)
        b = _gf_mul(b, b)
        e >>= 1
    return r


def _rotl8(x: int, r: int) -> int:
    return ((x << r) | (x >> (8 - r))) & 0xFF


SBOX = bytes(
    _gf_inv(x) ^ _rotl8(_gf_inv(x), 1) ^ _rotl8(_gf_inv(x), 2)
    ^ _rotl8(_gf_inv(x), 3) ^ _rotl8(_gf_inv(x), 4) ^ 0x63
    for x in range(256)
)
INV_SBOX = bytes(SBOX.index(i) for i in range(256))
RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)


class AES128:
    """Minimal NIST FIPS-197 AES-128 block cipher (128-bit key, 128-bit block)."""

    def __init__(self, key: bytes):
        if len(key) != 16:
            raise ValueError("AES-128 requires a 16-byte key")
        w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
        for i in range(4, 44):
            t = w[i - 1][:]
            if i % 4 == 0:
                t = [SBOX[t[1]], SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
                t[0] ^= RCON[i // 4 - 1]
            w.append([w[i - 4][j] ^ t[j] for j in range(4)])
        self.rks = [bytes(sum(w[4 * r:4 * r + 4], [])) for r in range(11)]

    @staticmethod
    def _shift_rows(s: list[int], inv: bool = False) -> list[int]:
        out = [0] * 16
        for r in range(4):
            for c in range(4):
                sc = (c - r) % 4 if inv else (c + r) % 4
                out[r + 4 * c] = s[r + 4 * sc]
        return out

    @staticmethod
    def _mix_cols(s: list[int], inv: bool = False) -> list[int]:
        mat = (
            ((14, 11, 13, 9), (9, 14, 11, 13), (13, 9, 14, 11), (11, 13, 9, 14))
            if inv else
            ((2, 3, 1, 1), (1, 2, 3, 1), (1, 1, 2, 3), (3, 1, 1, 2))
        )
        out = [0] * 16
        for c in range(4):
            col = s[4 * c:4 * c + 4]
            for r in range(4):
                out[r + 4 * c] = (
                    _gf_mul(mat[r][0], col[0]) ^ _gf_mul(mat[r][1], col[1]) ^
                    _gf_mul(mat[r][2], col[2]) ^ _gf_mul(mat[r][3], col[3])
                )
        return out

    def encrypt_block(self, block: bytes) -> bytes:
        assert len(block) == 16
        s = [b ^ k for b, k in zip(block, self.rks[0])]
        for r in range(1, 11):
            s = [SBOX[b] for b in s]
            s = self._shift_rows(s, inv=False)
            if r < 10:
                s = self._mix_cols(s, inv=False)
            s = [b ^ k for b, k in zip(s, self.rks[r])]
        return bytes(s)

    def decrypt_block(self, block: bytes) -> bytes:
        assert len(block) == 16
        s = [b ^ k for b, k in zip(block, self.rks[10])]
        for r in range(9, -1, -1):
            s = self._shift_rows(s, inv=True)
            s = [INV_SBOX[b] for b in s]
            s = [b ^ k for b, k in zip(s, self.rks[r])]
            if r > 0:
                s = self._mix_cols(s, inv=True)
        return bytes(s)


def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


# ==============================================================================
# 1. MODES OF OPERATION (ECB, CBC + PKCS#7, CTR)
# ==============================================================================

def pkcs7_pad(data: bytes, block_size: int = 16) -> bytes:
    pad_len = block_size - (len(data) % block_size)
    return data + bytes([pad_len] * pad_len)


def pkcs7_unpad(padded: bytes, block_size: int = 16) -> bytes:
    if not padded or len(padded) % block_size != 0:
        raise ValueError("Invalid padded length")
    pad_len = padded[-1]
    if pad_len < 1 or pad_len > block_size or padded[-pad_len:] != bytes([pad_len] * pad_len):
        raise ValueError("Invalid PKCS#7 padding")
    return padded[:-pad_len]


def ecb_encrypt(cipher: AES128, pt: bytes) -> bytes:
    padded = pkcs7_pad(pt)
    return b"".join(cipher.encrypt_block(padded[i:i + 16]) for i in range(0, len(padded), 16))


def cbc_encrypt(cipher: AES128, pt: bytes, iv: bytes | None = None) -> tuple[bytes, bytes]:
    iv = iv if iv is not None else secrets.token_bytes(16)
    padded = pkcs7_pad(pt)
    prev, out = iv, []
    for i in range(0, len(padded), 16):
        c = cipher.encrypt_block(xor_bytes(padded[i:i + 16], prev))
        out.append(c)
        prev = c
    return iv, b"".join(out)


def cbc_decrypt(cipher: AES128, iv: bytes, ct: bytes) -> bytes:
    prev, out = iv, []
    for i in range(0, len(ct), 16):
        c = ct[i:i + 16]
        out.append(xor_bytes(cipher.decrypt_block(c), prev))
        prev = c
    return pkcs7_unpad(b"".join(out))


def ctr_crypt(cipher: AES128, nonce12: bytes, data: bytes, start_counter: int = 0) -> bytes:
    """RFC-style 96-bit nonce + 32-bit big-endian block counter (encryption-only PRP!)."""
    assert len(nonce12) == 12
    out = bytearray()
    for blk_idx, offset in enumerate(range(0, len(data), 16)):
        ctr_blk = nonce12 + struct.pack(">I", (start_counter + blk_idx) & 0xFFFFFFFF)
        ks = cipher.encrypt_block(ctr_blk)
        chunk = data[offset:offset + 16]
        out.extend(xor_bytes(chunk, ks[:len(chunk)]))
    return bytes(out)


# ==============================================================================
# 2. RED TEAM DEMO A: ECB PENGUIN SILHOUETTE LEAKAGE
# ==============================================================================

def demo_ecb_penguin() -> None:
    print("=" * 74)
    print("[DEMO 1] RED TEAM: ECB 'GHOST OF TUX' PATTERN LEAKAGE VS CBC & CTR")
    print("=" * 74)
    # 8x8 pixel-tile penguin silhouette where each tile is a 16-byte plaintext block
    tux_rows = [
        "..####..",
        ".#o##o#.",
        ".##YY##.",
        ".#....#.",
        "#......#",
        "#......#",
        ".#....#.",
        "..Y..Y..",
    ]
    tile_map = {
        ".": b"\x00" * 16,  # background
        "#": b"\x11" * 16,  # black feathers
        "o": b"\xEE" * 16,  # white eye
        "Y": b"\xFF" * 16,  # yellow beak/feet
    }
    raw_bitmap = b"".join(tile_map[ch] for row in tux_rows for ch in row)
    key = secrets.token_bytes(16)
    aes = AES128(key)

    ecb_ct = b"".join(aes.encrypt_block(raw_bitmap[i:i + 16]) for i in range(0, len(raw_bitmap), 16))
    _, cbc_ct = cbc_encrypt(aes, raw_bitmap)
    cbc_ct = cbc_ct[:len(raw_bitmap)]
    ctr_ct = ctr_crypt(aes, secrets.token_bytes(12), raw_bitmap)

    def count_unique_blocks(buf: bytes) -> int:
        return len({buf[i:i + 16] for i in range(0, len(buf), 16)})

    ecb_blocks = [ecb_ct[i:i + 16] for i in range(0, len(ecb_ct), 16)]
    palette = {}
    glyphs = [" ", "@", "*", "+"]
    rendered = []
    for r in range(8):
        line = ""
        for c in range(8):
            blk = ecb_blocks[r * 8 + c]
            if blk not in palette:
                palette[blk] = glyphs[len(palette) % len(glyphs)]
            line += palette[blk] * 2
        rendered.append(line)

    print(f"Plaintext distinct 16-byte tiles : {count_unique_blocks(raw_bitmap)} / 64")
    print(f"AES-ECB distinct ciphertext blks : {count_unique_blocks(ecb_ct)} / 64  <-- STRUCTURE PRESERVED!")
    print(f"AES-CBC distinct ciphertext blks : {count_unique_blocks(cbc_ct)} / 64  (CPA-secure)")
    print(f"AES-CTR distinct ciphertext blks : {count_unique_blocks(ctr_ct)} / 64  (CPA-secure)")
    print("\nCiphertext-only silhouette recovered from AES-ECB (no key!):")
    for line in rendered:
        print("  |" + line + "|")
    assert count_unique_blocks(ecb_ct) == 4
    assert count_unique_blocks(cbc_ct) == 64
    assert count_unique_blocks(ctr_ct) == 64


# ==============================================================================
# 3. RED TEAM DEMO B: CHAINED-IV CBC IND-CPA BREAK (SSL 3.0 / TLS 1.0 BEAST)
# ==============================================================================

def demo_chained_cbc_beast_break() -> None:
    print("\n" + "=" * 74)
    print("[DEMO 2] RED TEAM: CHAINED-IV CBC CHOSEN-PLAINTEXT BREAK (KL FIG. 3.7)")
    print("=" * 74)
    key = secrets.token_bytes(16)
    aes = AES128(key)

    # Stateful TLS 1.0-style chained CBC: next IV = last ciphertext block
    iv_state = secrets.token_bytes(16)

    def chained_cbc_oracle(msg_block: bytes) -> bytes:
        nonlocal iv_state
        assert len(msg_block) == 16
        c = aes.encrypt_block(xor_bytes(msg_block, iv_state))
        iv_state = c
        return c

    m0 = b"PAY_BOB_0000100$"
    m1 = b"PAY_EVE_9999999$"
    secret_bit = secrets.randbits(1)
    victim_msg = m1 if secret_bit else m0

    # Victim encrypts secret message with initial public IV0
    iv0 = iv_state
    c1 = chained_cbc_oracle(victim_msg)

    # Attacker knows iv0, observes c1 (which becomes next IV!), and probes m0:
    # Choose m_probe = iv0 ^ m0 ^ c1  =>  CBC input = m_probe ^ c1 = iv0 ^ m0
    m_probe = xor_bytes(xor_bytes(iv0, m0), c1)
    c_probe = chained_cbc_oracle(m_probe)

    guessed_bit = 0 if c_probe == c1 else 1
    print(f"Initial public IV0 : {iv0.hex()}")
    print(f"Victim C1          : {c1.hex()}  (becomes predictable IV1!)")
    print(f"Chosen probe block : {m_probe.hex()}")
    print(f"Probe ciphertext   : {c_probe.hex()}")
    print(f"Match (C_probe==C1): {c_probe == c1}  => Guessed bit={guessed_bit}, Actual={secret_bit}")
    assert guessed_bit == secret_bit, "Chained-CBC IND-CPA break must succeed 100%!"
    print("[+] IND-CPA broken with advantage 1.0 (predictable IV cancels out!)")


# ==============================================================================
# 4. RED TEAM DEMO C: CTR NONCE REUSE & CBC BIRTHDAY COLLISION LEAKAGE (PC §5.8)
# ==============================================================================

def _toy_16bit_prp(key: bytes, x: int) -> int:
    """Balanced 4-round Feistel PRP on 16-bit blocks for birthday-bound simulation."""
    l_half, r_half = (x >> 8) & 0xFF, x & 0xFF
    for r in range(4):
        f = hashlib.sha256(key + bytes([r, r_half])).digest()[0]
        l_half, r_half = r_half, l_half ^ f
    return (l_half << 8) | r_half


def demo_ctr_reuse_and_switching_lemma() -> None:
    print("\n" + "=" * 74)
    print("[DEMO 3] RED TEAM: CTR NONCE REUSE & PRP/PRF BIRTHDAY COLLISION LEAKAGE")
    print("=" * 74)
    aes = AES128(secrets.token_bytes(16))
    reused_nonce = secrets.token_bytes(12)
    p1 = b"ATTACK AT DAWN: NORTH GATE"
    p2 = b"ABORT MISSION : SAFE HOUSE"
    c1 = ctr_crypt(aes, reused_nonce, p1)
    c2 = ctr_crypt(aes, reused_nonce, p2)

    recovered_p2 = xor_bytes(xor_bytes(c1, c2), p1)
    print(f"CTR Nonce Reuse -> C1^C2 == P1^P2 : {xor_bytes(c1, c2) == xor_bytes(p1, p2)}")
    print(f"Recovered P2 from known P1        : {recovered_p2.decode()}")
    assert recovered_p2 == p2

    # Birthday collision in CBC on n=16-bit block cipher (expected around 2^(n/2) = 256 blocks)
    # PC §5.8: When C_i == C_j, P_i ^ P_j == C_{i-1} ^ C_{j-1} leaks exact plaintext XOR!
    n = 16
    toy_key = secrets.token_bytes(16)
    seen: dict[int, tuple[int, int, int]] = {}  # c_i -> (idx, p_i, c_{i-1})
    prev_c = secrets.randbits(n)
    collision_info = None
    for idx in range(1, 2000):
        p_i = secrets.randbits(n)
        c_i = _toy_16bit_prp(toy_key, p_i ^ prev_c)
        if c_i in seen:
            j, p_j, c_jm1 = seen[c_i]
            collision_info = (j, idx, p_j, p_i, c_jm1, prev_c, c_i)
            break
        seen[c_i] = (idx, p_i, prev_c)
        prev_c = c_i

    assert collision_info is not None
    j, i, p_j, p_i, c_jm1, c_im1, c_val = collision_info
    leaked_xor = c_im1 ^ c_jm1
    true_xor = p_i ^ p_j
    switching_bound = (i * (i - 1)) / (2 ** (n + 1))
    print(f"\n16-bit CBC Birthday Collision at block #{i} (collided with #{j}, C=0x{c_val:04x}):")
    print(f"  Exact leaked P_i ^ P_j = C_{{i-1}} ^ C_{{j-1}} = 0x{leaked_xor:04x} (actual: 0x{true_xor:04x})")
    print(f"  PRP/PRF Switching Lemma bound q(q-1)/2^(n+1) at q={i}: {switching_bound:.4f}")
    assert leaked_xor == true_xor


# ==============================================================================
# 5. BLUE TEAM VERIFICATION: NIST FIPS-197 + SAFE CBC/CTR + RANDOM ACCESS
# ==============================================================================

def demo_blue_team_verification() -> None:
    print("\n" + "=" * 74)
    print("[DEMO 4] BLUE TEAM: NIST AES-128 VECTOR, PKCS#7 CBC & RANDOM-ACCESS CTR")
    print("=" * 74)
    nist_k = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    nist_p = bytes.fromhex("00112233445566778899aabbccddeeff")
    nist_c = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")

    aes = AES128(nist_k)
    assert aes.encrypt_block(nist_p) == nist_c
    assert aes.decrypt_block(nist_c) == nist_p
    print(f"NIST FIPS-197 AES-128 round-trip : PASS ({nist_c.hex()})")

    # CBC round-trip on arbitrary length + exact block multiple (adds full 16-byte pad)
    for msg in [b"Short!", b"EXACTLY_16_BYTES", b"Variable length payload for AES-CBC mode."]:
        iv, ct = cbc_encrypt(aes, msg)
        assert cbc_decrypt(aes, iv, ct) == msg
    print("AES-CBC + PKCS#7 round-trips     : PASS (arbitrary & block-aligned lengths)")

    # CTR random-access decryption of block #2 without touching blocks #0 or #1
    nonce = secrets.token_bytes(12)
    long_pt = b"Block0_Header___" + b"Block1_Metadata_" + b"Block2_Target!!!" + b"Tail"
    ct = ctr_crypt(aes, nonce, long_pt, start_counter=1)
    # Decrypt ONLY block index 2 (bytes 32..48) directly using start_counter = 1 + 2 = 3
    block2_pt = ctr_crypt(aes, nonce, ct[32:48], start_counter=3)
    assert block2_pt == b"Block2_Target!!!"
    assert len(ct) == len(long_pt)  # zero padding expansion!
    print(f"AES-CTR random-access block #2   : PASS ({block2_pt.decode()!r}, 0-byte pad overhead)")


if __name__ == "__main__":
    demo_ecb_penguin()
    demo_chained_cbc_beast_break()
    demo_ctr_reuse_and_switching_lemma()
    demo_blue_team_verification()
    print("\nAll Day 08 Red/Blue cryptographic verifications PASSED.")
