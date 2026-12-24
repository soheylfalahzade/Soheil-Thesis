import json, sys, os
import random
D = sys.argv[1]
M = ['amb_stopped_s', 'norm_stopped_s_per_veh', 'max_wait_s', 'switches_per_h', 'norm_crossed_per_min', 'false_preempt_s']
R = {}
for l in open(os.path.join(D, 'results.jsonl'), encoding='utf-8-sig'):
    if l.strip():
        r = json.loads(l); R.setdefault(r['policy'], {})[r['seed']] = r
def mean(x): return sum(x) / len(x)
def boot(d, n=4000):
    rng = random.Random(0); k = len(d); ms = sorted(mean([d[rng.randrange(k)] for _ in range(k)]) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]
def val(r, m): return r.get(m)
print('policies / n seeds:', {p: len(v) for p, v in R.items()})
print('\nmeans (CARLA, DEV screening, seeds %s):' % sorted({s for v in R.values() for s in v}))
print('%-16s %s' % ('policy', ' '.join('%22s' % m for m in M)))
for p in R:
    row = []
    for m in M:
        v = [val(r, m) for r in R[p].values() if val(r, m) is not None]
        row.append('%22s' % ('%.2f' % mean(v) if v else 'n/a'))
    print('%-16s %s' % (p, ' '.join(row)))
for ref in ('maxpressure', 'fuzzy'):
    if ref not in R: continue
    print('\npaired difference  (policy - %s), 95%% bootstrap interval:' % ref)
    for p in R:
        if p == ref: continue
        seeds = sorted(set(R[p]) & set(R[ref]))
        out = []
        for m in ('norm_stopped_s_per_veh', 'max_wait_s', 'amb_stopped_s'):
            d = [val(R[p][s], m) - val(R[ref][s], m) for s in seeds if val(R[p][s], m) is not None and val(R[ref][s], m) is not None]
            if len(d) >= 2:
                lo, hi = boot(d); out.append('%s %+.2f [%+.2f,%+.2f]' % (m, mean(d), lo, hi))
        print('  %-16s n=%d | %s' % (p, len(seeds), ' | '.join(out)))