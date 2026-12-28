"""Same monthly score, but with the live holding method (exposure/2 in QLD, rest T-bills), using rising1.net. Also: odds over several months, and the last 12 months."""
from monthly2 import *
import datetime
if __name__ == '__main__':
    for b in (.6, 1.1, 1.2, 1.3, 1.4, 1.5): row('QLD+T-bills %.1fx' % b, net(f, tgt(f, b)))
    for b in (.6, 1.3):
        s = net(f, tgt(f, b)); print('%.1fx' % b)
        for nm, a, e in SP:
            x, q, p = (months(z, a, e) for z in (s, R, SPY)); o = []
            for k in (1, 3, 6, 12):
                g = lambda z: np.array([np.prod(1 + z[i:i + k]) for i in range(len(z) - k + 1)]); o.append('%dm %.0f%%/%.0f%%' % (k, 100 * (g(x) > g(q)).mean(), 100 * (g(x) > np.maximum(g(q), g(p))).mean()))
            print('  %-7s ahead of QQQ / of the better of both over: %s' % (nm, '  '.join(o)))
        k = np.unique(mon)[-13:-1]; z = [[np.prod(1 + v[mon == j]) - 1 for v in (s, R, SPY)] for j in k]
        print('  last 12 full months to %d-%02d:' % (k[-1] // 12, k[-1] % 12 + 1), ' '.join('%+.1f/%+.1f/%+.1f' % tuple(100 * y for y in v) for v in z)); print('  compounded: %+.1f / %+.1f / %+.1f' % tuple(100 * (np.prod([1 + v[j] for v in z]) - 1) for j in range(3)), '| beat QQQ in %d, both in %d' % (sum(v[0] > v[1] for v in z), sum(v[0] > max(v[1:]) for v in z)))
        x, q = months(s, 2013, 3000), months(R, 2013, 3000); d = x - q; print('  2013-now: average lead in months ahead %+.2f, in months behind %+.2f; ahead by 2+ points in %.0f%%' % (100 * d[d > 0].mean(), 100 * d[d < 0].mean(), 100 * (d > .02).mean()))
