#!/usr/bin/env python3
"""
Day 22 Lab — Geometric Alchemy: Elliptic Curves, Chord-and-Tangent Law & ECDLP
Synthesizing Serious Cryptography (Ch. 12), Katz & Lindell 3E (§9.3.4), & CS255 (L10–L11).

Pure Python 3 standard-library lab covering:
  1. Short Weierstrass group law over F_p (KL Prop. 9.70) + KL Ex. 9.69/9.71 verification
  2. Inversion-free Standard Projective addition (KL Eq. 9.4–9.5) + Point Compression
  3. Real 256-bit secp256k1 ECDH key agreement + ECDSA sign/verify (SC pp. 225–227)
  4. Red-Team ECDLP Collision Breaker: Pollard's Rho (c1*P + d1*Q = c2*P + d2*Q)
"""

from __future__ import annotations
import hashlib
import math
import secrets
from typing import Optional, Tuple

Point = Optional[Tuple[int, int]]  # None represents the point at infinity O
ProjPoint = Tuple[int, int, int]   # (X, Y, Z) with O represented as (0, 1, 0)


class EllipticCurve:
    """Short Weierstrass curve E(F_p): y^2 = x^3 + a*x + b (mod p), p >= 5 prime."""

    def __init__(self, p: int, a: int, b: int, name: str = "Weierstrass"):
        if (4 * pow(a, 3, p) + 27 * pow(b, 2, p)) % p == 0:
            raise ValueError("Singular curve: discriminant 4a^3 + 27b^2 == 0 (mod p)")
        self.p = p
        self.a = a % p
        self.b = b % p
        self.name = name

    def is_on_curve(self, P: Point) -> bool:
        if P is None:
            return True
        x, y = P
        return (y * y - (x * x * x + self.a * x + self.b)) % self.p == 0

    def neg(self, P: Point) -> Point:
        if P is None:
            return None
        return (P[0], (-P[1]) % self.p)

    def add(self, P: Point, Q: Point) -> Point:
        """Affine chord-and-tangent addition law (KL Proposition 9.70)."""
        if P is None:
            return Q
        if Q is None:
            return P
        x1, y1 = P
        x2, y2 = Q
        p = self.p

        if x1 == x2:
            if (y1 + y2) % p == 0:
                return None  # P + (-P) = O, or tangent is vertical (y1 == 0)
            # Point doubling: tangent slope s = (3*x1^2 + a) / (2*y1) mod p
            s = ((3 * x1 * x1 + self.a) * pow(2 * y1, -1, p)) % p
        else:
            # Point addition: chord slope s = (y2 - y1) / (x2 - x1) mod p
            s = ((y2 - y1) * pow(x2 - x1, -1, p)) % p

        x3 = (s * s - x1 - x2) % p
        y3 = (s * (x1 - x3) - y1) % p
        return (x3, y3)

    def mul(self, k: int, P: Point) -> Point:
        """Double-and-add scalar multiplication k*P in O(log k) group ops."""
        if k == 0 or P is None:
            return None
        if k < 0:
            return self.mul(-k, self.neg(P))
        acc: Point = None
        base = P
        while k > 0:
            if k & 1:
                acc = self.add(acc, base)
            base = self.add(base, base)
            k >>= 1
        return acc

    # --- Inversion-Free Standard Projective Coordinates (KL Eq. 9.4–9.5) ---
    @staticmethod
    def to_proj(P: Point) -> ProjPoint:
        return (0, 1, 0) if P is None else (P[0], P[1], 1)

    def to_affine(self, R: ProjPoint) -> Point:
        X, Y, Z = R
        if Z % self.p == 0:
            return None
        z_inv = pow(Z, -1, self.p)
        return ((X * z_inv) % self.p, (Y * z_inv) % self.p)

    def proj_add_distinct(self, P1: ProjPoint, P2: ProjPoint) -> ProjPoint:
        """Add two distinct, non-inverse projective points with ZERO mod inversions."""
        X1, Y1, Z1 = P1
        X2, Y2, Z2 = P2
        p = self.p
        if Z1 == 0:
            return P2
        if Z2 == 0:
            return P1
        u = (Y2 * Z1 - Y1 * Z2) % p
        v = (X2 * Z1 - X1 * Z2) % p
        if v == 0:
            raise ValueError("Use doubling or return O when X1/Z1 == X2/Z2")
        v2 = (v * v) % p
        v3 = (v2 * v) % p
        w = (u * u * Z1 * Z2 - v3 - 2 * v2 * X1 * Z2) % p
        X3 = (v * w) % p
        Y3 = (u * (v2 * X1 * Z2 - w) - v3 * Y1 * Z2) % p
        Z3 = (Z1 * Z2 * v3) % p
        return (X3, Y3, Z3)

    # --- Point Compression (for primes p == 3 mod 4) ---
    def compress(self, P: Point) -> Tuple[int, int]:
        assert P is not None, "Cannot compress point at infinity"
        return (P[0], P[1] & 1)

    def decompress(self, x: int, parity: int) -> Point:
        assert self.p % 4 == 3, "Shortcut sqrt requires p == 3 (mod 4)"
        rhs = (pow(x, 3, self.p) + self.a * x + self.b) % self.p
        y = pow(rhs, (self.p + 1) // 4, self.p)
        if (y * y) % self.p != rhs:
            raise ValueError("x does not correspond to a valid curve point")
        if (y & 1) != parity:
            y = self.p - y
        return (x, y)

    def all_points(self) -> list[Point]:
        """Exhaustive enumeration (only for tiny educational primes)."""
        pts: list[Point] = [None]
        for x in range(self.p):
            rhs = (x * x * x + self.a * x + self.b) % self.p
            for y in range(self.p):
                if (y * y) % self.p == rhs:
                    pts.append((x, y))
        return pts


def demo_kl_group_law_and_projective() -> None:
    print("=== [1] Katz & Lindell Ex. 9.69 & 9.71 · Group Law, Hasse & Projective ===")
    E7 = EllipticCurve(p=7, a=3, b=3, name="KL-Ex9.69")
    pts = E7.all_points()
    lo = math.ceil(E7.p + 1 - 2 * math.sqrt(E7.p))
    hi = math.floor(E7.p + 1 + 2 * math.sqrt(E7.p))
    print(f"Curve y^2 = x^3 + 3x + 3 (mod 7) -> |E(F_7)| = {len(pts)} (Hasse interval [{lo}, {hi}])")
    print(f"Points: {pts}")
    assert len(pts) == 6 and lo <= len(pts) <= hi

    P1, P2, P3 = (1, 0), (4, 3), (4, 3)
    lhs = E7.add(E7.add(P1, P2), P3)
    rhs = E7.add(P1, E7.add(P2, P3))
    print(f"Associativity check: (P1+P2)+P3 = {lhs} == P1+(P2+P3) = {rhs}")
    assert lhs == rhs == (4, 4)

    # Verify inversion-free projective addition matches affine addition
    proj_sum = E7.proj_add_distinct(E7.to_proj(P1), E7.to_proj(P2))
    aff_from_proj = E7.to_affine(proj_sum)
    assert aff_from_proj == E7.add(P1, P2) == (3, 5)
    print(f"Projective P1+P2 = {proj_sum} -> affine {aff_from_proj} (0 modular inversions!)")


def demo_secp256k1_ecdh_and_ecdsa() -> None:
    print("\n=== [2] Blue Team · Live 256-bit secp256k1 ECDH, Compression & ECDSA ===")
    p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
    n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
    G = (
        0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
        0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
    )
    secp = EllipticCurve(p=p, a=0, b=7, name="secp256k1")
    assert secp.is_on_curve(G)

    # 2a. ECDH Key Agreement (SC p. 225)
    d_a = secrets.randbelow(n - 1) + 1
    d_b = secrets.randbelow(n - 1) + 1
    P_a = secp.mul(d_a, G)
    P_b = secp.mul(d_b, G)
    shared_a = secp.mul(d_a, P_b)
    shared_b = secp.mul(d_b, P_a)
    assert shared_a == shared_b and shared_a is not None
    print(f"ECDH shared x-coord : 0x{shared_a[0]:064x}")

    # 2b. Point Compression (512 bits -> 257 bits)
    comp_x, parity = secp.compress(P_a)
    assert secp.decompress(comp_x, parity) == P_a
    print(f"Compressed pubkey   : prefix=0x{2 + parity:02x}, x=0x{comp_x:064x} (50% wire savings)")

    # 2c. ECDSA Sign & Verify (SC pp. 226–227)
    msg = b"Obsidian Cryptex Day 22: chord-and-tangent over F_p"
    h = int.from_bytes(hashlib.sha256(msg).digest(), "big") % n
    k = secrets.randbelow(n - 1) + 1
    R = secp.mul(k, G)
    assert R is not None
    r = R[0] % n
    s = ((h + r * d_a) * pow(k, -1, n)) % n

    # Verifier computes w = s^-1, u = h*w, v = r*w, Q = u*G + v*P_a
    w = pow(s, -1, n)
    u = (h * w) % n
    v = (r * w) % n
    Q = secp.add(secp.mul(u, G), secp.mul(v, P_a))
    assert Q is not None and (Q[0] % n) == r
    print(f"ECDSA signature (r, s) verified! r=0x{r:016x}..., Q.x mod n == r")


def pollard_rho_ecdlp(
    E: EllipticCurve, P: Point, Q: Point, q: int, max_steps: int = 200_000
) -> Tuple[int, int]:
    """
    Red-Team ECDLP collision solver (SC p. 225) using Floyd's cycle finder.
    Finds (c1, d1) != (c2, d2) with c1*P + d1*Q == c2*P + d2*Q, yielding:
        k = (c1 - c2) * (d2 - d1)^(-1) mod q.
    """
    def step(X: Point, c: int, d: int) -> Tuple[Point, int, int]:
        # 3-way partition based on x-coordinate (deterministic pseudorandom walk)
        bucket = 0 if X is None else (X[0] % 3)
        if bucket == 0:
            return E.add(X, P), (c + 1) % q, d
        elif bucket == 1:
            return E.add(X, X), (2 * c) % q, (2 * d) % q
        else:
            return E.add(X, Q), c, (d + 1) % q

    for _attempt in range(16):
        c0 = secrets.randbelow(q)
        d0 = secrets.randbelow(q)
        start = E.add(E.mul(c0, P), E.mul(d0, Q))
        tX, tc, td = start, c0, d0
        hX, hc, hd = start, c0, d0

        for steps in range(1, max_steps + 1):
            tX, tc, td = step(tX, tc, td)
            hX, hc, hd = step(*step(hX, hc, hd))
            if tX == hX:
                denom = (hd - td) % q
                if denom == 0:
                    break  # degenerate collision, re-seed walk
                k = ((tc - hc) * pow(denom, -1, q)) % q
                if E.mul(k, P) == Q:
                    return k, steps
                break
    raise RuntimeError("Pollard's Rho did not converge within attempt budget")


def demo_red_team_pollard_rho() -> None:
    print("\n=== [3] Red Team · Pollard's Rho ECDLP Collision Attack (O(sqrt(q))) ===")
    # Prime-order curve E(F_100003): y^2 = x^3 + 2x + 5 (mod 100003)
    # Prime order q = 99907 (~16.6 bits -> sqrt(q) ~ 316 steps)
    p = 100003
    q = 99907
    E = EllipticCurve(p=p, a=2, b=5, name="Toy-17bit")
    G = (2, 40359)
    assert E.is_on_curve(G) and E.mul(q, G) is None

    secret_k = 73319
    Q = E.mul(secret_k, G)
    recovered_k, steps = pollard_rho_ecdlp(E, G, Q, q)
    assert recovered_k == secret_k
    print(f"Curve E(F_{p}), prime order q = {q} (sqrt(q) ~ {int(math.sqrt(q))})")
    print(f"Target Q = k*G = {Q}")
    print(f"Pollard's Rho recovered secret k = {recovered_k} in {steps} Floyd steps! (exact match)")
    print("Scale takeaway: at 256-bit q, sqrt(q) ~ 2^128 steps (infeasible), vs sub-exponential NFS for RSA/DH.")


if __name__ == "__main__":
    demo_kl_group_law_and_projective()
    demo_secp256k1_ecdh_and_ecdsa()
    demo_red_team_pollard_rho()
    print("\n[ALL SEALS VERIFIED] Day 22 Elliptic Curve Cryptex Lab passed.")
