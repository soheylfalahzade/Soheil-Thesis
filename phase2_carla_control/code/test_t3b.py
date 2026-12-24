"""Offline tests for NetworkSim (T3 part 2)."""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from network_sim import NetworkSim, net_policy, run_net
from toy_sim import APPS, POLICIES, Scenario, run_sim
from topology import corridor, grid


def t_corridor_equivalence_with_corridorsim():
    pairs = [("Fixed-time", "Fixed-time"), ("Fixed+preempt", "Fixed+preempt"), ("Max-pressure", "Max-pressure"), ("Fuzzy K=0", "Fuzzy (no comm)"),
             ("Fuzzy K=1", "Fuzzy (full)"), ("Fuzzy K=2", "Fuzzy (2-hop)"), ("Fuzzy K=3", "Fuzzy (3-hop)"), ("Fuzzy K=4", "Fuzzy (4-hop)")]
    net = corridor(5)
    for seed in (0, 1):
        for lam, share in ((0.12, 1.0), (0.28, 0.5)):
            sc = Scenario(n_junc=5, duration_s=900.0, lam=lam, n_emergency=4, corridor_share=share)
            for nn, ref in pairs:
                a, _ = run_sim(POLICIES[ref](seed, n=5), sc, seed)
                b, _ = run_net(net, net_policy(nn, net, seed), sc, seed)
                for k in a:
                    assert a[k] == b[k] or (a[k] != a[k] and b[k] != b[k]), (seed, lam, share, nn, k, a[k], b[k])


def _conserved(sim):
    queued_em = sum(1 for e in sim.ems if e.state == "queued")
    inside = sum(sim.queue[j][a] for j in range(sim.n) for a in APPS) - queued_em + len(sim.arrivals)
    return sim.arrived == sim.exits + inside


def t_grid_conserves_vehicles():
    for net in (grid(2, 2), grid(3, 3)):
        for name in ("Fixed-time", "Max-pressure", "Fuzzy K=0", "Fuzzy K=2"):
            sc = Scenario(n_junc=net.n, duration_s=600.0, lam=0.12, n_emergency=3)
            m, sim = run_net(net, net_policy(name, net, 1), sc, 1)
            assert _conserved(sim), (net.rows, net.cols, name)
            assert m["throughput_vph"] > 0


def t_grid_deterministic_and_emergencies_enter_at_entries():
    net = grid(3, 3)
    sc = Scenario(n_junc=9, duration_s=500.0, lam=0.12, n_emergency=4)
    a, s1 = run_net(net, net_policy("Fuzzy K=3", net, 2), sc, 2)
    b, s2 = run_net(net, net_policy("Fuzzy K=3", net, 2), sc, 2)
    assert all(a[k] == b[k] or (a[k] != a[k] and b[k] != b[k]) for k in a)
    fresh = NetworkSim(net, net_policy("Fuzzy K=3", net, 2), sc, 2)      # emergencies as generated, before they move
    assert fresh.ems and all(net.prv[(e.j, e.a)] is None for e in fresh.ems)


def t_grid_emergency_crosses_the_network_and_notices_do_not_leave_the_line():
    net = grid(3, 3)
    sc = Scenario(n_junc=9, duration_s=900.0, lam=0.05, n_emergency=4)
    for K in (0, 2):
        m, sim = run_net(net, net_policy("Fuzzy K=%d" % K, net, 3), sc, 3)
        assert m["em_incomplete"] == 0.0, (K, m["em_incomplete"])
        assert m["em_delay_mean"] == m["em_delay_mean"]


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
