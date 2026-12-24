import sys, runpy
import carla_adapter as ca
orig = ca.PerceptionNoise.step if hasattr(ca, 'PerceptionNoise') else None
import perception_noise as pn
o = pn.PerceptionNoise.step
def step(self, t, dt, vehicles, lanes):
    vs = sorted(vehicles, key=lambda v: (str(v['lane']), round(float(v.get('dist_m', 0)), 2), str(v['cls'])))
    return o(self, t, dt, vs, lanes)
pn.PerceptionNoise.step = step
sys.argv = ['carla_runner.py'] + sys.argv[1:]
runpy.run_path('carla_runner.py', run_name='__main__')
