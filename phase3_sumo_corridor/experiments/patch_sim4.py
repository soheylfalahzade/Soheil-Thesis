"""Idempotent patch (after patch_sim3): adds fuzzy_gp, a pressure controller with a fuzzy switching margin.  Usage: patch_sim4.py PHASE3_DIR"""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "src/rcc/controllers.py"; t = p.read_text(encoding="utf-8")
if "fuzzy_gp" not in t:
    def sub(old, new):
        global t
        assert t.count(old) == 1, (old, t.count(old)); t = t.replace(old, new)
    sub('    "fuzzy_down",\n)', '    "fuzzy_down",\n    "fuzzy_gp",\n)')
    sub("    fz_span: float = 10.0\n", "    fz_span: float = 10.0\n    gp_down: float = 0.5\n    gp_hold: float = 4.0\n")
    sub('        if self.name in ("fuzzy_sugeno", "fuzzy_down"):\n', '''        if self.name == "fuzzy_gp":
            # Phase value: incoming queue, discounted when the exit fills, minus a share of the exit queue.
            if not any(p.is_covered_in for p in inp.phases):      # no camera here: queues are guesses, use the plain rule
                from dataclasses import replace
                return replace(self, name="fuzzy_sugeno").decide(inp, dt_s)
            if inp.elapsed_s < inp.min_green_s:
                return cur.phase_idx
            def q_in(p):
                return p.r_in * p.q_in_obs + (1.0 - p.r_in) * p.q_in_prior
            def value(p):
                q_dn = p.r_out * p.q_out_obs + (1.0 - p.r_out) * p.q_out_prior
                return q_in(p) * (1.0 - _spillback_risk(q_dn, p.cap_out)) - self.gp_down * q_dn
            others = [p for p in inp.phases if p.phase_idx != cur.phase_idx]
            if not others:
                return cur.phase_idx
            best = max(others, key=lambda p: (value(p), q_in(p), -p.phase_idx))
            def high(q):
                return max(0.0, min(1.0, (q - self.fz_lo) / self.fz_span))
            hs, hc = high(q_in(cur)), high(q_in(best))
            # Sugeno rules give the advantage a rival phase needs before the green is taken away.
            margin = (1 - hs) * (1 - hc) * 1.0 + (1 - hs) * hc * 0.0 + hs * (1 - hc) * self.gp_hold + hs * hc * 0.5 * self.gp_hold
            margin *= max(0.0, 1.0 - inp.elapsed_s / max(1.0, inp.max_green_s))
            empty = q_in(cur) < 1.0 and q_in(best) >= 0.5            # gap-out: nobody left to serve
            if empty or value(best) - value(cur) > margin or inp.elapsed_s >= inp.max_green_s:
                return best.phase_idx
            return cur.phase_idx
        if self.name in ("fuzzy_sugeno", "fuzzy_down"):
''')
    p.write_text(t, encoding="utf-8")
