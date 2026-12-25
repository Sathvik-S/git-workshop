"""Does acting before the close (as the live 15:45 run does) keep the edge? Last ~2y of hourly QQQ bars: signals and fills at the 15:30 ET price vs at the close."""
import sys, os, warnings; warnings.filterwarnings('ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json, datetime, numpy as np, live_daily as LD
a, _ = LD.bars('QQQ', '5y'); day = [datetime.datetime.fromtimestamp(t, LD.NY).date().isoformat() for t in a[:, 0]]
r = LD.get('/v8/finance/chart/QQQ?range=729d&interval=1h')['chart']['result'][0]; q = r['indicators']['quote'][0]; H = {}
for t, h, l, c in zip(r['timestamp'], q['high'], q['low'], q['close']):
    d = datetime.datetime.fromtimestamp(t, LD.NY)
    if None not in (h, l, c) and (d.hour, d.minute) <= (14, 30) and (d.hour, d.minute) >= (9, 30): H.setdefault(d.date().isoformat(), []).append((h, l, c))
i0 = next(i for i, d in enumerate(day) if d in H) + 5; x, _ = LD.c4_signal(a); early = []; px = []
for i in range(i0, len(a)):
    b = a[:i + 1].copy(); z = H.get(day[i])
    if z and len(z) == 6: b[i, 2], b[i, 3], b[i, 4] = max(v[0] for v in z), min(v[1] for v in z), z[-1][2]
    early.append(LD.c4_signal(b)[0][-1]); px.append(b[i, 4])
early, px, cl, xc = np.array(early), np.array(px), a[i0:, 4], x[i0:]
rc = cl[1:] / cl[:-1] - 1; re = px[1:] / px[:-1] - 1
def st(w, r): s = w[:-1] * r - np.abs(np.diff(w)) * .0005; e = np.cumprod(1 + s); return '%+.1f%%/yr, worst drop %.1f%%' % (100 * (e[-1] ** (252 / len(e)) - 1), 100 * (e / np.maximum.accumulate(e) - 1).min())
print('%d days since %s (market part only, no T-bill interest)' % (len(rc), day[i0])); print('  signal and fill at the close :', st(xc, rc)); print('  signal and fill at 15:30 ET  :', st(early, re)); print('  QQQ                          :', st(np.ones(len(cl)), rc)); print('  same exposure on %.0f%% of days' % (100 * np.mean(np.abs(early - xc) < .05)))
