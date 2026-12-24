"""C5 fills: at the close (live, 15:45) vs at the next morning's open."""
from rising2 import *
d = RAW['QQQ']; f = feat(d); a = np.array([d[x][1:] for x in f['ds']], float); O, C, A = a[:, 0], a[:, 3], a[:, 4]; R = f['r']
lev = ride(.6)(f); lev[:ST] = 0; ro = np.r_[0, (O * A / C)[1:] / A[:-1] - 1]; ri = (1 + R) / (1 + ro) - 1      # overnight, intraday
s0 = net(f, lev); l1 = np.r_[0, lev[:-1]]; l2 = np.r_[0, 0, lev[:-2]]; s1 = s0 - l1 * R + l2 * ro + l1 * ri
for k, s in (('fill at close', s0), ('fill next open', s1)): print('%-15s' % k, *['| %s %+.1f%%/yr DD %.0f, minus QQQ dn%+.1f flat%+.1f(%.0f%%) up%+.1f(%.0f%%)' % (n_, *st(s[m]), x[0][0], *x[1], *x[2]) for n_, m in (('2000-12', (f['yr'] < 2013) & (np.arange(len(R)) >= ST)), ('2013+', f['yr'] >= 2013)) for x in [reg(s[m], R[m])]])
