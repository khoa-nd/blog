#!/usr/bin/env python3
"""
DDIA 2nd Ed. — Day 10 Hands-On Systems Lab
Ch. 4 (pp. 115–124): Log-Structured Storage, SSTables & LSM-Trees

Zero external dependencies (Python 3 standard library only).
Demonstrates:
  1. Append-only log O(n) scan vs. Bitcask-style in-memory hash index O(1) seek (p. 118).
  2. Mini LSM-Tree engine on disk:
     - Checksummed Write-Ahead Log (WAL) with simulated crash + corrupted record recovery
     - In-memory sorted Memtable flushed to immutable SSTables
     - Compressed data blocks (zlib) + Sparse Index + per-SSTable Bloom Filter (Figs. 4-2 & 4-4)
     - Tombstone deletions & k-way mergesort compaction reclaiming stale keys (Fig. 4-3)
  3. Bloom filter empirical false-positive rate vs. bits-per-key rule of thumb (10 bits ≈ 1%).
  4. Size-Tiered vs. Leveled compaction trade-off simulation (write amp, read amp, peak space).
"""

from __future__ import annotations

import bisect
import hashlib
import json
import math
import os
import struct
import tempfile
import time
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

TOMBSTONE = "__TOMBSTONE__"


# =============================================================================
# PART 1: APPEND-ONLY LOG VS. IN-MEMORY HASH INDEX
# =============================================================================

class AppendOnlyLogDB:
    """World's simplest append-only log (db_set / db_get) with optional hash index."""

    def __init__(self, path: Path, use_hash_index: bool = False) -> None:
        self.path = path
        self.use_hash_index = use_hash_index
        self.hash_index: dict[str, int] = {}
        self.path.touch()

    def db_set(self, key: str, value: str) -> None:
        line = f"{key},{value}\n".encode("utf-8")
        with self.path.open("ab") as f:
            offset = f.tell()
            f.write(line)
        if self.use_hash_index:
            self.hash_index[key] = offset

    def db_get(self, key: str) -> str | None:
        if self.use_hash_index:
            offset = self.hash_index.get(key)
            if offset is None:
                return None
            with self.path.open("rb") as f:
                f.seek(offset)
                raw = f.readline().decode("utf-8").rstrip("\n")
                _, val = raw.split(",", 1)
                return val

        # Naive O(n) scan from start to end, taking the last occurrence
        prefix = f"{key},"
        latest: str | None = None
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.startswith(prefix):
                    latest = line[len(prefix):].rstrip("\n")
        return latest


# =============================================================================
# PART 2: BLOOM FILTER (BIT ARRAY WITH K INDEPENDENT HASHES)
# =============================================================================

class BloomFilter:
    """Space-efficient probabilistic set membership filter (p. 122–123)."""

    def __init__(self, num_bits: int, num_hashes: int) -> None:
        self.num_bits = max(8, num_bits)
        self.num_hashes = max(1, num_hashes)
        self.bits = bytearray((self.num_bits + 7) // 8)

    @classmethod
    def for_capacity(cls, expected_keys: int, bits_per_key: int = 10) -> "BloomFilter":
        m = max(16, expected_keys * bits_per_key)
        k = max(1, round(bits_per_key * math.log(2)))
        return cls(num_bits=m, num_hashes=k)

    def _positions(self, key: str) -> Iterator[int]:
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        h1, h2 = struct.unpack(">QQ", digest[:16])
        for i in range(self.num_hashes):
            yield (h1 + i * h2) % self.num_bits

    def add(self, key: str) -> None:
        for pos in self._positions(key):
            self.bits[pos >> 3] |= 1 << (pos & 7)

    def might_contain(self, key: str) -> bool:
        for pos in self._positions(key):
            if not (self.bits[pos >> 3] & (1 << (pos & 7))):
                return False
        return True


# =============================================================================
# PART 3: IMMUTABLE SSTABLE WITH COMPRESSED BLOCKS, SPARSE INDEX & BLOOM FILTER
# =============================================================================

@dataclass
class SSTable:
    seg_id: int
    path: Path
    sparse_index: list[tuple[str, int]]  # sorted [(first_key, file_offset), ...]
    bloom: BloomFilter
    key_count: int
    file_bytes: int

    @classmethod
    def write_sorted(
        cls,
        seg_id: int,
        path: Path,
        sorted_items: list[tuple[str, str]],
        block_size: int = 4,
        bits_per_key: int = 10,
    ) -> "SSTable":
        bloom = BloomFilter.for_capacity(len(sorted_items), bits_per_key=bits_per_key)
        sparse_index: list[tuple[str, int]] = []

        with path.open("wb") as f:
            for i in range(0, len(sorted_items), block_size):
                chunk = sorted_items[i : i + block_size]
                for k, _ in chunk:
                    bloom.add(k)
                offset = f.tell()
                sparse_index.append((chunk[0][0], offset))
                raw_block = json.dumps(chunk, separators=(",", ":")).encode("utf-8")
                compressed = zlib.compress(raw_block, level=6)
                f.write(struct.pack(">I", len(compressed)))
                f.write(compressed)

        return cls(
            seg_id=seg_id,
            path=path,
            sparse_index=sparse_index,
            bloom=bloom,
            key_count=len(sorted_items),
            file_bytes=path.stat().st_size,
        )

    def get(self, key: str) -> tuple[str | None, bool, int]:
        """Returns (value_or_tombstone_or_None, bloom_skipped, disk_blocks_read)."""
        if not self.bloom.might_contain(key):
            return None, True, 0

        # Binary search the sparse index for the largest first_key <= key
        first_keys = [entry[0] for entry in self.sparse_index]
        idx = bisect.bisect_right(first_keys, key) - 1
        if idx < 0:
            return None, False, 0

        _, offset = self.sparse_index[idx]
        with self.path.open("rb") as f:
            f.seek(offset)
            (length,) = struct.unpack(">I", f.read(4))
            compressed = f.read(length)
        block_items = json.loads(zlib.decompress(compressed).decode("utf-8"))
        for k, v in block_items:
            if k == key:
                return v, False, 1
        return None, False, 1

    def iter_items(self) -> Iterator[tuple[str, str]]:
        """Sequential stream over all sorted (key, value) entries for compaction."""
        with self.path.open("rb") as f:
            while True:
                header = f.read(4)
                if not header:
                    break
                (length,) = struct.unpack(">I", header)
                compressed = f.read(length)
                for k, v in json.loads(zlib.decompress(compressed).decode("utf-8")):
                    yield k, v


# =============================================================================
# PART 4: MINI LSM-TREE (WAL + MEMTABLE + SSTABLES + K-WAY COMPACTION)
# =============================================================================

class MiniLSMTree:
    """Minimal log-structured merge-tree demonstrating pp. 119–123."""

    def __init__(self, root: Path, memtable_limit: int = 8) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.wal_path = root / "wal.log"
        self.memtable_limit = memtable_limit
        self.memtable: dict[str, str] = {}
        self.segments: list[SSTable] = []  # newest first
        self._next_seg_id = 1
        self.wal_path.touch()

    def _append_wal(self, key: str, value: str) -> None:
        payload = json.dumps([key, value], separators=(",", ":")).encode("utf-8")
        crc = zlib.crc32(payload) & 0xFFFFFFFF
        with self.wal_path.open("ab") as f:
            f.write(struct.pack(">II", crc, len(payload)))
            f.write(payload)

    def put(self, key: str, value: str) -> None:
        self._append_wal(key, value)
        self.memtable[key] = value
        if len(self.memtable) >= self.memtable_limit:
            self.flush()

    def delete(self, key: str) -> None:
        """Append a tombstone so older SSTables are shadowed (p. 121)."""
        self.put(key, TOMBSTONE)

    def flush(self) -> SSTable | None:
        if not self.memtable:
            return None
        sorted_items = sorted(self.memtable.items(), key=lambda kv: kv[0])
        seg_id = self._next_seg_id
        self._next_seg_id += 1
        seg = SSTable.write_sorted(seg_id, self.root / f"seg_{seg_id:03d}.sst", sorted_items)
        self.segments.insert(0, seg)  # newest segment at index 0
        self.memtable.clear()
        self.wal_path.write_bytes(b"")  # safe to truncate WAL after SSTable flush
        return seg

    def get_with_trace(self, key: str) -> tuple[str | None, dict[str, int]]:
        trace = {"memtable_hit": 0, "bloom_skips": 0, "disk_blocks_read": 0}
        if key in self.memtable:
            trace["memtable_hit"] = 1
            val = self.memtable[key]
            return (None if val == TOMBSTONE else val), trace

        for seg in self.segments:
            val, skipped, blocks = seg.get(key)
            if skipped:
                trace["bloom_skips"] += 1
                continue
            trace["disk_blocks_read"] += blocks
            if val is not None:
                return (None if val == TOMBSTONE else val), trace
        return None, trace

    def compact_all(self) -> SSTable | None:
        """K-way mergesort across all immutable segments, dropping stale values & tombstones."""
        if not self.segments:
            return None
        merged: dict[str, str] = {}
        # Iterate oldest -> newest so newer segments overwrite older keys
        for seg in reversed(self.segments):
            for k, v in seg.iter_items():
                merged[k] = v

        # Merging into the oldest (only remaining) level safely drops tombstones
        live_items = sorted((k, v) for k, v in merged.items() if v != TOMBSTONE)
        old_segments = list(self.segments)
        seg_id = self._next_seg_id
        self._next_seg_id += 1
        new_seg = SSTable.write_sorted(seg_id, self.root / f"seg_{seg_id:03d}.sst", live_items)
        self.segments = [new_seg]
        for old in old_segments:
            old.path.unlink(missing_ok=True)
        return new_seg

    def recover_from_wal(self) -> tuple[int, int]:
        """Rebuild memtable after a crash, discarding corrupted/partial records via CRC32."""
        self.memtable.clear()
        recovered = 0
        corrupted = 0
        data = self.wal_path.read_bytes()
        pos = 0
        while pos + 8 <= len(data):
            crc, length = struct.unpack(">II", data[pos : pos + 8])
            pos += 8
            if pos + length > len(data):
                corrupted += 1
                break
            payload = data[pos : pos + length]
            pos += length
            if (zlib.crc32(payload) & 0xFFFFFFFF) != crc:
                corrupted += 1
                continue
            k, v = json.loads(payload.decode("utf-8"))
            self.memtable[k] = v
            recovered += 1
        return recovered, corrupted


# =============================================================================
# PART 5: COMPACTION STRATEGY SIMULATION (SIZE-TIERED VS. LEVELED)
# =============================================================================

def simulate_compaction(flushes: int = 128, flush_mb: float = 4.0) -> dict[str, dict[str, float]]:
    """Compare Size-Tiered (merge 4 equal-size runs) vs. Leveled (L0..L3, 10x per level)."""
    # 1. Size-Tiered Compaction
    st_tiers: dict[int, list[float]] = {}
    st_bytes_written = 0.0
    st_peak_temp = 0.0
    st_max_files = 0
    for _ in range(flushes):
        st_tiers.setdefault(0, []).append(flush_mb)
        st_bytes_written += flush_mb
        tier = 0
        while len(st_tiers.get(tier, [])) >= 4:
            merged_mb = sum(st_tiers[tier]) * 0.88  # ~12% dedup/overwrite savings (p. 124)
            st_peak_temp = max(st_peak_temp, merged_mb)
            st_bytes_written += merged_mb
            st_tiers[tier] = []
            tier += 1
            st_tiers.setdefault(tier, []).append(merged_mb)
        st_max_files = max(st_max_files, sum(len(v) for v in st_tiers.values()))

    # 2. Leveled Compaction (L0 max 4 files, L1=32MB, L2=320MB, L3=3200MB; fixed 4MB files)
    lvl_limits = [16.0, 32.0, 320.0, 3200.0]
    lvl_mb = [0.0, 0.0, 0.0, 0.0]
    lv_bytes_written = 0.0
    lv_peak_temp = 0.0
    lv_max_read_files = 0
    for _ in range(flushes):
        lvl_mb[0] += flush_mb
        lv_bytes_written += flush_mb
        for lv in range(3):
            while lvl_mb[lv] > lvl_limits[lv]:
                # Pick one 4MB SSTable from level lv and merge into overlapping files in lv+1
                move_mb = flush_mb
                overlap_mb = min(lvl_mb[lv + 1], flush_mb * 4.0)
                rewrite_mb = (move_mb + overlap_mb) * 0.92
                lv_peak_temp = max(lv_peak_temp, rewrite_mb)
                lv_bytes_written += rewrite_mb
                lvl_mb[lv] -= move_mb
                lvl_mb[lv + 1] = max(0.0, lvl_mb[lv + 1] - overlap_mb) + rewrite_mb
        # Key lookup checks all L0 files + at most 1 key-range SSTable per non-empty level >= L1
        l0_files = math.ceil(lvl_mb[0] / flush_mb)
        deeper_levels = sum(1 for x in lvl_mb[1:] if x > 0)
        lv_max_read_files = max(lv_max_read_files, l0_files + deeper_levels)

    logical_mb = flushes * flush_mb
    return {
        "Size-Tiered": {
            "write_amp": st_bytes_written / logical_mb,
            "max_sstables_per_read": float(st_max_files),
            "peak_temp_mb": st_peak_temp,
        },
        "Leveled": {
            "write_amp": lv_bytes_written / logical_mb,
            "max_sstables_per_read": float(lv_max_read_files),
            "peak_temp_mb": lv_peak_temp,
        },
    }


def main() -> None:
    print("=" * 72)
    print("DDIA 2nd Ed. Day 10 Lab — Log-Structured Storage, SSTables & LSM-Trees")
    print("=" * 72)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. Append-only log O(n) vs. In-memory Hash Index O(1)
        print("\n[1] Append-Only Log Scan O(n) vs. In-Memory Hash Index O(1)")
        log_scan = AppendOnlyLogDB(root / "naive.log", use_hash_index=False)
        log_hash = AppendOnlyLogDB(root / "indexed.log", use_hash_index=True)
        n_records = 3000
        for i in range(n_records):
            k = f"user:{i % 500:04d}"
            v = f'{{"rev":{i},"city":"SF"}}'
            log_scan.db_set(k, v)
            log_hash.db_set(k, v)

        t0 = time.perf_counter()
        for i in range(100):
            assert log_scan.db_get(f"user:{i:04d}") is not None
        t_scan_ms = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        for i in range(100):
            assert log_hash.db_get(f"user:{i:04d}") is not None
        t_hash_ms = (time.perf_counter() - t0) * 1000
        print(f"  3,000 log appends across 500 keys ({log_scan.path.stat().st_size:,} bytes on disk)")
        print(f"  100 lookups -> Naive grep scan: {t_scan_ms:6.2f} ms | Hash offset seek: {t_hash_ms:5.2f} ms")
        print(f"  Speedup from O(1) hash index:   {t_scan_ms / max(t_hash_ms, 0.001):.1f}x")

        # 2. Mini LSM-Tree: Memtable -> Compressed SSTables -> Tombstones -> Compaction
        print("\n[2] Mini LSM-Tree: Memtable, Compressed SSTables, Tombstones & Compaction")
        lsm = MiniLSMTree(root / "lsm_data", memtable_limit=6)

        # Segment 1 (oldest)
        for k, v in [
            ("handbag", "v1:leather"), ("handful", "v1:small"), ("handicap", "v1:golf"),
            ("handkerchief", "v1:silk"), ("handlebars", "v1:steel"), ("handprinted", "v1:ink"),
        ]:
            lsm.put(k, v)
        # Segment 2 (updates + new keys)
        for k, v in [
            ("handcuffs", "v1:prop"), ("handful", "v2:medium"), ("handicap", "v2:tennis"),
            ("handiwork", "v1:craft"), ("handkerchief", "v2:linen"), ("handprinted", "v2:foil"),
        ]:
            lsm.put(k, v)
        # Segment 3 (newest updates + tombstone delete of 'handbag')
        lsm.put("handful", "v3:large")
        lsm.put("handoff", "v1:relay")
        lsm.put("handprinted", "v3:gold")
        lsm.delete("handbag")
        lsm.flush()

        total_before = sum(s.file_bytes for s in lsm.segments)
        print(f"  Flushed {len(lsm.segments)} immutable SSTables ({total_before} compressed bytes total)")
        for q in ("handful", "handbag", "handiwork", "handheld"):
            val, tr = lsm.get_with_trace(q)
            print(
                f"  GET {q:12s} -> {str(val):14s} | bloom_skips={tr['bloom_skips']}, "
                f"disk_blocks_read={tr['disk_blocks_read']}"
            )
        assert lsm.get_with_trace("handful")[0] == "v3:large"
        assert lsm.get_with_trace("handbag")[0] is None  # shadowed by tombstone!
        assert lsm.get_with_trace("handheld")[0] is None

        merged = lsm.compact_all()
        assert merged is not None
        print(
            f"  After k-way compaction -> 1 SSTable ({merged.key_count} live keys, "
            f"{merged.file_bytes} bytes; saved {total_before - merged.file_bytes} bytes, tombstone dropped!)"
        )
        assert lsm.get_with_trace("handful")[0] == "v3:large"
        assert lsm.get_with_trace("handbag")[0] is None

        # Simulated WAL Crash Recovery with partial/corrupted tail record
        lsm.put("handsome", "v1:wal_only")
        lsm.put("hangout", "v1:wal_only")
        with lsm.wal_path.open("ab") as f:
            f.write(b"\xde\xad\xbe\xef\x00\x00\x00\x20partial_crash_bytes")
        recovered, corrupted = lsm.recover_from_wal()
        print(
            f"  Crash recovery from WAL -> recovered={recovered} clean writes, "
            f"discarded={corrupted} partial record; GET handsome={lsm.get_with_trace('handsome')[0]}"
        )
        assert recovered == 2 and corrupted == 1
        assert lsm.get_with_trace("handsome")[0] == "v1:wal_only"

        # 3. Bloom Filter False-Positive Rate vs. Bits-Per-Key Rule of Thumb
        print("\n[3] Bloom Filter Rule of Thumb (10 bits/key ≈ 1% FPR, -10x per +5 bits)")
        n_keys = 2000
        n_misses = 10000
        for bpk in (5, 10, 15, 20):
            bf = BloomFilter.for_capacity(n_keys, bits_per_key=bpk)
            for i in range(n_keys):
                bf.add(f"present:{i}")
            false_pos = sum(1 for i in range(n_misses) if bf.might_contain(f"absent:{i}"))
            measured = false_pos / n_misses * 100
            theory = (1 - math.exp(-bf.num_hashes * n_keys / bf.num_bits)) ** bf.num_hashes * 100
            print(
                f"  {bpk:2d} bits/key (k={bf.num_hashes:2d} hashes) -> "
                f"measured FPR={measured:5.2f}% | theory={theory:5.2f}% | "
                f"skipped={100 - measured:5.2f}% of misses"
            )

        # 4. Compaction Strategy Trade-Offs
        print("\n[4] Compaction Trade-Off Simulation (128 flushes x 4 MB = 512 MB logical writes)")
        stats = simulate_compaction(flushes=128, flush_mb=4.0)
        for name, m in stats.items():
            print(
                f"  {name:12s} | Write Amp={m['write_amp']:.2f}x | "
                f"Worst-Case SSTables/Read={int(m['max_sstables_per_read']):2d} | "
                f"Peak Temp Merge={m['peak_temp_mb']:6.1f} MB"
            )

    print("\nAll Day 10 LSM-Tree invariants passed cleanly!")


if __name__ == "__main__":
    main()
