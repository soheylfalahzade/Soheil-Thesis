"""E13 core (pure Python, no CARLA): dilemma-zone test and the delay-rollout model used by the predictive candidate.
Vehicles of an approach are (dist_m to the stop line, speed_mps) pairs. Time is relative to 'now' (s).
Model of one approach (FIFO, single stream): a vehicle that is stopped at the stop line has arrival time 0; a moving vehicle arrives at its ETA = dist / max(speed, v_min);
vehicles beyond the sensing range are represented by a fluid arrival stream (rate lam, first arrival after range / v_free). Departures are spaced by the saturation headway h and
can only happen inside a green window; the first departure of a window that started from red is delayed by the start-up lost time u. delay_i = departure_i - arrival_i.
Cost of a plan = sum of delays + w_max * N * max delay (the second term mirrors J_normal = mean stopped time + 0.1 * max wait); vehicles not served inside the horizon get
(horizon - arrival) + tail. Plans: keep the current phase for tau seconds, then switch (lost = yellow + all-red seconds without service), or never switch."""
from typing import Dict, List, Optional, Sequence, Tuple

INF = float("inf")


def in_dilemma(d: float, v: float, yellow: float = 3.0, decel: float = 3.0, react: float = 1.0) -> bool:
    """A vehicle can neither stop before the line nor clear it within the yellow: d_clear = v*yellow < d < d_stop = v*react + v^2/(2*decel)."""
    if v < 1.0:
        return False
    return v * yellow < d < v * react + v * v / (2.0 * decel)


def arrival_times(vehs: Sequence[Tuple[float, float]], v_min: float = 2.0, queue_len: float = 50.0) -> List[float]:
    out = []
    for d, v in vehs:
        if v < 0.5 and d <= queue_len:
            out.append(0.0)
        else:
            out.append(d / max(v, v_min))
    return sorted(out)


def fluid_arrivals(lam: float, t_first: float, horizon: float) -> List[float]:
    if lam <= 1e-6:
        return []
    out, t = [], t_first + 0.5 / lam
    while t < horizon:
        out.append(t)
        t += 1.0 / lam
    return out


def service(arrivals: Sequence[float], windows: Sequence[Tuple[float, float]], h: float, u: float, horizon: float, tail: float,
            ongoing_until_start: Optional[float] = None) -> Tuple[List[float], int]:
    """FIFO service of sorted arrival times through green windows. The first window may be 'ongoing' (already discharging: no start-up loss) when ongoing_until_start is not None,
    in which case its service starts at max(window start, ongoing_until_start) (use the remaining start-up loss, 0 if already over). Returns (delays, n_unserved)."""
    delays, unserved, last = [], 0, -INF
    for a in sorted(arrivals):
        t_dep = None
        for j, (s, e) in enumerate(windows):
            start = s + (u if not (j == 0 and ongoing_until_start is not None) else ongoing_until_start)
            cand = max(a, last + h, start)
            if cand <= e - 1e-9:
                t_dep = cand
                break
        if t_dep is None:
            unserved += 1
            delays.append(max(horizon - a, 0.0) + tail)
        else:
            last = t_dep
            delays.append(t_dep - a)
    return delays, unserved


def plan_cost(per_app_arrivals: Dict[str, List[float]], phase_of: Dict[str, int], windows: Dict[int, List[Tuple[float, float]]], h: float, u: float, horizon: float, tail: float,
              w_max: float, ongoing: Dict[int, Optional[float]]) -> float:
    """Each approach is served on its own (own lanes) through the green windows of its phase."""
    all_delays: List[float] = []
    for a, arr in per_app_arrivals.items():
        ph = phase_of[a]
        d, _ = service(arr, windows.get(ph, []), h, u, horizon, tail, ongoing.get(ph))
        all_delays += d
    if not all_delays:
        return 0.0
    return sum(all_delays) + w_max * len(all_delays) * max(all_delays)


def choose_switch(cur: int, per_app_arrivals: Dict[str, List[float]], phase_of: Dict[str, int], t_in_phase: float, dt: float, min_green: float, max_green: float, lost: float,
                  h: float, u: float, horizon: float, tail: float, w_max: float, margin: float, grid: float = 2.0, sigmas: Sequence[float] = (0.0, 15.0)) -> Tuple[bool, Dict[str, float]]:
    """Plans: keep the current phase for the whole horizon, or serve it for tau seconds, switch (lost seconds without service), serve the other phase for sigma seconds and then,
    if sigma is finite, switch back (lost again) and serve the first phase until the horizon. sigma = 0 stands for 'other phase until the horizon' (no switch back);
    finite sigmas are min_green and the given values. Returns (switch_now, info): switch now only if the earliest allowed switch time is now and the best plan starting
    with a switch now beats every other plan by more than `margin`."""
    oth = 1 - cur
    tau_min = max(0.0, min_green - (t_in_phase + dt))
    tau_max = max(tau_min, min(horizon - lost - 1.0, max_green - (t_in_phase + dt)))
    rem_start = max(0.0, u - t_in_phase)                       # start-up loss still to come for the phase that is green now
    taus, x = [], tau_min
    while x < tau_max - 1e-9:
        taus.append(x)
        x += grid
    taus.append(tau_max)
    n_oth = max([sum(1 for x_ in arr if x_ <= lost + 6.0) for a, arr in per_app_arrivals.items() if phase_of[a] == oth] or [0])
    s_clear = u + h * n_oth                                     # time the other phase needs to clear what is waiting / about to arrive
    sig = [0.0] + sorted({round(x_, 3) for x_ in (min_green, s_clear, s_clear + 6.0) + tuple(sigmas) if 0.0 < x_ <= horizon - lost})
    cost: Dict[float, float] = {}
    for tau in taus:
        best = INF
        for sg in sig:
            wc = [(0.0, tau)] if tau > 0 else []
            if sg == 0.0:
                wo = [(tau + lost, horizon)]
            else:
                wo = [(tau + lost, min(tau + lost + sg, horizon))]
                back = tau + lost + sg + lost
                if back < horizon - 1.0:
                    wc = wc + [(back, horizon)]
            c = plan_cost(per_app_arrivals, phase_of, {cur: wc, oth: wo}, h, u, horizon, tail, w_max, {cur: rem_start if tau > 0 else None, oth: None})
            best = min(best, c)
        cost[tau] = best
    keep = plan_cost(per_app_arrivals, phase_of, {cur: [(0.0, horizon)], oth: []}, h, u, horizon, tail, w_max, {cur: rem_start, oth: None})
    best_other = min([keep] + [c for t, c in cost.items() if t > tau_min + 1e-9], default=keep)
    now = cost[tau_min]
    switch = (tau_min <= 1e-9) and (now + margin < best_other)
    return switch, dict(cost_now=now, cost_keep=keep, best_other=best_other, tau_min=tau_min, tau_best=min(cost, key=cost.get))


def interlock_update(t: float, red_until: float, il_t0: Optional[float], phase_changed: bool, box_stop: int, all_red: float, max_ext: float, dt: float) -> Tuple[float, Optional[float], bool]:
    """Box-clearance interlock: after a phase change the all-red lasts at least `all_red`; once it would end, it is extended one control step at a time while at least one vehicle is stopped
    in the junction box, but never beyond all_red + max_ext seconds after the phase change. Returns (red_until, il_t0, extended)."""
    if phase_changed:
        il_t0 = t
    extended = False
    if il_t0 is not None and t >= red_until:
        if box_stop >= 1 and (t - il_t0) < all_red + max_ext:
            red_until, extended = t + dt, True
        else:
            il_t0 = None
    return red_until, il_t0, extended
