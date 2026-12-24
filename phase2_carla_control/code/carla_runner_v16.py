"""Closed-loop CARLA runner for ONE junction (client on Windows, venv carla_venv).

Policies: fixed | preempt (fixed + naive preemption) | maxpressure | fuzzy (our controller).
Every result line is tagged source=CARLA. Metrics come from CARLA ground truth, not from the
(possibly noisy) observations the controller sees. Run in CARLA 0.9.16 on one junction (Town05_Opt).

Known limits: two phases only, no protected left turn, no separate all-red (controller yellow only),
other junctions keep their own CARLA light programs, Traffic Manager is not bit-exact deterministic.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import random
import time
from collections import defaultdict
from typing import Dict, Optional

import carla

from carla_adapter import CarlaJunctionIO, build_config, load_spec, visibility_from_weather, wrap_deg
from junction_controller import FuzzyJunctionController
from junction_model import EMERGENCY_CLASSES, Decision
from perception_noise import NoiseConfig, PerceptionNoise
import e13_core as _e13

EXCLUDE = ("ambulance", "police", "firetruck", "carlacola", "cybertruck", "european_hgv", "fusorosa")


# ----------------------------------------------------------------------------- policies
class _Machine:
    def __init__(self, yellow: float = 3.0, phase0: int = 0) -> None:
        self.yellow, self.phase, self.t, self.yel, self.pend = yellow, phase0, 0.0, 0.0, None

    def advance(self, dt: float, want: Optional[int]):
        if self.yel > 0.0:
            self.yel -= dt
            if self.yel <= 1e-9:
                self.phase, self.pend, self.yel, self.t = self.pend, None, 0.0, 0.0
                return self.phase, False
            return self.phase, True
        self.t += dt
        if want is not None and want != self.phase:
            self.pend, self.yel = want, self.yellow
            return self.phase, True
        return self.phase, False


class FixedTime(_Machine):
    def __init__(self, green: float = 30.0, **kw) -> None:
        super().__init__(**kw)
        self.green = green

    def _cycle(self, dt: float) -> Optional[int]:
        return 1 - self.phase if (self.yel <= 0.0 and self.t + dt >= self.green) else None

    def step(self, obs, dt: float) -> Decision:
        ph, y = self.advance(dt, self._cycle(dt))
        return Decision(obs.t, ph, y, "fixed", "", {}, (), ())


class FixedPreempt(FixedTime):
    def __init__(self, phase_of: Dict[str, int], **kw) -> None:
        super().__init__(**kw)
        self.phase_of = phase_of

    def step(self, obs, dt: float) -> Decision:
        want_em = None
        for tr in obs.emergencies:
            if tr.conf >= 0.6 and tr.track_age_s >= 1.0 and tr.cls in EMERGENCY_CLASSES:
                want_em = self.phase_of[tr.approach]
                break
        reason, want = "", None
        if want_em is not None:
            reason = f"emergency[preempt]: phase {want_em}"
            if want_em == self.phase and self.yel <= 0.0:
                self.t = min(self.t, self.green - 2.0 * dt)
            elif self.yel <= 0.0 and self.t >= 4.0:
                want = want_em
        else:
            want = self._cycle(dt)
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, "fixed+preempt", reason, {}, (), ())


class MaxPressure(_Machine):
    def __init__(self, phases: Dict[int, tuple], min_green: float = 10.0, max_green: float = 60.0, margin: float = 0.0, beta: float = 0.0, **kw) -> None:
        super().__init__(**kw)
        self.phases, self.min_green, self.max_green, self.margin = phases, min_green, max_green, margin
        self.beta, self.exit_q, self.wants_exit = beta, {}, beta != 0.0

    def step(self, obs, dt: float) -> Decision:
        pr = {p: float(sum(obs.approaches[a].queue - self.beta * self.exit_q.get(a, 0.0) for a in apps if a in obs.approaches))
              for p, apps in self.phases.items()}
        want = None
        if self.yel <= 0.0:
            cur, oth = self.phase, 1 - self.phase
            if self.t + dt >= self.max_green or (self.t + dt >= self.min_green and pr[oth] > pr[cur] + self.margin):
                want = oth
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, "maxpressure", "", pr, (), ())


class ScheduledMP(MaxPressure):
    """E11: queue-pressure with min/max green interpolated between set a (light load) and set b (heavy load) by an EMA of the total queue."""
    def __init__(self, phases: Dict[int, tuple], a: dict, b: dict, theta_lo: float, theta_hi: float, tau: float = 60.0, **kw) -> None:
        super().__init__(phases, min_green=float(a["min_green"]), max_green=float(a["max_green"]), **kw)
        self.a, self.b, self.lo, self.hi, self.tau = a, b, float(theta_lo), float(theta_hi), float(tau)
        self.load, self.w, self._w_sum, self._n = None, 0.0, 0.0, 0

    def step(self, obs, dt: float) -> Decision:
        q = float(sum(ap.queue for ap in obs.approaches.values()))
        self.load = q if self.load is None else self.load + (dt / self.tau) * (q - self.load)
        w = 0.0 if self.hi <= self.lo else min(1.0, max(0.0, (self.load - self.lo) / (self.hi - self.lo)))
        self.w, self._w_sum, self._n = w, self._w_sum + w, self._n + 1
        self.min_green = (1.0 - w) * float(self.a["min_green"]) + w * float(self.b["min_green"])
        self.max_green = (1.0 - w) * float(self.a["max_green"]) + w * float(self.b["max_green"])
        return super().step(obs, dt)

    @property
    def w_mean(self) -> float:
        return self._w_sum / max(self._n, 1)


class _E13(_Machine):
    """Base of the E13 candidates: vehicle lists per approach (self.arr, set by the runner) and the emergency overlay (same rule as FixedPreempt)."""
    wants_arr = True
    mode_name = "e13"

    def __init__(self, phases: Dict[int, tuple], phase_of: Dict[str, int], min_green: float = 7.0, max_green: float = 60.0, emergency: bool = True, **kw) -> None:
        super().__init__(**kw)
        self.phases, self.phase_of, self.min_green, self.max_green, self.emergency = phases, phase_of, float(min_green), float(max_green), bool(emergency)
        self.arr: Dict[str, list] = {}

    def _em(self, obs, dt: float):
        if not self.emergency:
            return None
        want_em = None
        for tr in obs.emergencies:
            if tr.conf >= 0.6 and tr.track_age_s >= 1.0 and tr.cls in EMERGENCY_CLASSES:
                want_em = self.phase_of[tr.approach]
                break
        if want_em is None:
            return None
        want = None
        if not (want_em == self.phase and self.yel <= 0.0) and self.yel <= 0.0 and self.t >= 4.0:
            want = want_em
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, self.mode_name, "emergency[preempt]: phase %d" % want_em, {}, (), ())

    def _veh(self, ph: int):
        out = []
        for a in self.phases[ph]:
            out += self.arr.get(a, [])
        return out

    def _demand(self, ph: int, eta_lim: float, v_min: float = 2.0, queue_len: float = 50.0) -> bool:
        return any((v < 0.5 and d <= queue_len) or (v >= 0.5 and d / max(v, v_min) <= eta_lim) for d, v in self._veh(ph))


class MPArrivals(_E13):
    mode_name = "mp_arr"

    def __init__(self, phases, phase_of, t_pred: float = 6.0, margin: float = 0.0, v_min: float = 2.0, **kw) -> None:
        super().__init__(phases, phase_of, **kw)
        self.t_pred, self.margin, self.v_min = float(t_pred), float(margin), float(v_min)

    def _pressure(self, ph: int) -> float:
        n = 0.0
        for d, v in self._veh(ph):
            if v < 0.5:
                n += 1.0 if d <= 50.0 else 0.0
            elif d / max(v, self.v_min) <= self.t_pred:
                n += 1.0
        return n

    def step(self, obs, dt: float) -> Decision:
        d_em = self._em(obs, dt)
        if d_em is not None:
            return d_em
        pr = {p: self._pressure(p) for p in self.phases}
        want = None
        if self.yel <= 0.0:
            cur, oth = self.phase, 1 - self.phase
            if self.t + dt >= self.max_green or (self.t + dt >= self.min_green and pr[oth] > pr[cur] + self.margin):
                want = oth
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, "mp_arr", "", pr, (), ())


class ActuatedVA(_E13):
    mode_name = "va"

    def __init__(self, phases, phase_of, passage: float = 3.0, det_range: float = 50.0, dz_protect: bool = True, v_min: float = 2.0, opp_eta: float = 10.0, yellow_s: float = 3.0, **kw) -> None:
        super().__init__(phases, phase_of, **kw)
        self.passage, self.det_range, self.dz_protect, self.v_min, self.opp_eta, self.yellow_s = float(passage), float(det_range), bool(dz_protect), float(v_min), float(opp_eta), float(yellow_s)

    def _call(self, ph: int) -> bool:
        return any((v < 0.5 and d <= self.det_range) or (v >= 0.5 and d <= self.det_range and d / max(v, self.v_min) <= self.passage) for d, v in self._veh(ph))

    def step(self, obs, dt: float) -> Decision:
        d_em = self._em(obs, dt)
        if d_em is not None:
            return d_em
        want, why = None, ""
        if self.yel <= 0.0:
            cur, oth = self.phase, 1 - self.phase
            tt = self.t + dt
            if self._demand(oth, self.opp_eta):
                if tt >= self.max_green:
                    want, why = oth, "max-out"
                elif tt >= self.min_green and not self._call(cur) and not (self.dz_protect and any(_e13.in_dilemma(d, v, self.yellow_s) for d, v in self._veh(cur))):
                    want, why = oth, "gap-out"
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, "va", why, {}, (), ())


class RolloutMPC(_E13):
    mode_name = "mpc"

    def __init__(self, phases, phase_of, horizon: float = 40.0, lost: float = 5.0, h: float = 2.0, u: float = 2.0, tail: float = 10.0, w_max: float = 0.1, margin: float = 0.5,
                 v_min: float = 2.0, det_range: float = 70.0, zone: float = 20.0, lam_tau: float = 30.0, v_free0: float = 8.0, dz_protect: bool = True, yellow_s: float = 3.0, **kw) -> None:
        super().__init__(phases, phase_of, **kw)
        self.horizon, self.lost, self.h, self.u, self.tail, self.w_max, self.margin = float(horizon), float(lost), float(h), float(u), float(tail), float(w_max), float(margin)
        self.v_min, self.det_range, self.zone, self.lam_tau, self.dz_protect, self.yellow_s = float(v_min), float(det_range), float(zone), float(lam_tau), bool(dz_protect), float(yellow_s)
        self.lam: Dict[str, float] = {}
        self.vfree = float(v_free0)

    def _flux(self, dt: float) -> None:
        k = min(1.0, dt / self.lam_tau)
        for a in self.phase_of:
            inst = sum(v for d, v in self.arr.get(a, []) if self.det_range - self.zone <= d <= self.det_range and v > 1.0) / self.zone
            self.lam[a] = self.lam.get(a, 0.0) + k * (inst - self.lam.get(a, 0.0))
        sp = [v for a in self.arr for d, v in self.arr[a] if v > 3.0]
        if sp:
            self.vfree += k * (sum(sp) / len(sp) - self.vfree)

    def _per_app(self) -> Dict[str, list]:
        out = {}
        for a in self.phase_of:
            out[a] = sorted(_e13.arrival_times(self.arr.get(a, []), self.v_min) + _e13.fluid_arrivals(self.lam.get(a, 0.0), self.det_range / max(self.vfree, 1.0), self.horizon))
        return out

    def step(self, obs, dt: float) -> Decision:
        d_em = self._em(obs, dt)
        if d_em is not None:
            return d_em
        self._flux(dt)
        want, why, pr = None, "", {}
        if self.yel <= 0.0:
            cur, oth = self.phase, 1 - self.phase
            tt = self.t + dt
            if tt >= self.max_green:
                if self._demand(oth, 15.0):
                    want, why = oth, "max-out"
            else:
                sw, info = _e13.choose_switch(cur, self._per_app(), self.phase_of, self.t, dt, self.min_green, self.max_green, self.lost, self.h, self.u, self.horizon, self.tail, self.w_max, self.margin)
                pr = {0: float(info["cost_now"]), 1: float(info["best_other"])}
                if sw and not (self.dz_protect and any(_e13.in_dilemma(d, v, self.yellow_s) for d, v in self._veh(cur))):
                    want, why = oth, "rollout"
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, "mpc", why, pr, (), ())


def _straight_route(tm, v) -> None:
    try:
        tm.set_route(v, ["Straight"] * 8)
    except Exception as e:
        print("WARN straight route:", e)


class ActuatedSB(_E13):
    """E14 realistic actuated baseline: presence detectors at the stop bar only (zone d <= `zone` m), no advance detection, no ETA. The other phase gets a call when a vehicle is in its stop-bar zone;
    the green phase ends by gap-out (no occupancy of its stop-bar zone for `gap` s, after min green) or max-out. Rests in the current phase when there is no call."""
    mode_name = "act_sb"

    def __init__(self, phases, phase_of, gap: float = 3.0, zone: float = 9.0, **kw) -> None:
        super().__init__(phases, phase_of, **kw)
        self.gap, self.zone = float(gap), float(zone)
        self.clock = 0.0
        self.occ_t = {p: -1e9 for p in phases}

    def _occ(self, ph: int) -> bool:
        return any(d <= self.zone for d, v in self._veh(ph))

    def step(self, obs, dt: float) -> Decision:
        d_em = self._em(obs, dt)
        if d_em is not None:
            return d_em
        self.clock += dt
        for p in self.phases:
            if self._occ(p):
                self.occ_t[p] = self.clock
        want, why = None, ""
        if self.yel <= 0.0:
            cur, oth = self.phase, 1 - self.phase
            tt = self.t + dt
            if self._occ(oth):
                if tt >= self.max_green:
                    want, why = oth, "max-out"
                elif tt >= self.min_green and self.clock - self.occ_t[cur] >= self.gap:
                    want, why = oth, "gap-out"
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, "act_sb", why, {}, (), ())


class ActuatedVAG(ActuatedVA):
    """E14 L1 candidate: ActuatedVA plus a starvation guard: after min green, switch when the longest wait of a stopped vehicle of the other phase reaches `wait_guard` s."""
    mode_name = "va_g"

    def __init__(self, phases, phase_of, wait_guard: float = 40.0, **kw) -> None:
        super().__init__(phases, phase_of, **kw)
        self.wait_guard = float(wait_guard)

    def step(self, obs, dt: float) -> Decision:
        d_em = self._em(obs, dt)
        if d_em is not None:
            return d_em
        if self.yel <= 0.0:
            oth = 1 - self.phase
            w = max([float(obs.approaches[a].wait_s) for a in self.phases[oth] if a in obs.approaches] or [0.0])
            if self.t + dt >= self.min_green and w >= self.wait_guard:
                ph, y = self.advance(dt, oth)
                return Decision(obs.t, ph, y, "va_g", "wait-guard", {}, (), ())
        return ActuatedVA.step(self, obs, dt)


class WebsterFixed(_Machine):
    """E14 baseline: two-phase fixed-time plan, green seconds g0 / g1 (Webster split computed offline from the measured demand of the level; env E14_CFG)."""

    def __init__(self, g0: float = 30.0, g1: float = 30.0, **kw) -> None:
        super().__init__(**kw)
        self.g = {0: float(g0), 1: float(g1)}

    def step(self, obs, dt: float) -> Decision:
        want = 1 - self.phase if (self.yel <= 0.0 and self.t + dt >= self.g[self.phase]) else None
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, "webster", "", {}, (), ())


def _an_apply(arr, t, cfg, rng, hist):
    """E15 sensing-error injection. cfg keys: sigma_d (m), sigma_v (m/s), p_miss, delay_s."""
    hist.append((t, arr))
    d_s = float(cfg.get("delay_s", 0.0)); src = arr
    if d_s > 0:
        while len(hist) > 1 and hist[1][0] <= t - d_s + 1e-9:
            hist.popleft()
        src = hist[0][1] if hist[0][0] <= t - d_s + 1e-9 else {}
    out = {}
    sd, sv, pm = float(cfg.get("sigma_d", 0.0)), float(cfg.get("sigma_v", 0.0)), float(cfg.get("p_miss", 0.0))
    for a, lst in src.items():
        for d, v in lst:
            if pm > 0 and rng.random() < pm:
                continue
            out.setdefault(a, []).append((max(0.0, d + rng.gauss(0.0, sd)) if sd > 0 else d, max(0.0, v + rng.gauss(0.0, sv)) if sv > 0 else v))
    return out


def _lin(x: float, x0: float, x1: float) -> float:
    """membership rising linearly from 0 (x <= x0) to 1 (x >= x1)"""
    return 0.0 if x <= x0 else (1.0 if x >= x1 else (x - x0) / (x1 - x0))


def _lat_stats(xs):
    if not xs:
        return None
    s = sorted(xs); n = len(s)
    q = lambda p: s[min(n - 1, int(p * (n - 1) + 0.5))]
    return dict(n=n, mean=sum(s) / n, p50=q(0.50), p95=q(0.95), p99=q(0.99), max=s[-1])


def _an_apply(arr, t, cfg, rng, hist):
    """E16 sensing-error injection (replaces the E15 function). cfg keys: sigma_d, sigma_v, p_miss, delay_s, min_d (errors only for vehicles farther than min_d from the stop line),
    episodes [[t0, t1, {sub-cfg}], ...] (the sub-cfg overrides the base cfg while t0 <= t < t1)."""
    c = cfg
    for ep in cfg.get("episodes", []) or []:
        if ep[0] <= t < ep[1]:
            c = dict(cfg, **ep[2]); break
    hist.append((t, arr))
    d_s = float(c.get("delay_s", 0.0)); src = arr
    if d_s > 0:
        while len(hist) > 1 and hist[1][0] <= t - d_s + 1e-9:
            hist.popleft()
        src = hist[0][1] if hist[0][0] <= t - d_s + 1e-9 else {}
    else:
        while len(hist) > 1:
            hist.popleft()
    sd, sv, pm, md = float(c.get("sigma_d", 0.0)), float(c.get("sigma_v", 0.0)), float(c.get("p_miss", 0.0)), float(c.get("min_d", 0.0))
    out = {}
    for a, lst in src.items():
        for d, v in lst:
            if d <= md:
                out.setdefault(a, []).append((d, v)); continue
            if pm > 0 and rng.random() < pm:
                continue
            out.setdefault(a, []).append((max(0.0, d + rng.gauss(0.0, sd)) if sd > 0 else d, max(0.0, v + rng.gauss(0.0, sv)) if sv > 0 else v))
    return out


def _sp_approach_map(spec, sps):
    """E16: index of a spawn point -> approach whose stop line it feeds (heading aligned, behind the stop line, small lateral offset)."""
    out = {}
    for ix, p in enumerate(sps):
        best = None
        for an, ai in spec["approaches"].items():
            fx, fy = math.cos(math.radians(ai["yaw"])), math.sin(math.radians(ai["yaw"]))
            sx, sy = sum(q[0] for q in ai["stop_xy"]) / len(ai["stop_xy"]), sum(q[1] for q in ai["stop_xy"]) / len(ai["stop_xy"])
            dx, dy = p.location.x - sx, p.location.y - sy; lat = abs(-dx * fy + dy * fx)
            if dx * fx + dy * fy < -20.0 and math.cos(math.radians(p.rotation.yaw - ai["yaw"])) > 0.9 and lat < 12.0 and (best is None or lat < best[0]):
                best = (lat, an)
        if best is not None:
            out[ix] = best[1]
    return out


def _weighted_sps(sps0, spmap, dp, t):
    """E16: spawn-point multiset for time t; dp = sorted [(t0, {approach: integer weight})]."""
    w = [kv[1] for kv in dp if kv[0] <= t] or [dp[0][1]]
    return [p for ix, p in enumerate(sps0) if ix in spmap for _ in range(int(w[-1].get(spmap[ix], 0)))]


class WebsterTOD(WebsterFixed):
    """E16: time-of-day fixed-time plan, plan = [[t0, g0, g1], ...] (green seconds of phase 0 / 1 from t0 on)."""

    def __init__(self, plan=None, **kw) -> None:
        super().__init__(**kw)
        self.plan = sorted([list(map(float, p)) for p in (plan or [[0.0, 30.0, 30.0]])]); self.clock = 0.0

    def step(self, obs, dt: float) -> Decision:
        self.clock += dt
        cur = [p for p in self.plan if p[0] <= self.clock] or [self.plan[0]]
        self.g = {0: cur[-1][1], 1: cur[-1][2]}
        return WebsterFixed.step(self, obs, dt)


class FuzzyVA(ActuatedVAG):
    """E16: va_g whose passage time is scaled by a Sugeno fuzzy factor g in [g_min, g_max]: opposing pressure (longest wait, stopped vehicles of the other phase) shortens the gap, dense approaching flow of the green phase lengthens it."""
    mode_name = "fva"

    def __init__(self, phases, phase_of, g_min: float = 0.5, g_max: float = 1.5, **kw) -> None:
        super().__init__(phases, phase_of, **kw)
        self.p0, self.g_min, self.g_max, self.g, self._gs, self._gn = self.passage, float(g_min), float(g_max), 1.0, 0.0, 0

    def factor(self, obs) -> float:
        oth = 1 - self.phase
        w = max([float(obs.approaches[a].wait_s) for a in self.phases[oth] if a in obs.approaches] or [0.0])
        q = float(sum(obs.approaches[a].queue for a in self.phases[oth] if a in obs.approaches))
        n = float(sum(1 for d, v in self._veh(self.phase) if v >= 0.5 and d <= self.det_range and d / max(v, self.v_min) <= 8.0))
        opp_hi = max(_lin(w, 10.0, 35.0), _lin(q, 2.0, 8.0)); opp_lo = 1.0 - max(_lin(w, 3.0, 15.0), _lin(q, 0.5, 3.0))
        cur_hi = _lin(n, 1.0, 4.0); cur_lo = 1.0 - _lin(n, 0.0, 2.0); mid = max(0.0, 1.0 - opp_hi - opp_lo)
        rules = [(opp_hi, self.g_min), (min(opp_lo, cur_hi), self.g_max), (min(opp_lo, cur_lo), 1.0), (mid, 0.8), (min(opp_hi, cur_hi), 0.8)]
        tw = sum(r[0] for r in rules)
        return 1.0 if tw <= 1e-9 else sum(r[0] * r[1] for r in rules) / tw

    def step(self, obs, dt: float) -> Decision:
        self.g = self.factor(obs) if self.yel <= 0.0 else self.g
        self.passage = self.p0 * self.g; self._gs += self.g; self._gn += 1
        return ActuatedVAG.step(self, obs, dt)

    def stats(self):
        return dict(g_mean=self._gs / max(self._gn, 1))


class _FuzzyEM:
    """E16 mixin: just-in-time emergency preemption. The runner feeds self.ev = (approach, distance to stop line, speed) of the ambulance. When the ambulance phase is not green the preemption starts only when
    the slack  ETA - (switching time + queue clearance time)  falls below a fuzzy margin (low detection confidence -> large margin, high confidence and costly cross flow -> small margin); the crisp rule preempts at once."""
    wants_ev = True
    ev = None

    def _em(self, obs, dt: float):
        if not self.emergency:
            return None
        tr = next((x for x in obs.emergencies if x.conf >= 0.6 and x.track_age_s >= 1.0 and x.cls in EMERGENCY_CLASSES), None)
        if tr is None:
            self._trig = False; return None
        want_em = self.phase_of[tr.approach]
        if not getattr(self, "_trig", False):
            if want_em == self.phase and self.yel <= 0.0:
                self._trig = True
            elif self.ev is None or self.ev[0] != tr.approach:
                self._trig = True
            else:
                d, v = float(self.ev[1]), float(self.ev[2]); eta = d / max(v, 2.0)
                nq = sum(1 for dd, vv in self.arr.get(tr.approach, []) if dd < d - 3.0 and vv < 1.0)
                t_sw = 5.0 + max(0.0, self.min_green - self.t) + (self.yel if self.yel > 0.0 else 0.0)
                slack = eta - (t_sw + 1.5 + 2.0 * nq)
                n_cur = sum(1 for dd, vv in self._veh(self.phase) if vv >= 0.5 and dd <= 40.0)
                conf_hi = _lin(tr.conf, 0.6, 0.9); cost_hi = _lin(float(n_cur), 1.0, 5.0)
                rules = [(1.0 - conf_hi, 6.0), (conf_hi * (1.0 - cost_hi), 3.0), (conf_hi * cost_hi, 1.5)]
                margin = sum(r[0] * r[1] for r in rules) / max(sum(r[0] for r in rules), 1e-9)
                self._trig = slack <= margin
        if not getattr(self, "_trig", False):
            if getattr(self, "_dt_last", None) != obs.t:   # va_g.step and ActuatedVA.step both call _em once per step
                self._defer, self._dt_last = getattr(self, "_defer", 0) + 1, obs.t
            return None
        want = None
        if not (want_em == self.phase and self.yel <= 0.0) and self.yel <= 0.0 and self.t >= 4.0:
            want = want_em
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, self.mode_name, "emergency[preempt]: phase %d" % want_em, {}, (), ())


class ActuatedVAGFE(_FuzzyEM, ActuatedVAG):
    mode_name = "va_g_fe"

    def stats(self):
        return dict(deferred_steps=getattr(self, "_defer", 0))


class FuzzyVAFE(_FuzzyEM, FuzzyVA):
    mode_name = "fva_fe"

    def stats(self):
        return dict(FuzzyVA.stats(self), deferred_steps=getattr(self, "_defer", 0))


class TrustVA(ActuatedVAG):
    """E16 L3: sensor-trust supervisor. The advance-detection lists are checked against the independent stop-bar / queue detector (API queue counts): inconsistency = share of the stopped queue the lists do not show (EMA),
    plus 'silence' (queue >= 2 but no listed vehicle at all). Switch vote = trust * (va_g rule) + (1 - trust) * (queue-pressure rule) >= 0.5.
    fuzzy=True: trust is continuous (membership of inconsistency / silence); fuzzy=False: crisp threshold with hysteresis and dwell, trust in {0, 1}."""
    mode_name = "va_s"
    queue_len = 35.0

    def __init__(self, phases, phase_of, fuzzy: bool = True, tau: float = 10.0, enter: float = 0.4, leave: float = 0.25, dwell: float = 8.0, wait_guard: float = 40.0, **kw) -> None:
        super().__init__(phases, phase_of, wait_guard=wait_guard, **kw)
        self.fuzzy, self.tau, self.enter, self.leave, self.dwell = bool(fuzzy), float(tau), float(enter), float(leave), float(dwell)
        self.inc, self.sil, self.trust, self.clock, self._adv, self._tm = 0.0, 0.0, 1.0, 0.0, True, -1e9
        self._n, self._ts, self._fb, self._is = 0, 0.0, 0, 0.0

    def _measure(self, obs, dt: float) -> None:
        tq = miss = 0.0; seen = 0
        for a, ap in obs.approaches.items():
            q = float(ap.queue); lst = self.arr.get(a, []); tq += q; seen += len(lst)
            miss += max(0.0, q - sum(1 for d, v in lst if v < 0.5 and d <= self.queue_len))
        if tq >= 1.0:
            self.inc += (dt / self.tau) * (miss / tq - self.inc)
            self.sil = self.sil + dt if (tq >= 2.0 and seen == 0) else 0.0
        else:
            self.inc += (dt / self.tau) * (0.0 - self.inc); self.sil = 0.0

    def _trust(self) -> float:
        if self.fuzzy:
            return min(1.0 - _lin(self.inc, 0.15, 0.6), 1.0 - _lin(self.sil, 3.0, 12.0))
        if self.clock - self._tm >= self.dwell:
            if self._adv and self.inc > self.enter: self._adv, self._tm = False, self.clock
            elif (not self._adv) and self.inc < self.leave: self._adv, self._tm = True, self.clock
        return 1.0 if self._adv else 0.0

    def _want_adv(self, dt: float) -> bool:
        cur, oth = self.phase, 1 - self.phase; tt = self.t + dt
        if self._demand(oth, self.opp_eta):
            if tt >= self.max_green: return True
            if tt >= self.min_green and not self._call(cur) and not (self.dz_protect and any(_e13.in_dilemma(d, v, self.yellow_s) for d, v in self._veh(cur))): return True
        return False

    def _want_fb(self, obs, dt: float) -> bool:
        cur, oth = self.phase, 1 - self.phase; tt = self.t + dt
        pr = {p: float(sum(obs.approaches[a].queue for a in apps if a in obs.approaches)) for p, apps in self.phases.items()}
        return tt >= self.max_green or (tt >= self.min_green and pr[oth] > pr[cur])

    def step(self, obs, dt: float) -> Decision:
        d_em = self._em(obs, dt)
        if d_em is not None:
            return d_em
        self.clock += dt; self._measure(obs, dt); self.trust = self._trust()
        self._n += 1; self._ts += self.trust; self._fb += 1 if self.trust < 0.5 else 0; self._is += self.inc
        want, why = None, ""
        if self.yel <= 0.0:
            oth = 1 - self.phase; tt = self.t + dt
            w = max([float(obs.approaches[a].wait_s) for a in self.phases[oth] if a in obs.approaches] or [0.0])
            score = self.trust * (1.0 if self._want_adv(dt) else 0.0) + (1.0 - self.trust) * (1.0 if self._want_fb(obs, dt) else 0.0)
            if tt >= self.min_green and w >= self.wait_guard: want, why = oth, "wait-guard"
            elif score >= 0.5 - 1e-9: want, why = oth, "vote"
        ph, y = self.advance(dt, want)
        return Decision(obs.t, ph, y, self.mode_name, why, {}, (), ())

    def stats(self):
        return dict(trust_mean=self._ts / max(self._n, 1), fallback_share=self._fb / max(self._n, 1), inconsistency_mean=self._is / max(self._n, 1))


class TrustVAThr(TrustVA):
    mode_name = "va_t"

    def __init__(self, phases, phase_of, **kw) -> None:
        kw["fuzzy"] = False
        super().__init__(phases, phase_of, **kw)


class SafetyShell:
    """E16 L0: wraps a policy. Monitors every decision (phase jump without yellow, yellow shorter than 3 s, green shorter than min green except emergencies) and fails over when the policy raises or exceeds the deadline:
    repeat the last decision for max_hold steps, then run a fixed-time plan (30 s green) until the policy answers in time again (its state machine is re-synchronised first). cfg: deadline_ms, p_exc, p_slow, slow_ms, max_hold, min_green. Faults are injected (not real)."""
    _own = ("inner", "cfg", "rng", "last", "lat", "n", "n_exc", "n_slow", "n_fb", "viol", "consec", "fb", "max_hold", "dl", "p_exc", "p_slow", "slow_ms", "min_green", "ph_t", "y_run", "log", "strict", "g_phase", "g_yel", "g_pend", "g_ph_t")

    def __init__(self, inner, cfg: dict, seed: int) -> None:
        o = object.__setattr__
        o(self, "inner", inner); o(self, "cfg", cfg); o(self, "rng", random.Random(seed * 104729 + 7)); o(self, "last", None); o(self, "lat", []); o(self, "n", 0); o(self, "n_exc", 0); o(self, "n_slow", 0); o(self, "n_fb", 0)
        o(self, "viol", dict(phase_jump=0, short_yellow=0, short_green=0)); o(self, "consec", 0); o(self, "fb", None); o(self, "max_hold", int(cfg.get("max_hold", 5))); o(self, "dl", float(cfg.get("deadline_ms", 150.0)))
        o(self, "p_exc", float(cfg.get("p_exc", 0.0))); o(self, "p_slow", float(cfg.get("p_slow", 0.0))); o(self, "slow_ms", float(cfg.get("slow_ms", 300.0))); o(self, "min_green", float(cfg.get("min_green", 6.684))); o(self, "ph_t", 0.0); o(self, "y_run", 0.0); o(self, "log", []); o(self, "strict", bool(cfg.get("strict", False))); o(self, "g_phase", int(getattr(inner, "phase", 0))); o(self, "g_yel", 0.0); o(self, "g_pend", None); o(self, "g_ph_t", 0.0)

    def __setattr__(self, k, v):
        if k in SafetyShell._own: object.__setattr__(self, k, v)
        else: setattr(self.inner, k, v)

    def __getattr__(self, k):
        return getattr(self.__dict__["inner"], k)

    def _monitor(self, dec, dt: float) -> None:
        last = self.last
        if last is not None:
            if dec.phase != last.phase and not last.yellow: self.viol["phase_jump"] += 1
            if last.yellow and not dec.yellow:
                if self.y_run < 3.0 - 1e-6: self.viol["short_yellow"] += 1
                self.y_run = 0.0
            if dec.yellow and not last.yellow and not str(dec.reason).startswith("emergency") and self.ph_t < self.min_green - 1e-6: self.viol["short_green"] += 1
            if dec.phase != last.phase: self.ph_t = 0.0
        if dec.yellow: self.y_run += dt
        else: self.ph_t += dt

    def _sync(self) -> None:
        fb, inn = self.fb, self.inner
        if fb is not None and hasattr(inn, "phase") and hasattr(inn, "yel"):
            inn.phase, inn.t, inn.yel, inn.pend = fb.phase, fb.t, fb.yel, fb.pend
        self.fb = None

    def _gate(self, obs, dec, dt: float):
        if self.g_yel > 0.0:
            self.g_yel -= dt
            if self.g_yel <= 1e-9:
                self.g_phase = self.g_pend if self.g_pend is not None else self.g_phase
                self.g_pend, self.g_yel, self.g_ph_t = None, 0.0, 0.0
                return Decision(obs.t, self.g_phase, False, dec.mode, dec.reason, dec.pressure, dec.plan, dec.outbox)
            return Decision(obs.t, self.g_phase, True, dec.mode, "shell-yellow-lock", dec.pressure, dec.plan, dec.outbox)
        self.g_ph_t += dt
        want_sw = (dec.phase != self.g_phase) or dec.yellow
        if want_sw:
            is_em = str(dec.reason).startswith("emergency")
            if self.g_ph_t - dt >= self.min_green - 1e-6 or is_em:
                nxt = dec.phase if dec.phase != self.g_phase else (1 - self.g_phase)
                self.g_pend, self.g_yel = nxt, 3.0
                return Decision(obs.t, self.g_phase, True, dec.mode, dec.reason, dec.pressure, dec.plan, dec.outbox)
        return Decision(obs.t, self.g_phase, False, dec.mode, "shell-green-lock" if want_sw else dec.reason, dec.pressure, dec.plan, dec.outbox)

    def step(self, obs, dt: float):
        t0 = time.perf_counter(); inj = 0.0; dec = None; err = None
        snap = None
        inn = self.inner
        if self.strict and hasattr(inn, "phase") and hasattr(inn, "yel"):
            snap = (inn.phase, getattr(inn, "t", 0.0), inn.yel, getattr(inn, "pend", None))
        if self.rng.random() < self.p_exc:
            err = "injected exception"
        else:
            if self.fb is not None and self.consec == 0: self._sync()
            try:
                dec = inn.step(obs, dt)
                if self.rng.random() < self.p_slow: inj = self.slow_ms
            except Exception as e:
                err = repr(e)
        el = (time.perf_counter() - t0) * 1e3 + inj; self.lat.append(el); self.n += 1
        if err is None and el <= self.dl:
            self.consec = 0
            out = self._gate(obs, dec, dt) if self.strict else dec
            self._monitor(out, dt); self.last = out; return out
        if snap is not None:
            inn.phase, inn.t, inn.yel, inn.pend = snap
        self.n_fb += 1; self.consec += 1
        if err: self.n_exc += 1
        else: self.n_slow += 1
        if self.last is None:
            self.last = Decision(obs.t, getattr(inn, "phase", 0), False, "shell", "init", {}, (), ())
        if self.consec <= self.max_hold:
            cand = Decision(obs.t, self.last.phase, self.last.yellow, "shell-hold", err or "deadline", {}, (), ())
        else:
            if self.fb is None:
                self.fb = FixedTime(green=30.0, phase0=self.last.phase)
                if self.last.yellow and hasattr(inn, "pend") and inn.pend is not None:
                    self.fb.pend, self.fb.yel = inn.pend, max(float(getattr(inn, "yel", 0.0)), 1e-6)
            ph, y = self.fb.advance(dt, self.fb._cycle(dt)); cand = Decision(obs.t, ph, y, "shell-fixed", err or "deadline", {}, (), ())
        out = self._gate(obs, cand, dt) if self.strict else cand
        self._monitor(out, dt); self.last = out; return out

    def stats(self):
        inner = self.inner.stats() if hasattr(self.inner, "stats") else {}
        return dict(inner, shell=dict(steps=self.n, failovers=self.n_fb, exceptions=self.n_exc, deadline_misses=self.n_slow, violations=dict(self.viol), policy_ms=_lat_stats(self.lat)))


def _cam_lists(qe, t, max_age=0.45, lat_tol=3.5, n=3, lag=5):
    """E17: (distance to the stop line, speed) of the tracks in the camera approach, from the ground-plane positions of the queue estimator (identity-free)."""
    out = []
    for tid, h in qe.hist.items():
        if not h or t - h[-1][0] > max_age:
            continue
        dx, dy = qe.mid[0] - h[-1][1], qe.mid[1] - h[-1][2]
        a = dx * qe.fwd[0] + dy * qe.fwd[1]; lat = -dx * qe.fwd[1] + dy * qe.fwd[0]
        if not (-1.0 <= a <= 70.0 and abs(lat) <= lat_tol):
            continue
        v = 2.0
        if len(h) >= lag + n:
            med = lambda seg, i: sorted(p[i] for p in seg)[len(seg) // 2]
            now, prev = h[-n:], h[-(lag + n):-lag]
            dt = h[-(n // 2) - 1][0] - h[-(lag + n) + n // 2][0]
            v = math.hypot(med(now, 1) - med(prev, 1), med(now, 2) - med(prev, 2)) / max(dt, 0.2)
        out.append((max(a, 0.0), v))
    return out


class FuzzyPolicy:
    def __init__(self, cfg) -> None:
        self.ctl = FuzzyJunctionController(cfg, phase0=0)

    def step(self, obs, dt: float) -> Decision:
        return self.ctl.step(obs, dt)


def make_policy(name: str, spec: dict, cfg):
    phases = {int(k): tuple(v) for k, v in spec["phases"].items()}
    phase_of = {a: p for p, apps in phases.items() for a in apps}
    if name == "fixed":
        return FixedTime()
    if name == "preempt":
        return FixedPreempt(phase_of)
    if name == "maxpressure":
        return MaxPressure(phases)
    if name == "fuzzy":
        return FuzzyPolicy(cfg)
    if name in ("fuzzy_fair", "fuzzy_credit"):
        import dataclasses as _dc, os as _o
        _kw = dict(tie_rule="fair", fair_eps=3.0) if name == "fuzzy_fair" else dict(tie_rule="credit", credit_gain=float(_o.environ.get("P2_CREDIT_GAIN", "16")))
        return FuzzyPolicy(_dc.replace(cfg, **_kw))
    if name in ("fva", "va_g_fe", "fva_fe", "va_t", "va_s", "webster_tod"):   # E16, parameters from E16_CFG (JSON)
        import json as _j, os as _o
        _c = _j.loads(_o.environ.get("E16_CFG", "{}"))
        if name == "webster_tod":
            return WebsterTOD(**_c)
        return {"fva": FuzzyVA, "va_g_fe": ActuatedVAGFE, "fva_fe": FuzzyVAFE, "va_t": TrustVAThr, "va_s": TrustVA}[name](phases, phase_of, **_c)
    if name in ("act_sb", "va_g", "webster"):   # E14 baselines/candidates, parameters from E14_CFG (JSON)
        import json as _j, os as _o
        _c = _j.loads(_o.environ.get("E14_CFG", "{}"))
        if name == "webster":
            return WebsterFixed(**_c)
        return {"act_sb": ActuatedSB, "va_g": ActuatedVAG}[name](phases, phase_of, **_c)
    if name in ("mp_arr", "va", "mpc"):   # E13 candidates, parameters from E13_CFG (JSON)
        import json as _j, os as _o
        _c = _j.loads(_o.environ.get("E13_CFG", "{}"))
        return {"mp_arr": MPArrivals, "va": ActuatedVA, "mpc": RolloutMPC}[name](phases, phase_of, **_c)
    if name == "mp_sched":   # E11: scheduled timing parameters, config from E11_CFG (JSON)
        import json as _j, os as _o
        _c = _j.loads(_o.environ["E11_CFG"])
        return ScheduledMP(phases, _c["a"], _c["b"], float(_c["theta_lo"]), float(_c["theta_hi"]), float(_c.get("tau", 60.0)))
    if name == "mp_sm":   # T7: max-pressure with switch margin, config from P7_MP_CFG (JSON)
        import json as _j, os as _o
        _c = _j.loads(_o.environ["P7_MP_CFG"])
        return MaxPressure(phases, min_green=float(_c["min_green"]), max_green=float(_c["max_green"]), margin=float(_c["margin"]), beta=float(_c.get("beta", 0.0)))
    if name == "v4_mp_tuned":
        import json as _j, os as _o
        _pf = _o.environ.get("P2_VARIANT_PARAMS", "")
        _p = (_j.load(open(_pf, encoding="utf-8")).get("v4_mp_tuned") or {}) if _pf else {}
        return MaxPressure(phases, min_green=float(_p.get("min_green", 10.0)), max_green=float(_p.get("max_green", 60.0)))
    if name in ("v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned"):
        from fuzzy_variants import make_variant_policy
        return make_variant_policy(name, cfg)
    raise SystemExit("unknown policy: " + name)


# ----------------------------------------------------------------------------- helpers
def make_weather(name: str):
    if name == "Fog":
        w = carla.WeatherParameters.ClearNoon
        w.fog_density, w.fog_distance = 70.0, 10.0
        return w
    return getattr(carla.WeatherParameters, name)


def amb_spawn_tf(world, spec: dict, app: str, dist: float):
    sx, sy = spec["approaches"][app]["stop_xy"][0]
    wp = world.get_map().get_waypoint(carla.Location(sx, sy, 0.0), project_to_road=True,
                                      lane_type=carla.LaneType.Driving)
    prev = wp.previous(dist)
    if not prev:
        raise SystemExit("no waypoint %.0f m upstream of %s" % (dist, app))
    tf = prev[0].transform
    if abs(wrap_deg(tf.rotation.yaw - spec["approaches"][app]["yaw"])) > 30.0:
        print("WARN: ambulance spawn yaw %.0f differs from approach yaw %.0f"
              % (tf.rotation.yaw, spec["approaches"][app]["yaw"]))
    tf.location.z += 0.5
    return tf


def resolve_lights(world, spec: dict) -> dict:
    """Light actor ids change after reload_world; re-find each approach's light by its stop-line position."""
    stops = {}
    for tl in list(world.get_actors().filter("traffic.traffic_light*")):
        stops[tl.id] = [(w.transform.location.x, w.transform.location.y) for w in tl.get_stop_waypoints()]
    out = copy.deepcopy(spec)
    for a, info in out["approaches"].items():
        best, best_d = None, 1e9
        for tid, pts in stops.items():
            if not pts:
                continue
            d = sum(min(math.hypot(px - sx, py - sy) for px, py in pts) for sx, sy in info["stop_xy"]) \
                / len(info["stop_xy"])
            if d < best_d:
                best, best_d = tid, d
        if best is None or best_d > 3.0:
            raise SystemExit("no traffic light with stop line near %s (best %.1f m); re-run inspect" % (a, best_d))
        print("%s: spec light %s -> light %d (stop-line mismatch %.2f m)" % (a, info["lights"], best, best_d))
        info["lights"] = [best]
    return out


def _rec_flush2(rec, args, policy_name, seed, label):
    """Pull frames of all recording cameras, pair them by frame id, save raw JPEGs and one meta line per frame."""
    import json
    import os
    import cv2
    import numpy as np
    for name, q in rec["q"].items():
        while True:
            try:
                im = q.get_nowait()
            except Exception:
                break
            rec["b"][name][im.frame] = (im.timestamp, np.frombuffer(im.raw_data, np.uint8).reshape(im.height, im.width, 4)[:, :, :3].copy())
    ready = set.intersection(*[set(d) for d in rec["b"].values()])
    for fr in sorted(ready):
        items = {name: rec["b"][name].pop(fr) for name in rec["b"]}
        t = next(iter(items.values()))[0] - rec["t0"]
        if t < args.rec_from or t > args.rec_to:
            continue
        amb = {}
        p = rec["amb"].get(fr)
        for name, (w2c, K, W, H) in rec["geo"].items():
            pix = None
            if p is not None:
                u, v, z = rec["project"](np.array([[p[0], p[1], p[2] + 1.0]]), w2c, K)
                if z[0] > 0.5 and 0 <= u[0] < W and 0 <= v[0] < H:
                    pix = [float(u[0]), float(v[0])]
            amb[name] = pix
        for name, (_, img) in items.items():
            cv2.imwrite(os.path.join(args.rec_dir, "%s_%05d.jpg" % (name, rec["n"])), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        with open(os.path.join(args.rec_dir, "meta.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(n=rec["n"], t=round(t, 2), policy=policy_name, seed=seed, label=label, amb=amb)) + "\n")
        rec["n"] += 1


def run_one(client, spec: dict, policy_name: str, seed: int, args) -> dict:
    t_wall = time.time()
    cfg = build_config(spec)
    cur = client.get_world().get_map().name
    world = client.load_world(args.map) if not cur.endswith(args.map) else client.reload_world()
    s = world.get_settings()
    s.synchronous_mode, s.fixed_delta_seconds, s.no_rendering_mode = True, args.dt, args.no_render
    world.apply_settings(s)
    tm = client.get_trafficmanager(args.tm_port)
    tm.set_synchronous_mode(True)
    tm.set_random_device_seed(seed)
    rng = random.Random(seed)
    actors, io, amb, vo = [], None, None, None
    _cam4_vos = {}; _cam4_wait = {}; _cam4_stat = {"steps": 0, "q_mae": 0.0, "a_mae": 0.0, "stop_tp": 0.0, "stop_api": 0.0}
    try:
        spec = resolve_lights(world, spec)
        pts = [p for info in spec["approaches"].values() for p in info["stop_xy"]]
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)

        # background traffic
        bps = sorted([b for b in world.get_blueprint_library().filter("vehicle.*")
                      if int(b.get_attribute("number_of_wheels")) == 4
                      and not any(k in b.id for k in EXCLUDE)], key=lambda b: b.id)
        def toward(p) -> bool:
            dx, dy = cx - p.location.x, cy - p.location.y
            n, yw = math.hypot(dx, dy), math.radians(p.rotation.yaw)
            return n > 1e-6 and (dx * math.cos(yw) + dy * math.sin(yw)) / n > 0.85

        sps = [p for p in world.get_map().get_spawn_points()
               if 40.0 <= math.hypot(p.location.x - cx, p.location.y - cy) <= 180.0
               and (args.any_spawn or toward(p))]
        print("spawn points used: %d (any_spawn=%s)" % (len(sps), args.any_spawn))
        sps.sort(key=lambda p: (round(p.location.x, 1), round(p.location.y, 1)))
        rng.shuffle(sps)
        n_spawned = 0
        for sp in sps:
            if n_spawned >= args.n_traffic:
                break
            bp = rng.choice(bps)
            if bp.has_attribute("color"):
                bp.set_attribute("color", rng.choice(bp.get_attribute("color").recommended_values))
            v = world.try_spawn_actor(bp, sp)
            if v is None:
                continue
            v.set_autopilot(True, args.tm_port)
            actors.append(v)
            n_spawned += 1
            if args.straight_only:
                _straight_route(tm, v)
        world.tick()
        n_inflow, next_spawn = 0, 0.0
        _sps0 = list(sps)   # E16: time-varying demand mix (weights per approach applied to the inflow spawn points)
        _dp = sorted(((float(k), v) for k, v in json.loads(args.demand_plan).items()), key=lambda kv: kv[0]) if args.demand_plan else None
        _spmap = _sp_approach_map(spec, _sps0) if _dp else {}
        if _dp:
            print("demand plan: %d of %d spawn points mapped to approaches: %s" % (len(_spmap), len(_sps0), {a_: sum(1 for x in _spmap.values() if x == a_) for a_ in set(_spmap.values())}))
        coll = []
        prev_dec, red_until, red_steps = None, -1.0, 0

        noise = None
        if args.p_miss > 0 or args.p_miss_emerg > 0 or args.p_miss_far > 0 or args.p_emerg_as_car > 0 or args.fp_per_min > 0:
            noise = PerceptionNoise(NoiseConfig(p_miss=args.p_miss, p_miss_emerg=args.p_miss_emerg, p_miss_far=args.p_miss_far, far_m=args.far_m, p_emerg_as_car=args.p_emerg_as_car,
                                                fp_emerg_per_min=args.fp_per_min, hold_s=args.hold_s, seed=seed))
        vis = 1.0
        if args.weather:
            world.set_weather(make_weather(args.weather))
            if args.use_visibility:
                vis = visibility_from_weather(world.get_weather())
        if args.cam4_ports:
            import queue as _q4, json as _jq4
            from carla_capture import cam_matrix as _cm4
            from vision_bridge_trk import TrkClient as _TC4
            from vision_bridge_trk4 import QueueTrackObserver2 as _QTO4
            _p4 = [int(x) for x in args.cam4_ports.split(",")]
            assert len(_p4) == 4, "--cam4-ports needs 4 ports (A0,A1,A2,A3)"
            _bp4 = world.get_blueprint_library().find("sensor.camera.rgb")
            _bp4.set_attribute("image_size_x", "1280"); _bp4.set_attribute("image_size_y", "720"); _bp4.set_attribute("fov", str(args.fov))
            for _an, _pt in zip(("A0", "A1", "A2", "A3"), _p4):
                _tgi = spec["approaches"][_an]
                _op4 = [a_ for a_, i_ in spec["approaches"].items() if abs(wrap_deg(i_["yaw"] - _tgi["yaw"] - 180.0)) < 30.0]
                _oi4 = spec["approaches"][_op4[0]]
                _ox4 = sum(p[0] for p in _oi4["stop_xy"]) / len(_oi4["stop_xy"])
                _oy4 = sum(p[1] for p in _oi4["stop_xy"]) / len(_oi4["stop_xy"])
                _c4 = world.spawn_actor(_bp4, carla.Transform(carla.Location(_ox4, _oy4, args.cam_height), carla.Rotation(pitch=args.cam_pitch, yaw=_oi4["yaw"])))
                actors.append(_c4); _qq4 = _q4.Queue(); _c4.listen(_qq4.put)
                _vo4 = _QTO4(world, carla, _c4, _qq4, _TC4(args.det_host, _pt), _cm4(1280, 720, args.fov), 1280, 720, target_lane=_an, det_conf=args.det_conf, warmup=args.warmup)
                _gx4 = sum(p[0] for p in _tgi["stop_xy"]) / len(_tgi["stop_xy"]); _gy4 = sum(p[1] for p in _tgi["stop_xy"]) / len(_tgi["stop_xy"])
                _gz4 = world.get_map().get_waypoint(carla.Location(_gx4, _gy4, 0.0)).transform.location.z
                _vo4.configure_queue(_tgi, _gz4, "m3_l5_t1_w3.5", feed=False)
                _cam4_vos[_an] = _vo4; _cam4_wait[_an] = {}
        if args.hybrid_port and args.track_port:
            raise SystemExit("use either --hybrid-port or --track-port")
        if args.hybrid_port or args.track_port:   # PATCH_HYBRID_VISION: detector (+ ByteTrack with --track-port) on a camera frame supplies the emergency class
            import queue as _q
            import numpy as _np
            from carla_capture import cam_matrix
            from vision_bridge import DetClient, VisionObserver
            from vision_bridge_trk import TrackObserver, TrkClient
            from vision_bridge_trk2 import CountingTrackObserver
            from vision_bridge_trk4 import QueueTrackObserver2 as QueueTrackObserver
            _tgt = spec["approaches"][args.amb_approach]
            _opp = [a_ for a_, i_ in spec["approaches"].items() if abs(wrap_deg(i_["yaw"] - _tgt["yaw"] - 180.0)) < 30.0]
            _oi = spec["approaches"][_opp[0]]
            _ox = sum(p[0] for p in _oi["stop_xy"]) / len(_oi["stop_xy"])
            _oy = sum(p[1] for p in _oi["stop_xy"]) / len(_oi["stop_xy"])
            _bp = world.get_blueprint_library().find("sensor.camera.rgb")
            _bp.set_attribute("image_size_x", "1280"); _bp.set_attribute("image_size_y", "720"); _bp.set_attribute("fov", str(args.fov))
            _cam = world.spawn_actor(_bp, carla.Transform(carla.Location(_ox, _oy, args.cam_height),
                                                          carla.Rotation(pitch=args.cam_pitch, yaw=_oi["yaw"])))
            actors.append(_cam)
            _qq = _q.Queue()
            _cam.listen(_qq.put)
            if args.track_port:
                vo = (QueueTrackObserver if args.track_queue else (CountingTrackObserver if args.count_diag else TrackObserver))(world, carla, _cam, _qq, TrkClient(args.det_host, args.track_port), cam_matrix(1280, 720, args.fov),
                                   1280, 720, target_lane=args.amb_approach, det_conf=args.det_conf, warmup=args.warmup,
                                   log_path=args.det_log)
            else:
                vo = VisionObserver(world, carla, _cam, _qq, DetClient(args.det_host, args.hybrid_port), cam_matrix(1280, 720, args.fov),
                                    1280, 720, target_lane=args.amb_approach, det_conf=args.det_conf, warmup=args.warmup,
                                    log_path=args.det_log)
            noise = vo
            if args.track_queue and args.track_port:   # E12: geometry of the target approach and ground height at its stop line
                import json as _jq, os as _oq
                _qc = _jq.loads(_oq.environ.get("E12_QCFG", "{}"))
                _ti = spec["approaches"][args.amb_approach]
                _gx, _gy = sum(p[0] for p in _ti["stop_xy"]) / len(_ti["stop_xy"]), sum(p[1] for p in _ti["stop_xy"]) / len(_ti["stop_xy"])
                _gz = world.get_map().get_waypoint(carla.Location(_gx, _gy, 0.0)).transform.location.z
                vo.configure_queue(_ti, _gz, _qc.get("variant"), feed=not args.q_dev)
        io = CarlaJunctionIO(world, spec, noise)
        io.take_control()
        pol = make_policy(policy_name, spec, cfg)
        if args.shell:   # E16 L0
            pol = SafetyShell(pol, json.loads(args.shell), seed)
        world.get_spectator().set_transform(carla.Transform(carla.Location(cx, cy, 70.0),
                                                            carla.Rotation(pitch=-90.0)))

        info = spec["approaches"][args.amb_approach]
        fwd = (math.cos(math.radians(info["yaw"])), math.sin(math.radians(info["yaw"])))
        mid = (sum(p[0] for p in info["stop_xy"]) / len(info["stop_xy"]),
               sum(p[1] for p in info["stop_xy"]) / len(info["stop_xy"]))
        rec = None
        if args.rec_dir:   # PATCH_REC2: optional multi-camera recording (illustration only)
            import os as _os
            import queue as _rq
            import numpy as _rnp
            from carla_capture import cam_matrix as _cm, project as _proj
            _os.makedirs(args.rec_dir, exist_ok=True)
            _left = (math.sin(math.radians(info["yaw"])), -math.cos(math.radians(info["yaw"])))   # left of travel direction
            _cams = {   # name: (x, y, z, pitch, yaw, fov)
                "obl_l": (mid[0] - fwd[0] * 55.0 + _left[0] * 10.0, mid[1] - fwd[1] * 55.0 + _left[1] * 10.0, 30.0, -30.0, info["yaw"] + 8.0, 85.0),
                "obl_r": (mid[0] - fwd[0] * 55.0 - _left[0] * 10.0, mid[1] - fwd[1] * 55.0 - _left[1] * 10.0, 30.0, -30.0, info["yaw"] - 8.0, 85.0),
                "top": (cx - fwd[0] * 14.0, cy - fwd[1] * 14.0, 48.0, -90.0, info["yaw"] - 90.0, 90.0),
            }
            _q, _b, _geo = {}, {}, {}
            for _n, (x_, y_, z_, p_, w_, f_) in _cams.items():
                b_ = world.get_blueprint_library().find("sensor.camera.rgb")
                b_.set_attribute("image_size_x", "960"); b_.set_attribute("image_size_y", "540"); b_.set_attribute("fov", str(f_))
                b_.set_attribute("sensor_tick", str(1.0 / args.rec_fps))
                c_ = world.spawn_actor(b_, carla.Transform(carla.Location(x_, y_, z_), carla.Rotation(pitch=p_, yaw=w_)))
                q_ = _rq.Queue()
                c_.listen(q_.put)
                actors.append(c_)
                _q[_n], _b[_n] = q_, {}
                _geo[_n] = (_rnp.array(c_.get_transform().get_inverse_matrix()), _cm(960, 540, f_), 960, 540)
            rec = dict(q=_q, b=_b, geo=_geo, amb={}, n=0, project=_proj, t0=world.get_snapshot().timestamp.elapsed_seconds)
        fwd2 = mid2 = None
        if args.amb2_approach:
            info2 = spec["approaches"][args.amb2_approach]
            fwd2 = (math.cos(math.radians(info2["yaw"])), math.sin(math.radians(info2["yaw"])))
            mid2 = (sum(p[0] for p in info2["stop_xy"]) / len(info2["stop_xy"]), sum(p[1] for p in info2["stop_xy"]) / len(info2["stop_xy"]))
        spc = max(1, round(args.control_dt / args.dt))
        ctl_dt = spc * args.dt
        track_every = 0
        _tk = 0
        if args.track_port or args.cam4_ports:
            track_every = max(1, round(1.0 / (args.track_hz * args.dt)))
            if spc % track_every:
                raise SystemExit("track-hz must divide the control rate: %d ticks per control step, one tracker frame every %d ticks" % (spc, track_every))
        n_ctl = int(args.duration / ctl_dt)
        n_ctl += int(args.drain / ctl_dt)   # E14
        amb_tries, amb_t0, crossed, t_cross, amb_stopped = 0, None, False, None, 0.0
        blocker = None
        amb2, amb2_tries, amb2_t0, crossed2, t_cross2, amb2_stopped = None, 0, None, False, None, 0.0
        amb_t_eff = args.amb_t + random.Random(seed + 12345).uniform(0.0, args.amb_jitter)
        stop_t, cont, seen = defaultdict(float), defaultdict(float), set()
        near, counted, crossed_n = set(), set(), 0
        box_jam_s, box_stop_max = 0.0, 0
        first_jam_t, exit_log = None, []
        il_t0, il_ext_n, box_stop = None, 0, 0
        _qema, q_sum, q_ema_sum, q_n = None, 0.0, 0.0, 0
        import collections as _col
        cross_ev, green_ev, switch_ev, jam_snapshot, last_a, box_hist, _asg = [], [], [], None, {}, _col.deque(maxlen=12), {}
        max_wait = switches = false_pre = 0.0
        stopped_sum, win_steps, modes, prev_y = 0.0, 0, defaultdict(int), False
        first_seen_t, entry_yaw, ydev, crossed_main = {}, {}, {}, 0   # E14
        gstuck = {}   # E14b
        _an = json.loads(args.arr_noise) if args.arr_noise else None   # E15
        _arr_rng = random.Random(seed * 7919 + 13)
        _arr_hist = __import__("collections").deque()
        _pc = time.perf_counter; _step_ms, _obs_ms, _trk_ms = [], [], []   # E16 latency bookkeeping
        _cl = dict(steps=0, cam=0.0, api=0.0, mae=0.0, stop_eq=0)   # E17

        for k in range(n_ctl):
            t = k * ctl_dt
            if amb is None and t >= amb_t_eff and amb_tries < 10:
                amb = world.try_spawn_actor(world.get_blueprint_library().find("vehicle.ford.ambulance"),
                                            amb_spawn_tf(world, spec, args.amb_approach, args.amb_dist))
                if amb is None:
                    amb_tries += 1
                else:
                    amb.set_autopilot(True, args.tm_port)
                    tm.auto_lane_change(amb, False)
                    tm.ignore_lights_percentage(amb, 0.0)
                    try:
                        tm.set_route(amb, ["Straight"] * 4)
                    except Exception as e:
                        print("WARN set_route:", e)
                    try:
                        amb.set_light_state(carla.VehicleLightState(
                            carla.VehicleLightState.Special1 | carla.VehicleLightState.Special2))
                    except Exception as e:
                        print("WARN siren lights:", e)
                    actors.append(amb)
                    if args.trace:
                        cs = world.spawn_actor(world.get_blueprint_library().find("sensor.other.collision"),
                                               carla.Transform(), attach_to=amb)
                        cs.listen(lambda e: coll.append((e.other_actor.type_id.split(".")[-1],
                                                         round(e.transform.location.x, 1),
                                                         round(e.transform.location.y, 1))))
                        actors.append(cs)
                    amb_t0 = t
                    if args.blocker_gap > 0.0 and blocker is None:   # T4b: occluding heavy vehicle ahead of the ambulance
                        for _bn in ("vehicle.carlamotors.european_hgv", "vehicle.carlamotors.carlacola"):
                            try:
                                _bbp = world.get_blueprint_library().find(_bn)
                                blocker = world.try_spawn_actor(_bbp, amb_spawn_tf(world, spec, args.amb_approach, max(args.amb_dist - args.blocker_gap, 1.0)))
                            except Exception as e:
                                print("WARN blocker %s: %s" % (_bn, e))
                                blocker = None
                            if blocker is not None:
                                break
                        if blocker is not None:
                            blocker.set_autopilot(True, args.tm_port)
                            tm.auto_lane_change(blocker, False)
                            tm.ignore_lights_percentage(blocker, 0.0)
                            try:
                                tm.set_route(blocker, ["Straight"] * 4)
                            except Exception as e:
                                print("WARN set_route blocker:", e)
                            actors.append(blocker)
                            print("blocker spawned:", blocker.type_id)
                    world.tick()
            if args.amb2_approach and amb2 is None and amb is not None and amb_t0 is not None and t >= amb_t0 + args.amb2_dt and amb2_tries < 10:
                amb2 = world.try_spawn_actor(world.get_blueprint_library().find("vehicle.ford.ambulance"),
                                             amb_spawn_tf(world, spec, args.amb2_approach, args.amb2_dist if args.amb2_dist > 0 else args.amb_dist))
                if amb2 is None:
                    amb2_tries += 1
                else:
                    amb2.set_autopilot(True, args.tm_port)
                    tm.auto_lane_change(amb2, False)
                    tm.ignore_lights_percentage(amb2, 0.0)
                    try:
                        tm.set_route(amb2, ["Straight"] * 4)
                    except Exception as e:
                        print("WARN set_route amb2:", e)
                    try:
                        amb2.set_light_state(carla.VehicleLightState(carla.VehicleLightState.Special1 | carla.VehicleLightState.Special2))
                    except Exception as e:
                        print("WARN siren lights amb2:", e)
                    actors.append(amb2)
                    amb2_t0 = t
                    world.tick()

            _to = _pc()
            obs = io.read_obs(t, vis)
            _obs_ms.append((_pc() - _to) * 1e3)
            if args.track_queue and getattr(vo, "qe", None) is not None:   # E12: queue of the target approach from tracks
                _qcnt = vo.queue_counts()
                _ap0 = obs.approaches.get(vo.target_lane)
                if _qcnt is not None and _ap0 is not None:
                    vo.record(t, int(_ap0.queue), _qcnt)
                    if args.q_dev:   # E12b: attribution of the counted tracks against the API queue
                        _info = {}
                        for _v in world.get_actors().filter("vehicle.*"):
                            _tr, _vel = _v.get_transform(), _v.get_velocity()
                            _a2, _d2 = io._assign(_tr.location.x, _tr.location.y, _tr.rotation.yaw)
                            _info[str(_v.id)] = (_a2, float(math.hypot(_vel.x, _vel.y)), float(_d2) if _d2 is not None else 0.0)
                        vo.record_attr(t, _info, vo.queue_counted())
                    if vo.q_feed and vo.q_variant in _qcnt:
                        import dataclasses as _dc
                        obs = _dc.replace(obs, approaches={**obs.approaches, vo.target_lane: _dc.replace(_ap0, queue=int(_qcnt[vo.q_variant]))})
                        vo.q_replaced += 1
            _qt = float(sum(_a.queue for _a in obs.approaches.values()))
            _qema = _qt if _qema is None else _qema + (ctl_dt / 60.0) * (_qt - _qema)
            if t >= args.warmup:
                q_sum += _qt; q_ema_sum += _qema; q_n += 1
            if args.exit_diag or getattr(pol, "wants_exit", False):   # T10: exit-corridor occupancy (ground truth) before the decision
                import exit_sense as _es
                _ex = _es.exit_counts(spec, cx, cy, [(_v.get_transform().location.x, _v.get_transform().location.y, _v.get_transform().rotation.yaw,
                                                      math.hypot(_v.get_velocity().x, _v.get_velocity().y)) for _v in world.get_actors().filter("vehicle.*")])
                if hasattr(pol, "exit_q"):
                    pol.exit_q = {_a: float(_c[0]) for _a, _c in _ex.items()}
                if t >= args.warmup:
                    exit_log.append((t, max(_c[0] for _c in _ex.values()), sum(_c[0] for _c in _ex.values())))
            if getattr(pol, "wants_arr", False):   # E13: vehicle lists (dist to stop line, speed) per approach, ground truth from the CARLA API
                _arr = {}
                for _v in world.get_actors().filter("vehicle.*"):
                    _tr, _vel = _v.get_transform(), _v.get_velocity()
                    _a, _d = io._assign(_tr.location.x, _tr.location.y, _tr.rotation.yaw)
                    if _a is not None:
                        _arr.setdefault(_a, []).append((float(_d), float(math.hypot(_vel.x, _vel.y))))
                if args.cam_lists and vo is not None and getattr(vo, "qe", None) is not None and getattr(vo.qe, "t_last", None) is not None:   # E17: camera-derived list for the camera approach
                    _ca = _cam_lists(vo.qe, t); _aa = _arr.get(vo.target_lane, [])
                    _cl["steps"] += 1; _cl["cam"] += len(_ca); _cl["api"] += len(_aa); _cl["mae"] += abs(len(_ca) - len(_aa))
                    _cl["stop_eq"] += 1 if sum(1 for d_, v_ in _ca if v_ < 0.5) == sum(1 for d_, v_ in _aa if v_ < 0.5) else 0
                    _arr = dict(_arr); _arr[vo.target_lane] = _ca
                if _an:   # E15: sensing-error injection on the vehicle lists
                    _arr = _an_apply(_arr, t, _an, _arr_rng, _arr_hist)
                if _cam4_vos:
                    import dataclasses as _dc4
                    _new_apps = {}; _api_arr = dict(_arr); _cam_arr = {}
                    for _app4, _vo4 in _cam4_vos.items():
                        _ca4 = _cam_lists(_vo4.qe, t) if (getattr(_vo4, "qe", None) is not None and getattr(_vo4.qe, "t_last", None) is not None) else []
                        _cam_arr[_app4] = _ca4
                        _cq4 = sum(1 for d_, v_ in _ca4 if v_ < 0.5 and d_ <= io.queue_len_m)
                        # Pure camera-derived wait_s via stationary track history (zero API!)
                        _wmax4 = 0.0; _alive_tids = set()
                        if getattr(_vo4, "qe", None) is not None:
                            for _tid4, _h4 in _vo4.qe.hist.items():
                                if not _h4 or t - _h4[-1][0] > 0.45: continue
                                _dx4, _dy4 = _vo4.qe.mid[0] - _h4[-1][1], _vo4.qe.mid[1] - _h4[-1][2]
                                _a4 = _dx4 * _vo4.qe.fwd[0] + _dy4 * _vo4.qe.fwd[1]; _l4 = -_dx4 * _vo4.qe.fwd[1] + _dy4 * _vo4.qe.fwd[0]
                                if not (-1.0 <= _a4 <= io.queue_len_m and abs(_l4) <= 3.5): continue
                                _v4 = 2.0
                                if len(_h4) >= 8:
                                    _med4 = lambda seg, idx: sorted(p[idx] for p in seg)[len(seg) // 2]
                                    _dt4 = _h4[-2][0] - _h4[-7][0]
                                    _v4 = math.hypot(_med4(_h4[-3:], 1) - _med4(_h4[-8:-5], 1), _med4(_h4[-3:], 2) - _med4(_h4[-8:-5], 2)) / max(_dt4, 0.2)
                                if _v4 < 0.5:
                                    _alive_tids.add(_tid4)
                                    _wmax4 = max(_wmax4, t - _cam4_wait[_app4].setdefault(_tid4, t))
                            for _tid4 in list(_cam4_wait[_app4]):
                                if _tid4 not in _alive_tids: _cam4_wait[_app4].pop(_tid4, None)
                        _ap4 = obs.approaches[_app4]
                        _new_apps[_app4] = _dc4.replace(_ap4, queue=int(_cq4), wait_s=float(_wmax4))
                        if t >= args.warmup:
                            _aq4 = int(_ap4.queue); _aa4 = len(_api_arr.get(_app4, []))
                            _cam4_stat["steps"] += 1
                            _cam4_stat["q_mae"] += abs(_cq4 - _aq4)
                            _cam4_stat["a_mae"] += abs(len(_ca4) - _aa4)
                            _cam4_stat["stop_tp"] += min(_cq4, _aq4)
                            _cam4_stat["stop_api"] += _aq4
                    obs = _dc4.replace(obs, approaches=_new_apps)
                    _arr = _cam_arr
                pol.arr = _arr
            if hasattr(pol, "queue_len"):   # E16: independent stop-bar / queue detector length for the trust supervisor
                pol.queue_len = io.queue_len_m
            if hasattr(pol, "wants_ev"):   # E16: ambulance state (approach, distance to the stop line, speed) for the just-in-time preemption
                pol.ev = None
                if amb is not None:
                    try:
                        _at, _vl = amb.get_transform(), amb.get_velocity(); _a2, _d2 = io._assign(_at.location.x, _at.location.y, _at.rotation.yaw)
                        if _a2 is not None: pol.ev = (_a2, float(_d2), float(math.hypot(_vl.x, _vl.y)))
                    except Exception:
                        pol.ev = None
            _ts = _pc()
            dec = pol.step(obs, ctl_dt)
            _step_ms.append((_pc() - _ts) * 1e3)
            if args.step_log:
                with open(args.step_log, "a", encoding="utf-8") as _sf:
                    _sf.write(json.dumps(dict(policy=policy_name, seed=seed, t=t, phase=dec.phase, yellow=bool(dec.yellow),
                        mode=dec.mode, reason=str(dec.reason)[:60], pressure={str(k): float(v) for k, v in dec.pressure.items()},
                        queue={a_: o_.queue for a_, o_ in obs.approaches.items()},
                        wait={a_: o_.wait_s for a_, o_ in obs.approaches.items()}, n_em=len(obs.emergencies))) + "\n")
            if args.all_red > 0.0:
                if prev_dec is not None and prev_dec.yellow and not dec.yellow and dec.phase != prev_dec.phase:
                    red_until = t + args.all_red
                    if args.cross_log:
                        green_ev.append((round(t, 1), int(dec.phase), round(t + args.all_red, 1), sum(1 for a_ in spec["phases"][str(dec.phase)] for d_, v_ in _asg.get(a_, []) if v_ < 0.5 and d_ <= 50.0)))
                if args.box_interlock > 0.0:   # E13: box-clearance interlock
                    _pc = prev_dec is not None and prev_dec.yellow and not dec.yellow and dec.phase != prev_dec.phase
                    red_until, il_t0, _ext = _e13.interlock_update(t, red_until, il_t0, _pc, box_stop, args.all_red, args.box_interlock, ctl_dt)
                    il_ext_n += 1 if _ext else 0
                if t < red_until:
                    for tls in io.lights.values():
                        for tl in tls:
                            tl.set_state(carla.TrafficLightState.Red)
                    red_steps += 1
                else:
                    io.apply(dec)
            else:
                io.apply(dec)
            prev_dec = dec
            if args.hud:
                world.debug.draw_string(carla.Location(cx, cy, 12.0), "%s t=%3.0fs ph=%d%s %s" % (
                    policy_name, t, dec.phase, "Y" if dec.yellow else "", dec.mode), draw_shadow=False,
                    color=carla.Color(255, 255, 0), life_time=ctl_dt + 0.05)

            # ground-truth metrics
            in_win = t >= args.warmup
            present, now_assigned, n_stopped = False, set(), 0
            box_n = box_stop = 0
            amb_v = amb_d = amb_xy = None
            others = []
            _asg, _boxv = {}, []
            _boxids = []
            for v in list(world.get_actors().filter("vehicle.*")):
                tf, vel = v.get_transform(), v.get_velocity()
                speed = math.hypot(vel.x, vel.y)
                others.append((v.id, v.type_id, tf.location.x, tf.location.y, speed))
                if abs(tf.location.x - cx) <= 12.0 and abs(tf.location.y - cy) <= 12.0:
                    box_n += 1
                    box_stop += 1 if speed < 0.3 else 0
                    _boxids.append((v.id, speed))
                    if args.cross_log:
                        _boxv.append((round(tf.location.x - cx, 1), round(tf.location.y - cy, 1), round(tf.rotation.yaw, 0), round(speed, 1)))
                a, d = io._assign(tf.location.x, tf.location.y, tf.rotation.yaw)
                if args.cross_log and a is not None:
                    _asg.setdefault(a, []).append((float(d), float(speed)))
                if amb2 is not None and v.id == amb2.id:
                    proj2 = (mid2[0] - tf.location.x) * fwd2[0] + (mid2[1] - tf.location.y) * fwd2[1]
                    if not crossed2:
                        if proj2 <= 0.0:
                            crossed2, t_cross2 = True, t
                        elif speed < io.stop_speed:
                            amb2_stopped += ctl_dt
                    continue
                if amb is not None and v.id == amb.id:
                    present = a is not None
                    proj = (mid[0] - tf.location.x) * fwd[0] + (mid[1] - tf.location.y) * fwd[1]
                    amb_v, amb_d, amb_xy = speed, proj, (tf.location.x, tf.location.y)
                    if not crossed:
                        if proj <= 0.0:
                            crossed, t_cross = True, t
                        elif speed < io.stop_speed:
                            amb_stopped += ctl_dt
                    continue
                if a is not None and d <= 12.0:
                    near.add(v.id)
                    if args.cross_log:
                        last_a[v.id] = (a, speed)
                elif a is None and v.id in near and v.id not in counted:
                    counted.add(v.id)
                    if args.cross_log:
                        _la = last_a.get(v.id)
                        cross_ev.append((round(t, 1), _la[0] if _la else None, round(_la[1], 2) if _la else None, int(dec.phase), bool(dec.yellow), bool(t < red_until)))
                    if in_win:
                        crossed_n += 1
                        if t < args.duration:
                            crossed_main += 1
                if a is not None and v.id not in first_seen_t:   # E14: first assignment (arrival at the approach zone) and entry heading
                    first_seen_t[v.id] = (t, a)
                    entry_yaw[v.id] = tf.rotation.yaw
                if v.id in entry_yaw and abs(tf.location.x - cx) <= 25.0 and abs(tf.location.y - cy) <= 25.0:
                    _dy = wrap_deg(tf.rotation.yaw - entry_yaw[v.id])
                    if v.id not in ydev or abs(_dy) > abs(ydev[v.id]):
                        ydev[v.id] = _dy
                if a is None or not in_win:
                    continue
                now_assigned.add(v.id)
                seen.add(v.id)
                if d <= 8.0 and speed < 0.3 and a in spec["phases"][str(dec.phase)] and not dec.yellow and not (t < red_until):   # E14b: front vehicle standing in its own green
                    gstuck[v.id] = gstuck.get(v.id, 0.0) + ctl_dt
                if d <= io.queue_len_m and speed < io.stop_speed:
                    n_stopped += 1
                    stop_t[v.id] += ctl_dt
                    cont[v.id] += ctl_dt
                    max_wait = max(max_wait, cont[v.id])
                else:
                    cont[v.id] = 0.0
            for vid in list(cont):
                if vid not in now_assigned:
                    cont[vid] = 0.0
            if args.trace:
                near_txt = ""
                if amb_xy is not None and not crossed and amb_v < 0.3:
                    cand = [(math.hypot(o[2] - amb_xy[0], o[3] - amb_xy[1]), o) for o in others if o[0] != amb.id]
                    if cand:
                        dmin, o = min(cand, key=lambda c: c[0])
                        near_txt = " nearest=%s(%s) d=%.1f v=%.1f" % (o[0], o[1].split(".")[-1], dmin, o[4])
                print("TR t=%.0f ph=%d%s %s amb_v=%s amb_d=%s box=%d/stopped=%d coll=%d%s" % (
                    t, dec.phase, "Y" if dec.yellow else "", dec.mode,
                    "-" if amb_v is None else "%.1f" % amb_v, "-" if amb_d is None else "%.0f" % amb_d,
                    box_n, box_stop, len(coll), near_txt))
            if args.cross_log:
                box_hist.append((round(t, 1), box_n, box_stop, int(dec.phase), bool(dec.yellow), bool(t < red_until)))
            if in_win:
                win_steps += 1
                box_stop_max = max(box_stop_max, box_stop)
                if box_stop >= 8:
                    box_jam_s += ctl_dt
                    if first_jam_t is None:
                        first_jam_t = t
                        if args.cross_log:
                            jam_snapshot = dict(t=t, phase=int(dec.phase), yellow=bool(dec.yellow), allred=bool(t < red_until), t_in_phase=getattr(pol, "t", None), veh=_boxv[:30], hist=list(box_hist))
                            jam_snapshot["boxveh"] = [(first_seen_t.get(_i, (None, None))[1], round(ydev.get(_i, 0.0), 0), round(_s, 1)) for _i, _s in _boxids]   # E14
                stopped_sum += n_stopped
                modes[dec.mode] += 1
                if dec.yellow and not prev_y:
                    switches += 1
                    if args.cross_log:
                        _cur = [x for a_ in spec["phases"][str(dec.phase)] for x in _asg.get(a_, [])]
                        switch_ev.append((round(t, 1), int(dec.phase), box_n, box_stop, sum(1 for d_, v_ in _cur if v_ > 2.0 and d_ < 30.0), sum(1 for d_, v_ in _cur if _e13.in_dilemma(d_, v_, 3.0)), sum(1 for d_, v_ in _cur if v_ < 0.5 and d_ <= 50.0)))
                if dec.reason.startswith("emergency[") and not present:
                    false_pre += ctl_dt
            prev_y = dec.yellow
            if t >= args.duration:   # E14: no new inflow in the drain; stop early when every approach zone and the box are empty
                next_spawn = 1e18
                if t >= args.duration + 5.0 and not now_assigned and box_n == 0:
                    break
            if _dp:   # E16: weighted spawn points for the current period
                sps = _weighted_sps(_sps0, _spmap, _dp, t)
            for i in range(spc):
                if i == spc - 1 and args.inflow > 0 and sps:   # spawn just before the last tick so the
                    while t >= next_spawn:                      # next read sees a valid transform
                        next_spawn += 1.0 / args.inflow
                        bp = rng.choice(bps)
                        if bp.has_attribute("color"):
                            bp.set_attribute("color", rng.choice(bp.get_attribute("color").recommended_values))
                        v = world.try_spawn_actor(bp, rng.choice(sps))
                        if v is not None:
                            v.set_autopilot(True, args.tm_port)
                            actors.append(v)
                            n_inflow += 1
                            if args.straight_only:
                                _straight_route(tm, v)
                _f = world.tick()
                if rec is not None and amb is not None:
                    _p = amb.get_transform().location
                    rec["amb"][_f] = (_p.x, _p.y, _p.z)
                if track_every:
                    _tk += 1
                    if _tk % track_every == 0:
                        _tt = _pc()
                        if _cam4_vos:
                            for _vo4 in _cam4_vos.values():
                                _vo4.track_frame(_tk * args.dt)
                        else:
                            vo.track_frame(_tk * args.dt)
                        _trk_ms.append((_pc() - _tt) * 1e3)
            if rec is not None:
                _rec_flush2(rec, args, policy_name, seed, "phase %d%s | %s" % (dec.phase, "Y" if dec.yellow else "", dec.mode))

        if rec is not None:
            _rec_flush2(rec, args, policy_name, seed, "")
            print("recorded frames:", rec["n"], "->", args.rec_dir)
        e14_drain = max(0.0, t + ctl_dt - args.duration)   # E14 post-loop summaries
        _main_s = max(args.duration - args.warmup, 1e-9)
        e14_arr = [(_tt, _aa) for _tt, _aa in first_seen_t.values() if args.warmup <= _tt < args.duration]
        e14_arr_by = {}
        for _tt, _aa in e14_arr:
            e14_arr_by[_aa] = e14_arr_by.get(_aa, 0) + 1
        _sv = sorted(stop_t.get(_i, 0.0) for _i in seen)
        e14_p95 = _sv[min(len(_sv) - 1, int(0.95 * len(_sv)))] if _sv else None
        e14_unf = len([_i for _i in seen if _i not in counted])
        e14_moves = dict(straight=0, turn_pos=0, turn_neg=0, unk=0)
        for _i, (_tt, _aa) in first_seen_t.items():
            if not (args.warmup <= _tt < args.duration):
                continue
            _d = ydev.get(_i)
            if _d is None:
                e14_moves["unk"] += 1
            elif abs(_d) < 35.0:
                e14_moves["straight"] += 1
            else:
                e14_moves["turn_pos" if _d > 0 else "turn_neg"] += 1
        e14_ng_ids = [_i for _i in seen if (_i in counted) or (_i in now_assigned)]   # E14b: non-ghost vehicles
        e14_ng_stop = sorted(stop_t.get(_i, 0.0) for _i in e14_ng_ids)
        e14_ng_mean = (sum(e14_ng_stop) / len(e14_ng_stop)) if e14_ng_stop else None
        e14_ng_p95 = e14_ng_stop[min(len(e14_ng_stop) - 1, int(0.95 * len(e14_ng_stop)))] if e14_ng_stop else None
        e14_stuck = {_i for _i, _g in gstuck.items() if _g >= 25.0}
        e14_ns_stop = sorted(stop_t.get(_i, 0.0) for _i in e14_ng_ids if _i not in e14_stuck)
        e14_ns_mean = (sum(e14_ns_stop) / len(e14_ns_stop)) if e14_ns_stop else None
        e14_ns_p95 = e14_ns_stop[min(len(e14_ns_stop) - 1, int(0.95 * len(e14_ns_stop)))] if e14_ns_stop else None
        e14_srv = [(_tt, _aa) for _i, (_tt, _aa) in first_seen_t.items() if args.warmup <= _tt < args.duration and _i in counted]
        e14_srv_by = {}
        for _tt, _aa in e14_srv:
            e14_srv_by[_aa] = e14_srv_by.get(_aa, 0) + 1
        win_s = max(win_steps * ctl_dt, 1e-9)
        return dict(
            source="CARLA", map=args.map, spec=spec.get("name"), policy=policy_name, seed=seed,
            duration_s=args.duration, warmup_s=args.warmup, control_dt=ctl_dt, n_traffic=n_spawned,
            n_inflow=n_inflow, all_red_s=args.all_red, all_red_steps=red_steps,
            noise=dict(p_miss=args.p_miss, p_miss_emerg=args.p_miss_emerg, p_miss_far=args.p_miss_far, far_m=args.far_m, p_emerg_as_car=args.p_emerg_as_car, fp_per_min=args.fp_per_min),
            weather=args.weather, visibility=vis,
            amb_approach=args.amb_approach, amb_t=amb_t_eff, amb_spawned=amb is not None, amb_crossed=crossed,
            amb_stopped_s=amb_stopped, blocker_gap=args.blocker_gap, blocker_spawned=blocker is not None,
            amb_time_to_cross_s=(t_cross - amb_t0) if (crossed and amb_t0 is not None) else None,
            amb2_approach=args.amb2_approach, amb2_spawned=amb2 is not None, amb2_crossed=crossed2, amb2_stopped_s=amb2_stopped,
            amb2_time_to_cross_s=(t_cross2 - amb2_t0) if (crossed2 and amb2_t0 is not None) else None,
            amb_gap_s=abs(amb_stopped - amb2_stopped) if args.amb2_approach else None,
            amb_sum_stopped_s=(amb_stopped + amb2_stopped) if args.amb2_approach else None,
            amb_first=(("A" if (t_cross is not None and (t_cross2 is None or t_cross <= t_cross2)) else "B") if args.amb2_approach else None),
            norm_stopped_s_per_veh=(sum(stop_t.values()) / len(seen)) if seen else None,
            norm_stopped_veh_mean=stopped_sum / max(win_steps, 1), norm_n_veh=len(seen),
            norm_crossed=crossed_n, norm_crossed_per_min=crossed_n / (win_s / 60.0),
            box_jam_s=box_jam_s, box_stop_max=box_stop_max, first_jam_t=first_jam_t,
            exit_q_mean=(sum(e[1] for e in exit_log) / len(exit_log)) if exit_log else None,
            exit_q_max=max((e[1] for e in exit_log), default=None),
            exit_q_frac_ge4=(sum(1 for e in exit_log if e[1] >= 4) / len(exit_log)) if exit_log else None,
            exit_q_before_jam=max((e[1] for e in exit_log if first_jam_t is not None and first_jam_t - 10.0 <= e[0] <= first_jam_t), default=None),
            il_ext_steps=il_ext_n, box_interlock=args.box_interlock,
            cross_events=cross_ev if args.cross_log else None, green_events=green_ev if args.cross_log else None, switch_events=switch_ev if args.cross_log else None, jam_snapshot=jam_snapshot,
            drain_used_s=e14_drain, n_left=len(now_assigned), n_unfinished=e14_unf, delay_total_s=float(sum(stop_t.values())), stopped_p95=e14_p95,
            arr_main=len(e14_arr), arr_by_app=e14_arr_by, arr_rate_main_per_min=len(e14_arr) / (_main_s / 60.0), crossed_main=crossed_main,
            crossed_main_per_min=crossed_main / (_main_s / 60.0), moves=e14_moves, straight_only=bool(args.straight_only), drain_s=args.drain,
            n_ng=len(e14_ng_stop), delay_ng_mean=e14_ng_mean, stopped_p95_ng=e14_ng_p95, ghost_n=len(seen) - len(e14_ng_stop),
            stuck_n=len([_i for _i in e14_ng_ids if _i in e14_stuck]), n_ns=len(e14_ns_stop), delay_ns_mean=e14_ns_mean, stopped_p95_ns=e14_ns_p95,
            arr_served_main=len(e14_srv), arr_served_by_app=e14_srv_by, arr_served_rate_main_per_min=len(e14_srv) / (_main_s / 60.0),
            arr_noise=args.arr_noise,
            cam_lists=(dict(steps=_cl["steps"], mean_cam=_cl["cam"] / max(_cl["steps"], 1), mean_api=_cl["api"] / max(_cl["steps"], 1), mae=_cl["mae"] / max(_cl["steps"], 1), stopped_equal_share=_cl["stop_eq"] / max(_cl["steps"], 1)) if args.cam_lists else None),
            cam4=(dict(steps=_cam4_stat["steps"], q_mae=_cam4_stat["q_mae"]/max(_cam4_stat["steps"],1), a_mae=_cam4_stat["a_mae"]/max(_cam4_stat["steps"],1), stop_recall=_cam4_stat["stop_tp"]/max(_cam4_stat["stop_api"],1)) if _cam4_vos else None),
            lat_step_ms=_lat_stats(_step_ms), lat_obs_ms=_lat_stats(_obs_ms), lat_trk_ms=_lat_stats(_trk_ms), pol_stats=(pol.stats() if hasattr(pol, "stats") else None), demand_plan=args.demand_plan, shell=args.shell,
            q_total_mean=(q_sum / q_n) if q_n else None, q_ema60_mean=(q_ema_sum / q_n) if q_n else None, sched_w_mean=getattr(pol, "w_mean", None),
            max_wait_s=max_wait, switches_per_h=switches / win_s * 3600.0, false_preempt_s=false_pre,
            modes={k: v * ctl_dt for k, v in modes.items()}, wall_s=time.time() - t_wall,
            **(vo.stats() if vo is not None else {}))
    finally:
        try:
            if vo is not None:
                vo.close()
            for _vo4 in _cam4_vos.values():
                _vo4.close()
            if io is not None:
                io.release_control()
            client.apply_batch([carla.command.DestroyActor(a) for a in actors])
            world.tick()
            s = world.get_settings()
            s.synchronous_mode, s.fixed_delta_seconds, s.no_rendering_mode = False, None, False
            world.apply_settings(s)
            tm.set_synchronous_mode(False)
        except Exception as e:
            print("WARN cleanup:", e)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", default="junction_spec_town05_idx14.json")
    ap.add_argument("--map", default="Town05_Opt")
    ap.add_argument("--policies", default="fixed,preempt,maxpressure,fuzzy")
    ap.add_argument("--seeds", default="0")
    ap.add_argument("--duration", type=float, default=160.0)
    ap.add_argument("--warmup", type=float, default=20.0)
    ap.add_argument("--amb-t", type=float, default=40.0)
    ap.add_argument("--amb-jitter", type=float, default=66.0)
    ap.add_argument("--any-spawn", action="store_true")
    ap.add_argument("--amb-approach", default="A0")
    ap.add_argument("--amb-dist", type=float, default=30.0)
    ap.add_argument("--amb2-approach", default="", help="second ambulance approach (T2); empty = off")
    ap.add_argument("--amb2-dt", type=float, default=0.0, help="seconds after the first ambulance spawn")
    ap.add_argument("--amb2-dist", type=float, default=0.0, help="spawn distance of the second ambulance; 0 = same as --amb-dist")
    ap.add_argument("--track-port", type=int, default=0, help="tracker server port (WSL, det_server_trk.py); 0 = off")
    ap.add_argument("--box-interlock", type=float, default=0.0, help="E13: extend the all-red while vehicles are stopped in the junction box, at most this many seconds beyond --all-red; 0 = off")
    ap.add_argument("--drain", type=float, default=0.0, help="E14: after --duration the inflow stops and the run goes on until the approach zones and the box are empty, at most this many seconds; 0 = off")
    ap.add_argument("--straight-only", action="store_true", help="E14: background vehicles get a straight-only Traffic Manager route (lock diagnosis)")
    ap.add_argument("--arr-noise", default="", help="E15: JSON {sigma_d, sigma_v, p_miss, delay_s} degrading the vehicle lists of va/va_g/mpc/act_sb; empty = off")
    ap.add_argument("--demand-plan", default="", help="E16: JSON {\"t0\": {\"A0\": w, ...}, ...}: integer weights of the approaches for the inflow spawn points from t0 on; empty = off")
    ap.add_argument("--shell", default="", help="E16: JSON config of the SafetyShell wrapper (deadline_ms, p_exc, p_slow, slow_ms, max_hold); empty = off")
    ap.add_argument("--cam-lists", action="store_true", help="E17: the vehicle list of the camera approach comes from the ByteTrack ground-plane tracks (needs --track-port --track-queue); other approaches keep the API lists")
    ap.add_argument("--cam4-ports", default="", help="E18: comma-separated 4 tracker ports for A0,A1,A2,A3 (100%% ZERO-API perception: arr, queue, wait_s all from cameras)")
    ap.add_argument("--cross-log", action="store_true", help="E13 diagnostics: cross_events, green_events, switch_events, jam_snapshot, box_hist in the result (no behaviour change)")
    ap.add_argument("--track-queue", action="store_true", help="E12: with --track-port, estimate the target approach queue from tracks (QueueTrackObserver)")
    ap.add_argument("--q-dev", action="store_true", help="E12: with --track-queue, only record the estimates against the API queue; do not feed the controller")
    ap.add_argument("--exit-diag", action="store_true", help="T10: sense straight-through exit corridors (exit_sense.py) and report exit_q_*; needed by policies with beta != 0")
    ap.add_argument("--count-diag", action="store_true", help="T4b: with --track-port, add counting diagnostics (cnt_*); controller path unchanged")
    ap.add_argument("--blocker-gap", type=float, default=0.0, help="T4b: >0 spawns a heavy vehicle this many metres ahead of the ambulance (same lane); 0 = off")
    ap.add_argument("--track-hz", type=float, default=5.0, help="frames per second sent to the tracker (must divide the control rate in ticks)")
    ap.add_argument("--n-traffic", type=int, default=40)
    ap.add_argument("--inflow", type=float, default=0.5, help="new background vehicles per second")
    ap.add_argument("--control-dt", type=float, default=1.0)
    ap.add_argument("--dt", type=float, default=0.05)
    ap.add_argument("--p-miss", type=float, default=0.0)
    ap.add_argument("--p-emerg-as-car", type=float, default=0.0)
    ap.add_argument("--fp-per-min", type=float, default=0.0)
    ap.add_argument("--hold-s", type=float, default=2.0)
    ap.add_argument("--p-miss-far", type=float, default=0.0)
    ap.add_argument("--p-miss-emerg", type=float, default=-1.0, help="miss chance for emergency classes (<0: same as --p-miss)")
    ap.add_argument("--far-m", type=float, default=60.0)
    ap.add_argument("--weather", default="", help="CARLA preset name (ClearNoon, HardRainNoon, ClearNight, Fog, ...)")
    ap.add_argument("--use-visibility", action="store_true", help="feed the (uncalibrated) weather visibility proxy to the controller")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=2000)
    ap.add_argument("--tm-port", type=int, default=8000)
    ap.add_argument("--out", default="results_carla.jsonl")
    ap.add_argument("--hud", action="store_true")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--all-red", type=float, default=0.0, help="seconds of all-red after each yellow")
    ap.add_argument("--rec-dir", default="", help="write raw camera frames (JPEG) + meta.jsonl here; empty = off")
    ap.add_argument("--rec-fps", type=float, default=10.0)
    ap.add_argument("--rec-from", type=float, default=0.0)
    ap.add_argument("--rec-to", type=float, default=1e9)
    ap.add_argument("--hybrid-port", type=int, default=0, help="detector server port (WSL); 0 = off")
    ap.add_argument("--det-host", default="127.0.0.1")
    ap.add_argument("--det-conf", type=float, default=0.5)
    ap.add_argument("--cam-height", type=float, default=16.0)
    ap.add_argument("--cam-pitch", type=float, default=-28.0)
    ap.add_argument("--fov", type=float, default=70.0)
    ap.add_argument("--det-log", default="")
    ap.add_argument("--step-log", default="", help="DIAGNOSTIC: append one json line per control step")
    args = ap.parse_args()

    spec = load_spec(args.spec)
    client = carla.Client(args.host, args.port)
    client.set_timeout(120.0)
    for seed in [int(x) for x in args.seeds.split(",")]:
        for pol in args.policies.split(","):
            res = run_one(client, spec, pol, seed, args)
            line = json.dumps(res)
            print(line)
            with open(args.out, "a") as f:
                f.write(line + "\n")


if __name__ == "__main__":
    main()
