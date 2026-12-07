"""Portfolio simulation of a daily strategy with limited slots and cash.
usage: portsim.py '{"th":0.1,...}'  (keys as in research_daily.run, plus slots, rank)
"""
import sys, os, json, datetime, warnings
warnings.filterwarnings('ignore')
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_daily import load, prep, sma, COST

p = dict(r2max=100, mommin=-9, spy50=0, sweep='', tp=0, fam='ibs', th=0.1, trend=200, xs=0, xr=70, H=10, stopk=3.0, spyf=0, slots=5, rank='r2', start=4872.56)
p.update(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {})
data = load()
spy = data['SPY']; sm = {int(t): c > m for t, c, m in zip(spy[:, 0], spy[:, 4], sma(spy[:, 4], 200))}
Ps = {}
for s, a in data.items():
    if s in ('SPY', 'QQQ', 'DIA', 'IWM', 'GLD', 'SLV', 'TLT') or s.startswith('XL'): continue
    P = prep(a, np.array([sm.get(int(t), False) for t in a[:, 0]]))
    P['idx'] = {int(t): i for i, t in enumerate(P['ts'])}
    Ps[s] = P
days = [int(t) for t in spy[200:, 0]]
sw = {}
if p['sweep']:
    a = data[p['sweep']]; sw = {int(t): c for t, c in zip(a[:, 0], a[:, 4])}
prev_sw = None
spy50 = {int(t): c > m for t, c, m in zip(spy[:, 0], spy[:, 4], sma(spy[:, 4], 50))}
cash = p['start']; pos = {}; closed = []; eq_curve = []
for d in days:
    # idle cash is held in the sweep ETF: it earns the ETF's daily return
    if sw and d in sw:
        if prev_sw: cash *= sw[d] / prev_sw
        prev_sw = sw[d]
    # exits first (at today's bar)
    for s in list(pos):
        P = Ps[s]; i = P['idx'].get(d)
        if i is None: continue
        q, e, i0, stop = pos[s]; x = None
        if p['stopk'] and P['l'][i] <= stop: x = min(P['o'][i], stop)
        elif p['tp'] and P['h'][i] >= e * (1 + p['tp']): x = max(P['o'][i], e * (1 + p['tp']))
        elif p['xs'] and P['c'][i] > P['s%d' % p['xs']][i]: x = P['c'][i]
        elif p['xr'] and P['r2'][i] > p['xr']: x = P['c'][i]
        elif i - i0 >= p['H']: x = P['c'][i]
        if x is not None:
            cash += q * x * (1 - COST); closed.append((d, q * (x * (1 - COST) - e * (1 + COST)), x / e - 1 - 2 * COST))
            del pos[s]
    # equity
    eq = cash + sum(q * Ps[s]['c'][Ps[s]['idx'][d]] if d in Ps[s]['idx'] else q * e for s, (q, e, _, _) in pos.items())
    eq_curve.append((d, eq))
    # entries at today's close
    free = p['slots'] - len(pos)
    if free <= 0: continue
    cands = []
    for s, P in Ps.items():
        if s in pos: continue
        i = P['idx'].get(d)
        if i is None or i < 200: continue
        c = P['c']
        ok = P['dv'][i] > 2e7 and c[i] > 10 and c[i] > P['s200'][i]
        if p['trend'] == 50: ok &= c[i] > P['s50'][i]
        if p['spyf']: ok &= bool(sm.get(d, False))
        if p['spy50']: ok &= bool(spy50.get(d, False))
        ok &= P['r2'][i] < p['r2max'] and (i >= 60 and c[i] / c[i - 60] - 1 > p['mommin'])
        if not ok: continue
        if p['fam'] == 'ibs': sig = P['ibs'][i] < p['th'] and c[i] < c[i - 1]
        else: sig = P['r2'][i] < p['th']
        if sig:
            k = {'r2': P['r2'][i], 'ibs': P['ibs'][i], 'atr': P['atr'][i] / c[i], 'dv': -P['dv'][i],
                 'trend': -(c[i] / P['s200'][i]), 'mom': -(c[i] / c[i - 60] if i >= 60 else 0)}[p['rank']]
            cands.append((k, s, i))
    cands.sort()
    for _, s, i in cands[:free]:
        P = Ps[s]; e = P['c'][i]
        size = min(eq / p['slots'], cash)
        q = int(size / (e * (1 + COST)))
        if q < 1: continue
        cash -= q * e * (1 + COST)
        pos[s] = (q, e, i, e - p['stopk'] * P['atr'][i] if p['stopk'] else -1)
if os.environ.get('DUMP'): json.dump(eq_curve, open(os.environ['DUMP'], 'w'))
eq = np.array([e for _, e in eq_curve]); dd = (eq / np.maximum.accumulate(eq) - 1).min()
r = np.array([c[2] for c in closed]); pnl = np.array([c[1] for c in closed])
print(p)
print('trades %d  win %.0f%%  avg %+.2f%%  total P&L $%+.0f  final equity $%.0f (%+.1f%%)  max drawdown %.1f%%  trades/day %.2f' % (
    len(r), 100 * (r > 0).mean(), 100 * r.mean(), pnl.sum(), eq[-1], 100 * (eq[-1] / p['start'] - 1), 100 * dd, len(r) / len(days)))
YEARLY = os.environ.get('DAILY', '') == 'daily10'
eqd = dict(eq_curve)
def yr(t): return datetime.datetime.utcfromtimestamp(t).year
if YEARLY:
    bm = {}
    for b in ('SPY', 'QQQ'):
        a = data[b]; bm[b] = {int(t): c for t, c in zip(a[:, 0], a[:, 4])}
    ys = sorted({yr(d) for d in days})
    yrs = len(days) / 252
    for b in bm:
        c0, c1 = bm[b][days[0]], bm[b][days[-1]]
        cc = np.array([bm[b][d] for d in days]); bdd = (cc / np.maximum.accumulate(cc) - 1).min()
        print('benchmark %s: %+.0f%% total, %+.1f%%/yr, max drawdown %.1f%%' % (b, 100 * (c1 / c0 - 1), 100 * ((c1 / c0) ** (1 / yrs) - 1), 100 * bdd))
    print('strategy: %+.1f%%/yr over %.1f years' % (100 * ((eq[-1] / p['start']) ** (1 / yrs) - 1), yrs))
    print('  year  strategy   SPY     QQQ   trades win')
    for y in ys:
        dd_ = [d for d in days if yr(d) == y]
        se = eqd[dd_[-1]] / eqd[dd_[0]] - 1 if y != ys[0] else eqd[dd_[-1]] / p['start'] - 1
        ct = [c for c in closed if yr(c[0]) == y]
        print('  %d  %+6.1f%%  %+6.1f%% %+6.1f%%  %4d  %3.0f%%' % (y, 100 * se, 100 * (bm['SPY'][dd_[-1]] / bm['SPY'][dd_[0]] - 1),
              100 * (bm['QQQ'][dd_[-1]] / bm['QQQ'][dd_[0]] - 1), len(ct), 100 * np.mean([c[2] > 0 for c in ct]) if ct else 0))
    sys.exit(0)
q = {}
for d, pl, rr in closed:
    k = datetime.datetime.utcfromtimestamp(d).strftime('%Y-Q') + str((datetime.datetime.utcfromtimestamp(d).month - 1) // 3 + 1)
    q.setdefault(k, []).append((pl, rr))
for k in sorted(q):
    a = np.array(q[k]); print('  %s n%3d win %3.0f%% P&L $%+7.0f' % (k, len(a), 100 * (a[:, 1] > 0).mean(), a[:, 0].sum()))
