"""Live paper engine for strategy C1 = 80% core (QLD 2x Nasdaq while QQQ is in an uptrend, else SGOV T-bills)
+ 20% satellite B2 (daily IBS pullback in strong stocks + take-profit in every session).
LOCAL PAPER LEDGER ONLY. Never sends a broker order.

usage:
  live_daily.py run      # once per trading day at ~15:45 ET: take-profits, stops, exits, then entries at the current price
  live_daily.py check    # extended-hours take-profit check (run ~20:05 and ~09:25 ET; also runs inside 'run')
  live_daily.py status   # mark open positions to market and print the summary tables
  live_daily.py summary  # summary tables without fetching prices

Rules (C1 since 2026-12-07: 80% core QLD/SGOV on the QQQ trend + 20% B2 satellite; see trader/PLAYBOOK.md):
  universe: trader/universe.txt (ETFs excluded), price > $10, 20-day avg dollar volume > $20M
  setup:    close > 200-day SMA, today's close < yesterday's close, IBS = (C-L)/(H-L) < 0.10
  rank:     strongest 60-day momentum first; fill free slots (max 6 open), size = equity / 6
  exits:    take-profit limit at entry x 1.015, live in every session (after-hours, overnight, pre-market:
            filled when a 5m bar CLOSES at/above it; regular hours: when the day's high reaches it);
            stop at entry - 3 x ATR10 (regular-hours low only; fill at min(open, stop));
            sell when RSI(2) > 70 at the close; sell after 5 trading days
"""
import os, sys, json, time, csv, datetime, urllib.request, urllib.error
import numpy as np
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, 'trader')
LEDGER = os.path.join(T, 'ledger.json')
JOURNAL = os.path.join(T, 'journal.csv')
LOG = os.path.join(T, 'log.txt')
CFG = dict(core_w=0.8, core_sym='QLD', cash_sym='SGOV', core_sma=175, core_band=0.02, vol_lb=10, vol_max=0.40, rebal_tol=0.05, tp=0.015, ibs_max=0.10, trend=200, rsi_exit=70, max_hold=5, stop_atr=3.0, slots=6, min_px=10.0,
           min_dv=2e7, mom=60, cost=0.0005)
ETF = {'SPY', 'QQQ', 'DIA', 'IWM', 'GLD', 'SLV', 'TLT'}
UA = 'Mozilla/5.0 (paper-trader research)'


def get(path):
    last = None
    for host in ('https://query2.finance.yahoo.com', 'https://query1.finance.yahoo.com'):
        for _ in range(2):
            try:
                req = urllib.request.Request(host + path, headers={'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=20) as r:
                    return json.loads(r.read().decode())
            except Exception as e:
                last = e; time.sleep(1)
    raise RuntimeError('yahoo failed %s: %s' % (path, last))


def bars(sym, rng='1y'):
    r = get('/v8/finance/chart/%s?range=%s&interval=1d' % (sym, rng))['chart']['result'][0]
    q = r['indicators']['quote'][0]
    rows = [(t, o, h, l, c, v) for t, o, h, l, c, v in zip(r['timestamp'], q['open'], q['high'], q['low'], q['close'], q['volume'])
            if None not in (o, h, l, c)]
    return np.array(rows, dtype=float), r['meta']


def et_now():
    u = datetime.datetime.now(datetime.timezone.utc)
    # US Eastern: EST (UTC-5) except DST (2nd Sun Mar - 1st Sun Nov)
    y = u.year
    def nth_sun(m, n):
        d = datetime.datetime(y, m, 1, tzinfo=datetime.timezone.utc)
        d += datetime.timedelta(days=(6 - d.weekday()) % 7)
        return d + datetime.timedelta(weeks=n - 1)
    dst = nth_sun(3, 2) + datetime.timedelta(hours=7) <= u < nth_sun(11, 1) + datetime.timedelta(hours=6)
    return u + datetime.timedelta(hours=-4 if dst else -5)


def ind(a):
    ts, o, h, l, c, v = a.T
    n = len(c)
    d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0.); dn = np.where(d < 0, -d, 0.)
    au = np.zeros(n); ad = np.zeros(n); au[2] = up[1:3].mean(); ad[2] = dn[1:3].mean()
    for i in range(3, n):
        au[i] = (au[i - 1] + up[i]) / 2; ad[i] = (ad[i - 1] + dn[i]) / 2
    r2 = 100 - 100 / (1 + au / np.where(ad == 0, 1e-9, ad))
    tr = np.maximum(h - l, np.maximum(abs(h - np.roll(c, 1)), abs(l - np.roll(c, 1))))
    i = n - 1
    rng = h[i] - l[i]
    return dict(c=c[i], o=o[i], h=h[i], l=l[i], prev=c[i - 1], r2=r2[i], ibs=(c[i] - l[i]) / rng if rng > 0 else 0.5,
                s200=c[-200:].mean(), atr=tr[-10:].mean(), dv=(c[-20:] * v[-20:]).mean(),
                mom=c[i] / c[i - CFG['mom']] - 1, date=datetime.datetime.utcfromtimestamp(ts[i] - 5 * 3600).date().isoformat(),
                n=n)


def load():
    if os.path.exists(LEDGER):
        return json.load(open(LEDGER))
    return dict(start=5000.0, cash=4872.56, prior_realized=-140.39, prior_trades=22, prior_wins=6,
                positions={}, closed=[], equity_peak=4872.56, strategy='C2')


def save(L):
    json.dump(L, open(LEDGER, 'w'), indent=1)


def log(msg):
    line = '%s %s' % (et_now().strftime('%Y-%m-%d %H:%M:%S'), msg)
    print(line)
    open(LOG, 'a').write(line + '\n')


def journal(row):
    new = not os.path.exists(JOURNAL)
    with open(JOURNAL, 'a', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['strategy', 'symbol', 'qty', 'entry_date', 'entry', 'stop', 'exit_date', 'exit', 'reason', 'days', 'pnl_usd', 'ret_pct'])
        w.writerow(row)


def run(dry=False):
    L = load(); now = et_now(); today = os.environ.get('PT_TODAY') or now.date().isoformat()  # PT_TODAY: testing only
    if L.get('last_run') == today and not dry:
        log('already ran today; nothing to do'); return
    spy, _ = bars('SPY')
    sd = ind(spy)
    if sd['date'] != today:
        log('market closed today (latest SPY bar %s); no trading' % sd['date']); return
    syms = [s for s in open(os.path.join(T, 'universe.txt')).read().split() if s not in ETF and not s.startswith('XL')]
    data = {}
    for s in syms:
        try:
            a, _ = bars(s)
            if len(a) >= 201:
                data[s] = ind(a)
        except Exception as e:
            pass
        time.sleep(0.1)
    log('%s run %s: fetched %d symbols (SPY %.2f)' % (L.get('strategy', 'C2'), today, len(data), sd['c']))
    cost = CFG['cost']
    # 0) extended-hours take-profits since the last check (overnight / pre-market)
    check(L, save_it=False)
    # 1) exits
    for s, p in list(L['positions'].items()):
        d = data.get(s)
        if not d or d['date'] != today:
            log('WARN no fresh bar for %s; held' % s); continue
        held = p.get('days', 0) + 1
        p['days'] = held
        x = reason = None
        tgt = p.get('target')
        if d['l'] <= p['stop']:
            x, reason = min(d['o'], p['stop']), 'stop'
        elif tgt and d['h'] >= tgt:
            x, reason = max(d['o'], tgt), 'take-profit +%.1f%% (regular hours)' % (100 * CFG['tp'])
        elif d['r2'] > CFG['rsi_exit']:
            x, reason = d['c'], 'bounce (RSI2 %.0f)' % d['r2']
        elif held >= CFG['max_hold']:
            x, reason = d['c'], 'time (%d days)' % held
        if x is None:
            continue
        close_pos(L, s, x, reason, today)
    # 2) core: QLD when QQQ is in an uptrend, else SGOV (T-bills); 80% of total equity
    core_px = core(L, today, data)
    eq = L['cash'] + core_value(L, core_px) + sum(p['qty'] * (data[s]['c'] if s in data else p['entry']) for s, p in L['positions'].items())
    # 3) satellite (B2) entries: 20% of total equity split over 6 slots
    L['equity_peak'] = max(L.get('equity_peak', eq), eq)
    free = CFG['slots'] - len(L['positions'])
    cands = []
    for s, d in data.items():
        if s in L['positions'] or d['date'] != today:
            continue
        if d['c'] > CFG['min_px'] and d['dv'] > CFG['min_dv'] and d['c'] > d['s200'] and d['c'] < d['prev'] and d['ibs'] < CFG['ibs_max']:
            cands.append((-d['mom'], s))
    cands.sort()
    log('signals today: %d (%s); free slots %d' % (len(cands), ', '.join(s for _, s in cands[:12]), free))
    for _, s in cands[:max(free, 0)]:
        d = data[s]; e = d['c']
        size = min((1 - CFG['core_w']) * eq / CFG['slots'], L['cash'])
        q = round(size / (e * (1 + cost)), 4)   # fractional shares
        if q * e < 5:
            continue
        stop = round(e - CFG['stop_atr'] * d['atr'], 2)
        L['cash'] -= q * e * (1 + cost)
        L['positions'][s] = dict(qty=q, entry=round(e, 2), date=today, stop=stop, days=0,
                                 target=round(e * (1 + CFG['tp']), 2), checked=int(time.time()), mom=round(100 * d['mom'], 1),
                                 ibs=round(d['ibs'], 3), r2=round(d['r2'], 1))
        log('ENTRY %s x%.4g @ %.2f target %.2f stop %.2f (risk to stop $%.0f) | IBS %.2f, RSI2 %.0f, 60d momentum %+.0f%%, %.0f%% above 200d' % (
            s, q, e, e * (1 + CFG['tp']), stop, q * (e - stop), d['ibs'], d['r2'], 100 * d['mom'], 100 * (d['c'] / d['s200'] - 1)))
    L['cash'] = round(L['cash'], 2)
    L['last_run'] = today
    if not dry:
        save(L)
    px = {s: d['c'] for s, d in data.items()}; px.update(core_px)
    summary(L, px)


def close_pos(L, s, x, reason, when):
    p = L['positions'][s]; cost = CFG['cost']
    pnl = p['qty'] * (x * (1 - cost) - p['entry'] * (1 + cost)); ret = x / p['entry'] - 1 - 2 * cost
    L['cash'] = round(L['cash'] + p['qty'] * x * (1 - cost), 2)
    L['closed'].append(dict(sym=s, qty=p['qty'], entry_date=p['date'], entry=p['entry'], exit_date=when, exit=round(x, 2),
                            reason=reason, days=p.get('days', 0), pnl=round(pnl, 2), ret=round(100 * ret, 2)))
    journal([L.get('strategy', 'C2'), s, p['qty'], p['date'], p['entry'], p['stop'], when, round(x, 2), reason, p.get('days', 0), round(pnl, 2), round(100 * ret, 2)])
    log('EXIT %s x%.4g @ %.2f (%s), P&L %+.2f (%+.2f%%)' % (s, p['qty'], x, reason, pnl, 100 * ret))
    del L['positions'][s]


def check(L=None, save_it=True):
    """Take-profit fills outside regular hours: any 5m bar (after-hours, overnight, pre-market) since the
    last check whose CLOSE is at/above the target fills at the target. Regular-hours bars are left to 'run'."""
    L = L or load(); n = 0
    for s in list(L['positions']):
        p = L['positions'][s]; tgt = p.get('target')
        if not tgt:
            continue
        try:
            r = get('/v8/finance/chart/%s?range=5d&interval=5m&includePrePost=true' % s)['chart']['result'][0]
        except Exception as e:
            log('WARN %s extended-hours check failed: %s' % (s, e)); continue
        q = r['indicators']['quote'][0]; since = p.get('checked', 0); last = since
        for t, c in zip(r['timestamp'], q['close']):
            if t <= since or c is None:
                continue
            last = max(last, t)
            hm = datetime.datetime.fromtimestamp(t, NY)
            hhmm = hm.hour * 100 + hm.minute
            if 930 <= hhmm < 1600:
                continue  # regular hours: handled by 'run' with the daily high
            if c >= tgt:
                sess = 'after-hours' if hhmm >= 1600 and hhmm < 2100 else 'pre-market' if 400 <= hhmm < 930 else 'overnight'
                close_pos(L, s, tgt, 'take-profit +%.1f%% (%s %02d:%02d ET)' % (100 * CFG['tp'], sess, hm.hour, hm.minute), hm.date().isoformat())
                n += 1
                break
        else:
            p['checked'] = last
        time.sleep(0.1)
    if save_it:
        save(L)
        log('extended-hours check: %d take-profit fill(s); %d position(s) open' % (n, len(L['positions'])))
    return n


def core_state(L):
    """Trend state of QQQ: IN after a close > SMA175 x 1.02, OUT after a close < SMA175 x 0.98 (replayed over 1y)."""
    a, _ = bars('QQQ', '2y'); c = a[:, 4]; n = CFG['core_sma']; b = CFG['core_band']; on = False
    for i in range(n - 1, len(c)):
        m = c[i - n + 1:i + 1].mean()
        if not on and c[i] > m * (1 + b): on = True
        elif on and c[i] < m * (1 - b): on = False
    r = c[-CFG['vol_lb']:] / c[-CFG['vol_lb'] - 1:-1] - 1
    vol = float(np.std(r) * np.sqrt(252))
    L['core_vol'] = round(vol, 3)
    # crash guard: stay in T-bills while QQQ's 10-day volatility is extreme, even in an uptrend
    return on and vol < CFG['vol_max'], c[-1], c[-n:].mean()


def core_value(L, px):
    return sum(q * px.get(s, 0) for s, q in L.get('core', {}).items())


def core(L, today, data):
    on, qc, m = core_state(L)
    want = CFG['core_sym'] if on else CFG['cash_sym']
    px = {}
    for s in {CFG['core_sym'], CFG['cash_sym']} | set(L.get('core', {})):
        a, meta = bars(s, '5d'); px[s] = float(a[-1, 4])
    held = L.setdefault('core', {}); cost = CFG['cost']
    sat = L['cash'] + sum(p['qty'] * (data[s]['c'] if s in data else p['entry']) for s, p in L['positions'].items())
    eq = sat + core_value(L, px); target = CFG['core_w'] * eq
    log('core: QQQ %.2f vs 175-day avg %.2f (%+.1f%%), 10-day vol %.0f%% (max %.0f%%) -> %s -> hold %s' % (qc, m, 100 * (qc / m - 1), 100 * L['core_vol'], 100 * CFG['vol_max'], 'IN' if on else 'OUT', want))
    for s in list(held):
        if s != want:
            v = held[s] * px[s] * (1 - cost); L['cash'] += v
            L.setdefault('core_log', []).append(dict(date=today, action='SELL', sym=s, qty=held[s], px=px[s], value=round(v, 2)))
            log('CORE SELL %s x%.4g @ %.2f = $%.2f (trend switch)' % (s, held[s], px[s], v)); del held[s]
    cur = held.get(want, 0) * px[want]
    diff = target - cur
    if abs(diff) > CFG['rebal_tol'] * eq or cur == 0:
        if diff > 0:
            buy = min(diff, L['cash']); q = round(buy / (px[want] * (1 + cost)), 4)
            if q > 0:
                held[want] = round(held.get(want, 0) + q, 4); L['cash'] -= q * px[want] * (1 + cost)
                L.setdefault('core_log', []).append(dict(date=today, action='BUY', sym=want, qty=q, px=px[want], value=round(q * px[want], 2)))
                log('CORE BUY %s x%.4g @ %.2f = $%.2f (target %.0f%% of equity)' % (want, q, px[want], q * px[want], 100 * CFG['core_w']))
        else:
            q = round(min(-diff / px[want], held.get(want, 0)), 4)
            held[want] = round(held[want] - q, 4); L['cash'] += q * px[want] * (1 - cost)
            L.setdefault('core_log', []).append(dict(date=today, action='TRIM', sym=want, qty=q, px=px[want], value=round(q * px[want], 2)))
            log('CORE TRIM %s x%.4g @ %.2f (rebalance to %.0f%%)' % (want, q, px[want], 100 * CFG['core_w']))
    L['core_trend'] = 'IN' if on else 'OUT'
    L['core_px'] = {k: round(v, 2) for k, v in px.items()}
    return px


def status():
    L = load(); px = {}
    for s in list(L['positions']) + list(L.get('core', {})):
        try:
            a, m = bars(s, '5d'); px[s] = m.get('regularMarketPrice') or a[-1, 4]
        except Exception:
            pass
    summary(L, px)


def summary(L, px=None):
    px = px or {}
    pos = L['positions']
    mv = sum(p['qty'] * px.get(s, p['entry']) for s, p in pos.items())
    upnl = sum(p['qty'] * (px.get(s, p['entry']) - p['entry']) for s, p in pos.items())
    cl = L['closed']
    real_b1 = sum(c['pnl'] for c in cl)
    wins_b1 = sum(c['pnl'] > 0 for c in cl)
    real = L['prior_realized'] + real_b1
    cpx = lambda s: px.get(s, L.get('core_px', {}).get(s, 0))
    cv = sum(q * cpx(s) for s, q in L.get('core', {}).items())
    eq = L['cash'] + mv + cv
    n = L['prior_trades'] + len(cl); w = L['prior_wins'] + wins_b1
    print('\n**Account summary**\n\n| Item | Amount |\n|---|---|')
    print('| Starting balance | $%.2f |' % L['start'])
    print('| Realized P&L (all time) | %s |' % money(real))
    print('| - of which old breakout strategy (to Dec 3) | %s |' % money(L['prior_realized']))
    print('| - of which new strategy (C1/C2, from Dec 7) | %s |' % money(real_b1))
    for s, q in L.get('core', {}).items():
        print('| Core holding: %s x%.4g (QQQ trend %s) | $%.2f |' % (s, q, L.get('core_trend', '?'), q * cpx(s)))
    print('| B2 open positions (market value) | $%.2f |' % mv)
    print('| Open P&L (unrealized) | %s |' % money(upnl))
    print('| Cash | $%.2f |' % L['cash'])
    print('| **Total balance (cash + positions)** | **$%.2f** |' % eq)
    print('| Return since start | %+.2f%% |' % (100 * (eq / L['start'] - 1)))
    print('| New-strategy trades closed | %d (%d wins%s) |' % (len(cl), wins_b1, ', %.0f%% win rate' % (100 * wins_b1 / len(cl)) if cl else ''))
    print('| All trades closed | %d (%d wins, %.0f%%) |' % (n, w, 100 * w / n if n else 0))
    if pos:
        print('\n**Open positions**\n\n| Symbol | Shares | Entry | Last | Stop | Days | Open P&L |\n|---|---|---|---|---|---|---|')
        for s, p in pos.items():
            last = px.get(s, p['entry'])
            print('| %s | %.4g | %.2f | %.2f | %.2f | %d | %s |' % (s, p['qty'], p['entry'], last, p['stop'], p.get('days', 0), money(p['qty'] * (last - p['entry']))))
    if cl:
        print('\n**New-strategy closed trades (latest 10)**\n\n| Symbol | Shares | Entry date | Entry | Exit date | Exit | Reason | P&L |\n|---|---|---|---|---|---|---|---|')
        for c in cl[-10:]:
            print('| %s | %.4g | %s | %.2f | %s | %.2f | %s | %s |' % (c['sym'], c['qty'], c['entry_date'], c['entry'], c['exit_date'], c['exit'], c['reason'], money(c['pnl'])))


def money(x):
    return ('+$%.2f' if x >= 0 else '-$%.2f') % abs(x)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'summary'
    if cmd == 'run':
        run(dry='--dry' in sys.argv)
    elif cmd == 'check':
        L = load(); check(L); summary(L)
    elif cmd == 'status':
        status()
    else:
        summary(load())
