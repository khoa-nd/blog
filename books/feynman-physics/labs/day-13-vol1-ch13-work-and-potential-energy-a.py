#!/usr/bin/env python3
"""
Day 13 Lab — Vol. I, Ch. 13: Work and Potential Energy (A)
===========================================================
Standard-library numerical verification of the four core theorems in Chapter 13:
  1. Path-independent gravitational work on curved tracks vs. non-conservative friction
  2. Zero closed-loop work in a 1/r^2 gravitational field + orbital energy conservation check
  3. Many-body (3-body) pairwise potential energy sum & total energy conservation
  4. Infinite uniform sheet (distance-independent pull) & Thin Spherical Shell Theorem
"""

import math


def exp1_curved_tracks():
    print("=" * 72)
    print("1. WORK ALONG CURVED TRACKS: GRAVITY vs. FRICTION (Sec. 13-1)")
    print("=" * 72)
    m, g, f_drag = 2.0, 9.81, 3.0  # constant tangential friction/drag along wire (N)
    h_start, h_end, L = 10.0, 2.0, 12.0
    n = 4000
    exact_grav_work = m * g * (h_start - h_end)

    # Three distinct smooth curves y(x) from (0, 10) to (12, 2)
    curves = {
        "Straight ramp": lambda x: h_start + (h_end - h_start) * (x / L),
        "Steep drop + flat": lambda x: h_end + (h_start - h_end) * (1.0 - x / L) ** 3,
        "Wavy roller-coaster": lambda x: (
            h_start + (h_end - h_start) * (x / L) + 2.2 * math.sin(2.0 * math.pi * x / L)
        ),
    }

    print(f"Exact theoretical m*g*(H - h) = {exact_grav_work:.4f} J\n")
    print(f"{'Track Shape':<22} | {'Arc Length (m)':>14} | {'W_grav (J)':>11} | {'W_drag (J)':>11}")
    print("-" * 68)
    for name, fn in curves.items():
        w_grav = 0.0
        w_drag = 0.0
        arc = 0.0
        dx = L / n
        for i in range(n):
            x0, x1 = i * dx, (i + 1) * dx
            y0, y1 = fn(x0), fn(x1)
            dy = y1 - y0
            ds = math.hypot(dx, dy)
            arc += ds
            # F_grav = (0, -m*g); dW_grav = F_grav . ds = -m*g*dy
            w_grav += -m * g * dy
            # Opposing friction along a beaded track: dW_drag = -f_drag * ds
            w_drag += -f_drag * ds
        print(f"{name:<22} | {arc:>14.4f} | {w_grav:>11.4f} | {w_drag:>11.4f}")
    print("-> Notice: W_grav is IDENTICAL across all 3 paths (only dh counts);")
    print("   W_drag scales with total arc length and always drains kinetic energy.\n")


def exp2_closed_loop_and_orbit():
    print("=" * 72)
    print("2. CLOSED-LOOP GRAVITY INTEGRAL & ORBITAL ENERGY CHECK (Sec. 13-2)")
    print("=" * 72)
    GM = 1.0
    n = 10000

    # Asymmetric closed curve around/offset from the origin (does not pass through r=0)
    def loop_xy(t):
        x = 2.2 + 1.1 * math.cos(t) + 0.25 * math.sin(2.0 * t)
        y = 0.7 + 0.85 * math.sin(t) - 0.15 * math.cos(3.0 * t)
        return x, y

    w_closed = 0.0
    w_pos = 0.0
    w_neg = 0.0
    dt = 2.0 * math.pi / n
    for i in range(n):
        t0, t1 = i * dt, (i + 1) * dt
        x0, y0 = loop_xy(t0)
        x1, y1 = loop_xy(t1)
        xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        r = math.hypot(xm, ym)
        fx, fy = -GM * xm / (r ** 3), -GM * ym / (r ** 3)
        dw = fx * (x1 - x0) + fy * (y1 - y0)
        w_closed += dw
        if dw > 0:
            w_pos += dw
        else:
            w_neg += dw

    print(f"Asymmetric closed loop around M (n={n} segments):")
    print(f"  Positive work inward:  +{w_pos:.8f}")
    print(f"  Negative work outward: {w_neg:.8f}")
    print(f"  Net closed-loop work:  {w_closed:+.2e}  (Perpetual motion impossible!)\n")

    # Leapfrog orbital energy diagnostic (like Table 9-2 check in Sec. 13-2)
    print("Orbital energy diagnostic E/m = 0.5*v^2 - GM/r (eccentric orbit, 1 period):")
    for step_dt in (0.10, 0.02, 0.005):
        x, y = 0.5, 0.0
        vx, vy = 0.0, 1.63  # matches Table 9-2 initial conditions!
        r0 = math.hypot(x, y)
        e0 = 0.5 * (vx * vx + vy * vy) - GM / r0

        # Half-step velocity kick for leapfrog
        ax, ay = -GM * x / (r0 ** 3), -GM * y / (r0 ** 3)
        vx_h, vy_h = vx + 0.5 * step_dt * ax, vy + 0.5 * step_dt * ay
        max_rel_drift = 0.0
        steps = int(round(2.6 / step_dt))
        for _ in range(steps):
            x += step_dt * vx_h
            y += step_dt * vy_h
            r = math.hypot(x, y)
            ax, ay = -GM * x / (r ** 3), -GM * y / (r ** 3)
            # Synchronize v for energy measurement
            vx_sync = vx_h + 0.5 * step_dt * ax
            vy_sync = vy_h + 0.5 * step_dt * ay
            e = 0.5 * (vx_sync * vx_sync + vy_sync * vy_sync) - GM / r
            max_rel_drift = max(max_rel_drift, abs((e - e0) / e0))
            vx_h += step_dt * ax
            vy_h += step_dt * ay
        print(f"  dt = {step_dt:<5} -> E0/m = {e0:+.6f}, max |dE/E0| = {100.0 * max_rel_drift:.5f}%")
    print()


def exp3_many_body_pairs():
    print("=" * 72)
    print("3. MANY-BODY PAIRWISE ENERGY SUM & 3-BODY CONSERVATION (Sec. 13-3)")
    print("=" * 72)
    G = 1.0
    masses = [1.0, 1.0, 1.0]
    # Classic 3-body Figure-8 choreography (well-separated, strong T <-> U exchange)
    pos = [
        [0.97000436, -0.24308753],
        [-0.97000436, 0.24308753],
        [0.0, 0.0],
    ]
    vel = [
        [0.466203685, 0.43236573],
        [0.466203685, 0.43236573],
        [-0.93240737, -0.86473146],
    ]

    def compute_energy(p, v):
        ke = sum(0.5 * masses[i] * (v[i][0] ** 2 + v[i][1] ** 2) for i in range(3))
        pe = 0.0
        # Sum over unique pairs i < j only (never double-count!)
        for i in range(3):
            for j in range(i + 1, 3):
                r = math.hypot(p[j][0] - p[i][0], p[j][1] - p[i][1])
                pe -= G * masses[i] * masses[j] / r
        return ke, pe, ke + pe

    def compute_acc(p):
        acc = [[0.0, 0.0] for _ in range(3)]
        for i in range(3):
            for j in range(3):
                if i == j:
                    continue
                dx = p[j][0] - p[i][0]
                dy = p[j][1] - p[i][1]
                r3 = math.hypot(dx, dy) ** 3
                acc[i][0] += G * masses[j] * dx / r3
                acc[i][1] += G * masses[j] * dy / r3
        return acc

    ke0, pe0, e0 = compute_energy(pos, vel)
    # Check sequential assembly from infinity: W1=0, W2=U12, W3=U13+U23
    r12 = math.hypot(pos[1][0] - pos[0][0], pos[1][1] - pos[0][1])
    r13 = math.hypot(pos[2][0] - pos[0][0], pos[2][1] - pos[0][1])
    r23 = math.hypot(pos[2][0] - pos[1][0], pos[2][1] - pos[1][1])
    w_assemble = 0.0 + (-G * masses[0] * masses[1] / r12) + (
        -G * masses[0] * masses[2] / r13 - G * masses[1] * masses[2] / r23
    )
    print(f"Assembly from infinity W1+W2+W3 = {w_assemble:.6f} vs. Pairwise U0 = {pe0:.6f}")

    # Integrate 3-body system with Velocity Verlet
    dt = 0.001
    acc = compute_acc(pos)
    print(f"\n{'Time t':>8} | {'Kinetic T':>11} | {'Pairwise U':>11} | {'Total T+U':>11} | {'Error':>10}")
    print("-" * 64)
    for step in range(4001):
        if step % 1000 == 0:
            ke, pe, etot = compute_energy(pos, vel)
            print(f"{step * dt:>8.2f} | {ke:>11.6f} | {pe:>11.6f} | {etot:>11.6f} | {etot - e0:>+10.2e}")
        # Velocity Verlet step
        for i in range(3):
            pos[i][0] += vel[i][0] * dt + 0.5 * acc[i][0] * dt * dt
            pos[i][1] += vel[i][1] * dt + 0.5 * acc[i][1] * dt * dt
        acc_new = compute_acc(pos)
        for i in range(3):
            vel[i][0] += 0.5 * (acc[i][0] + acc_new[i][0]) * dt
            vel[i][1] += 0.5 * (acc[i][1] + acc_new[i][1]) * dt
        acc = acc_new
    print()


def exp4_sheet_and_shell():
    print("=" * 72)
    print("4. INFINITE SHEET & SPHERICAL SHELL THEOREM (Sec. 13-4)")
    print("=" * 72)
    G, mu = 1.0, 1.0
    exact_sheet = -2.0 * math.pi * G * mu
    print(f"Infinite uniform sheet theory: C_x = -2*pi*G*mu = {exact_sheet:.6f}")

    # Numerical ring integration of a huge disk (R_max = 10,000) using log-spaced rings
    for dist_a in (1.0, 2.0, 5.0, 10.0):
        # Exact ring integral from rho=0 to rho=10000 via midpoint quadrature in u = ln(r)
        r_min = dist_a
        r_max = math.hypot(10000.0, dist_a)
        n = 5000
        du = (math.log(r_max) - math.log(r_min)) / n
        cx = 0.0
        for i in range(n):
            u = math.log(r_min) + (i + 0.5) * du
            r = math.exp(u)
            dr = r * du
            cx += -2.0 * math.pi * G * mu * dist_a * (dr / (r * r))
        print(f"  Distance a = {dist_a:>4.1f} -> numeric C_x = {cx:.6f} (ratio to -2*pi*G*mu = {cx/exact_sheet:.6f})")

    print("\nThin spherical shell (radius a = 1.0, total mass m = 1.0, 2000 latitude rings):")
    a, m = 1.0, 1.0
    n_rings = 2000
    dx = (2.0 * a) / n_rings
    dm = m / n_rings  # Archimedes zone area = 2*pi*a*dx -> equal mass per dx slice!
    print(f"{'R / a':>7} | {'Region':<7} | {'U numeric':>11} | {'U exact':>11} | {'Field C_x':>11} | {'C_x exact':>11}")
    print("-" * 72)
    for R in (0.0, 0.3, 0.7, 0.95, 1.05, 1.5, 2.5, 5.0):
        u_num = 0.0
        cx_num = 0.0
        for i in range(n_rings):
            x = -a + (i + 0.5) * dx
            r2 = R * R + a * a - 2.0 * R * x
            r = math.sqrt(r2)
            u_num += -G * dm / r
            cx_num += -G * dm * (R - x) / (r2 * r)
        if R < a:
            region = "INSIDE"
            u_ex = -G * m / a
            cx_ex = 0.0
        else:
            region = "OUTSIDE"
            u_ex = -G * m / R
            cx_ex = -G * m / (R * R)
        print(f"{R:>7.2f} | {region:<7} | {u_num:>11.6f} | {u_ex:>11.6f} | {cx_num:>11.6f} | {cx_ex:>11.6f}")
    print("-> Inside the hollow shell: U is flat (-Gm/a) and force C_x = 0 everywhere!")
    print("-> Outside the shell: U = -Gm/R and C_x = -Gm/R^2, identical to a point mass at R=0.")


if __name__ == "__main__":
    exp1_curved_tracks()
    exp2_closed_loop_and_orbit()
    exp3_many_body_pairs()
    exp4_sheet_and_shell()
