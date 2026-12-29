#!/usr/bin/env python3
"""
Cryptography - All-in-one | Day 19 Hacker Lab
Sieging the Fortress: Pollard p-1, Pollard Rho, Quadratic Sieve,
Baby-Step Giant-Step (BSGS), Pohlig-Hellman, Index Calculus & GNFS Sizing.

Pure Python 3 standard-library-only implementation (no third-party packages).
Synthesizes Katz & Lindell 3E Ch.10, Serious Cryptography Ch.9, and
Practical Cryptography §12.7.
"""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Tuple


# =============================================================================
# SHARED NUMBER-THEORY UTILITIES
# =============================================================================

def small_primes(limit: int) -> List[int]:
    """Simple Sieve of Eratosthenes up to limit (inclusive)."""
    sieve = [True] * (limit + 1)
    sieve[0] = sieve[1] = False
    for p in range(2, math.isqrt(limit) + 1):
        if sieve[p]:
            sieve[p * p : limit + 1 : p] = [False] * len(range(p * p, limit + 1, p))
    return [i for i, is_p in enumerate(sieve) if is_p]


def factor_over_base(n: int, base: List[int]) -> Optional[List[int]]:
    """If n is B-smooth over `base`, return exponent vector; else None."""
    if n <= 0:
        return None
    exps = [0] * len(base)
    rem = n
    for i, p in enumerate(base):
        while rem % p == 0:
            rem //= p
            exps[i] += 1
        if rem == 1:
            break
    return exps if rem == 1 else None


def crt_pair(a1: int, m1: int, a2: int, m2: int) -> Tuple[int, int]:
    """Combine x ≡ a1 (mod m1) and x ≡ a2 (mod m2) for coprime m1, m2."""
    inv = pow(m1, -1, m2)
    k = ((a2 - a1) * inv) % m2
    return (a1 + m1 * k) % (m1 * m2), m1 * m2


def crt_list(residues: List[Tuple[int, int]]) -> Tuple[int, int]:
    """Combine a list of (remainder, modulus) pairs with pairwise coprime moduli."""
    x, mod = 0, 1
    for r, m in residues:
        x, mod = crt_pair(x, mod, r, m)
    return x, mod


# =============================================================================
# 1. FACTORING ATTACKS (KL §10.1)
# =============================================================================

def pollard_p_minus_1(n: int, bound: int = 2000) -> Optional[int]:
    """
    Pollard's p-1 factoring (KL Algorithm 10.1).
    Succeeds rapidly whenever p-1 is B-smooth and q-1 is not.
    """
    a = 2
    for p in small_primes(bound):
        # Raise a to p^e where p^e <= bound
        pe = p
        while pe * p <= bound:
            pe *= p
        a = pow(a, pe, n)
        g = math.gcd(a - 1, n)
        if 1 < g < n:
            return g
        if g == n:
            return None
    return None


def pollard_rho_factor(n: int, max_steps: int = 200_000) -> Optional[int]:
    """
    Pollard's Rho factoring with Floyd's cycle finder (KL Algorithm 10.2).
    Expected time O(N^{1/4}), space O(1).
    """
    if n % 2 == 0:
        return 2
    for c in range(1, 20):
        f = lambda v, c=c: (v * v + c) % n
        x, y, d = 2, 2, 1
        for _ in range(max_steps):
            x = f(x)
            y = f(f(y))
            d = math.gcd(abs(x - y), n)
            if d == n:
                break
            if d > 1:
                return d
    return None


def gf2_nullspace(rows_bits: List[int], num_cols: int) -> List[List[int]]:
    """
    Find linear dependencies over GF(2): subsets of row indices whose XOR is 0.
    Each row is represented as a bitmask over `num_cols` prime factors.
    """
    pivots: Dict[int, Tuple[int, int]] = {}  # col -> (basis_vec, row_combo_mask)
    dependencies: List[List[int]] = []

    for idx, vec in enumerate(rows_bits):
        combo = 1 << idx
        cur = vec
        while cur:
            msb = cur.bit_length() - 1
            if msb in pivots:
                pvec, pcombo = pivots[msb]
                cur ^= pvec
                combo ^= pcombo
            else:
                pivots[msb] = (cur, combo)
                break
        if cur == 0:
            chosen = [i for i in range(idx + 1) if (combo >> i) & 1]
            dependencies.append(chosen)
    return dependencies


def mini_quadratic_sieve(n: int, bound: int = 60, extra_rels: int = 8) -> Optional[Tuple[int, int, int, int]]:
    """
    Educational Quadratic Sieve (KL §10.1.3):
      Step 1: Collect B-smooth relations q_i = x_i^2 - N (for x_i > sqrt(N)).
      Step 2: Solve GF(2) exponent matrix to construct X^2 ≡ Y^2 (mod N).
      Step 3: Return (p, q, X, Y) when gcd(X - Y, N) is nontrivial.
    """
    base = [p for p in small_primes(bound) if p == 2 or pow(n % p, (p - 1) // 2, p) == 1]
    target_rels = len(base) + extra_rels

    rels: List[Tuple[int, List[int]]] = []
    x = math.isqrt(n) + 1
    while len(rels) < target_rels and x < math.isqrt(n) + 200_000:
        q_val = x * x - n
        exps = factor_over_base(q_val, base)
        if exps is not None:
            rels.append((x, exps))
        x += 1

    rows_bits = []
    for _, exps in rels:
        mask = 0
        for j, e in enumerate(exps):
            if e & 1:
                mask |= 1 << j
        rows_bits.append(mask)

    for subset in gf2_nullspace(rows_bits, len(base)):
        lhs = 1
        sum_exps = [0] * len(base)
        for r_idx in subset:
            xi, exps = rels[r_idx]
            lhs = (lhs * xi) % n
            for j, e in enumerate(exps):
                sum_exps[j] += e
        rhs = 1
        for p, e in zip(base, sum_exps):
            rhs = (rhs * pow(p, e // 2, n)) % n
        if lhs != rhs and lhs != (n - rhs) % n:
            g = math.gcd(abs(lhs - rhs), n)
            if 1 < g < n:
                return g, n // g, lhs, rhs
    return None


# =============================================================================
# 2. GENERIC & NON-GENERIC DISCRETE LOG ATTACKS (KL §10.2–10.3)
# =============================================================================

def bsgs_dlp(g: int, h: int, p: int, order: int) -> Optional[int]:
    """
    Shanks' Baby-Step / Giant-Step (KL Algorithm 10.6).
    Time O(sqrt(order)), Space O(sqrt(order)).
    """
    t = math.isqrt(order) + 1
    # Giant steps: g^(k*t) mod p
    gt = pow(g, t, p)
    giant_table: Dict[int, int] = {}
    cur = 1
    for k in range(t + 1):
        if cur not in giant_table:
            giant_table[cur] = k
        cur = (cur * gt) % p

    # Baby steps: h * g^i mod p
    cur_h = h % p
    for i in range(t + 1):
        if cur_h in giant_table:
            k = giant_table[cur_h]
            x = (k * t - i) % order
            if pow(g, x, p) == h % p:
                return x
        cur_h = (cur_h * g) % p
    return None


def pollard_rho_dlp(g: int, h: int, p: int, order: int) -> Optional[int]:
    """
    Pollard's Rho for DLP (KL §10.2.3) in a prime-order subgroup of Z_p*.
    Expected time O(sqrt(order)), Memory O(1) via Floyd's cycle detection.
    """
    def step(val: int, a: int, b: int) -> Tuple[int, int, int]:
        branch = val % 3
        if branch == 0:
            return (val * g) % p, (a + 1) % order, b
        if branch == 1:
            return (val * val) % p, (2 * a) % order, (2 * b) % order
        return (val * h) % p, a, (b + 1) % order

    # Try starting seeds in case of unlucky degenerate collision (b1 == b2)
    for seed_a in range(1, 10):
        x1, a1, b1 = pow(g, seed_a, p), seed_a % order, 0
        x2, a2, b2 = x1, a1, b1
        for _ in range(10 * math.isqrt(order) + 100):
            x1, a1, b1 = step(x1, a1, b1)
            x2, a2, b2 = step(*step(x2, a2, b2))
            if x1 == x2:
                db = (b2 - b1) % order
                if db == 0:
                    break
                da = (a1 - a2) % order
                x = (da * pow(db, -1, order)) % order
                if pow(g, x, p) == h % p:
                    return x
                break
    return None


def pohlig_hellman_prime_power(g: int, h: int, p: int, order: int, prime: int, exp: int) -> int:
    """Solve DLP modulo prime^exp inside a cyclic group of order `order`."""
    pe = prime ** exp
    g_sub = pow(g, order // prime, p)  # element of exact order `prime`
    g_inv = pow(g, -1, p)
    x_k = 0
    for k in range(exp):
        # Project remaining unknown digit d_k in {0, ..., prime-1}
        shifted = (h * pow(g_inv, x_k, p)) % p
        hk = pow(shifted, order // (prime ** (k + 1)), p)
        dk = bsgs_dlp(g_sub, hk, p, prime)
        if dk is None:
            raise ValueError("Subgroup DLP failed")
        x_k += dk * (prime ** k)
    return x_k % pe


def pohlig_hellman_dlp(g: int, h: int, p: int, order_factors: List[Tuple[int, int]]) -> int:
    """
    Pohlig-Hellman DLP algorithm (KL §10.2.1).
    Decomposes DLP of order prod(p_i^e_i) into O(sum e_i * sqrt(p_i)) work + CRT.
    """
    order = 1
    for prime, exp in order_factors:
        order *= prime ** exp
    congruences = []
    for prime, exp in order_factors:
        r = pohlig_hellman_prime_power(g, h, p, order, prime, exp)
        congruences.append((r, prime ** exp))
    x, _ = crt_list(congruences)
    assert pow(g, x, p) == h % p
    return x


def gauss_mod_prime(A: List[List[int]], b: List[int], mod: int) -> Optional[List[int]]:
    """Solve A*v ≡ b (mod prime `mod`) via Gaussian elimination."""
    m = len(A)
    n = len(A[0])
    M = [row[:] + [rhs % mod] for row, rhs in zip(A, b)]
    piv_row = 0
    piv_cols = []
    for col in range(n):
        pivot = None
        for r in range(piv_row, m):
            if M[r][col] % mod != 0:
                pivot = r
                break
        if pivot is None:
            continue
        M[piv_row], M[pivot] = M[pivot], M[piv_row]
        inv = pow(M[piv_row][col], -1, mod)
        M[piv_row] = [(v * inv) % mod for v in M[piv_row]]
        for r in range(m):
            if r != piv_row and M[r][col] != 0:
                factor = M[r][col]
                M[r] = [(M[r][c] - factor * M[piv_row][c]) % mod for c in range(n + 1)]
        piv_cols.append(col)
        piv_row += 1
        if piv_row == n:
            break
    if len(piv_cols) < n:
        return None
    return [M[i][n] for i in range(n)]


def index_calculus_safe_prime(p: int, g: int, targets: List[int], bound: int = 25) -> Tuple[Dict[int, int], List[int]]:
    """
    Two-phase Index Calculus (KL §10.3) for a safe prime p = 2q + 1.
      Phase 1 (Precomputation — depends ONLY on p, g):
        Find B-smooth powers g^x mod p, solve for log_g(p_i) mod q and lift mod 2 via Legendre!
      Phase 2 (Online — amortized per target h):
        Find single x where g^x * h mod p is B-smooth -> recover log_g(h) instantly!
    """
    q = (p - 1) // 2
    base = small_primes(bound)
    k = len(base)

    # Phase 1: Collect k + 12 smooth relations using pseudo-random stride (depends ONLY on p, g)
    rows: List[List[int]] = []
    rhs: List[int] = []
    x = 19
    tries = 0
    while len(rows) < k + 12 and tries < p:
        val = pow(g, x, p)
        exps = factor_over_base(val, base)
        if exps is not None:
            rows.append([e % q for e in exps])
            rhs.append(x % q)
        x = (x + 17) % (p - 1)
        if x == 0:
            x = 1
        tries += 1

    logs_mod_q = gauss_mod_prime(rows, rhs, q)
    if logs_mod_q is None:
        raise RuntimeError("Need more relations or larger bound for full rank.")

    # Lift log_g(p_i) from mod q to mod (p-1)=2q using Legendre parity (p_i^q mod p)
    fb_logs: Dict[int, int] = {}
    for pi, lq in zip(base, logs_mod_q):
        parity = 0 if pow(pi, q, p) == 1 else 1
        full_log = lq if (lq % 2 == parity) else lq + q
        assert pow(g, full_log, p) == pi
        fb_logs[pi] = full_log

    # Phase 2: Solve arbitrary targets h using the cached factor-base table!
    recovered: List[int] = []
    for h in targets:
        s = 1
        while True:
            val = (pow(g, s, p) * h) % p
            exps = factor_over_base(val, base)
            if exps is not None:
                log_h = (sum(e * fb_logs[pi] for e, pi in zip(exps, base)) - s) % (p - 1)
                assert pow(g, log_h, p) == h % p
                recovered.append(log_h)
                break
            s += 1
    return fb_logs, recovered


# =============================================================================
# 3. BLUE-TEAM PARAMETER AUDITOR & GNFS WORK ESTIMATOR (PC §12.7 / SC Ch.9)
# =============================================================================

def gnfs_log2_work(bits: int) -> float:
    """
    Heuristic GNFS complexity L_N[1/3, (64/9)^(1/3)] expressed in log2 operations,
    calibrated to NIST / Aumasson / Lenstra-Verheul scaling.
    """
    ln_n = bits * math.log(2.0)
    c = (64.0 / 9.0) ** (1.0 / 3.0)  # ≈ 1.923
    # Calibration constant aligns RSA-768 (~2^67), RSA-1024 (~2^80), RSA-2048 (~2^112), RSA-3072 (~2^128)
    raw_bits = (c * (ln_n ** (1.0 / 3.0)) * (math.log(ln_n) ** (2.0 / 3.0))) / math.log(2.0)
    return raw_bits - 8.0


def main() -> None:
    print("=" * 74)
    print("DAY 19 HACKER LAB | SIEGING FACTORING & DISCRETE LOG FORTRESSES")
    print("=" * 74)

    # 1. Pollard's p-1 on a 79-bit modulus with 19-smooth (p-1)
    # p_weak - 1 = 2^4 * 3^7 * 5^2 * 7 * 11 * 13 * 17 * 19 (verified 39-bit prime)
    p_weak = 2**4 * 3**7 * 5**2 * 7 * 11 * 13 * 17 * 19 + 1  # = 282842960401
    q_strong = 1000000000039  # verified 40-bit prime with large factor in q-1
    n_weak = p_weak * q_strong
    t0 = time.perf_counter()
    f_p1 = pollard_p_minus_1(n_weak, bound=2500)
    dt = (time.perf_counter() - t0) * 1000
    assert f_p1 == p_weak
    print(f"\n[1] Pollard p-1 (Smooth p-1 Trap): factored {n_weak.bit_length()}-bit N in {dt:.2f} ms")
    print(f"    N = {n_weak} -> p = {f_p1} (B=2500 crushed 19-smooth p-1!)")

    # 2. Pollard's Rho on a general-purpose 50-bit semiprime
    p_gen, q_gen = 33554467, 33554473  # two 26-bit primes -> 51-bit N
    n_gen = p_gen * q_gen
    t0 = time.perf_counter()
    f_rho = pollard_rho_factor(n_gen)
    dt = (time.perf_counter() - t0) * 1000
    assert f_rho in (p_gen, q_gen)
    print(f"\n[2] Pollard Rho (O(N^1/4), O(1) RAM): factored {n_gen.bit_length()}-bit N in {dt:.2f} ms")
    print(f"    N = {n_gen} -> {f_rho} * {n_gen // f_rho}")

    # 3. Mini Quadratic Sieve on KL Example 10.3 (N = 377753) + 32-bit N
    qs_res = mini_quadratic_sieve(377753, bound=40)
    assert qs_res is not None
    p_qs, q_qs, X, Y = qs_res
    assert p_qs * q_qs == 377753 and (X * X - Y * Y) % 377753 == 0
    print(f"\n[3] Quadratic Sieve + GF(2) Linear Algebra (KL Example 10.3):")
    print(f"    N = 377753 -> {X}^2 ≡ {Y}^2 (mod N) -> gcd(X-Y, N) = {p_qs} ({p_qs} * {q_qs})")

    # 4. BSGS & Pollard Rho for DLP in prime-order subgroup
    # KL Example 10.7: Z_29*, g=2, h=17 -> x=21
    assert bsgs_dlp(2, 17, 29, 28) == 21
    # Larger safe prime p = 2*q + 1 (verified 24-bit prime order q)
    q_dlp = 8388449
    p_dlp = 2 * q_dlp + 1  # = 16776899 (verified safe prime)
    g_dlp = pow(2, 2, p_dlp)  # generator of prime-order subgroup G_q
    secret_x = 5_123_457
    h_dlp = pow(g_dlp, secret_x, p_dlp)

    t0 = time.perf_counter()
    x_bsgs = bsgs_dlp(g_dlp, h_dlp, p_dlp, q_dlp)
    dt_bsgs = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    x_rho = pollard_rho_dlp(g_dlp, h_dlp, p_dlp, q_dlp)
    dt_rho = (time.perf_counter() - t0) * 1000
    assert x_bsgs == secret_x and x_rho == secret_x
    print(f"\n[4] Generic Square-Root DLP Siege (p={p_dlp}, prime order q={q_dlp}):")
    print(f"    BSGS O(sqrt(q)) RAM+Time : recovered x = {x_bsgs} in {dt_bsgs:.2f} ms")
    print(f"    Pollard Rho O(1) RAM     : recovered x = {x_rho} in {dt_rho:.2f} ms")

    # 5. Pohlig-Hellman on KL Ex. 10.5 + 39-bit smooth-order prime
    assert pohlig_hellman_dlp(3, 26, 31, [(2, 1), (3, 1), (5, 1)]) == 5
    ph_factors = [(2, 4), (3, 7), (5, 2), (7, 1), (11, 1), (13, 1), (17, 1), (19, 1)]
    p_ph = p_weak  # = 282842960401 (verified 39-bit prime)
    g_ph = 23      # verified primitive root mod p_ph
    secret_ph = 198_765_432_101
    h_ph = pow(g_ph, secret_ph, p_ph)
    t0 = time.perf_counter()
    rec_ph = pohlig_hellman_dlp(g_ph, h_ph, p_ph, ph_factors)
    dt_ph = (time.perf_counter() - t0) * 1000
    assert rec_ph == secret_ph
    print(f"\n[5] Pohlig-Hellman Smooth-Order Collapse (p={p_ph}, {p_ph.bit_length()}-bit):")
    print(f"    Brute force: ~2^{p_ph.bit_length()} ops | Pohlig-Hellman + CRT: {dt_ph:.2f} ms -> x = {rec_ph}")

    # 6. Index Calculus Two-Phase Attack (Logjam Precomputation Demo)
    p_ic = 10007  # safe prime: (10007-1)/2 = 5003 (prime)
    g_ic = 5      # primitive root mod 10007
    secrets_ic = [1337, 4242, 9001]
    targets_ic = [pow(g_ic, s, p_ic) for s in secrets_ic]
    t0 = time.perf_counter()
    fb_logs, recovered_ic = index_calculus_safe_prime(p_ic, g_ic, targets_ic, bound=31)
    dt_ic = (time.perf_counter() - t0) * 1000
    assert recovered_ic == secrets_ic
    print(f"\n[6] Index Calculus Precomputation Siege (safe prime p={p_ic}, factor base <= 31):")
    print(f"    Factor-base logs cached once ({len(fb_logs)} primes) -> solved 3 targets {recovered_ic} in {dt_ic:.2f} ms")

    # 7. Blue-Team Parameter Sizing Table (GNFS vs ECC)
    print("\n[7] Blue-Team Parameter Sizing Audit (GNFS L_N[1/3] vs Generic ECC O(sqrt(q))):")
    print(f"    {'RSA / DH Modulus':<18} {'Est. Classical Work':<22} {'Equivalent ECC':<16} {'Verdict'}")
    print("    " + "-" * 68)
    for bits, ecc, verdict in [
        (512,  "~112-bit", "BROKEN (Logjam: ~1 week precomp)"),
        (768,  "~136-bit", "BROKEN (Academic GNFS 2009)"),
        (1024, "~160-bit", "INSECURE (Legacy; within nation-state reach)"),
        (2048, "~224-bit", "MINIMUM (~112-bit NIST security)"),
        (3072, "~256-bit", "RECOMMENDED (~128-bit NIST security)"),
        (4096, "~288-bit", "HIGH MARGIN (Long-term conservative)"),
        (6800, "~320-bit", "PC §12.7 Conservative 2^128 target"),
    ]:
        work = gnfs_log2_work(bits)
        print(f"    {f'{bits}-bit':<18} {f'~2^{work:.0f} ops':<22} {ecc:<16} {verdict}")

    print("\nALL DAY 19 CRYPTOGRAPHIC ATTACK & AUDIT ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
