#!/usr/bin/env python3
"""
Cryptography - All-in-one | Day 02 Red/Blue Python Hacker Lab
Topic: Ancient Ciphers, Kerckhoffs' First Law & Statistical Cryptanalysis
Sources: Serious Cryptography Ch.1, Practical Cryptography §3.1, Katz & Lindell 3E §1.3

Pure Python 3 standard library only (no third-party packages).
Demonstrates:
  1. Automated Shift Cipher recovery via KL Eq. (1.2) correlation I_j and chi-squared (χ²).
  2. Blind Ciphertext-Only Attack (COA) on Vigenère:
     - Phase A: Kasiski examination (repeated trigram distances & factor votes)
     - Phase B: Index of Coincidence (IC) sweep comparing ~0.065 (English) vs ~0.0385 (uniform)
     - Phase C: Independent coset recovery collapsing O(26^t) brute force to O(26 * t)
  3. Why classical ciphers fail Kerckhoffs' Law + preview of Day 03 (key length == message length).
"""

from collections import Counter, defaultdict
from math import gcd
import string

ALPHABET = string.ascii_uppercase

# Standard English letter frequencies (Katz & Lindell 3E, Fig. 1.3)
ENGLISH_FREQ = [
    0.08167, 0.01492, 0.02782, 0.04253, 0.12702, 0.02228, 0.02015,
    0.06094, 0.06966, 0.00153, 0.00772, 0.04025, 0.02406, 0.06749,
    0.07507, 0.01929, 0.00095, 0.05987, 0.06327, 0.09056, 0.02758,
    0.00978, 0.02360, 0.00150, 0.01974, 0.00074,
]
ENGLISH_IC = sum(p * p for p in ENGLISH_FREQ)  # ~0.0655


def clean_alpha(text: str) -> str:
    """Keep only A-Z uppercase letters (standard classical cipher preprocessing)."""
    return "".join(ch for ch in text.upper() if "A" <= ch <= "Z")


def vigenere_encrypt(plaintext: str, key: str) -> str:
    """Encrypt plaintext under polyalphabetic shift key (period t = len(key))."""
    pt = clean_alpha(plaintext)
    k = clean_alpha(key)
    out = []
    for i, ch in enumerate(pt):
        shift = ord(k[i % len(k)]) - 65
        out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
    return "".join(out)


def vigenere_decrypt(ciphertext: str, key: str) -> str:
    """Decrypt Vigenère ciphertext given key."""
    ct = clean_alpha(ciphertext)
    k = clean_alpha(key)
    out = []
    for i, ch in enumerate(ct):
        shift = ord(k[i % len(k)]) - 65
        out.append(chr((ord(ch) - 65 - shift) % 26 + 65))
    return "".join(out)


def letter_freqs(stream: str) -> list[float]:
    """Return observed relative frequencies q_0 .. q_25 for an uppercase stream."""
    n = len(stream)
    if n == 0:
        return [0.0] * 26
    counts = Counter(stream)
    return [counts.get(ALPHABET[i], 0) / n for i in range(26)]


def index_of_coincidence(stream: str) -> float:
    """Finite-sample Index of Coincidence: sum c_i(c_i - 1) / (N(N - 1))."""
    n = len(stream)
    if n < 2:
        return 0.0
    counts = Counter(stream)
    return sum(c * (c - 1) for c in counts.values()) / (n * (n - 1))


def kl_correlation_score(stream: str, shift: int) -> float:
    """Katz & Lindell Eq. (1.2): I_j = sum_{i=0}^{25} p_i * q_{(i + shift) mod 26}."""
    q = letter_freqs(stream)
    return sum(ENGLISH_FREQ[i] * q[(i + shift) % 26] for i in range(26))


def chi_squared_score(stream: str, shift: int) -> float:
    """Pearson chi-squared statistic comparing shifted stream against English frequencies."""
    n = len(stream)
    counts = Counter(stream)
    total = 0.0
    for i in range(26):
        obs = counts.get(ALPHABET[(i + shift) % 26], 0)
        exp = n * ENGLISH_FREQ[i]
        total += ((obs - exp) ** 2) / exp
    return total


def crack_shift_stream(stream: str) -> tuple[int, float, float]:
    """Recover single shift key k in {0..25} via lowest chi-squared (verified by I_j)."""
    best_shift = min(range(26), key=lambda s: chi_squared_score(stream, s))
    return (
        best_shift,
        chi_squared_score(stream, best_shift),
        kl_correlation_score(stream, best_shift),
    )


def kasiski_candidates(ciphertext: str, ngram_len: int = 3, max_period: int = 16) -> list[tuple[int, int]]:
    """Find repeated n-grams and tally factor votes for candidate key lengths."""
    positions: dict[str, list[int]] = defaultdict(list)
    for i in range(len(ciphertext) - ngram_len + 1):
        positions[ciphertext[i : i + ngram_len]].append(i)

    distances = []
    for pos_list in positions.values():
        if len(pos_list) >= 2:
            for a, b in zip(pos_list, pos_list[1:]):
                distances.append(b - a)

    factor_votes: Counter[int] = Counter()
    for d in distances:
        for cand in range(2, max_period + 1):
            if d % cand == 0:
                factor_votes[cand] += 1
    return factor_votes.most_common(6)


def average_coset_ic(ciphertext: str, period: int) -> float:
    """Average Index of Coincidence across all cosets c_j, c_{j+t}, c_{j+2t}, ..."""
    cosets = [ciphertext[offset::period] for offset in range(period)]
    return sum(index_of_coincidence(c) for c in cosets) / period


def crack_vigenere(ciphertext: str, max_period: int = 16) -> tuple[str, str, list[tuple[int, float]]]:
    """Full blind Ciphertext-Only Attack (COA) on Vigenère without knowing key or length."""
    ct = clean_alpha(ciphertext)
    ic_profile = [(t, average_coset_ic(ct, t)) for t in range(1, max_period + 1)]

    # Pick smallest period whose average IC crosses the English threshold (0.058),
    # falling back to highest IC if ciphertext is very short.
    candidates = [t for t, ic in ic_profile if ic >= 0.058]
    est_period = candidates[0] if candidates else max(ic_profile, key=lambda x: x[1])[0]

    # Solve each coset independently: O(26 * t) instead of O(26^t)
    recovered_key_chars = []
    for offset in range(est_period):
        coset = ct[offset::est_period]
        shift, _, _ = crack_shift_stream(coset)
        recovered_key_chars.append(ALPHABET[shift])

    key = "".join(recovered_key_chars)
    plaintext = vigenere_decrypt(ct, key)
    return key, plaintext, ic_profile


def main() -> None:
    print("=" * 72)
    print("  DAY 02 RED/BLUE LAB: KERCKHOFFS' LAW & STATISTICAL CRYPTANALYSIS")
    print("=" * 72)

    # ------------------------------------------------------------------
    # PART 1: Automated Shift Cipher Attack (Katz & Lindell §1.3 Challenge)
    # ------------------------------------------------------------------
    kl_shift_ct = "OVDTHUFWVZZPISLRLFZHYLAOLYL"
    shift, chi2, corr = crack_shift_stream(kl_shift_ct)
    recovered_shift_pt = vigenere_decrypt(kl_shift_ct, ALPHABET[shift])
    print("\n[1] Automated Shift Cipher Break (KL §1.3 Challenge)")
    print(f"    Ciphertext : {kl_shift_ct}")
    print(f"    Best Shift : k = {shift} ('{ALPHABET[shift]}') | χ² = {chi2:.2f} | I_k = {corr:.4f} (target ~{ENGLISH_IC:.4f})")
    print(f"    Plaintext  : {recovered_shift_pt}")
    assert recovered_shift_pt == "HOWMANYPOSSIBLEKEYSARETHERE", "Shift attack failed!"

    # ------------------------------------------------------------------
    # PART 2: Blind Vigenère Ciphertext-Only Attack (Kasiski + IC + χ²)
    # ------------------------------------------------------------------
    secret_key = "OBSIDIAN"
    secret_dispatch = (
        "Kerckhoffs stated in eighteen eighty three that a cryptographic system must not "
        "require secrecy of the algorithm and can fall into the hands of the enemy without "
        "inconvenience. Whenever an organization hides a proprietary cipher instead of "
        "subjecting the design to public scrutiny, attackers eventually reverse engineer "
        "the binary and exploit every hidden flaw. Even polyalphabetic ciphers such as the "
        "Vigenere square collapse once the repeating key period leaks through Kasiski "
        "trigram distances and the Index of Coincidence spike near zero point zero six five. "
        "Splitting the ciphertext into independent coset streams turns an exponential key "
        "search into linear frequency analysis that a modern laptop finishes in milliseconds."
    )
    ct = vigenere_encrypt(secret_dispatch, secret_key)

    print("\n[2] Blind Vigenère COA (No Key, No Key Length Known)")
    print(f"    Ciphertext length : {len(ct)} letters | Naive brute force: 26^{len(secret_key)} = {26 ** len(secret_key):,}")
    print(f"    Sample ciphertext : {ct[:64]}...")

    kasiski_top = kasiski_candidates(ct, ngram_len=3, max_period=16)
    print(f"    Kasiski 3-gram factor votes (period, hits): {kasiski_top}")

    recovered_key, recovered_pt, ic_profile = crack_vigenere(ct, max_period=16)
    print("\n    Index of Coincidence sweep (English ~0.0655 vs Uniform 0.0385):")
    for period, ic in ic_profile:
        bar = "#" * int(ic * 400)
        marker = "  <-- ENGLISH SPIKE!" if ic >= 0.058 else ""
        print(f"      t = {period:2d} | IC = {ic:.4f} | {bar}{marker}")

    print(f"\n    Recovered Key ({len(recovered_key)} chars, only {26 * len(recovered_key)} shift tests): {recovered_key}")
    print(f"    Plaintext Preview : {recovered_pt[:72]}...")
    assert recovered_key == secret_key, f"Expected {secret_key}, got {recovered_key}"
    assert recovered_pt == clean_alpha(secret_dispatch), "Plaintext mismatch!"

    # ------------------------------------------------------------------
    # PART 3: Why Vigenère Breaks vs Day 03 Preview (Non-Repeating Key)
    # ------------------------------------------------------------------
    print("\n[3] Blue-Team Check: What Happens When Key Length == Message Length?")
    # Deterministic pseudo-random demo pad (for measurement only; Day 03/04 use secrets!)
    import hashlib
    pad = []
    block = b"demo-seed"
    while len(pad) < len(ct):
        block = hashlib.sha256(block).digest()
        for b in block:
            if b < 234:  # rejection sampling mod 26 (234 = 9 * 26) for zero bias
                pad.append(ALPHABET[b % 26])
    otp_key = "".join(pad[: len(ct)])
    otp_ct = vigenere_encrypt(secret_dispatch, otp_key)
    print(f"    Repeating key (t=8) overall IC : {index_of_coincidence(ct):.4f} (period-8 coset IC = {average_coset_ic(ct, 8):.4f})")
    print(f"    Message-length pad overall IC  : {index_of_coincidence(otp_ct):.4f} (period-8 coset IC = {average_coset_ic(otp_ct, 8):.4f})")
    print("    -> Statistical periodicity vanishes when |K| >= |M| and K is uniform & never reused (Day 03: One-Time Pad).")
    print("\n[PASS] All cryptanalysis assertions succeeded cleanly.")


if __name__ == "__main__":
    main()
