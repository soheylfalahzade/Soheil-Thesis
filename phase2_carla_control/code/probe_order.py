import sys, runpy, numpy as np
import perception_noise as pn
log=[]
orig=pn.PerceptionNoise.step
def step(self,t,dt,vehicles,lanes):
    vs=list(vehicles)
    if 80<=t<=88: log.append((round(t),[ (v['cls'],round(float(v.get('dist_m',0)),1)) for v in vs]))
    return orig(self,t,dt,vs,lanes)
pn.PerceptionNoise.step=step
sys.argv=['carla_runner.py']+sys.argv[1:]
try: runpy.run_path('carla_runner.py',run_name='__main__')
finally:
    open(sys.argv[sys.argv.index('--out')+1]+'.order.txt','w').write('\n'.join(f'{t} {v}' for t,v in log))
