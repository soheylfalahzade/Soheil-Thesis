"""Idempotent patch of rcc/sim.py: stress-test hooks. With default values the simulation is unchanged."""
import sys
from pathlib import Path
p = Path(sys.argv[1]); t = p.read_text(encoding="utf-8")
if "StressHooks" in t:
    sys.exit(0)
def sub(old, new):
    global t
    assert t.count(old) == 1, (old, t.count(old)); t = t.replace(old, new)
sub("    drain_max_s: float = 0.0\n", """    drain_max_s: float = 0.0
    obs_delay_s: int = 0
    ema_alpha: float = 1.0
    fog_sigma: float = 0.0
    fog_len_m: float = 300.0
    fdi_frac: float = 0.0
    fdi_check: bool = False
    fake_ev_rate: float = 0.0
    conf_thr: float = 0.80
    n_confirm: int = 2
    spill_block_occ: float | None = None
""")
sub("        step = 0\n        teleports = 0\n", """        preempt_pol.conf_thr, preempt_pol.n_confirm = spec.conf_thr, spec.n_confirm
        if spec.spill_block_occ is not None:
            preempt_pol.spill_block_occ = spec.spill_block_occ
        hooks = StressHooks(spec, g, cams)
        step = 0
        teleports = 0
""")
sub("                    rd = cam_per.observe(cam_id, lid, qt, t_s)\n",
    "                    rd = cam_per.observe(cam_id, lid, qt, t_s)\n                    rd = __import__(\"dataclasses\").replace(rd, count_obs=hooks.lane(cam_id, lid, rd.count_obs, t_s, spd_frac=hooks.speed_frac(conn, eid, e)))\n")
sub("                preempt_on, _ = preempt_pol.should_preempt(", """                spoof = hooks.spoof(tl, t_s)
                if spoof and not raw_al:
                    raw_al, ev_conf = True, 0.95
                preempt_on, _ = preempt_pol.should_preempt(""")
sub("                    override_g = _ev_target_phase(ev_road or last_ev_road, meta, phase_io[tl], lane_edge)\n", """                    road = ev_road or last_ev_road
                    if spoof and not ev_present:
                        road = lane_edge.get(phase_io[tl][meta.green_phases[hooks.spoof_phase(tl) % len(meta.green_phases)]][0][0], "")
                    override_g = _ev_target_phase(road, meta, phase_io[tl], lane_edge)
""")
t += '''

class StressHooks:
    """Sensor delay, smoothing, spatially correlated fog, injected phantom vehicles and false emergency alarms."""

    def __init__(self, spec, g, cams):
        import random
        self.s, self.rng = spec, random.Random(spec.seed * 7919 + 17)
        self.nodes = sorted(cams)
        self.hist, self.ema, self.spoofs = {}, {}, {}
        self.attacked = set(self.rng.sample(self.nodes, int(round(spec.fdi_frac * len(self.nodes))))) if spec.fdi_frac else set()
        self.field, self.field_t = {}, None
        if spec.fog_sigma > 0:
            xy = np.array([g.nodes[n] for n in self.nodes], dtype=float)
            d = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))
            self.chol = np.linalg.cholesky(np.exp(-d / max(1e-3, spec.fog_len_m)) + 1e-6 * np.eye(len(self.nodes)))
            self.gen = np.random.default_rng(spec.seed + 991)
            self.z = self.chol @ self.gen.standard_normal(len(self.nodes))

    def speed_frac(self, conn, eid, e):
        return conn.edge.getLastStepMeanSpeed(eid) / max(0.1, e.speed_mps) if self.s.fdi_check else 0.0

    def _fog(self, cam, t_s):
        if self.field_t != t_s:
            a = math.exp(-1.0 / 60.0)
            self.z = a * self.z + math.sqrt(1 - a * a) * (self.chol @ self.gen.standard_normal(len(self.nodes)))
            self.field = dict(zip(self.nodes, self.z))
            self.field_t = t_s
        return math.exp(-self.s.fog_sigma * max(0.0, self.field.get(cam, 0.0)))

    def lane(self, cam, lane, count, t_s, spd_frac):
        if self.s.fog_sigma > 0:
            count *= self._fog(cam, t_s)
        if cam in self.attacked and t_s >= self.s.degrade_start_s and t_s <= self.s.degrade_end_s:
            count += 8.0
        if self.s.fdi_check and spd_frac > 0.7:
            count = min(count, 3.0)
        if self.s.obs_delay_s:
            h = self.hist.setdefault(lane, [])
            h.append(count)
            del h[: -(self.s.obs_delay_s + 1)]
            count = h[max(0, len(h) - 1 - self.rng.randint(0, self.s.obs_delay_s))]
        if self.s.ema_alpha < 1.0:
            count = self.s.ema_alpha * count + (1 - self.s.ema_alpha) * self.ema.get(lane, count)
            self.ema[lane] = count
        return count

    def spoof(self, tl, t_s):
        if not self.s.fake_ev_rate:
            return False
        end, _ = self.spoofs.get(tl, (0.0, 0))
        if t_s >= end and self.rng.random() < self.s.fake_ev_rate:
            end = t_s + self.rng.randint(1, 15)
            self.spoofs[tl] = (end, self.rng.randrange(8))
        return t_s < end

    def spoof_phase(self, tl):
        return self.spoofs.get(tl, (0.0, 0))[1]
'''
p.write_text(t, encoding="utf-8")
