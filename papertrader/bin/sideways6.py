"""Stress test of the finalist (10% trend / 90% dips, 2x up / 1.5x down): unseen markets, bad fills, costs, independent samples."""
import sys, os, json, time, datetime; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ThreadPoolExecutor
from sideways_lib import RAW, ROOT, load
import numpy as np
sys.path.insert(0, '/home/user/jakeschincariol/day-trader-skill/trader-scanner'); import scan
W = 126; MK = ('SPY', 'IWM', 'DIA', 'MDY', 'EFA', 'EWJ', 'EWG', 'EWU', 'EWC', 'EWA', 'EWH', 'EEM', 'EWZ', 'XLK', 'SMH', 'IBB')
def get(s):
    p = os.path.join(ROOT, 'data', 'max', s + '.json')
    if not os.path.exists(p):
        r = json.loads(scan.yahoo_get('/v8/finance/chart/%s?period1=800000000&period2=%d&interval=1d' % (s, int(time.time()))))['chart']['result'][0]
        q = r['indicators']['quote'][0]; rows = [x for x in zip(r['timestamp'], q['open'], q['high'], q['low'], q['close'], r['indicators']['adjclose'][0]['adjclose']) if None not in x]
        json.dump(rows, open(p, 'w'))
    return s, load(s)
def run(d, cost=.001, w=.1, lu=2, ld=1.5, fill='close', only=None):
    ds = sorted(d); n = len(ds); a = np.array([d[x][1:] for x in ds], float); O, H, L, C, A = a.T
    r = np.r_[0, A[1:] / A[:-1] - 1]; f = A / C; ro = np.r_[(O * f)[1:] / A[:-1] - 1, 0]   # ro[i]: close i -> open i+1
    irx = RAW['IRX']; rf = np.zeros(n); last = 0
    for i, x in enumerate(ds): last = irx[x][4] if x in irx else last; rf[i] = last / 100 / 252
    au = av = 0; rs = np.zeros(n); dc = np.diff(C, prepend=C[0])
    for i in range(n): au += (max(dc[i], 0) - au) / 2; av += (max(-dc[i], 0) - av) / 2; rs[i] = 100 * au / (au + av) if au + av else 50
    ib = (C - L) / np.where(H > L, H - L, 1); up = np.r_[False, C[1:] > H[:-1]]; ST = 260
    m = np.convolve(C, np.ones(175) / 175)[:n]; T = np.zeros(n, bool); on = False
    for i in range(175, n): on = True if C[i] > m[i] * 1.02 else False if C[i] < m[i] * .98 else on; T[i] = on
    v = np.array([np.std(r[max(1, i - 9):i + 1]) * 252 ** .5 for i in range(n)]); ON = T & (v < .4)
    def pos(e):
        o = np.zeros(n); p = False; h = 0
        for i in range(ST, n):
            if p:
                h += 1
                if up[i] or h >= 10: p = False
            if not p and e[i]: p = True; h = 0
            o[i] = p
        return o
    P = [pos(rs < 10), pos(rs < 25), pos(ib < .2)]; ens = sum(P) / 3
    lev = np.clip((1 - w) * ens * np.where(T, lu, ld) + w * 2 * ON, 0, 2); lev[:ST] = 0
    if fill == 'open':                                       # overnight part earned with yesterday's weight
        prev = np.r_[0, lev[:-1]]; gross = np.r_[0, (prev * ro)[:-1] + lev[:-1] * ((1 + r[1:]) / (1 + ro[:-1]) - 1)]
    else: gross = np.r_[0, lev[:-1]] * r
    x = np.r_[0, lev[:-1]]; rf1 = np.r_[0, rf[:-1]]
    res = gross + (1 - x) * rf1 - x / 2 * .0145 / 252 - (1 - x / 2) * .001 / 252 - np.r_[0, np.abs(np.diff(lev, prepend=0))[:-1]] / 2 * cost
    return np.array(ds)[ST:], res[ST:], r[ST:], lev[ST:], P
def side(s, r):
    ls, lr = np.cumsum(np.log1p(s)), np.cumsum(np.log1p(r)); a = np.exp(ls[W:] - ls[:-W]) - 1; b = np.exp(lr[W:] - lr[:-W]) - 1; return a, b, abs(b) <= .05
def st(r): e = np.cumprod(1 + r); return 100 * (e[-1] ** (252 / len(e)) - 1), 100 * (e / np.maximum.accumulate(e) - 1).min()
if __name__ == '__main__':
    Q = RAW['QQQ']; print('%-22s %-15s %-15s %s' % ('QQQ variants', 'strat CAGR/DD', 'hold CAGR/DD', 'flat windows: strat vs hold, beat%'))
    def line(k, *z):
        _, s, r, *_ = z; a, b, m = side(s, r); print('%-22s %+6.1f %6.1f   %+6.1f %6.1f   %+5.1f vs %+5.1f  %3.0f%%' % (k, *st(s), *st(r), 100 * a[m].mean(), 100 * b[m].mean(), 100 * (a[m] > b[m]).mean())); return 100 * (a[m].mean() - b[m].mean())
    line('base', *run(Q)); line('fill next open', *run(Q, fill='open')); line("cost 0.05% (one leg only)", *run(Q, .0005)); line('cost 0.20%', *run(Q, .002))
    ds, s, r, lev, P = run(Q); a, b, m = side(s, r); picks = []; i = 0
    while i < len(m):
        if m[i]: picks.append(i); i += W
        else: i += 1
    print('non-overlapping flat 6-month periods:', len(picks), 'beat QQQ in', sum(a[j] > b[j] for j in picks)); D = lambda x: str(datetime.date.fromordinal(719163 + int(x)))
    print('  ' + ', '.join('%s %+.0f/%+.0f' % (D(ds[j])[:7], 100 * a[j], 100 * b[j]) for j in picks))
    Y = np.array([int(D(x)[:4]) for x in ds]); print('by year strat/QQQ:', ' '.join('%d:%+.0f/%+.0f' % (y % 100, 100 * (np.prod(1 + s[Y == y]) - 1), 100 * (np.prod(1 + r[Y == y]) - 1)) for y in range(2000, 2027)))
    C = np.array([Q[x][4] for x in sorted(Q)])
    for nme, p in zip(('RSI2<10', 'RSI2<25', 'IBS<.2'), P):
        e = np.where(np.diff(p, prepend=0) == 1)[0]; x = np.where(np.diff(p, prepend=0) == -1)[0]; k = min(len(e), len(x)); g = C[x[:k]] / C[e[:k]] - 1; print('  dip trades %s: %d, win %.0f%%, avg %+.2f%%' % (nme, k, 100 * (g > 0).mean(), 100 * g.mean()))
    print('--- same rules, untouched, on other markets (synthetic 2x)')
    with ThreadPoolExecutor(6) as ex: M = list(ex.map(get, MK))
    diff = [line(k, *run(v)) for k, v in M]; print('markets where it beat holding in flat periods: %d of %d, average edge %+.1f%% per 6 months' % (sum(x > 0 for x in diff), len(diff), np.mean(diff)))
