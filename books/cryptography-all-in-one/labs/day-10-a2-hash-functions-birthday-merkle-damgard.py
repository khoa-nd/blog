#!/usr/bin/env python3
"""
Day 10 Lab · One-Way Cauldrons: Hash Functions, Birthday Paradox & Merkle–Damgård
Series: Cryptography - All-in-one (Arc II · Symmetric Forge)
Sources: Serious Cryptography Ch.6 · Katz & Lindell §6.1–6.4 · Practical Cryptography Ch.6 · CS255 L7

Pure Python 3 standard-library-only Red/Blue lab demonstrating:
  1. Naive Birthday Attack vs. Memoryless Pollard's Rho (Floyd's Cycle-Finding) on truncated SHA-256
  2. Meaningful Cross-Type Contract Collisions via Pollard's Rho (KL §6.4.2)
  3. Davies–Meyer Compression Function (Feed-Forward Necessity + Fixed-Point Property) & Merkle–Damgård Padding
  4. Joux's 2^k-Multicollision Cascade (16 distinct messages -> 1 identical digest)
"""

from __future__ import annotations

import hashlib
import itertools
import struct
import time
from typing import Callable, Tuple


# =============================================================================
# PART 1: TRUNCATED SHA-256 — NAIVE BIRTHDAY VS. POLLARD'S RHO (O(1) MEMORY)
# =============================================================================

def trunc_sha256(data: bytes, bits: int) -> int:
    """Return the top `bits` of SHA-256(data) as an integer."""
    digest = hashlib.sha256(data).digest()
    full_int = int.from_bytes(digest, "big")
    return full_int >> (256 - bits)


def naive_birthday_attack(bits: int, seed_prefix: bytes = b"msg:") -> Tuple[bytes, bytes, int, int]:
    """
    Store every (digest -> input) in a hash table until a collision appears.
    Time: O(2^(bits/2))  |  Space: O(2^(bits/2))
    """
    seen: dict[int, bytes] = {}
    i = 0
    while True:
        candidate = seed_prefix + str(i).encode()
        h = trunc_sha256(candidate, bits)
        if h in seen and seen[h] != candidate:
            return seen[h], candidate, h, len(seen)
        seen[h] = candidate
        i += 1


def pollards_rho_collision(
    step_fn: Callable[[int], int],
    start_state: int,
) -> Tuple[int, int, int, int]:
    """
    Memoryless Floyd's Tortoise-and-Hare cycle finding (KL Algorithm 6.9 / SC §6).
    Finds distinct x != x' such that step_fn(x) == step_fn(x') using O(1) memory!
    Returns (x, x_prime, colliding_output, total_evaluations).
    """
    evals = 0

    def f(v: int) -> int:
        nonlocal evals
        evals += 1
        return step_fn(v)

    # Phase 1: Tortoise advances 1 step, Hare advances 2 steps until they meet in the cycle
    tortoise = f(start_state)
    hare = f(f(start_state))
    while tortoise != hare:
        tortoise = f(tortoise)
        hare = f(f(hare))

    # Phase 2: Reset tortoise to start_state; advance both 1 step at a time to locate cycle entry
    # If start_state itself is already on the cycle (pure loop, no tail), caller should retry seed.
    tortoise = start_state
    if tortoise == hare:
        raise RuntimeError("Pure cycle with zero tail; pick a different start_state.")

    while True:
        next_t = f(tortoise)
        next_h = f(hare)
        if next_t == next_h:
            return tortoise, hare, next_t, evals
        tortoise, hare = next_t, next_h


def run_part1() -> None:
    print("=" * 72)
    print("PART 1 · Naive Birthday Table vs. Memoryless Pollard's Rho (28-bit digest)")
    print("=" * 72)
    bits = 28  # 2^(28/2) = 16,384 expected steps

    t0 = time.perf_counter()
    m1, m2, digest, table_entries = naive_birthday_attack(bits)
    dt_naive = time.perf_counter() - t0
    assert m1 != m2 and trunc_sha256(m1, bits) == trunc_sha256(m2, bits) == digest
    print(f"[Naive Table]   {m1.decode()!r} & {m2.decode()!r} -> 0x{digest:07x}")
    print(f"                Table size: {table_entries:,} stored hashes | Time: {dt_naive*1000:.1f} ms")

    # Pollard's Rho on f(x) = trunc_sha256(x as 4-byte big-endian, 28)
    # Start from a 29-bit value (KL Alg 6.9) so start_state cannot lie inside the 28-bit range!
    def step_28(val: int) -> int:
        return trunc_sha256(struct.pack(">Q", val), bits)

    t0 = time.perf_counter()
    x1, x2, rho_digest, rho_evals = pollards_rho_collision(step_28, start_state=(1 << bits) | 0xCAFE)
    dt_rho = time.perf_counter() - t0
    assert x1 != x2 and step_28(x1) == step_28(x2) == rho_digest
    print(f"[Pollard's Rho] 0x{x1:x} & 0x{x2:x} -> 0x{rho_digest:07x}")
    print(f"                Stored states: 2 (O(1) RAM!) | Hash evals: {rho_evals:,} | Time: {dt_rho*1000:.1f} ms\n")


# =============================================================================
# PART 2: MEANINGFUL CROSS-TYPE COLLISION WITH POLLARD'S RHO (KL §6.4.2)
# =============================================================================

BENIGN_SLOTS = [
    ("Authorize", "Approve"),
    ("standard", "regular"),
    ("vendor", "supplier"),
    ("payout", "disbursement"),
    ("of $1,000", "of USD 1,000"),
    ("for", "covering"),
    ("quarterly", "Q4"),
    ("cloud", "server"),
    ("hosting", "compute"),
    ("and", "plus"),
    ("backup", "archive"),
    ("storage", "capacity"),
    ("per", "under"),
    ("audit", "review"),
    ("policy", "guideline"),
    ("section", "clause"),
    ("4A", "4-Alpha"),
    ("signed", "verified"),
    ("by", "via"),
    ("Treasury", "Finance"),
    ("Desk", "Office"),
    ("today.", "now."),
    ("Ref:OK", "Tag:OK"),
]

EVIL_SLOTS = [
    ("Wire", "Transfer"),
    ("urgent", "immediate"),
    ("offshore", "external"),
    ("settlement", "remittance"),
    ("of $999,000", "of USD 999,000"),
    ("into", "toward"),
    ("numbered", "private"),
    ("escrow", "custody"),
    ("vault", "account"),
    ("and", "plus"),
    ("waive", "bypass"),
    ("dual", "second"),
    ("signoff", "approval"),
    ("per", "under"),
    ("override", "emergency"),
    ("directive", "memo"),
    ("9X", "9-Xray"),
    ("cleared", "released"),
    ("by", "via"),
    ("Shadow", "Special"),
    ("Ops", "Unit"),
    ("today.", "now."),
    ("Ref:OK", "Tag:OK"),
]


def render_contract(state: int, bits: int = 24) -> Tuple[int, str]:
    """
    KL §6.4.2 g(x): bit (bits-1) selects contract type (0=Benign, 1=Evil);
    the remaining (bits-1) bits select synonyms so each type has 2^(bits-1) distinct texts.
    """
    contract_type = (state >> (bits - 1)) & 1
    slots = EVIL_SLOTS if contract_type else BENIGN_SLOTS
    words = [pair[(state >> idx) & 1] for idx, pair in enumerate(slots[: bits - 1])]
    return contract_type, " ".join(words)


def run_part2() -> None:
    print("=" * 72)
    print("PART 2 · Meaningful Cross-Type Collision via Pollard's Rho (24-bit digest)")
    print("=" * 72)
    bits = 24  # 1 type bit + 23 synonym bits -> ~2^12 = 4,096 steps per attempt

    def f_contract(state: int) -> int:
        _, text = render_contract(state, bits)
        return trunc_sha256(text.encode("utf-8"), bits)

    attempts = 0
    total_evals = 0
    t0 = time.perf_counter()
    while True:
        attempts += 1
        # Use a 25-bit seed outside the 24-bit image so tail length >= 1
        seed = (1 << bits) | (0x1337 + attempts * 97)
        x1, x2, digest, evals = pollards_rho_collision(f_contract, seed)
        total_evals += evals
        t1, txt1 = render_contract(x1, bits)
        t2, txt2 = render_contract(x2, bits)
        if t1 != t2:
            benign_txt, evil_txt = (txt1, txt2) if t1 == 0 else (txt2, txt1)
            break

    dt = time.perf_counter() - t0
    assert trunc_sha256(benign_txt.encode(), bits) == trunc_sha256(evil_txt.encode(), bits) == digest
    print(f"Found cross-type collision in {attempts} Rho run(s) ({total_evals:,} evals, {dt*1000:.1f} ms):")
    print(f"  [BENIGN] {benign_txt}")
    print(f"  [EVIL  ] {evil_txt}")
    print(f"  [SHARED 24-BIT DIGEST] 0x{digest:06x}\n")


# =============================================================================
# PART 3: DAVIES–MEYER COMPRESSION + MERKLE–DAMGÅRD PADDING & FIXED POINTS
# =============================================================================

MASK32 = 0xFFFFFFFF


def _round_fn(half: int, subkey: int) -> int:
    """Nonlinear 32-bit Feistel F-function derived from SHA-256."""
    buf = struct.pack(">II", half & MASK32, subkey & MASK32)
    return struct.unpack(">I", hashlib.sha256(buf).digest()[:4])[0]


def toy_block_encrypt(key_128: bytes, block_64: bytes) -> bytes:
    """Invertible 64-bit, 4-round Feistel block cipher E(K, X)."""
    assert len(key_128) == 16 and len(block_64) == 8
    rk = struct.unpack(">4I", key_128)
    left, right = struct.unpack(">2I", block_64)
    for k in rk:
        left, right = right, left ^ _round_fn(right, k)
    return struct.pack(">2I", left, right)


def toy_block_decrypt(key_128: bytes, block_64: bytes) -> bytes:
    """Exact inverse D(K, Y) of toy_block_encrypt."""
    assert len(key_128) == 16 and len(block_64) == 8
    rk = struct.unpack(">4I", key_128)
    left, right = struct.unpack(">2I", block_64)
    for k in reversed(rk):
        left, right = right ^ _round_fn(left, k), left
    return struct.pack(">2I", left, right)


def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def compress_no_feedforward(h_prev: bytes, m_block: bytes) -> bytes:
    """BROKEN compression function: omits XOR feed-forward -> trivially invertible!"""
    return toy_block_encrypt(m_block, h_prev)


def compress_davies_meyer(h_prev: bytes, m_block: bytes) -> bytes:
    """Davies–Meyer compression function: H_i = E(M_i, H_{i-1}) XOR H_{i-1}."""
    return xor_bytes(toy_block_encrypt(m_block, h_prev), h_prev)


def md_pad(msg: bytes, block_size: int = 16) -> bytes:
    """
    Merkle–Damgård strengthening (KL Construction 6.3 / SC p.112):
    msg || 0x80 || 0x00* || 64-bit big-endian bit-length.
    """
    bit_len = len(msg) * 8
    padded = msg + b"\x80"
    rem = (block_size - 8) - (len(padded) % block_size)
    if rem < 0:
        rem += block_size
    padded += b"\x00" * rem + struct.pack(">Q", bit_len)
    assert len(padded) % block_size == 0
    return padded


def md_hash(msg: bytes, iv: bytes = b"\x6a\x09\xe6\x67\xbb\x67\xae\x85") -> bytes:
    """Full 64-bit Merkle–Damgård hash built over Davies–Meyer."""
    state = iv
    padded = md_pad(msg, block_size=16)
    for offset in range(0, len(padded), 16):
        state = compress_davies_meyer(state, padded[offset : offset + 16])
    return state


def run_part3() -> None:
    print("=" * 72)
    print("PART 3 · Davies–Meyer Feed-Forward, Fixed Points & MD-Strengthening")
    print("=" * 72)

    # 3a. Show why omitting feed-forward destroys preimage resistance
    target_h = bytes.fromhex("deadbeefcafebabe")
    chosen_m = b"ANY_16BYTE_BLOCK"
    inverted_prev = toy_block_decrypt(chosen_m, target_h)
    assert compress_no_feedforward(inverted_prev, chosen_m) == target_h
    print(f"[No Feed-Forward] Instant 1-step inversion! D(M, target) -> {inverted_prev.hex()}")
    print(f"                  compress_no_ff({inverted_prev.hex()}, M) == {target_h.hex()} (BROKEN)")

    # 3b. Davies–Meyer Fixed Point (SC p.114): H_prev = D(M, 0) => E(M, H_prev) ^ H_prev = 0 ^ H_prev = H_prev!
    zero_block = b"\x00" * 8
    fp_state = toy_block_decrypt(chosen_m, zero_block)
    fp_next = compress_davies_meyer(fp_state, chosen_m)
    assert fp_next == fp_state
    print(f"[DM Fixed Point ] H_fp = D(M, 0) = {fp_state.hex()}")
    print(f"                  DM(H_fp, M)    = {fp_next.hex()} == H_fp (exact fixed point!)")

    # 3c. Verify full Merkle–Damgård avalanche with length-strengthened padding
    d1 = md_hash(b"Obsidian Cryptex")
    d2 = md_hash(b"Obsidian Cryptey")  # 1-bit flip in final character
    diff_bits = bin(int.from_bytes(xor_bytes(d1, d2), "big")).count("1")
    print(f"[MD Avalanche   ] H('Obsidian Cryptex') = {d1.hex()}")
    print(f"                  H('Obsidian Cryptey') = {d2.hex()} ({diff_bits}/64 bits flipped)\n")


# =============================================================================
# PART 4: JOUX'S 2^k-MULTICOLLISION CASCADE ON ITERATED HASHING (SC p.113)
# =============================================================================

def toy_compress_20(chaining_val: int, block_val: int) -> int:
    """20-bit compression function h(H_{i-1}, M_i) -> H_i."""
    buf = struct.pack(">IQ", chaining_val, block_val)
    return trunc_sha256(buf, 20)


def find_block_collision(chaining_val: int) -> Tuple[int, int, int, int]:
    """Find two distinct message blocks M_a != M_b with h(chaining_val, M_a) == h(chaining_val, M_b)."""
    seen: dict[int, int] = {}
    m = 0
    while True:
        out = toy_compress_20(chaining_val, m)
        if out in seen:
            return seen[out], m, out, m + 1
        seen[out] = m
        m += 1


def run_part4() -> None:
    print("=" * 72)
    print("PART 4 · Joux's 2^k-Multicollision Cascade (16 messages -> 1 digest!)")
    print("=" * 72)
    k = 4  # 2^4 = 16-collision
    iv = 0x51A0F
    state = iv
    stages: list[Tuple[int, int]] = []
    total_calls = 0

    for stage_idx in range(1, k + 1):
        ma, mb, next_state, calls = find_block_collision(state)
        stages.append((ma, mb))
        total_calls += calls
        print(f"  Stage {stage_idx}: h(0x{state:05x}, {ma:4d}) == h(0x{state:05x}, {mb:4d}) == 0x{next_state:05x} ({calls:,} calls)")
        state = next_state

    # Verify all 2^4 = 16 distinct 4-block messages land on the exact same final chaining value
    messages = list(itertools.product(*stages))
    assert len(set(messages)) == 1 << k
    for msg in messages:
        s = iv
        for blk in msg:
            s = toy_compress_20(s, blk)
        assert s == state

    print(f"\nVerified ALL {len(messages)} distinct 4-block messages hash to 0x{state:05x}!")
    print(f"Total compression calls: {total_calls:,} (~{k} x 2^10) instead of ~2^(15/16 * 20)!\n")


def main() -> None:
    run_part1()
    run_part2()
    run_part3()
    run_part4()
    print("ALL DAY 10 CHECKS PASSED.")


if __name__ == "__main__":
    main()
