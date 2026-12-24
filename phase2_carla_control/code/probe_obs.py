import sys, runpy, json
import junction_controller as jc
log = []
orig = jc.FuzzyJunctionController.step
def step(self, *a, **k):
    obs = a[0] if a else k["obs"]
    d = orig(self, *a, **k)
    log.append((round(obs.t), repr(obs), repr(d)))
    return d
jc.FuzzyJunctionController.step = step
sys.argv = ['carla_runner.py'] + sys.argv[1:]
out = sys.argv[sys.argv.index('--out') + 1]
try:
    runpy.run_path('carla_runner.py', run_name='__main__')
finally:
    json.dump(log, open(out + '.obs.json', 'w'))
