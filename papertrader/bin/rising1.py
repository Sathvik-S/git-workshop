"""Goal: beat QQQ in rising 6-month windows too, keeping the flat-market edge. Base = C4 dips; add a 'ride' exposure in uptrends when no dip is on.
All variants are scored the same way: strategy minus holding, per 6 months, in falling/flat/rising windows, for 2000-12 and 2013-now, and on 16 other markets."""
import sys, os, warnings; warnings.filterwarnings('ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sideways6 import RAW, W, MK, get
import numpy as np
from concurrent.futures import ProcessPoolExecutor
ST = 260
def feat(d):
    ds = np.array(sorted(d)); a = np.array([d[x][1:] for x in ds], float); O, H, L, C, A = a.T; n = len(ds); r = np.r_[0, A[1:] / A[:-1] - 1]
    irx = RAW['IRX']; rf = np.zeros(n); last = 0
    for i, x in enumerate(ds): last = irx[x][4] if x in irx else last; rf[i] = last / 100 / 252
    au = av = 0; rs = np.zeros(n); dc = np.diff(C, prepend=C[0])
    for i in range(n): au += (max(dc[i], 0) - au) / 2; av += (max(-dc[i], 0) - av) / 2; rs[i] = 100 * au / (au + av) if au + av else 50
    ib = (C - L) / np.where(H > L, H - L, 1); up = np.r_[False, C[1:] > H[:-1]]
    def ma(k): cs = np.cumsum(np.r_[0, C]); o = np.full(n, np.nan); o[k - 1:] = (cs[k:] - cs[:-k]) / k; return o
    def vol(k): return np.array([np.std(r[max(1, i - k + 1):i + 1]) if i > 2 else 1 for i in range(n)]) * 252 ** .5
    m = ma(175); T = np.zeros(n, bool); on = False
    for i in range(175, n): on = True if C[i] > m[i] * 1.02 else False if C[i] < m[i] * .98 else on; T[i] = on
    def pos(e):
        o = np.zeros(n); p = False; h = 0
        for i in range(ST, n):
            if p:
                h += 1
                if up[i] or h >= 10: p = False
            if not p and e[i]: p = True; h = 0
            o[i] = p
        return o
    v10, v20, v60 = vol(10), vol(20), vol(60); med = np.array([np.median(v20[max(20, i - 251):i + 1]) if i > 20 else 1 for i in range(n)])
    return dict(ds=ds, yr=1970 + ds / 365.2425, r=r, rf=rf, T=T, C=C, rs=rs, ib=ib, v10=v10, v20=v20, v60=v60, med=med, m=m, m50=ma(50), m20=ma(20),
                ens=(pos(rs < 10) + pos(rs < 25) + pos(ib < .2)) / 3, mom=np.r_[np.zeros(126), C[126:] / C[:-126] - 1])
def net(f, lev, cost=.001):
    lev = np.clip(np.nan_to_num(lev), 0, 2).copy(); lev[:ST] = 0; x = np.r_[0, lev[:-1]]; rf1 = np.r_[0, f['rf'][:-1]]
    return x * f['r'] + (1 - x) * rf1 - x / 2 * .0145 / 252 - (1 - x / 2) * .001 / 252 - np.r_[0, np.abs(np.diff(lev, prepend=0))[:-1]] / 2 * cost
def st(r): e = np.cumprod(1 + r); return 100 * (e[-1] ** (252 / len(e)) - 1), 100 * (e / np.maximum.accumulate(e) - 1).min()
def reg(s, r):
    l, q = np.cumsum(np.log1p(s)), np.cumsum(np.log1p(r)); a = np.exp(l[W:] - l[:-W]) - 1; b = np.exp(q[W:] - q[:-W]) - 1
    return [(100 * (a[m] - b[m]).mean(), 100 * (a[m] > b[m]).mean()) if m.any() else (0, 0) for m in (b < -.05, abs(b) <= .05, b > .05)]
def V():
    c4 = lambda f: .9 * f['ens'] * np.where(f['T'], 2, 1.5) + .2 * (f['T'] & (f['v10'] < .4)); dip = lambda f: f['ens'] * np.where(f['T'], 2, 1.5)
    o = {'C4 (live now)': c4}
    cond = {'uptrend': lambda f: f['T'] & (f['v10'] < .4), 'uptrend+above50d': lambda f: f['T'] & (f['v10'] < .4) & (f['C'] > f['m50']), 'uptrend+calm(v20<20%)': lambda f: f['T'] & (f['v20'] < .20),
            'uptrend+calm(v20<own median)': lambda f: f['T'] & (f['v20'] < f['med']), 'uptrend+6m gain>10%': lambda f: f['T'] & (f['v10'] < .4) & (f['mom'] > .10), 'uptrend+not overbought': lambda f: f['T'] & (f['v10'] < .4) & (f['rs'] < 90)}
    for k, c in cond.items():
        for b in (.5, 1., 1.5): o['ride %.1fx when %s' % (b, k)] = lambda f, c=c, b=b: np.maximum(dip(f), b * c(f))
    return o
def show(name, f, fn):
    s = net(f, fn(f)); o = []
    for a, b in ((0, 2013), (2013, 3000)):
        m = (f['yr'] >= a) & (f['yr'] < b); m[:ST] = False; x = reg(s[m], f['r'][m]); o.append('%+5.1f %5.0f  dn%+5.1f flat%+5.1f(%2.0f%%) up%+5.1f(%2.0f%%)' % (*st(s[m]), x[0][0], *x[1], *x[2]))
    return '%-46s %s' % (name, ' | '.join(o))
def other(fs, fn):
    z = [reg(net(f, fn(f))[ST:], f['r'][ST:]) for f in fs]; return ' | others: flat%+4.1f %2d/16 up%+4.1f %2d/16' % (np.mean([x[1][0] for x in z]), sum(x[1][0] > 0 for x in z), np.mean([x[2][0] for x in z]), sum(x[2][0] > 0 for x in z))
if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex: F = list(ex.map(feat, [RAW['QQQ']] + [get(k)[1] for k in MK]))
    f, fs = F[0], F[1:]
    print('columns: yearly return, worst drop, then strategy MINUS holding per 6 months (share of windows ahead) | 2000-2012 | 2013-now'); print('QQQ itself: 2000-12 %+.1f %.0f | 2013-now %+.1f %.0f' % (*st(f['r'][(f['yr'] < 2013) & (np.arange(len(f['r'])) >= ST)]), *st(f['r'][f['yr'] >= 2013])))
    for k, fn in V().items(): print(show(k, f, fn) + other(fs, fn))
