#!/usr/bin/env python3
"""
Cryptography - All-in-one · Day 15 Hacker Lab
[Early App 2] Symmetric Crypto in the Wild:
  1. Merkle Trees, O(log N) Proofs & Second-Preimage Domain-Separation Attack (KL §6.6.2)
  2. XTS Tweakable Disk Encryption over GF(2^128) & Unauthenticated Sector Limits (IEEE 1619 / SC)
  3. WireGuard / Secure Channel Engine: 4-Key Separation & Sliding Replay Bitmap (PC Ch.8 / SC Ch.8)

Standard-library Python 3 only (zero third-party dependencies).
"""

import hashlib
import hmac
import secrets
import struct
from typing import List, Tuple


# =============================================================================
# PART 1 · MERKLE TREES & THE SECOND-PREIMAGE LEAF/NODE CONFUSION ATTACK
# =============================================================================

def _h(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def build_merkle_tree(leaves: List[bytes], domain_separated: bool = True) -> List[List[bytes]]:
    """
    Build a binary Merkle tree over a power-of-two list of leaf chunks.
    RFC 6962 domain separation:
      leaf  = H(0x00 || chunk)
      inner = H(0x01 || left || right)
    Without 0x00/0x01 prefixes, an internal node (left || right) can be forged as a leaf!
    """
    assert len(leaves) > 0 and (len(leaves) & (len(leaves) - 1)) == 0, "Need power-of-two leaves"
    if domain_separated:
        level = [_h(b"\x00" + leaf) for leaf in leaves]
    else:
        level = [_h(leaf) for leaf in leaves]

    layers = [level]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            pair = level[i] + level[i + 1]
            nxt.append(_h(b"\x01" + pair) if domain_separated else _h(pair))
        layers.append(nxt)
        level = nxt
    return layers


def merkle_proof(layers: List[List[bytes]], index: int) -> List[Tuple[str, bytes]]:
    """Return O(log2 N) sibling hashes along the path from leaf `index` to root."""
    proof: List[Tuple[str, bytes]] = []
    idx = index
    for level in layers[:-1]:
        if idx % 2 == 0:
            proof.append(("R", level[idx + 1]))
        else:
            proof.append(("L", level[idx - 1]))
        idx //= 2
    return proof


def verify_merkle_proof(
    leaf: bytes,
    proof: List[Tuple[str, bytes]],
    expected_root: bytes,
    domain_separated: bool = True,
) -> bool:
    cur = _h(b"\x00" + leaf) if domain_separated else _h(leaf)
    for side, sibling in proof:
        pair = (cur + sibling) if side == "R" else (sibling + cur)
        cur = _h(b"\x01" + pair) if domain_separated else _h(pair)
    return hmac.compare_digest(cur, expected_root)


def demo_merkle_trees() -> None:
    print("=" * 72)
    print("PART 1 · MERKLE TREES & RFC 6962 DOMAIN-SEPARATION DEFENSE (KL §6.6.2)")
    print("=" * 72)
    chunks = [f"chunk-{i:02d}:payload=0x{i*17:04x}".encode() for i in range(8)]

    # 1. Secure (domain-separated) Merkle tree
    sec_layers = build_merkle_tree(chunks, domain_separated=True)
    sec_root = sec_layers[-1][0]
    proof_3 = merkle_proof(sec_layers, 3)
    assert len(proof_3) == 3, "8 leaves => log2(8) = 3 proof siblings"
    assert verify_merkle_proof(chunks[3], proof_3, sec_root, domain_separated=True)
    assert not verify_merkle_proof(b"TAMPERED-CHUNK", proof_3, sec_root, domain_separated=True)
    print(f"[BLUE] 8-chunk Merkle Root (0x00/0x01 safe): {sec_root.hex()[:24]}...")
    print(f"[BLUE] Inclusion proof for chunk #3 uses only {len(proof_3)} sibling hashes (96 bytes).")

    # 2. Red-team second-preimage forge on NAIVE (un-prefixed) Merkle tree
    naive_layers = build_merkle_tree(chunks, domain_separated=False)
    naive_root = naive_layers[-1][0]
    # Forge a 4-leaf tree whose "leaves" are the concatenated pairs of level-0 hashes!
    forged_leaves = [
        naive_layers[0][0] + naive_layers[0][1],
        naive_layers[0][2] + naive_layers[0][3],
        naive_layers[0][4] + naive_layers[0][5],
        naive_layers[0][6] + naive_layers[0][7],
    ]
    forged_naive_root = build_merkle_tree(forged_leaves, domain_separated=False)[-1][0]
    assert forged_naive_root == naive_root, "Naive Merkle tree MUST collide on internal-node forge!"
    print(f"[RED ] Naive Merkle root COLLISION forged with 4 fake 64-byte leaves!")
    print(f"       Original 8-leaf root : {naive_root.hex()[:24]}...")
    print(f"       Forged   4-leaf root : {forged_naive_root.hex()[:24]}... (IDENTICAL!)")

    # Verify RFC 6962 domain separation kills the exact same forge
    forged_sec_leaves = [
        sec_layers[0][0] + sec_layers[0][1],
        sec_layers[0][2] + sec_layers[0][3],
        sec_layers[0][4] + sec_layers[0][5],
        sec_layers[0][6] + sec_layers[0][7],
    ]
    forged_sec_root = build_merkle_tree(forged_sec_leaves, domain_separated=True)[-1][0]
    assert forged_sec_root != sec_root
    print(f"[BLUE] Domain-separated (0x00/0x01) root rejects forge: {forged_sec_root.hex()[:24]}...\n")


# =============================================================================
# PART 2 · XTS TWEAKABLE DISK ENCRYPTION OVER GF(2^128) (IEEE 1619)
# =============================================================================

def _xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


class Toy128BitPRP:
    """
    Invertible 128-bit 8-round balanced Feistel PRP built from stdlib HMAC-SHA256.
    Used in place of AES-128 so the lab runs everywhere with zero external packages.
    """

    def __init__(self, key: bytes) -> None:
        self.key = key

    def _f(self, half: bytes, round_idx: int) -> bytes:
        return hmac.new(self.key, struct.pack("<B", round_idx) + half, hashlib.sha256).digest()[:8]

    def encrypt_block(self, block: bytes) -> bytes:
        assert len(block) == 16
        left, right = block[:8], block[8:]
        for r in range(8):
            left, right = right, _xor_bytes(left, self._f(right, r))
        return left + right

    def decrypt_block(self, block: bytes) -> bytes:
        assert len(block) == 16
        left, right = block[:8], block[8:]
        for r in reversed(range(8)):
            left, right = _xor_bytes(right, self._f(left, r)), left
        return left + right


def gf128_mul_alpha(tweak: bytes) -> bytes:
    """
    Multiply a 128-bit little-endian block by x (alpha) in GF(2^128)
    modulo x^128 + x^7 + x^2 + x + 1 (reduction polynomial byte 0x87).
    Exact bit-level rule from IEEE 1619 / XTS-AES.
    """
    assert len(tweak) == 16
    out = bytearray(16)
    carry = 0
    for i in range(16):
        b = tweak[i]
        out[i] = ((b << 1) & 0xFF) | carry
        carry = (b >> 7) & 1
    if carry:
        out[0] ^= 0x87
    return bytes(out)


class XTSDiskCipher:
    """
    XTS-Mode Tweakable Block Cipher (K1 for data, K2 for sector tweak).
    For block j in sector i:
      T_0 = E_{K2}(LE128(sector))
      T_j = T_{j-1} ⊗ alpha   in GF(2^128)
      C_j = E_{K1}(P_j ⊕ T_j) ⊕ T_j
    """

    def __init__(self, k1: bytes, k2: bytes) -> None:
        assert k1 != k2, "XTS requires two independent keys K1 != K2!"
        self.e1 = Toy128BitPRP(k1)
        self.e2 = Toy128BitPRP(k2)

    def _sector_tweak0(self, sector: int) -> bytes:
        return self.e2.encrypt_block(sector.to_bytes(16, "little"))

    def encrypt_sector(self, sector: int, plaintext: bytes) -> bytes:
        assert len(plaintext) % 16 == 0 and len(plaintext) >= 16
        tweak = self._sector_tweak0(sector)
        out = bytearray()
        for off in range(0, len(plaintext), 16):
            blk = plaintext[off : off + 16]
            c_blk = _xor_bytes(self.e1.encrypt_block(_xor_bytes(blk, tweak)), tweak)
            out.extend(c_blk)
            tweak = gf128_mul_alpha(tweak)
        return bytes(out)

    def decrypt_sector(self, sector: int, ciphertext: bytes) -> bytes:
        assert len(ciphertext) % 16 == 0 and len(ciphertext) >= 16
        tweak = self._sector_tweak0(sector)
        out = bytearray()
        for off in range(0, len(ciphertext), 16):
            blk = ciphertext[off : off + 16]
            p_blk = _xor_bytes(self.e1.decrypt_block(_xor_bytes(blk, tweak)), tweak)
            out.extend(p_blk)
            tweak = gf128_mul_alpha(tweak)
        return bytes(out)


def demo_xts_disk_encryption() -> None:
    print("=" * 72)
    print("PART 2 · XTS TWEAKABLE DISK ENCRYPTION & EVIL-MAID LIMIT (IEEE 1619)")
    print("=" * 72)
    xts = XTSDiskCipher(secrets.token_bytes(16), secrets.token_bytes(16))

    # 4 identical 16-byte plaintext blocks (64-byte mini-sector)
    plain = b"ADMIN=0;QUOTA=99" * 4
    c_sec10 = xts.encrypt_sector(10, plain)
    c_sec11 = xts.encrypt_sector(11, plain)

    # 1. Identical blocks within same sector & across sectors encrypt differently
    blocks_10 = [c_sec10[i : i + 16] for i in range(0, 64, 16)]
    assert len(set(blocks_10)) == 4, "Every block index j gets a distinct GF(2^128) tweak!"
    assert c_sec10 != c_sec11, "Different sectors get distinct base tweaks!"
    assert xts.decrypt_sector(10, c_sec10) == plain
    print(f"[BLUE] Zero-expansion XTS encrypts 64B -> {len(c_sec10)}B (no IV/tag overhead).")
    print(f"[BLUE] Block 0 vs Block 1 of identical plaintext:")
    print(f"       C_0 = {blocks_10[0].hex()}")
    print(f"       C_1 = {blocks_10[1].hex()} (completely unrelated!)")

    # 2. Red-team demonstration: XTS provides CONFIDENTIALITY ONLY, NOT INTEGRITY!
    tampered = bytearray(c_sec10)
    tampered[20] ^= 0x01  # flip 1 bit inside block 1
    dec_tampered = xts.decrypt_sector(10, bytes(tampered))
    assert dec_tampered[:16] == plain[:16], "Block 0 untouched!"
    assert dec_tampered[16:32] != plain[16:32], "Block 1 garbled to random 16B!"
    assert dec_tampered[32:] == plain[32:], "Blocks 2..3 silently untouched!"
    print("[RED ] Evil-Maid 1-bit flip in C_1:")
    print(f"       Block 0 decrypted: {dec_tampered[:16]!r} (unchanged)")
    print(f"       Block 1 decrypted: {dec_tampered[16:32].hex()} (16B garbled, NO error raised!)")
    print(f"       Block 2 decrypted: {dec_tampered[32:48]!r} (unchanged)")
    print("[BLUE] Takeaway: XTS resists ECB/copy-paste, but needs dm-verity/Merkle for integrity!\n")


# =============================================================================
# PART 3 · WIREGUARD / SECURE CHANNEL: 4-KEY SPLIT & SLIDING REPLAY BITMAP
# =============================================================================

class ReplayWindow:
    """
    RFC 6479 / IPsec / WireGuard-style sliding-window anti-replay bitmap.
    Tracks the highest authenticated counter `top` plus a `width`-bit mask of
    recently accepted packet numbers in [top - width + 1, top].
    """

    def __init__(self, width: int = 64) -> None:
        self.width = width
        self.top = 0
        self.bitmap = 0

    def check_only(self, seq: int) -> Tuple[bool, str]:
        if seq <= 0:
            return False, "reject: seq must start at 1 (PC §8.3.1)"
        if seq > self.top:
            return True, "accept: advances window"
        diff = self.top - seq
        if diff >= self.width:
            return False, f"reject: stale packet (behind {self.width}-pkt window)"
        if (self.bitmap >> diff) & 1:
            return False, "reject: duplicate replay detected in bitmap"
        return True, f"accept: out-of-order within window (lag={diff})"

    def commit(self, seq: int) -> None:
        """ONLY call commit() AFTER the AEAD authentication tag verifies!"""
        if seq > self.top:
            shift = seq - self.top
            if shift >= self.width:
                self.bitmap = 1
            else:
                self.bitmap = ((self.bitmap << shift) | 1) & ((1 << self.width) - 1)
            self.top = seq
        else:
            diff = self.top - seq
            self.bitmap |= 1 << diff


class SecureChannelPeer:
    """
    Synthesizes Ferguson & Schneier's Secure Channel (PC Ch.8) with WireGuard's
    modern AEAD + UDP sliding-window replay protection (RFC 6479).
    Uses Encrypt-then-MAC (SHA-256 CTR stream + HMAC-SHA256) with 4 directional keys.
    """

    def __init__(self, shared_key: bytes, role: str) -> None:
        assert role in ("Alice", "Bob")
        k_ab_enc = _h(shared_key + b"Enc Alice to Bob")
        k_ba_enc = _h(shared_key + b"Enc Bob to Alice")
        k_ab_mac = _h(shared_key + b"Auth Alice to Bob")
        k_ba_mac = _h(shared_key + b"Auth Bob to Alice")
        if role == "Alice":
            self.k_send_enc, self.k_rec_enc = k_ab_enc, k_ba_enc
            self.k_send_mac, self.k_rec_mac = k_ab_mac, k_ba_mac
        else:
            self.k_send_enc, self.k_rec_enc = k_ba_enc, k_ab_enc
            self.k_send_mac, self.k_rec_mac = k_ba_mac, k_ab_mac
        self.send_cnt = 0
        self.replay = ReplayWindow(width=64)

    @staticmethod
    def _keystream(enc_key: bytes, seq: int, length: int) -> bytes:
        out = bytearray()
        blk = 0
        while len(out) < length:
            out.extend(hmac.new(enc_key, struct.pack("<QQ", seq, blk), hashlib.sha256).digest())
            blk += 1
        return bytes(out[:length])

    @staticmethod
    def _mac(mac_key: bytes, seq: int, aad: bytes, ct: bytes) -> bytes:
        # Unambiguous length-prefixed framing (PC §8.3.2): seq || len(aad) || aad || ct
        framed = struct.pack("<QI", seq, len(aad)) + aad + ct
        return hmac.new(mac_key, framed, hashlib.sha256).digest()

    def send(self, plaintext: bytes, aad: bytes = b"") -> bytes:
        assert self.send_cnt < (1 << 64) - 1, "Counter exhaustion! Must rekey!"
        self.send_cnt += 1
        seq = self.send_cnt
        ct = _xor_bytes(plaintext, self._keystream(self.k_send_enc, seq, len(plaintext)))
        tag = self._mac(self.k_send_mac, seq, aad, ct)
        return struct.pack("<Q", seq) + ct + tag

    def receive(self, packet: bytes, aad: bytes = b"") -> Tuple[bool, bytes, str]:
        if len(packet) < 8 + 32:
            return False, b"", "reject: packet too short"
        seq = struct.unpack("<Q", packet[:8])[0]
        ct, tag = packet[8:-32], packet[-32:]

        # 1. Verify MAC BEFORE releasing plaintext or mutating replay window (PC §8.4.3!)
        expected = self._mac(self.k_rec_mac, seq, aad, ct)
        if not hmac.compare_digest(expected, tag):
            return False, b"", "reject: MAC authentication failed (zero plaintext released)"

        # 2. Check & commit anti-replay sliding window
        ok, reason = self.replay.check_only(seq)
        if not ok:
            return False, b"", reason
        self.replay.commit(seq)

        pt = _xor_bytes(ct, self._keystream(self.k_rec_enc, seq, len(ct)))
        return True, pt, reason


def demo_secure_channel() -> None:
    print("=" * 72)
    print("PART 3 · WIREGUARD-STYLE SECURE CHANNEL & SLIDING REPLAY WINDOW (PC Ch.8)")
    print("=" * 72)
    master = secrets.token_bytes(32)
    alice = SecureChannelPeer(master, "Alice")
    bob = SecureChannelPeer(master, "Bob")

    # Alice sends 5 UDP packets; network reorders them as [1, 2, 5, 3, 4]
    pkts = {i: alice.send(f"WG-frame-{i}".encode(), aad=b"wg-v1") for i in range(1, 6)}
    for seq in (1, 2, 5, 3, 4):
        ok, pt, note = bob.receive(pkts[seq], aad=b"wg-v1")
        assert ok and pt == f"WG-frame-{seq}".encode()
        print(f"[BLUE] Recv seq={seq} -> {pt.decode():10s} | {note}")

    # Red-Team Test A: Replay packet #3
    ok, pt, note = bob.receive(pkts[3], aad=b"wg-v1")
    assert not ok and pt == b""
    print(f"[RED ] Replay seq=3 -> BLOCKED | {note}")

    # Red-Team Test B: Direction-reflection attack (send Alice's own packet back to Alice)
    ok, pt, note = alice.receive(pkts[1], aad=b"wg-v1")
    assert not ok and pt == b""
    print(f"[RED ] Reflect A->A -> BLOCKED | {note} (directional keys separated!)")

    # Red-Team Test C: Tamper 1 bit of ciphertext -> zero plaintext leaked
    bad = bytearray(pkts[5])
    bad[10] ^= 0x80
    ok, pt, note = bob.receive(bytes(bad), aad=b"wg-v1")
    assert not ok and pt == b""
    print(f"[RED ] Tamper 1 bit -> BLOCKED | {note}")

    # Red-Team Test D: Advance counter past 64-packet window, then replay old seq=1
    for _ in range(70):
        p = alice.send(b"ping", aad=b"wg-v1")
    ok, _, _ = bob.receive(p, aad=b"wg-v1")
    assert ok
    ok, pt, note = bob.receive(pkts[1], aad=b"wg-v1")
    assert not ok and "stale" in note
    print(f"[RED ] Stale seq=1  -> BLOCKED | {note}")
    print("\nAll Day 15 assertions passed cleanly!")


if __name__ == "__main__":
    demo_merkle_trees()
    demo_xts_disk_encryption()
    demo_secure_channel()
