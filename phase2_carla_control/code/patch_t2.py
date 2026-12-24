"""T2 patch: configurable emergency tie-break and fairness, per-class urgency factor. Additive: with the default config
(tie_rule="legacy", class_weight empty) the decisions are bit-identical to before (checked against golden hashes).
  tie_rule="legacy": current behaviour (tie: current phase, track age, phase index)
  tie_rule="fair"  : plans within fair_eps of the best are tied; tie: earliest arrival (track age), rotation, current phase, index
  tie_rule="credit": urgency weight of a phase is multiplied by 1 + credit_gain * owed/(owed + credit_ref_s), where `owed` is the
                     recently accumulated time (decaying, half-life credit_halflife_s) its emergency vehicles waited at the stop line
                     while another phase was green; tie-break as legacy.
Usage: python patch_t2.py <dir containing junction_model.py and junction_controller.py>"""
import ast, os, shutil, sys

D = sys.argv[1]
mp, cp = os.path.join(D, "junction_model.py"), os.path.join(D, "junction_controller.py")


def sub(src, old, new, what):
    assert src.count(old) == 1, "anchor mismatch: " + what
    return src.replace(old, new)


m = open(mp, encoding="utf-8").read()
c = open(cp, encoding="utf-8").read()
if "tie_rule" in m or "_fair_pick" in c:
    sys.exit("already patched")

m = sub(m, '    hop2_notices: bool = True      # send emergency advance notices two junctions ahead (needs hop_range 2)\n',
        '    hop2_notices: bool = True      # send emergency advance notices two junctions ahead (needs hop_range 2)\n'
        '    tie_rule: str = "legacy"       # emergency fairness: "legacy" | "fair" | "credit" (see patch_t2.py)\n'
        '    fair_eps: float = 0.0          # "fair": plans within this many weighted-delay seconds of the best count as tied\n'
        '    age_eps_s: float = 1.0         # "fair": track ages within this many seconds count as equal arrival time\n'
        '    class_weight: Dict[str, float] = field(default_factory=dict)   # urgency factor per emergency class; empty = all equal (1.0)\n'
        '    credit_gain: float = 0.0       # "credit": maximum extra weight factor of a phase whose emergency vehicles waited recently\n'
        '    credit_ref_s: float = 10.0     # "credit": accumulated wait (s) at which the extra factor is half of credit_gain\n'
        '    credit_halflife_s: float = 120.0   # "credit": decay half-life of the accumulated wait\n',
        "model fields")
m = sub(m, '        if not self.phases:\n            raise ValueError("no phases")\n',
        '        if not self.phases:\n            raise ValueError("no phases")\n'
        '        if self.tie_rule not in ("legacy", "fair", "credit"):\n            raise ValueError("tie_rule must be legacy, fair or credit")\n'
        '        if self.fair_eps < 0.0 or self.age_eps_s < 0.0 or self.credit_gain < 0.0 or self.credit_ref_s <= 0.0 or self.credit_halflife_s <= 0.0:\n'
        '            raise ValueError("fair_eps, age_eps_s, credit_gain must be >= 0 and credit_ref_s, credit_halflife_s > 0")\n'
        '        for k, w in self.class_weight.items():\n'
        '            if k not in EMERGENCY_CLASSES or not (0.0 < w <= 2.0):\n'
        '                raise ValueError("class_weight needs an emergency class and a factor in (0, 2]")\n',
        "model validate")

c = sub(c, '        self._hold_until = -1.0\n        self._link_occ',
        '        self._hold_until = -1.0\n'
        '        self._served: Dict[int, int] = {}      # phase -> times served FIRST at the start of an emergency episode ("fair")\n'
        '        self._owed: Dict[int, float] = {}      # phase -> decaying wait of its emergency vehicles at the stop line ("credit")\n'
        '        self._link_occ', "init")
c = sub(c, '                                         "queue": float(min(tr.queue_ahead, 15))})\n',
        '                                         "queue": float(min(tr.queue_ahead, 15))})\n'
        '            u = u * self.cfg.class_weight.get(tr.cls, 1.0)\n', "class weight")
c = sub(c, '                                 weight=min(1.5, top + 0.25 * (sum(us) - top)),\n',
        '                                 weight=min(1.5, top + 0.25 * (sum(us) - top)) * self._credit_factor(p),\n', "credit factor")
c = sub(c, '            demands = self._apply_cap(demands)\n',
        '            demands = self._apply_cap(demands)\n            if cfg.tie_rule == "credit":\n                self._update_credit(demands, dt)\n', "credit update")
c = sub(c, '    def _emergency_target(self, demands: Dict[int, _Demand], now: float) -> Tuple[int, Tuple[int, ...], str]:\n'
           '        cfg = self.cfg\n        cur, t_in = self._current()\n        best = self._plan_costs(demands, cur, t_in)\n'
           '        bestc = min(c for c, _ in best.values())\n        cands = [p for p, (c, _) in best.items() if c <= bestc + cfg.tie_eps]\n',
        '    def _credit_factor(self, p: int) -> float:\n'
        '        cfg = self.cfg\n        if cfg.tie_rule != "credit" or cfg.credit_gain <= 0.0:\n            return 1.0\n'
        '        o = self._owed.get(p, 0.0)\n        return 1.0 + cfg.credit_gain * o / (o + cfg.credit_ref_s)\n\n'
        '    def _update_credit(self, demands: Dict[int, _Demand], dt: float) -> None:\n'
        '        k = 0.5 ** (dt / self.cfg.credit_halflife_s)\n'
        '        for p in list(self._owed):\n            self._owed[p] *= k\n'
        '        for p, d in demands.items():\n'
        '            if d.eta_s <= 0.0 and not (p == self.phase and self._yellow_left <= 0.0):\n'
        '                self._owed[p] = self._owed.get(p, 0.0) + dt\n\n'
        '    def _fair_pick(self, cands, demands, cur: int) -> int:\n'
        '        """Tie-break among tied plans: earliest arrival (largest track age, ages within age_eps_s equal),\n'
        '        then rotation (phase served first least often), then current phase, then lowest index."""\n'
        '        amax = max(demands[p].age_s for p in cands)\n'
        '        older = [p for p in cands if demands[p].age_s >= amax - self.cfg.age_eps_s]\n'
        '        return min(older, key=lambda p: (self._served.get(p, 0), p != cur, p))\n\n'
        '    def _emergency_target(self, demands: Dict[int, _Demand], now: float) -> Tuple[int, Tuple[int, ...], str]:\n'
        '        cfg = self.cfg\n        cur, t_in = self._current()\n        new_episode = self._hold is None\n        best = self._plan_costs(demands, cur, t_in)\n'
        '        bestc = min(c for c, _ in best.values())\n'
        '        eps = max(cfg.tie_eps, cfg.fair_eps) if cfg.tie_rule == "fair" else cfg.tie_eps\n'
        '        cands = [p for p, (c, _) in best.items() if c <= bestc + eps]\n', "emergency head")
c = sub(c, '        else:\n            first = max(cands, key=lambda p: (p == cur, demands[p].age_s, -p))\n            how = "tie-break"\n        cost, perm = best[first]\n',
        '        elif cfg.tie_rule == "fair":\n            first, how = self._fair_pick(cands, demands, cur), "tie-break[fair]"\n'
        '        else:\n            first = max(cands, key=lambda p: (p == cur, demands[p].age_s, -p))\n            how = "tie-break"\n'
        '        cost, perm = best[first]\n        if new_episode:\n            self._served[first] = self._served.get(first, 0) + 1\n', "tie-break")
ast.parse(m); ast.parse(c)
for f in (mp, cp):
    shutil.copy(f, f + ".bak_pre_t2")
open(mp, "w", encoding="utf-8", newline="\n").write(m)
open(cp, "w", encoding="utf-8", newline="\n").write(c)
print("T2 patch applied to", D)
