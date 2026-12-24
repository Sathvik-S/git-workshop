import sys, os, datetime; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sideways_lib import *
dt = lambda i: str(datetime.date.fromordinal(719163 + days[i]))
def dds(r, a, b, k=6):
    e = np.cumprod(1 + r[a:b]); out = []; pk = 0; lo = 0
    for i in range(1, len(e)):
        if e[i] > e[pk]:
            if e[lo] / e[pk] - 1 < -.15: out.append((round(100 * (e[lo] / e[pk] - 1), 1), dt(a + pk), dt(a + lo), dt(a + i)))
            pk = lo = i
        elif e[i] < e[lo]: lo = i
    if e[lo] / e[pk] - 1 < -.15: out.append((round(100 * (e[lo] / e[pk] - 1), 1), dt(a + pk), dt(a + lo), 'open'))
    return sorted(out)[:k]
print('C3 core worst drops (peak, low, recovered)'); [print('  ', x) for x in dds(C3, ST, END)]
s17 = [i for i in range(n) if dt(i) >= '2017-10-01'][0]; print('C3 core on the weekly.sh window (from ~Oct 2017):', stats(C3, s17, END), 'QQQ', stats(RET['QQQ'], s17, END))
print('C3 100%% core, by calendar year vs QQQ:'); Y = np.array([int(dt(i)[:4]) for i in range(n)])
for y in range(2000, 2027):
    j = np.where(Y == y)[0]; f = lambda r: 100 * (np.prod(1 + r[j]) - 1); print('  %d C3 %+6.1f QQQ %+6.1f' % (y, f(C3), f(RET['QQQ'])), end='\n' if y % 3 == 2 else ' ')
