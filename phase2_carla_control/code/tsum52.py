import json, sys
rows = [json.loads(l) for l in open(sys.argv[1] + '/tuning/evals.jsonl', encoding='utf-8') if l.strip()]
for v in ('v3_fuzzy_tuned', 'v4_mp_tuned'):
    rs = [r for r in rows if r['variant'] == v]
    ok = sorted([r for r in rs if r['ok']], key=lambda r: r['J'])
    d = next((r for r in rs if r['idx'] == 0), None)
    print('== %s: %d evals, %d ok' % (v, len(rs), len(ok)))
    def line(tag, r): print('  %-8s idx %2d J %.3f | norm_stop %.2f max_wait %.1f amb_stop %.2f sw/h %.0f | %s' % (tag, r['idx'], r['J'], r['norm_stopped_s_per_veh'], r['max_wait_s'], r['amb_stopped_s'], r['switches_per_h'], json.dumps(r['params'])))
    if d and d['ok']: line('default', d)
    for r in ok[:3]: line('top', r)