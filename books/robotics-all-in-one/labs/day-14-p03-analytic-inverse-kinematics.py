#!/usr/bin/env python3
"""
Day 14 Hands-On Lab: Analytic Inverse Kinematics — Geometry & Spherical-Wrist Decoupling

Synthesizes:
  - Lynch & Park, Modern Robotics (MR §6.1, Eq. 6.1–6.2)
  - Peter Corke, Robotics, Vision and Control (RVC §7.3.1, PUMA 560 ikine6s flags)

Pure Python standard library implementation (zero external dependencies):
  1. 2R planar arm closed-form IK via Law of Cosines & atan2 (righty vs. lefty)
  2. 6R PUMA-type arm with shoulder offset d1 & spherical wrist (Pieper decoupling)
     — recovers ALL 8 exact closed-form branches (l/r x u/d x n/f) via PoE Eq. (6.2)
  3. Wrist singularity / gimbal lock verification (only th4 +/- th6 determined)
  4. Stanford RRPRRR arm inverse position kinematics (MR §6.1.2)

Run:
  python3 day-14-p03-analytic-inverse-kinematics.py
"""

import math
from typing import List, Tuple

Mat = List[List[float]]
Vec = List[float]


# ---------------------------------------------------------------------------
# 1. Pure-Python SE(3) & SO(3) Linear Algebra Helpers
# ---------------------------------------------------------------------------
def eye(n: int) -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def matmul(A: Mat, B: Mat) -> Mat:
    n, k, m = len(A), len(B), len(B[0])
    return [[sum(A[i][t] * B[t][j] for t in range(k)) for j in range(m)] for i in range(n)]


def matvec(A: Mat, x: Vec) -> Vec:
    return [sum(a * b for a, b in zip(row, x)) for row in A]


def matadd(A: Mat, B: Mat) -> Mat:
    return [[a + b for a, b in zip(rA, rB)] for rA, rB in zip(A, B)]


def matscale(s: float, A: Mat) -> Mat:
    return [[s * v for v in row] for row in A]


def cross(a: Vec, b: Vec) -> Vec:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def norm(v: Vec) -> float:
    return math.sqrt(sum(x * x for x in v))


def frob_diff(A: Mat, B: Mat) -> float:
    return math.sqrt(sum((a - b) ** 2 for rA, rB in zip(A, B) for a, b in zip(rA, rB)))


def skew(w: Vec) -> Mat:
    return [
        [0.0, -w[2], w[1]],
        [w[2], 0.0, -w[0]],
        [-w[1], w[0], 0.0],
    ]


def se3_inv(T: Mat) -> Mat:
    R = [row[:3] for row in T[:3]]
    p = [T[0][3], T[1][3], T[2][3]]
    Rt = [[R[j][i] for j in range(3)] for i in range(3)]
    rp = matvec(Rt, p)
    return [
        [Rt[0][0], Rt[0][1], Rt[0][2], -rp[0]],
        [Rt[1][0], Rt[1][1], Rt[1][2], -rp[1]],
        [Rt[2][0], Rt[2][1], Rt[2][2], -rp[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def exp_screw(S: Vec, theta: float) -> Mat:
    """Matrix exponential e^{[S] theta} in SE(3) for unit screw S = (w, v)."""
    w, v = S[:3], S[3:]
    T = eye(4)
    if norm(w) < 1e-12:
        for i in range(3):
            T[i][3] = v[i] * theta
        return T
    W = skew(w)
    W2 = matmul(W, W)
    s, c = math.sin(theta), math.cos(theta)
    R = matadd(matadd(eye(3), matscale(s, W)), matscale(1.0 - c, W2))
    G = matadd(matadd(matscale(theta, eye(3)), matscale(1.0 - c, W)), matscale(theta - s, W2))
    p = matvec(G, v)
    for i in range(3):
        for j in range(3):
            T[i][j] = R[i][j]
        T[i][3] = p[i]
    return T


def fk_poe(S_list: List[Vec], M: Mat, theta: Vec) -> Mat:
    """Space-frame Product of Exponentials: T(theta) = prod(exp([S_i] th_i)) M."""
    T = eye(4)
    for S, th in zip(S_list, theta):
        T = matmul(T, exp_screw(S, th))
    return matmul(T, M)


def wrap_pi(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


# ---------------------------------------------------------------------------
# 2. 2R Planar Arm Analytic IK (MR §6.1, Fig. 6.1)
# ---------------------------------------------------------------------------
def ik_2r_planar(x: float, y: float, L1: float, L2: float) -> List[Tuple[str, float, float]]:
    """Return list of (label, theta1, theta2) solutions via Law of Cosines."""
    r2 = x * x + y * y
    r = math.sqrt(r2)
    if r > L1 + L2 + 1e-9 or r < abs(L1 - L2) - 1e-9:
        return []
    cos_beta = clamp((L1 * L1 + L2 * L2 - r2) / (2.0 * L1 * L2), -1.0, 1.0)
    beta = math.acos(cos_beta)
    cos_alpha = clamp((r2 + L1 * L1 - L2 * L2) / (2.0 * L1 * max(r, 1e-12)), -1.0, 1.0)
    alpha = math.acos(cos_alpha)
    gamma = math.atan2(y, x)
    return [
        ("righty (elbow-down)", wrap_pi(gamma - alpha), wrap_pi(math.pi - beta)),
        ("lefty  (elbow-up)  ", wrap_pi(gamma + alpha), wrap_pi(beta - math.pi)),
    ]


# ---------------------------------------------------------------------------
# 3. 6R PUMA-Type Arm with Shoulder Offset & Spherical Wrist (MR §6.1.1)
# ---------------------------------------------------------------------------
class Puma6R:
    """
    6R PUMA-type arm (MR Fig. 6.2–6.3) with shoulder offset d1 along +y0,
    upper arm a2 and forearm a3 along +x0 in zero config, and spherical wrist
    at p_w0 = (a2 + a3, d1, 0) with ZYX axes (z0, y0, x0) intersecting at p_w0.
    Optional tool offset L_tool extends end-effector along +x0 from wrist center.
    """

    def __init__(self, a2: float = 0.4318, a3: float = 0.4331, d1: float = 0.1491, L_tool: float = 0.10):
        self.a2, self.a3, self.d1, self.L_tool = a2, a3, d1, L_tool
        p_w0 = [a2 + a3, d1, 0.0]

        def screw_rev(w: Vec, q: Vec) -> Vec:
            v = [-c for c in cross(w, q)]
            return w + v

        # Zero-position axes matching MR §6.1.1:
        # w1 = +z0, w2 = -y0 (so +th2 lifts arm toward +z0), w3 = -y0 at (a2, d1, 0)
        # Wrist axes intersect at p_w0: w4 = +z0, w5 = +y0, w6 = +x0
        self.S = [
            screw_rev([0.0, 0.0, 1.0], [0.0, 0.0, 0.0]),
            screw_rev([0.0, -1.0, 0.0], [0.0, d1, 0.0]),
            screw_rev([0.0, -1.0, 0.0], [a2, d1, 0.0]),
            screw_rev([0.0, 0.0, 1.0], p_w0),
            screw_rev([0.0, 1.0, 0.0], p_w0),
            screw_rev([1.0, 0.0, 0.0], p_w0),
        ]
        self.M = eye(4)
        self.M[0][3] = a2 + a3 + L_tool
        self.M[1][3] = d1
        self.M[2][3] = 0.0

    def fk(self, theta: Vec) -> Mat:
        return fk_poe(self.S, self.M, theta)

    @staticmethod
    def _zyx_euler_both(R: Mat) -> List[Tuple[str, float, float, float]]:
        """
        Solve Rot(z, th4) Rot(y, th5) Rot(x, th6) = R.
        Returns both branches (no-flip 'n', flip 'f'), handling gimbal lock (|R[2][0]| = 1).
        """
        s5 = clamp(-R[2][0], -1.0, 1.0)
        if abs(abs(s5) - 1.0) < 1e-9:
            th5 = math.pi / 2.0 if s5 > 0 else -math.pi / 2.0
            th4 = 0.0
            th6 = math.atan2(R[0][1], R[1][1]) if s5 > 0 else math.atan2(-R[0][1], R[1][1])
            return [("singular", th4, th5, th6)]

        th5_a = math.asin(s5)                    # cos(th5) > 0 (no-flip)
        th5_b = wrap_pi(math.pi - th5_a)         # cos(th5) < 0 (flip)
        out = []
        for tag, th5 in [("n", th5_a), ("f", th5_b)]:
            c5 = math.cos(th5)
            th4 = math.atan2(R[1][0] / c5, R[0][0] / c5)
            th6 = math.atan2(R[2][1] / c5, R[2][2] / c5)
            out.append((tag, wrap_pi(th4), wrap_pi(th5), wrap_pi(th6)))
        return out

    def ik_all(self, T_sd: Mat) -> List[Tuple[str, Vec]]:
        """
        Pieper spherical-wrist decoupling (MR §6.1.1 & RVC §7.3.1):
          Step 1: Recover wrist center p_w = p_sd - L_tool * x_hat_sd.
          Step 2: Solve 4 shoulder/elbow branches (r/l x u/d) for (th1, th2, th3).
          Step 3: Isolate wrist rotation via MR Eq. (6.2):
                  e^{[S4]th4} e^{[S5]th5} e^{[S6]th6} = e^{-[S3]th3} e^{-[S2]th2} e^{-[S1]th1} T_sd M^{-1}
                  and extract 2 ZYX Euler branches (n/f) -> up to 8 exact solutions!
        """
        p_w = [
            T_sd[0][3] - self.L_tool * T_sd[0][0],
            T_sd[1][3] - self.L_tool * T_sd[1][0],
            T_sd[2][3] - self.L_tool * T_sd[2][0],
        ]
        px, py, pz = p_w
        r2 = px * px + py * py
        if r2 < self.d1 * self.d1 - 1e-9:
            return []  # inside dead cylinder of shoulder offset d1

        r_horiz = math.sqrt(max(r2 - self.d1 * self.d1, 0.0))
        phi = math.atan2(py, px)

        # Two shoulder configurations: righty (arm on +y side of axis1) vs lefty
        shoulder_branches = [
            ("r", wrap_pi(phi - math.atan2(self.d1, r_horiz)), +r_horiz),
            ("l", wrap_pi(phi - math.atan2(self.d1, -r_horiz)), -r_horiz),
        ]

        D = (r_horiz * r_horiz + pz * pz - self.a2 ** 2 - self.a3 ** 2) / (2.0 * self.a2 * self.a3)
        if abs(D) > 1.0 + 1e-9:
            return []  # wrist center outside reach annulus
        D = clamp(D, -1.0, 1.0)

        solutions: List[Tuple[str, Vec]] = []
        M_inv = se3_inv(self.M)
        for s_flag, th1, x_plane in shoulder_branches:
            for e_flag, sign3 in [("u", -1.0), ("d", +1.0)]:
                th3 = math.atan2(sign3 * math.sqrt(max(1.0 - D * D, 0.0)), D)
                th2 = math.atan2(pz, x_plane) - math.atan2(
                    self.a3 * math.sin(th3), self.a2 + self.a3 * math.cos(th3)
                )
                th2, th3 = wrap_pi(th2), wrap_pi(th3)

                T_arm_inv = matmul(
                    matmul(exp_screw(self.S[2], -th3), exp_screw(self.S[1], -th2)),
                    exp_screw(self.S[0], -th1),
                )
                T_wrist = matmul(matmul(T_arm_inv, T_sd), M_inv)
                R_w = [row[:3] for row in T_wrist[:3]]

                for w_flag, th4, th5, th6 in self._zyx_euler_both(R_w):
                    solutions.append((f"{s_flag}{e_flag}{w_flag}", [th1, th2, th3, th4, th5, th6]))
        return solutions


# ---------------------------------------------------------------------------
# 4. Stanford RRPRRR Inverse Position Kinematics (MR §6.1.2, Fig. 6.6)
# ---------------------------------------------------------------------------
def ik_stanford_position(p_w: Vec, d1: float = 0.40, a2: float = 0.25) -> List[Tuple[str, float, float, float]]:
    """Exact closed-form (th1, th2, d3) for zero-offset RRPRRR Stanford arm."""
    px, py, pz = p_w
    r = math.hypot(px, py)
    s = pz - d1
    d3 = math.hypot(r, s) - a2
    if d3 < 0.0:
        return []
    th1_a = math.atan2(py, px)
    th2_a = math.atan2(s, r)
    return [
        ("branch 1", wrap_pi(th1_a), wrap_pi(th2_a), d3),
        ("branch 2", wrap_pi(th1_a + math.pi), wrap_pi(math.pi - th2_a), d3),
    ]


# ---------------------------------------------------------------------------
# 5. Demo & Self-Verification
# ---------------------------------------------------------------------------
def main() -> None:
    print("=== 1. 2R Planar Arm Analytic IK (MR §6.1) ===")
    L1, L2 = 1.0, 0.7
    target_xy = (1.1, 0.6)
    for name, t1, t2 in ik_2r_planar(target_xy[0], target_xy[1], L1, L2):
        x_chk = L1 * math.cos(t1) + L2 * math.cos(t1 + t2)
        y_chk = L1 * math.sin(t1) + L2 * math.sin(t1 + t2)
        err = math.hypot(x_chk - target_xy[0], y_chk - target_xy[1])
        print(f"  {name}: th1={math.degrees(t1):+7.2f} deg, th2={math.degrees(t2):+7.2f} deg | FK err={err:.2e}")
        assert err < 1e-12

    print("\n=== 2. 6R PUMA-Type Spherical-Wrist Decoupling (All 8 Branches) ===")
    puma = Puma6R(a2=0.4318, a3=0.4331, d1=0.1491, L_tool=0.10)
    q_true = [0.45, 0.55, -0.85, 0.70, 0.40, -0.60]
    T_sd = puma.fk(q_true)
    p_w = [
        round(T_sd[i][3] - puma.L_tool * T_sd[i][0], 4)
        for i in range(3)
    ]
    sols = puma.ik_all(T_sd)
    print(f"  Target wrist center p_w = {p_w}")
    print(f"  Found {len(sols)} distinct closed-form branches (l/r x u/d x n/f):")
    assert len(sols) == 8
    max_err = 0.0
    for flag, q in sols:
        err = frob_diff(puma.fk(q), T_sd)
        max_err = max(max_err, err)
        q_deg = [round(math.degrees(v), 1) for v in q]
        print(f"    [{flag}] q(deg)={q_deg} | ||FK(q)-T_sd||_F = {err:.2e}")
        assert err < 1e-11
    print(f"  Max Frobenius pose error across all 8 branches: {max_err:.2e}")

    print("\n=== 3. Wrist Singularity (Gimbal Lock, RVC §7.3.1 analog) ===")
    q_sing = [0.3, 0.4, -0.7, 0.35, math.pi / 2.0, 0.15]
    T_sing = puma.fk(q_sing)
    sols_sing = puma.ik_all(T_sing)
    _, q_rec = sols_sing[0]
    err_s = frob_diff(puma.fk(q_rec), T_sing)
    print(
        f"  True (th4, th5, th6) = ({q_sing[3]:.3f}, {q_sing[4]:.3f}, {q_sing[5]:.3f}), "
        f"th4 - th6 = {q_sing[3] - q_sing[5]:.3f}"
    )
    print(
        f"  Rec  (th4, th5, th6) = ({q_rec[3]:.3f}, {q_rec[4]:.3f}, {q_rec[5]:.3f}), "
        f"th4 - th6 = {q_rec[3] - q_rec[5]:.3f} | FK err={err_s:.2e}"
    )
    assert err_s < 1e-11

    print("\n=== 4. Stanford RRPRRR Inverse Position (MR §6.1.2) ===")
    p_target = [0.35, 0.45, 0.85]
    d1_s, a2_s = 0.40, 0.25
    for tag, t1, t2, d3 in ik_stanford_position(p_target, d1_s, a2_s):
        r_chk = (d3 + a2_s) * math.cos(t2)
        p_chk = [r_chk * math.cos(t1), r_chk * math.sin(t1), d1_s + (d3 + a2_s) * math.sin(t2)]
        err_p = norm([a - b for a, b in zip(p_chk, p_target)])
        print(f"  {tag}: th1={math.degrees(t1):+6.1f} deg, th2={math.degrees(t2):+6.1f} deg, d3={d3:.4f} m | err={err_p:.2e}")
        assert err_p < 1e-12

    print("\nAll Day 14 analytic IK assertions passed!")


if __name__ == "__main__":
    main()
