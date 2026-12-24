"""T1 controller variants (phase 2). Subclasses of FuzzyJunctionController; the safety layer
(min/max green, yellow) and the emergency arbitration are inherited unchanged. Only the rule that
chooses the phase for ORDINARY traffic differs.

  v1_mp_ev        normal layer = max-pressure (CARLA definition), emergency layer = ours.
                  Honest name: the fuzzy logic is used only in the emergency layer.
  v2_fuzzy_dq     fuzzy switch score from the RAW queue difference (no clamp, no capacity
                  normalisation) + wait difference + downstream occupancy.
  v3_fuzzy_tuned  the original fuzzy pressure rules with tunable parameters (defaults = original).
  (v4 = plain max-pressure with tuned min/max green; it lives in carla_runner / toy_sim.)

Parameters are read from the JSON file named by env P2_VARIANT_PARAMS ({"v3_fuzzy_tuned": {...}}).
"""
from __future__ import annotations

import dataclasses
import json
import os
from typing import Dict, Mapping, Optional, Tuple

from fuzzy_core import TSK, ramp_down, ramp_up, tri
from junction_controller import DEGRADED, FuzzyJunctionController
from junction_model import JunctionConfig, JunctionObs

VARIANTS = ("v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned")

V2_DEFAULT = dict(switch_thr=0.5, one=0.55, few=0.8, many=1.0, wait_only=0.6,
                  full_one=0.0, full_few=0.2, full_many=0.4, min_green=10.0, max_green=60.0)
V3_DEFAULT = dict(q_scale=1.0, low_free=0.25, med_free=0.6, high_free=1.0, wait_long_free=0.9,
                  switch_margin=0.15, min_green=10.0, max_green=60.0)
# ratios BUSY/FREE and FULL/FREE of the original rule table
_ROW_RATIO = {"LOW": (0.15 / 0.25, 0.05 / 0.25), "MED": (0.4 / 0.6, 0.1 / 0.6), "HIGH": (0.6 / 1.0, 0.15 / 1.0)}
_WAIT_RATIO = (0.7 / 0.9, 0.4 / 0.9)


def _merge(default: Mapping[str, float], given: Optional[Mapping[str, float]], what: str) -> Dict[str, float]:
    out = dict(default)
    for k, v in (given or {}).items():
        if k not in default:
            raise ValueError(f"{what}: unknown parameter {k}")
        out[k] = float(v)
    return out


def validate_v3(p: Mapping[str, float]) -> None:
    if not (0.05 <= p["q_scale"] <= 1.15):
        raise ValueError("q_scale must be in [0.05, 1.15]")
    if not (0.0 < p["low_free"] <= p["med_free"] <= p["high_free"] <= 1.0):
        raise ValueError("need 0 < low_free <= med_free <= high_free <= 1")
    if not (0.0 <= p["wait_long_free"] <= 1.0):
        raise ValueError("wait_long_free must be in [0, 1]")
    if not (0.0 <= p["switch_margin"] <= 0.5):
        raise ValueError("switch_margin must be in [0, 0.5]")
    if not (4.0 <= p["min_green"] <= p["max_green"] <= 120.0):
        raise ValueError("need 4 <= min_green <= max_green <= 120")


def validate_v2(p: Mapping[str, float]) -> None:
    if not (0.0 < p["switch_thr"] < 1.0):
        raise ValueError("switch_thr must be in (0, 1)")
    for k in ("one", "few", "many", "wait_only", "full_one", "full_few", "full_many"):
        if not (0.0 <= p[k] <= 1.0):
            raise ValueError(f"{k} must be in [0, 1]")
    if not (4.0 <= p["min_green"] <= p["max_green"] <= 120.0):
        raise ValueError("need 4 <= min_green <= max_green <= 120")


def build_pressure_tsk_p(p: Mapping[str, float]) -> TSK:
    """Original pressure TSK with tunable parameters; defaults reproduce build_pressure_tsk() exactly."""
    s = p["q_scale"]
    sets = {
        "queue": {"EMPTY": ramp_down(0.02 * s, 0.1 * s), "LOW": tri(0.02 * s, 0.2 * s, 0.45 * s),
                  "MED": tri(0.3 * s, 0.5 * s, 0.75 * s), "HIGH": ramp_up(0.55 * s, 0.85 * s)},
        "wait": {"SHORT": ramp_down(0.2, 0.5), "MED": tri(0.2, 0.5, 0.8), "LONG": ramp_up(0.5, 0.9)},
        "down": {"FREE": ramp_down(0.3, 0.6), "BUSY": tri(0.3, 0.6, 0.85), "FULL": ramp_up(0.6, 0.9)},
    }
    rules = [({"queue": "EMPTY"}, 0.0)]
    for q, free in (("LOW", p["low_free"]), ("MED", p["med_free"]), ("HIGH", p["high_free"])):
        busy, full = _ROW_RATIO[q]
        for d, val in zip(("FREE", "BUSY", "FULL"), (free, free * busy, free * full)):
            rules.append(({"queue": q, "down": d}, val))
    wl = p["wait_long_free"]
    for d, val in zip(("FREE", "BUSY", "FULL"), (wl, wl * _WAIT_RATIO[0], wl * _WAIT_RATIO[1])):
        rules.append(({"wait": "LONG", "down": d}, val))
    return TSK(sets, rules, default=0.0)


def build_switch_tsk(p: Mapping[str, float]) -> TSK:
    """V2: score in [0, 1] that the OTHER phase should get green. Inputs: dq = raw queue difference
    (vehicles, other - current), dw = wait difference (s), down = occupancy of the other phase's out-link."""
    sets = {
        "dq": {"LE0": ramp_down(0.0, 1.0), "ONE": tri(0.0, 1.0, 3.0), "FEW": tri(1.0, 3.0, 6.0), "MANY": ramp_up(3.0, 8.0)},
        "dw": {"LESS": ramp_down(-5.0, 5.0), "MORE": ramp_up(5.0, 25.0)},
        "down": {"FULL": ramp_up(0.6, 0.9)},
    }
    rules = [({"dq": "LE0", "dw": "LESS"}, 0.0), ({"dq": "LE0", "dw": "MORE"}, p["wait_only"]),
             ({"dq": "ONE"}, p["one"]), ({"dq": "FEW"}, p["few"]), ({"dq": "MANY"}, p["many"]),
             ({"dq": "ONE", "down": "FULL"}, p["full_one"]), ({"dq": "FEW", "down": "FULL"}, p["full_few"]),
             ({"dq": "MANY", "down": "FULL"}, p["full_many"])]
    return TSK(sets, rules, default=0.0)


class VariantController(FuzzyJunctionController):
    def __init__(self, cfg: JunctionConfig, variant: str, params: Optional[Mapping[str, float]] = None,
                 phase0: Optional[int] = 0) -> None:
        if variant not in VARIANTS:
            raise ValueError(f"unknown variant {variant}")
        self.variant = variant
        if variant == "v1_mp_ev":
            self.p = _merge({"min_green": cfg.min_green_s, "max_green": cfg.max_green_s}, params, variant)
        elif variant == "v2_fuzzy_dq":
            self.p = _merge(V2_DEFAULT, params, variant)
            validate_v2(self.p)
        else:
            self.p = _merge(V3_DEFAULT, params, variant)
            validate_v3(self.p)
        cfg = dataclasses.replace(cfg, min_green_s=self.p["min_green"], max_green_s=self.p["max_green"],
                                  **({"switch_margin": self.p["switch_margin"]} if variant == "v3_fuzzy_tuned" else {}))
        super().__init__(cfg, phase0=phase0)
        if variant == "v3_fuzzy_tuned":
            self._pressure_tsk = build_pressure_tsk_p(self.p)
        if variant == "v2_fuzzy_dq":
            self._switch_tsk = build_switch_tsk(self.p)
        self._dt, self._obs = 1.0, None

    def step(self, obs: JunctionObs, dt: float):
        self._dt, self._obs = dt, obs
        return super().step(obs, dt)

    # ---- raw per-phase queue sums (logged as "pressure" for v1/v2)
    def _raw(self, obs: JunctionObs) -> Tuple[Dict[int, float], Dict[int, float]]:
        q, w = {}, {}
        for p, apps in self.cfg.phases.items():
            present = [obs.approaches[a] for a in apps if a in obs.approaches]
            q[p] = float(sum(a.queue for a in present))
            w[p] = max((a.wait_s for a in present), default=0.0)
        return q, w

    def _pressures(self, obs: JunctionObs) -> Dict[int, float]:
        if self.variant == "v3_fuzzy_tuned":
            return super()._pressures(obs)
        return self._raw(obs)[0]

    def _fuzzy_target(self, pressure, mode: str):
        if self.variant == "v3_fuzzy_tuned":
            return super()._fuzzy_target(pressure, mode)
        cfg = self.cfg
        cur, t_in = self._current()
        others = [p for p in sorted(cfg.phases) if p != cur]
        if not others:
            return cur, "single phase"
        q, w = self._raw(self._obs)
        best = max(others, key=lambda p: (q[p], w[p], -p))
        if self._yellow_left <= 0.0 and t_in + self._dt >= cfg.max_green_s:
            return best, f"max green {cfg.max_green_s:.0f}s reached"
        if self.variant == "v1_mp_ev":
            if q[best] > q[cur]:
                return best, f"mp: queue {q[best]:.0f} > {q[cur]:.0f}"
            return cur, f"mp keep (queue {q[cur]:.0f})"
        down = max((self._downstream(a, self._obs.t) for a in cfg.phases[best]), default=0.0)
        score = self._switch_tsk.infer({"dq": q[best] - q[cur], "dw": w[best] - w[cur], "down": down})
        thr = self.p["switch_thr"] + ((cfg.degraded_switch_margin - cfg.switch_margin) if mode == DEGRADED else 0.0)
        if score > thr:
            return best, f"fuzzy-dq score {score:.2f} > {thr:.2f}"
        return cur, f"fuzzy-dq keep (score {score:.2f})"


def load_params(name: str) -> Optional[dict]:
    path = os.environ.get("P2_VARIANT_PARAMS", "")
    if not path:
        return None
    return json.load(open(path, encoding="utf-8")).get(name)


def make_variant_policy(name: str, cfg: JunctionConfig) -> VariantController:
    return VariantController(cfg, name, load_params(name), phase0=0)


def make_toy_policy(variant: str, params: Optional[Mapping[str, float]] = None, seed: int = 0, n: int = 3,
                    hops: int = 1, delay_s: float = 0.0, drop_p: float = 0.0):
    """Variant policy for toy_sim (abstract queue model). Imported lazily: toy_sim needs perception_noise."""
    from coordination import MessageBus, NetworkController
    from toy_sim import FuzzyPolicy, make_cfg, names

    pol = FuzzyPolicy(seed=seed, n=n, hops=hops, delay_s=delay_s, drop_p=drop_p)
    ctl = {nm: VariantController(make_cfg(j, n, hops), variant, params, phase0=0) for j, nm in enumerate(names(n))}
    pol.net = NetworkController(ctl, MessageBus(delay_s=delay_s, drop_p=drop_p, seed=seed))
    return pol
