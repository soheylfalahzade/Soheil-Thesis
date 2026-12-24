"""Offline tests for T3 (K-hop coordination, graph topologies). Needs toy_sim (-> perception_noise, numpy) and the reference CSVs."""
import csv, json, os, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import golden_t3_gen as G
from coordination import MessageBus, NetworkController
from junction_controller import FuzzyJunctionController
from junction_model import ApproachObs, EmergencyTrack, JunctionConfig, JunctionObs
from toy_sim import APPS, CAP, POLICIES, TRAVEL, Scenario, make_cfg, names, run_sim
from topology import corridor, grid, make_cfg_net

GOLD = json.load(open(os.path.join(HERE, "golden_t3.json")))
METRICS = ["ord_delay_s", "ord_queue_mean", "em_delay_corridor", "spillback_per_h", "throughput_vph", "false_preempt_s", "max_wait_s"]


def same(a, b):
    return a == b or (a != a and b != b) or abs(a - b) < 1e-9


def t_golden_decisions_and_messages_k1_k2():
    for key, h in GOLD.items():
        n, hops, seed, dl, dp = key.split("_")
        assert G.run(int(n), int(hops), int(seed), float(dl), float(dp)) == h, key


def t_graph_configs_equal_legacy_configs_k1_k2():
    fn = lambda j, n, hops: make_cfg_net(corridor(n), j, hops)
    for key, h in GOLD.items():
        n, hops, seed, dl, dp = key.split("_")
        assert G.run(int(n), int(hops), int(seed), float(dl), float(dp), cfg_fn=fn) == h, key


def _csv(name):
    return list(csv.DictReader(open(os.path.join(HERE, name), newline="")))


def t_reproduces_hops_ablation_csv():
    ref = _csv("hops_ablation.csv")
    for seed in (0, 1):
        sc = Scenario(n_junc=5, duration_s=900.0, lam=0.12, n_emergency=4, corridor_share=1.0)
        for r in (x for x in ref if int(x["seed"]) == seed):
            pol, d, p = r["policy"], float(r["delay_s"]), float(r["drop_p"])
            kw = {} if pol in ("Fixed-time", "Fixed+preempt", "Max-pressure", "Fuzzy (no comm)") else dict(delay_s=d, drop_p=p)
            m, _ = run_sim(POLICIES[pol](seed, n=5, **kw), sc, seed)
            for k in METRICS:
                assert same(m[k], float(r[k])), (seed, pol, d, p, k, m[k], r[k])


def t_reproduces_hop2_sweeps_csv():
    V = {"1-hop": lambda s, n: POLICIES["Fuzzy (full)"](s, n=n),
         "2hop state-only": lambda s, n: POLICIES["Fuzzy (2-hop)"](s, n=n, hop2_weight=1.0, hop2_notices=False),
         "2hop notices-only": lambda s, n: POLICIES["Fuzzy (2-hop)"](s, n=n, hop2_weight=0.0, hop2_notices=True),
         "2hop both": lambda s, n: POLICIES["Fuzzy (2-hop)"](s, n=n, hop2_weight=1.0, hop2_notices=True)}
    for r in _csv("hop2_demand_sweep.csv"):
        if int(r["seed"]) > 0 or float(r["lam"]) not in (0.12, 0.32):
            continue
        sc = Scenario(n_junc=5, duration_s=900.0, lam=float(r["lam"]), n_emergency=4, corridor_share=1.0)
        m, _ = run_sim(V[r["variant"]](0, 5), sc, 0)
        for k in ("ord_delay_s", "ord_queue_mean", "em_delay_corridor", "spillback_per_h", "max_wait_s", "throughput_vph"):
            assert same(m[k], float(r[k])), (r["lam"], r["variant"], k)
    sc = Scenario(n_junc=5, duration_s=900.0, lam=0.12, n_emergency=4, corridor_share=1.0)
    for r in _csv("hop2_weight_sweep.csv"):
        if int(r["seed"]) > 0:
            continue
        pol = POLICIES["Fuzzy (full)"](0, n=5) if r["policy"] == "1-hop" else POLICIES["Fuzzy (2-hop)"](0, n=5, hop2_weight=float(r["w"]))
        m, _ = run_sim(pol, sc, 0)
        for k in ("ord_delay_s", "ord_queue_mean", "em_delay_corridor", "false_preempt_s", "max_wait_s", "throughput_vph"):
            assert same(m[k], float(r[k])), (r["policy"], r["w"], k)


def t_validation():
    base = dict(name="J", phases={0: ("A0", "A2"), 1: ("A1", "A3")})
    for kw in (dict(hop_range=0), dict(hop_range=5), dict(hop_range=3, hop_weights=(1.0, 0.5)), dict(hop_range=2, hop_weights=(1.0, 1.5)),
               dict(hop_range=2, hop_weights=(-0.1, 0.5))):
        try:
            JunctionConfig(**base, **kw)
        except ValueError:
            continue
        raise AssertionError(("accepted", kw))
    for k in (1, 2, 3, 4):
        JunctionConfig(**base, hop_range=k)


def _drive(nw, nms, steps, q_hi=None, em_at=None, record=None):
    n = len(nms)
    for t in range(steps):
        raw = {}
        for j, nm in enumerate(nms):
            q = {a: 2 for a in APPS}
            if q_hi and j == q_hi[0]:
                q[q_hi[1]] = q_hi[2]
            tr = (EmergencyTrack("e1", "ambulance", "A1", 20.0, 0, 0.95, float(t)),) if (em_at is not None and j == em_at) else ()
            raw[nm] = JunctionObs(t=float(t), approaches={a: ApproachObs(a, queue=q[a], capacity=CAP) for a in APPS}, emergencies=tr)
        dec = nw.step(float(t), 1.0, raw)
        if record is not None:
            for d in dec.values():
                record.extend(d.outbox)


def _corr_net(n, k):
    return NetworkController({nm: FuzzyJunctionController(make_cfg(j, n, k), phase0=0) for j, nm in enumerate(names(n))}, MessageBus())


def t_state_reaches_exactly_k_upstream_k1_to_k4():
    n = 8
    for k in (1, 2, 3, 4):
        nw = _corr_net(n, k)
        rec = []
        _drive(nw, names(n), 40, q_hi=(n - 1, "A1", 20), record=rec)
        link = f"L{n - 1}{n}"
        for j, nm in enumerate(names(n)):
            hops_away = (n - 2) - j + 1 if j <= n - 2 else None          # junction n-2 (index) is the direct upstream
            has = link in nw.controllers[nm]._link_occ
            want = hops_away is not None and 1 <= hops_away <= k
            assert has == want, (k, nm, hops_away, has)
        assert all(m.hops <= k and m.ttl == k - m.hops for m in rec), k
        assert all(m.ttl == 0 for m in rec if m.hops == k)


def t_notices_reach_exactly_k_ahead_with_cumulative_eta():
    n = 8
    for k in (1, 2, 3, 4):
        nw = _corr_net(n, k)
        rec = []
        _drive(nw, names(n), 14, em_at=0, record=rec)
        got = {nm for nm, c in nw.controllers.items() if c._notices}
        assert got == {f"J{h + 1}" for h in range(1, k + 1)}, (k, got)
        em = {m.hops: m for m in rec if m.kind == "emergency"}
        for h in range(2, k + 1):
            assert abs((em[h].eta_s - em[1].eta_s) - (h - 1) * TRAVEL) < 1e-9, (k, h)


def t_default_and_custom_hop_weights():
    c = FuzzyJunctionController(make_cfg(0, 6, 3), phase0=0)
    assert c._hop_w == (1.0, 0.5, 0.25), c._hop_w
    cfg = make_cfg_net(corridor(6), 0, 4, hop_weights=(1.0, 0.8, 0.6, 0.4))
    assert FuzzyJunctionController(cfg, phase0=0)._hop_w == (1.0, 0.8, 0.6, 0.4)


def t_grid_chains():
    g = grid(3, 3)
    assert make_cfg_net(g, 0, 4).out_links == {"A0": ("L1_4", "L4_7"), "A1": ("L1_2", "L2_3")}      # NW corner: south and east only
    c5 = make_cfg_net(g, 4, 4)
    assert c5.out_links == {"A0": ("L5_8",), "A1": ("L5_6",), "A2": ("L5_2",), "A3": ("L5_4",)}   # centre: one hop in every direction
    assert make_cfg_net(g, 8, 4).out_links == {"A2": ("L9_6", "L6_3"), "A3": ("L9_8", "L8_7")}    # SE corner: north and west only


def t_grid_state_follows_rows_and_columns_only():
    g = grid(3, 3)
    nms = g.names
    nw = NetworkController({nms[j]: FuzzyJunctionController(make_cfg_net(g, j, 2), phase0=0) for j in range(9)}, MessageBus())
    # congest J3's eastbound approach A1 (its in-link is L2_3, fed by J2 and, two hops back, J1)
    _drive(nw, nms, 40, q_hi=(2, "A1", 20))
    has = {nm for nm, c in nw.controllers.items() if "L2_3" in c._link_occ}
    assert has == {"J2", "J1"}, has


def t_toy_sim_k3_k4_runs_and_is_deterministic():
    sc = Scenario(n_junc=6, duration_s=300.0, n_emergency=2, corridor_share=1.0)
    for name in ("Fuzzy (3-hop)", "Fuzzy (4-hop)"):
        a, _ = run_sim(POLICIES[name](3, n=6), sc, 3)
        b, _ = run_sim(POLICIES[name](3, n=6), sc, 3)
        assert a["throughput_vph"] > 0 and a["ord_delay_s"] == a["ord_delay_s"]
        for k in a:
            assert same(a[k], b[k]), (name, k)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("t_") and callable(f)]
    bad = 0
    for n, f in tests:
        try:
            f(); print("PASS", n)
        except Exception:
            bad += 1; print("FAIL", n); traceback.print_exc()
    print("%d tests, %d failed" % (len(tests), bad))
    sys.exit(1 if bad else 0)
