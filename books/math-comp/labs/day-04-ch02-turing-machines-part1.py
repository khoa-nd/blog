#!/usr/bin/env python3
"""
Day 04 Hands-On Lab: Hilbert's Dream, Gödel & Turing Machines
Companion to Avi Wigderson's *Mathematics and Computation* (Ch. 2, Part 1, pp. 11–13).

Three experiments (standard library only):
  1. Build a minimalist Turing Machine simulator (tape + head + finite transition table)
     and trace it deciding the non-regular language { 0^n 1^n }.
  2. Representation matters (Wigderson p. 13-14): compare Unary vs. Binary encoding
     when incrementing an integer N on a Turing tape — see why positional encoding
     gives exponential savings in tape length and steps!
  3. Discrete encoding of continuous/structural math objects: serialize a knot/graph
     object into a finite tape string, echoing why every textbook and Turing machine
     reduces mathematical structures to finite symbol sequences.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Transition:
    write: str
    move: str  # 'L', 'R', or 'S'
    next_state: str


class TuringMachine:
    """Single-tape deterministic Turing machine."""

    def __init__(
        self,
        transitions: dict[tuple[str, str], Transition],
        start_state: str = "q0",
        accept_states: set[str] | None = None,
        reject_states: set[str] | None = None,
        blank: str = "_",
    ) -> None:
        self.transitions = transitions
        self.start_state = start_state
        self.accept_states = accept_states or {"ACCEPT"}
        self.reject_states = reject_states or {"REJECT"}
        self.blank = blank

    def run(
        self, input_str: str, max_steps: int = 2000, trace: bool = False
    ) -> tuple[str, str, int]:
        tape: dict[int, str] = {i: ch for i, ch in enumerate(input_str)}
        head = 0
        state = self.start_state
        steps = 0

        while state not in self.accept_states and state not in self.reject_states:
            if steps >= max_steps:
                return "TIMEOUT", self._render_tape(tape), steps

            symbol = tape.get(head, self.blank)
            if trace:
                print(
                    f"  step {steps:02d} | state={state:<6} | "
                    f"{self._render_tape_with_head(tape, head)}"
                )

            rule = self.transitions.get((state, symbol))
            if rule is None:
                state = "REJECT"
                break

            tape[head] = rule.write
            if rule.move == "R":
                head += 1
            elif rule.move == "L":
                head -= 1
            state = rule.next_state
            steps += 1

        if trace:
            print(
                f"  step {steps:02d} | state={state:<6} | "
                f"{self._render_tape_with_head(tape, head)}"
            )
        return state, self._render_tape(tape), steps

    def _bounds(self, tape: dict[int, str], head: int | None = None) -> tuple[int, int]:
        keys = list(tape.keys())
        if head is not None:
            keys.append(head)
        if not keys:
            return 0, 0
        return min(keys), max(keys)

    def _render_tape(self, tape: dict[int, str]) -> str:
        lo, hi = self._bounds(tape)
        raw = "".join(tape.get(i, self.blank) for i in range(lo, hi + 1))
        return raw.strip(self.blank) or self.blank

    def _render_tape_with_head(self, tape: dict[int, str], head: int) -> str:
        lo, hi = self._bounds(tape, head)
        cells = []
        for i in range(lo, hi + 1):
            ch = tape.get(i, self.blank)
            cells.append(f"[{ch}]" if i == head else f" {ch} ")
        return "".join(cells)


def make_balanced_0n1n_tm() -> TuringMachine:
    """
    Decide L = { 0^n 1^n : n >= 0 } by crossing off matching 0 -> X and 1 -> Y.
    """
    t: dict[tuple[str, str], Transition] = {
        # q0: scan for next unmarked '0'
        ("q0", "0"): Transition("X", "R", "q1"),
        ("q0", "Y"): Transition("Y", "R", "q3"),
        ("q0", "_"): Transition("_", "S", "ACCEPT"),
        # q1: move right past 0s and Ys to find matching '1'
        ("q1", "0"): Transition("0", "R", "q1"),
        ("q1", "Y"): Transition("Y", "R", "q1"),
        ("q1", "1"): Transition("Y", "L", "q2"),
        # q2: rewind left back to the rightmost 'X'
        ("q2", "0"): Transition("0", "L", "q2"),
        ("q2", "Y"): Transition("Y", "L", "q2"),
        ("q2", "X"): Transition("X", "R", "q0"),
        # q3: verify no stray '0' or '1' remains after all 0s matched
        ("q3", "Y"): Transition("Y", "R", "q3"),
        ("q3", "_"): Transition("_", "S", "ACCEPT"),
    }
    return TuringMachine(t)


def make_binary_increment_tm() -> TuringMachine:
    """Increment a non-negative binary integer written MSB-first."""
    t: dict[tuple[str, str], Transition] = {
        ("seek", "0"): Transition("0", "R", "seek"),
        ("seek", "1"): Transition("1", "R", "seek"),
        ("seek", "_"): Transition("_", "L", "carry"),
        ("carry", "1"): Transition("0", "L", "carry"),
        ("carry", "0"): Transition("1", "S", "ACCEPT"),
        ("carry", "_"): Transition("1", "S", "ACCEPT"),
    }
    return TuringMachine(t, start_state="seek")


def make_unary_increment_tm() -> TuringMachine:
    """Increment a unary integer '111...1' by walking to the end and appending '1'."""
    t: dict[tuple[str, str], Transition] = {
        ("seek", "1"): Transition("1", "R", "seek"),
        ("seek", "_"): Transition("1", "S", "ACCEPT"),
    }
    return TuringMachine(t, start_state="seek")


def experiment_1_trace_classifier() -> None:
    print("=" * 68)
    print("EXPERIMENT 1: Turing Machine Deciding L = { 0^n 1^n }")
    print("=" * 68)
    tm = make_balanced_0n1n_tm()
    print("Live tape trace on '0011':")
    verdict, _, steps = tm.run("0011", trace=True)
    print(f"--> Verdict: {verdict} in {steps} steps\n")

    for sample in ("", "01", "0011", "000111", "001", "0101"):
        verdict, _, steps = tm.run(sample)
        label = repr(sample)
        print(f"  input={label:<10} -> {verdict:<6} ({steps} steps)")
    print()


def experiment_2_representation_cost() -> None:
    print("=" * 68)
    print("EXPERIMENT 2: Representation Matters (Unary vs. Binary N + 1)")
    print("=" * 68)
    bin_tm = make_binary_increment_tm()
    uni_tm = make_unary_increment_tm()
    print(f"{'N':>6} | {'Unary bits':>10} | {'Unary steps':>11} | {'Binary bits':>11} | {'Binary steps':>12}")
    print("-" * 68)
    for n in (7, 15, 63, 255, 1023):
        u_verdict, _, u_steps = uni_tm.run("1" * n, max_steps=5000)
        b_str = bin(n)[2:]
        b_verdict, b_out, b_steps = bin_tm.run(b_str, max_steps=5000)
        assert u_verdict == "ACCEPT" and b_verdict == "ACCEPT"
        assert int(b_out, 2) == n + 1
        print(f"{n:>6} | {n:>10} | {u_steps:>11} | {len(b_str):>11} | {b_steps:>12}")
    print()


def experiment_3_discrete_encoding() -> None:
    print("=" * 68)
    print("EXPERIMENT 3: Encoding a Knot / Graph Structure onto a Finite Tape")
    print("=" * 68)
    # Trefoil knot Gauss code (crossing labels 1,2,3 with over/under sign)
    # vs. Unknot (empty crossing code after Reidemeister reduction, or alternating cancel)
    trefoil_gauss = [("O", 1), ("U", 2), ("O", 3), ("U", 1), ("O", 2), ("U", 3)]
    unknot_3cross = [("O", 1), ("U", 1), ("O", 2), ("U", 2), ("O", 3), ("U", 3)]

    def encode_gauss(code: list[tuple[str, int]]) -> str:
        # Serialize each crossing into fixed 4-bit tokens: O=1, U=0 + 3-bit crossing ID
        return "".join(("1" if side == "O" else "0") + f"{cid:03b}" for side, cid in code)

    print("Wigderson p. 13: continuous curves must become finite symbol strings.")
    print(f"  Trefoil Gauss code -> {len(encode_gauss(trefoil_gauss))} bits: {encode_gauss(trefoil_gauss)}")
    print(f"  Unknot  Gauss code -> {len(encode_gauss(unknot_3cross))} bits: {encode_gauss(unknot_3cross)}")


if __name__ == "__main__":
    experiment_1_trace_classifier()
    experiment_2_representation_cost()
    experiment_3_discrete_encoding()
