"""Daily mean-reversion research over 2y of daily bars.
Signal at day t close (enter at t close, MOC-style), long only.
Families: RSI2 pullback, IBS (close near low), N down days, all inside an uptrend.
Exits: close > SMA(xs) or RSI2 > xr, time stop H days, optional stop at -k*ATR.
Reports metrics per half (H1 = first year, H2 = second year) so we can check
that a setting chosen on one half holds on the other.
"""
import os, json, itertools, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', os.environ.get('DAILY', 'daily'))
COST = 0.0005  # per side


def rsi(c, n):
    d = np.diff(c, prepend=c[0])
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = np.zeros_like(c); ad = np.zeros_like(c)
    au[n] = up[1:n + 1].mean(); ad[n] = dn[1:n + 1].mean()
    for i in range(n + 1, len(c)):
        au[i] = (au[i - 1] * (n - 1) + up[i]) / n
        ad[i] = (ad[i - 1] * (n - 1) + dn[i]) / n
    rs = au / np.where(ad == 0, 1e-9, ad)
    r = 100 - 100 / (1 + rs); r[:n] = 50
    return r


def sma(x, n):
    out = np.full_like(x, np.nan)
    cs = np.cumsum(np.insert(x, 0, 0))
    out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


def load():
    data = {}
    for f in os.listdir(D):
        rows = json.load(open(os.path.join(D, f)))
        if len(rows) < 300: continue
        a = np.array(rows, dtype=float)
        data[f[:-5]] = a
    return data


def prep(a, spy_ok):
    ts, o, h, l, c, v = a.T
    tr = np.maximum(h - l, np.maximum(abs(h - np.roll(c, 1)), abs(l - np.roll(c, 1))))
    return dict(ts=ts, o=o, h=h, l=l, c=c, v=v, r2=rsi(c, 2), s200=sma(c, 200), s50=sma(c, 50),
                s5=sma(c, 5), s10=sma(c, 10), atr=sma(tr, 10), ibs=(c - l) / np.where(h - l == 0, 1e-9, h - l),
                dv=sma(c * v, 20), spy=spy_ok)


def run(P, p):
    """p: fam, th, trend, xs, xr, H, stopk, spyf. returns list of (entry_ts, ret, days)."""
    c = P['c']; out = []
    n = len(c); i = 200
    while i < n - 1:
        ok = P['dv'][i] > 2e7 and P['c'][i] > 10
        if p['trend'] == 200: ok &= c[i] > P['s200'][i]
        elif p['trend'] == 50: ok &= c[i] > P['s50'][i] and c[i] > P['s200'][i]
        if p['spyf']: ok &= bool(P['spy'][i])
        if p['fam'] == 'rsi': sig = P['r2'][i] < p['th']
        elif p['fam'] == 'ibs': sig = P['ibs'][i] < p['th'] and c[i] < c[i - 1]
        else: sig = all(c[i - k] < c[i - k - 1] for k in range(int(p['th'])))
        if not (ok and sig):
            i += 1; continue
        e = c[i]; stop = e - p['stopk'] * P['atr'][i] if p['stopk'] else -1
        j = i + 1; x = None
        while j < n:
            if p['stopk'] and P['l'][j] <= stop:
                x = min(P['o'][j], stop); break
            if c[j] > P['s%d' % p['xs']][j] if p['xs'] else False: x = c[j]; break
            if p['xr'] and P['r2'][j] > p['xr']: x = c[j]; break
            if j - i >= p['H']: x = c[j]; break
            j += 1
        if x is None: break
        out.append((P['ts'][i], x / e - 1 - 2 * COST, j - i))
        i = j  # one position per symbol at a time
    return out


def stats(tr):
    if not tr: return dict(n=0, win=0, avg=0, pf=0)
    r = np.array([t[1] for t in tr])
    g = r[r > 0].sum(); b = -r[r <= 0].sum()
    return dict(n=len(r), win=(r > 0).mean(), avg=r.mean(), pf=g / b if b else 99, hold=np.mean([t[2] for t in tr]))


if __name__ == '__main__':
    data = load()
    spy = data['SPY']; sc = spy[:, 4]; s2 = sma(sc, 200)
    spymap = {int(t): (c > m) for t, c, m in zip(spy[:, 0], sc, s2)}
    Ps = {}
    for s, a in data.items():
        if s in ('SPY', 'QQQ', 'DIA', 'IWM', 'GLD', 'SLV', 'TLT') or s.startswith('XL'): continue
        Ps[s] = prep(a, np.array([spymap.get(int(t), False) for t in a[:, 0]]))
    allts = sorted(spymap); mid = allts[200 + (len(allts) - 200) // 2]
    grid = []
    for fam, ths in (('rsi', (5, 10, 15)), ('ibs', (0.1, 0.2)), ('down', (3, 4))):
        for th, trend, xs, xr, H, stopk, spyf in itertools.product(ths, (200, 50), (5, 10, 0), (0, 70), (5, 10), (0, 2.0, 3.0), (0, 1)):
            if not xs and not xr: continue
            grid.append(dict(fam=fam, th=th, trend=trend, xs=xs, xr=xr, H=H, stopk=stopk, spyf=spyf))
    res = []
    for p in grid:
        tr = [t for P in Ps.values() for t in run(P, p)]
        a = stats([t for t in tr if t[0] < mid]); b = stats([t for t in tr if t[0] >= mid])
        res.append((p, a, b, stats(tr)))
    keyf = lambda x: min(x[1]['avg'], x[2]['avg'])
    res.sort(key=keyf, reverse=True)
    print('settings tested', len(res), 'symbols', len(Ps), 'split', mid)
    for p, a, b, t in res[:25]:
        print(p, '| H1 n%d win%.0f%% avg%+.2f%% pf%.2f | H2 n%d win%.0f%% avg%+.2f%% pf%.2f | hold %.1fd' % (
            a['n'], 100 * a['win'], 100 * a['avg'], a['pf'], b['n'], 100 * b['win'], 100 * b['avg'], b['pf'], t['hold']))
    import pickle; pickle.dump(res, open(os.path.join(ROOT, 'data', 'res_daily.pkl'), 'wb'))
