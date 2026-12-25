#!/usr/bin/env python3
"""
Day 25 Companion Lab — Computational Indistinguishability & Cryptographic PRGs
Avi Wigderson, "Mathematics and Computation" (2019), Chapter 7, Section 7.3 (pp. 75–78)

Four self-contained experiments (standard library only):
  1. Goldwasser-Micali Disjoint-Support Bit Encryption (L1 = 1.0 vs. Bounded Observer ~0)
  2. Blum-Micali Discrete-Log PRG (Hard-core bit stream vs. bounded predictors & dlog attack)
  3. Yao's Hybrid Walk & Distinguisher-to-Next-Bit-Predictor Reduction
  4. Goldreich-Goldwasser-Micali (GGM86) Tree Pseudo-Random Function
"""

import hashlib
import math
import random


def jacobi_symbol(a, n):
    """Compute the Jacobi symbol (a / n) for odd positive n in O(log n) time."""
    assert n > 0 and n % 2 == 1
    a %= n
    result = 1
    while a != 0:
        while a % 2 == 0:
            a //= 2
            if n % 8 in (3, 5):
                result = -result
        a, n = n, a
        if a % 4 == 3 and n % 4 == 3:
            result = -result
        a %= n
    return result if n == 1 else 0


def experiment_1_goldwasser_micali(rng):
    print("=" * 72)
    print("EXPERIMENT 1: Goldwasser-Micali Disjoint-Support Encryption (Def. 7.11)")
    print("=" * 72)
    # Blum integer N = p * q with p, q == 3 (mod 4)
    p, q = 103, 107
    N = p * q

    # Find a non-residue z with Jacobi(z, N) = +1 (both Legendre symbols = -1)
    z = next(
        cand
        for cand in range(2, N)
        if math.gcd(cand, N) == 1
        and pow(cand, (p - 1) // 2, p) == p - 1
        and pow(cand, (q - 1) // 2, q) == q - 1
    )

    def encrypt_bit(bit):
        while True:
            r = rng.randrange(2, N)
            if math.gcd(r, N) == 1:
                break
        c = (r * r) % N
        return c if bit == 0 else (c * z) % N

    def trapdoor_decrypt(c):
        # With secret factors (p, q), checking quadratic residuosity takes O(log^3 N)
        is_qr_p = pow(c, (p - 1) // 2, p) == 1
        is_qr_q = pow(c, (q - 1) // 2, q) == 1
        return 0 if (is_qr_p and is_qr_q) else 1

    trials = 4000
    d0_samples = [encrypt_bit(0) for _ in range(trials)]
    d1_samples = [encrypt_bit(1) for _ in range(trials)]

    overlap = set(d0_samples) & set(d1_samples)
    print(f"Modulus N = {p} * {q} = {N}, public non-residue z = {z}")
    print(f"Sampled {trials} ciphertexts from D_0 (bit 0) and {trials} from D_1 (bit 1)")
    print(f"Support overlap |supp(D_0) ∩ supp(D_1)| = {len(overlap)}  =>  exact L1 distance = 1.0000")

    # Bounded observers (no access to p, q)
    tests = {
        "LSB parity (c mod 2 == 1)": lambda c: c % 2,
        "Upper half (c > N/2)": lambda c: 1 if c > N // 2 else 0,
        "Jacobi symbol (c/N) == +1": lambda c: 1 if jacobi_symbol(c, N) == 1 else 0,
        "Bit-count even": lambda c: 1 if bin(c).count("1") % 2 == 0 else 0,
    }
    print(f"\n{'Observer C':<30} | {'C(D_0)':>8} | {'C(D_1)':>8} | {'|Gap|':>8}")
    print("-" * 64)
    for name, fn in tests.items():
        p0 = sum(fn(c) for c in d0_samples) / trials
        p1 = sum(fn(c) for c in d1_samples) / trials
        print(f"{name:<30} | {p0:>8.4f} | {p1:>8.4f} | {abs(p0 - p1):>8.4f}")

    # Trapdoor observer knowing (p, q)
    tp0 = sum(trapdoor_decrypt(c) for c in d0_samples) / trials
    tp1 = sum(trapdoor_decrypt(c) for c in d1_samples) / trials
    print(f"{'TRAPDOOR (knows p, q)':<30} | {tp0:>8.4f} | {tp1:>8.4f} | {abs(tp0 - tp1):>8.4f}")
    print()


def find_primitive_root(p):
    """Find smallest primitive root modulo a small prime p."""
    phi = p - 1
    factors = set()
    m = phi
    d = 2
    while d * d <= m:
        while m % d == 0:
            factors.add(d)
            m //= d
        d += 1
    if m > 1:
        factors.add(m)
    for g in range(2, p):
        if all(pow(g, phi // f, p) != 1 for f in factors):
            return g
    raise ValueError("No primitive root found")


def blum_micali_bits(seed, p, g, length):
    """
    Generate `length` bits via the Blum-Micali discrete-log PRG:
      x_{k+1} = g^{x_k} mod p,  hard-core bit b_k = 1 if x_k <= (p-1)//2 else 0.
    Returning bits in reverse order makes left-to-right next-bit prediction
    equivalent to inverting the one-way permutation x -> g^x mod p.
    """
    x = seed % (p - 1)
    if x == 0:
        x = 1
    states = []
    bits = []
    half = (p - 1) // 2
    for _ in range(length):
        states.append(x)
        bits.append(1 if x <= half else 0)
        x = pow(g, x, p)
    return list(reversed(bits)), states


def experiment_2_blum_micali(rng):
    print("=" * 72)
    print("EXPERIMENT 2: Blum-Micali Discrete-Log PRG (Def. 7.12 & BMY)")
    print("=" * 72)
    p = 2003  # safe prime (2003 = 2*1001 + 1; small enough to compare with brute-force dlog)
    g = find_primitive_root(p)
    out_len = 64
    trials = 400

    # Test naive bounded predictors on the 64-bit output stream
    correct_const = 0
    correct_prev = 0
    correct_xor2 = 0
    total_preds = 0

    for _ in range(trials):
        seed = rng.randrange(1, p)
        bits, _ = blum_micali_bits(seed, p, g, out_len)
        for i in range(2, out_len):
            actual = bits[i]
            correct_const += int(1 == actual)
            correct_prev += int(bits[i - 1] == actual)
            correct_xor2 += int((bits[i - 1] ^ bits[i - 2]) == actual)
            total_preds += 1

    print(f"Prime p = {p}, primitive root g = {g}, stream length n = {out_len}")
    print(f"Bounded Predictor 1 (always guess 1):         {correct_const / total_preds:.4f} (ideal 0.5000)")
    print(f"Bounded Predictor 2 (repeat previous bit):    {correct_prev / total_preds:.4f} (ideal 0.5000)")
    print(f"Bounded Predictor 3 (XOR of last two bits):   {correct_xor2 / total_preds:.4f} (ideal 0.5000)")

    # Unbounded discrete-log attacker: given final state y = x_k, invert g^{x_{k-1}} = y mod p
    sample_seed = 777
    bits, states = blum_micali_bits(sample_seed, p, g, 12)
    last_state = states[-1]
    # Brute-force discrete log takes O(p) = 2^{log2 p} steps (exponential in bit-length!)
    recovered_prev = None
    steps = 0
    for cand in range(1, p):
        steps += 1
        if pow(g, cand, p) == last_state:
            recovered_prev = cand
            break
    predicted_bit = 1 if recovered_prev <= (p - 1) // 2 else 0
    actual_next_bit = bits[1]  # reversed order: bits[0] came from states[-1], bits[1] from states[-2]
    print(
        f"\nUnbounded dlog attacker inverted y={last_state} -> x={recovered_prev} in {steps} steps: "
        f"predicted bit={predicted_bit}, actual={actual_next_bit} (100% break at exponential cost!)"
    )
    print()


def experiment_3_yao_hybrid(rng):
    print("=" * 72)
    print("EXPERIMENT 3: Yao's Hybrid Argument (Distinguisher -> Next-Bit Predictor)")
    print("=" * 72)
    # Build a subtly flawed 8-bit generator G_weak where bit 5 equals (bit 1 XOR bit 3) 85% of the time.
    n = 8

    def sample_weak_prg():
        b = [rng.randint(0, 1) for _ in range(n)]
        if rng.random() < 0.85:
            b[4] = b[0] ^ b[2]  # 0-indexed position 4 (the 5th bit) has hidden correlation
        return b

    def sample_uniform():
        return [rng.randint(0, 1) for _ in range(n)]

    # Global distinguisher C that notices the parity correlation b[0] ^ b[2] ^ b[4] == 0
    def distinguisher_C(bits):
        return 1 if (bits[0] ^ bits[2] ^ bits[4]) == 0 else 0

    trials = 6000
    hybrid_probs = []
    # Hybrid H_i: first i bits from PRG, remaining n-i bits from Uniform U_n
    for i in range(n + 1):
        hits = 0
        for _ in range(trials):
            d = sample_weak_prg()
            u = sample_uniform()
            h = d[:i] + u[i:]
            hits += distinguisher_C(h)
        hybrid_probs.append(hits / trials)

    eps_total = abs(hybrid_probs[n] - hybrid_probs[0])
    print(f"Total distinguisher gap |C(D_8) - C(U_8)| = {eps_total:.4f} (Yao guarantees >= {eps_total / n:.4f} at some step)")
    print(f"{'Hybrid H_i':<12} | {'Pr[C(H_i)=1]':>13} | {'Step Jump |Δ_i|':>16}")
    print("-" * 48)
    best_i, best_jump = 1, -1.0
    for i in range(n + 1):
        jump = abs(hybrid_probs[i] - hybrid_probs[i - 1]) if i > 0 else 0.0
        marker = ""
        if i > 0 and jump > best_jump:
            best_jump = jump
            best_i = i
        print(f"H_{i:<10} | {hybrid_probs[i]:>13.4f} | {('—' if i == 0 else f'{jump:.4f}'):>16}{marker}")

    # Convert C into Yao's next-bit predictor at the discovered cliff i* = best_i (1-indexed)
    sign = 1 if hybrid_probs[best_i] > hybrid_probs[best_i - 1] else -1
    correct = 0
    for _ in range(trials):
        d = sample_weak_prg()
        prefix = d[: best_i - 1]
        r_guess = rng.randint(0, 1)
        tail = [rng.randint(0, 1) for _ in range(n - best_i)]
        out = distinguisher_C(prefix + [r_guess] + tail)
        # Yao's rule: if C votes "PRG-like" (matching sign), output r_guess, else flip it
        if (sign == 1 and out == 1) or (sign == -1 and out == 0):
            pred = r_guess
        else:
            pred = 1 - r_guess
        if pred == d[best_i - 1]:
            correct += 1

    print(
        f"\nIsolated steepest jump at bit i* = {best_i} (Δ = {best_jump:.4f})."
        f"\nYao's constructed next-bit predictor accuracy at bit {best_i}: "
        f"{correct / trials:.4f} (exact theory 0.5 + Δ = {0.5 + best_jump:.4f} > 0.5000!)"
    )
    print()


def length_doubling_prg(seed_bytes):
    """Toy cryptographic length-doubling PRG G: {0,1}^128 -> {0,1}^256 via SHA-256."""
    digest = hashlib.sha256(seed_bytes).digest()
    return digest[:16], digest[16:]  # G_0(s), G_1(s)


def ggm_prf(master_key, x_bits):
    """Goldreich-Goldwasser-Micali [GGM86] tree PRF evaluating F_k(x) in |x| PRG steps."""
    node = master_key
    for bit in x_bits:
        left, right = length_doubling_prg(node)
        node = left if bit == 0 else right
    return node[0] & 1  # single output bit


def experiment_4_ggm_prf(rng):
    print("=" * 72)
    print("EXPERIMENT 4: GGM86 Pseudo-Random Function Tree (Easy to Compute, Hard to Learn)")
    print("=" * 72)
    master_key = bytes(rng.randrange(256) for _ in range(16))
    depth = 16  # 2^16 = 65,536-entry virtual truth table from one 128-bit key!

    # Show 4 adaptive queries differing by just 1 bit
    base_x = [0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0, 1, 0, 1, 0]
    print(f"Master key: {master_key.hex()} | Input domain size: 2^{depth} = {2**depth:,}")
    for flip in [None, 15, 14, 0]:
        x = list(base_x)
        label = "base x        "
        if flip is not None:
            x[flip] ^= 1
            label = f"flip bit {flip:<2d}   "
        val = ggm_prf(master_key, x)
        print(f"  {label} x={''.join(map(str, x))} -> F_k(x) = {val}")

    # Evaluate on 2,000 distinct inputs and check balance + 1-bit flip independence
    ones = 0
    same_on_flip = 0
    n_tests = 2000
    for _ in range(n_tests):
        x = [rng.randint(0, 1) for _ in range(depth)]
        y1 = ggm_prf(master_key, x)
        ones += y1
        x_flip = list(x)
        x_flip[-1] ^= 1
        y2 = ggm_prf(master_key, x_flip)
        same_on_flip += int(y1 == y2)

    print(f"\nOver {n_tests} random inputs:")
    print(f"  Pr[F_k(x) = 1]                    = {ones / n_tests:.4f} (uniform ideal: 0.5000)")
    print(f"  Pr[F_k(x) = F_k(x ⊕ e_last)]     = {same_on_flip / n_tests:.4f} (no local smoothness!)")
    print("  Takeaway: Polynomial-time computable in 16 steps, yet unlearnable by adaptive queries.")
    print()


def main():
    rng = random.Random(20260725)
    experiment_1_goldwasser_micali(rng)
    experiment_2_blum_micali(rng)
    experiment_3_yao_hybrid(rng)
    experiment_4_ggm_prf(rng)


if __name__ == "__main__":
    main()
