"""Weekly check: C7 (live) vs C5 vs C4 vs C3 core vs QQQ vs SPY over several spans, and by type of market (6-month windows)."""
import sys, os, warnings; warnings.filterwarnings('ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sideways6 import run, RAW, W
import numpy as np, sideways_lib as S
from rising2 import feat, net, ride, live
ds, s, r, lev, _ = run(RAW['QQQ']); i3 = {d: x for d, x in zip(S.days, S.C3)}; isp = {d: x for d, x in zip(S.days, S.RET['SPY'])}
F = feat(RAW['QQQ']); R = {'C7 (live)': net(F, live()(F))[260:], 'C6': net(F, ride(1.3)(F))[260:], 'C5': net(F, ride(.6)(F))[260:], 'C4': s, 'C3 core': np.array([i3.get(d, 0) for d in ds]), 'QQQ': r, 'SPY': np.array([isp.get(d, 0) for d in ds])}
yr = 1970 + ds / 365.2425
def st(x): e = np.cumprod(1 + x); return 100 * (e[-1] ** (252 / len(e)) - 1), 100 * (e / np.maximum.accumulate(np.r_[1, e])[1:] - 1).min()
for nm, a, b in (('since 2000', 0, 3000), ('2000-2012', 0, 2013), ('2013-now', 2013, 3000), ('last 10y', yr[-1] - 10, 3000), ('last 5y', yr[-1] - 5, 3000), ('last 3y', yr[-1] - 3, 3000)):
    m = (yr >= a) & (yr < b); print('%-11s' % nm, ' | '.join('%s %+5.1f DD %5.1f' % (k, *st(x[m])) for k, x in R.items()))
for nm, a in (('since 2000', 0), ('last 10y', yr[-1] - 10)):
    m0 = yr[W:] >= a; w = {k: (np.exp(np.cumsum(np.log1p(x))[W:] - np.cumsum(np.log1p(x))[:-W]) - 1) for k, x in R.items()}; q = w['QQQ']
    for t, m in (('falling', q < -.05), ('flat', abs(q) <= .05), ('rising', q > .05)):
        m = m & m0; print('%-10s %-8s (%2.0f%% of the time)' % (nm, t, 100 * m.sum() / m0.sum()), ' | '.join('%s %+5.1f' % (k, 100 * x[m].mean()) for k, x in w.items()), '| C7 beats QQQ %.0f%%, C4 %.0f%%' % (100 * (w['C7 (live)'][m] > q[m]).mean(), 100 * (w['C4'][m] > q[m]).mean()))
