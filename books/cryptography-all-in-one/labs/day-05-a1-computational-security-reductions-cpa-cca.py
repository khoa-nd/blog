#!/usr/bin/env python3
"""
Day 05 Hacker Lab: Computational Security, Game Reductions & Attack Hierarchies
Series: Cryptography - All-in-one (Arc I · Common Foundations)
Sources: KL §1.4, §3.1-3.4 · SC Ch.3 · PC §3.6-3.9

Pure Python 3 standard library only (no third-party packages).
Demonstrates:
  1. Red Team: IND-CPA distinguishing attack on deterministic vs. randomized ciphers (KL Thm 3.20).
  2. Red Team: IND-CCA bit-flipping oracle attack breaking a CPA-secure randomized cipher.
  3. Blue Team: Formal reduction wrapper D(w) turning an EAV cipher breaker into a PRG distinguisher (KL Thm 3.16).
  4. Red/Blue: Multi-target key search speedup (2^n / M) & Meet-in-the-Middle (PQ ≈ N) on 16-bit toy keys.
  5. Blue Team: Upgrading IND-CPA -> IND-CCA with Encrypt-then-MAC (HMAC-SHA256).
"""

import hashlib
import hmac
import secrets
from typing import Callable, Optional, Tuple


# ---------------------------------------------------------------------------
# Helpers: Keyed PRF built from HMAC-SHA256 (stdlib)
# ---------------------------------------------------------------------------
def prf(key: bytes, data: bytes, out_len: int = 16) -> bytes:
    """Pseudo-random function F_k(data) truncated to out_len bytes."""
    return hmac.new(key, data, hashlib.sha256).digest()[:out_len]


def xor_bytes(a: bytes, b: bytes) -> bytes:
    assert len(a) == len(b)
    return bytes(x ^ y for x, y in zip(a, b))


# ---------------------------------------------------------------------------
# Cipher 1: Deterministic (Stateless, No IV) -> Fails IND-CPA (KL Thm 3.20)
# ---------------------------------------------------------------------------
class DeterministicCipher:
    def __init__(self, key: bytes):
        self.key = key

    def enc(self, msg: bytes) -> bytes:
        # Deterministic block-wise mask (toy ECB-like deterministic mapping)
        return prf(self.key, msg, len(msg))


# ---------------------------------------------------------------------------
# Cipher 2: Randomized PRF-CTR (IND-CPA Secure, NOT IND-CCA Secure)
# ---------------------------------------------------------------------------
class RandomizedCPACipher:
    def __init__(self, key: bytes):
        self.key = key

    def enc(self, msg: bytes) -> Tuple[bytes, bytes]:
        r = secrets.token_bytes(16)
        pad = prf(self.key, r, len(msg))
        return (r, xor_bytes(pad, msg))

    def dec(self, ct: Tuple[bytes, bytes]) -> bytes:
        r, payload = ct
        pad = prf(self.key, r, len(payload))
        return xor_bytes(pad, payload)


# ---------------------------------------------------------------------------
# Cipher 3: Encrypt-then-MAC (IND-CCA Secure)
# ---------------------------------------------------------------------------
class EncryptThenMACCipher:
    def __init__(self, k_enc: bytes, k_mac: bytes):
        self.k_enc = k_enc
        self.k_mac = k_mac

    def enc(self, msg: bytes) -> Tuple[bytes, bytes, bytes]:
        r = secrets.token_bytes(16)
        payload = xor_bytes(prf(self.k_enc, r, len(msg)), msg)
        tag = hmac.new(self.k_mac, r + payload, hashlib.sha256).digest()
        return (r, payload, tag)

    def dec(self, ct: Tuple[bytes, bytes, bytes]) -> Optional[bytes]:
        r, payload, tag = ct
        expected = hmac.new(self.k_mac, r + payload, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return None  # Reject tampered ciphertext (⊥)
        return xor_bytes(prf(self.k_enc, r, len(payload)), payload)


# ---------------------------------------------------------------------------
# Part 1: IND-CPA Game Experiment (PrivK^{cpa})
# ---------------------------------------------------------------------------
def run_ind_cpa_experiment(cipher_factory: Callable[[], object], trials: int = 200) -> float:
    wins = 0
    m0 = b"ATTACK_AT_DAWN!!"
    m1 = b"RETREAT_TO_BASE!"

    for _ in range(trials):
        cipher = cipher_factory()
        # Adversary queries encryption oracle on m0 BEFORE challenge
        oracle_c0 = cipher.enc(m0)

        # Challenger flips secret coin b and encrypts m_b
        b = secrets.randbits(1)
        c_star = cipher.enc(m0 if b == 0 else m1)

        # Adversary strategy: if c_star matches oracle_c0, guess 0; else guess 1
        if c_star == oracle_c0:
            b_guess = 0
        else:
            b_guess = 1 if isinstance(cipher, DeterministicCipher) else secrets.randbits(1)

        if b_guess == b:
            wins += 1

    return wins / trials


# ---------------------------------------------------------------------------
# Part 2 & 5: IND-CCA Game Experiment (PrivK^{cca}) with Malleability Attack
# ---------------------------------------------------------------------------
def run_ind_cca_experiment(use_etm: bool, trials: int = 200) -> Tuple[float, int]:
    wins = 0
    oracle_rejects = 0
    m0 = b"PAY_ALICE_$00100"
    m1 = b"PAY_MALLORY_$999"

    for _ in range(trials):
        if use_etm:
            cipher = EncryptThenMACCipher(secrets.token_bytes(16), secrets.token_bytes(16))
        else:
            cipher = RandomizedCPACipher(secrets.token_bytes(16))

        b = secrets.randbits(1)
        c_star = cipher.enc(m0 if b == 0 else m1)

        # IND-CCA Adversary crafts c_prime != c_star by flipping 1 bit in payload
        delta = bytes([0x01]) + bytes(len(m0) - 1)
        if use_etm:
            r, payload, tag = c_star
            c_prime = (r, xor_bytes(payload, delta), tag)
        else:
            r, payload = c_star
            c_prime = (r, xor_bytes(payload, delta))

        assert c_prime != c_star, "CCA rule: cannot query decryption oracle on c_star itself!"

        # Query Decryption Oracle O_Dec(c_prime)
        dec_prime = cipher.dec(c_prime)
        if dec_prime is None:
            oracle_rejects += 1
            b_guess = secrets.randbits(1)  # Forced to guess blindly
        else:
            # Undo bit flip to recover exact challenge plaintext m_b!
            recovered = xor_bytes(dec_prime, delta)
            b_guess = 0 if recovered == m0 else 1

        if b_guess == b:
            wins += 1

    return wins / trials, oracle_rejects


# ---------------------------------------------------------------------------
# Part 3: Formal Reduction Wrapper D(w) for KL Theorem 3.16 (PRG => EAV)
# ---------------------------------------------------------------------------
def weak_prg(seed: bytes, length: int = 16) -> bytes:
    """
    Flawed PRG whose first byte always has an even parity (LSB = 0) with prob 0.85,
    simulating a broken generator whose output is distinguishable from uniform.
    """
    raw = bytearray(hashlib.sha256(seed).digest()[:length])
    if raw[1] % 20 < 14:  # Biases raw[0] LSB toward 0 (total P(LSB=0) = 0.85)
        raw[0] &= 0xFE
    return bytes(raw)


def eav_adversary_A(ciphertext: bytes, m0: bytes, m1: bytes) -> int:
    """
    Adversary A attacking c = G(k) XOR m_b:
    Knows m0[0] has LSB=0 and m1[0] has LSB=1. Because G_weak(k)[0] is biased
    toward LSB=0, c[0] LSB matches b with probability 0.85!
    """
    return ciphertext[0] & 1


def reduction_distinguisher_D(w: bytes) -> int:
    """
    KL Theorem 3.16 Reduction D(w):
    Uses ANY EAV adversary A as a black-box subroutine to distinguish w ~ G(k)
    from w ~ U_l without knowing how A works internally.
    """
    m0 = bytes([0x00]) * len(w)  # LSB of byte 0 is 0
    m1 = bytes([0x01]) + bytes([0x00]) * (len(w) - 1)  # LSB of byte 0 is 1
    b = secrets.randbits(1)
    c = xor_bytes(w, m0 if b == 0 else m1)
    b_prime = eav_adversary_A(c, m0, m1)
    return 1 if b_prime == b else 0


def run_reduction_verification(trials: int = 4000) -> Tuple[float, float, float]:
    d_on_prg = 0
    d_on_uniform = 0
    for _ in range(trials):
        w_prg = weak_prg(secrets.token_bytes(16), 16)
        w_uni = secrets.token_bytes(16)
        d_on_prg += reduction_distinguisher_D(w_prg)
        d_on_uniform += reduction_distinguisher_D(w_uni)
    p_prg = d_on_prg / trials
    p_uni = d_on_uniform / trials
    return p_prg, p_uni, abs(p_prg - p_uni)


# ---------------------------------------------------------------------------
# Part 4: Multi-Target Speedup (2^n / M) & Meet-in-the-Middle (PQ ≈ N)
# ---------------------------------------------------------------------------
def toy_mac_16bit(key_int: int, msg: bytes) -> int:
    """16-bit toy key MAC: maps 16-bit key (0..65535) + msg -> 32-bit tag."""
    h = hashlib.sha256(key_int.to_bytes(2, "big") + msg).digest()
    return int.from_bytes(h[:4], "big")


def demo_multi_target_and_mitm() -> Tuple[int, int, int]:
    """
    Toy 16-bit keyspace (N = 65,536).
    1) Multi-target: M = 64 victims encrypt known header 'READY?'. Expected queries ~ N/M = 1024.
    2) Meet-in-the-Middle (PC §3.6.7): Precompute P = 256 random keys, observe Q ~ 256 targets -> PQ = N.
    """
    msg = b"ARE_YOU_READY?"
    n_space = 1 << 16
    m_targets = 64

    # 1) Multi-target key search (recover ANY ONE of M=64 keys)
    victim_tags = {toy_mac_16bit(secrets.randbelow(n_space), msg) for _ in range(m_targets)}
    attempts_multi = 0
    for guess_k in range(n_space):
        attempts_multi += 1
        if toy_mac_16bit(guess_k, msg) in victim_tags:
            break

    # 2) Meet-in-the-Middle (PC §3.6.7): Build table of P = 256 keys, then listen for overlap
    p_size = 256
    precomp_table = {}
    while len(precomp_table) < p_size:
        k = secrets.randbelow(n_space)
        precomp_table[toy_mac_16bit(k, msg)] = k

    online_txs = 0
    while True:
        online_txs += 1
        tx_key = secrets.randbelow(n_space)
        tx_tag = toy_mac_16bit(tx_key, msg)
        if tx_tag in precomp_table:
            break

    return attempts_multi, p_size, online_txs


def main() -> None:
    print("=" * 72)
    print("DAY 05 LAB: COMPUTATIONAL SECURITY, REDUCTIONS & ATTACK HIERARCHIES")
    print("=" * 72)

    # 1. IND-CPA
    det_rate = run_ind_cpa_experiment(lambda: DeterministicCipher(secrets.token_bytes(16)))
    rnd_rate = run_ind_cpa_experiment(lambda: RandomizedCPACipher(secrets.token_bytes(16)))
    print("\n[1] IND-CPA Game (PrivK^cpa, 200 trials):")
    print(f"    Deterministic Cipher   -> Win Rate = {det_rate*100:5.1f}%  | Adv = {abs(det_rate-0.5):.3f}  [BROKEN: KL Thm 3.20]")
    print(f"    Randomized PRF-CTR     -> Win Rate = {rnd_rate*100:5.1f}%  | Adv = {abs(rnd_rate-0.5):.3f}  [IND-CPA SECURE]")
    assert det_rate == 1.0, "Deterministic cipher must fail IND-CPA with 100% win rate!"
    assert abs(rnd_rate - 0.5) < 0.15, "Randomized PRF-CTR should stay near 50% in IND-CPA!"

    # 2. IND-CCA Malleability Attack on CPA-Secure Cipher
    cca_vuln_rate, vuln_rej = run_ind_cca_experiment(use_etm=False)
    print("\n[2] IND-CCA Game (PrivK^cca, 200 trials) — Bit-Flipping Decryption Oracle:")
    print(f"    Randomized PRF-CTR     -> Win Rate = {cca_vuln_rate*100:5.1f}%  | Rejects = {vuln_rej:3d}/200 [BROKEN: CPA != CCA]")
    assert cca_vuln_rate == 1.0, "Unauthenticated CTR must fall to 1-bit CCA malleability!"

    # 3. Formal Reduction D(w) (KL Thm 3.16)
    p_prg, p_uni, adv = run_reduction_verification(trials=4000)
    print("\n[3] Formal Reduction D(w) for KL Theorem 3.16 (PRG => EAV, 4000 trials):")
    print(f"    Pr[D(G_weak(k)) = 1]   = {p_prg:.4f}  (== Pr[PrivK^eav(A, Pi) = 1])")
    print(f"    Pr[D(Uniform_l) = 1]   = {p_uni:.4f}  (== 0.5000 exact OTP baseline)")
    print(f"    PRG Distinguish Adv    = {adv:.4f}  (Non-negligible => G_weak is NOT a PRG!)")
    assert adv > 0.25, "Reduction D must inherit A's non-negligible advantage!"

    # 4. Multi-Target & Meet-in-the-Middle Cost Reduction
    attempts_multi, p_size, online_txs = demo_multi_target_and_mitm()
    print("\n[4] Concrete Attack Cost Multipliers on 16-bit Keyspace (N = 65,536):")
    print(f"    Single-target brute    -> Expected = 32,768 evals (O(N))")
    print(f"    Multi-target (M = 64)  -> First key cracked in {attempts_multi:,} evals (Expected ~N/M = 1,024)")
    print(f"    Meet-in-the-Middle     -> Offline P = {p_size}, Online Q = {online_txs} txs (Total = {p_size + online_txs:,} << 65,536)")

    # 5. Blue Team Fix: Encrypt-then-MAC (IND-CCA Secure)
    cca_safe_rate, safe_rej = run_ind_cca_experiment(use_etm=True)
    print("\n[5] Blue Team Fix — Encrypt-then-MAC (HMAC-SHA256) under IND-CCA:")
    print(f"    Encrypt-then-MAC       -> Win Rate = {cca_safe_rate*100:5.1f}%  | Rejects = {safe_rej:3d}/200 [IND-CCA SECURE]")
    assert safe_rej == 200, "Encrypt-then-MAC must reject 100% of tampered ciphertexts!"

    print("\n[OK] All 5 Red/Blue cryptographic experiments verified cleanly.")


if __name__ == "__main__":
    main()
