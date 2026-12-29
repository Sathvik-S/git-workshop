"""Fine grid around the simplest winner: hold b x QQQ in a calm uptrend (vol10<40%) whenever no dip is on. Then stress it."""
from rising1 import *
def ride(b, k=None, ld=1.5):
    return lambda f: np.maximum(f['ens'] * np.where(f['T'], 2, ld), b * (f['T'] & (f['v10'] < .4)))
def live(b=1.3, ld=1.5):
    """C7 (live since 2026-12-29): C6 plus the same ride in a downtrend once QQQ is back above both its 20-day and 50-day averages."""
    return lambda f: np.maximum(ride(b, ld=ld)(f), b * (~f['T'] & (f['v10'] < .4) & (f['C'] > f['m20']) & (f['C'] > f['m50'])))
if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex: F = list(ex.map(feat, [RAW['QQQ']] + [get(k)[1] for k in MK]))
    f, fs = F[0], F[1:]; R = f['r']; yrs = f['yr']; ok = np.arange(len(R)) >= ST
    for b in (.4, .5, .6, .7, .75, .8, .9, 1.): print(show('ride %.2fx' % b, f, ride(b)) + other(fs, ride(b)))
    print('--- downtrend dip size, ride 0.75x'); [print(show('  size %.1f' % l, f, ride(.75, ld=l)) + other(fs, ride(.75, ld=l))) for l in (1, 1.25, 2)]
    print('--- stress, ride 0.6 / 0.75')
    for b in (.6, .75):
        fn = ride(b); print(show('  %.2fx, signal acted on 1 day late' % b, f, lambda f: np.r_[0, fn(f)[:-1]]))
        for c in (.0005, .002):
            s = net(f, fn(f), c); m = ok; x = reg(s[m], R[m]); print('  %.2fx cost %.2f%%/side: %+.1f%%/yr DD %.0f%%, all years: dn%+.1f flat%+.1f(%.0f%%) up%+.1f(%.0f%%)' % (b, 100 * c, *st(s[m]), x[0][0], *x[1], *x[2]))
    for b in (.6, .75):
        s = net(f, ride(b)(f)); print('ride %.2f' % b)
        for l, a in (('since 2000', 0), ('last 10y', yrs[-1] - 10), ('last 5y', yrs[-1] - 5), ('last 3y', yrs[-1] - 3)):
            m = ok & (yrs >= a); x = reg(s[m], R[m]); print('  %-10s %+.1f%%/yr DD %.1f | QQQ %+.1f DD %.1f | minus QQQ: dn%+.1f(%.0f%%) flat%+.1f(%.0f%%) up%+.1f(%.0f%%)' % (l, *st(s[m]), *st(R[m]), *x[0], *x[1], *x[2]))
        Y = np.floor(yrs + .001).astype(int); print('  years:', ' '.join('%02d:%+.0f/%+.0f' % (y % 100, 100 * (np.prod(1 + s[Y == y]) - 1), 100 * (np.prod(1 + R[Y == y]) - 1)) for y in range(2001, 2027)))
