"""T2: two same-priority emergency vehicles in opposite phases - ABSTRACT kinematic single-junction model (NOT CARLA).
Vehicles approach a stop line, cross when their phase is green and the queue ahead has cleared (headway_s per vehicle).
No ordinary traffic; the controller is the real FuzzyJunctionController. Delay = crossing time - free-flow arrival time."""
import dataclasses, itertools, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from junction_controller import FuzzyJunctionController
from junction_model import ApproachObs, EmergencyTrack, JunctionConfig, JunctionObs

APPS = ("A0", "A1", "A2", "A3")
PH = {0: ("A0", "A2"), 1: ("A1", "A3")}


def make_cfg(**kw):
    return JunctionConfig(name="J", phases=dict(PH), **kw)


def simulate(cfg, vehicles, t_end=400.0, idle_s=20.0, phase0=0, dt=1.0, bg=None):
    """vehicles: dicts id, cls, approach, seen (first detection time), arrive (free-flow stop-line time), queue.
    Returns (per-vehicle delay dict, number of yellow starts, first served phase per vehicle order)."""
    bg = bg or {}
    ctl = FuzzyJunctionController(cfg, phase0=phase0)
    for i in range(int(idle_s)):
        ctl.step(JunctionObs(t=float(i), approaches={a: ApproachObs(a, bg.get(a, 0), 0.0) for a in APPS}), dt)
    t0 = idle_s
    cross, switches, prev_y, order = {}, 0, False, []
    n = int(t_end / dt)
    for k in range(n):
        t = t0 + k * dt
        rel = t - t0
        tracks = []
        for v in vehicles:
            if v["id"] in cross or rel < v["seen"]:
                continue
            tracks.append(EmergencyTrack(v["id"], v["cls"], v["approach"], max(v["arrive"] - rel, 0.0), v["queue"], 0.95, rel - v["seen"] + 1.0))
        d = ctl.step(JunctionObs(t=t, approaches={a: ApproachObs(a, bg.get(a, 0), 0.0) for a in APPS}, emergencies=tuple(tracks)), dt)
        if d.yellow and not prev_y:
            switches += 1
        prev_y = d.yellow
        for v in vehicles:
            if v["id"] in cross or rel < v["arrive"] - 1e-9:
                continue
            ph = next(p for p, apps in PH.items() if v["approach"] in apps)
            if d.phase == ph and not d.yellow and (ctl.t_in_phase >= v["queue"] * cfg.headway_s - 1e-9):
                cross[v["id"]] = rel
                order.append(ph)
        if len(cross) == len(vehicles):
            break
    delay = {v["id"]: max(0.0, cross.get(v["id"], t_end) - v["arrive"]) for v in vehicles}
    return delay, switches, order


def V(i, approach, seen, arrive, queue=0, cls="ambulance"):
    return dict(id=i, cls=cls, approach=approach, seen=seen, arrive=arrive, queue=queue)


RULES = {"legacy": {}, "fair eps=0": dict(tie_rule="fair"), "fair eps=3": dict(tie_rule="fair", fair_eps=3.0), "fair eps=6": dict(tie_rule="fair", fair_eps=6.0)}


def episodes(n, gap_s, arrive=8.0, queue=(0, 0), seen=(0.0, 0.0)):
    out = []
    for e in range(n):
        b = e * gap_s
        out += [V("a%d" % e, "A0", b + seen[0], b + arrive, queue[0]), V("b%d" % e, "A1", b + seen[1], b + arrive, queue[1])]
    return out


SCEN = {
    "S1 equal ETA 8 s, queues 0/0": lambda: episodes(1, 0, 8.0),
    "S2 near ETA 8 s / 10 s": lambda: [V("a0", "A0", 0, 8), V("b0", "A1", 0, 10)],
    "S3 equal ETA, queues 0/4": lambda: episodes(1, 0, 8.0, queue=(0, 4)),
    "S4 far ETA 40 s (cost tie)": lambda: episodes(1, 0, 40.0),
    "S5 B seen 5 s earlier, ETA 40 s": lambda: [V("a0", "A0", 5, 40), V("b0", "A1", 0, 40)],
}


def metrics(delay, cfg_weight=1.0):
    a = sum(v for k, v in delay.items() if k.startswith("a"))
    b = sum(v for k, v in delay.items() if k.startswith("b"))
    return dict(delay_A=a, delay_B=b, weighted_sum=(a + b) * cfg_weight, fairness_gap=abs(a - b), total=a + b)


def main():
    print("ABSTRACT kinematic model (not CARLA). delay = crossing time - free-flow arrival (s). A = approach A0 (phase 0, current), B = A1 (phase 1)")
    print("%-34s %-11s %7s %7s %8s %5s %s" % ("scenario", "rule", "delayA", "delayB", "gap", "sw", "served-first phase"))
    for sn, mk in SCEN.items():
        for rn, kw in RULES.items():
            dl, sw, order = simulate(make_cfg(**kw), mk())
            m = metrics(dl)
            print("%-34s %-11s %7.1f %7.1f %8.1f %5d %s" % (sn, rn, m["delay_A"], m["delay_B"], m["fairness_gap"], sw, order[:1]))
    print("\nS6 repeated events: 8 episodes, 25 s apart, equal ETA 8 s, queues 0/0; cumulative delay per approach and gap")
    print("%-11s %9s %9s %9s %5s %s" % ("rule", "sumA", "sumB", "gap", "sw", "first-served per episode"))
    for rn, kw in RULES.items():
        cfg = make_cfg(**kw)
        vs = episodes(8, 25.0, 8.0)
        dl, sw, order = simulate(cfg, vs, t_end=300.0)
        m = metrics(dl)
        firsts = [order[i] for i in range(0, len(order), 2)] if len(order) >= 2 else order
        print("%-11s %9.1f %9.1f %9.1f %5d %s" % (rn, m["delay_A"], m["delay_B"], m["fairness_gap"], sw, firsts))
    print("\nS7 repeated events with ordinary traffic that favours phase 0 (queues A0=A2=10, A1=A3=1): 8 episodes, 25 s apart, equal ETA 8 s")
    print("%-11s %9s %9s %9s %9s %5s %s" % ("rule", "sumA", "sumB", "gap", "total", "sw", "first-served per episode"))
    for rn, kw in RULES.items():
        cfg = make_cfg(**kw)
        dl, sw, order = simulate(cfg, episodes(8, 25.0, 8.0), t_end=300.0, bg={"A0": 10, "A2": 10, "A1": 1, "A3": 1})
        m = metrics(dl)
        firsts = [order[i] for i in range(0, len(order), 2)] if len(order) >= 2 else order
        print("%-11s %9.1f %9.1f %9.1f %9.1f %5d %s" % (rn, m["delay_A"], m["delay_B"], m["fairness_gap"], m["total"], sw, firsts))


if __name__ == "__main__":
    main()
