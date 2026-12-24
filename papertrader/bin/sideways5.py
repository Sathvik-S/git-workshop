"""Finalists: dip ENSEMBLE (average of 3 rules, no best-pick) + trend sleeve, optional gold for idle money."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sideways4 import *
g = np.where(HAS['GLD'], col('GLD', 4), np.nan); gi = np.where(HAS['GLD'])[0][0]
gon = np.zeros(n, bool); on = False
for i in range(gi + 175, n):
    m = g[i - 174:i + 1].mean(); on = True if g[i] > m * 1.02 else False if g[i] < m * .98 else on; gon[i] = on
ENS = (pos(RSI2 < 10, up) * 1. + pos(RSI2 < 25, up) + pos(ibs < .2, up)) / 3
def final(w, lu, ld, gold=0., vmax=9., core=None):
    """dip money first, then the trend sleeve; total exposure capped at 2x; gold only from idle cash"""
    d = ENS * np.where(np.nan_to_num(V10) < vmax, 1, 0)
    lev = np.clip((1 - w) * d * np.where(T, lu, ld) + w * 2 * (ON if core is None else core), 0, 2)
    lev[:ST] = 0; l = np.maximum(lev - 1, 0); q = np.where(lev > 1, 1 - l, lev)
    # hold as much as possible through QLD so that idle money is free: lev x exposure = lev/2 in QLD
    ql = lev / 2; idle = 1 - ql
    return sim({'QLD': ql, 'GLD': np.minimum(idle, 1) * gold * gon}), lev
if __name__ == '__main__':
    head(); rep('QQQ', RET['QQQ']); rep('C3 core', C3)
    for gold in (0, .5):
        for lu, ld in ((2, 1), (2, 1.5), (2, 2)):
            print('--- up %gx / down %gx, gold share of idle money %g' % (lu, ld, gold))
            for w in (.5, .4, .3, .25, .2, 0): rep('  %d%% trend / %d%% dips' % (100 * w, 100 - 100 * w), final(w, lu, ld, gold)[0])
    print('--- crash guard on dips (no dip buys when 10d vol above x), w=.3, 2/1.5, no gold')
    for v in (.4, .5, .6, .8): rep('  vol10 < %d%%' % (100 * v), final(.3, 2, 1.5, 0, v)[0])
