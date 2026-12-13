#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 04 Hacker Lab
Taming Chaos: Entropy Pools, Fortuna & Catastrophic RNG Flaws

Synthesizes:
  - Serious Cryptography (Aumasson), Ch. 2
  - Practical Cryptography (Ferguson & Schneier), Ch. 10 (Fortuna)
  - Stanford CS255, Lecture 2

Standard library ONLY (no third-party packages required).
Run: python3 day-04-a1-entropy-prngs-fortuna-and-rng-bugs.py
"""

import hashlib
import hmac
import math
import random
import secrets
import struct
import time


# =============================================================================
# PART 1: SHANNON ENTROPY vs. MIN-ENTROPY & CRYPTOCAT MODULO BIAS
# =============================================================================

def shannon_entropy(probs: list[float]) -> float:
    return -sum(p * math.log2(p) for p in probs if p > 0)


def min_entropy(probs: list[float]) -> float:
    return -math.log2(max(probs))


def demo_entropy_and_modulo_bias() -> None:
    print("=" * 72)
    print("PART 1 · SHANNON ENTROPY vs. MIN-ENTROPY & CRYPTOCAT OFF-BY-ONE BIAS")
    print("=" * 72)

    # A catastrophic skewed key distribution: one default key has probability 0.5,
    # while 1024 fallback keys split the other 0.5 uniformly.
    skewed = [0.5] + [0.5 / 1024] * 1024
    print(f"Skewed Keygen (50% default key + 1024 uniform fallbacks):")
    print(f"  Shannon entropy H(X)   = {shannon_entropy(skewed):.2f} bits  (looks deceptively high!)")
    print(f"  Min-entropy     H_∞(X) = {min_entropy(skewed):.2f} bits  (true worst-case: 50% first-try crack!)\n")

    # Reproduce Cryptocat's off-by-one rejection sampling bug (SC Ch. 2, p. 37):
    # Buggy: accept byte x if x <= 250 (251 values: 0..250 -> digit 0 appears 26x, others 25x)
    # Fixed: accept byte x if x <  250 (250 values: 0..249 -> every digit 0..9 appears 25x)
    buggy_counts = [0] * 10
    fixed_counts = [0] * 10
    for byte_val in range(256):
        if byte_val <= 250:
            buggy_counts[byte_val % 10] += 1
        if byte_val < 250:
            fixed_counts[byte_val % 10] += 1

    buggy_probs = [c / sum(buggy_counts) for c in buggy_counts]
    fixed_probs = [c / sum(fixed_counts) for c in fixed_counts]
    print("Cryptocat Rejection Sampling Audit (mapping random byte 0..255 -> digit 0..9):")
    print(f"  Buggy (x <= 250): digit '0' slots = {buggy_counts[0]}/251 ({buggy_probs[0]*100:.2f}%), "
          f"digits 1..9 = {buggy_counts[1]}/251 ({buggy_probs[1]*100:.2f}%)")
    print(f"  Fixed (x <  250): digit '0' slots = {fixed_counts[0]}/250 ({fixed_probs[0]*100:.2f}%), "
          f"digits 1..9 = {fixed_counts[1]}/250 ({fixed_probs[1]*100:.2f}%)")
    print(f"  16-digit min-entropy loss: fixed = {16 * min_entropy(fixed_probs):.2f} bits vs. "
          f"buggy = {16 * min_entropy(buggy_probs):.2f} bits")
    print(f"  Blue-team stdlib call: secrets.randbelow(10) -> {''.join(str(secrets.randbelow(10)) for _ in range(16))}\n")


# =============================================================================
# PART 2: RED-TEAM EXPLOIT — CLONING PYTHON'S MERSENNE TWISTER (MT19937)
# =============================================================================

def _unbitshift_right_xor(y: int, shift: int) -> int:
    """Invert y = x ^ (x >> shift) on 32-bit integers."""
    x = 0
    for i in range(0, 32, shift):
        part_mask = ((1 << shift) - 1) << max(0, 32 - shift - i)
        if i == 0:
            x |= y & part_mask
        else:
            x |= (y ^ (x >> shift)) & part_mask
    return x & 0xFFFFFFFF


def _unbitshift_left_xor_mask(y: int, shift: int, mask: int) -> int:
    """Invert y = x ^ ((x << shift) & mask) on 32-bit integers."""
    x = 0
    for i in range(0, 32, shift):
        part_mask = ((1 << shift) - 1) << i
        part = (y ^ ((x << shift) & mask)) & part_mask
        x |= part
    return x & 0xFFFFFFFF


def untemper_mt19937(y: int) -> int:
    """Bijectively invert MT19937's linear GF(2) tempering step."""
    y = _unbitshift_right_xor(y, 18)
    y = _unbitshift_left_xor_mask(y, 15, 0xEFC60000)
    y = _unbitshift_left_xor_mask(y, 7, 0x9D2C5680)
    y = _unbitshift_right_xor(y, 11)
    return y & 0xFFFFFFFF


def demo_clone_mersenne_twister() -> None:
    print("=" * 72)
    print("PART 2 · RED-TEAM EXPLOIT: CLONING MT19937 FROM 624 OUTPUTS")
    print("=" * 72)

    # Victim initializes Python's non-cryptographic `random` with a huge 256-bit secret seed!
    # Even a 256-bit seed cannot save a linear generator.
    victim_seed = secrets.randbits(256)
    victim = random.Random(victim_seed)

    # Attacker observes 624 consecutive 32-bit outputs (e.g., session tokens / nonces).
    observed = [victim.getrandbits(32) for _ in range(624)]

    # Attacker untempers every output word to recover the exact 624-word internal state.
    recovered_state = tuple(untemper_mt19937(word) for word in observed) + (624,)
    clone = random.Random()
    clone.setstate((3, recovered_state, None))

    # Predict the next 5 secret tokens without ever knowing `victim_seed`!
    matches = 0
    for step in range(1, 6):
        actual = victim.getrandbits(32)
        predicted = clone.getrandbits(32)
        ok = actual == predicted
        matches += int(ok)
        print(f"  Token #{step}: victim=0x{actual:08x}  predicted=0x{predicted:08x}  [{'MATCH' if ok else 'MISS'}]")

    assert matches == 5, "MT19937 clone must predict 100% of future outputs!"
    print("  Result: 5/5 future outputs predicted with 100% precision (despite 256-bit seed!).\n")


# =============================================================================
# PART 3: RED-TEAM EXPLOIT — 15-BIT PID SEEDING & BOOT-TIME SHARED PRIMES
# =============================================================================

def demo_catastrophic_rng_flaws() -> None:
    print("=" * 72)
    print("PART 3 · DEBIAN 15-BIT PID COLLAPSE & BOOT-TIME SHARED-PRIME RSA GCD")
    print("=" * 72)

    # 3A: Debian OpenSSL 2008 model (CVE-2008-0166): only 15-bit PID (1..32767) varies.
    target_pid = 13370
    target_key = hashlib.sha256(f"debian-weak-rng:pid={target_pid}".encode()).digest()
    target_fingerprint = hashlib.sha256(target_key).hexdigest()[:16]

    t0 = time.perf_counter()
    cracked_pid = None
    for candidate_pid in range(1, 32768):
        cand_key = hashlib.sha256(f"debian-weak-rng:pid={candidate_pid}".encode()).digest()
        if hashlib.sha256(cand_key).hexdigest()[:16] == target_fingerprint:
            cracked_pid = candidate_pid
            break
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert cracked_pid == target_pid
    print(f"  [Debian 15-bit Space] Cracked target PID={cracked_pid} out of 32,767 keys in {elapsed_ms:.1f} ms!")

    # 3B: Boot-time low-entropy shared prime ("Mining Your Ps and Qs", 2012)
    # Two headless routers boot with identical initial state -> generate same prime p,
    # then harvest a trickle of entropy before generating distinct q1 != q2.
    p = 104729  # toy prime for instant demo; real RSA uses 1024-bit primes
    q1 = 1299709
    q2 = 15485863
    n1 = p * q1
    n2 = p * q2
    shared_p = math.gcd(n1, n2)
    assert shared_p == p
    print(f"  [Boot-Time Shared Prime] N1={n1}, N2={n2}")
    print(f"  Instant Euclidean gcd(N1, N2) = {shared_p} -> factors BOTH moduli (q1={n1//shared_p}, q2={n2//shared_p})!\n")


# =============================================================================
# PART 4: BLUE-TEAM BUILD — MINI-FORTUNA CSPRNG (32 POOLS + REKEYING)
# =============================================================================

def sha_d_256(data: bytes) -> bytes:
    """Ferguson & Schneier's double SHA-256 (SHA_d-256) to block length-extension."""
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


class MiniFortuna:
    """
    Faithful stdlib-only prototype of Fortuna (Practical Cryptography Ch. 10).
    Uses HMAC-SHA256 counter-mode blocks (truncated to 16 bytes) in place of AES-256-CTR
    so the lab requires zero external packages while preserving every architectural invariant:
      - 32 entropy pools P_0..P_31 with round-robin source routing
      - Reseed schedule: pool P_i participates iff (2**i) divides ReseedCnt
      - Automatic post-output rekeying K <- GenerateBlocks(2) for backtracking resistance
      - 1 MiB (2^20 byte) single-request ceiling
    """

    MIN_POOL_SIZE = 64
    MAX_REQUEST_BYTES = 1 << 20

    def __init__(self, min_reseed_interval_s: float = 0.0) -> None:
        self.key = b"\x00" * 32
        self.counter = 0
        self.reseed_cnt = 0
        self.pools = [bytearray() for _ in range(32)]
        self.last_reseed_ts = 0.0
        self.min_reseed_interval_s = min_reseed_interval_s

    def _reseed_generator(self, seed_material: bytes) -> None:
        self.key = sha_d_256(self.key + seed_material)
        self.counter += 1  # Non-zero counter marks generator as seeded

    def _generate_blocks(self, num_blocks: int) -> bytes:
        assert self.counter != 0, "Generator has not been seeded yet!"
        out = bytearray()
        for _ in range(num_blocks):
            ctr_bytes = self.counter.to_bytes(16, "little")
            # 16-byte PRF block under K (in production Fortuna: AES-256(K, C))
            block = hmac.new(self.key, ctr_bytes, hashlib.sha256).digest()[:16]
            out.extend(block)
            self.counter += 1
        return bytes(out)

    def _pseudo_random_data(self, n: int) -> bytes:
        assert 0 <= n <= self.MAX_REQUEST_BYTES, "Request exceeds Fortuna 1 MiB cap!"
        num_blocks = (n + 15) // 16
        result = self._generate_blocks(num_blocks)[:n]
        # Backtracking resistance (forward secrecy): immediately overwrite K!
        self.key = self._generate_blocks(2)  # 32 fresh bytes
        return result

    def add_random_event(self, source_id: int, pool_idx: int, event_data: bytes) -> None:
        assert 0 <= source_id <= 255
        assert 0 <= pool_idx <= 31
        assert 1 <= len(event_data) <= 32
        self.pools[pool_idx].extend(struct.pack("BB", source_id, len(event_data)))
        self.pools[pool_idx].extend(event_data)

    def random_data(self, n: int) -> tuple[bytes, list[int]]:
        """Returns (random_bytes, pools_used_in_reseed)."""
        used_pools: list[int] = []
        now = time.monotonic()
        if len(self.pools[0]) >= self.MIN_POOL_SIZE and (now - self.last_reseed_ts) >= self.min_reseed_interval_s:
            self.reseed_cnt += 1
            self.last_reseed_ts = now
            seed_buf = bytearray()
            for i in range(32):
                if self.reseed_cnt % (1 << i) == 0:
                    seed_buf.extend(sha_d_256(bytes(self.pools[i])))
                    self.pools[i].clear()
                    used_pools.append(i)
                else:
                    # Ferguson & Schneier optimization (PC p. 176): once 2^i fails, all larger i fail
                    break
            self._reseed_generator(bytes(seed_buf))
        return self._pseudo_random_data(n), used_pools


def demo_mini_fortuna() -> None:
    print("=" * 72)
    print("PART 4 · BLUE-TEAM BUILD: MINI-FORTUNA 32-POOL ACCUMULATOR & REKEYING")
    print("=" * 72)

    fortuna = MiniFortuna(min_reseed_interval_s=0.0)
    # Initial seed file simulation (64 bytes from OS CSPRNG)
    fortuna._reseed_generator(secrets.token_bytes(64))

    # Demonstrate Backtracking Resistance: key changes after every single request
    key_before = fortuna.key
    sample1, _ = fortuna.random_data(16)
    key_after = fortuna.key
    assert key_before != key_after
    print(f"  [Backtracking Resistance] Output={sample1.hex()}")
    print(f"    Key before call: {key_before.hex()[:24]}...")
    print(f"    Key after  call: {key_after.hex()[:24]}...  (old key irreversibly erased!)")

    # Demonstrate Exponential Pool Schedule across 8 reseeds
    print("\n  [32-Pool Exponential Reseed Schedule] (2^i divides ReseedCnt):")
    for reseed_round in range(1, 9):
        # Source 1 feeds 64 bytes into P_0 (plus round-robin dust across other pools)
        for p_idx in range(8):
            fortuna.add_random_event(source_id=1, pool_idx=p_idx, event_data=secrets.token_bytes(32))
            fortuna.add_random_event(source_id=1, pool_idx=p_idx, event_data=secrets.token_bytes(32))
        out, used = fortuna.random_data(16)
        pool_labels = ", ".join(f"P{i}" for i in used)
        print(f"    Reseed #{reseed_round:2d} (bin={reseed_round:04b}) -> drained [{pool_labels:18s}] -> {out.hex()[:16]}...")

    print("\n  All Day 04 Red/Blue checks passed cleanly!")


if __name__ == "__main__":
    demo_entropy_and_modulo_bias()
    demo_clone_mersenne_twister()
    demo_catastrophic_rng_flaws()
    demo_mini_fortuna()
