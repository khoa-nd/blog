#!/usr/bin/env python3
"""
Day 22 Lab — Time-Optimal Time Scaling in the (s, s_dot) Phase Plane
Implements Modern Robotics §9.4 (Lynch & Park):
  1. Path-projected dynamics: m(s) s_ddot + c(s) s_dot^2 + g(s) = tau
  2. Per-actuator acceleration bounds L(s, s_dot) <= s_ddot <= U(s, s_dot)
     including sign flip when m_i(s) < 0 and zero-inertia handling (MR §9.4.4)
  3. The 6-step (s, s_dot) phase-plane time-scaling algorithm (MR §9.4.2)
  4. Benchmarks:
       - 2P planar robot on a curved obstacle-avoidance bump (1-switch vs 3-switch)
       - Nonlinear 2R manipulator with M(theta), Christoffel Gamma(theta), gravity g(theta),
         and DC-motor speed-dependent torque limits
       - Time-optimal vs. torque-safe quintic polynomial & 80% feedback-headroom derating

Zero external dependencies (pure Python stdlib).
Run:
    python3 day-22-p04-time-optimal-time-scaling.py
"""
import math


# ---------------------------------------------------------------------------
# 1. CORE TIME-OPTIMAL PHASE-PLANE SOLVER (MR §9.4.1 – §9.4.4)
# ---------------------------------------------------------------------------
class PathConstrainedRobot:
    """
    Represents a robot confined to a geometric path theta(s), s in [0, 1],
    with projected dynamics:
        m(s) * s_ddot + c(s) * s_dot^2 + g(s) = tau
    and state-dependent torque bounds:
        tau_min(s, s_dot) <= tau <= tau_max(s, s_dot).
    """

    def __init__(self, dynamics_fn, torque_limits_fn, eps_inertia=1e-7):
        self.dynamics_fn = dynamics_fn
        self.torque_limits_fn = torque_limits_fn
        self.eps_inertia = eps_inertia

    def accel_bounds(self, s: float, sd: float):
        """
        Compute L(s, sd) and U(s, sd) from MR Eqs. (9.35)–(9.37).
        Returns (L, U, sat_low_idx, sat_high_idx, feasible).
        If m_i(s) == 0 (zero-inertia point), checks velocity constraint directly.
        """
        m_vec, c_vec, g_vec = self.dynamics_fn(s)
        t_min, t_max = self.torque_limits_fn(s, sd)
        L = -math.inf
        U = math.inf
        low_i = -1
        high_i = -1

        for i, (mi, ci, gi, lo, hi) in enumerate(zip(m_vec, c_vec, g_vec, t_min, t_max)):
            rhs_lo = lo - ci * sd * sd - gi
            rhs_hi = hi - ci * sd * sd - gi
            if abs(mi) < self.eps_inertia:
                # Zero-inertia point (MR §9.4.4): directly constrains sd
                if rhs_lo > 1e-12 or rhs_hi < -1e-12:
                    return 1.0, -1.0, i, i, False
                continue
            if mi > 0.0:
                li = rhs_lo / mi
                ui = rhs_hi / mi
            else:
                li = rhs_hi / mi
                ui = rhs_lo / mi
            if li > L:
                L = li
                low_i = i
            if ui < U:
                U = ui
                high_i = i

        return L, U, low_i, high_i, (L <= U + 1e-12)

    def velocity_limit(self, s: float, sd_cap: float = 25.0, iters: int = 42) -> float:
        """Find s_dot_lim(s) where L(s, s_dot) == U(s, s_dot) via binary search."""
        _, _, _, _, ok0 = self.accel_bounds(s, 0.0)
        if not ok0:
            return 0.0
        lo = 0.0
        hi = sd_cap
        # Expand upper cap if still feasible
        while self.accel_bounds(s, hi)[4] and hi < 200.0:
            hi *= 1.5
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            if self.accel_bounds(s, mid)[4]:
                lo = mid
            else:
                hi = mid
        return lo


def integrate_in_s(robot: PathConstrainedRobot, s_start: float, sd_start: float,
                   mode: str, direction: int, ds: float = 0.002,
                   s_stop: float = None):
    """
    Integrate d(sd^2)/ds = 2 * s_ddot in path coordinate s (exact equivalent of
    integrating s_ddot in time, since d(sd)/ds = s_ddot / sd => d(sd^2)/ds = 2*s_ddot).

    mode: 'U' (max acceleration) or 'L' (max deceleration)
    direction: +1 (forward in s) or -1 (backward in s)
    Returns (s_list, sd_list, status) where status is 'boundary', 'hit_limit', or 'hit_zero'.
    """
    if s_stop is None:
        s_stop = 1.0 if direction > 0 else 0.0

    s = s_start
    sd = max(0.0, sd_start)
    s_list = [s]
    sd_list = [sd]
    step = direction * ds

    def eval_sdd(sv, sdv):
        L, U, _, _, ok = robot.accel_bounds(sv, sdv)
        if not ok:
            return None
        return U if mode == 'U' else L

    def try_step(sv, sdv, h_try):
        sdd1 = eval_sdd(sv, sdv)
        if sdd1 is None:
            return None, None, 'hit_limit'
        v2 = sdv * sdv
        v2_mid = v2 + h_try * sdd1
        if v2_mid < 0.0:
            if abs(sdd1) > 1e-12:
                ds_z = -v2 / (2.0 * sdd1)
                if 0.0 < ds_z * direction <= abs(h_try):
                    return sv + ds_z, 0.0, 'hit_zero'
            return sv + h_try, 0.0, 'hit_zero'
        sdd2 = eval_sdd(sv + 0.5 * h_try, math.sqrt(v2_mid))
        if sdd2 is None:
            return None, None, 'hit_limit'
        v2_next = v2 + 2.0 * h_try * sdd2
        if v2_next < 0.0:
            return sv + h_try, 0.0, 'hit_zero'
        s_nx = sv + h_try
        sd_nx = math.sqrt(v2_next)
        if not robot.accel_bounds(s_nx, sd_nx)[4]:
            return None, None, 'hit_limit'
        return s_nx, sd_nx, 'ok'

    max_steps = int(abs(s_stop - s_start) / ds) * 4 + 200
    min_h = 1e-5
    for _ in range(max_steps):
        if (direction > 0 and s >= s_stop - 1e-12) or (direction < 0 and s <= s_stop + 1e-12):
            return s_list, sd_list, 'boundary'

        h = step
        if direction > 0 and s + h > s_stop:
            h = s_stop - s
        elif direction < 0 and s + h < s_stop:
            h = s_stop - s

        s_nx, sd_nx, st = try_step(s, sd, h)
        # Adaptive sub-stepping near tangency / zero-inertia points so coarse ds does not overshoot
        while st == 'hit_limit' and abs(h) > min_h:
            h *= 0.5
            s_nx, sd_nx, st = try_step(s, sd, h)

        if st == 'hit_limit':
            return s_list, sd_list, 'hit_limit'
        if st == 'hit_zero':
            s_list.append(s_nx)
            sd_list.append(0.0)
            return s_list, sd_list, 'hit_zero'

        s, sd = s_nx, sd_nx
        s_list.append(s)
        sd_list.append(sd)

    return s_list, sd_list, 'boundary'


def interp_curve(s_arr, sd_arr, s_q: float):
    """Linearly interpolate a monotonic s_arr curve (ascending or descending)."""
    if len(s_arr) < 2:
        return None
    asc = s_arr[-1] >= s_arr[0]
    s_lo = s_arr[0] if asc else s_arr[-1]
    s_hi = s_arr[-1] if asc else s_arr[0]
    if s_q < s_lo - 1e-12 or s_q > s_hi + 1e-12:
        return None
    if not asc:
        s_arr = s_arr[::-1]
        sd_arr = sd_arr[::-1]
    # Binary search
    lo, hi = 0, len(s_arr) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if s_arr[mid] <= s_q:
            lo = mid
        else:
            hi = mid
    denom = s_arr[hi] - s_arr[lo]
    alpha = 0.0 if abs(denom) < 1e-15 else (s_q - s_arr[lo]) / denom
    return sd_arr[lo] + alpha * (sd_arr[hi] - sd_arr[lo])


def find_crossing(s_a, sd_a, s_b, sd_b):
    """Find first intersection (s*, sd*) between ascending curve A and curve B."""
    for k in range(len(s_a) - 1):
        s0, s1 = s_a[k], s_a[k + 1]
        v_b0 = interp_curve(s_b, sd_b, s0)
        v_b1 = interp_curve(s_b, sd_b, s1)
        if v_b0 is None or v_b1 is None:
            continue
        d0 = sd_a[k] - v_b0
        d1 = sd_a[k + 1] - v_b1
        if d0 <= 0.0 and d1 >= 0.0:
            frac = 0.0 if abs(d1 - d0) < 1e-15 else -d0 / (d1 - d0)
            s_star = s0 + frac * (s1 - s0)
            sd_star = sd_a[k] + frac * (sd_a[k + 1] - sd_a[k])
            return k, s_star, sd_star
    return None


def solve_time_optimal(robot: PathConstrainedRobot, ds: float = 0.002):
    """
    Exact implementation of the 6-step Time-Scaling Algorithm (MR §9.4.2).
    Returns a dict with grid s, optimal s_dot(s), switch list S, travel time T_opt,
    and per-step saturation diagnostics.
    """
    # Step 2: Integrate s_ddot = L(s, s_dot) backward from (1, 0) -> curve F
    F_s_rev, F_sd_rev, _ = integrate_in_s(robot, 1.0, 0.0, mode='L', direction=-1, ds=ds, s_stop=0.0)
    F_s = F_s_rev[::-1]
    F_sd = F_sd_rev[::-1]

    switches = []          # List of (s_sw, sd_sw, transition_label)
    segments = []          # List of (mode, s_arr, sd_arr)

    s_cur, sd_cur = 0.0, 0.0

    for _outer in range(12):
        # Step 3: Integrate s_ddot = U(s, s_dot) forward from (s_cur, sd_cur) -> curve A_i
        A_s, A_sd, status = integrate_in_s(robot, s_cur, sd_cur, mode='U', direction=+1, ds=ds, s_stop=1.0)

        # Check if A_i crosses final braking curve F
        cross_F = find_crossing(A_s, A_sd, F_s, F_sd)
        if cross_F is not None:
            k_c, s_sw, sd_sw = cross_F
            seg_A_s = A_s[:k_c + 1] + [s_sw]
            seg_A_sd = A_sd[:k_c + 1] + [sd_sw]
            segments.append(('U', seg_A_s, seg_A_sd))
            switches.append((s_sw, sd_sw, 'acc->dec'))

            # Append tail of F from s_sw to 1.0
            tail_s = [s_sw] + [sv for sv in F_s if sv > s_sw]
            tail_sd = [sd_sw] + [sdv for sv, sdv in zip(F_s, F_sd) if sv > s_sw]
            segments.append(('L', tail_s, tail_sd))
            break

        if status != 'hit_limit':
            raise RuntimeError(f"Forward integration ended unexpectedly with status={status}")

        # Penetrated velocity limit curve at (s_lim, sd_lim)
        s_lim = A_s[-1]
        sd_lim = A_sd[-1]

        # Step 4: Binary search sd_0 in [0, sd_lim] so forward integration under L
        # from (s_lim, sd_0) just kisses velocity limit curve tangentially at (s_tan, sd_tan).
        # We track the closest-approach point on the highest SAFE (non-penetrating) curve,
        # which approaches (s_tan, sd_tan) strictly from below the velocity limit curve.
        sd_low, sd_high = 0.0, sd_lim
        safe_curve = None
        for _ in range(38):
            sd_test = 0.5 * (sd_low + sd_high)
            T_s, T_sd, st = integrate_in_s(robot, s_lim, sd_test, mode='L', direction=+1, ds=ds, s_stop=1.0)
            if st == 'hit_limit':
                sd_high = sd_test
            else:
                sd_low = sd_test
                safe_curve = (T_s, T_sd)

        if safe_curve is None:
            raise RuntimeError("Binary search could not find a safe deceleration curve from s_lim")

        # Locate tangency point (minimum clearance to velocity limit curve on the highest safe curve)
        T_s, T_sd = safe_curve
        best_gap = math.inf
        best_idx = 0
        for idx, (sv, sdv) in enumerate(zip(T_s, T_sd)):
            if sv <= s_lim + 1e-6 or sdv <= 1e-4:
                continue
            gap = robot.velocity_limit(sv) - sdv
            if gap < best_gap:
                best_gap = gap
                best_idx = idx
        # Step one grid point past the minimum clearance if it straddles the tangency cusp
        if best_idx + 1 < len(T_s) and T_sd[best_idx + 1] > 1e-4:
            if robot.velocity_limit(T_s[best_idx + 1]) > robot.velocity_limit(T_s[best_idx]):
                best_idx += 1
        s_tan, sd_tan = T_s[best_idx], T_sd[best_idx]

        # Step 5: Integrate L backward from (s_lim, sd_low) until it crosses A_i,
        # and append the verified safe_curve segment from s_lim to s_tan.
        B_s_rev, B_sd_rev, _ = integrate_in_s(robot, s_lim, sd_low, mode='L', direction=-1, ds=ds, s_stop=s_cur)
        B_s = B_s_rev[::-1] + [sv for sv in T_s if s_lim < sv <= s_tan]
        B_sd = B_sd_rev[::-1] + [sdv for sv, sdv in zip(T_s, T_sd) if s_lim < sv <= s_tan]

        cross_B = find_crossing(A_s, A_sd, B_s, B_sd)
        if cross_B is None:
            raise RuntimeError("Backward tangency deceleration curve did not intersect A_i")
        k_b, s_sw1, sd_sw1 = cross_B

        # Save A_i up to s_sw1, then decelerating bridge to s_tan
        segments.append(('U', A_s[:k_b + 1] + [s_sw1], A_sd[:k_b + 1] + [sd_sw1]))
        switches.append((s_sw1, sd_sw1, 'acc->dec'))

        bridge_s = [s_sw1] + [sv for sv in B_s if s_sw1 < sv < s_tan] + [s_tan]
        bridge_sd = [sd_sw1] + [sdv for sv, sdv in zip(B_s, B_sd) if s_sw1 < sv < s_tan] + [sd_tan]
        segments.append(('L', bridge_s, bridge_sd))

        # Step 6: Switch dec -> acc at (s_tan, sd_tan) and repeat Step 3
        switches.append((s_tan, sd_tan, 'dec->acc'))
        s_cur, sd_cur = s_tan, min(sd_tan, robot.velocity_limit(s_tan) * 0.999)

    # Stitch segments & compute total time T = integral_0^1 (1 / s_dot) ds
    # Using exact piecewise-constant-acceleration dt = 2*ds / (sd_k + sd_{k+1})
    s_all, sd_all, mode_all = [], [], []
    for mode, seg_s, seg_sd in segments:
        for idx in range(len(seg_s)):
            if s_all and abs(seg_s[idx] - s_all[-1]) < 1e-12:
                continue
            s_all.append(seg_s[idx])
            sd_all.append(seg_sd[idx])
            mode_all.append(mode)

    t_all = [0.0]
    for k in range(len(s_all) - 1):
        ds_k = s_all[k + 1] - s_all[k]
        sd_avg = 0.5 * (sd_all[k] + sd_all[k + 1])
        dt_k = ds_k / max(sd_avg, 1e-6)
        t_all.append(t_all[-1] + dt_k)

    # Verify torque bounds and saturation along the entire trajectory
    max_util = 0.0
    min_peak_util = 1.0
    for k in range(1, len(s_all) - 1):
        s_k, sd_k, m_k = s_all[k], sd_all[k], mode_all[k]
        L, U, _, _, ok = robot.accel_bounds(s_k, sd_k)
        sdd_k = U if m_k == 'U' else L
        m_vec, c_vec, g_vec = robot.dynamics_fn(s_k)
        t_min, t_max = robot.torque_limits_fn(s_k, sd_k)
        taus = [mi * sdd_k + ci * sd_k * sd_k + gi for mi, ci, gi in zip(m_vec, c_vec, g_vec)]
        utils = []
        for tau, lo, hi in zip(taus, t_min, t_max):
            half = 0.5 * (hi - lo)
            mid = 0.5 * (hi + lo)
            utils.append(abs(tau - mid) / max(half, 1e-9))
        peak_u = max(utils)
        max_util = max(max_util, peak_u)
        min_peak_util = min(min_peak_util, peak_u)

    return {
        's': s_all,
        'sd': sd_all,
        't': t_all,
        'mode': mode_all,
        'switches': switches,
        'T_opt': t_all[-1],
        'max_util': max_util,
        'min_peak_util': min_peak_util,
    }


def min_quintic_time(robot: PathConstrainedRobot, n_samples: int = 200) -> float:
    """Find shortest duration T for a quintic time scaling that respects all torque limits."""
    def feasible(T: float) -> bool:
        for k in range(n_samples + 1):
            u = k / n_samples
            s = 10 * u**3 - 15 * u**4 + 6 * u**5
            sd = (30 * u**2 - 60 * u**3 + 30 * u**4) / T
            sdd = (60 * u - 180 * u**2 + 120 * u**3) / (T * T)
            L, U, _, _, ok = robot.accel_bounds(s, sd)
            if not ok or sdd < L - 1e-9 or sdd > U + 1e-9:
                return False
        return True

    lo, hi = 0.05, 0.2
    while not feasible(hi) and hi < 60.0:
        hi *= 1.5
    for _ in range(32):
        mid = 0.5 * (lo + hi)
        if feasible(mid):
            hi = mid
        else:
            lo = mid
    return hi


# ---------------------------------------------------------------------------
# 2. EXPERIMENT 1: 2P PLANAR ROBOT ON AN OBSTACLE-AVOIDANCE CURVE
# ---------------------------------------------------------------------------
def make_2p_bump_robot(amp: float = 0.35, sigma: float = 0.14, f_max: float = 10.0):
    """
    2-DOF planar prismatic robot (m_x = 1 kg, m_y = 1 kg) moving along:
        x(s) = s
        y(s) = amp * exp(-((s - 0.5)^2) / (2 * sigma^2))
    At s = 0.5 (apex of bump), y'(0.5) = 0 and y''(0.5) = -amp / sigma^2,
    creating a classic velocity-limit valley in the (s, s_dot) phase plane!
    """
    def dynamics_fn(s: float):
        dx = 1.0
        ddx = 0.0
        z = (s - 0.5) / sigma
        y = amp * math.exp(-0.5 * z * z)
        dy = -(z / sigma) * y
        ddy = ((z * z - 1.0) / (sigma * sigma)) * y
        # m(s) = [dx, dy], c(s) = [ddx, ddy], g(s) = [0, 0]
        return [dx, dy], [ddx, ddy], [0.0, 0.0]

    def torque_limits_fn(s: float, sd: float):
        return [-f_max, -f_max], [f_max, f_max]

    return PathConstrainedRobot(dynamics_fn, torque_limits_fn)


# ---------------------------------------------------------------------------
# 3. EXPERIMENT 2: NONLINEAR 2R ARM WITH GRAVITY, CORIOLIS & DC MOTOR LIMITS
# ---------------------------------------------------------------------------
def make_2r_arm_robot(tau_stall=(28.0, 14.0), omega_noload=(None, None), derate: float = 1.0):
    """
    2R planar manipulator in a vertical plane (MR §8.1 dynamics):
        m1 = 2.0 kg, L1 = 0.8 m (CoM at L1)
        m2 = 1.2 kg, L2 = 0.7 m (CoM at L2), g_acc = 9.81 m/s^2
    Curved joint-space path:
        theta1(s) = -0.3 + 1.8 * s
        theta2(s) =  0.5 + 1.1 * s + 0.55 * sin(2 * pi * s)
    """
    m1, L1 = 2.0, 0.8
    m2, L2 = 1.2, 0.7
    g_acc = 9.81

    def path_derivs(s: float):
        th1 = -0.3 + 1.8 * s
        th2 = 0.5 + 1.1 * s + 0.55 * math.sin(2.0 * math.pi * s)
        d1 = 1.8
        d2 = 1.1 + 0.55 * 2.0 * math.pi * math.cos(2.0 * math.pi * s)
        dd1 = 0.0
        dd2 = -0.55 * (2.0 * math.pi) ** 2 * math.sin(2.0 * math.pi * s)
        return (th1, th2), (d1, d2), (dd1, dd2)

    def dynamics_fn(s: float):
        (th1, th2), (d1, d2), (dd1, dd2) = path_derivs(s)
        c2 = math.cos(th2)
        s2 = math.sin(th2)

        # Mass matrix M(theta)
        M11 = (m1 + m2) * L1**2 + m2 * L2**2 + 2.0 * m2 * L1 * L2 * c2
        M12 = m2 * L2**2 + m2 * L1 * L2 * c2
        M22 = m2 * L2**2

        # m(s) = M(theta) * theta'(s)
        m_s = [M11 * d1 + M12 * d2, M12 * d1 + M22 * d2]

        # Coriolis / centrifugal h(theta, theta') = theta'^T Gamma(theta) theta'
        h_coeff = m2 * L1 * L2 * s2
        cor1 = -h_coeff * (2.0 * d1 * d2 + d2 * d2)
        cor2 = h_coeff * (d1 * d1)

        # c(s) = M(theta) * theta''(s) + theta'^T Gamma(theta) theta'
        c_s = [M11 * dd1 + M12 * dd2 + cor1, M12 * dd1 + M22 * dd2 + cor2]

        # Gravity g(theta)
        g1 = (m1 + m2) * g_acc * L1 * math.cos(th1) + m2 * g_acc * L2 * math.cos(th1 + th2)
        g2 = m2 * g_acc * L2 * math.cos(th1 + th2)
        return m_s, c_s, [g1, g2]

    def torque_limits_fn(s: float, sd: float):
        _, (d1, d2), _ = path_derivs(s)
        qdots = (d1 * sd, d2 * sd)
        t_min, t_max = [], []
        for qd, ts, wnl in zip(qdots, tau_stall, omega_noload):
            ts_eff = ts * derate
            if wnl is None:
                t_min.append(-ts_eff)
                t_max.append(+ts_eff)
            else:
                # DC motor linear torque-speed envelope (MR §8.9.1 & §9.4)
                # tau_max(qd) = ts * (1 - qd / wnl), tau_min(qd) = -ts * (1 + qd / wnl)
                t_max.append(ts_eff * (1.0 - qd / wnl))
                t_min.append(-ts_eff * (1.0 + qd / wnl))
        return t_min, t_max

    return PathConstrainedRobot(dynamics_fn, torque_limits_fn)


# ---------------------------------------------------------------------------
# 4. MAIN VERIFICATION RUNNER
# ---------------------------------------------------------------------------
def main():
    print("=" * 72)
    print("DAY 22 LAB: TIME-OPTIMAL TIME SCALING IN THE (s, s_dot) PHASE PLANE")
    print("=" * 72)

    # --- Experiment 1A: Gentle bump -> 1-Switch Bang-Bang ---
    bot_gentle = make_2p_bump_robot(amp=0.04, sigma=0.22, f_max=10.0)
    res_gentle = solve_time_optimal(bot_gentle, ds=0.002)
    t_q_gentle = min_quintic_time(bot_gentle)
    print("\n[1A] 2P Obstacle-Bump (Gentle: A=0.04, sigma=0.22, F_max=10 N)")
    print(f"     Velocity limit at apex s=0.5 : {bot_gentle.velocity_limit(0.5):.3f} /s")
    print(f"     Switches S                   : {[(round(sw[0], 3), round(sw[1], 3), sw[2]) for sw in res_gentle['switches']]}")
    print(f"     Time-Optimal T*              : {res_gentle['T_opt']:.4f} s")
    print(f"     Torque-Safe Quintic T_quint  : {t_q_gentle:.4f} s  (Time-Optimal is {t_q_gentle / res_gentle['T_opt']:.2f}x faster)")
    print(f"     Actuator saturation range    : {res_gentle['min_peak_util']*100:.1f}% .. {res_gentle['max_util']*100:.1f}%")
    assert len(res_gentle['switches']) == 1, "Expected 1-switch bang-bang"
    assert res_gentle['max_util'] <= 1.005, "Torque limit violated!"

    # --- Experiment 1B: Sharp bump -> 3-Switch Multi-Dip (MR Fig. 9.13) ---
    bot_sharp = make_2p_bump_robot(amp=0.35, sigma=0.14, f_max=10.0)
    res_sharp = solve_time_optimal(bot_sharp, ds=0.002)
    t_q_sharp = min_quintic_time(bot_sharp)
    print("\n[1B] 2P Obstacle-Bump (Sharp Chicane: A=0.35, sigma=0.14, F_max=10 N)")
    print(f"     Velocity limit at apex s=0.5 : {bot_sharp.velocity_limit(0.5):.3f} /s (analytic sqrt(F*sigma^2/A) = {math.sqrt(10.0*0.14**2/0.35):.3f} /s)")
    print(f"     Switches S ({len(res_sharp['switches'])} switches)      :")
    for idx, (s_sw, sd_sw, label) in enumerate(res_sharp['switches'], 1):
        print(f"       s_{idx} = {s_sw:.4f}, s_dot_{idx} = {sd_sw:.3f} /s  ({label})")
    print(f"     Time-Optimal T*              : {res_sharp['T_opt']:.4f} s")
    print(f"     Torque-Safe Quintic T_quint  : {t_q_sharp:.4f} s  (Time-Optimal is {t_q_sharp / res_sharp['T_opt']:.2f}x faster)")
    print(f"     Actuator saturation range    : {res_sharp['min_peak_util']*100:.1f}% .. {res_sharp['max_util']*100:.1f}%")
    assert len(res_sharp['switches']) >= 3, "Expected multi-switch solution around velocity limit valley"
    assert res_sharp['max_util'] <= 1.005, "Torque limit violated!"

    # --- Experiment 2: Full Nonlinear 2R Arm (Constant vs DC Motor vs 80% Derated) ---
    arm_const = make_2r_arm_robot(tau_stall=(60.0, 24.0), omega_noload=(None, None), derate=1.0)
    res_arm_c = solve_time_optimal(arm_const, ds=0.002)
    t_q_arm_c = min_quintic_time(arm_const)

    arm_dc = make_2r_arm_robot(tau_stall=(60.0, 24.0), omega_noload=(8.0, 10.0), derate=1.0)
    res_arm_dc = solve_time_optimal(arm_dc, ds=0.002)

    arm_safe = make_2r_arm_robot(tau_stall=(60.0, 24.0), omega_noload=(8.0, 10.0), derate=0.80)
    res_arm_safe = solve_time_optimal(arm_safe, ds=0.002)

    print("\n[2] Nonlinear 2R Arm (Gravity + Coriolis + Curved Joint Path)")
    print(f"     Constant torque limits (100%): T* = {res_arm_c['T_opt']:.4f} s  ({len(res_arm_c['switches'])} switches) vs Quintic = {t_q_arm_c:.4f} s ({t_q_arm_c/res_arm_c['T_opt']:.2f}x faster)")
    print(f"     DC speed-dependent limits    : T* = {res_arm_dc['T_opt']:.4f} s  ({len(res_arm_dc['switches'])} switches)  [back-EMF shrinks high-speed torque]")
    print(f"     80% derated (20% FB headroom): T* = {res_arm_safe['T_opt']:.4f} s  (+{(res_arm_safe['T_opt']/res_arm_dc['T_opt']-1)*100:.1f}% time cost for robust feedback margin)")
    assert res_arm_c['T_opt'] < res_arm_dc['T_opt'] < res_arm_safe['T_opt']
    assert res_arm_c['max_util'] <= 1.005 and res_arm_dc['max_util'] <= 1.005

    print("\nAll Day 22 phase-plane time-scaling assertions PASSED.")


if __name__ == "__main__":
    main()
