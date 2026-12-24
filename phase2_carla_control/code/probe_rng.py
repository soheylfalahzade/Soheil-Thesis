import sys, runpy, json, hashlib
import perception_noise as pn
log = []
orig = pn.PerceptionNoise.step
def step(self, t, dt, vehicles, lanes):
    vs = list(vehicles)
    rec = {'t': round(t), 'n': len(vs),
           'ord': [(v['cls'], v['lane']) for v in vs],
           'veh': sorted((v['cls'], v['lane'], round(float(v.get('dist_m', 0)), 2)) for v in vs)}
    out = orig(self, t, dt, vs, lanes)
    rec['rng'] = hashlib.md5(repr(self.rng.bit_generator.state).encode()).hexdigest()[:8]
    log.append(rec)
    return out
pn.PerceptionNoise.step = step
sys.argv = ['carla_runner.py'] + sys.argv[1:]
out = sys.argv[sys.argv.index('--out') + 1]
try:
    runpy.run_path('carla_runner.py', run_name='__main__')
finally:
    json.dump(log, open(out + '.rng.json', 'w'))
