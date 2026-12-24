"""Shared test bench for the 'beat QQQ in sideways markets too' research. Full history 1999-2026, dividends included,
real T-bill rates for cash, 0.05%/side cost. A weight decided at close i earns the return from close i to close i+1.
Sideways = a 6-month (126-day) window in which QQQ ended within +/-5% of where it began (only knowable afterwards)."""
import os, json, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = 126; COST = 0.0005
def load(s): return {int(r[0]) // 86400: r for r in json.load(open(os.path.join(ROOT, 'data', 'max', s + '.json')))}
RAW = {s: load(s) for s in ('QQQ', 'QLD', 'SPY', 'GLD', 'TLT', 'IEF', 'IRX', 'VIX', 'XLU', 'XLP', 'XLV', 'XLE', 'XLK', 'XLF', 'XLI', 'XLB', 'XLY')}
days = sorted(set(RAW['QQQ']) & set(RAW['SPY'])); n = len(days); yr = np.array([1970 + d / 365.2425 for d in days])
def col(s, k):
    o = np.full(n, np.nan)
    for i, d in enumerate(days):
        r = RAW[s].get(d); o[i] = r[k] if r else (o[i - 1] if i else np.nan)
    return o
def ret(a): return np.r_[0, a[1:] / a[:-1] - 1]
C, H, L, O = (col('QQQ', k) for k in (4, 2, 3, 1))          # price-only closes for signals, like live
RET = {s: np.nan_to_num(ret(col(s, 5))) for s in RAW if s not in ('IRX', 'VIX')}
HAS = {s: ~np.isnan(col(s, 5)) for s in RAW}
rf = np.nan_to_num(col('IRX', 4)) / 100 / 252; vix = col('VIX', 4)
cash = np.r_[0, rf[:-1]] - 0.0010 / 252
syn = 2 * RET['QQQ'] - np.r_[0, rf[:-1]] - 0.0145 / 252      # synthetic 2x fund before QLD existed
q0 = min(i for i, d in enumerate(days) if d in RAW['QLD']) + 1
RET['QLD'] = np.where(np.arange(n) >= q0, RET['QLD'], syn); RET['CASH'] = cash
def sma(a, k):
    cs = np.cumsum(np.r_[0, a]); o = np.full(n, np.nan); o[k - 1:] = (cs[k:] - cs[:-k]) / k; return o
def rvol(k):
    o = np.full(n, np.nan); r = RET['QQQ']
    for i in range(k, n): o[i] = np.std(r[i - k + 1:i + 1]) * np.sqrt(252)
    return o
def rsi(k):
    d = np.diff(C, prepend=C[0]); u = np.maximum(d, 0); v = np.maximum(-d, 0); au = av = 0; o = np.zeros(n)
    for i in range(n): au += (u[i] - au) / k; av += (v[i] - av) / k; o[i] = 100 * au / (au + av) if au + av else 50
    return o
def trend(k=175, b=0.02, c=C):
    m = sma(c, k); on = False; o = np.zeros(n, bool)
    for i in range(k, n):
        if c[i] > m[i] * (1 + b): on = True
        elif c[i] < m[i] * (1 - b): on = False
        o[i] = on
    return o
ibs = (C - L) / np.where(H > L, H - L, 1); V10 = rvol(10); V20 = rvol(20); RSI2 = rsi(2)
ON = trend() & (V10 < 0.40); ST = 260
def sim(w):
    """w: dict sym -> weight array; the rest is T-bills. Returns daily net returns."""
    tot = sum(w.values()); r = (1 - np.r_[0, tot[:-1]]) * cash; turn = np.zeros(n)
    for s, x in w.items():
        r = r + np.r_[0, x[:-1]] * RET[s]; turn += np.abs(np.diff(x, prepend=0))
    return r - np.r_[0, turn[:-1]] * COST
def stats(r, a, b):
    e = np.cumprod(1 + r[a:b]); y = (b - a) / 252
    return 100 * (e[-1] ** (1 / y) - 1), 100 * (e / np.maximum.accumulate(np.r_[1, e])[1:] - 1).min()
def windows(r, a, b):
    l = np.cumsum(np.log1p(r)); ql = np.cumsum(np.log1p(RET['QQQ'])); i = np.arange(a, b - W)
    s = np.exp(l[i + W] - l[i]) - 1; q = np.exp(ql[i + W] - ql[i]) - 1; o = []
    for m in (q < -.05, abs(q) <= .05, q > .05): o.append((100 * (s[m]).mean(), 100 * q[m].mean(), 100 * (s[m] > q[m]).mean(), m.sum()) if m.any() else (0, 0, 0, 0))
    return o
MID = int(np.searchsorted(yr, 2013)); END = n - 1
SPANS = (('99-12', ST, MID), ('13-26', MID, END), ('all', ST, END))
def head(): print('%-44s %s' % ('', ' | '.join('%-34s' % (k + ' CAGR   DD  side6m beat%') for k, *_ in SPANS)))
def rep(name, r):
    o = []
    for k, a, b in SPANS:
        c, d = stats(r, a, b); w = windows(r, a, b); o.append('%+6.1f %6.1f  %+5.1f %4.0f%%' % (c, d, w[1][0], w[1][2]) + '  dn%+5.1f up%+5.1f' % (w[0][0], w[2][0]))
    print('%-44s %s' % (name, ' | '.join(o)))
C3 = sim({'QLD': ON * 1.0})
