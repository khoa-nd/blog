"""Day 34 Lab: Linear Value-Function Geometry, Bellman Error & Learnability (Sutton & Barto §11.4–11.6).

Zero-dependency pure Python verification of:
1. Exact projection operator Π and distinct minimizers of VE, BE, and PBE on a 2-state linear MRP.
2. Residual-gradient vs. semi-gradient TD on Example 11.2 (A-split) & Example 11.3 (A-presplit).
3. Unlearnability of BE and its minimizer on Example 11.4 (2-state vs. 3-state indistinguishable MRPs).
"""


def solve_2x2(m00, m01, m10, m11, b0, b1):
    det = m00 * m11 - m01 * m10
    return (m11 * b0 - m01 * b1) / det, (-m10 * b0 + m00 * b1) / det


def part1_linear_geometry(gamma: float = 0.85, mu1: float = 0.5, slope: float = 0.45) -> None:
    """Compute exact Π, v_π, min VE, min BE, and w_TD (PBE=0) on a 2-state MRP."""
    # Transition matrix P and expected rewards r
    p00, p01, p10, p11 = 0.1, 0.9, 0.7, 0.3
    r0, r1 = 1.2, 0.1
    x0, x1 = 1.0, slope
    d0, d1 = mu1, 1.0 - mu1

    # True value v_pi solves (I - gamma P) v_pi = r
    v0, v1 = solve_2x2(1 - gamma * p00, -gamma * p01, -gamma * p10, 1 - gamma * p11, r0, r1)

    # Bellman error vector: B_pi(w x) - w x = r + w * a
    a0 = gamma * (p00 * x0 + p01 * x1) - x0
    a1 = gamma * (p10 * x0 + p11 * x1) - x1

    xDx = d0 * x0 * x0 + d1 * x1 * x1
    w_ve = (d0 * x0 * v0 + d1 * x1 * v1) / xDx
    w_be = -(d0 * a0 * r0 + d1 * a1 * r1) / (d0 * a0 * a0 + d1 * a1 * a1)
    w_td = -(d0 * x0 * r0 + d1 * x1 * r1) / (d0 * x0 * a0 + d1 * x1 * a1)

    def metrics(w: float):
        vw0, vw1 = w * x0, w * x1
        be0, be1 = r0 + w * a0, r1 + w * a1
        # Projection Pi(be) = [(x^T D be)/(x^T D x)] * x
        proj_coeff = (d0 * x0 * be0 + d1 * x1 * be1) / xDx
        pbe0, pbe1 = proj_coeff * x0, proj_coeff * x1
        ve = d0 * (vw0 - v0) ** 2 + d1 * (vw1 - v1) ** 2
        be = d0 * be0**2 + d1 * be1**2
        pbe = d0 * pbe0**2 + d1 * pbe1**2
        return ve, be, pbe

    print("=== 1. Linear Value-Function Geometry (§11.4) ===")
    print(f"True v_pi = [{v0:.4f}, {v1:.4f}]  |  gamma={gamma}, mu=({d0:.2f}, {d1:.2f}), x=[1, {slope}]")
    for name, w in [("min VE (Π v_π)", w_ve), ("min PBE (w_TD)", w_td), ("min BE", w_be)]:
        ve, be, pbe = metrics(w)
        print(f"  {name:16s}: w = {w:7.4f} | VE = {ve:.5f} | BE = {be:.5f} | PBE = {pbe:.6f}")


def part2_a_split_and_presplit() -> None:
    """Compare TDE, BE, and PBE across Example 11.2 (A-split) and Example 11.3 (A-presplit)."""
    print("\n=== 2. A-Split (Ex. 11.2) vs. A-Presplit (Ex. 11.3) ===")
    for label, d in [("True values (B=1.00, C=0.00)", 0.5), ("Smoothing min (B=0.75, C=0.25)", 0.25)]:
        vA, vB, vC = 0.5, 0.5 + d, 0.5 - d
        td_AB, td_AC = vB - vA, vC - vA
        td_BT, td_CT = 1.0 - vB, 0.0 - vC
        tde = 0.5 * (0.5 * td_AB**2 + 0.5 * td_AC**2) + 0.5 * (0.5 * td_BT**2 + 0.5 * td_CT**2)
        be_split = 0.5 * (0.5 * (vB + vC) - vA) ** 2 + 0.25 * td_BT**2 + 0.25 * td_CT**2
        be_presplit = 0.25 * td_AB**2 + 0.25 * td_AC**2 + 0.25 * td_BT**2 + 0.25 * td_CT**2
        print(f"  {label}: TDE = {tde:.5f} | BE(A-split) = {be_split:.5f} | BE(A-presplit) = {be_presplit:.5f}")


def part3_example_11_4_learnability(gamma: float = 0.999) -> None:
    """Verify Example 11.4: identical data distribution, different BE and different min-BE w*."""
    print(f"\n=== 3. Example 11.4: BE Is Not Learnable (gamma={gamma}) ===")
    # MRP 1: states [A, B], w = [v(A), v(B)], mu = [1/3, 2/3], expected rewards r = [0, 0]
    # Exact solution w = [0, 0] gives BE = 0 for all gamma.
    be1_zero, w1_star = 0.0, (0.0, 0.0)

    # MRP 2: states [A, B, B'], shared value w_B for B and B', mu = [1/3, 1/3, 1/3]
    # Bellman errors:
    #   delta_A  = 0  + gamma * w_B - w_A  = -w_A + gamma * w_B
    #   delta_B  = +1 + gamma * w_A - w_B  = +1 + gamma * w_A - w_B
    #   delta_B' = -1 + gamma * w_B - w_B  = -1 + (gamma - 1) * w_B
    # Rows of A (for r + A w): [-1, gamma], [gamma, -1], [0, gamma - 1]; r = [0, 1, -1]
    rows = [(-1.0, gamma, 0.0), (gamma, -1.0, 1.0), (0.0, gamma - 1.0, -1.0)]
    m00 = sum(a0 * a0 for a0, a1, _ in rows) / 3.0
    m01 = sum(a0 * a1 for a0, a1, _ in rows) / 3.0
    m11 = sum(a1 * a1 for a0, a1, _ in rows) / 3.0
    b0 = -sum(a0 * ri for a0, _, ri in rows) / 3.0
    b1 = -sum(a1 * ri for _, a1, ri in rows) / 3.0
    w2_A, w2_B = solve_2x2(m00, m01, m01, m11, b0, b1)
    be2_zero = sum(ri * ri for _, _, ri in rows) / 3.0
    be2_star = sum((ri + a0 * w2_A + a1 * w2_B) ** 2 for a0, a1, ri in rows) / 3.0

    print(f"  MRP 1 (2 states): BE(w=0) = {be1_zero:.4f} | min-BE w* = [{w1_star[0]:+.4f}, {w1_star[1]:+.4f}] (BE* = 0.0000)")
    print(f"  MRP 2 (3 states): BE(w=0) = {be2_zero:.4f} | min-BE w* = [{w2_A:+.4f}, {w2_B:+.4f}] (BE* = {be2_star:.4f})")
    print("  Note: As gamma -> 1, MRP 2 forces w_B - w_A = 0.5 (min BE = 0.5, e.g. [-0.5, 0] at gamma=1, limit [-1/3, +1/6]).")
    print("  -> Identical observable data distribution, yet different BE values AND different optimal w*!")


if __name__ == "__main__":
    part1_linear_geometry()
    part2_a_split_and_presplit()
    part3_example_11_4_learnability()
