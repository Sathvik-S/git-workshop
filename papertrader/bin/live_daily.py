"""Live paper engine for strategy C7 (since 2026-12-29): buy short dips in the Nasdaq-100, stay 130% invested in calm uptrends and in recoveries.
Everything is held through two funds: QLD (2x Nasdaq-100) and SGOV (T-bills). LOCAL PAPER LEDGER ONLY. Never sends a broker order.

usage:
  live_daily.py run      # once per trading day at ~15:45 ET: signals from QQQ, then move QLD / SGOV to the target split
  live_daily.py check    # extended-hours take-profit check for left-over stock trades (none are opened by C4-C7)
  live_daily.py status   # mark to market and print the summary tables
  live_daily.py summary  # summary tables without fetching prices

C7 rules (see trader/PLAYBOOK.md, research in bin/monthly*.py, bin/rising*.py, bin/sideways*.py):
  trend:  QQQ vs its 175-day average, +/-2% band. Calm = 10-day volatility < 40%.
  dips:   three equal rules: RSI2 < 10, RSI2 < 25, close in the bottom 20% of the day's range.
          Each buys at the close, sells when QQQ closes above the previous day's high, or after 10 trading days.
          Size 2x while the trend is up, 1.5x while it is down.
  ride:   in a calm uptrend the exposure never falls below CFG c5_ride (1.3x; C5 used 0.6x), dip or no dip.
  early:  the same ride also applies in a downtrend while QQQ closes above both its 20-day and 50-day averages (C7).
  Target exposure 0-2x is held as exposure/2 in QLD; the rest is SGOV.
CFG strat='C6' = no early re-entry. strat='C5', c5_ride=0.6 = smaller ride. strat='C4' = 90% dips + 10% trend sleeve, no ride. strat='C3' = 80% QLD/SGOV trend core + 20% B2 stock trades.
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
CFG = dict(strat='C7', c5_ride=1.3, c4_trend=0.1, c4_up=2.0, c4_down=1.5, c4_hold=10, c4_tol=0.02, core_w=0.8, sat_when_out=False, core_sym='QLD', cash_sym='SGOV', core_sma=175, core_band=0.02, vol_lb=10, vol_max=0.40, rebal_tol=0.05, tp=0.015, ibs_max=0.10, trend=200, rsi_exit=70, max_hold=5, stop_atr=3.0, slots=6, min_px=10.0,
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
                positions={}, closed=[], equity_peak=4872.56, strategy='C3')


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
    c4 = CFG['strat'] in ('C4', 'C5', 'C6', 'C7')
    if c4: L['strategy'] = CFG['strat']; syms = list(L['positions'])   # C4 opens no single-stock trades
    data = {}
    for s in syms:
        try:
            a, _ = bars(s)
            if len(a) >= 201:
                data[s] = ind(a)
        except Exception as e:
            pass
        time.sleep(0.1)
    log('%s run %s: fetched %d symbols (SPY %.2f)' % (L.get('strategy', 'C3'), today, len(data), sd['c']))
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
            x, reason = min(d['o'], p['stop']), 'hit safety stop'
        elif tgt and d['h'] >= tgt:
            x, reason = max(d['o'], tgt), 'hit profit target (+%.1f%%)' % (100 * CFG['tp'])
        elif d['r2'] > CFG['rsi_exit']:
            x, reason = d['c'], 'stock bounced back up'
        elif held >= CFG['max_hold']:
            x, reason = d['c'], 'held %d days, time limit' % held
        if x is None:
            continue
        close_pos(L, s, x, reason, today)
    # 2) core: QLD when QQQ is in an uptrend, else SGOV (T-bills); 80% of total equity
    credit_payouts(L, today)
    core_px = core_c4(L, today) if c4 else core(L, today, data)
    eq = L['cash'] + core_value(L, core_px) + sum(p['qty'] * (data[s]['c'] if s in data else p['entry']) for s, p in L['positions'].items())
    # 3) satellite (B2) entries: 20% of total equity split over 6 slots
    L['equity_peak'] = max(L.get('equity_peak', eq), eq)
    free = CFG['slots'] - len(L['positions'])
    if c4: free = 0
    elif L.get('core_trend') == 'OUT' and not CFG['sat_when_out']:
        log('market trend down: no new stock trades today (spare cash stays in T-bills)'); free = 0
    cands = []
    for s, d in data.items():
        if s in L['positions'] or d['date'] != today:
            continue
        if d['c'] > CFG['min_px'] and d['dv'] > CFG['min_dv'] and d['c'] > d['s200'] and d['c'] < d['prev'] and d['ibs'] < CFG['ibs_max']:
            cands.append((-d['mom'], s))
    cands.sort()
    if not c4: log('signals today: %d (%s); free slots %d' % (len(cands), ', '.join(s for _, s in cands[:12]), free))
    for _, s in cands[:max(free, 0)]:
        d = data[s]; e = d['c']
        size = min((1 - CFG['core_w']) * eq / CFG['slots'], L['cash'])
        q = int(size / (e * (1 + cost)) * 1e4) / 1e4   # fractional shares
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
    journal([L.get('strategy', 'C3'), s, p['qty'], p['date'], p['entry'], p['stop'], when, round(x, 2), reason, p.get('days', 0), round(pnl, 2), round(100 * ret, 2)])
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
                close_pos(L, s, tgt, 'hit profit target (+%.1f%%, %s %02d:%02d ET)' % (100 * CFG['tp'], sess, hm.hour, hm.minute), hm.date().isoformat())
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
    L['core_trend_raw'] = bool(on)
    # crash guard: stay in T-bills while QQQ's 10-day volatility is extreme, even in an uptrend
    return on and vol < CFG['vol_max'], c[-1], c[-n:].mean()


def core_state_trend_up(L):
    return L.get('core_trend_raw', False)


def core_value(L, px):
    return sum(q * px.get(s, 0) for s, q in L.get('core', {}).items())


def c4_signal(a):
    """a = QQQ daily bars (ts, o, h, l, c, v), oldest first. Replays the rules; returns (exposure 0-2x per day, info)."""
    ts, o, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4]; n = len(c); k = CFG['core_sma']; b = CFG['core_band']
    d = np.diff(c, prepend=c[0]); au = av = 0.; r2 = np.full(n, 50.)
    for i in range(n):
        au += (max(d[i], 0) - au) / 2; av += (max(-d[i], 0) - av) / 2
        if au + av > 0: r2[i] = 100 * au / (au + av)
    ib = (c - l) / np.where(h > l, h - l, 1.); r = np.r_[0, c[1:] / c[:-1] - 1]; cs = np.cumsum(np.r_[0, c])
    trend = np.zeros(n, bool); vol = np.zeros(n); on = False
    for i in range(k, n):
        m = (cs[i + 1] - cs[i + 1 - k]) / k
        if c[i] > m * (1 + b): on = True
        elif c[i] < m * (1 - b): on = False
        trend[i] = on; vol[i] = np.std(r[i - CFG['vol_lb'] + 1:i + 1]) * np.sqrt(252)
    held = np.zeros((3, n), bool); trades = []
    for j, e in enumerate((r2 < 10, r2 < 25, ib < 0.2)):
        p = None
        for i in range(260, n):
            if p is not None and (c[i] > h[i - 1] or i - p >= CFG['c4_hold']):
                trades.append((j, p, i)); p = None
            if p is None and e[i]: p = i
            held[j, i] = p is not None
        if p is not None: trades.append((j, p, None))
    w = CFG['c4_trend']
    x = (1 - w) * held.mean(0) * np.where(trend, CFG['c4_up'], CFG['c4_down']) + w * 2 * (trend & (vol < CFG['vol_max']))
    if CFG['strat'] in ('C5', 'C6', 'C7'):
        x = np.maximum(held.mean(0) * np.where(trend, CFG['c4_up'], CFG['c4_down']), CFG['c5_ride'] * (trend & (vol < CFG['vol_max'])))
    sma = lambda k: np.r_[np.full(k - 1, np.inf), (cs[k:] - cs[:-k]) / k]
    early = ~trend & (vol < CFG['vol_max']) & (c > sma(20)) & (c > sma(50))
    if CFG['strat'] == 'C7': x = np.maximum(x, CFG['c5_ride'] * early)
    x[:260] = 0
    day = lambda i: datetime.datetime.fromtimestamp(ts[i], NY).date().isoformat()
    tr = [dict(rule=j, buy=day(p), buy_px=round(c[p], 2), sell=day(q) if q is not None else None, sell_px=round(c[q], 2) if q is not None else None) for j, p, q in trades]
    return np.clip(x, 0, 2), dict(early=bool(early[-1]) and CFG['strat'] == 'C7', trend=bool(trend[-1]), vol=float(vol[-1]), avg=float(cs[-1] - cs[-1 - k]) / k, qqq=float(c[-1]), dips=int(held[:, -1].sum()), trades=tr)


def credit_payouts(L, today):
    """Add fund payouts (T-bill interest, QLD dividends) to cash: shares held before the ex-date x payout per share."""
    done = {(x['sym'], x['ex']) for x in L.setdefault('payouts', [])}
    for s in sorted({x['sym'] for x in L.get('core_log', [])}):
        try: ev = get('/v8/finance/chart/%s?range=3mo&interval=1d&events=div' % s)['chart']['result'][0].get('events', {}).get('dividends', {})
        except Exception as e: log('WARN payouts for %s not checked: %s' % (s, e)); continue
        for v in ev.values():
            ex = datetime.datetime.fromtimestamp(v['date'], NY).date().isoformat()
            n = sum(x['qty'] * (1 if x['action'] == 'BUY' else -1) for x in L['core_log'] if x['sym'] == s and x['date'] < ex)
            if ex <= today and n > 1e-4 and (s, ex) not in done:
                amt = round(n * v['amount'], 2); L['cash'] = round(L['cash'] + amt, 2); L['payouts'].append(dict(sym=s, ex=ex, per_share=v['amount'], qty=round(n, 4), amount=amt))
                log('PAYOUT %s %.4f shares x $%.3f (%s) = +$%.2f' % (s, n, v['amount'], ex, amt))


def bench(sym, since, p0):
    """Fund return since a past run, dividends included: (price now, % return)."""
    r = get('/v8/finance/chart/%s?range=3mo&interval=1d&events=div' % sym)['chart']['result'][0]; c = [x for x in r['indicators']['quote'][0]['close'] if x][-1]
    dv = sum(v['amount'] for v in r.get('events', {}).get('dividends', {}).values() if datetime.datetime.fromtimestamp(v['date'], NY).date().isoformat() > since)
    return c, 100 * ((c + dv) / p0 - 1)


def month_mark(L, today, eq):
    """Month-by-month scoreboard: account vs QQQ and SPY, each month measured from the last run of the month before."""
    M = L.setdefault('months', {}); ym = today[:7]
    if ym not in M:
        if M: b = M[max(M)]; base = dict(since=b['date'], eq0=b['eq'], q0=b['qqq_px'], s0=b['spy_px'])
        else: base = dict(since='2026-12-07', eq0=4870.13, q0=643.61, s0=720.46)          # first day of the current ledger
        M[ym] = base
    m = M[ym]
    try: (qp, q), (sp, s) = bench('QQQ', m['since'], m['q0']), bench('SPY', m['since'], m['s0'])
    except Exception as e: log('WARN scoreboard not updated: %s' % e); return
    m.update(date=today, eq=round(eq, 2), qqq_px=round(qp, 2), spy_px=round(sp, 2), us=round(100 * (eq / m['eq0'] - 1), 2), qqq=round(q, 2), spy=round(s, 2))


def core_c4(L, today):
    a, _ = bars('QQQ', '5y'); x, f = c4_signal(a); lev = float(x[-1]); cost = CFG['cost']
    px = {s: float(bars(s, '5d')[0][-1, 4]) for s in (CFG['core_sym'], CFG['cash_sym'])}
    q, t = CFG['core_sym'], CFG['cash_sym']; held = L.setdefault('core', {})
    eq = L['cash'] + sum(held.get(s, 0) * px[s] for s in px); want = lev / 2; now = held.get(q, 0) * px[q] / eq
    log(CFG['strat'] + ': QQQ %.2f vs 175-day avg %.2f (%+.1f%%), trend %s%s, 10-day vol %.0f%%, dip rules active %d of 3 -> exposure %.2fx = %.0f%% QLD (now %.0f%%)' % (
        f['qqq'], f['avg'], 100 * (f['qqq'] / f['avg'] - 1), 'UP' if f['trend'] else 'DOWN', ' (early recovery)' if f['early'] else '', 100 * f['vol'], f['dips'], lev, 100 * want, 100 * now))
    def trade(s, v):
        """v > 0 buys $v (cost included), v < 0 sells"""
        if v > 0: n = int(min(v, L['cash']) / (px[s] * (1 + cost)) * 1e4) / 1e4; L['cash'] -= n * px[s] * (1 + cost)
        else: n = -min(round(-v / px[s], 4), held.get(s, 0)); L['cash'] += -n * px[s] * (1 - cost)
        if abs(n) < 1e-4: return
        held[s] = round(held.get(s, 0) + n, 4)
        if held[s] <= 0: del held[s]
        L.setdefault('core_log', []).append(dict(date=today, action='BUY' if n > 0 else 'SELL', sym=s, qty=round(abs(n), 4), px=round(px[s], 2), value=round(abs(n) * px[s], 2)))
        log('%s %s x%.4f @ %.2f = $%.2f' % ('BUY' if n > 0 else 'SELL', s, abs(n), px[s], abs(n) * px[s]))
    if abs(want - now) > CFG['c4_tol'] or (want == 0 and held.get(q, 0)):
        v = want * eq - held.get(q, 0) * px[q]
        if want == 0: v = -held.get(q, 0) * px[q] * 2
        if v < 0: trade(q, v)
        else:
            if v > L['cash']: trade(t, -(v - L['cash']) * (1 + 3 * cost))
            trade(q, v)
    if L['cash'] > 6: trade(t, L['cash'] - 1)
    L['core_px'] = {k: round(v, 2) for k, v in px.items()}
    L.setdefault('c4_start', today); L['core_trend_raw'] = f['trend']; L['core_vol'] = round(f['vol'], 3)
    L['core_trend'] = 'IN' if f['trend'] and f['vol'] < CFG['vol_max'] else 'OUT'
    L['c4'] = dict(early=f['early'], exposure=round(lev, 2), dips=f['dips'], gap=round(100 * (f['qqq'] / f['avg'] - 1), 1), qqq=round(f['qqq'], 2),
                   trades=[y for y in f['trades'] if y['buy'] >= L['c4_start']])
    month_mark(L, today, L['cash'] + sum(n * px.get(s, 0) for s, n in held.items()))
    return px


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
    if not on and not CFG['sat_when_out']:
        # C3: no new stock trades while the trend is down; all spare cash sits in T-bills
        target = cur + L['cash'] - 1.0
    diff = target - cur
    if abs(diff) > CFG['rebal_tol'] * eq or cur == 0 or (not on and not CFG['sat_when_out'] and diff > 5):
        if diff > 0:
            buy = min(diff, L['cash']); q = round(buy / (px[want] * (1 + cost)), 4)
            if q > 0:
                held[want] = round(held.get(want, 0) + q, 4); L['cash'] -= q * px[want] * (1 + cost)
                L.setdefault('core_log', []).append(dict(date=today, action='BUY', sym=want, qty=q, px=px[want], value=round(q * px[want], 2)))
                log('CORE BUY %s x%.4g @ %.2f = $%.2f (%.0f%% of equity now)' % (want, q, px[want], q * px[want], 100 * (cur + q * px[want]) / eq))
        else:
            q = round(min(-diff / px[want], held.get(want, 0)), 4)
            held[want] = round(held[want] - q, 4); L['cash'] += q * px[want] * (1 - cost)
            L.setdefault('core_log', []).append(dict(date=today, action='TRIM', sym=want, qty=q, px=px[want], value=round(q * px[want], 2)))
            log('CORE TRIM %s x%.4g @ %.2f (rebalance to %.0f%%)' % (want, q, px[want], 100 * CFG['core_w']))
    L['core_trend'] = 'IN' if on else 'OUT'
    L['core_px'] = {k: round(v, 2) for k, v in px.items()}
    return px


def live_px(L):
    px = {}
    for s in list(L['positions']) + list(L.get('core', {})):
        try:
            a, m = bars(s, '5d'); px[s] = m.get('regularMarketPrice') or a[-1, 4]
        except Exception:
            pass
    return px


def status():
    L = load(); summary(L, live_px(L))


def summary(L, px=None, write=True):
    """Plain-English account report. Printed, and saved to trader/LEDGER.md (the readable ledger)."""
    px = px or {}
    pos = L['positions']; cl = L['closed']
    cpx = lambda s: px.get(s, L.get('core_px', {}).get(s, 0))
    core_v = sum(q * cpx(s) for s, q in L.get('core', {}).items())
    stocks_v = sum(p['qty'] * px.get(s, p['entry']) for s, p in pos.items())
    eq = L['cash'] + stocks_v + core_v
    new_pnl = sum(c['pnl'] for c in cl); wins = sum(c['pnl'] > 0 for c in cl)
    core_name = {'SGOV': 'T-bills (SGOV), safe cash', 'QLD': 'Nasdaq 2x fund (QLD)'}
    out = []
    w = out.append
    w('# Paper trading account (practice money, no real orders)')
    w('')
    w('Updated: %s ET. Strategy: %s.' % (et_now().strftime('%a %b %d %Y, %H:%M'), L.get('strategy', '?')))
    w('')
    w('## Balance')
    w('')
    w('| | |')
    w('|---|---|')
    w('| Started with (Nov 4) | $%s |' % format(L['start'], ',.2f'))
    w('| **Worth now** | **$%s** |' % format(eq, ',.2f'))
    w('| Total gain / loss | %s (%+.1f%%) |' % (money(eq - L['start']), 100 * (eq / L['start'] - 1)))
    w('')
    if L.get('months'):
        w('## Month by month: us vs the index funds'); w(''); w('| Month | Our account | QQQ | SPY | Beat both? |'); w('|---|---|---|---|---|')
        for k in sorted(L['months'], reverse=True):
            m = L['months'][k]
            if 'us' not in m: continue
            nm = datetime.date(int(k[:4]), int(k[5:]), 1).strftime('%b %Y') + (' (from Dec 7)' if k == '2026-12' else '') + (' so far' if k == et_now().date().isoformat()[:7] else '')
            w('| %s | %+.1f%% | %+.1f%% | %+.1f%% | %s |' % (nm, m['us'], m['qqq'], m['spy'], 'Yes' if m['us'] > max(m['qqq'], m['spy']) else 'No'))
        w('')
    w('## Where the money is')
    w('')
    w('| Part | Value | Share |')
    w('|---|---|---|')
    for sy, q in L.get('core', {}).items():
        w('| Main holding: %s | $%s | %.0f%% |' % (core_name.get(sy, sy), format(q * cpx(sy), ',.2f'), 100 * q * cpx(sy) / eq))
    if pos: w('| Short-term stock trades (%d open) | $%s | %.0f%% |' % (len(pos), format(stocks_v, ',.2f'), 100 * stocks_v / eq))
    w('| Cash | $%s | %.0f%% |' % (format(L['cash'], ',.2f'), 100 * L['cash'] / eq))
    w('')
    z = L.get('c4')
    if z:
        w('How it decides: buys the Nasdaq after short dips and sells the bounce. While the long-term trend is up and calm, or a recovery is under way, it also stays invested between dips, at %.0f%% of the account. Otherwise it waits in T-bills.' % (100 * CFG['c5_ride']))
        w('')
        w('- **Dip signals on now: %d of 3.**' % z['dips'])
        w('- **Long-term trend: %s** (Nasdaq fund QQQ is %.1f%% %s its trend line).' % ('UP' if L.get('core_trend_raw') else 'DOWN', abs(z['gap']), 'above' if z['gap'] >= 0 else 'below'))
        w('- **Recovery under way: %s** (in a downtrend this means QQQ is back above its 20-day and 50-day averages).' % ('YES' if z.get('early') else 'no'))
        w('- Money at work in the market: about %.0f%% of the account (100%% = same swing as QQQ, 200%% = double).' % (100 * z['exposure']))
        w('')
        tr = z.get('trades', [])
        if tr:
            dn = [y for y in tr if y['sell']]; wn = sum(y['sell_px'] > y['buy_px'] for y in dn)
            w('## Nasdaq dip trades (new strategy, since %s)' % L['c4_start'])
            w('')
            w('%d finished, %d wins. Prices are QQQ; the account holds the 2x fund QLD.' % (len(dn), wn))
            w('')
            w('| Bought | Sold | Buy price | Sell price | Result |')
            w('|---|---|---|---|---|')
            for y in reversed(tr[-30:]):
                w('| %s | %s | $%.2f | %s | %s |' % (y['buy'], y['sell'] or 'still open', y['buy_px'], '$%.2f' % y['sell_px'] if y['sell'] else '-', '%+.1f%%' % (100 * (y['sell_px'] / y['buy_px'] - 1)) if y['sell'] else '-'))
            w('')
    t = None if z else L.get('core_trend')
    if t:
        w('Main holding rule: Nasdaq fund when the market trend is up and calm, otherwise T-bills. '
          'Right now: **%s**%s.' % ('trend UP and calm -> holding the Nasdaq fund' if t == 'IN' else ('market too volatile -> holding T-bills, no new stock trades' if L.get('core_vol', 0) >= CFG['vol_max'] and core_state_trend_up(L) else 'trend DOWN -> holding T-bills, no new stock trades'),
          ' (market volatility %.0f%%, limit 40%%)' % (100 * L['core_vol']) if 'core_vol' in L else ''))
        w('')
    if pos:
        w('## Open stock trades')
        w('')
        w('| Stock | Bought on | Buy price | Price now | Sell for profit at | Safety stop | Gain / loss now |')
        w('|---|---|---|---|---|---|---|')
        for sy, p in pos.items():
            last = px.get(sy, p['entry'])
            w('| %s | %s | $%.2f | $%.2f | $%.2f | $%.2f | %s |' % (sy, p['date'], p['entry'], last, p.get('target', 0), p['stop'], money(p['qty'] * (last - p['entry']))))
        w('')
    if L.get('payouts'):
        w('Fund payouts collected so far (T-bill interest etc.): %s.' % money(sum(x['amount'] for x in L['payouts'])))
        w('')
    w('## Closed stock trades (Dec 7 - Dec 18)')
    w('')
    if cl:
        w('%d trades, %d wins (%.0f%%), total %s.' % (len(cl), wins, 100 * wins / len(cl), money(new_pnl)))
        w('')
        w('| Stock | Bought | Sold | Buy price | Sell price | Why sold | Profit |')
        w('|---|---|---|---|---|---|---|')
        for c in reversed(cl):
            w('| %s | %s | %s | $%.2f | $%.2f | %s | %s |' % (c['sym'], c['entry_date'], c['exit_date'], c['entry'], c['exit'], c['reason'], money(c['pnl'])))
    else:
        w('None yet.')
    w('')
    w('## Earlier results (old strategy, Nov 4 - Dec 3)')
    w('')
    w('%d trades, %d wins, total %s. That strategy was retired.' % (L['prior_trades'], L['prior_wins'], money(L['prior_realized'])))
    txt = '\n'.join(out) + '\n'
    print('\n' + txt)
    if write:
        open(os.path.join(ROOT, 'trader', 'LEDGER.md'), 'w').write(txt)


def money(x):
    return ('+$%.2f' if x >= 0 else '-$%.2f') % abs(x)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'summary'
    if cmd == 'run':
        run(dry='--dry' in sys.argv)
    elif cmd == 'check':
        L = load(); check(L); summary(L, live_px(L))
    elif cmd == 'status':
        status()
    else:
        summary(load())
