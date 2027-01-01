#!/usr/bin/env python3
"""
DDIA 2nd Ed. — Day 09 Hands-On Systems Lab
Ch. 3 (pp. 101–107): Event Sourcing, CQRS & DataFrames for ML

Zero external dependencies (Python 3 standard library only).
Demonstrates:
  1. Command validation -> immutable append-only Event Log (Figure 3-8 conference domain).
  2. Three independent CQRS materialized views (Booking JSON, Organizer Dashboard, Badge Printer).
  3. Deterministic view rebuild (replay after fixing a projection bug) & strict ordering check.
  4. Crypto-shredding pattern for GDPR right-to-erasure on an immutable event log.
  5. Relational movie_ratings -> Sparse Pivot Matrix + One-Hot Genre Encoding + Cosine Rec (Figure 3-9).
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import date
from typing import Any


# =============================================================================
# PART 1: EVENT SOURCING & CQRS (CONFERENCE MANAGEMENT — FIGURE 3-8)
# =============================================================================

@dataclass(frozen=True)
class Event:
    seq: int
    event_type: str
    timestamp: str
    payload: dict[str, Any]


class KeyVault:
    """Per-customer symmetric key vault demonstrating crypto-shredding (p. 104)."""

    def __init__(self) -> None:
        self._keys: dict[int, bytes] = {}

    def get_or_create_key(self, customer_id: int) -> bytes:
        if customer_id not in self._keys:
            self._keys[customer_id] = hashlib.sha256(f"cust-key-{customer_id}".encode()).digest()
        return self._keys[customer_id]

    def encrypt_pii(self, customer_id: int, plaintext: str) -> str:
        key = self.get_or_create_key(customer_id)
        raw = plaintext.encode("utf-8")
        cipher = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
        return base64.b64encode(cipher).decode("ascii")

    def decrypt_pii(self, customer_id: int, token: str) -> str:
        key = self._keys.get(customer_id)
        if key is None:
            return "[ERASED-GDPR]"
        raw = base64.b64decode(token.encode("ascii"))
        plain = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
        return plain.decode("utf-8")

    def shred_key(self, customer_id: int) -> None:
        self._keys.pop(customer_id, None)


class EventLog:
    """Append-only, strictly ordered source of truth."""

    def __init__(self) -> None:
        self._events: list[Event] = []

    def append(self, event_type: str, timestamp: str, payload: dict[str, Any]) -> Event:
        ev = Event(seq=len(self._events) + 1, event_type=event_type, timestamp=timestamp, payload=dict(payload))
        self._events.append(ev)
        return ev

    def all_events(self) -> list[Event]:
        return list(self._events)


class ConferenceCommandHandler:
    """Validates commands BEFORE emitting facts into the event log (p. 102)."""

    def __init__(self, log: EventLog, vault: KeyVault) -> None:
        self.log = log
        self.vault = vault
        self.capacity = 0
        self.seats_booked = 0
        self.registrations_open = False
        self.active_bookings: dict[int, int] = {}  # booking_id -> num_seats

    def execute(self, command: str, timestamp: str, data: dict[str, Any]) -> tuple[bool, str]:
        if command == "create_conference":
            self.capacity = int(data["capacity"])
            self.log.append("conference_created", timestamp, data)
            return True, f"Created conference '{data['name']}' (capacity={self.capacity})"

        if command == "open_registrations":
            self.registrations_open = True
            self.log.append("registrations_opened", timestamp, data)
            return True, "Registrations opened"

        if command == "reserve_seats":
            if not self.registrations_open:
                return False, "REJECTED: registrations are not open yet"
            requested = int(data["num_seats"])
            if self.seats_booked + requested > self.capacity:
                return False, (
                    f"REJECTED: booking {data['booking_id']} asked for {requested} seats, "
                    f"but only {self.capacity - self.seats_booked} remain"
                )
            self.seats_booked += requested
            self.active_bookings[data["booking_id"]] = requested
            self.log.append("seats_reserved", timestamp, data)
            return True, f"Reserved {requested} seat(s) for booking {data['booking_id']}"

        if command == "assign_seat":
            if data["booking_id"] not in self.active_bookings:
                return False, f"REJECTED: booking {data['booking_id']} is not active"
            encrypted_name = self.vault.encrypt_pii(data["customer_id"], data["badge_name"])
            event_payload = {
                "conf_id": data["conf_id"],
                "booking_id": data["booking_id"],
                "customer_id": data["customer_id"],
                "badge_id": data["badge_id"],
                "badge_name_enc": encrypted_name,
            }
            self.log.append("seat_assigned", timestamp, event_payload)
            return True, f"Assigned badge {data['badge_id']} to booking {data['booking_id']}"

        if command == "confirm_payment":
            # Deterministic replay rule (p. 104): embed fx_rate_to_usd in the event itself!
            self.log.append("booking_payment_confirmed", timestamp, data)
            return True, f"Confirmed payment {data['paid_amount']} {data['paid_currency']} for booking {data['booking_id']}"

        if command == "cancel_booking":
            bid = data["booking_id"]
            if bid not in self.active_bookings:
                return False, f"REJECTED: booking {bid} cannot be canceled (not active)"
            freed = self.active_bookings.pop(bid)
            self.seats_booked -= freed
            self.log.append("booking_canceled", timestamp, {**data, "freed_seats": freed})
            return True, f"Canceled booking {bid} (freed {freed} seat(s))"

        return False, f"REJECTED: unknown command '{command}'"


# --- Three Independent Materialized Views (CQRS Read Models) ---

@dataclass
class BookingConfirmationView:
    """View 1: Denormalized customer booking JSON document (Figure 3-8 top right)."""
    vault: KeyVault
    conf_name: str = ""
    bookings: dict[int, dict[str, Any]] = field(default_factory=dict)

    def apply(self, ev: Event) -> None:
        p = ev.payload
        if ev.event_type == "conference_created":
            self.conf_name = p["name"]
        elif ev.event_type == "seats_reserved":
            self.bookings[p["booking_id"]] = {
                "booking_id": p["booking_id"],
                "conference_name": self.conf_name,
                "status": "reserved",
                "paid_amount": 0.0,
                "paid_currency": None,
                "unassigned_seats": p["num_seats"],
                "assigned_seats": [],
            }
        elif ev.event_type == "seat_assigned":
            b = self.bookings[p["booking_id"]]
            b["unassigned_seats"] -= 1
            b["assigned_seats"].append({
                "badge_id": p["badge_id"],
                "badge_name": self.vault.decrypt_pii(p["customer_id"], p["badge_name_enc"]),
            })
        elif ev.event_type == "booking_payment_confirmed":
            b = self.bookings[p["booking_id"]]
            b["paid_amount"] = float(p["paid_amount"])
            b["paid_currency"] = p["paid_currency"]
            b["status"] = "confirmed"
        elif ev.event_type == "booking_canceled":
            b = self.bookings[p["booking_id"]]
            b["status"] = "canceled"
            b["unassigned_seats"] = 0
            b["assigned_seats"] = []


@dataclass
class OrganizerDashboardView:
    """View 2: Organizer time-series & revenue analytics (Figure 3-8 bottom right)."""
    buggy_ignore_cancels: bool = False
    capacity: int = 0
    seats_booked: int = 0
    revenue_usd: float = 0.0
    timeline: list[tuple[str, int]] = field(default_factory=list)

    def apply(self, ev: Event) -> None:
        p = ev.payload
        if ev.event_type == "conference_created":
            self.capacity = p["capacity"]
        elif ev.event_type == "seats_reserved":
            self.seats_booked += p["num_seats"]
            self.timeline.append((ev.timestamp, self.seats_booked))
        elif ev.event_type == "booking_payment_confirmed":
            # Uses historical fx_rate_to_usd captured inside the event for deterministic replay
            self.revenue_usd += float(p["paid_amount"]) * float(p["fx_rate_to_usd"])
        elif ev.event_type == "booking_canceled":
            if not self.buggy_ignore_cancels:
                self.seats_booked -= p["freed_seats"]
                self.timeline.append((ev.timestamp, self.seats_booked))


@dataclass
class BadgePrinterView:
    """View 3: Flat print queue for attendee badges (p. 102)."""
    vault: KeyVault
    badges: dict[int, tuple[int, str]] = field(default_factory=dict)  # badge_id -> (booking_id, name)

    def apply(self, ev: Event) -> None:
        p = ev.payload
        if ev.event_type == "seat_assigned":
            name = self.vault.decrypt_pii(p["customer_id"], p["badge_name_enc"])
            self.badges[p["badge_id"]] = (p["booking_id"], name)
        elif ev.event_type == "booking_canceled":
            bid = p["booking_id"]
            self.badges = {k: v for k, v in self.badges.items() if v[0] != bid}


def run_event_sourcing_demo() -> None:
    print("=" * 72)
    print("PART 1: EVENT SOURCING & CQRS (CONFERENCE DOMAIN — FIGURE 3-8)")
    print("=" * 72)

    log = EventLog()
    vault = KeyVault()
    cmd = ConferenceCommandHandler(log, vault)

    commands = [
        ("create_conference", "2025-10-28 14:53:20", {"conf_id": 123, "name": "Data-Intensive App Developers", "capacity": 5}),
        ("open_registrations", "2025-10-30 07:03:19", {"conf_id": 123}),
        ("reserve_seats", "2025-10-30 07:06:01", {"conf_id": 123, "customer_id": 331, "num_seats": 3, "booking_id": 4001}),
        ("assign_seat", "2025-10-30 07:08:11", {"conf_id": 123, "customer_id": 331, "booking_id": 4001, "badge_id": 501, "badge_name": "Aaliyah"}),
        ("assign_seat", "2025-10-30 07:09:05", {"conf_id": 123, "customer_id": 331, "booking_id": 4001, "badge_id": 502, "badge_name": "Caleb"}),
        ("confirm_payment", "2025-10-30 07:10:42", {"conf_id": 123, "customer_id": 331, "booking_id": 4001, "paid_amount": 1497.00, "paid_currency": "USD", "fx_rate_to_usd": 1.0}),
        ("reserve_seats", "2025-10-30 09:15:00", {"conf_id": 123, "customer_id": 345, "num_seats": 2, "booking_id": 4003}),
        ("assign_seat", "2025-10-30 09:20:00", {"conf_id": 123, "customer_id": 345, "booking_id": 4003, "badge_id": 503, "badge_name": "Morgan"}),
        # Capacity is 5 (3 + 2 = 5 full) -> this command MUST be rejected before touching the log!
        ("reserve_seats", "2025-10-30 10:00:00", {"conf_id": 123, "customer_id": 399, "num_seats": 1, "booking_id": 4004}),
        # Customer 345 cancels -> frees 2 seats
        ("cancel_booking", "2025-10-31 21:52:35", {"conf_id": 123, "customer_id": 345, "booking_id": 4003}),
        # Now booking 4004 succeeds (paid in EUR with embedded historical FX rate!)
        ("reserve_seats", "2025-11-01 08:10:00", {"conf_id": 123, "customer_id": 399, "num_seats": 1, "booking_id": 4004}),
        ("confirm_payment", "2025-11-01 08:12:00", {"conf_id": 123, "customer_id": 399, "booking_id": 4004, "paid_amount": 450.00, "paid_currency": "EUR", "fx_rate_to_usd": 1.08}),
    ]

    for action, ts, data in commands:
        ok, msg = cmd.execute(action, ts, data)
        tag = "OK  " if ok else "DENY"
        print(f"  [{tag}] {msg}")

    events = log.all_events()
    print(f"\nImmutable Event Log length: {len(events)} valid facts (rejected commands never enter the log).")

    # Build 3 materialized views from the exact same event log
    booking_view = BookingConfirmationView(vault)
    buggy_dash = OrganizerDashboardView(buggy_ignore_cancels=True)
    fixed_dash = OrganizerDashboardView(buggy_ignore_cancels=False)
    badge_view = BadgePrinterView(vault)

    for ev in events:
        booking_view.apply(ev)
        buggy_dash.apply(ev)
        fixed_dash.apply(ev)
        badge_view.apply(ev)

    print("\n--- Materialized View 1: Customer Booking 4001 (JSON Read Model) ---")
    print(json.dumps(booking_view.bookings[4001], indent=2))

    print("\n--- Materialized View 2: Bug-Fix Replay Comparison ---")
    print(f"  Buggy projection (forgot cancels): seats_booked={buggy_dash.seats_booked}/{buggy_dash.capacity} (WRONG! Over capacity!)")
    print(f"  Rebuilt fixed projection (replay): seats_booked={fixed_dash.seats_booked}/{fixed_dash.capacity}, revenue=${fixed_dash.revenue_usd:,.2f} USD")

    print("\n--- Materialized View 3: Badge Printer Queue ---")
    for badge_id, (bid, name) in sorted(badge_view.badges.items()):
        print(f"  Badge #{badge_id} (booking {bid}): {name}")

    # Crypto-shredding demo (GDPR erasure without mutating the append-only log)
    vault.shred_key(331)
    replayed_after_gdpr = BookingConfirmationView(vault)
    for ev in events:
        replayed_after_gdpr.apply(ev)
    erased_names = [s["badge_name"] for s in replayed_after_gdpr.bookings[4001]["assigned_seats"]]
    print("\n--- Crypto-Shredding (GDPR Erasure for customer_id=331) ---")
    print(f"  Replayed booking 4001 badge names after key deletion: {erased_names}")
    print(f"  Immutable log still intact ({len(events)} events), revenue analytics unaffected (${fixed_dash.revenue_usd:,.2f}).")

    # Strict ordering demonstration
    print("\n--- Ordering Invariant Check (Why event order is mandatory) ---")
    try:
        bad_order = [ev for ev in events if ev.event_type == "booking_canceled"] + [
            ev for ev in events if ev.event_type == "seats_reserved"
        ]
        broken_view = BookingConfirmationView(vault)
        for ev in bad_order:
            broken_view.apply(ev)
    except KeyError as exc:
        print(f"  Out-of-order replay failed as expected: KeyError(booking_id={exc}) — cancel arrived before reserve!")


# =============================================================================
# PART 2: RELATIONAL TABLE -> SPARSE MATRIX & ONE-HOT ENCODING (FIGURE 3-9)
# =============================================================================

MOVIE_RATINGS = [
    (100, 12, 4, "2017-12-14"),
    (100, 14, 5, "2021-10-28"),
    (101, 10, 1, "2024-04-18"),
    (101, 11, 3, "2004-05-25"),
    (101, 13, 2, "2020-07-13"),
    (102, 15, 4, "2010-05-11"),
    (103, 13, 3, "2007-02-07"),
    (104, 13, 3, "2000-02-25"),
    (104, 14, 5, "2009-11-15"),
    (105, 11, 4, "2005-10-24"),
    (106, 14, 5, "2024-03-10"),
]

MOVIE_GENRES = {
    10: ["horror"],
    11: ["comedy", "drama"],
    12: ["sci-fi", "drama"],
    13: ["drama"],
    14: ["sci-fi", "comedy"],
    15: ["comedy"],
}


def cosine_similarity(vec_a: dict[int, float], vec_b: dict[int, float]) -> float:
    dot = sum(val * vec_b.get(k, 0.0) for k, val in vec_a.items())
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def run_dataframe_matrix_demo() -> None:
    print("\n" + "=" * 72)
    print("PART 2: RELATIONAL TABLE -> SPARSE MATRIX & ONE-HOT ENCODING (FIG. 3-9)")
    print("=" * 72)

    users = sorted({u for u, _, _, _ in MOVIE_RATINGS})
    movies = sorted({m for _, m, _, _ in MOVIE_RATINGS})

    # Sparse matrix representation: user_id -> {movie_id: rating}
    sparse: dict[int, dict[int, float]] = {u: {} for u in users}
    ordinals = [date.fromisoformat(d).toordinal() for _, _, _, d in MOVIE_RATINGS]
    min_ord, max_ord = min(ordinals), max(ordinals)

    for u, m, r, _ in MOVIE_RATINGS:
        sparse[u][m] = float(r)

    total_cells = len(users) * len(movies)
    nonzero = len(MOVIE_RATINGS)
    sparsity = 100.0 * (1.0 - nonzero / total_cells)

    print(f"Pivoted {len(MOVIE_RATINGS)} relational rows into {len(users)}x{len(movies)} user-movie matrix "
          f"(nonzero={nonzero}/{total_cells}, sparsity={sparsity:.1f}%):\n")
    header = "user \\ movie | " + " ".join(f"{m:>3}" for m in movies)
    print("  " + header)
    print("  " + "-" * len(header))
    for u in users:
        row_cells = " ".join(f"{int(sparse[u][m]):>3}" if m in sparse[u] else "  ." for m in movies)
        print(f"  {u:<12} | {row_cells}")

    # One-hot encoding of movie genres (multi-label safe, p. 106)
    vocab = sorted({g for gs in MOVIE_GENRES.values() for g in gs})
    print("\nOne-Hot Genre Feature Matrix (movies x genres):")
    print("  movie | " + " ".join(f"{g:>7}" for g in vocab))
    for m in movies:
        vec = [1 if g in MOVIE_GENRES[m] else 0 for g in vocab]
        print(f"  {m:<5} | " + " ".join(f"{v:>7}" for v in vec))

    # Date scaling to [0.0, 1.0] (p. 106)
    sample_dates = [(u, m, d, (date.fromisoformat(d).toordinal() - min_ord) / (max_ord - min_ord))
                    for u, m, _, d in MOVIE_RATINGS[:3]]
    print("\nScaled Date Features [0.0 = oldest, 1.0 = newest]:")
    for u, m, d, scaled in sample_dates:
        print(f"  user={u}, movie={m}, date={d} -> {scaled:.3f}")

    # Linear-algebra style collaborative recommendation for user 100
    target = 100
    sims = [
        (other, cosine_similarity(sparse[target], sparse[other]),
         [m for m in sparse[other] if m not in sparse[target]])
        for other in users if other != target
    ]
    sims.sort(key=lambda x: x[1], reverse=True)
    best_neighbor, best_sim, recs = next((s for s in sims if s[2]), sims[0])
    print(f"\nBest neighbor with unseen movies for user {target}: user {best_neighbor} (cosine={best_sim:.3f}) -> recommend movie(s) {recs}")


if __name__ == "__main__":
    run_event_sourcing_demo()
    run_dataframe_matrix_demo()
