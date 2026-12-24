import json, hashlib, dataclasses
from junction_model import JunctionConfig, JunctionObs, ApproachObs, EmergencyTrack
from junction_controller import FuzzyJunctionController
from perception_noise import PerceptionNoise, NoiseConfig

def run_golden():
    cfg = JunctionConfig(name="J", phases={0: ("A0", "A2"), 1: ("A1", "A3")})
    ctl = FuzzyJunctionController(cfg, phase0=0)
    out = []
    for t in range(40):
        q0 = 2 if t < 15 else 10
        q1 = 8 if t < 20 else 3
        em = (EmergencyTrack("e1", "ambulance", "A1", max(0.0, 30.0 - t), 2, 0.9, float(t-5)),) if 5 <= t <= 22 else ()
        obs = JunctionObs(t=float(t), approaches={
            "A0": ApproachObs("A0", q0, float(t % 10), 12),
            "A2": ApproachObs("A2", q0, 0.0, 12),
            "A1": ApproachObs("A1", q1, float(t % 15), 12),
            "A3": ApproachObs("A3", q1, 0.0, 12),
        }, emergencies=em, visibility=1.0)
        out.append(ctl.step(obs, 1.0).to_dict())
    pn = PerceptionNoise(NoiseConfig(p_miss=0.1, fp_emerg_per_min=1.0, hold_s=2.0, seed=7))
    p_out = [dataclasses.asdict(o) for t in range(15) for o in pn.step(float(t), 1.0, [{"id":"1","lane":"A0","cls":"ambulance","dist_m":20.0}], ["A0","A1"])]
    p_orig = [{k: v for k, v in r.items() if k in ("vid","lane","cls","conf","is_fake")} for r in p_out]
    return hashlib.sha256(json.dumps({"ctl": out, "pn": p_orig}, sort_keys=True).encode()).hexdigest()

if __name__ == "__main__":
    print(run_golden())