#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 06 Red/Blue Hacker Lab
Stream Ciphers: LFSR Ghosts, RC4 Biases & ChaCha20 (RFC 8439)

Synthesizes:
  - Serious Cryptography (Ch. 5): LFSR periods, RC4 biases & XOR-swap collapse, ARX diffusion
  - Katz & Lindell 3E (§3.6.1, §7.1): GF(2) LFSR key+tap recovery, RC4 2nd-byte bias, ChaCha20 PRF
  - Stanford CS255 (L2): Two-time pad nonce reuse & stream-cipher malleability

Pure Python 3 standard library only — zero external dependencies.
"""

import os
import secrets
import struct


# =============================================================================
# 1. RED TEAM: LFSR Periods & GF(2) Linear Key + Tap Recovery (KL §7.1.1)
# =============================================================================

def run_lfsr_bits(init_state: list[int], taps: list[int], num_bits: int) -> list[int]:
    """
    KL §7.1.1 convention: state = [s_{n-1}, ..., s_0], taps = [c_{n-1}, ..., c_0].
    Each tick outputs s_0, shifts right, and sets s_{n-1} = XOR(c_i * s_i).
    """
    n = len(init_state)
    st = list(init_state)  # st[0] = s_0 (rightmost), st[n-1] = s_{n-1} (leftmost)
    out = []
    for _ in range(num_bits):
        out.append(st[0])
        fb = 0
        for i in range(n):
            fb ^= (taps[i] & st[i])
        st = st[1:] + [fb]
    return out


def lfsr_period(init_state: list[int], taps: list[int]) -> int:
    """Measure exact state cycle period of an LFSR."""
    start = tuple(init_state)
    st = list(init_state)
    n = len(st)
    for step in range(1, (1 << n) + 2):
        fb = 0
        for i in range(n):
            fb ^= (taps[i] & st[i])
        st = st[1:] + [fb]
        if tuple(st) == start:
            return step
    return -1


def solve_gf2(matrix: list[list[int]], rhs: list[int]) -> list[int]:
    """Gaussian elimination over GF(2) for an n x n invertible binary matrix."""
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if aug[r][col] == 1:
                pivot = r
                break
        if pivot is None:
            raise ValueError("Singular matrix over GF(2)")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        for r in range(n):
            if r != col and aug[r][col] == 1:
                aug[r] = [aug[r][k] ^ aug[col][k] for k in range(n + 1)]
    return [aug[i][n] for i in range(n)]


def demo_lfsr_attack() -> None:
    print("=" * 72)
    print("[1] RED TEAM: LFSR Primitive Period vs. GF(2) Linear Key+Tap Recovery")
    print("=" * 72)

    # SC Ch.5 Fig 5-5 vs Fig 5-6 (4-bit LFSRs, mapping X^4..X^1 -> c_0..c_3)
    # Non-primitive: 1 + X + X^3 + X^4 = (1+X)(1+X^3) -> c_0=1, c_1=1, c_2=0, c_3=1
    p_nonprim = lfsr_period([1, 0, 0, 0], [1, 1, 0, 1])
    # Primitive: 1 + X^3 + X^4 -> c_0=1, c_1=1, c_2=0, c_3=0
    p_prim = lfsr_period([1, 0, 0, 0], [1, 1, 0, 0])
    print(f"  4-bit non-primitive (1+X+X^3+X^4) period : {p_nonprim:2d}  (collapses early!)")
    print(f"  4-bit primitive     (1+X^3+X^4)   period : {p_prim:2d}  (maximal 2^4 - 1 = 15)")
    assert p_prim == 15 and p_nonprim == 6

    # Now break a 16-bit maximal-length LFSR (x^16 + x^14 + x^13 + x^11 + 1)
    # knowing ONLY 2n = 32 output bits — neither initial state nor taps!
    n = 16
    secret_taps = [0] * n
    # Primitive polynomial taps for degree 16: c_0=1, c_2=1, c_3=1, c_5=1
    for idx in (0, 2, 3, 5):
        secret_taps[idx] = 1
    secret_state = [1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0, 1, 0, 1]

    stream = run_lfsr_bits(secret_state, secret_taps, 64)
    observed = stream[: 2 * n]  # Only 2n = 32 leaked keystream bits

    # First n bits directly reveal initial state y_0..y_{n-1} = s_0(0)..s_{n-1}(0)
    recovered_state = observed[:n]
    # Next n equations: y_{n+k} = sum_{j=0}^{n-1} c_j * y_{k+j} (mod 2)
    A = [observed[k : k + n] for k in range(n)]
    b = [observed[n + k] for k in range(n)]
    recovered_taps = solve_gf2(A, b)

    predicted = run_lfsr_bits(recovered_state, recovered_taps, 64)[2 * n :]
    actual_future = stream[2 * n :]

    print(f"  Observed 2n=32 bits -> Recovered taps : {''.join(map(str, recovered_taps))}")
    print(f"  Actual secret taps                    : {''.join(map(str, secret_taps))}")
    print(f"  Next 32 predicted bits match actual?  : {predicted == actual_future}")
    assert recovered_state == secret_state
    assert recovered_taps == secret_taps
    assert predicted == actual_future
    print()


# =============================================================================
# 2. RED TEAM: RC4 Second-Byte Zero Bias & XOR-Swap State Collapse
# =============================================================================

def rc4_keystream(key: bytes, nbytes: int, buggy_xor_swap: bool = False) -> bytes:
    """Standard RC4 KSA + PRGA, plus optional Underhanded C XOR-swap bug."""
    S = list(range(256))
    j = 0
    klen = len(key)
    for i in range(256):
        j = (j + S[i] + key[i % klen]) & 0xFF
        if buggy_xor_swap:
            if i == j:
                S[i] = 0  # x ^= x wipes S[i] to zero!
            else:
                S[i], S[j] = S[j], S[i]
        else:
            S[i], S[j] = S[j], S[i]

    i = j = 0
    out = bytearray(nbytes)
    for b in range(nbytes):
        i = (i + 1) & 0xFF
        j = (j + S[i]) & 0xFF
        if buggy_xor_swap:
            if i == j:
                S[i] = 0
            else:
                S[i], S[j] = S[j], S[i]
        else:
            S[i], S[j] = S[j], S[i]
        out[b] = S[(S[i] + S[j]) & 0xFF]
    return bytes(out)


def demo_rc4_weaknesses() -> None:
    print("=" * 72)
    print("[2] RED TEAM: RC4 Second-Byte Zero Bias & Underhanded XOR-Swap Bug")
    print("=" * 72)

    trials = 40_000
    zero_count_byte2 = 0
    for _ in range(trials):
        k = secrets.token_bytes(16)
        ks = rc4_keystream(k, 2)
        if ks[1] == 0:
            zero_count_byte2 += 1

    emp_prob = zero_count_byte2 / trials
    uniform_prob = 1 / 256
    theoretical_bias = 2 / 256
    print(f"  RC4 trials (fresh 128-bit keys)  : {trials:,}")
    print(f"  Uniform expected Pr[KS[1] == 0]  : {uniform_prob:.5f} (1/256)")
    print(f"  KL §7.1.4 theory Pr[KS[1] == 0]  : {theoretical_bias:.5f} (2/256)")
    print(f"  Empirical        Pr[KS[1] == 0]  : {emp_prob:.5f} ({zero_count_byte2}/{trials}, {emp_prob/uniform_prob:.2f}x uniform!)")
    assert emp_prob > 1.5 * uniform_prob

    # Underhanded C Contest XOR-swap bug (SC Ch.5 Listing 5-5)
    buggy_ks = rc4_keystream(b"ObsidianCryptexKey", 65_536, buggy_xor_swap=True)
    tail = buggy_ks[-64:]
    zero_ratio = tail.count(0) / len(tail)
    print(f"  Buggy XOR-swap RC4 after 64 KB   : {zero_ratio*100:.1f}% of last 64 keystream bytes are 0x00!")
    print(f"  Last 16 keystream bytes (hex)    : {tail[-16:].hex(' ')}")
    assert zero_ratio > 0.5
    print()


# =============================================================================
# 3. BLUE TEAM: RFC 8439 ChaCha20 From Scratch + Round Diffusion & Malleability
# =============================================================================

def rotl32(v: int, c: int) -> int:
    return ((v << c) & 0xFFFFFFFF) | (v >> (32 - c))


def chacha_quarter_round(st: list[int], a: int, b: int, c: int, d: int) -> None:
    st[a] = (st[a] + st[b]) & 0xFFFFFFFF; st[d] ^= st[a]; st[d] = rotl32(st[d], 16)
    st[c] = (st[c] + st[d]) & 0xFFFFFFFF; st[b] ^= st[c]; st[b] = rotl32(st[b], 12)
    st[a] = (st[a] + st[b]) & 0xFFFFFFFF; st[d] ^= st[a]; st[d] = rotl32(st[d], 8)
    st[c] = (st[c] + st[d]) & 0xFFFFFFFF; st[b] ^= st[c]; st[b] = rotl32(st[b], 7)


def chacha20_block(key: bytes, counter: int, nonce: bytes, rounds: int = 20) -> bytes:
    """RFC 8439 ChaCha20 512-bit block function: P(S_0) + S_0 (word-wise mod 2^32)."""
    assert len(key) == 32 and len(nonce) == 12
    constants = struct.unpack("<4I", b"expand 32-byte k")
    key_words = struct.unpack("<8I", key)
    nonce_words = struct.unpack("<3I", nonce)
    initial = list(constants + key_words + (counter & 0xFFFFFFFF,) + nonce_words)
    working = initial[:]

    for r in range(rounds):
        if r % 2 == 0:
            # Column round
            chacha_quarter_round(working, 0, 4, 8, 12)
            chacha_quarter_round(working, 1, 5, 9, 13)
            chacha_quarter_round(working, 2, 6, 10, 14)
            chacha_quarter_round(working, 3, 7, 11, 15)
        else:
            # Diagonal round
            chacha_quarter_round(working, 0, 5, 10, 15)
            chacha_quarter_round(working, 1, 6, 11, 12)
            chacha_quarter_round(working, 2, 7, 8, 13)
            chacha_quarter_round(working, 3, 4, 9, 14)

    out_words = [(working[i] + initial[i]) & 0xFFFFFFFF for i in range(16)]
    return struct.pack("<16I", *out_words)


def chacha20_xor(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    out = bytearray()
    for blk_idx in range(0, len(data), 64):
        ks = chacha20_block(key, counter + (blk_idx // 64), nonce)
        chunk = data[blk_idx : blk_idx + 64]
        out.extend(a ^ b for a, b in zip(chunk, ks))
    return bytes(out)


def hamming_bits(a: bytes, b: bytes) -> int:
    return sum((x ^ y).bit_count() for x, y in zip(a, b))


def demo_chacha20_and_malleability() -> None:
    print("=" * 72)
    print("[3] BLUE/RED TEAM: RFC 8439 ChaCha20 Test Vector, Diffusion & Malleability")
    print("=" * 72)

    # Official RFC 8439 Section 2.3.2 test vector
    test_key = bytes(range(32))
    test_nonce = bytes.fromhex("000000090000004a00000000")
    block = chacha20_block(test_key, 1, test_nonce)
    expected_prefix = "10f1e7e4d13b5915500fdd1fa32071c4"
    actual_prefix = block[:16].hex()
    print(f"  RFC 8439 §2.3.2 vector prefix    : {actual_prefix}")
    print(f"  Matches official RFC 8439?       : {actual_prefix == expected_prefix}")
    assert actual_prefix == expected_prefix

    # Avalanche diffusion check: flip 1 bit in counter (0 -> 1)
    print("  1-bit counter flip diffusion across 512-bit state:")
    for r in (1, 2, 3, 4, 8, 20):
        b0 = chacha20_block(test_key, 0, test_nonce, rounds=r)
        b1 = chacha20_block(test_key, 1, test_nonce, rounds=r)
        diff = hamming_bits(b0, b1)
        print(f"    Round {r:2d} -> {diff:3d} / 512 bits flipped ({diff/512*100:5.1f}%)")

    # Two-Time Pad (Nonce Reuse) + Active Bit-Flipping Malleability (CS255 L2)
    key = secrets.token_bytes(32)
    reused_nonce = secrets.token_bytes(12)
    p1 = b"PAY ALICE $100.00 NOW"
    p2 = b"PAY CAROL $950.00 NOW"
    c1 = chacha20_xor(key, 1, reused_nonce, p1)
    c2 = chacha20_xor(key, 1, reused_nonce, p2)

    # Nonce reuse leaks P1 ^ P2
    xor_leak = bytes(a ^ b for a, b in zip(c1, c2))
    recovered_p2 = bytes(a ^ b for a, b in zip(xor_leak, p1))
    print(f"  Two-Time Pad recovery (known P1) : {recovered_p2.decode()!r}")
    assert recovered_p2 == p2

    # Active malleability without MAC (even with a UNIQUE nonce!)
    fresh_nonce = secrets.token_bytes(12)
    orig_msg = b"PAY ALICE $100.00 NOW"
    ct = bytearray(chacha20_xor(key, 1, fresh_nonce, orig_msg))
    # Attacker knows offset 11 is '1' and flips it to '9' without knowing key!
    ct[11] ^= ord("1") ^ ord("9")
    forged_pt = chacha20_xor(key, 1, fresh_nonce, bytes(ct))
    print(f"  Active malleability forgery      : {forged_pt.decode()!r} (unauthenticated!)")
    assert forged_pt == b"PAY ALICE $900.00 NOW"
    print("\nAll Day 06 Red/Blue cryptographic verifications passed.")


if __name__ == "__main__":
    demo_lfsr_attack()
    demo_rc4_weaknesses()
    demo_chacha20_and_malleability()
