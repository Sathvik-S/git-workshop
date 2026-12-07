"""Index-beating candidates over 10y of daily bars (data/daily10). Same window as portsim (from SPY bar 200).
All signals use the close of day t; trades happen at the close of day t (MOC). Costs 0.05%/side on switches.
Cash earns 3%/yr; borrowing (for 2x) costs 5%/yr extra on the borrowed half plus 0.9%/yr fund-like drag.
"""
import os, sys, json, datetime
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'daily10')
COST = 0.0005


def load(s):
    a = np.array(json.load(open(os.path.join(D, s + '.json'))), dtype=float)
    return {int(t): c for t, c in zip(a[:, 0], a[:, 4])}


spy = np.array(json.load(open(os.path.join(D, 'SPY.json'))), dtype=float)
days = [int(t) for t in spy[:, 0]]
start = 200
Q = load('QQQ'); S = load('SPY')
qc = np.array([Q.get(d, np.nan) for d in days]); sc = np.array([S[d] for d in days])
for i in range(1, len(qc)):
    if np.isnan(qc[i]): qc[i] = qc[i - 1]


def sma(x, n):
    o = np.full_like(x, np.nan); cs = np.cumsum(np.insert(x, 0, 0)); o[n - 1:] = (cs[n:] - cs[:-n]) / n; return o


def report(name, eq):
    eq = np.asarray(eq); yrs = (len(eq) - 1) / 252
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    yr = {}
    for d, e in zip(days[start:], eq):
        y = datetime.datetime.utcfromtimestamp(d).year; yr.setdefault(y, [e, e]); yr[y][1] = e
    ys = ' '.join('%d:%+.0f' % (y % 100, 100 * (v[1] / v[0] - 1)) for y, v in sorted(yr.items()))
    print('%-34s %+6.1f%%/yr  maxDD %6.1f%%  | %s' % (name, 100 * ((eq[-1] / eq[0]) ** (1 / yrs) - 1), 100 * dd, ys))


def run_switch(sig, lev=1.0, asset=qc):
    """sig[i] True -> hold asset at lev from close i to close i+1, else cash."""
    eq = [1.0]; pos = False
    for i in range(start, len(days) - 1):
        r = asset[i + 1] / asset[i] - 1
        e = eq[-1]
        if sig[i] != pos:
            e *= 1 - COST * lev; pos = sig[i]
        if pos:
            e *= 1 + lev * r - (lev - 1) * 0.05 / 252 - (0.009 / 252 if lev > 1 else 0)
        else:
            e *= 1 + 0.03 / 252
        eq.append(e)
    return eq


if __name__ == '__main__':
    report('SPY buy & hold', sc[start:] / sc[start])
    report('QQQ buy & hold', qc[start:] / qc[start])
    q200 = qc > sma(qc, 200); q100 = qc > sma(qc, 100); s200 = sc > sma(sc, 200)
    report('QQQ when QQQ>200d else cash', run_switch(q200))
    report('QQQ when QQQ>100d else cash', run_switch(q100))
    report('2x QQQ when QQQ>200d else cash', run_switch(q200, 2))
    report('2x QQQ when QQQ>100d else cash', run_switch(q100, 2))
    report('2x QQQ always', run_switch(np.ones(len(qc), bool), 2))
    # momentum rotation: top N stocks by 126d return (skip last 5d), above 200d, monthly; only when SPY > 200d
    syms = [f[:-5] for f in os.listdir(D) if f[:-5] not in ('SPY', 'QQQ', 'DIA', 'IWM', 'GLD', 'SLV', 'TLT') and not f.startswith('XL')]
    C = {}
    for s in syms:
        m = load(s); C[s] = np.array([m.get(d, np.nan) for d in days])
    for N in (10, 20):
        eq = [1.0]; hold = []
        for i in range(start, len(days) - 1):
            e = eq[-1]
            if (i - start) % 21 == 0:
                new = []
                if s200[i]:
                    sc_ = []
                    for s, c in C.items():
                        if i >= 252 and not np.isnan(c[i - 126]) and not np.isnan(c[i]) and c[i] > np.nanmean(c[i - 199:i + 1]):
                            sc_.append((c[i - 5] / c[i - 126] - 1, s))
                    new = [s for _, s in sorted(sc_, reverse=True)[:N]]
                turn = len(set(new) ^ set(hold)) / max(N, 1) / 2
                e *= 1 - 2 * COST * turn; hold = new
            if hold:
                rs = [C[s][i + 1] / C[s][i] - 1 for s in hold if not np.isnan(C[s][i + 1]) and not np.isnan(C[s][i])]
                e *= 1 + (np.mean(rs) if rs else 0)
            else:
                e *= 1 + 0.03 / 252
            eq.append(e)
        report('Top-%d momentum stocks (SPY>200d)' % N, eq)
