#!/usr/bin/env python3
"""
DDIA 2nd Ed. — Day 05 Systems Lab: Scalability, Load Parameters & Maintainability
Ch. 2, pp. 49-56 (Martin Kleppmann & Chris Riccomini)

Zero-dependency Python 3 lab demonstrating three core lessons from Chapter 2:
  1. Scaling cliffs (1x -> 10x -> 100x): Comparing Shared-Memory, Shared-Disk,
     Shared-Nothing, and Cloud-Native Storage/Compute architectures via
     contention/coherency limits and cost curves.
  2. No "magic scaling sauce": Why 100,000 req/s x 1 kB and 3 req/min x 2 GB
     have the exact same 100 MB/s throughput yet completely opposite bottlenecks.
  3. Evolvability & Irreversibility: Quantifying outage cost of irreversible
     big-bang migrations vs. reversible dual-write/shadow cutovers.

Run:
    python3 day-05-ch02-scalability-and-maintainability.py
"""

from dataclasses import dataclass
import math
import random
import statistics


@dataclass(frozen=True)
class ArchModel:
    name: str
    base_rps: float        # single unit capacity (req/s) at target SLA
    max_units: int         # practical scaling ceiling (cores or nodes)
    alpha: float           # serialization / lock contention factor (USL)
    beta: float            # cross-node coherency / coordination overhead (USL)
    unit_cost: float       # baseline monthly cost per unit ($)
    cost_exponent: float   # >1.0 models super-linear vertical hardware pricing


def usl_capacity(arch: ArchModel, units: int) -> float:
    """Universal Scalability Law effective throughput for N units."""
    denom = 1.0 + arch.alpha * (units - 1) + arch.beta * units * (units - 1)
    return arch.base_rps * (units / denom)


def arch_cost(arch: ArchModel, units: int) -> float:
    """Estimated monthly infrastructure cost for N units."""
    return arch.unit_cost * (units ** arch.cost_exponent)


def find_min_units(arch: ArchModel, target_rps: float) -> tuple[int | None, float, float]:
    """Return (units_needed, achieved_rps, monthly_cost) or (None, peak_rps, peak_cost)."""
    best_rps = 0.0
    best_units = 1
    for n in range(1, arch.max_units + 1):
        cap = usl_capacity(arch, n)
        if cap > best_rps:
            best_rps = cap
            best_units = n
        if cap >= target_rps:
            return n, cap, arch_cost(arch, n)
    return None, best_rps, arch_cost(arch, best_units)


def experiment_1_scaling_cliffs() -> None:
    print("=" * 76)
    print("EXPERIMENT 1: What Breaks at 1x -> 10x -> 100x Load?")
    print("  (Comparing architectures at 1,000 / 10,000 / 100,000 req/s SLA)")
    print("=" * 76)

    architectures = [
        ArchModel(
            name="Shared-Memory (Scale Up)",
            base_rps=1_000,
            max_units=32,          # single big host ceiling
            alpha=0.045,           # memory bus / lock contention
            beta=0.0008,           # NUMA / cache-line bouncing
            unit_cost=120.0,
            cost_exponent=1.42,    # high-end vertical iron costs super-linearly
        ),
        ArchModel(
            name="Shared-Disk (NAS/SAN)",
            base_rps=1_000,
            max_units=64,
            alpha=0.030,           # shared storage lock contention
            beta=0.0018,           # distributed lock manager overhead
            unit_cost=150.0,
            cost_exponent=1.12,
        ),
        ArchModel(
            name="Shared-Nothing (Sharded)",
            base_rps=900,          # slight routing/serialization tax per node
            max_units=256,
            alpha=0.002,           # independent shards -> minimal serialization
            beta=0.00001,          # mostly local ops, occasional cross-shard coord
            unit_cost=110.0,
            cost_exponent=1.00,    # commodity nodes scale linearly in price
        ),
        ArchModel(
            name="Cloud-Native (Sep. Store)",
            base_rps=950,
            max_units=256,
            alpha=0.004,           # specialized storage API avoids NAS locks
            beta=0.00002,
            unit_cost=125.0,
            cost_exponent=1.02,
        ),
    ]

    for target in (1_000, 10_000, 100_000):
        print(f"\nTarget Load: {target:>7,} req/s")
        print(f"  {'Architecture':<27} | {'Status':<10} | {'Units':>5} | {'Peak/Cap':>11} | {'Est. $/mo':>10}")
        print("  " + "-" * 72)
        for arch in architectures:
            units, cap, cost = find_min_units(arch, target)
            if units is None:
                print(
                    f"  {arch.name:<27} | {'FAILS':<10} | {'max':>5} | "
                    f"{cap:>8,.0f}/s | {cost:>9,.0f}"
                )
            else:
                print(
                    f"  {arch.name:<27} | {'OK':<10} | {units:>5d} | "
                    f"{cap:>8,.0f}/s | {cost:>9,.0f}"
                )


def experiment_2_same_throughput_different_bottlenecks() -> None:
    print("\n" + "=" * 76)
    print("EXPERIMENT 2: Same 100 MB/s Throughput, Opposite Bottlenecks")
    print("  (Why there is no generic 'magic scaling sauce' — Ch. 2, p. 52)")
    print("=" * 76)

    workloads = [
        ("Workload A: 100k req/s x 1 kB", 100_000.0, 1_000),
        ("Workload B: 3 req/min x 2 GB", 3.0 / 60.0, 2_000_000_000),
    ]

    # Fixed per-request dispatch/parse/index cost vs. streaming copy cost
    cpu_us_per_req = 45.0           # 45 microseconds of CPU overhead per request
    stream_us_per_kb = 0.08         # 0.08 us/kB DMA + checksum cost
    mem_buffer_per_inflight = 4_096 # base metadata bytes per request

    for label, rps, payload_bytes in workloads:
        throughput_mb_s = (rps * payload_bytes) / 1e6
        dispatch_cores = (rps * cpu_us_per_req) / 1e6
        stream_cores = (rps * (payload_bytes / 1_000.0) * stream_us_per_kb) / 1e6
        avg_req_latency_s = 0.005 if payload_bytes < 100_000 else 20.0
        inflight = max(1, math.ceil(rps * avg_req_latency_s))
        # Streaming chunks avoid buffering full 2 GB payload in RAM, but require stateful pipelines
        naive_ram_mb = (inflight * (payload_bytes + mem_buffer_per_inflight)) / 1e6
        bottleneck = (
            "Per-request CPU / syscalls / connection fan-in"
            if dispatch_cores > stream_cores * 5
            else "Disk/NIC streaming, chunking, timeout & retry durability"
        )
        print(f"\n  {label}")
        print(f"    Data Throughput         : {throughput_mb_s:6.1f} MB/s")
        print(f"    Request Rate            : {rps:10.2f} req/s")
        print(f"    Dispatch CPU Needed     : {dispatch_cores:6.3f} cores")
        print(f"    Payload Stream CPU      : {stream_cores:6.3f} cores")
        print(f"    Naive In-Flight RAM     : {naive_ram_mb:8.1f} MB (if buffered whole)")
        print(f"    Primary Bottleneck      : {bottleneck}")


def experiment_3_irreversibility_risk() -> None:
    print("\n" + "=" * 76)
    print("EXPERIMENT 3: Evolvability & Irreversibility in Database Migrations")
    print("  (200 simulated cutovers with 15% latent production regression rate)")
    print("=" * 76)

    rng = random.Random(42)
    trials = 200
    failure_prob = 0.15

    big_bang_downtime_min = []
    reversible_downtime_min = []

    for _ in range(trials):
        hit_bug = rng.random() < failure_prob
        if not hit_bug:
            big_bang_downtime_min.append(rng.uniform(5.0, 12.0))
            reversible_downtime_min.append(rng.uniform(0.0, 0.5))
        else:
            # Irreversible: must restore cold backup & replay lost deltas
            big_bang_downtime_min.append(rng.uniform(120.0, 360.0))
            # Reversible dual-write: flip feature flag back to old DB immediately
            reversible_downtime_min.append(rng.uniform(1.0, 4.0))

    def summarize(name: str, samples: list[float]) -> None:
        s = sorted(samples)
        p95 = s[int(0.95 * len(s)) - 1]
        print(
            f"  {name:<30} | mean={statistics.mean(s):6.1f} min | "
            f"p95={p95:6.1f} min | max={max(s):6.1f} min"
        )

    summarize("Irreversible Big-Bang Cutover", big_bang_downtime_min)
    summarize("Reversible Dual-Write Cutover", reversible_downtime_min)
    print("\nTakeaway: Minimizing irreversibility shrinks worst-case migration blast radius by ~80x.")


if __name__ == "__main__":
    experiment_1_scaling_cliffs()
    experiment_2_same_throughput_different_bottlenecks()
    experiment_3_irreversibility_risk()
