#!/usr/bin/env python3
"""DDIA 2nd Ed. — Day 03 Lab: Social Timelines, Tail Percentiles & Histogram Aggregation.

Pure Python 3 standard-library experiment demonstrating:
1. Social timeline fan-out trade-offs: Fan-out on Read (pull) vs. Fan-out on Write (push)
   vs. Hybrid (push normal users, merge celebrities at read time).
2. Why arithmetic mean (~50 ms) hides terrible p95 / p99 / p99.9 tail latencies.
3. Tail latency amplification across k parallel backend calls: P(slow) = 1 - (1 - p)^k.
4. Why averaging percentiles across servers is mathematically wrong—and how merging
   histograms recovers accurate cluster-wide tail percentiles.

Run directly:
    python3 day-03-ch02-social-timelines-and-performance-percentiles.py
"""
from collections import defaultdict, deque
import math
import random
import statistics


def percentile(sorted_vals: list[float], p: float) -> float:
    """Nearest-rank percentile on a pre-sorted list (0 < p <= 100)."""
    if not sorted_vals:
        return 0.0
    idx = math.ceil((p / 100.0) * len(sorted_vals)) - 1
    idx = max(0, min(len(sorted_vals) - 1, idx))
    return sorted_vals[idx]


def experiment_1_timeline_fanout(seed: int = 42) -> None:
    print("[1] Social Network Home Timeline: Pull vs. Push vs. Hybrid (Celebrity Problem)")
    rng = random.Random(seed)
    num_users = 1_000
    celebrities = {0, 1}  # 2 celebrity accounts followed by 80% of all users
    following: dict[int, set[int]] = defaultdict(set)
    followers: dict[int, set[int]] = defaultdict(set)

    for u in range(num_users):
        # Each user follows 25 random peers + usually 1-2 celebrities
        peers = rng.sample(range(num_users), 25)
        for target in peers:
            if target != u:
                following[u].add(target)
                followers[target].add(u)
        for celeb in celebrities:
            if u != celeb and rng.random() < 0.80:
                following[u].add(celeb)
                followers[celeb].add(u)

    # Workload: 200 regular posts + 5 celebrity posts, and 500 home-timeline reads
    posts_by_author: dict[int, list[tuple[int, int]]] = defaultdict(list)
    push_cache: dict[int, deque[tuple[int, int]]] = defaultdict(lambda: deque(maxlen=50))
    hybrid_cache: dict[int, deque[tuple[int, int]]] = defaultdict(lambda: deque(maxlen=50))
    celeb_posts: dict[int, deque[tuple[int, int]]] = defaultdict(lambda: deque(maxlen=50))

    post_events = [(rng.randint(2, num_users - 1), ts) for ts in range(200)]
    post_events += [(rng.choice(list(celebrities)), 200 + ts) for ts in range(5)]

    pull_writes = pull_reads = 0
    push_writes = push_reads = 0
    hybrid_writes = hybrid_reads = 0
    max_single_push = 0
    max_single_hybrid = 0

    for author, ts in post_events:
        # Approach A: Fan-out on Read (write once to posts table)
        posts_by_author[author].append((ts, author))
        pull_writes += 1

        # Approach B: Pure Fan-out on Write (deliver to every follower mailbox)
        fanout = followers[author]
        max_single_push = max(max_single_push, len(fanout))
        for f in fanout:
            push_cache[f].append((ts, author))
            push_writes += 1

        # Approach C: Hybrid (push for regular accounts, store celebrity posts separately)
        if author in celebrities:
            celeb_posts[author].append((ts, author))
            hybrid_writes += 1
            max_single_hybrid = max(max_single_hybrid, 1)
        else:
            max_single_hybrid = max(max_single_hybrid, len(fanout))
            for f in fanout:
                hybrid_cache[f].append((ts, author))
                hybrid_writes += 1

    # Simulate 500 home-timeline reads
    for _ in range(500):
        reader = rng.randint(2, num_users - 1)
        # Pull: inspect every followed account's post list
        pull_reads += len(following[reader])
        # Push: single materialized cache lookup
        push_reads += 1
        # Hybrid: 1 materialized cache lookup + merge only followed celebrities
        followed_celebs = len(following[reader] & celebrities)
        hybrid_reads += 1 + followed_celebs

    print(f"    Fan-out on Read (Pull) : writes = {pull_writes:5,d} | read lookups = {pull_reads:6,d} | max post fan-out = 1")
    print(f"    Fan-out on Write (Push): writes = {push_writes:5,d} | read lookups = {push_reads:6,d} | max post fan-out = {max_single_push} (celebrity spike!)")
    print(f"    Hybrid (Push + Celebs) : writes = {hybrid_writes:5,d} | read lookups = {hybrid_reads:6,d} | max post fan-out = {max_single_hybrid}")
    assert hybrid_writes < push_writes and hybrid_reads < pull_reads


def sample_service_latency_ms(rng: random.Random) -> float:
    """Heavy-tailed response time distribution (fast common path + rare queueing/GC spikes)."""
    r = rng.random()
    if r < 0.975:
        return rng.uniform(12.0, 48.0)       # fast cache/CPU path (~30 ms median)
    if r < 0.995:
        return rng.uniform(220.0, 650.0)     # disk page fault / TCP retransmit
    return rng.uniform(1_100.0, 2_400.0)     # GC pause / head-of-line blocking


def experiment_2_mean_vs_percentiles(n: int = 20_000, seed: int = 7) -> list[float]:
    print("\n[2] Why Arithmetic Mean (~50 ms) Hides Terrible Tail Latency")
    rng = random.Random(seed)
    samples = [sample_service_latency_ms(rng) for _ in range(n)]
    ordered = sorted(samples)

    mean_ms = statistics.fmean(ordered)
    p50 = percentile(ordered, 50)
    p95 = percentile(ordered, 95)
    p99 = percentile(ordered, 99)
    p999 = percentile(ordered, 99.9)

    print(f"    Samples = {n:,} requests")
    print(f"    Mean  = {mean_ms:7.1f} ms  <-- looks comfortably fast!")
    print(f"    p50   = {p50:7.1f} ms  (typical user experience)")
    print(f"    p95   = {p95:7.1f} ms")
    print(f"    p99   = {p99:7.1f} ms  (1 in 100 requests)")
    print(f"    p99.9 = {p999:7.1f} ms  (1 in 1,000 — often your heaviest, highest-value users!)")
    assert p99 > mean_ms * 5, "Tail p99 should dramatically exceed the arithmetic mean"
    return ordered


def experiment_3_tail_amplification(seed: int = 99) -> None:
    print("\n[3] Tail Latency Amplification Across k Parallel Backend Calls (threshold > 200 ms)")
    rng = random.Random(seed)
    threshold_ms = 200.0
    p_single_slow = 0.025  # matches sample_service_latency_ms (1 - 0.975)
    trials = 4_000

    for k in (1, 5, 20, 50):
        e2e = [max(sample_service_latency_ms(rng) for _ in range(k)) for _ in range(trials)]
        e2e.sort()
        observed_slow_pct = 100.0 * sum(1 for x in e2e if x > threshold_ms) / trials
        theory_slow_pct = 100.0 * (1.0 - (1.0 - p_single_slow) ** k)
        print(
            f"    k = {k:2d} parallel calls | slow (>200 ms): observed = {observed_slow_pct:5.1f}% "
            f"(theory {theory_slow_pct:5.1f}%) | e2e p95 = {percentile(e2e, 95):7.1f} ms | e2e p99 = {percentile(e2e, 99):7.1f} ms"
        )


class SimpleHistogram:
    """Compact fixed-width bucketed histogram (5 ms buckets up to 3,000 ms) that supports additive merging."""

    def __init__(self, bucket_ms: float = 5.0, max_ms: float = 3_000.0) -> None:
        self.bucket_ms = bucket_ms
        self.num_buckets = int(max_ms // bucket_ms) + 1
        self.counts = [0] * self.num_buckets

    def record(self, value_ms: float) -> None:
        idx = min(self.num_buckets - 1, max(0, int(value_ms // self.bucket_ms)))
        self.counts[idx] += 1

    def merge(self, other: "SimpleHistogram") -> "SimpleHistogram":
        merged = SimpleHistogram(self.bucket_ms, (self.num_buckets - 1) * self.bucket_ms)
        merged.counts = [a + b for a, b in zip(self.counts, other.counts)]
        return merged

    def percentile(self, p: float) -> float:
        total = sum(self.counts)
        target = math.ceil((p / 100.0) * total)
        seen = 0
        for i, c in enumerate(self.counts):
            seen += c
            if seen >= target:
                return (i + 1) * self.bucket_ms
        return self.num_buckets * self.bucket_ms


def experiment_4_histogram_merging(seed: int = 123) -> None:
    print("\n[4] Why Averaging Percentiles Is Wrong vs. Adding Histograms (4 Backend Shards)")
    rng = random.Random(seed)
    # 3 quiet fast shards (500 reqs each) + 1 heavily loaded hot shard (5,000 reqs with queueing)
    shard_specs = [
        ("shard-1 (quiet)", 500, 0.002),
        ("shard-2 (quiet)", 500, 0.002),
        ("shard-3 (quiet)", 500, 0.002),
        ("shard-4 (hot!)", 5_000, 0.060),
    ]

    all_latencies: list[float] = []
    shard_p99s: list[float] = []
    merged_hist = SimpleHistogram(bucket_ms=5.0)

    for name, count, slow_prob in shard_specs:
        h = SimpleHistogram(bucket_ms=5.0)
        vals = []
        for _ in range(count):
            ms = rng.uniform(600.0, 1_800.0) if rng.random() < slow_prob else rng.uniform(15.0, 45.0)
            vals.append(ms)
            h.record(ms)
        vals.sort()
        all_latencies.extend(vals)
        p99 = percentile(vals, 99)
        shard_p99s.append(p99)
        merged_hist = merged_hist.merge(h)
        print(f"    {name:16s} | n = {count:5,d} | shard p99 = {p99:7.1f} ms")

    all_latencies.sort()
    true_global_p99 = percentile(all_latencies, 99)
    naive_avg_p99 = statistics.fmean(shard_p99s)
    hist_global_p99 = merged_hist.percentile(99)

    print(f"\n    Naive average of shard p99s : {naive_avg_p99:7.1f} ms  <-- WRONG (off by {abs(naive_avg_p99 - true_global_p99):.1f} ms!)")
    print(f"    True exact global p99       : {true_global_p99:7.1f} ms")
    print(f"    Merged histogram global p99 : {hist_global_p99:7.1f} ms  <-- ACCURATE (within 1 bucket = 5 ms)")
    assert abs(hist_global_p99 - true_global_p99) <= 10.0
    assert abs(naive_avg_p99 - true_global_p99) > 200.0


def main() -> None:
    print("=== DDIA 2E Day 03: Social Timelines, Latency & Tail Percentiles ===\n")
    experiment_1_timeline_fanout()
    experiment_2_mean_vs_percentiles()
    experiment_3_tail_amplification()
    experiment_4_histogram_merging()
    print("\nAll checks passed: hybrid fan-out tames celebrities, tail percentiles expose outliers, and histogram merging aggregates accurately.")


if __name__ == "__main__":
    main()
