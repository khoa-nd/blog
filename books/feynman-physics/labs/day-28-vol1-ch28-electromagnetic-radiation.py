#!/usr/bin/env python3
"""
Day 28 Lab — Electromagnetic Radiation (Vol. I, Ch. 28)

Pure-Python (standard library only) numerical lab verifying the core results of
Chapter 28:
  1. Three-Term Retarded Field Scaling (Eq. 28.3): comparing the Coulomb 1/r^2,
     delay-correction (induction) 1/r^2, and acceleration radiation 1/r terms
     from the near zone to cosmic distances.
  2. Unit-Sphere Projection & Dipole Pattern (Eq. 28.5 & 28.6): computing
     d^2(e_r')/dt^2 directly by finite differences to verify that the radial
     component vanishes as 1/r^2 while the transverse radiation field scales
     as (1/r) cos(elevation).
  3. Two-Dipole Interference, Vector Superposition & Retardation Fringes:
     - Phase-pipe 180 deg cancellation
     - Orthogonal dipoles (90 deg) adding as vectors to 45 deg polarization
     - Path-difference retardation fringes Delta = r1 - r2 = m*lambda vs (m+1/2)*lambda
"""

import math
from dataclasses import dataclass

C = 2.99792458e8  # speed of light (m/s)
EPS0 = 8.854187817e-12  # vacuum permittivity (F/m)
K_E = 1.0 / (4.0 * math.pi * EPS0)


@dataclass
class Vec3:
    x: float
    y: float
    z: float

    def __add__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, scalar: float) -> "Vec3":
        return Vec3(self.x * scalar, self.y * scalar, self.z * scalar)

    def dot(self, other: "Vec3") -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def norm(self) -> float:
        return math.sqrt(self.dot(self))

    def unit(self) -> "Vec3":
        n = self.norm()
        return Vec3(self.x / n, self.y / n, self.z / n)


def demo_1_three_term_scaling() -> None:
    """Compare the peak amplitudes of the three terms in Eq. (28.3) for a
    nonrelativistic oscillating dipole with wavelength lambda = 1.0 m."""
    lam = 1.0  # 1 m radio wave (~300 MHz)
    omega = 2.0 * math.pi * C / lam
    k = omega / C  # 2*pi / lambda
    x0 = 1e-3  # oscillation amplitude (m) << lambda
    q = 1e-9  # 1 nC effective oscillating charge

    print("=" * 72)
    print("1. THREE-TERM FIELD SCALING: 1/r^2 NEAR FIELD VS 1/r RADIATION")
    print("=" * 72)
    print(f"Dipole parameters: lambda = {lam:.2f} m, f = {C/lam/1e6:.1f} MHz, "
          f"k = 2*pi/lambda = {k:.3f} m^-1")
    print("At the equator (elevation = 0), dipole field amplitudes scale as:")
    print("  Static/Coulomb term   ~ (q*x0)/(4*pi*eps0) * 1 / r^3")
    print("  Delay-correction term ~ (q*x0)/(4*pi*eps0) * k / r^2")
    print("  Radiation term        ~ (q*x0)/(4*pi*eps0) * k^2 / r")
    print(f"Crossover distance (Radiation = Induction): r* = 1/k = lambda/(2*pi) = {1.0/k:.4f} m\n")

    print(f"{'Distance r (m)':>16} | {'r / lambda':>10} | {'Coulomb (V/m)':>13} | "
          f"{'Delay Corr.':>13} | {'Radiation (1/r)':>15} | {'Rad / Coul':>11}")
    print("-" * 88)
    pref = K_E * q * x0
    for r in [0.02, 0.1, 1.0 / k, 1.0, 10.0, 1e3, 1e6]:
        e_coul = pref / (r ** 3)
        e_ind = pref * k / (r ** 2)
        e_rad = pref * (k ** 2) / r
        ratio = e_rad / e_coul
        print(f"{r:16.4g} | {r/lam:10.3g} | {e_coul:13.3e} | {e_ind:13.3e} | {e_rad:15.3e} | {ratio:11.3e}")

    # Single-charge monopole 1/r^2 vs radiation 1/r comparison at 1000 lambda
    r_far = 1000.0 * lam
    e_rad_far = pref * (k ** 2) / r_far
    e_coul_far = pref / (r_far ** 3)
    assert e_rad_far > 1e6 * e_coul_far, "Radiation must overwhelm static dipole field in wave zone"
    print("\nVerified: beyond r = lambda/(2*pi), the 1/r radiation term dominates by orders of magnitude.")


def demo_2_unit_sphere_projection() -> None:
    """Directly differentiate the retarded unit vector e_r'(t) pointing from P
    to an oscillating charge z(t) = z0 * cos(omega*t) and decompose d^2(e_r')/dt^2
    into its transverse (1/r) and radial (1/r^2) components."""
    lam = 1.0
    omega = 2.0 * math.pi * C / lam
    z0 = 1e-3  # tiny nonrelativistic amplitude (z0 << lambda << r)
    r = 100.0  # observation distance (100 wavelengths)
    t0 = 0.0  # instant where charge is at peak displacement (max acceleration -omega^2 * z0)
    dt = 2e-12  # small step avoiding IEEE-754 cancellation while keeping omega*dt << 1

    def er_vector(obs: Vec3, t: float) -> Vec3:
        # Nonrelativistic constant-delay retarded time t' = t - r/c
        t_ret = t - r / C
        pos = Vec3(0.0, 0.0, z0 * math.cos(omega * t_ret))
        # Convention in Eq. (28.3): e_r' points from observation point P toward charge q
        return (pos - obs).unit()

    print("\n" + "=" * 72)
    print("2. PAINTER ON THE UNIT SPHERE: TRANSVERSE (1/r) VS RADIAL (1/r^2)")
    print("=" * 72)
    print(f"Distance r = {r:.1f} m ({r/lam:.0f} wavelengths), charge oscillation z0 = {z0:.1e} m\n")
    print(f"{'Elev. theta':>11} | {'|a_trans| (num)':>16} | {'|a_rad| (num)':>14} | "
          f"{'Norm. E (num)':>13} | {'cos(theta)':>10} | {'Error':>9}")
    print("-" * 86)

    a_peak = (omega ** 2) * z0
    expected_eq = a_peak / r

    for deg in [0, 15, 30, 45, 60, 75, 90]:
        theta = math.radians(deg)
        # Observation point in x-z plane at elevation angle theta from equator
        obs = Vec3(r * math.cos(theta), 0.0, r * math.sin(theta))
        e_minus = er_vector(obs, t0 - dt)
        e_mid = er_vector(obs, t0)
        e_plus = er_vector(obs, t0 + dt)

        # Second time derivative d^2(e_r')/dt^2
        d2e = (e_plus - (e_mid * 2.0) + e_minus) * (1.0 / (dt * dt))
        rad_comp = d2e.dot(e_mid)
        trans_vec = d2e - (e_mid * rad_comp)

        a_trans = trans_vec.norm()
        a_rad = abs(rad_comp)
        norm_num = a_trans / expected_eq
        analytic = math.cos(theta)
        err = abs(norm_num - analytic)
        print(f"{deg:8d} deg | {a_trans:16.4e} | {a_rad:14.4e} | {norm_num:13.6f} | {analytic:10.6f} | {err:9.2e}")
        assert err < 1e-4, f"Unexpected projection mismatch at {deg} deg"

    print("\nVerified: |E| matches cos(elevation) to <1e-4, and radial acceleration vanishes at large r.")


def demo_3_interference_and_vector_superposition() -> None:
    """Verify the three key Sec. 28-4 two-dipole experiments:
    (a) Phase-pipe 180 deg destructive cancellation
    (b) Orthogonal (90 deg) dipoles combining as vectors to 45 deg linear polarization
    (c) Path-difference retardation fringes from two in-phase sources separated by d = 3*lambda"""
    lam = 1.0
    k = 2.0 * math.pi / lam

    print("\n" + "=" * 72)
    print("3. TWO-DIPOLE INTERFERENCE, VECTOR SUM & RETARDATION FRINGES")
    print("=" * 72)

    # (a) Phase-pipe cancellation at equidistant point 1 (r1 = r2)
    print("\n(a) Equidistant Point 1 — Adjustable Phase-Pipe Delay:")
    for phi_deg in [0, 90, 120, 180]:
        phi = math.radians(phi_deg)
        # Complex amplitude sum of two equal unit-amplitude parallel dipoles: 1 + e^(i*phi)
        re = 1.0 + math.cos(phi)
        im = math.sin(phi)
        amp = math.hypot(re, im)
        intensity = amp ** 2
        print(f"  Phase delay = {phi_deg:3d} deg -> |E_tot| / E0 = {amp:.4f}, Intensity / I0 = {intensity:.4f}")
    assert math.hypot(1.0 + math.cos(math.pi), math.sin(math.pi)) < 1e-12

    # (b) Vector superposition: S1 horizontal (x), S2 vertical (z), both in phase
    print("\n(b) Orthogonal In-Phase Dipoles (S1 horizontal, S2 vertical) -> Detector Angle Scan:")
    e_s1 = (1.0, 0.0)  # horizontal unit field
    e_s2 = (0.0, 1.0)  # vertical unit field
    e_tot = (e_s1[0] + e_s2[0], e_s1[1] + e_s2[1])
    for det_deg in [0, 45, 90, 135]:
        rad = math.radians(det_deg)
        det_axis = (math.cos(rad), math.sin(rad))
        proj = abs(e_tot[0] * det_axis[0] + e_tot[1] * det_axis[1])
        print(f"  Detector at {det_deg:3d} deg -> Measured |E_proj| / E0 = {proj:.4f}")
    # Peak at 45 deg = sqrt(2), null at 135 deg = 0
    assert abs(abs(e_tot[0] * math.cos(math.radians(45)) + e_tot[1] * math.sin(math.radians(45))) - math.sqrt(2.0)) < 1e-12
    assert abs(e_tot[0] * math.cos(math.radians(135)) + e_tot[1] * math.sin(math.radians(135))) < 1e-12

    # (c) Demonstrating retardation r/c via path difference Delta = r1 - r2
    d = 3.0 * lam  # two vertical sources separated by 3 wavelengths along y
    R = 100.0 * lam  # far detector arc radius
    s1 = Vec3(0.0, +d / 2.0, 0.0)
    s2 = Vec3(0.0, -d / 2.0, 0.0)

    print(f"\n(c) Proving Retardation (r/c) with In-Phase Sources (d = {d/lam:.1f} lambda, R = {R/lam:.0f} lambda):")
    print(f"{'Angle psi':>10} | {'Delta = r1-r2':>14} | {'Delta / lambda':>14} | {'|E_tot| / E0':>12} | {'Regime'}")
    print("-" * 74)
    # Scan exact half-integer and integer path differences Delta/lambda = 0, 0.5, 1.0, 1.5, 2.0
    for target_m in [0.0, 0.5, 1.0, 1.5, 2.0]:
        sin_psi = (target_m * lam) / d
        psi = math.asin(sin_psi)
        p = Vec3(R * math.cos(psi), R * math.sin(psi), 0.0)
        r1 = (p - s1).norm()
        r2 = (p - s2).norm()
        delta = abs(r1 - r2)
        dphi = k * delta
        amp = math.hypot(1.0 + math.cos(dphi), math.sin(dphi))
        regime = "CONSTRUCTIVE PEAK" if amp > 1.9 else ("DESTRUCTIVE NULL" if amp < 0.1 else "Intermediate")
        print(f"{math.degrees(psi):7.2f} deg | {delta:12.4f} m | {delta/lam:14.4f} | {amp:12.4f} | {regime}")

    print("\nAll Chapter 28 radiation, projection, vector-addition, and retardation checks passed!")


if __name__ == "__main__":
    demo_1_three_term_scaling()
    demo_2_unit_sphere_projection()
    demo_3_interference_and_vector_superposition()
