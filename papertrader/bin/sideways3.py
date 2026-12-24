"""Families that could beat QQQ in flat markets: (A) dip-buy overlay on a QQQ base, (B) leverage only when calm, (C) diversifiers."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sideways_lib import *
T = trend(); up = np.r_[False, C[1:] > H[:-1]]; F = lambda b: np.asarray(b, float)
def pos(entry, exit_, maxh=10):
    o = np.zeros(n, bool); p = False; h = 0
    for i in range(ST, n):
        if p:
            h += 1
            if exit_[i] or h >= maxh: p = False
        if not p and entry[i]: p = True; h = 0
        o[i] = p
    return o
def mix(x):            # total exposure x (0..2) -> QQQ + QLD legs, no borrowing
    x = np.clip(x, 0, 2); x = np.where(np.arange(n) < ST, 0, x); l = np.maximum(x - 1, 0); return sim({'QLD': l, 'QQQ': np.where(x > 1, 1 - l, x)})
head(); rep('QQQ', RET['QQQ']); rep('C3 core', C3)
dips = {'IBS<.2/prevH': pos(ibs < .2, up), 'RSI2<25/prevH': pos(RSI2 < 25, up), 'RSI2<10/prevH': pos(RSI2 < 10, up)}
print('--- A: base exposure by trend (up,down) + dip boost (up,down)')
for dn, d in dips.items():
    for bu, bd, au, ad in ((1, 0, 1, 1), (1, .5, 1, .5), (1, 1, 1, 1), (1, 0, 1, .5), (1, 0, 1, 0), (0, 0, 2, 1), (0, 0, 1, 1), (1.5, 0, .5, 1)):
        rep('%s base %.1f/%.1f dip +%.1f/+%.1f' % (dn, bu, bd, au, ad), mix(np.where(T, bu + au * d, bd + ad * d)))
print('--- B: vol-scaled leverage, trend on')
for tv in (.15, .20, .25, .30): rep('exposure = %.0f%%/vol20, trend only' % (100 * tv), mix(np.where(T, np.minimum(2, tv / np.nan_to_num(V20, nan=9)), 0)))
for tv in (.15, .20, .25): rep('exposure = %.0f%%/vol20, always' % (100 * tv), mix(np.minimum(2, tv / np.nan_to_num(V20, nan=9))))
