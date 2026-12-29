#!/usr/bin/env python3
"""
DDIA 2nd Ed. — Day 07 Systems Lab (Ch. 3, pp. 84–92)
Property Graphs, Cypher-Style Traversals & SQL WITH RECURSIVE

Demonstrates three core graph-query trade-offs using only the Python 3 stdlib:
  1. Modeling Figure 3-6 (Lucy & Alain) in relational vertices/edges tables
     and running Example 3-6's SQL WITH RECURSIVE query.
  2. Comparing indexed vs. unindexed SQL WITH RECURSIVE against in-memory
     adjacency-list BFS traversal as path depth grows.
  3. Comparing query plans (People-first forward scan vs. Location-first
     backward traversal) plus cycle-safety with UNION vs. visited sets.
"""

from collections import defaultdict, deque
import json
import random
import sqlite3
import time


class PropertyGraph:
    """Minimal in-memory labeled property graph with forward & reverse adjacency lists."""

    def __init__(self) -> None:
        self.vertices: dict[int, dict] = {}
        self.out_edges: dict[int, list[tuple[str, int]]] = defaultdict(list)
        self.in_edges: dict[int, list[tuple[str, int]]] = defaultdict(list)
        self.by_label: dict[str, list[int]] = defaultdict(list)
        self.name_index: dict[tuple[str, str], list[int]] = defaultdict(list)

    def add_vertex(self, vid: int, label: str, props: dict) -> None:
        self.vertices[vid] = {"id": vid, "label": label, "props": props}
        self.by_label[label].append(vid)
        if "name" in props:
            self.name_index[(label, props["name"])].append(vid)

    def add_edge(self, tail: int, label: str, head: int) -> None:
        self.out_edges[tail].append((label, head))
        self.in_edges[head].append((label, tail))

    def traverse(self, start_ids: list[int], edge_label: str, direction: str = "in") -> tuple[set[int], int]:
        """BFS variable-length traversal (*0..) with cycle protection; returns (reached, edges_scanned)."""
        adj = self.in_edges if direction == "in" else self.out_edges
        visited = set(start_ids)
        queue = deque(start_ids)
        edges_scanned = 0
        while queue:
            curr = queue.popleft()
            for lbl, nxt in adj.get(curr, ()):
                edges_scanned += 1
                if lbl == edge_label and nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        return visited, edges_scanned


def build_figure_3_6() -> tuple[sqlite3.Connection, PropertyGraph]:
    """Populate both SQLite (Example 3-3 schema) and PropertyGraph with Figure 3-6."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(
        """
        CREATE TABLE vertices (
            vertex_id  INTEGER PRIMARY KEY,
            label      TEXT NOT NULL,
            properties TEXT NOT NULL
        );
        CREATE TABLE edges (
            edge_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            tail_vertex INTEGER REFERENCES vertices(vertex_id),
            head_vertex INTEGER REFERENCES vertices(vertex_id),
            label       TEXT NOT NULL,
            properties  TEXT NOT NULL DEFAULT '{}'
        );
        CREATE INDEX edges_tails ON edges(tail_vertex);
        CREATE INDEX edges_heads ON edges(head_vertex);
        """
    )

    vertices = [
        (1, "Location", {"name": "North America", "type": "continent"}),
        (2, "Location", {"name": "United States", "type": "country"}),
        (3, "Location", {"name": "Idaho", "type": "state", "abbreviation": "ID"}),
        (4, "Location", {"name": "Europe", "type": "continent"}),
        (5, "Location", {"name": "United Kingdom", "type": "country"}),
        (6, "Location", {"name": "England", "type": "country"}),
        (7, "Location", {"name": "London", "type": "city"}),
        (8, "Location", {"name": "France", "type": "country"}),
        (9, "Location", {"name": "Normandy", "name_fr": "Normandie", "type": "région"}),
        (10, "Location", {"name": "Manche", "type": "département"}),
        (11, "Location", {"name": "Saint-Lô", "type": "city"}),
        (12, "Person", {"name": "Lucy"}),
        (13, "Person", {"name": "Alain"}),
        # Extra nodes showing irregular regional depth & non-matching emigrants
        (14, "Location", {"name": "Washington", "type": "state"}),
        (15, "Location", {"name": "Seattle", "type": "city"}),
        (16, "Location", {"name": "Germany", "type": "country"}),
        (17, "Location", {"name": "Berlin", "type": "city"}),
        (18, "Person", {"name": "Maya"}),
    ]
    edges = [
        (2, "within", 1),   # United States -> North America
        (3, "within", 2),   # Idaho -> United States
        (5, "within", 4),   # United Kingdom -> Europe
        (6, "within", 5),   # England -> United Kingdom
        (7, "within", 6),   # London -> England
        (8, "within", 4),   # France -> Europe
        (9, "within", 8),   # Normandy -> France
        (10, "within", 9),  # Manche -> Normandy
        (11, "within", 10), # Saint-Lô -> Manche
        (12, "born_in", 3), # Lucy -> Idaho (state granularity!)
        (12, "lives_in", 7),# Lucy -> London (city granularity!)
        (12, "married", 13),# Lucy <-> Alain
        (13, "married", 12),
        (13, "born_in", 11),# Alain -> Saint-Lô (4 hops to Europe)
        (13, "lives_in", 7),# Alain -> London (3 hops to Europe)
        (14, "within", 2),  # Washington -> United States
        (15, "within", 14), # Seattle -> Washington
        (16, "within", 4),  # Germany -> Europe
        (17, "within", 16), # Berlin -> Germany
        (18, "born_in", 15),# Maya -> Seattle (2 hops to USA)
        (18, "lives_in", 17)# Maya -> Berlin (2 hops to Europe)
    ]

    pg = PropertyGraph()
    for vid, lbl, props in vertices:
        conn.execute("INSERT INTO vertices VALUES (?, ?, ?)", (vid, lbl, json.dumps(props)))
        pg.add_vertex(vid, lbl, props)
    for tail, lbl, head in edges:
        conn.execute("INSERT INTO edges (tail_vertex, head_vertex, label) VALUES (?, ?, ?)", (tail, head, lbl))
        pg.add_edge(tail, lbl, head)
    conn.commit()
    return conn, pg


EXAMPLE_3_6_SQL = """
WITH RECURSIVE
in_usa(vertex_id) AS (
    SELECT vertex_id FROM vertices
    WHERE label = 'Location' AND json_extract(properties, '$.name') = 'United States'
    UNION
    SELECT edges.tail_vertex FROM edges
    JOIN in_usa ON edges.head_vertex = in_usa.vertex_id
    WHERE edges.label = 'within'
),
in_europe(vertex_id) AS (
    SELECT vertex_id FROM vertices
    WHERE label = 'Location' AND json_extract(properties, '$.name') = 'Europe'
    UNION
    SELECT edges.tail_vertex FROM edges
    JOIN in_europe ON edges.head_vertex = in_europe.vertex_id
    WHERE edges.label = 'within'
),
born_in_usa(vertex_id) AS (
    SELECT edges.tail_vertex FROM edges
    JOIN in_usa ON edges.head_vertex = in_usa.vertex_id
    WHERE edges.label = 'born_in'
),
lives_in_europe(vertex_id) AS (
    SELECT edges.tail_vertex FROM edges
    JOIN in_europe ON edges.head_vertex = in_europe.vertex_id
    WHERE edges.label = 'lives_in'
)
SELECT json_extract(vertices.properties, '$.name')
FROM vertices
JOIN born_in_usa     ON vertices.vertex_id = born_in_usa.vertex_id
JOIN lives_in_europe ON vertices.vertex_id = lives_in_europe.vertex_id
ORDER BY 1;
"""


def cypher_emigrants_backward(pg: PropertyGraph, origin: str, dest: str) -> tuple[list[str], int]:
    """Plan B (p. 90): Start from indexed Location vertices and walk incoming edges backward."""
    origin_roots = pg.name_index[("Location", origin)]
    dest_roots = pg.name_index[("Location", dest)]
    in_origin, c1 = pg.traverse(origin_roots, "within", direction="in")
    in_dest, c2 = pg.traverse(dest_roots, "within", direction="in")
    born = set()
    c3 = 0
    for loc in in_origin:
        for lbl, tail in pg.in_edges.get(loc, ()):
            c3 += 1
            if lbl == "born_in":
                born.add(tail)
    matches = []
    c4 = 0
    for loc in in_dest:
        for lbl, tail in pg.in_edges.get(loc, ()):
            c4 += 1
            if lbl == "lives_in" and tail in born:
                matches.append(pg.vertices[tail]["props"]["name"])
    return sorted(matches), c1 + c2 + c3 + c4


def cypher_emigrants_forward(pg: PropertyGraph, origin: str, dest: str) -> tuple[list[str], int]:
    """Plan A (p. 89): Scan every Person vertex and walk outgoing WITHIN chains upward."""
    matches = []
    edges_scanned = 0
    for pid in pg.by_label["Person"]:
        born_locs = []
        live_locs = []
        for lbl, head in pg.out_edges.get(pid, ()):
            edges_scanned += 1
            if lbl == "born_in":
                born_locs.append(head)
            elif lbl == "lives_in":
                live_locs.append(head)
        anc_born, c1 = pg.traverse(born_locs, "within", direction="out")
        anc_live, c2 = pg.traverse(live_locs, "within", direction="out")
        edges_scanned += c1 + c2
        in_origin = any(pg.vertices[v]["props"].get("name") == origin for v in anc_born)
        in_dest = any(pg.vertices[v]["props"].get("name") == dest for v in anc_live)
        if in_origin and in_dest:
            matches.append(pg.vertices[pid]["props"]["name"])
    return sorted(matches), edges_scanned


def benchmark_scale() -> None:
    """Compare indexed SQL CTE, unindexed SQL CTE, and adjacency-list plans on 3,000 people."""
    rng = random.Random(42)
    conn_idx = sqlite3.connect(":memory:")
    conn_raw = sqlite3.connect(":memory:")
    for c, with_idx in ((conn_idx, True), (conn_raw, False)):
        c.executescript(
            """
            CREATE TABLE vertices (vertex_id INTEGER PRIMARY KEY, label TEXT, properties TEXT);
            CREATE TABLE edges (edge_id INTEGER PRIMARY KEY AUTOINCREMENT, tail_vertex INTEGER, head_vertex INTEGER, label TEXT);
            """
        )
        if with_idx:
            c.executescript(
                """
                CREATE INDEX edges_heads ON edges(head_vertex, label);
                CREATE INDEX edges_tails ON edges(tail_vertex, label);
                """
            )

    pg = PropertyGraph()
    v_rows = []
    e_rows = []
    vid = 1

    # 10 continents/countries, each with a 4-level hierarchy of 50 leaf cities
    roots = ["United States", "Europe", "Asia", "South America", "Africa", "Oceania", "Canada", "Mexico", "India", "Japan"]
    leaves_by_root: dict[str, list[int]] = {}
    for root_name in roots:
        root_id = vid
        vid += 1
        v_rows.append((root_id, "Location", json.dumps({"name": root_name, "type": "region_root"})))
        pg.add_vertex(root_id, "Location", {"name": root_name})
        leaves = []
        for s in range(5):
            state_id = vid
            vid += 1
            v_rows.append((state_id, "Location", json.dumps({"name": f"{root_name}-S{s}"})))
            pg.add_vertex(state_id, "Location", {"name": f"{root_name}-S{s}"})
            e_rows.append((state_id, root_id, "within"))
            pg.add_edge(state_id, "within", root_id)
            for d in range(2):
                dist_id = vid
                vid += 1
                v_rows.append((dist_id, "Location", json.dumps({"name": f"{root_name}-S{s}-D{d}"})))
                pg.add_vertex(dist_id, "Location", {"name": f"{root_name}-S{s}-D{d}"})
                e_rows.append((dist_id, state_id, "within"))
                pg.add_edge(dist_id, "within", state_id)
                for c_i in range(5):
                    city_id = vid
                    vid += 1
                    v_rows.append((city_id, "Location", json.dumps({"name": f"{root_name}-C{s}_{d}_{c_i}"})))
                    pg.add_vertex(city_id, "Location", {"name": f"{root_name}-C{s}_{d}_{c_i}"})
                    e_rows.append((city_id, dist_id, "within"))
                    pg.add_edge(city_id, "within", dist_id)
                    leaves.append(city_id)
        leaves_by_root[root_name] = leaves

    # 3,000 people distributed across all 10 regions (only ~1% born in USA & living in Europe)
    for p in range(3000):
        pid = vid
        vid += 1
        pname = f"Person_{p:04d}"
        v_rows.append((pid, "Person", json.dumps({"name": pname})))
        pg.add_vertex(pid, "Person", {"name": pname})
        b_root = rng.choice(roots)
        l_root = rng.choice(roots)
        b_city = rng.choice(leaves_by_root[b_root])
        l_city = rng.choice(leaves_by_root[l_root])
        e_rows.append((pid, b_city, "born_in"))
        e_rows.append((pid, l_city, "lives_in"))
        pg.add_edge(pid, "born_in", b_city)
        pg.add_edge(pid, "lives_in", l_city)

    for c in (conn_idx, conn_raw):
        c.executemany("INSERT INTO vertices VALUES (?, ?, ?)", v_rows)
        c.executemany("INSERT INTO edges (tail_vertex, head_vertex, label) VALUES (?, ?, ?)", e_rows)
        c.commit()

    def bench(fn, runs: int = 5):
        best = float("inf")
        out = None
        for _ in range(runs):
            t0 = time.perf_counter()
            out = fn()
            best = min(best, (time.perf_counter() - t0) * 1000)
        return out, best

    res_raw, t_raw = bench(lambda: [r[0] for r in conn_raw.execute(EXAMPLE_3_6_SQL).fetchall()], runs=3)
    res_idx, t_idx = bench(lambda: [r[0] for r in conn_idx.execute(EXAMPLE_3_6_SQL).fetchall()], runs=10)
    (res_fwd, edges_fwd), t_fwd = bench(lambda: cypher_emigrants_forward(pg, "United States", "Europe"), runs=10)
    (res_bwd, edges_bwd), t_bwd = bench(lambda: cypher_emigrants_backward(pg, "United States", "Europe"), runs=10)

    assert res_raw == res_idx == res_fwd == res_bwd
    print(f"Dataset: {len(v_rows):,} vertices, {len(e_rows):,} edges | Matches found: {len(res_idx)}")
    print(f"  1. SQL WITH RECURSIVE (no edge indexes):    {t_raw:7.2f} ms")
    print(f"  2. SQL WITH RECURSIVE (tail/head indexed):  {t_idx:7.2f} ms  ({t_raw / max(t_idx, 1e-6):.1f}x faster)")
    print(f"  3. Graph Forward Plan (scan all people):    {t_fwd:7.2f} ms  ({edges_fwd:,} edges inspected)")
    print(f"  4. Graph Backward Plan (index -> within*):  {t_bwd:7.2f} ms  ({edges_bwd:,} edges inspected, {edges_fwd / edges_bwd:.1f}x fewer)")


def demonstrate_cycle_safety() -> None:
    """Show why UNION (deduplicating set) terminates on cyclic graphs where UNION ALL loops forever."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(
        """
        CREATE TABLE e(tail TEXT, head TEXT);
        INSERT INTO e VALUES ('A','B'), ('B','C'), ('C','A'), ('C','D');
        """
    )
    rows = conn.execute(
        """
        WITH RECURSIVE reach(node) AS (
            SELECT 'A'
            UNION
            SELECT e.head FROM e JOIN reach ON e.tail = reach.node
        )
        SELECT node FROM reach ORDER BY node;
        """
    ).fetchall()
    print("Cyclic graph A->B->C->A, C->D | UNION terminates cleanly:", [r[0] for r in rows])


def main() -> None:
    print("=== 1. DDIA Figure 3-6: US -> Europe Emigrants ===")
    conn, pg = build_figure_3_6()
    sql_res = [r[0] for r in conn.execute(EXAMPLE_3_6_SQL).fetchall()]
    bwd_res, bwd_edges = cypher_emigrants_backward(pg, "United States", "Europe")
    fwd_res, fwd_edges = cypher_emigrants_forward(pg, "United States", "Europe")
    assert sql_res == bwd_res == fwd_res == ["Lucy", "Maya"]
    print(f"  SQL WITH RECURSIVE (31 lines): {sql_res}")
    print(f"  Cypher Backward Plan:          {bwd_res} ({bwd_edges} edges scanned)")
    print(f"  Cypher Forward Plan:           {fwd_res} ({fwd_edges} edges scanned)")

    print("\n=== 2. Scale & Query Plan Selectivity (3,000 People, 4-Hop Hierarchy) ===")
    benchmark_scale()

    print("\n=== 3. Cycle Handling in Recursive Traversal ===")
    demonstrate_cycle_safety()


if __name__ == "__main__":
    main()
