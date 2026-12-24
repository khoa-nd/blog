#!/usr/bin/env python3
"""DDIA 2nd Ed. — Day 01 Lab: Operational (OLTP) vs. Analytical (OLAP) & Derived Data.

Pure Python 3 standard-library experiment demonstrating:
1. A normalized OLTP System of Record (`customers`, `products`, `orders`).
2. OLTP point queries (indexed lookup by key) vs. expensive OLAP aggregations.
3. Materializing a derived analytical summary table (mini ETL pipeline) + read-through cache.
4. Derived-data staleness after a new write hits the System of Record, and reconciliation via re-sync.

Run directly:
    python3 day-01-ch01-operational-vs-analytical-and-derived-data.py
"""
import random
import sqlite3
import statistics
import time


def setup_oltp_db(num_orders: int = 50_000, seed: int = 42) -> sqlite3.Connection:
    rng = random.Random(seed)
    conn = sqlite3.connect(":memory:")
    conn.executescript(
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            region TEXT NOT NULL
        );
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            category TEXT NOT NULL,
            unit_price_cents INTEGER NOT NULL
        );
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            total_cents INTEGER NOT NULL,
            day_bucket INTEGER NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
        """
    )

    regions = ["APAC", "EU", "NA", "LATAM"]
    categories = ["electronics", "books", "groceries", "home", "apparel"]

    customers = [(cid, rng.choice(regions)) for cid in range(1, 2_001)]
    products = [(pid, rng.choice(categories), rng.randint(250, 25_000)) for pid in range(1, 201)]
    price_map = {pid: price for pid, _, price in products}

    orders = []
    for oid in range(1, num_orders + 1):
        cid = rng.randint(1, 2_000)
        pid = rng.randint(1, 200)
        qty = rng.randint(1, 5)
        orders.append((oid, cid, pid, qty, qty * price_map[pid], rng.randint(1, 365)))

    conn.executemany("INSERT INTO customers VALUES (?, ?)", customers)
    conn.executemany("INSERT INTO products VALUES (?, ?, ?)", products)
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", orders)
    conn.commit()
    return conn


def time_ms(fn, runs: int = 10) -> tuple[float, float]:
    samples = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(samples), max(samples)


def main() -> None:
    num_orders = 50_000
    print(f"=== DDIA 2E Day 01: OLTP vs. OLAP & Derived Data ({num_orders:,} orders) ===\n")
    conn = setup_oltp_db(num_orders)
    cur = conn.cursor()

    # 1. OLTP point query (indexed primary-key lookup)
    def oltp_point_query():
        cur.execute("SELECT order_id, total_cents FROM orders WHERE order_id = ?", (25_432,))
        return cur.fetchone()

    p50_pt, max_pt = time_ms(oltp_point_query, runs=50)
    print(f"[1] OLTP point lookup (by order_id PK)     : p50 = {p50_pt:.4f} ms | max = {max_pt:.4f} ms | rows scanned ~1")

    # 2. OLAP full-scan analytical join + GROUP BY directly on the OLTP database
    olap_sql = """
        SELECT c.region, p.category, COUNT(*) AS order_cnt, SUM(o.total_cents) AS revenue_cents
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN products p  ON o.product_id  = p.product_id
        GROUP BY c.region, p.category
        ORDER BY revenue_cents DESC
    """
    raw_rows = cur.execute(olap_sql).fetchall()
    p50_olap, max_olap = time_ms(lambda: cur.execute(olap_sql).fetchall(), runs=8)
    print(f"[2] OLAP scan directly on OLTP tables      : p50 = {p50_olap:.2f} ms   | max = {max_olap:.2f} ms   | rows scanned ~{num_orders:,}")

    # Verify SQLite query plan confirms full scan on orders
    plan = cur.execute("EXPLAIN QUERY PLAN " + olap_sql).fetchall()
    print(f"    Query plan root: {plan[0][-1]}")

    # 3. Mini ETL -> Materialized Derived Summary Table (simulating a Data Warehouse aggregate)
    t_etl = time.perf_counter()
    conn.execute("DROP TABLE IF EXISTS dw_region_category_revenue")
    conn.execute(
        """
        CREATE TABLE dw_region_category_revenue AS
        """ + olap_sql
    )
    conn.commit()
    etl_ms = (time.perf_counter() - t_etl) * 1000.0
    derived_rows = cur.execute("SELECT COUNT(*) FROM dw_region_category_revenue").fetchone()[0]

    def derived_query():
        return cur.execute("SELECT * FROM dw_region_category_revenue ORDER BY revenue_cents DESC").fetchall()

    p50_dw, max_dw = time_ms(derived_query, runs=50)
    speedup = p50_olap / max(p50_dw, 1e-6)
    print(f"\n[3] Mini ETL build (System of Record -> DW): {etl_ms:.2f} ms ({derived_rows} summary rows materialized)")
    print(f"    Query on derived DW summary table      : p50 = {p50_dw:.4f} ms | max = {max_dw:.4f} ms | speedup = {speedup:,.0f}x")

    # 4. Read-through cache simulation for a hot OLTP record
    cache: dict[int, tuple[int, int]] = {}
    def cached_point_lookup(oid: int):
        if oid in cache:
            return cache[oid]
        row = cur.execute("SELECT order_id, total_cents FROM orders WHERE order_id = ?", (oid,)).fetchone()
        cache[oid] = row
        return row

    _ = cached_point_lookup(25_432)  # warm cache
    p50_cache, _ = time_ms(lambda: cached_point_lookup(25_432), runs=50)
    print(f"[4] Derived read-through cache hit         : p50 = {p50_cache:.4f} ms (re-creatable from System of Record)")

    # 5. Demonstrate staleness & authoritative truth when a new write lands in the System of Record
    new_order_total = 999_900  # $9,999.00 order in APAC / electronics
    cur.execute("SELECT customer_id FROM customers WHERE region = 'APAC' LIMIT 1")
    apac_cid = cur.fetchone()[0]
    cur.execute("SELECT product_id FROM products WHERE category = 'electronics' LIMIT 1")
    elec_pid = cur.fetchone()[0]

    before_sor = cur.execute(
        """
        SELECT SUM(o.total_cents) FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN products p  ON o.product_id  = p.product_id
        WHERE c.region = 'APAC' AND p.category = 'electronics'
        """
    ).fetchone()[0]

    cur.execute(
        "INSERT INTO orders (order_id, customer_id, product_id, quantity, total_cents, day_bucket) VALUES (?, ?, ?, ?, ?, ?)",
        (num_orders + 1, apac_cid, elec_pid, 1, new_order_total, 365),
    )
    conn.commit()

    after_sor = cur.execute(
        """
        SELECT SUM(o.total_cents) FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN products p  ON o.product_id  = p.product_id
        WHERE c.region = 'APAC' AND p.category = 'electronics'
        """
    ).fetchone()[0]
    stale_dw = cur.execute(
        "SELECT revenue_cents FROM dw_region_category_revenue WHERE region = 'APAC' AND category = 'electronics'"
    ).fetchone()[0]

    print("\n[5] New $9,999.00 order written to System of Record:")
    print(f"    Before write -> SoR = ${before_sor / 100:,.2f} | DW = ${stale_dw / 100:,.2f}")
    print(f"    After write  -> SoR = ${after_sor / 100:,.2f} | DW = ${stale_dw / 100:,.2f}  <-- STALE by ${(after_sor - stale_dw) / 100:,.2f}!")

    # Re-sync derived table from authoritative System of Record
    conn.execute("DELETE FROM dw_region_category_revenue")
    conn.execute("INSERT INTO dw_region_category_revenue " + olap_sql)
    conn.commit()
    synced_dw = cur.execute(
        "SELECT revenue_cents FROM dw_region_category_revenue WHERE region = 'APAC' AND category = 'electronics'"
    ).fetchone()[0]
    print(f"    After re-ETL -> SoR = ${after_sor / 100:,.2f} | DW = ${synced_dw / 100:,.2f}  <-- IN SYNC!")

    assert synced_dw == after_sor, "Derived summary must match System of Record after ETL sync!"
    assert len(raw_rows) == derived_rows
    print("\nAll checks passed: System of Record remained authoritative and derived data reconciled cleanly.")


if __name__ == "__main__":
    main()
