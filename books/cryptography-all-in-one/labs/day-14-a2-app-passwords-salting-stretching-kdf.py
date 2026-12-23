#!/usr/bin/env python3
"""
Day 14 · Cryptography - All-in-one · Red/Blue Python Hacker Lab
[Early App 1] Guarding Mortal Secrets: Passwords, Argon2, HKDF & Memory Wiping

Synthesizes:
  - Practical Cryptography (Ferguson & Schneier) Ch. 22 & §9.3
  - Introduction to Modern Cryptography 3E (Katz & Lindell) §6.6.3–6.6.4
  - Stanford CS255 Lecture 15 (Identification Protocols, Salts, S/Key)
  - RFC 5869 (HKDF) & RFC 9106 (Argon2id concepts)

Pure Python 3 standard library — zero external dependencies.
"""

import hashlib
import hmac
import math
import secrets
import struct
import time
from typing import List, Tuple


# =============================================================================
# 1. RED TEAM: ASCII TRUNCATION COLLAPSE (KL §6.6.4) & MULTI-TARGET CRACKING
# =============================================================================

def demo_ascii_truncation_collapse() -> None:
    print("=== [1] KL §6.6.4: ASCII Truncation Entropy Collapse ===")
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    pw = "".join(secrets.choice(alphabet) for _ in range(28))
    raw_bytes = pw.encode("ascii")
    truncated = raw_bytes[:16]  # Naive 128-bit key

    full_entropy = 28 * math.log2(26)
    trunc_entropy = 16 * math.log2(26)
    fixed_top3 = sum(1 for b in truncated if (b >> 5) == 0b010)
    fixed_bits = fixed_top3 * 3

    print(f"  28-char A-Z password : {pw}")
    print(f"  Full min-entropy     : 28 * log2(26) = {full_entropy:.1f} bits (> 128-bit target)")
    print(f"  Truncated 16B hex    : {truncated.hex()}")
    print(f"  Bytes starting '010' : {fixed_top3}/16 ({fixed_bits}/128 bits = {fixed_bits/128*100:.1f}% CONSTANT!)")
    print(f"  Surviving entropy    : 16 * log2(26) = {trunc_entropy:.1f} bits (CATASTROPHIC LOSS!)\n")
    assert fixed_top3 == 16 and abs(trunc_entropy - 75.2) < 0.2


def demo_unsalted_vs_salted_and_checksum_bug() -> None:
    print("=== [2] PC §22.2.1 & KL §6.6.3: Unsalted Economy-of-Scale vs. Salting + Checksum Bug ===")
    wordlist = [
        "123456", "password", "qwerty", "dragon", "obsidian",
        "cryptex2026", "correcthorse", "letmein", "shadow", "secret",
    ]
    users = {
        "alice": "dragon",
        "bob": "obsidian",
        "carol": "dragon",       # Same password as Alice!
        "dave": "secret",
        "eve": "cryptex2026",
    }

    # Unsalted DB: identical passwords produce identical digests; 1 hash checks ALL users
    unsalted_db = {u: hashlib.sha256(p.encode()).hexdigest() for u, p in users.items()}
    assert unsalted_db["alice"] == unsalted_db["carol"], "Unsalted hashes leak identical passwords!"

    hash_ops_unsalted = 0
    cracked_unsalted = {}
    reverse_lookup = {}
    for u, h in unsalted_db.items():
        reverse_lookup.setdefault(h, []).append(u)
    for guess in wordlist:
        hash_ops_unsalted += 1
        h = hashlib.sha256(guess.encode()).hexdigest()
        if h in reverse_lookup:
            for u in reverse_lookup[h]:
                cracked_unsalted[u] = guess

    # Salted + Stretched DB (PBKDF2-HMAC-SHA256 with r = 2000 for lab speed)
    r_iters = 2000
    salted_db = {}
    for u, p in users.items():
        salt = secrets.token_bytes(32)  # 256-bit salt (PC §22.2.1)
        dk = hashlib.pbkdf2_hmac("sha256", p.encode(), salt, r_iters, dklen=32)
        # Simulate PC p.352 fatal bug: a "UX speedup" 16-bit fast checksum on the raw password
        bad_fast_checksum = hashlib.sha256(p.encode()).digest()[:2]
        salted_db[u] = (salt, dk, bad_fast_checksum)

    # Proper attack without fast checksum must pay r_iters PER (user, guess)
    pbkdf2_calls = 0
    total_sha256_equiv = 0
    cracked_salted = {}
    for u, (salt, target_dk, _) in salted_db.items():
        for guess in wordlist:
            pbkdf2_calls += 1
            total_sha256_equiv += r_iters * 2  # HMAC uses 2 hashes per iteration
            dk = hashlib.pbkdf2_hmac("sha256", guess.encode(), salt, r_iters, dklen=32)
            if hmac.compare_digest(dk, target_dk):
                cracked_salted[u] = guess
                break

    # Exploiting the PC p.352 "fast checksum" bug: skip PBKDF2 unless 16-bit checksum matches!
    bypass_pbkdf2_calls = 0
    for u, (salt, target_dk, bad_cs) in salted_db.items():
        for guess in wordlist:
            if hashlib.sha256(guess.encode()).digest()[:2] != bad_cs:
                continue  # Skipped stretching completely!
            bypass_pbkdf2_calls += 1
            dk = hashlib.pbkdf2_hmac("sha256", guess.encode(), salt, r_iters, dklen=32)
            if hmac.compare_digest(dk, target_dk):
                break

    print(f"  Unsalted DB leak     : alice == carol digest? {unsalted_db['alice'] == unsalted_db['carol']} (YES!)")
    print(f"  Unsalted crack cost  : {hash_ops_unsalted} hashes cracked all {len(cracked_unsalted)} users")
    print(f"  Salted+Stretched cost: {pbkdf2_calls} KDF calls (~{total_sha256_equiv:,} inner hashes) for {len(cracked_salted)} users")
    print(f"  PC p.352 Checksum Bug: attacker bypassed stretching -> only {bypass_pbkdf2_calls} KDF calls needed!\n")
    assert cracked_unsalted == users and cracked_salted == users
    assert bypass_pbkdf2_calls < pbkdf2_calls


# =============================================================================
# 2. BLUE TEAM: RFC 5869 HKDF (EXTRACT-THEN-EXPAND) + OFFICIAL TEST VECTOR
# =============================================================================

def hkdf_extract(salt: bytes, ikm: bytes, hashmod=hashlib.sha256) -> bytes:
    """RFC 5869 §2.2: PRK = HMAC-Hash(salt, IKM)."""
    if not salt:
        salt = b"\x00" * hashmod().digest_size
    return hmac.new(salt, ikm, hashmod).digest()


def hkdf_expand(prk: bytes, info: bytes, length: int, hashmod=hashlib.sha256) -> bytes:
    """RFC 5869 §2.3: T(i) = HMAC-Hash(PRK, T(i-1) || info || i)."""
    hash_len = hashmod().digest_size
    if length > 255 * hash_len:
        raise ValueError("HKDF output length exceeds 255 * HashLen")
    n = math.ceil(length / hash_len)
    okm = bytearray()
    t_prev = b""
    for i in range(1, n + 1):
        t_prev = hmac.new(prk, t_prev + info + bytes([i]), hashmod).digest()
        okm.extend(t_prev)
    return bytes(okm[:length])


def demo_hkdf_rfc5869() -> None:
    print("=== [3] RFC 5869 HKDF: Extract-then-Expand + Domain Separation ===")
    # Official RFC 5869 Appendix A.1 Test Case 1 (SHA-256)
    ikm = bytes.fromhex("0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b")
    salt = bytes.fromhex("000102030405060708090a0b0c")
    info = bytes.fromhex("f0f1f2f3f4f5f6f7f8f9")
    expected_prk = "077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5"
    expected_okm = (
        "3cb25f25faacd57a90434f64d0362f2a"
        "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
        "34007208d5b887185865"
    )

    prk = hkdf_extract(salt, ikm)
    okm = hkdf_expand(prk, info, 42)
    assert prk.hex() == expected_prk, "HKDF-Extract mismatch!"
    assert okm.hex() == expected_okm, "HKDF-Expand mismatch!"
    print(f"  RFC 5869 Test Case 1 : PASS (PRK & 42-byte OKM match bit-for-bit!)")

    # Derive 4 independent session keys from one non-uniform DH shared secret
    dh_shared = secrets.token_bytes(32)
    session_salt = secrets.token_bytes(32)
    session_prk = hkdf_extract(session_salt, dh_shared)
    labels = [b"aead-enc-c2s", b"aead-mac-c2s", b"aead-enc-s2c", b"aead-mac-s2c"]
    derived = {lbl.decode(): hkdf_expand(session_prk, lbl, 32).hex()[:24] for lbl in labels}
    assert len(set(derived.values())) == 4
    for name, prefix in derived.items():
        print(f"    {name:14s} -> {prefix}...")
    print()


# =============================================================================
# 3. BLUE TEAM: MEMORY-HARD KDFS (SCRYPT + EDUCATIONAL MINI-ARGON2ID)
# =============================================================================

def mini_argon2id(
    password: bytes,
    salt: bytes,
    t_passes: int = 2,
    m_blocks: int = 32,
    block_bytes: int = 64,
) -> Tuple[bytes, List[Tuple[int, int, str, int]]]:
    """
    Transparent educational Argon2id-style memory-hard KDF (using stdlib BLAKE2b).
    Demonstrates RFC 9106's hybrid indexing schedule:
      - Pass 0, first half  -> data-INDEPENDENT indexing (Argon2i: defeats cache-timing)
      - Pass 0, second half & Pass >= 1 -> data-DEPENDENT indexing (Argon2d: max GPU/ASIC resistance)
    NOTE: Educational model only; use real Argon2id (RFC 9106) or hashlib.scrypt in production!
    """
    assert m_blocks >= 8 and m_blocks % 2 == 0
    # H_0 = BLAKE2b(p=1 || taglen=32 || m || t || v=0x13 || y=2(Argon2id) || len(P)||P || len(S)||S)
    header = struct.pack("<IIIIII", 1, 32, m_blocks, t_passes, 0x13, 2)
    h0 = hashlib.blake2b(
        header + struct.pack("<I", len(password)) + password + struct.pack("<I", len(salt)) + salt,
        digest_size=64,
    ).digest()

    # Initialize memory matrix B[0..m_blocks-1]
    mem = [b"\x00" * block_bytes for _ in range(m_blocks)]
    mem[0] = hashlib.blake2b(h0 + struct.pack("<II", 0, 0), digest_size=block_bytes).digest()
    mem[1] = hashlib.blake2b(h0 + struct.pack("<II", 1, 0), digest_size=block_bytes).digest()

    trace: List[Tuple[int, int, str, int]] = []
    for r in range(t_passes):
        start_idx = 2 if r == 0 else 0
        for idx in range(start_idx, m_blocks):
            prev_idx = (idx - 1) % m_blocks
            # Hybrid Argon2id schedule: Pass 0 first half uses Argon2i (independent), else Argon2d (dependent)
            if r == 0 and idx < m_blocks // 2:
                mode = "Argon2i (indep)"
                j_bytes = hashlib.blake2b(struct.pack("<II", r, idx), digest_size=8).digest()
                ref_idx = struct.unpack("<Q", j_bytes)[0] % idx
            else:
                mode = "Argon2d (dep)  "
                j1 = struct.unpack("<Q", mem[prev_idx][:8])[0]
                pool = idx if r == 0 else m_blocks
                ref_idx = j1 % pool

            # Compression G(prev, ref): XOR + BLAKE2b + feedforward XOR
            xored = bytes(a ^ b for a, b in zip(mem[prev_idx], mem[ref_idx]))
            compressed = hashlib.blake2b(xored, digest_size=block_bytes).digest()
            new_blk = bytes(a ^ b for a, b in zip(compressed, xored))
            if r > 0:
                new_blk = bytes(a ^ b for a, b in zip(new_blk, mem[idx]))  # Argon2 v1.3 overwrite-XOR
            mem[idx] = new_blk
            if len(trace) < 6 or (r == 0 and idx in (m_blocks // 2 - 1, m_blocks // 2)):
                trace.append((r, idx, mode, ref_idx))

    tag = hashlib.blake2b(mem[-1], digest_size=32).digest()
    return tag, trace


def demo_memory_hard_kdfs() -> None:
    print("=== [4] Memory-Hard KDFs: PBKDF2 vs. scrypt (stdlib) & Mini-Argon2id ===")
    pw = b"Pink dotty curtains meander over seas of Xmas wishes"
    salt = secrets.token_bytes(16)

    t0 = time.perf_counter()
    dk_pbkdf2 = hashlib.pbkdf2_hmac("sha256", pw, salt, 100_000, dklen=32)
    dt_pbkdf2 = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    # Production stdlib memory-hard KDF: N=2^14, r=8, p=1 -> 128 * N * r = 16 MiB RAM
    dk_scrypt = hashlib.scrypt(pw, salt=salt, n=2**14, r=8, p=1, maxmem=32 * 1024 * 1024, dklen=32)
    dt_scrypt = (time.perf_counter() - t0) * 1000

    tag1, trace = mini_argon2id(pw, salt, t_passes=2, m_blocks=32)
    tag2, _ = mini_argon2id(pw, salt, t_passes=2, m_blocks=32)
    assert tag1 == tag2

    print(f"  PBKDF2 (100k iters, ~1 KB RAM) : {dt_pbkdf2:6.1f} ms -> {dk_pbkdf2.hex()[:24]}...")
    print(f"  scrypt (N=16384, 16 MiB RAM)   : {dt_scrypt:6.1f} ms -> {dk_scrypt.hex()[:24]}...")
    print(f"  Mini-Argon2id (t=2, m=32 blks) : {tag1.hex()[:24]}... (deterministic=True)")
    print("  Hybrid index switch (Pass 0 half 1 = Argon2i -> half 2 = Argon2d):")
    for r, idx, mode, ref in trace[-4:]:
        print(f"    pass={r} block={idx:02d} [{mode}] <- ref_block={ref:02d}")
    print()


# =============================================================================
# 4. BLUE TEAM: CS255 L15 S/KEY LAMPORT HASH CHAIN & MUTABLE BUFFER WIPING
# =============================================================================

def demo_skey_and_memory_wiping() -> None:
    print("=== [5] CS255 L15 S/Key Lamport Chain & PC §9.3 In-Place Buffer Wiping ===")
    seed = secrets.token_bytes(16)
    chain: List[bytes] = [seed]
    for _ in range(5):
        chain.append(hashlib.sha256(chain[-1]).digest()[:16])

    # Server stores ONLY the tip w_5 (never the seed!)
    server_tip = chain[5]
    for step in (4, 3, 2):
        otp = chain[step]
        ok = hmac.compare_digest(hashlib.sha256(otp).digest()[:16], server_tip)
        assert ok
        server_tip = otp
        print(f"  S/Key login w_{step} : ACCEPTED (H(w_{step}) == stored tip -> tip updated)")

    # Passive eavesdropper replays captured w_4
    replay_ok = hmac.compare_digest(hashlib.sha256(chain[4]).digest()[:16], server_tip)
    assert not replay_ok
    print(f"  Replay of old w_4: REJECTED (H(w_4) != w_2) — eavesdropper blocked!")

    # In-place zeroization of mutable bytearray secret
    secret_buf = bytearray(secrets.token_bytes(32))
    before_hex = secret_buf.hex()[:16]
    for i in range(len(secret_buf)):
        secret_buf[i] = 0
    assert all(b == 0 for b in secret_buf)
    print(f"  Mutable key wipe : {before_hex}... -> {secret_buf.hex()[:16]}... (zeroed in-place)")
    print("  [Note] In C/Rust use explicit_bzero()/zeroize + mlock() to defeat dead-store elimination & swap.")


if __name__ == "__main__":
    demo_ascii_truncation_collapse()
    demo_unsalted_vs_salted_and_checksum_bug()
    demo_hkdf_rfc5869()
    demo_memory_hard_kdfs()
    demo_skey_and_memory_wiping()
    print("\nALL DAY 14 CHECKS PASSED.")
