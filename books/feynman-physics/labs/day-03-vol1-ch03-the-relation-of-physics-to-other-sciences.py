#!/usr/bin/env python3
"""
Feynman Lectures on Physics — Vol. I, Ch. 3: The Relation of Physics to Other Sciences
Interactive Simulation Lab (standard library only):
  1. Enzyme Activation-Energy Hill Bypass & Thermodynamic Reversibility (Sec. 3-3)
  2. Nerve Membrane Ion-Capacitor "Domino" Wave & Ion-Pump Recovery (Sec. 3-3)
  3. Isotope "Green Mark" Tracer Pulse Around a Metabolic Loop (Sec. 3-3 & 3-4)
"""
import math


def simulate_enzyme_hill(
    ea_uncat: float = 12.0,
    ea_enzyme: float = 4.0,
    delta_g: float = -1.2,
    steps: int = 8,
) -> None:
    """Compare uncatalyzed vs. enzyme-catalyzed kinetics for A <-> B.

    Lowering the barrier by dE speeds BOTH forward and reverse rates by exp(dE),
    preserving the equilibrium ratio [B]/[A] = exp(-delta_g).
    """
    print("=" * 68)
    print("1. ENZYME ACTIVATION-ENERGY HILL & REVERSIBILITY (Sec. 3-3)")
    print("=" * 68)
    k_eq = math.exp(-delta_g)
    speedup = math.exp(ea_uncat - ea_enzyme)
    print(f"Barrier height: Uncatalyzed Ea = {ea_uncat:.1f} kBT | Enzyme Ea = {ea_enzyme:.1f} kBT")
    print(f"Thermodynamic speedup factor: exp({ea_uncat - ea_enzyme:.1f}) = {speedup:,.1f}x")
    print(f"Target equilibrium [B]/[A] = exp(-dG) = {k_eq:.3f} (unchanged by enzyme!)\n")

    # Forward & reverse rates (normalized to enzyme timescale)
    k_f_enz = math.exp(-ea_enzyme)
    k_r_enz = math.exp(-(ea_enzyme - delta_g))
    k_f_raw = math.exp(-ea_uncat)
    k_r_raw = math.exp(-(ea_uncat - delta_g))

    dt = 25.0
    a_enz, b_enz = 1.0, 0.0
    a_raw, b_raw = 1.0, 0.0

    print("  Step | Uncatalyzed [A] -> [B]   | With Enzyme [A] -> [B]   | Ratio [B]/[A] (Enz)")
    print("  -----+--------------------------+--------------------------+--------------------")
    for s in range(steps + 1):
        ratio = (b_enz / a_enz) if a_enz > 1e-9 else float("inf")
        print(
            f"  {s:4d} |   {a_raw:6.4f}  ->  {b_raw:6.4f}    |   {a_enz:6.4f}  ->  {b_enz:6.4f}    |      {ratio:6.3f}"
        )
        # Sub-step Euler integration for stability
        for _ in range(20):
            sub_dt = dt / 20.0
            da_e = (-k_f_enz * a_enz + k_r_enz * b_enz) * sub_dt
            a_enz += da_e
            b_enz -= da_e
            da_r = (-k_f_raw * a_raw + k_r_raw * b_raw) * sub_dt
            a_raw += da_r
            b_raw -= da_r

    print("\nTakeaway: The enzyme opens a path AROUND the energy hill without shifting")
    print("the final equilibrium—because it catalyzes forward and reverse equally.\n")


def simulate_nerve_domino_wave(n_nodes: int = 24, ticks: int = 16, refractory: int = 4) -> None:
    """Simulate a nerve axon membrane as ion capacitors firing like dominoes."""
    print("=" * 68)
    print("2. NERVE MEMBRANE ION-CAPACITOR DOMINO WAVE (Sec. 3-3)")
    print("=" * 68)
    print("Legend: '=' Resting (+outside/-inside)  '*' Discharging  '.' Ion pump resetting\n")

    # state: 0 = resting, >0 = firing/refractory countdown (refractory+1 = firing now)
    state = [0] * n_nodes
    state[0] = refractory + 1  # Sharp stone excites node 0!

    for t in range(ticks):
        symbols = []
        for s in state:
            if s == refractory + 1:
                symbols.append("*")
            elif s > 0:
                symbols.append(".")
            else:
                symbols.append("=")
        print(f"  t={t:02d}  [{''.join(symbols)}]")

        next_state = [0] * n_nodes
        for i in range(n_nodes):
            if state[i] > 0:
                next_state[i] = state[i] - 1
            elif i > 0 and state[i - 1] == refractory + 1:
                # Neighboring discharge lowers membrane voltage -> opens ion gate!
                next_state[i] = refractory + 1
        state = next_state

    print("\nTakeaway: Local ion discharge triggers the next segment like falling dominoes;")
    print("ATP/GTP ion pumps slowly stand the dominoes back up (refractory period).\n")


def simulate_isotope_tracer(steps: int = 8) -> None:
    """Trace a C14 'green mark' pulse through a 4-stage Krebs-like metabolic loop."""
    print("=" * 68)
    print("3. ISOTOPE 'GREEN MARK' TRACER AROUND A 4-STEP LOOP (Sec. 3-3)")
    print("=" * 68)
    stages = ["Citrate", "Isocitrate", "Succinate", "Oxaloacetate"]
    # Start with 100% of labeled C14 atoms at Citrate
    conc = [1.0, 0.0, 0.0, 0.0]
    transfer = 0.45  # fraction advancing per step

    for t in range(steps):
        bars = " | ".join(f"{name[:4]}:{val:5.2f}" for name, val in zip(stages, conc))
        print(f"  step {t:02d} | {bars}")
        nxt = [0.0] * 4
        for i in range(4):
            out = transfer * conc[i]
            nxt[i] += conc[i] - out
            nxt[(i + 1) % 4] += out
        conc = nxt

    print("\nTakeaway: C12, C13, and C14 have identical electrons (same chemistry),")
    print("but distinct nuclear mass/decay—allowing physics to map living chemistry.\n")


if __name__ == "__main__":
    simulate_enzyme_hill()
    simulate_nerve_domino_wave()
    simulate_isotope_tracer()
