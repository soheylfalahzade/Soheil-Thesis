"""Reference for T3: decisions AND messages of an n-junction corridor network, K = 1, 2 (random queues, random emergencies)."""
import hashlib, json, random, sys
from coordination import MessageBus, NetworkController
from junction_controller import FuzzyJunctionController
from junction_model import ApproachObs, EmergencyTrack, JunctionObs
from toy_sim import APPS, CAP, make_cfg, names


def run(n, hops, seed, delay=0.0, drop=0.0, steps=500, cfg_fn=None):
    cfg_fn = cfg_fn or make_cfg
    rng = random.Random(seed)
    nw = NetworkController({nm: FuzzyJunctionController(cfg_fn(j, n, hops), phase0=0) for j, nm in enumerate(names(n))},
                           MessageBus(delay_s=delay, drop_p=drop, seed=seed))
    h = hashlib.sha256(); ems = []
    for t in range(steps):
        if rng.random() < 0.02 and len(ems) < 3:
            ems.append([rng.randrange(n), rng.uniform(15, 40), rng.randint(0, 5), 0.0])
        for e in ems:
            e[1] -= 1.0; e[3] += 1.0
        ems = [e for e in ems if e[1] > -10]
        raw = {}
        for j, nm in enumerate(names(n)):
            tr = tuple(EmergencyTrack("e%d" % k, "ambulance", "A1", max(e[1], 0.0), e[2], 0.9, e[3]) for k, e in enumerate(ems) if e[0] == j)
            raw[nm] = JunctionObs(t=float(t), approaches={a: ApproachObs(a, queue=rng.randint(0, 20), wait_s=rng.random() * 30, capacity=CAP) for a in APPS}, emergencies=tr)
        dec = nw.step(float(t), 1.0, raw)
        for nm in names(n):
            d = dec[nm]
            h.update(("%s|%d|%s|%s|%s|" % (nm, d.phase, d.yellow, d.mode, d.reason)).encode())
            for m in d.outbox:
                h.update(("%s,%s,%s,%s,%d,%.6f,%.3f;" % (m.kind, m.src, m.dst, m.link, m.hops, m.occupancy, m.eta_s)).encode())
    return h.hexdigest()


if __name__ == "__main__":
    out = {}
    for n in (3, 5, 6):
        for hops in (1, 2):
            for seed in range(3):
                for dl, dp in ((0.0, 0.0), (2.0, 0.2)):
                    out["%d_%d_%d_%s_%s" % (n, hops, seed, dl, dp)] = run(n, hops, seed, dl, dp)
    print(json.dumps(out))
