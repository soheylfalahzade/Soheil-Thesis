import ast
s = open('make_figs_carla.py', encoding='utf-8-sig').read()
a = 'checkpoint selected on this same set (optimistic, DEV)'
assert s.count(a) == 1, 'anchor not unique'
s = s.replace(a, 'checkpoint NOT selected on this set: held-out camera pose and seeds')
ast.parse(s)
open('make_figs_heldout.py', 'w', encoding='utf-8', newline='\n').write(s)
print('make_figs_heldout.py written')
