"""Extended-hours research for B1 (60 days of 5m bars incl. pre-market 4:00-9:30 and after-hours 16:00-20:00 ET).
For every B1 signal (no slot limit) whose life falls inside the 5m window, compare:
  base   : B1 exits on daily bars (stop 3xATR on the day's low, RSI2 > 70 at the close, 10 days)
  ext(g) : same, plus a take-profit limit at entry*(1+g) that can fill in the after-hours of the entry day
           and in each later pre-market / after-hours session (sell when a 5m bar's high reaches it)
Also reports the drift from the 16:00 close to later after-hours prices on signal days (is a cheaper
after-hours entry available?).
"""
import os, sys, json, datetime
from zoneinfo import ZoneInfo
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_daily import load, prep, sma, COST

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NY = ZoneInfo('America/New_York')
EXT = os.path.join(ROOT, 'data', 'ext')
CONS = os.environ.get('CONS') == '1'  # extended-hours fill needs a 5m bar CLOSE at the target (not just a high), and none in 16:00-16:05
HI = 3 if CONS else 1


def et(ts):
    return datetime.datetime.fromtimestamp(ts, NY)


def sessions(sym):
    """date -> dict(pre=[(hhmm,h,l,c)], post=[...])"""
    f = os.path.join(EXT, sym + '.json')
    if not os.path.exists(f):
        return {}
    out = {}
    for t, o, h, l, c, v in json.load(open(f)):
        d = et(t); hm = d.hour * 100 + d.minute
        k = 'pre' if hm < 930 else 'post' if hm >= 1600 else None
        if k:
            out.setdefault(d.date(), {'pre': [], 'post': []})[k].append((hm, h, l, c))
    return out


def main():
    data = load()
    gs = (0.005, 0.01, 0.015, 0.02, 0.03)
    res = {k: [] for k in ['base'] + ['g%.3f' % g for g in gs]}
    drift = {1630: [], 1800: [], 1955: []}
    first = None
    for s, a in data.items():
        if s in ('SPY', 'QQQ', 'DIA', 'IWM', 'GLD', 'SLV', 'TLT') or s.startswith('XL'):
            continue
        S = sessions(s)
        if not S:
            continue
        d0 = min(S); first = d0 if first is None else min(first, d0)
        P = prep(a, np.ones(len(a), bool)); c = P['c']
        dates = [et(t).date() for t in P['ts']]
        n = len(c)
        for i in range(200, n - 1):
            if dates[i] < d0:
                continue
            if not (P['dv'][i] > 2e7 and c[i] > 10 and c[i] > P['s200'][i] and c[i] < c[i - 1] and P['ibs'][i] < 0.1):
                continue
            e = c[i]; stop = e - 3 * P['atr'][i]
            post0 = S.get(dates[i], {}).get('post', [])
            for hm in drift:
                px = [x[3] for x in post0 if x[0] <= hm]
                if px:
                    drift[hm].append(px[-1] / e - 1)
            # simulate each variant
            for k in res:
                g = None if k == 'base' else float(k[1:])
                x = None; j = i; reason = None
                if g and post0 and max((b[HI] for b in post0 if not CONS or b[0] >= 1605), default=0) >= e * (1 + g):
                    x, reason = e * (1 + g), 'ah0'
                j = i + 1
                while x is None and j < n:
                    sj = S.get(dates[j], {})
                    if g and any(b[HI] >= e * (1 + g) for b in sj.get('pre', [])):
                        # if the pre-market opens above the target, the limit fills at that first price
                        x = max(e * (1 + g), sj['pre'][0][3] if sj['pre'][0][HI] >= e * (1 + g) and sj['pre'][0][0] < 405 else e * (1 + g)); reason = 'pre'
                        break
                    if P['l'][j] <= stop:
                        x, reason = min(P['o'][j], stop), 'stop'; break
                    if g and P['h'][j] >= e * (1 + g):
                        x, reason = max(P['o'][j], e * (1 + g)), 'rth'; break
                    if P['r2'][j] > 70:
                        x, reason = c[j], 'rsi'; break
                    if j - i >= 10:
                        x, reason = c[j], 'time'; break
                    if g and any(b[HI] >= e * (1 + g) for b in sj.get('post', [])):
                        x, reason = e * (1 + g), 'ah'; break
                    j += 1
                if x is None or dates[min(j, n - 1)] > max(S):
                    continue
                res[k].append((dates[i], x / e - 1 - 2 * COST, reason))
    print('5m window starts', first)
    for k, r in res.items():
        if not r:
            continue
        a = np.array([x[1] for x in r]); mid = sorted(x[0] for x in r)[len(r) // 2]
        h1 = np.array([x[1] for x in r if x[0] < mid]); h2 = np.array([x[1] for x in r if x[0] >= mid])
        rs = {}
        for x in r:
            rs[x[2]] = rs.get(x[2], 0) + 1
        g = a[a > 0].sum(); b = -a[a <= 0].sum()
        print('%-7s n%4d win %4.1f%% avg %+.2f%% pf %.2f | H1 win %.0f%% avg %+.2f%% | H2 win %.0f%% avg %+.2f%% | exits %s' % (
            k, len(a), 100 * (a > 0).mean(), 100 * a.mean(), g / b if b else 99, 100 * (h1 > 0).mean(), 100 * h1.mean(),
            100 * (h2 > 0).mean(), 100 * h2.mean(), rs))
    for hm, v in drift.items():
        if v:
            v = np.array(v)
            print('after-hours drift from close to %d: n%d mean %+.2f%% median %+.2f%% share below close %.0f%%' % (
                hm, len(v), 100 * v.mean(), 100 * np.median(v), 100 * (v < 0).mean()))


if __name__ == '__main__':
    main()
