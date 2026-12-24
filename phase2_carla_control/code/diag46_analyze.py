import json, os, sys, statistics as st
from collections import defaultdict
D = sys.argv[1]
SPEC = sys.argv[2]
phases = {int(k): tuple(v) for k, v in json.load(open(SPEC, encoding='utf-8'))['phases'].items()}
WARM = 20.0
runs = defaultdict(list)
for l in open(os.path.join(D, 'steps.jsonl'), encoding='utf-8'):
    if l.strip():
        r = json.loads(l); runs[(r['policy'], r['seed'])].append(r)
for k in runs: runs[k].sort(key=lambda r: r['t'])
def qsum(r, p): return sum(r['queue'].get(a, 0) for a in phases[p])
def pct(a, b): return 'n/a' if b == 0 else '%.1f%% (%d/%d)' % (100.0 * a / b, a, b)
print('phases from spec:', phases)
for pol in ('fuzzy', 'maxpressure'):
    ks = sorted(k for k in runs if k[0] == pol)
    print('\n==== %s  runs=%d seeds=%s' % (pol, len(ks), [k[1] for k in ks]))
    n_all = n_ord = 0; qmax = []; sw = []; segs = []; maxg = 0; n_ep = 0
    h1_95 = h1_85 = h1_100 = 0
    n_opp = kept = diff_small = 0
    for k in ks:
        rs = runs[k]; last_ph = rs[0]['phase']; seg = 0; prev_y = False; nsw = 0
        for r in rs:
            if r['t'] < WARM: continue
            em = r['n_em'] > 0 or r['reason'].startswith('emergency')
            n_all += 1
            if r['yellow'] and not prev_y: nsw += 1
            prev_y = r['yellow']
            if r['phase'] != last_ph:
                if seg > 0: segs.append(seg)
                seg = 0; last_ph = r['phase']
            seg += 1
            if r['reason'].startswith('max green'): maxg += 1
            if em: n_ep += 1; continue
            if r['yellow']: continue
            n_ord += 1
            cur = r['phase']; oth = [p for p in phases if p != cur][0]
            qc, qo = qsum(r, cur), qsum(r, oth)
            qmax.append(max(qc, qo))
            if pol == 'fuzzy':
                pc, po = r['pressure'][str(cur)], r['pressure'][str(oth)]
                if pc > 0.95 and po > 0.95: h1_95 += 1
                if pc > 0.85 and po > 0.85: h1_85 += 1
                if pc >= 0.999 and po >= 0.999: h1_100 += 1
                if qo > qc and seg >= 10:
                    n_opp += 1
                    if r['reason'].startswith('fuzzy keep'): kept += 1
                    if 0 < po - pc <= 0.15: diff_small += 1
        if seg > 0: segs.append(seg)
        sw.append(nsw)
    print('steps after warm-up: %d | ordinary non-yellow steps: %d | emergency-related steps excluded: %d' % (n_all, n_ord, n_ep))
    print('switches (yellow starts) per run after warm-up: mean %.1f min %d max %d' % (st.mean(sw), min(sw), max(sw)))
    if segs: print('phase segments (s, incl. yellow): n=%d mean %.1f median %.1f max %d' % (len(segs), st.mean(segs), st.median(segs), max(segs)))
    if qmax: print('max(queue sum of the two phases): mean %.1f median %.1f p90 %.1f max %d' % (st.mean(qmax), st.median(qmax), sorted(qmax)[int(.9 * (len(qmax) - 1))], max(qmax)))
    if pol == 'fuzzy':
        print('steps with reason "max green": %d' % maxg)
        print('H1 both-phase pressure >0.95: %s | >0.85: %s | both ==1.0: %s' % (pct(h1_95, n_ord), pct(h1_85, n_ord), pct(h1_100, n_ord)))
        print('H2/H3 steps (>=10 s in current phase) where the OTHER phase has the longer queue: %s' % pct(n_opp, n_ord))
        print('   of those, fuzzy kept the current phase: %s' % pct(kept, n_opp))
        print('   of those, pressure gap in (0, 0.15] (blocked by switch_margin only): %s' % pct(diff_small, n_opp))