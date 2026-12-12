#!/usr/bin/env python3
"""
Cryptography - All-in-one | Day 03 Red/Blue Python Hacker Lab
Topic: Shannon's Oracle — Perfect Secrecy, The One-Time Pad & Many-Time Pad Exploits
Sources: Katz & Lindell 3E Ch.2, Serious Cryptography Ch.1, Stanford CS255 L1-L2

Pure Python 3 standard library only (no third-party packages).
Demonstrates:
  1. Blue Team: True One-Time Pad (secrets.token_bytes) & Plausible Deniability
     (every equal-length plaintext maps via a unique equiprobable key k' = c ^ m').
  2. Blue Team: Von Neumann Debiasing Extractor (KL Ch.2) turning biased bits
     (p = 0.80) into exact uniform bits without knowing p.
  3. Formal Trap (KL Ex. 2.11): Why forbidding the all-zero key (k != 0^l)
     breaks perfect secrecy and gives a PrivK^eav distinguisher advantage > 0.
  4. Red Team: Many-Time Pad (Venona / CS255) automated ASCII Space-Signature
     attack + Crib Dragging breaking reused OTP keys without knowing K.
  5. Red Team: Active OTP Malleability (bit-flipping without knowing K),
     proving Perfect Secrecy != Integrity / Non-Malleability (SC Ch.1).
"""

from collections import Counter
import random
import secrets
import string


def xor_bytes(a: bytes, b: bytes) -> bytes:
    """Bitwise XOR of two byte strings (truncated to shorter length)."""
    return bytes(x ^ y for x, y in zip(a, b))


# ---------------------------------------------------------------------------
# 1. BLUE TEAM: One-Time Pad & Exact Equivocation (Plausible Deniability)
# ---------------------------------------------------------------------------
def demo_otp_and_equivocation() -> None:
    print("=" * 72)
    print("[1] BLUE TEAM: One-Time Pad & Shannon Equivocation (KL §2.2)")
    print("=" * 72)

    m_real = b"ATTACK AT DAWN!!"
    key_real = secrets.token_bytes(len(m_real))
    ciphertext = xor_bytes(m_real, key_real)

    # Verify correctness: Dec_k(Enc_k(m)) == m
    decrypted = xor_bytes(ciphertext, key_real)
    assert decrypted == m_real

    # Construct an alternative equal-length message and its unique key k_alt
    m_decoy = b"RETREAT TO BAY!!"
    key_decoy = xor_bytes(ciphertext, m_decoy)
    assert xor_bytes(ciphertext, key_decoy) == m_decoy

    print(f"  Real plaintext  m_0 : {m_real.decode()}")
    print(f"  Uniform key     k_0 : {key_real.hex()}")
    print(f"  Ciphertext        c : {ciphertext.hex()}")
    print(f"  Decoy plaintext m_1 : {m_decoy.decode()}")
    print(f"  Decoy key       k_1 : {key_decoy.hex()}  (Pr[k_0] = Pr[k_1] = 2^-{len(m_real)*8})")
    print("  -> Even an unbounded adversary sees every 16-byte plaintext as equally consistent.\n")


# ---------------------------------------------------------------------------
# 2. BLUE TEAM: Von Neumann Unbiased Bit Extractor (KL Ch.2 Intro)
# ---------------------------------------------------------------------------
def von_neumann_extract(biased_bits: list[int]) -> list[int]:
    """Extract exact uniform bits from independent biased coin flips (unknown p)."""
    out = []
    for i in range(0, len(biased_bits) - 1, 2):
        b1, b2 = biased_bits[i], biased_bits[i + 1]
        if b1 == 1 and b2 == 0:
            out.append(0)
        elif b1 == 0 and b2 == 1:
            out.append(1)
        # Discard 00 and 11 pairs
    return out


def demo_von_neumann() -> None:
    print("=" * 72)
    print("[2] BLUE TEAM: Von Neumann Debiaser (KL Ch.2 Randomness Smoothing)")
    print("=" * 72)

    rng = random.Random(2026)  # deterministic simulation of a biased physical source
    p_bias = 0.80
    raw = [1 if rng.random() < p_bias else 0 for _ in range(20_000)]
    clean = von_neumann_extract(raw)

    raw_ones = sum(raw) / len(raw)
    clean_ones = sum(clean) / len(clean)
    assert abs(clean_ones - 0.5) < 0.03

    print(f"  Biased raw stream   : n={len(raw):,}, P(1)={raw_ones:.4f} (target bias {p_bias:.2f})")
    print(f"  Extracted clean bits: n={len(clean):,}, P(1)={clean_ones:.4f} (expected 0.5000)")
    print("  -> Because P(10) = p(1-p) == (1-p)p = P(01), bias cancels without knowing p.\n")


# ---------------------------------------------------------------------------
# 3. FORMAL TRAP (KL Ex. 2.11): Forbidding k = 0^l Destroys Perfect Secrecy
# ---------------------------------------------------------------------------
def demo_nonzero_key_trap() -> None:
    print("=" * 72)
    print("[3] FORMAL TRAP (KL Ex. 2.11): Why Forbidding k = 0^l Breaks Perfection")
    print("=" * 72)

    # Toy 3-bit OTP (|M| = 8). Forbid k = 000 => |K| = 7 < |M| = 8!
    # PrivK^eav adversary A picks m0 = 0b000, m1 = 0b111.
    # Rule: if c == m0, output 1 (since c == m0 is IMPOSSIBLE when b=0 and k!=0);
    #       if c == m1, output 0; otherwise flip a fair coin.
    m0, m1 = 0b000, 0b111
    valid_keys = [k for k in range(8) if k != 0]  # |K| = 7
    wins = 0
    trials = 0
    for b in (0, 1):
        m = m0 if b == 0 else m1
        for k in valid_keys:
            c = m ^ k
            if c == m0:
                guess = 1  # certain!
                wins += 2 * int(guess == b)
            elif c == m1:
                guess = 0  # certain!
                wins += 2 * int(guess == b)
            else:
                wins += 1  # 50/50 random guess (scaled by 2 for exact arithmetic)
            trials += 2

    win_prob = wins / trials  # exact: 1/2 + 1/(2*(2^l - 1)) = 8/14 = 4/7
    expected = 0.5 + 1 / (2 * (8 - 1))
    assert abs(win_prob - expected) < 1e-12

    print(f"  3-bit OTP without k=000: |M|=8, |K|=7 (< |M|, violates Theorem 2.11!)")
    print(f"  Exact Pr[PrivK^eav = 1] = {win_prob:.4f} (8/14 = 4/7 > 0.5000)")
    print("  -> Removing even ONE key breaks perfect secrecy: c=m_0 proves m_0 was NOT sent.\n")


# ---------------------------------------------------------------------------
# 4. RED TEAM: Many-Time Pad Attack (ASCII Space Signature + Crib Dragging)
# ---------------------------------------------------------------------------
def is_ascii_letter(byte_val: int) -> bool:
    return (65 <= byte_val <= 90) or (97 <= byte_val <= 122)


def recover_key_via_space_signature(ciphertexts: list[bytes]) -> bytearray:
    """
    Exploit ASCII structure when a pad K is reused across English messages:
    For any letter L and space 0x20: (L ^ 0x20) toggles bit 5 -> swaps case,
    so (L ^ 0x20) is ALWAYS an ASCII letter! Meanwhile (L1 ^ L2) is < 0x20 or non-letter.
    If c_i[pos] ^ c_j[pos] is a letter for many j != i, then m_i[pos] is very likely ' '.
    """
    max_len = max(len(c) for c in ciphertexts)
    recovered_key = bytearray(max_len)
    known_mask = [False] * max_len

    for pos in range(max_len):
        active = [idx for idx, ct in enumerate(ciphertexts) if pos < len(ct)]
        if len(active) < 3:
            continue

        votes = Counter()
        for i in active:
            letter_hits = 0
            for j in active:
                if i == j:
                    continue
                x = ciphertexts[i][pos] ^ ciphertexts[j][pos]
                if x == 0 or is_ascii_letter(x):
                    letter_hits += 1
            # A space at m_i[pos] produces a letter (or 0 for another space) against nearly all j
            if letter_hits >= len(active) - 2:
                candidate_k = ciphertexts[i][pos] ^ 0x20
                # Confirm candidate_k decrypts all active messages to printable ASCII
                if all(32 <= (ciphertexts[j][pos] ^ candidate_k) <= 126 for j in active):
                    votes[candidate_k] += letter_hits

        if votes:
            recovered_key[pos] = votes.most_common(1)[0][0]
            known_mask[pos] = True

    return recovered_key, known_mask


def crib_drag(c1: bytes, c2: bytes, crib: bytes) -> list[tuple[int, str]]:
    """Slide a guessed plaintext crib across c1 ^ c2 and return printable ASCII hits."""
    xored = xor_bytes(c1, c2)
    allowed = set(string.ascii_letters + " .,!?'-")
    hits = []
    for offset in range(len(xored) - len(crib) + 1):
        snippet = xor_bytes(xored[offset : offset + len(crib)], crib)
        try:
            text = snippet.decode("ascii")
        except UnicodeDecodeError:
            continue
        if all(ch in allowed for ch in text):
            hits.append((offset, text))
    return hits


def demo_many_time_pad_attack() -> None:
    print("=" * 72)
    print("[4] RED TEAM: Many-Time Pad (Venona / CS255 Space-Signature & Crib Drag)")
    print("=" * 72)

    messages = [
        b"We can factor the number fifteen with quantum computers today",
        b"The secret message is when using a stream cipher never use key",
        b"Euler would probably enjoy that now his theorem becomes public",
        b"The nice thing about Keeyloq is now we cryptanalyze it faster ",
        b"The ciphertext produced by a weak encryption algorithm looks  ",
        b"You don't want to buy a set of car keys from a guy who copies ",
        b"There are two types of cryptography one keeps sisters out of  ",
        b"A one time pad should never ever be reused across two dispatches",
    ]
    target_idx = 1  # We want to recover messages[1] blind!
    pad_len = max(len(m) for m in messages)
    reused_pad = secrets.token_bytes(pad_len)
    ciphertexts = [xor_bytes(m, reused_pad) for m in messages]

    rec_key, mask = recover_key_via_space_signature(ciphertexts)
    target_ct = ciphertexts[target_idx]
    recovered_chars = []
    correct_count = 0
    for pos, b in enumerate(target_ct):
        if mask[pos]:
            ch = chr(b ^ rec_key[pos])
            recovered_chars.append(ch)
            if (b ^ rec_key[pos]) == messages[target_idx][pos]:
                correct_count += 1
        else:
            recovered_chars.append("_")

    recovered_str = "".join(recovered_chars)
    accuracy = correct_count / len(target_ct)
    assert accuracy >= 0.70, f"Expected >=70% blind recovery, got {accuracy:.1%}"

    print(f"  Ciphertexts intercepted (same pad K): {len(ciphertexts)}")
    print(f"  Blind space-signature recovery ({correct_count}/{len(target_ct)} = {accuracy:.1%} exact bytes):")
    print(f"    Recovered: {recovered_str}")
    print(f"    Actual   : {messages[target_idx].decode()}")

    # Also show targeted crib-dragging between c[1] and c[7]
    crib = b"one time pad"
    hits = crib_drag(ciphertexts[1], ciphertexts[7], crib)
    print(f"\n  Crib-drag '{crib.decode()}' on (c_1 ^ c_7):")
    for offset, fragment in hits:
        print(f"    offset {offset:2d} -> '{fragment}'  (reveals m_1[{offset}:{offset+len(crib)}])")
    assert any("e secret mes" in frag for _, frag in hits)
    print()


# ---------------------------------------------------------------------------
# 5. RED TEAM: Active OTP Malleability (Bit-Flipping Attack — SC Ch.1)
# ---------------------------------------------------------------------------
def demo_otp_malleability() -> None:
    print("=" * 72)
    print("[5] RED TEAM: OTP Malleability — Perfect Secrecy != Integrity (SC Ch.1)")
    print("=" * 72)

    m_orig = b"WIRE $1000 TO ALICE"
    k = secrets.token_bytes(len(m_orig))  # Single-use! Perfectly secret!
    c_orig = xor_bytes(m_orig, k)

    # Mallory knows the message template ("WIRE $1000 TO ALICE") and wants "$9999 TO EVIL!"
    # Mallory NEVER learns k, yet computes delta = m_orig ^ m_forged:
    m_target = b"WIRE $9999 TO EVIL!"
    delta = xor_bytes(m_orig, m_target)
    c_forged = xor_bytes(c_orig, delta)

    # Bob decrypts c_forged with the honest secret key k:
    bob_plaintext = xor_bytes(c_forged, k)
    assert bob_plaintext == m_target

    print(f"  Original plaintext : {m_orig.decode()}")
    print(f"  Intercepted c      : {c_orig.hex()}")
    print(f"  Mallory XOR mask Δ : {delta.hex()}")
    print(f"  Forged c' = c ^ Δ  : {c_forged.hex()}")
    print(f"  Bob decrypts c'    : {bob_plaintext.decode()}  [TAMPERED UNDETECTED!]")
    print("  -> Lesson: OTP is perfectly secret against passive Eve, but 100% malleable")
    print("     against active Mallory. Real channels MUST add a MAC / AEAD!\n")


def main() -> None:
    demo_otp_and_equivocation()
    demo_von_neumann()
    demo_nonzero_key_trap()
    demo_many_time_pad_attack()
    demo_otp_malleability()
    print("[PASS] All Day 03 Shannon's Oracle & OTP Red/Blue verifications succeeded.")


if __name__ == "__main__":
    main()
