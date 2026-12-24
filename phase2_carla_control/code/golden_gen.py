import hashlib, json, random, sys
def run(ctlmod, modelmod, seed):
    C, M = __import__(ctlmod), __import__(modelmod)
    rng = random.Random(seed)
    PH = {0: ("A0", "A2"), 1: ("A1", "A3")}
    cfg = M.JunctionConfig(name="J", phases=dict(PH))
    c = C.FuzzyJunctionController(cfg, phase0=0)
    h = hashlib.sha256()
    ems = []
    for i in range(400):
        q = {a: rng.randint(0, 12) for a in ("A0", "A1", "A2", "A3")}
        if rng.random() < 0.03 and len(ems) < 3:
            ems.append([rng.choice(("ambulance", "police", "firetruck")), rng.choice(("A0", "A1", "A2", "A3")), rng.uniform(5, 40), rng.randint(0, 6), 0.0])
        tr = []
        for e in ems:
            e[2] -= 1.0; e[4] += 1.0
        ems = [e for e in ems if e[2] > -12]
        for k, e in enumerate(ems):
            tr.append(M.EmergencyTrack("e%d" % k, e[0], e[1], max(e[2], 0.0), e[3], 0.9, e[4]))
        o = M.JunctionObs(t=float(i), approaches={a: M.ApproachObs(a, q[a], rng.random() * 30) for a in q}, emergencies=tuple(tr), visibility=1.0)
        d = c.step(o, 1.0)
        h.update(("%d|%s|%s|%s;" % (d.phase, d.yellow, d.mode, d.reason)).encode())
    return h.hexdigest()
if __name__ == "__main__":
    ctl, mod = sys.argv[1], sys.argv[2]
    print(json.dumps({str(s): run(ctl, mod, s) for s in range(6)}))
