#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 11 Hacker Lab
SHA-2, Keccak's Sponge, BLAKE2 & The Length-Extension Exploit

Stdlib-only Python 3 lab demonstrating:
  1. Pure-Python SHA-256 compression & Merkle-Damgard padding (FIPS 180-4)
  2. Red Team: Live SHA-256 length-extension forgery against H(secret || msg)
     without knowing `secret` (including secret-length probing)
  3. Red Team: SafeStore Proof-of-Storage H(M || C) cheating attack & H(C || M) fix
  4. Blue Team: Defenses via SHA_d-256 (PC Def. 7), SHA3-256/SHAKE256 sponge,
     keyed BLAKE2b (finalization flag), and HMAC-SHA256
"""

import hashlib
import hmac
import secrets
import struct

# ---------------------------------------------------------------------------
# 1. Pure-Python SHA-256 Compression Core (FIPS 180-4 / SC Listing 6-8)
# ---------------------------------------------------------------------------

SHA256_IV = (
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
)

SHA256_K = (
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
)

MASK32 = 0xFFFFFFFF


def _rotr32(x: int, n: int) -> int:
    return ((x >> n) | (x << (32 - n))) & MASK32


def sha256_compress(state: tuple[int, ...], block: bytes) -> tuple[int, ...]:
    """Single 512-bit SHA-256 Davies-Meyer compression step."""
    assert len(block) == 64
    w = list(struct.unpack(">16I", block))
    for i in range(16, 64):
        s0 = _rotr32(w[i - 15], 7) ^ _rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3)
        s1 = _rotr32(w[i - 2], 17) ^ _rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10)
        w.append((w[i - 16] + s0 + w[i - 7] + s1) & MASK32)

    a, b, c, d, e, f, g, h = state
    for i in range(64):
        S1 = _rotr32(e, 6) ^ _rotr32(e, 11) ^ _rotr32(e, 25)
        ch = (e & f) ^ ((~e & MASK32) & g)
        t1 = (h + S1 + ch + SHA256_K[i] + w[i]) & MASK32
        S0 = _rotr32(a, 2) ^ _rotr32(a, 13) ^ _rotr32(a, 22)
        maj = (a & b) ^ (a & c) ^ (b & c)
        t2 = (S0 + maj) & MASK32
        h, g, f, e, d, c, b, a = (
            g, f, e, (d + t1) & MASK32, c, b, a, (t1 + t2) & MASK32
        )

    return tuple((s + v) & MASK32 for s, v in zip(state, (a, b, c, d, e, f, g, h)))


def md_pad(total_msg_len_bytes: int) -> bytes:
    """Return the exact Merkle-Damgard glue padding for a message of `total_msg_len_bytes`."""
    rem = (total_msg_len_bytes + 1) % 64
    zero_pad_len = (56 - rem) % 64
    return b"\x80" + (b"\x00" * zero_pad_len) + struct.pack(">Q", total_msg_len_bytes * 8)


def sha256_custom(data: bytes, init_state: tuple[int, ...] = SHA256_IV, prefix_len: int = 0) -> str:
    """Compute SHA-256 starting from an arbitrary chaining state and virtual prefix length."""
    padded = data + md_pad(prefix_len + len(data))
    state = init_state
    for off in range(0, len(padded), 64):
        state = sha256_compress(state, padded[off : off + 64])
    return struct.pack(">8I", *state).hex()


# ---------------------------------------------------------------------------
# 2. Red Team: Length-Extension Forgery Against Naive Prefix-MAC H(secret || m)
# ---------------------------------------------------------------------------

class VulnerableTokenServer:
    """Simulates a flawed API server authenticating tokens via SHA-256(secret || msg)."""

    def __init__(self, secret: bytes):
        self._secret = secret  # Never exposed to the attacker!

    def sign(self, msg: bytes) -> str:
        return hashlib.sha256(self._secret + msg).hexdigest()

    def verify(self, msg: bytes, tag_hex: str) -> bool:
        expected = hashlib.sha256(self._secret + msg).hexdigest()
        return hmac.compare_digest(expected, tag_hex)


def forge_length_extension(
    orig_msg: bytes,
    orig_tag_hex: str,
    secret_len_guess: int,
    evil_suffix: bytes,
) -> tuple[bytes, str]:
    """Forge (orig_msg || glue_pad || evil_suffix, valid_tag) with ZERO knowledge of secret."""
    # Parse the public 256-bit digest back into the 8 internal SHA-256 state words
    resumed_state = struct.unpack(">8I", bytes.fromhex(orig_tag_hex))
    glue = md_pad(secret_len_guess + len(orig_msg))
    # Total bytes already absorbed into `resumed_state`:
    absorbed_len = secret_len_guess + len(orig_msg) + len(glue)
    assert absorbed_len % 64 == 0

    forged_tag = sha256_custom(evil_suffix, init_state=resumed_state, prefix_len=absorbed_len)
    forged_msg = orig_msg + glue + evil_suffix
    return forged_msg, forged_tag


# ---------------------------------------------------------------------------
# 3. Red Team: SafeStore Proof-of-Storage Cheat on H(M || C) (SC pp. 125-126)
# ---------------------------------------------------------------------------

def demo_safestore_cheat() -> None:
    print("\n=== PART 2: SafeStore Proof-of-Storage Cheat (SC pp. 125-126) ===")
    # Suppose client uploads a 4 KiB file M (exact multiple of 64-byte SHA-256 block)
    file_M = secrets.token_bytes(4096)

    # Dishonest cloud server hashes M into a tiny 32-byte mid-state, then DELETES M!
    mid_state = SHA256_IV
    for off in range(0, len(file_M), 64):
        mid_state = sha256_compress(mid_state, file_M[off : off + 64])
    saved_state_bytes = struct.pack(">8I", *mid_state)
    print(f"  Original file size: {len(file_M)} bytes -> Dishonest server keeps only {len(saved_state_bytes)} bytes!")

    # Client sends fresh random challenge C asking for SHA-256(M || C)
    challenge = secrets.token_bytes(32)
    honest_response = hashlib.sha256(file_M + challenge).hexdigest()
    cheated_response = sha256_custom(
        challenge,
        init_state=struct.unpack(">8I", saved_state_bytes),
        prefix_len=len(file_M),
    )
    assert honest_response == cheated_response
    print(f"  Challenge C (prefix): {challenge.hex()[:24]}...")
    print(f"  Client expected H(M||C): {honest_response[:32]}...")
    print(f"  Cheater reply (no M!):   {cheated_response[:32]}...  [MATCH -> CHEAT SUCCEEDED!]")

    # Fix: put challenge FIRST -> H(C || M). Without M, server cannot compute H(C || M)!
    fixed_hash = hashlib.sha256(challenge + file_M).hexdigest()
    print(f"  Fixed protocol H(C||M):  {fixed_hash[:32]}...  [Server MUST retain full M]")


# ---------------------------------------------------------------------------
# 4. Blue Team: Defenses (SHA_d-256, SHA3-256 Sponge, Keyed BLAKE2b, HMAC)
# ---------------------------------------------------------------------------

def demo_defenses(secret: bytes, orig_msg: bytes, forged_msg: bytes) -> None:
    print("\n=== PART 3: Blue-Team Defenses Against Length Extension ===")
    # 1. Ferguson & Schneier's SHA_d-256 (PC Def. 7)
    def sha_d256(data: bytes) -> str:
        return hashlib.sha256(hashlib.sha256(data).digest()).hexdigest()

    t_shad_orig = sha_d256(secret + orig_msg)
    t_shad_ext = sha_d256(secret + forged_msg)
    print(f"  [1] SHA_d-256(k||m)   [PC Def. 7]:  {t_shad_orig[:32]}... (extension blocked; outer hash hides state)")
    assert t_shad_orig != t_shad_ext

    # 2. Keccak / SHA-3 Sponge (FIPS 202: r=1088, c=512 hidden capacity)
    t_sha3 = hashlib.sha3_256(secret + orig_msg).hexdigest()
    t_shake = hashlib.shake_256(secret + orig_msg).hexdigest(48)
    print(f"  [2] SHA3-256(k||m)    [c=512b]:     {t_sha3[:32]}... (512 hidden capacity bits block resumption)")
    print(f"      SHAKE256 XOF (48B) [FIPS 202]:  {t_shake[:32]}... (len={len(t_shake)//2} bytes squeezed)")

    # 3. BLAKE2b native keyed mode (finalization flag f0 = 0xFF..FF on last block)
    t_blake2 = hashlib.blake2b(orig_msg, key=secret, digest_size=32).hexdigest()
    print(f"  [3] BLAKE2b(m, key=k) [final flag]: {t_blake2[:32]}... (native keyed mode, >2 Gbps, immune)")

    # 4. HMAC-SHA256 (preview of Day 12)
    t_hmac = hmac.new(secret, orig_msg, hashlib.sha256).hexdigest()
    print(f"  [4] HMAC-SHA256(k, m) [Day 12]:     {t_hmac[:32]}... (provable PRF/MAC even over Merkle-Damgard)")


def main() -> None:
    # Self-test pure-Python SHA-256 against stdlib hashlib
    for sample in (b"", b"abc", b"The quick brown fox jumps over the lazy dog", b"A" * 130):
        assert sha256_custom(sample) == hashlib.sha256(sample).hexdigest()
    print("=== SELF-TEST: Pure-Python SHA-256 matches hashlib.sha256 100% ===")

    print("\n=== PART 1: Red-Team SHA-256 Length-Extension Exploit ===")
    # Unknown random 18-byte server secret
    unknown_secret = b"obsidian_vault_key"  # 18 bytes
    server = VulnerableTokenServer(unknown_secret)

    orig_msg = b"user=alice&role=viewer"
    orig_tag = server.sign(orig_msg)
    evil_suffix = b"&role=admin"

    print(f"  Intercepted msg: {orig_msg.decode()}")
    print(f"  Intercepted tag: {orig_tag}")
    print(f"  Goal payload:    {evil_suffix.decode()} (without knowing server secret!)")

    # Attacker doesn't even need to know exact secret length; probe 1..32 bytes
    found = None
    for guessed_len in range(1, 33):
        candidate_msg, candidate_tag = forge_length_extension(
            orig_msg, orig_tag, guessed_len, evil_suffix
        )
        if server.verify(candidate_msg, candidate_tag):
            found = (guessed_len, candidate_msg, candidate_tag)
            break

    assert found is not None, "Length extension attack failed!"
    guessed_len, forged_msg, forged_tag = found
    print(f"  [+] Secret length recovered by oracle probing: {guessed_len} bytes")
    print(f"  [+] Forged msg ({len(forged_msg)}B): {forged_msg!r}")
    print(f"  [+] Forged tag:  {forged_tag}")
    print(f"  [+] Server verify(forged_msg, forged_tag) == {server.verify(forged_msg, forged_tag)}  [AUTH BYPASSED!]")

    demo_safestore_cheat()
    demo_defenses(unknown_secret, orig_msg, forged_msg)
    print("\nAll Day 11 Red/Blue cryptographic verifications passed.")


if __name__ == "__main__":
    main()
