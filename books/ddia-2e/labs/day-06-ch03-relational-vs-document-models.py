#!/usr/bin/env python3
"""
DDIA 2nd Ed. — Day 06 Hands-On Systems Lab
Chapter 3 (pp. 65-83): Relational vs. Document Models & Analytics Schemas

Zero-dependency Python 3 lab (stdlib only: sqlite3, json, random, time) that
benchmarks the three core data-modeling trade-offs from Chapter 3:
  1. 1:Few Locality vs. Relational Shredding & the ORM N+1 Query Trap
  2. Many-to-Many Update Fan-Out: Normalized Entity vs. Denormalized JSON
  3. Analytics Schemas: Star Schema vs. One Big Table (OBT)
"""

import json
import random
import sqlite3
import time


def setup_oltp_db(num_users: int = 1500, num_orgs: int = 40) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE regions (
            region_id TEXT PRIMARY KEY,
            region_name TEXT NOT NULL
        );
        CREATE TABLE organizations (
            org_id INTEGER PRIMARY KEY,
            org_name TEXT NOT NULL,
            logo_url TEXT NOT NULL
        );
        CREATE TABLE users (
            user_id INTEGER PRIMARY KEY,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            headline TEXT NOT NULL,
            region_id TEXT NOT NULL REFERENCES regions(region_id)
        );
        CREATE TABLE positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(user_id),
            org_id INTEGER NOT NULL REFERENCES organizations(org_id),
            job_title TEXT NOT NULL,
            start_year INTEGER NOT NULL,
            end_year INTEGER
        );
        CREATE TABLE education (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(user_id),
            school_name TEXT NOT NULL,
            start_year INTEGER NOT NULL,
            end_year INTEGER NOT NULL
        );
        CREATE INDEX idx_positions_user ON positions(user_id);
        CREATE INDEX idx_positions_org  ON positions(org_id);
        CREATE INDEX idx_education_user ON education(user_id);

        CREATE TABLE profiles_doc (
            user_id INTEGER PRIMARY KEY,
            doc_json TEXT NOT NULL
        );
        """
    )

    rng = random.Random(42)
    regions = [(f"us:{i}", f"Metro Region {i}, USA") for i in range(1, 21)]
    cur.executemany("INSERT INTO regions VALUES (?, ?)", regions)

    orgs = [
        (i, f"Org_{i:02d} Corp", f"https://cdn.example.com/logos/org_{i:02d}_v1.png")
        for i in range(1, num_orgs + 1)
    ]
    cur.executemany("INSERT INTO organizations VALUES (?, ?, ?)", orgs)
    org_map = {oid: (name, logo) for oid, name, logo in orgs}
    region_map = dict(regions)

    titles = ["Engineer", "Staff Engineer", "Product Manager", "Architect", "Director"]
    schools = ["MIT", "Stanford", "CMU", "UC Berkeley", "Harvard", "Columbia"]

    users_rows, pos_rows, edu_rows, doc_rows = [], [], [], []
    for uid in range(1, num_users + 1):
        rid = f"us:{rng.randint(1, 20)}"
        fname, lname = f"User{uid}", f"Last{uid}"
        headline = f"Building reliable data systems #{uid}"
        users_rows.append((uid, fname, lname, headline, rid))

        u_positions = []
        chosen_orgs = rng.sample(range(1, num_orgs + 1), k=4)
        for idx, oid in enumerate(chosen_orgs):
            title = rng.choice(titles)
            s_yr = 2012 + idx * 3
            e_yr = s_yr + 2
            pos_rows.append((uid, oid, title, s_yr, e_yr))
            oname, ologo = org_map[oid]
            u_positions.append(
                {
                    "org_id": oid,
                    "organization": oname,
                    "logo_url": ologo,
                    "job_title": title,
                    "start": s_yr,
                    "end": e_yr,
                }
            )

        u_edu = []
        for idx in range(2):
            school = rng.choice(schools)
            s_yr = 2004 + idx * 4
            e_yr = s_yr + 3
            edu_rows.append((uid, school, s_yr, e_yr))
            u_edu.append({"school_name": school, "start": s_yr, "end": e_yr})

        doc = {
            "user_id": uid,
            "first_name": fname,
            "last_name": lname,
            "headline": headline,
            "region_id": rid,
            "region_name": region_map[rid],
            "positions": u_positions,
            "education": u_edu,
        }
        doc_rows.append((uid, json.dumps(doc)))

    cur.executemany("INSERT INTO users VALUES (?, ?, ?, ?, ?)", users_rows)
    cur.executemany(
        "INSERT INTO positions (user_id, org_id, job_title, start_year, end_year) "
        "VALUES (?, ?, ?, ?, ?)",
        pos_rows,
    )
    cur.executemany(
        "INSERT INTO education (user_id, school_name, start_year, end_year) "
        "VALUES (?, ?, ?, ?)",
        edu_rows,
    )
    cur.executemany("INSERT INTO profiles_doc VALUES (?, ?)", doc_rows)
    conn.commit()
    return conn


def exp1_read_locality_vs_n_plus_1(conn: sqlite3.Connection, sample_ids: list[int]) -> None:
    cur = conn.cursor()

    # Strategy A: Document model (single PK fetch per profile)
    t0 = time.perf_counter()
    doc_queries = 0
    for uid in sample_ids:
        row = cur.execute("SELECT doc_json FROM profiles_doc WHERE user_id = ?", (uid,)).fetchone()
        _ = json.loads(row[0])
        doc_queries += 1
    t_doc = (time.perf_counter() - t0) * 1000

    # Strategy B: Relational batched IN-clause eager loading (3 queries total for batch)
    t0 = time.perf_counter()
    placeholders = ",".join("?" for _ in sample_ids)
    users = cur.execute(
        f"SELECT u.user_id, u.first_name, u.last_name, r.region_name "
        f"FROM users u JOIN regions r ON u.region_id = r.region_id "
        f"WHERE u.user_id IN ({placeholders})",
        sample_ids,
    ).fetchall()
    positions = cur.execute(
        f"SELECT p.user_id, p.job_title, o.org_name, o.logo_url "
        f"FROM positions p JOIN organizations o ON p.org_id = o.org_id "
        f"WHERE p.user_id IN ({placeholders})",
        sample_ids,
    ).fetchall()
    edus = cur.execute(
        f"SELECT user_id, school_name, start_year, end_year "
        f"FROM education WHERE user_id IN ({placeholders})",
        sample_ids,
    ).fetchall()
    t_batch = (time.perf_counter() - t0) * 1000
    batch_queries = 3

    # Strategy C: Naive ORM N+1 pattern (1 query per user + per child table + per org lookup)
    t0 = time.perf_counter()
    n1_queries = 0
    for uid in sample_ids:
        u = cur.execute("SELECT user_id, region_id FROM users WHERE user_id = ?", (uid,)).fetchone()
        _ = cur.execute("SELECT region_name FROM regions WHERE region_id = ?", (u[1],)).fetchone()
        p_list = cur.execute("SELECT org_id, job_title FROM positions WHERE user_id = ?", (uid,)).fetchall()
        for oid, _title in p_list:
            _ = cur.execute("SELECT org_name, logo_url FROM organizations WHERE org_id = ?", (oid,)).fetchone()
            n1_queries += 1
        _ = cur.execute("SELECT school_name FROM education WHERE user_id = ?", (uid,)).fetchall()
        n1_queries += 4
    t_n1 = (time.perf_counter() - t0) * 1000

    print("\n[Experiment 1] Fetching 300 Full Profiles (1:Few Tree Locality vs. ORM N+1)")
    print(f"  {'Strategy':<36} {'SQL Queries':>12} {'Elapsed (ms)':>14} {'Rows Read':>11}")
    print("  " + "-" * 77)
    print(f"  {'Document PK Lookup (1 blob/user)':<36} {doc_queries:>12} {t_doc:>14.2f} {len(sample_ids):>11}")
    print(f"  {'Relational Eager Batch (3 JOINs)':<36} {batch_queries:>12} {t_batch:>14.2f} {len(users)+len(positions)+len(edus):>11}")
    print(f"  {'Naive ORM N+1 (per-row lookups)':<36} {n1_queries:>12} {t_n1:>14.2f} {'~2,400':>11}")


def exp2_m2m_update_fanout(conn: sqlite3.Connection, target_org_id: int = 7) -> None:
    cur = conn.cursor()
    new_name = "Org_07 Global Holdings"
    new_logo = "https://cdn.example.com/logos/org_07_v2.png"

    # Normalized: update 1 row in organizations
    t0 = time.perf_counter()
    cur.execute(
        "UPDATE organizations SET org_name = ?, logo_url = ? WHERE org_id = ?",
        (new_name, new_logo, target_org_id),
    )
    conn.commit()
    t_norm = (time.perf_counter() - t0) * 1000
    norm_rows_written = cur.rowcount

    # Denormalized JSON: scan & rewrite every user document referencing org_id
    t0 = time.perf_counter()
    docs_scanned = 0
    docs_rewritten = 0
    bytes_rewritten = 0
    rows = cur.execute("SELECT user_id, doc_json FROM profiles_doc").fetchall()
    for uid, raw in rows:
        docs_scanned += 1
        doc = json.loads(raw)
        changed = False
        for pos in doc["positions"]:
            if pos["org_id"] == target_org_id:
                pos["organization"] = new_name
                pos["logo_url"] = new_logo
                changed = True
        if changed:
            updated_raw = json.dumps(doc)
            cur.execute("UPDATE profiles_doc SET doc_json = ? WHERE user_id = ?", (updated_raw, uid))
            docs_rewritten += 1
            bytes_rewritten += len(updated_raw)
    conn.commit()
    t_denorm = (time.perf_counter() - t0) * 1000

    # Bidirectional query check: "Who worked at Org 7?"
    t0 = time.perf_counter()
    norm_alumni = cur.execute(
        "SELECT u.user_id, u.first_name FROM positions p "
        "JOIN users u ON p.user_id = u.user_id WHERE p.org_id = ?",
        (target_org_id,),
    ).fetchall()
    t_rev_norm = (time.perf_counter() - t0) * 1000

    print("\n[Experiment 2] Many-to-Many Org Rebrand Fan-Out (Update Org #7 Name + Logo)")
    print(f"  Normalized UPDATE:   {norm_rows_written:>4} row written  | {t_norm:>6.2f} ms | 0 stale copies possible")
    print(
        f"  Denormalized JSON:   {docs_rewritten:>4} docs rewritten | {t_denorm:>6.2f} ms | "
        f"scanned {docs_scanned} docs, rewrote {bytes_rewritten/1024:.1f} kB"
    )
    print(
        f"  Reverse M:N lookup ('alumni of Org #7'): {len(norm_alumni)} users found in "
        f"{t_rev_norm:.2f} ms via idx_positions_org"
    )


def exp3_star_vs_obt_analytics(num_facts: int = 20000) -> None:
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE dim_product (
            product_sk INTEGER PRIMARY KEY,
            sku TEXT, brand TEXT, category TEXT
        );
        CREATE TABLE dim_store (
            store_sk INTEGER PRIMARY KEY,
            state TEXT, city TEXT
        );
        CREATE TABLE dim_date (
            date_key INTEGER PRIMARY KEY,
            year INT, month TEXT, is_holiday INT
        );
        CREATE TABLE fact_sales (
            sale_id INTEGER PRIMARY KEY,
            date_key INT, product_sk INT, store_sk INT,
            qty INT, net_price REAL
        );
        CREATE TABLE obt_sales (
            sale_id INTEGER PRIMARY KEY,
            date_key INT, year INT, month TEXT, is_holiday INT,
            product_sk INT, sku TEXT, brand TEXT, category TEXT,
            store_sk INT, state TEXT, city TEXT,
            qty INT, net_price REAL
        );
        """
    )

    rng = random.Random(7)
    categories = ["Fresh Fruit", "Dairy", "Bakery", "Pet Supplies", "Beverages"]
    brands = ["Freshmax", "Aquatech", "Dealicious", "SunHarvest", "NorthStar"]
    products = [(i, f"SKU{i:04d}", rng.choice(brands), rng.choice(categories)) for i in range(1, 101)]
    stores = [(i, rng.choice(["WA", "CA", "OR", "NY"]), f"City_{i}") for i in range(1, 26)]
    dates = [(260101 + d, 2026, "Jan", 1 if d in (0, 18) else 0) for d in range(31)]

    cur.executemany("INSERT INTO dim_product VALUES (?, ?, ?, ?)", products)
    cur.executemany("INSERT INTO dim_store VALUES (?, ?, ?)", stores)
    cur.executemany("INSERT INTO dim_date VALUES (?, ?, ?, ?)", dates)

    prod_map = {p[0]: p for p in products}
    store_map = {s[0]: s for s in stores}
    date_map = {d[0]: d for d in dates}

    fact_rows, obt_rows = [], []
    for sid in range(1, num_facts + 1):
        dk = rng.choice(dates)[0]
        psk = rng.randint(1, 100)
        ssk = rng.randint(1, 25)
        qty = rng.randint(1, 5)
        price = round(rng.uniform(1.5, 25.0), 2)
        fact_rows.append((sid, dk, psk, ssk, qty, price))
        _, yr, mo, hol = date_map[dk]
        _, sku, brand, cat = prod_map[psk]
        _, st, city = store_map[ssk]
        obt_rows.append((sid, dk, yr, mo, hol, psk, sku, brand, cat, ssk, st, city, qty, price))

    cur.executemany("INSERT INTO fact_sales VALUES (?, ?, ?, ?, ?, ?)", fact_rows)
    cur.executemany(
        "INSERT INTO obt_sales VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", obt_rows
    )
    conn.commit()

    # Benchmark holiday category revenue query on Star Schema (3-way join) vs. OBT (0 joins)
    t0 = time.perf_counter()
    star_res = cur.execute(
        """
        SELECT p.category, s.state, ROUND(SUM(f.qty * f.net_price), 2) AS rev
        FROM fact_sales f
        JOIN dim_product p ON f.product_sk = p.product_sk
        JOIN dim_store s   ON f.store_sk   = s.store_sk
        JOIN dim_date d    ON f.date_key   = d.date_key
        WHERE d.is_holiday = 1
        GROUP BY p.category, s.state
        ORDER BY rev DESC
        """
    ).fetchall()
    t_star = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    obt_res = cur.execute(
        """
        SELECT category, state, ROUND(SUM(qty * net_price), 2) AS rev
        FROM obt_sales
        WHERE is_holiday = 1
        GROUP BY category, state
        ORDER BY rev DESC
        """
    ).fetchall()
    t_obt = (time.perf_counter() - t0) * 1000

    assert star_res == obt_res, "Star and OBT query results must match exactly!"

    # Estimate serialized payload size (bytes) for storage overhead comparison
    star_bytes = sum(len(str(r)) for r in fact_rows) + sum(
        len(str(r)) for r in products + stores + dates
    )
    obt_bytes = sum(len(str(r)) for r in obt_rows)

    print(f"\n[Experiment 3] Analytics Warehouse: Star Schema vs. One Big Table ({num_facts:,} sales)")
    print(f"  Star Schema (3 JOINs): {t_star:>6.2f} ms | Approx. footprint: {star_bytes/1024:>6.1f} kB")
    print(f"  One Big Table (0 JOIN):{t_obt:>6.2f} ms | Approx. footprint: {obt_bytes/1024:>6.1f} kB ({obt_bytes/star_bytes:.2f}x size)")
    print(f"  Top Holiday Bucket:    {star_res[0][0]} in {star_res[0][1]} = ${star_res[0][2]:,.2f}")


def main() -> None:
    print("=" * 79)
    print("DDIA 2nd Ed. Day 06 Lab — Relational vs. Document Models & Analytics Schemas")
    print("=" * 79)

    conn = setup_oltp_db(num_users=1500, num_orgs=40)
    sample_ids = list(range(1, 301))

    exp1_read_locality_vs_n_plus_1(conn, sample_ids)
    exp2_m2m_update_fanout(conn, target_org_id=7)
    exp3_star_vs_obt_analytics(num_facts=20000)

    print("\nFirst-Principles Takeaway:")
    print("  1. Nesting wins for self-contained 1:few trees read as a whole (locality).")
    print("  2. Normalizing wins when entities are shared (M:1, M:N) or mutate frequently.")
    print("  3. Analytics denormalizes safely (Star -> OBT) because historical facts rarely mutate.")


if __name__ == "__main__":
    main()
