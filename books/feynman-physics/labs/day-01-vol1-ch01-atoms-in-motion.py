#!/usr/bin/env python3
"""
Day 01 Hands-On Physics Lab: Atoms in Motion
Companion to The Feynman Lectures on Physics, Vol. I, Ch. 1.

Two standard-library simulations you can run and tweak:
  1. Ideal Gas Piston Law (P * V = const at fixed temperature):
     Compresses a 2D box of bouncing atoms and measures impulse/area
     on the top piston wall as volume shrinks.
  2. Evaporative Cooling ("Blowing on Hot Soup"):
     Allows only atoms exceeding an escape-energy threshold at the top
     surface to evaporate, then tracks how the average kinetic energy
     (temperature) of the remaining liquid drops over time!
"""

import math
import random


def simulate_piston_pressure(
    box_height: float,
    box_width: float = 10.0,
    n_atoms: int = 80,
    speed: float = 2.0,
    steps: int = 4000,
    dt: float = 0.05,
    seed: int = 42,
) -> float:
    rng = random.Random(seed)
    xs = [rng.uniform(0.1, box_width - 0.1) for _ in range(n_atoms)]
    ys = [rng.uniform(0.1, box_height - 0.1) for _ in range(n_atoms)]
    angles = [rng.uniform(0, 2 * math.pi) for _ in range(n_atoms)]
    vxs = [speed * math.cos(a) for a in angles]
    vys = [speed * math.sin(a) for a in angles]

    top_impulse = 0.0
    for _ in range(steps):
        for i in range(n_atoms):
            xs[i] += vxs[i] * dt
            ys[i] += vys[i] * dt

            if xs[i] < 0.0:
                xs[i] = -xs[i]
                vxs[i] = abs(vxs[i])
            elif xs[i] > box_width:
                xs[i] = 2 * box_width - xs[i]
                vxs[i] = -abs(vxs[i])

            if ys[i] < 0.0:
                ys[i] = -ys[i]
                vys[i] = abs(vys[i])
            elif ys[i] > box_height:
                # Atom hits top piston: impulse transferred = 2 * m * |vy| (m = 1)
                top_impulse += 2.0 * abs(vys[i])
                ys[i] = 2 * box_height - ys[i]
                vys[i] = -abs(vys[i])

    total_time = steps * dt
    pressure = top_impulse / (total_time * box_width)
    return pressure


def experiment_1_piston_boyle_law() -> None:
    print("=" * 68)
    print("EXPERIMENT 1: Feynman Piston — Compressing Volume Doubles Pressure")
    print("=" * 68)
    print(f"{'Height (V)':>12} | {'Measured Pressure (P)':>22} | {'P * V (Const?)':>16}")
    print("-" * 68)
    for height in (12.0, 8.0, 6.0, 4.0, 3.0):
        p = simulate_piston_pressure(box_height=height)
        print(f"{height:>12.1f} | {p:>22.3f} | {p * height:>16.3f}")


def experiment_2_evaporative_cooling(
    n_atoms: int = 400,
    escape_speed: float = 2.6,
    rounds: int = 8,
    seed: int = 1961,
) -> None:
    print("\n" + "=" * 68)
    print("EXPERIMENT 2: Why Blowing on Hot Soup Cools It (Evaporation)")
    print("=" * 68)
    print(f"{'Round':>6} | {'Remaining Atoms':>16} | {'Evaporated':>11} | {'Temp (Avg KE)':>15}")
    print("-" * 68)

    rng = random.Random(seed)
    # 2D thermal speed distribution (Gaussian velocity components)
    speeds = [math.hypot(rng.gauss(0, 1.3), rng.gauss(0, 1.3)) for _ in range(n_atoms)]

    for r in range(rounds + 1):
        avg_ke = 0.5 * sum(v * v for v in speeds) / len(speeds)
        evaporated = n_atoms - len(speeds)
        print(f"{r:>6} | {len(speeds):>16} | {evaporated:>11} | {avg_ke:>15.3f}")
        if r == rounds:
            break
        # Surface encounters: top-layer atoms exceeding escape_speed break free!
        # Blowing prevents vapor molecules from bouncing back into the liquid.
        next_speeds = []
        for v in speeds:
            at_surface = rng.random() < 0.25
            if at_surface and v > escape_speed:
                continue  # Escaped! Takes above-average kinetic energy away
            # Thermal collisions redistribute remaining energy gently
            next_speeds.append(max(0.15, v + rng.gauss(0, 0.08)))
        speeds = next_speeds


if __name__ == "__main__":
    experiment_1_piston_boyle_law()
    experiment_2_evaporative_cooling()
