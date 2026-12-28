"""Safety check: the live engine's live signal must equal the backtest's exposure on the same QQQ history; then replay core_c4 trading with share rounding."""
import sys, os, json, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_daily as LD, sideways6 as B, rising2 as R2
Q = B.RAW['QQQ']; F = R2.feat(Q); lev = R2.ride(LD.CFG['c5_ride'])(F)[260:]; s = R2.net(F, R2.ride(LD.CFG['c5_ride'])(F))[260:]
a = np.array([[*Q[d][:5], 0] for d in sorted(Q)], float); x, f = LD.c4_signal(a)
print('full history: max exposure difference %.6f over %d days' % (np.abs(x[260:] - lev).max(), len(lev)))
k = 5 * 252; y, _ = LD.c4_signal(a[-k:]); print('live 5y window vs full history, last 2 years: max difference %.6f' % np.abs(y[-504:] - x[-504:]).max())
# share-level replay of core_c4 over the last 3 years, payouts included
QL = B.load('QLD'); dd = sorted(set(Q) & set(QL)); L = dict(cash=10000., core={}, positions={}); LD.log = lambda m: None; LD.month_mark = lambda *a: None; eqs = []; want = []
SG = {}; v = 100.; last = 0
for d in sorted(Q): last = B.RAW['IRX'][d][4] if d in B.RAW['IRX'] else last; v *= 1 + last / 100 / 252 - .001 / 252; SG[d] = v   # T-bill fund with interest
days = sorted(Q); pos = {d: i for i, d in enumerate(days)}; state = {}
def fake(sym, rng='1y'):
    i = state['i']; return (a[max(0, i - k + 1):i + 1] if sym == 'QQQ' else np.array([[0, 0, 0, 0, QL[days[i]][5] if sym == 'QLD' else SG[days[i]], 0]])), {}
LD.bars = fake
for d in dd[-756:]:
    state['i'] = pos[d]; px = LD.core_c4(L, str(d)); e = L['cash'] + sum(v * px[z] for z, v in L['core'].items()); eqs.append(e)
    assert L['cash'] >= -.01, L['cash']; want.append(L['core'].get('QLD', 0) * px['QLD'] / e - L['c4']['exposure'] / 2)
print('3y replay: end $%.0f, max gap between held and target QLD share %.3f, fund trades/yr %.0f' % (eqs[-1], np.abs(want).max(), len([z for z in L['core_log'] if z['sym'] == 'QLD']) / 3))
e = np.cumprod(1 + s[-756:]); print('   backtest same 3y (incl. T-bill interest and dividends): $%.0f' % (10000 * e[-1] / e[0]))
