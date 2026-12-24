"""Abstract queue model on an arbitrary through-movement network (corridor or grid) - NOT CARLA.
NetworkSim generalises toy_sim.CorridorSim: on corridor(n) it reproduces CorridorSim bit for bit (tested); on grid(r, c) every
approach with an upstream junction is fed by that junction, the others receive external Poisson arrivals.
Emergencies on a grid enter at a random external entry and drive straight through; 'present' (for the false-preempt metric) are the
junctions they occupy plus the next K along their line. Everything made with it must carry the 'abstract queue model' label."""
from __future__ import annotations

import dataclasses
from typing import Dict, Optional

import numpy as np

from coordination import MessageBus, NetworkController
from junction_controller import FuzzyJunctionController
from junction_model import Decision
from toy_sim import (APP_PHASE, APPS, CAP, EM_ETA0, PHASES, TRAVEL, CorridorSim, Em, FixedPreemptPolicy, FixedTimePolicy,
                     Scenario, _Machine)
from topology import Net, make_cfg_net


class NetMaxPressure(_Machine):
    """Max-pressure on a network: phase pressure = sum over its approaches of (own queue - queue of the approach it feeds)."""

    def __init__(self, net: Net, min_green: float = 10.0, max_green: float = 60.0, yellow: float = 3.0) -> None:
        super().__init__(yellow, net.n)
        self.min_green, self.max_green, self.net = min_green, max_green, net
        nm = net.names
        self.DOWN = {(nm[j], a): (nm[net.nxt[(j, a)]], a) for j in range(net.n) for a in APPS if net.nxt[(j, a)] is not None}

    def step(self, t, dt, obs):
        out = {}
        for n in self.names:
            s, pr = self.state[n], {}
            for p, apps in PHASES.items():
                v = 0.0
                for a in apps:
                    v += obs[n].approaches[a].queue
                    d = self.DOWN.get((n, a))
                    if d:
                        v -= obs[d[0]].approaches[d[1]].queue
                pr[p] = v
            want = None
            if s["yel"] <= 0.0:
                cur, oth = s["phase"], 1 - s["phase"]
                if s["t"] + dt >= self.max_green or (s["t"] + dt >= self.min_green and pr[oth] > pr[cur]):
                    want = oth
            ph, yel = self._advance(n, dt, want)
            out[n] = Decision(t, ph, yel, "maxpressure", "", pr, (), ())
        return out


class NetFuzzyPolicy:
    """Fuzzy controllers on a network. K = 0: no communication; K >= 1: neighbours up to K junctions away (hop_range K)."""

    def __init__(self, net: Net, K: int = 1, seed: int = 0, delay_s: float = 0.0, drop_p: float = 0.0, hop2_weight: float = 0.5,
                 hop2_notices: bool = True, hop_weights=(), priority: bool = True) -> None:
        self.priority, self.K = priority, K
        self.hops = max(K, 1)
        ctl = {nm: FuzzyJunctionController(make_cfg_net(net, j, max(K, 1), hop2_weight, hop2_notices, hop_weights), phase0=0)
               for j, nm in enumerate(net.names)}
        self.net = NetworkController(ctl, MessageBus(delay_s=delay_s, drop_p=drop_p if K >= 1 else 1.0, seed=seed))

    def step(self, t, dt, obs):
        if not self.priority:
            obs = {n: dataclasses.replace(o, emergencies=()) for n, o in obs.items()}
        return self.net.step(t, dt, obs)


def net_policy(name: str, net: Net, seed: int = 0, **kw):
    if name == "Fixed-time":
        return FixedTimePolicy(n=net.n)
    if name == "Fixed+preempt":
        return FixedPreemptPolicy(n=net.n)
    if name == "Max-pressure":
        return NetMaxPressure(net)
    if name.startswith("Fuzzy K="):
        return NetFuzzyPolicy(net, int(name.split("=")[1]), seed=seed, **kw)
    raise KeyError(name)


class NetworkSim(CorridorSim):
    def __init__(self, net: Net, policy, sc: Scenario, seed: int, log: bool = False) -> None:
        assert sc.n_junc == net.n, "Scenario.n_junc must equal the number of junctions"
        self.net = net
        super().__init__(policy, sc, seed, log)

    def _make_ems(self, rng):
        if self.net.kind == "corridor":
            return super()._make_ems(rng)
        sc, n = self.sc, self.sc.n_emergency
        if n == 0:
            return []
        T = sc.duration_s
        times = list(70.0 + np.arange(n) * (T - 260.0) / n + rng.uniform(0.0, 40.0, n))
        entries = [(j, a) for j in range(self.net.n) for a in APPS if self.net.prv[(j, a)] is None]
        ems = []
        for i, t0 in enumerate(times):
            j, a = entries[int(rng.integers(len(entries)))]
            ems.append(Em(f"em{i}", str(rng.choice(sc.emerg_cls)), j, a, float(t0), True))
        return ems

    def run(self):
        dt, T = 1.0, int(self.sc.duration_s)
        for k in range(T):
            t = k * dt
            self._arrivals(t, dt)
            self._update_ems(t, dt)
            active = [e for e in self.ems if e.state in ("approach", "queued")]
            present = {e.j for e in active}
            for e in active:
                if e.corridor:
                    cur = e.j
                    for _ in range(self.hops):
                        cur = self.net.nxt[(cur, e.a)]
                        if cur is None:
                            break
                        present.add(cur)
            self._pr1 = {e.j for e in active} | {self.net.nxt[(e.j, e.a)] for e in active if e.corridor and self.net.nxt[(e.j, e.a)] is not None}
            obs = self._observe(t, dt)
            dec = self.policy.step(t, dt, obs)
            self._apply(t, dt, dec)
            self._metrics_step(dec, present)
            if self.log_on:
                self._snapshot(t, dec)
        return self._summary()

    def _arrivals(self, t, dt):
        for j in range(self.n):
            for a in APPS:
                if self.net.prv[(j, a)] is not None:
                    continue
                n = int(self.rng_arr.poisson(self.sc.lam * dt))
                self.queue[j][a] += n
                self.arrived += n
        due = [x for x in self.arrivals if x[0] <= t]
        if due:
            self.arrivals = [x for x in self.arrivals if x[0] > t]
            for _, j, a in due:
                self.queue[j][a] += 1

    def _apply(self, t, dt, dec):
        from toy_sim import HEADWAY
        for j, name in enumerate(self.names):
            d, served = dec[name], set()
            if not d.yellow:
                for a in PHASES[d.phase]:
                    self.credit[j][a] += dt / HEADWAY
                    while self.credit[j][a] >= 1.0:
                        if self.queue[j][a] <= 0:
                            self.credit[j][a] = 1.0
                            break
                        nx = self.net.nxt[(j, a)]
                        if nx is not None and self.queue[nx][a] >= CAP:
                            self.spill += 1
                            self.credit[j][a] = 1.0
                            break
                        self.credit[j][a] -= 1.0
                        self._discharge(j, a, t)
                        served.add(a)
            for a in APPS:
                if d.yellow or a not in PHASES[d.phase]:
                    self.credit[j][a] = 0.0
                if self.queue[j][a] <= 0 or a in served:
                    self.wait[j][a] = 0.0
                else:
                    self.wait[j][a] += dt

    def _discharge(self, j, a, t):
        ems = [e for e in self.ems if e.state == "queued" and e.j == j and e.a == a]
        front = next((e for e in ems if e.ahead == 0), None)
        self.queue[j][a] -= 1
        for e in ems:
            if e is not front:
                e.ahead = max(e.ahead - 1, 0)
        nx = self.net.nxt[(j, a)]
        if front is not None:
            front.delays.append(t - front.t_q)
            if front.corridor and nx is not None:
                front.j, front.state, front.eta = nx, "approach", TRAVEL
            else:
                front.state = "done"
            return
        self.ord_passages += 1
        if nx is not None:
            self.arrivals.append((t + TRAVEL, nx, a))
        else:
            self.exits += 1

    def _metrics_step(self, dec, present):
        super()._metrics_step(dec, present)
        for j, n in enumerate(self.names):
            if dec[n].reason.startswith("emergency["):
                self.emode = getattr(self, "emode", 0) + 1
                if j not in self._pr1:
                    self.fp_h1 = getattr(self, "fp_h1", 0) + 1

    def _summary(self):
        out = super()._summary()
        out["emerg_mode_s"] = float(getattr(self, "emode", 0))
        out["false_preempt_h1_s"] = float(getattr(self, "fp_h1", 0))
        out["ord_queue_per_approach"] = out["ord_queue_mean"] * 12.0 / (4.0 * self.n)
        return out


def run_net(net: Net, policy, sc: Scenario, seed: int, log: bool = False):
    sim = NetworkSim(net, policy, sc, seed, log)
    return sim.run(), sim
