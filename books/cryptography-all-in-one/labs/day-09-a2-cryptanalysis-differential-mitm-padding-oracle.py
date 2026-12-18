#!/usr/bin/env python3
"""
Day 09 Hacker Lab: Breaking the Forge — MitM, Differential Trails & Padding Oracles
Cryptography - All-in-one (Arc II · Symmetric Forge & First Applications)

Standard-library-only Python 3 lab demonstrating three foundational breaks:
  1. Meet-in-the-Middle (MitM) against Double Encryption (2^32 keyspace -> ~2^17 ops)
  2. Differential Cryptanalysis on Katz & Lindell §7.2.6's 4-round 16-bit SPN
  3. Byte-by-byte CBC PKCS#7 Padding Oracle Attack + Encrypt-then-MAC Defense
"""

from collections import defaultdict
import hashlib
import hmac
import secrets
import struct
import time


# =============================================================================
# LAB 1: MEET-IN-THE-MIDDLE ATTACK ON DOUBLE ENCRYPTION (KL §7.2.4 · SC Ch.4)
# =============================================================================

def toy_prp_enc(key16: int, block32: int) -> int:
    """4-round balanced Feistel PRP: 16-bit key, 32-bit block (stdlib-only)."""
    L = (block32 >> 16) & 0xFFFF
    R = block32 & 0xFFFF
    for r in range(4):
        digest = hashlib.blake2s(
            struct.pack(">HHB", key16, R, r), digest_size=2
        ).digest()
        f_out = struct.unpack(">H", digest)[0]
        L, R = R, L ^ f_out
    return ((L & 0xFFFF) << 16) | (R & 0xFFFF)


def toy_prp_dec(key16: int, block32: int) -> int:
    """Inverse of toy_prp_enc."""
    L = (block32 >> 16) & 0xFFFF
    R = block32 & 0xFFFF
    for r in reversed(range(4)):
        digest = hashlib.blake2s(
            struct.pack(">HHB", key16, L, r), digest_size=2
        ).digest()
        f_out = struct.unpack(">H", digest)[0]
        L, R = R ^ f_out, L
    return ((L & 0xFFFF) << 16) | (R & 0xFFFF)


def double_enc(k1: int, k2: int, block32: int) -> int:
    return toy_prp_enc(k2, toy_prp_enc(k1, block32))


def run_mitm_lab() -> None:
    print("=" * 72)
    print("LAB 1 · MEET-IN-THE-MIDDLE ATTACK ON DOUBLE ENCRYPTION (n=12, 2n=24)")
    print("=" * 72)
    # 12-bit subkeys (24-bit combined keyspace) keep runtime instant (<0.2s)
    # while illustrating the exact 2^(2n) -> 2^(n+1) collapse.
    KEY_BITS = 12
    KEY_SPACE = 1 << KEY_BITS
    secret_k1 = secrets.randbelow(KEY_SPACE)
    secret_k2 = secrets.randbelow(KEY_SPACE)

    p1, p2 = 0xCAFEBABE, 0xDEADBEEF
    c1 = double_enc(secret_k1, secret_k2, p1)
    c2 = double_enc(secret_k1, secret_k2, p2)

    t0 = time.perf_counter()
    # Phase 1: Forward table z = E_{k1}(p1)
    fwd_table: dict[int, list[int]] = defaultdict(list)
    for k1 in range(KEY_SPACE):
        fwd_table[toy_prp_enc(k1, p1)].append(k1)

    # Phase 2: Backward lookup z = D_{k2}(c1)
    candidates: list[tuple[int, int]] = []
    for k2 in range(KEY_SPACE):
        mid = toy_prp_dec(k2, c1)
        if mid in fwd_table:
            for k1 in fwd_table[mid]:
                candidates.append((k1, k2))

    # Phase 3: Filter false positives using second known (p2, c2) pair
    verified = [(k1, k2) for (k1, k2) in candidates if double_enc(k1, k2, p2) == c2]
    dt = time.perf_counter() - t0

    assert verified == [(secret_k1, secret_k2)], "MitM failed to recover unique key!"
    print(f"Naive brute-force space : 2^{2*KEY_BITS} = {1 << (2*KEY_BITS):,} keys")
    print(f"MitM work performed     : 2 * 2^{KEY_BITS} = {2 * KEY_SPACE:,} calls ({dt:.3f}s)")
    print(f"Pair-1 middle matches   : {len(candidates)} candidate(s) (expected ~1 + 2^(2n-l))")
    print(f"Pair-2 verified key     : (K1=0x{verified[0][0]:03x}, K2=0x{verified[0][1]:03x}) == SECRET ✓\n")


# =============================================================================
# LAB 2: DIFFERENTIAL CRYPTANALYSIS ON KL §7.2.6 4-ROUND 16-BIT SPN
# =============================================================================

# Exact 4-bit S-box and 16-bit mixing permutation from Katz & Lindell §7.2.6
SBOX = [0x0, 0xB, 0x5, 0x1, 0x6, 0x8, 0xD, 0x4,
        0xF, 0x7, 0x2, 0xC, 0x9, 0x3, 0xE, 0xA]
INV_SBOX = [SBOX.index(i) for i in range(16)]

# 1-indexed bit permutation from KL §7.2.6: bit i (MSB=1..LSB=16) moves to P_MAP[i-1]
P_MAP = [7, 2, 3, 8, 12, 5, 11, 9, 10, 1, 14, 13, 4, 6, 16, 15]
INV_P_MAP = [0] * 16
for src_1, dst_1 in enumerate(P_MAP, start=1):
    INV_P_MAP[dst_1 - 1] = src_1


def permute16(x: int, pmap: list[int]) -> int:
    out = 0
    for src_1 in range(1, 17):
        bit = (x >> (16 - src_1)) & 1
        dst_1 = pmap[src_1 - 1]
        out |= bit << (16 - dst_1)
    return out


def sub_nibbles(x: int, box: list[int]) -> int:
    out = 0
    for nib in range(4):
        shift = (3 - nib) * 4
        out |= box[(x >> shift) & 0xF] << shift
    return out


def spn_encrypt(x: int, subkeys: list[int]) -> int:
    """4-round 16-bit SPN with 5 independent 16-bit subkeys k1..k5 (KL §7.2.6)."""
    state = x
    for r in range(4):
        state ^= subkeys[r]
        state = sub_nibbles(state, SBOX)
        state = permute16(state, P_MAP)
    state ^= subkeys[4]
    return state


def build_ddt() -> list[list[int]]:
    ddt = [[0] * 16 for _ in range(16)]
    for dx in range(16):
        for x in range(16):
            dy = SBOX[x] ^ SBOX[x ^ dx]
            ddt[dx][dy] += 1
    return ddt


def run_differential_lab() -> None:
    print("=" * 72)
    print("LAB 2 · DIFFERENTIAL CRYPTANALYSIS ON KL §7.2.6 4-ROUND 16-BIT SPN")
    print("=" * 72)
    ddt = build_ddt()
    assert ddt[0xF][0xA] == 8, "Expected DDT[0xF][0xA] = 8/16 (p=1/2)"
    assert ddt[0xC][0x8] == 4 and ddt[0x1][0x4] == 4 and ddt[0x8][0xF] == 4
    print("Verified S-box DDT highlights:")
    print(f"  Δ0xF -> Δ0xA : {ddt[0xF][0xA]}/16 (p = 0.500)")
    print(f"  Trail steps  : 0xC->0x8 ({ddt[0xC][0x8]}/16) * 0x1->0x4 ({ddt[0x1][0x4]}/16) * 0x8->0xF ({ddt[0x8][0xF]}/16) => p >= 1/64")

    # Secret 5-round subkeys k1..k5
    subkeys = [secrets.randbits(16) for _ in range(5)]
    k5 = subkeys[4]

    # KL §7.2.6 trail: Δx = 0000 1100 0000 0000 (0x0C00)
    # After 3 rounds + k4 key-mixing: Δy_tilde = 0110 0011 0000 0000 (0x6300)
    # Bits 1..8 (first two S-boxes of round 4) map via P_MAP to output positions:
    # {7, 2, 3, 8, 12, 5, 11, 9} (1-indexed MSB=1).
    target_out_positions = [P_MAP[i] for i in range(8)]  # [7,2,3,8,12,5,11,9]
    inactive_out_positions = [P_MAP[i] for i in range(8, 16)]

    # Build inactive mask: pairs with non-zero difference on inactive output bits
    # cannot have Δy_tilde = 0x6300 (low-weight filtering from KL §7.2.6).
    inactive_mask = sum(1 << (16 - pos) for pos in inactive_out_positions)

    # Chosen-plaintext pairs (x1, x1 ^ 0x0C00)
    DELTA_X = 0x0C00
    NUM_PAIRS = 4000
    filtered_pairs: list[tuple[int, int]] = []
    for _ in range(NUM_PAIRS):
        x1 = secrets.randbits(16)
        x2 = x1 ^ DELTA_X
        y1 = spn_encrypt(x1, subkeys)
        y2 = spn_encrypt(x2, subkeys)
        if ((y1 ^ y2) & inactive_mask) == 0:
            filtered_pairs.append((y1, y2))

    # Extract true 8-bit projection of k5 on target_out_positions
    true_k5_bits = 0
    for idx, pos in enumerate(target_out_positions):
        bit = (k5 >> (16 - pos)) & 1
        true_k5_bits |= bit << (7 - idx)

    # Score all 256 guesses for those 8 bits of k5
    best_guess, best_hits = -1, -1
    second_hits = -1
    for guess in range(256):
        # Place guess bits into a 16-bit candidate mask at target_out_positions
        k5_cand = 0
        for idx, pos in enumerate(target_out_positions):
            if (guess >> (7 - idx)) & 1:
                k5_cand |= 1 << (16 - pos)

        hits = 0
        for y1, y2 in filtered_pairs:
            # Invert final key-mix on the 8 target positions, then invert P and S1,S2
            u1 = permute16(y1 ^ k5_cand, INV_P_MAP)
            u2 = permute16(y2 ^ k5_cand, INV_P_MAP)
            s1_diff = INV_SBOX[(u1 >> 12) & 0xF] ^ INV_SBOX[(u2 >> 12) & 0xF]
            s2_diff = INV_SBOX[(u1 >> 8) & 0xF] ^ INV_SBOX[(u2 >> 8) & 0xF]
            if ((s1_diff << 4) | s2_diff) == 0x63:
                hits += 1
        if hits > best_hits:
            second_hits = best_hits
            best_hits = hits
            best_guess = guess
        elif hits > second_hits:
            second_hits = hits

    assert best_guess == true_k5_bits, f"Mismatch: got {best_guess:#04x}, true {true_k5_bits:#04x}"
    print(f"Chosen-plaintext pairs  : {NUM_PAIRS} ({len(filtered_pairs)} survived low-weight filter)")
    print(f"Top k5 8-bit candidate  : 0x{best_guess:02x} ({best_hits} trail hits vs runner-up {second_hits})")
    print(f"Actual k5 target 8 bits : 0x{true_k5_bits:02x} == RECOVERED ✓\n")


# =============================================================================
# LAB 3: CBC PKCS#7 PADDING ORACLE ATTACK & ENCRYPT-THEN-MAC DEFENSE (KL §5.1.1)
# =============================================================================

BLOCK_SIZE = 16


def prp128_enc(key: bytes, block: bytes) -> bytes:
    """4-round 128-bit Feistel PRP using SHA-256 (stdlib-only stand-in for AES)."""
    L, R = block[:8], block[8:]
    for r in range(4):
        pad = hashlib.sha256(key + bytes([r]) + R).digest()[:8]
        L, R = R, bytes(a ^ b for a, b in zip(L, pad))
    return L + R


def prp128_dec(key: bytes, block: bytes) -> bytes:
    L, R = block[:8], block[8:]
    for r in reversed(range(4)):
        pad = hashlib.sha256(key + bytes([r]) + L).digest()[:8]
        L, R = bytes(a ^ b for a, b in zip(R, pad)), L
    return L + R


def pkcs7_pad(msg: bytes) -> bytes:
    pad_len = BLOCK_SIZE - (len(msg) % BLOCK_SIZE)
    return msg + bytes([pad_len]) * pad_len


def pkcs7_unpad(data: bytes) -> bytes:
    if not data or len(data) % BLOCK_SIZE != 0:
        raise ValueError("Bad block length")
    pad_len = data[-1]
    if pad_len < 1 or pad_len > BLOCK_SIZE:
        raise ValueError("Bad padding byte")
    if data[-pad_len:] != bytes([pad_len]) * pad_len:
        raise ValueError("Bad padding pattern")
    return data[:-pad_len]


def cbc_encrypt(key: bytes, plaintext: bytes) -> tuple[bytes, bytes]:
    iv = secrets.token_bytes(BLOCK_SIZE)
    padded = pkcs7_pad(plaintext)
    prev = iv
    ct = bytearray()
    for i in range(0, len(padded), BLOCK_SIZE):
        xored = bytes(a ^ b for a, b in zip(padded[i:i + BLOCK_SIZE], prev))
        c_block = prp128_enc(key, xored)
        ct.extend(c_block)
        prev = c_block
    return iv, bytes(ct)


def cbc_decrypt(key: bytes, iv: bytes, ct: bytes) -> bytes:
    prev = iv
    out = bytearray()
    for i in range(0, len(ct), BLOCK_SIZE):
        c_block = ct[i:i + BLOCK_SIZE]
        dec = prp128_dec(key, c_block)
        out.extend(a ^ b for a, b in zip(dec, prev))
        prev = c_block
    return pkcs7_unpad(bytes(out))


class VulnerableServer:
    """Exposes ONLY a 1-bit padding validity oracle (Vaudenay 2002)."""
    def __init__(self, key: bytes) -> None:
        self._key = key
        self.queries = 0

    def is_valid_padding(self, iv: bytes, ct: bytes) -> bool:
        self.queries += 1
        try:
            cbc_decrypt(self._key, iv, ct)
            return True
        except ValueError:
            return False


def recover_block_via_oracle(oracle: VulnerableServer, prev_c: bytes, target_c: bytes) -> bytes:
    """Recover plaintext block P = D_K(target_c) ^ prev_c using ONLY 1-bit padding responses."""
    intermediate = bytearray(BLOCK_SIZE)  # X = D_K(target_c)
    recovered = bytearray(BLOCK_SIZE)

    for idx in range(BLOCK_SIZE - 1, -1, -1):
        pad_val = BLOCK_SIZE - idx
        # Craft forged previous block C1' so trailing bytes decrypt to pad_val
        forged_prev = bytearray(BLOCK_SIZE)
        for j in range(idx + 1, BLOCK_SIZE):
            forged_prev[j] = intermediate[j] ^ pad_val

        found = False
        for guess in range(256):
            forged_prev[idx] = guess
            if oracle.is_valid_padding(bytes(forged_prev), target_c):
                # Disambiguate step-1 edge case (SC p.75 Note): ensure valid pad is
                # truly 0x01 and not an accidental 0x02 0x02 suffix.
                if pad_val == 1 and idx > 0:
                    check = bytearray(forged_prev)
                    check[idx - 1] ^= 0xFF
                    if not oracle.is_valid_padding(bytes(check), target_c):
                        continue
                intermediate[idx] = guess ^ pad_val
                recovered[idx] = intermediate[idx] ^ prev_c[idx]
                found = True
                break
        if not found:
            raise RuntimeError(f"Oracle failed to find byte at index {idx}")
    return bytes(recovered)


def run_padding_oracle_lab() -> None:
    print("=" * 72)
    print("LAB 3 · CBC PKCS#7 PADDING ORACLE ATTACK & ENCRYPT-THEN-MAC DEFENSE")
    print("=" * 72)
    secret_key = secrets.token_bytes(16)
    secret_msg = b"OBSIDIAN_SEAL::AUTH_TOKEN=9f4a-c0de"
    iv, ct = cbc_encrypt(secret_key, secret_msg)
    oracle = VulnerableServer(secret_key)

    blocks = [iv] + [ct[i:i + BLOCK_SIZE] for i in range(0, len(ct), BLOCK_SIZE)]
    recovered_padded = bytearray()
    for b_idx in range(1, len(blocks)):
        recovered_padded.extend(
            recover_block_via_oracle(oracle, blocks[b_idx - 1], blocks[b_idx])
        )

    recovered = pkcs7_unpad(bytes(recovered_padded))
    assert recovered == secret_msg, "Padding oracle failed to recover message!"
    print(f"Ciphertext blocks       : {len(blocks) - 1} ({len(ct)} bytes)")
    print(f"Total 1-bit oracle hits : {oracle.queries} (~{oracle.queries // len(ct)} queries/byte)")
    print(f"Recovered plaintext     : {recovered.decode()!r} == SECRET ✓")

    # Defense: Encrypt-then-MAC (IND-CCA / AEAD) rejects any tampered ciphertext
    # BEFORE decryption or padding inspection ever runs.
    mac_key = secrets.token_bytes(32)
    tag = hmac.new(mac_key, iv + ct, hashlib.sha256).digest()
    tampered_iv = bytes([iv[0] ^ 0x01]) + iv[1:]
    tampered_ok = hmac.compare_digest(
        hmac.new(mac_key, tampered_iv + ct, hashlib.sha256).digest(), tag
    )
    assert not tampered_ok
    print("Encrypt-then-MAC check  : 1-bit IV tamper rejected BEFORE decryption (CCA-safe ✓)")


if __name__ == "__main__":
    run_mitm_lab()
    run_differential_lab()
    run_padding_oracle_lab()
    print("\nAll Day 09 cryptanalysis labs passed cleanly.")
