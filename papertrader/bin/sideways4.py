"""Blends: w x trend sleeve (C3 core) + (1-w) x dip sleeve on the Nasdaq funds; robustness of the dip sleeve."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sideways_lib import *
T = trend(); up = np.r_[False, C[1:] > H[:-1]]; s5 = sma(C, 5); s200 = sma(C, 200)
def pos(entry, exit_, maxh=10, elig=None):
    o = np.zeros(n, bool); p = False; h = 0
    for i in range(ST, n):
        if p:
            h += 1
            if exit_[i] or h >= maxh: p = False
        if not p and entry[i] and (elig is None or elig[i]): p = True; h = 0
        o[i] = p
    return o
def combo(w, d, lu=2, ld=1, lag=0, core=ON):
    """w in the trend sleeve; 1-w in the dip sleeve holding lu x QQQ in an uptrend, ld x in a downtrend"""
    lev = np.where(T, lu, ld) * d * 1.0; l2 = np.maximum(lev - 1, 0); l1 = np.where(lev > 1, 2 - lev, lev)
    q = (1 - w) * l1; l = (1 - w) * l2
    if lag: q, l = np.r_[0, q[:-1]], np.r_[0, l[:-1]]
    return sim({'QLD': w * core * 1.0 + l, 'QQQ': q})
if __name__ == '__main__':
    head(); rep('QQQ', RET['QQQ']); rep('C3 core', C3)
    D = {'RSI2<10': pos(RSI2 < 10, up), 'RSI2<25': pos(RSI2 < 25, up), 'IBS<.2': pos(ibs < .2, up)}
    for dn, d in D.items():
        for lu, ld in ((2, 1), (2, 2), (2, 0), (1, 1)):
            print('--- dip %s, %gx in uptrend / %gx in downtrend, invested %d%% of days' % (dn, lu, ld, 100 * d[ST:].mean()))
            for w in (.75, .5, .25, 0): rep('  %d%% trend / %d%% dips' % (100 * w, 100 - 100 * w), combo(w, d, lu, ld))
    print('=== robustness of 50/50, 2x/1x'); 
    for th in (5, 10, 15, 20, 25, 30):
        for xn, x in (('prevH', up), ('SMA5', C > s5), ('RSI>70', RSI2 > 70)): rep('  RSI2<%d exit %s' % (th, xn), combo(.5, pos(RSI2 < th, x)))
    for mh in (3, 5, 15): rep('  RSI2<25 prevH max hold %d' % mh, combo(.5, pos(RSI2 < 25, up, mh)))
    rep('  RSI2<25 prevH, filled 1 day late', combo(.5, D['RSI2<25'], lag=1)); rep('  RSI2<10 prevH, filled 1 day late', combo(.5, D['RSI2<10'], lag=1))
