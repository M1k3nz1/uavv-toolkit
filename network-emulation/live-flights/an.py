import sys, os, json, statistics, math
sys.path.insert(0, '/home/admin/live')
import live as LV
C = LV.C
tag = sys.argv[1]
rawd = '%s/%s/raw' % (C.OUT, tag)

def per(rd, i):
    m = json.load(open(rd + '/meta.json')); T0, TF, D = m['T0'], m['TF'], m['D']
    tr = LV.make_truth(rd, T0)
    arr = sorted([(r, t, x, y) for r, u, s, t, x, y, z in C.rd_csv(rd + '/tel.csv') if int(u) == i])
    lat = [(r - t) * 1000.0 for r, t, x, y in arr if TF <= t < TF + D]
    j = -1; es = []; st = []; tau = TF
    while tau < TF + D:
        while j + 1 < len(arr) and arr[j + 1][0] <= tau:
            j += 1
        if j >= 0:
            r, t, x, y = arr[j]; tx, ty, tz, vx, vy = tr(i, tau - T0)
            es.append(math.hypot(tx - x, ty - y)); st.append(tau - t)
        tau += 0.0137
    return m['name'], m['D'], [C.pct(lat, 50), C.pct(lat, 95), statistics.mean(es), max(es), max(st)]

g = {}
for d in sorted(os.listdir(rawd)):
    rd = rawd + '/' + d
    for i in (1, 2):
        try:
            n, D, v = per(rd, i)
            g.setdefault((n, D, i), []).append(v)
        except Exception as e:
            print('fail', d, i, e)
print('cond D | UAV1(live): lat50 lat95 errM errX stale | UAV2(replay)')
for n in C.CONDS:
    for D in (10.0, 30.0):
        if (n, D, 1) in g:
            a = [statistics.median(x) for x in zip(*g[(n, D, 1)])]
            b = [statistics.median(x) for x in zip(*g[(n, D, 2)])]
            print('%-6s %-3g | ' % (n, D) + ' '.join('%.1f' % x for x in a) + ' | ' + ' '.join('%.1f' % x for x in b))
sk = [json.load(open(rawd + '/' + d + '/sent_1.json')) for d in sorted(os.listdir(rawd))]
print('runs', len(sk), 'sent', sum(s['n'] for s in sk), 'skipped', sum(s['skipped'] for s in sk))
