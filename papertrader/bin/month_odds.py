"""Odds for the coming month from past stretches that began in today's state. Usage: month_odds.py [trading days] [gap low %] [gap high %]"""
from monthly2 import *
from rising2 import live
if __name__ == '__main__':
    K = int(sys.argv[1]) if len(sys.argv) > 1 else 19; lo, hi = (float(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((2, -6), (3, -1)))
    s = net(f, live()(f)); gap = 100 * (f['C'] / f['m'] - 1); L = [np.r_[0, np.cumsum(np.log1p(x))] for x in (s, R, SPY)]
    for nm, a in (('since 2000', 0), ('since 2013', 2013)):
        for lab, c in (('recovery: trend down but above 20 and 50-day, gap %g..%g%%, no dip on' % (lo, hi), ~T & (f['C'] > f['m20']) & (f['C'] > f['m50']) & (gap > lo) & (gap < hi) & (ens == 0)), ('trend down, gap %g..%g%%, no dip on' % (lo, hi), ~T & (gap > lo) & (gap < hi) & (ens == 0)), ('trend down, any', ~T), ('trend up and calm', calm)):
            i = np.array([j for j in range(ST, n - K) if c[j] and f['yr'][j] >= a]); x, q, p = (100 * np.expm1(z[i + 1 + K] - z[i + 1]) for z in L)
            ep = 1 + (np.diff(i) > K).sum(); P = lambda v: '/'.join('%+.1f' % y for y in np.percentile(v, (10, 25, 50, 75, 90)))
            print('%s | %s: %d starts, ~%d separate episodes\n   p10/25/50/75/90 us %s | QQQ %s | SPY %s\n   avg us %+.1f QQQ %+.1f SPY %+.1f | us>0 %.0f%% | beat QQQ %.0f%%, SPY %.0f%%, both %.0f%%' % (nm, lab, len(i), ep, P(x), P(q), P(p), x.mean(), q.mean(), p.mean(), 100 * (x > 0).mean(), 100 * (x > q).mean(), 100 * (x > p).mean(), 100 * (x > np.maximum(q, p)).mean()))
            for t, m in (('QQQ falls >3%', q < -3), ('QQQ -3..+3%', abs(q) <= 3), ('QQQ rises >3%', q > 3)): print('     %-14s %3.0f%% of the time: us %+.1f (mid half %+.1f..%+.1f) QQQ %+.1f SPY %+.1f, beat QQQ %.0f%%, both %.0f%%' % (t, 100 * m.mean(), x[m].mean(), *np.percentile(x[m], (25, 75)), q[m].mean(), p[m].mean(), 100 * (x[m] > q[m]).mean(), 100 * (x[m] > np.maximum(q[m], p[m])).mean()))
