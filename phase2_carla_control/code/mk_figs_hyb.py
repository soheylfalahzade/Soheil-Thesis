import ast
s = open('make_figs_carla.py', encoding='utf-8-sig').read()
a = 'Perception error injected at rates MEASURED on CARLA frames, per weather (ft = CARLA-fine-tuned detector, optimistic; p1 = Phase-1 detector)'
assert s.count(a) == 1
s = s.replace(a, 'Detector IN THE LOOP (hybrid: API queue/dist/speed + detector emergency class; oracle association), per weather (ft = CARLA-fine-tuned, optimistic DEV; p1 = Phase-1)')
ast.parse(s)
open('make_figs_hyb.py', 'w', encoding='utf-8', newline='\n').write(s)
print('make_figs_hyb.py written')
