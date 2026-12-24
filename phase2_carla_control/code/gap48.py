import json, sys, collections
D, SPEC = sys.argv[1], sys.argv[2]
ph = {int(k): tuple(v) for k, v in json.load(open(SPEC, encoding='utf-8'))['phases'].items()}
runs = collections.defaultdict(list)
for l in open(D + '/steps.jsonl', encoding='utf-8'):
    if l.strip():
        r = json.loads(l)
        if r['policy'] == 'fuzzy': runs[r['seed']].append(r)
b = collections.Counter(); qd = collections.Counter(); n = 0
for s, rs in runs.items():
    rs.sort(key=lambda r: r['t']); last = rs[0]['phase']; seg = 0
    for r in rs:
        if r['phase'] != last: last, seg = r['phase'], 0
        seg += 1
        if r['t'] < 20 or r['yellow'] or r['n_em'] > 0 or r['reason'].startswith('emergency') or seg < 10: continue
        cur = r['phase']; oth = [p for p in ph if p != cur][0]
        qc = sum(r['queue'].get(a, 0) for a in ph[cur]); qo = sum(r['queue'].get(a, 0) for a in ph[oth])
        if qo <= qc: continue
        n += 1; g = r['pressure'][str(oth)] - r['pressure'][str(cur)]
        b['gap<=0 (tie/plateau)' if g <= 1e-9 else 'gap in (0,0.15]' if g <= 0.15 else 'gap>0.15'] += 1
        qd['queue diff %d' % min(qo - qc, 3)] += 1
print('steps (>=10 s in phase, other phase longer queue):', n)
for k in sorted(b): print('  %-24s %d (%.1f%%)' % (k, b[k], 100.0 * b[k] / max(n, 1)))
for k in sorted(qd): print('  %-24s %d (%.1f%%)' % (k, qd[k], 100.0 * qd[k] / max(n, 1)))