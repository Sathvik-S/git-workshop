import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sideways_lib import *
k = np.arange(n) >= q0; print('synthetic vs real QLD since 2006: corr %.4f, yearly %.1f%% vs %.1f%%' % (np.corrcoef(syn[k], RET['QLD'][k])[0, 1], stats(syn, q0, END)[0], stats(RET['QLD'], q0, END)[0]))
for a, b, l in ((ST, MID, '99-12'), (MID, END, '13-26')):
    w = windows(RET['QQQ'], a, b); print(l, 'share of 6m windows down/side/up:', [round(100 * x[3] / (b - a - W)) for x in w])
head(); rep('QQQ', RET['QQQ']); rep('SPY', RET['SPY']); rep('T-bills only', cash); rep('C3 core (QLD / T-bills)', C3); rep('  same but 1x QQQ', sim({'QQQ': ON * 1.0})); rep('  80% QLD, 20% T-bills', sim({'QLD': ON * .8}))
def mr(entry, exit_, elig, maxh=10):
    o = np.zeros(n, bool); p = False; h = 0
    for i in range(ST, n):
        if p:
            h += 1
            if exit_[i] or h >= maxh: p = False
        if not p and entry[i] and elig[i]: p = True; h = 0
        o[i] = p
    return o
off = ~ON; up = np.r_[False, C[1:] > H[:-1]]; s5 = sma(C, 5); m = sma(C, 175); s200 = sma(C, 200)
near = off & (C > m * .90)          # only mildly below trend: choppy rather than crashing
calm = off & (V20 < .35)
E = {'IBS<.2': ibs < .2, 'RSI2<10': RSI2 < 10, 'RSI2<25': RSI2 < 25}; X = {'RSI2>70': RSI2 > 70, 'C>SMA5': C > s5, 'C>prevH': up}
print('--- dip buying on QQQ (1x) only while C3 is out of the market')
for en, e in E.items():
    for xn, x in X.items():
        for gn, g in (('any', off), ('near', near), ('calm', calm)):
            p = mr(e, x, g); rep('C3 + %s exit %s [%s] %d%%d' % (en, xn, gn, 100 * p[ST:].mean()), sim({'QLD': ON * 1., 'QQQ': (p & off) * 1.}))
