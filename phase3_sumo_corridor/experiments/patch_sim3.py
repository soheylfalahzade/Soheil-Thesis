"""Idempotent patch: tunable parameters, a downstream-aware fuzzy controller, hybrid loop/camera deployment, stops and CO2.
Usage: patch_sim3.py PHASE3_DIR.  With default values existing controllers behave as before."""
import sys
from pathlib import Path
root = Path(sys.argv[1]) / "src/rcc"
def patch(name, marker, edits):
    p = root / name; t = p.read_text(encoding="utf-8")
    if marker in t:
        return
    for old, new in edits:
        assert t.count(old) == 1, (name, old, t.count(old)); t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")
patch("controllers.py", "fuzzy_down", [
    ('    "fuzzy_sugeno",\n)', '    "fuzzy_sugeno",\n    "fuzzy_down",\n)'),
    ("def _sugeno_green(q_serve: float, q_comp: float, g_min: float, g_max: float) -> float:\n",
     "def _sugeno_green(q_serve: float, q_comp: float, g_min: float, g_max: float, lo: float = 2.0, span: float = 10.0) -> float:\n"),
    ("(q - 2.0) / 10.0", "(q - lo) / span"),
    ("    switch_margin: float = 1.0\n", "    switch_margin: float = 1.0\n    fz_lo: float = 2.0\n    fz_span: float = 10.0\n"),
    ('        if self.name == "fuzzy_sugeno":\n', """        if self.name in ("fuzzy_sugeno", "fuzzy_down"):
            def load(p):
                q = p.r_in * p.q_in_obs + (1.0 - p.r_in) * p.q_in_prior
                if self.name == "fuzzy_down":     # discount a queue whose exit road is filling up
                    q_dn = p.r_out * p.q_out_obs + (1.0 - p.r_out) * p.q_out_prior
                    q *= 1.0 - _spillback_risk(q_dn, p.cap_out)
                return q
"""),
    ("            q_s = cur.r_in * cur.q_in_obs + (1.0 - cur.r_in) * cur.q_in_prior\n            comps = [p.r_in * p.q_in_obs + (1.0 - p.r_in) * p.q_in_prior for p in inp.phases if p.phase_idx != cur.phase_idx]\n",
     "            q_s = load(cur)\n            comps = [load(p) for p in inp.phases if p.phase_idx != cur.phase_idx]\n"),
    ("_sugeno_green(q_s, q_c, inp.min_green_s, inp.max_green_s)", "_sugeno_green(q_s, q_c, inp.min_green_s, inp.max_green_s, self.fz_lo, self.fz_span)"),
    ("best = max(inp.phases, key=lambda p: (p.r_in * p.q_in_obs + (1.0 - p.r_in) * p.q_in_prior, p.phase_idx))",
     "best = max(inp.phases, key=lambda p: (load(p), p.phase_idx))"),
])
patch("sim.py", "ctrl_params", [
    ("    obs_delay_s: int = 0\n", "    ctrl_params: dict | None = None\n    hybrid: bool = False\n    obs_delay_s: int = 0\n"),
    ("        ctrl: BaseController = make_controller(spec.controller, spec.min_green_s, spec.max_green_s)\n",
     "        ctrl: BaseController = make_controller(spec.controller, spec.min_green_s, spec.max_green_s)\n"
     "        for key, val in (spec.ctrl_params or {}).items():\n            if key != \"act_max_gap\":\n                assert hasattr(ctrl, key), key\n                setattr(ctrl, key, val)\n"),
    ('            if spec.controller == "actuated":\n                act_phases', '            if spec.controller == "actuated" or (spec.hybrid and tl not in cams):\n                act_phases'),
    ('traci.trafficlight.Logic("act", tc.TRAFFICLIGHT_TYPE_ACTUATED, 0, act_phases),',
     'traci.trafficlight.Logic("act", tc.TRAFFICLIGHT_TYPE_ACTUATED, 0, act_phases,\n                                            {"max-gap": str((spec.ctrl_params or {}).get("act_max_gap", 3.0))}),'),
    ('                if spec.controller == "actuated":\n                    if override_g', '                if spec.controller == "actuated" or (spec.hybrid and tl not in cams):\n                    if override_g'),
    ('            "--tripinfo-output.write-unfinished", "true",\n', '            "--tripinfo-output.write-unfinished", "true",\n            "--device.emissions.probability", "1",\n'),
    ("                delays.append(delay)\n", "                delays.append(delay)\n                stops.append(float(ti.attrib.get(\"waitingCount\", 0.0)))\n"
     "                em = ti.find(\"emissions\")\n                co2.append(float(em.attrib.get(\"CO2_abs\", 0.0)) / 1e6 if em is not None else 0.0)\n"),
    ("        delays: list[float] = []\n", "        delays: list[float] = []\n        stops: list[float] = []\n        co2: list[float] = []\n"),
    ('            "teleports": teleports,\n', '            "teleports": teleports,\n            "stops": float(np.mean(stops)) if stops else 0.0,\n            "co2_kg": float(np.mean(co2)) if co2 else 0.0,\n'),
])
