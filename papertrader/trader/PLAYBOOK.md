# Paper trader playbook (LOCAL PAPER LEDGER ONLY, never a broker order)

Code and ledger live in this repo (papertrader/) on branch claude/plugin-marketplace-day-trader-7kohau.
Commit and push trader/ after every run, so a container restart can never lose the ledger again
(it did on 2026-12-04: the old scratchpad engine, ledger and research were wiped).

## Fresh-container setup (run first if papertrader/data is missing)
    cd /home/user/git-workshop && git fetch origin claude/plugin-marketplace-day-trader-7kohau && git checkout claude/plugin-marketplace-day-trader-7kohau && git pull --ff-only
    # live run needs only bin/live_daily.py (fetches its own data); research needs:
    python3 -I papertrader/bin/fetch.py daily

## Current strategy: C7 (since 2026-12-29) = C6 + early re-entry in recoveries
User request 2026-12-28: beat QQQ and SPY in January too. January starts in a downtrend, where C6 sat in T-bills between dips.
New rule: in a downtrend, while QQQ closes above BOTH its 20-day and 50-day averages (and 10-day vol < 40%), hold the same 1.3x ride.
| | C6 | C7 |
|---|---|---|
| 19-day stretches that start like now (downtrend, above both averages, gap -6..-1%, no dip): ahead of QQQ / both | 29% / 28% | 82% / 65% |
| Calendar months 2013-now: ahead of QQQ / both | 68% / 61% | 72% / 64% |
| Calendar months 2000-12 | 61% / 49% | 65% / 53% |
| Yearly / worst drop since 2000 | +19.6 / -57.9 | +21.0 / -60.6 |
| last 10y | +35.6 / -31.4 | +36.4 / -31.4 |
| last 3y | +26.0 / -28.8 | +29.0 / -28.8 |
- Average pairs 10/40, 10/50, 20/40, 20/60, 30/60, 30/70 all give 58-64% 'both' from the same kind of start (C6 28%), so it is not one lucky setting.
- Caveats: the 82% / 65% rests on only ~16 separate episodes and the rule was picked for this exact situation; expect less. 16 other markets: about neutral vs C6
  (ahead 60% vs 59%, better yearly in only 7/16). If QQQ falls >3% from such a start: average -7.2%, ahead of both only 19% (C6 loses less there).
- Rejected: always holding 1x-1.3x in downtrends (since-2000 worst drop much deeper before 2013). Revert: CFG strat='C6'. Research: bin/monthly4.py.

## C6 (designed 2026-12-28, replaced before its first trade) = C5 with a 1.3x ride in calm uptrends (was 0.6x)
User request 2026-12-28: beat the best ETF month by month, by wide margins. No rule can do that every month; C6 raises the share of months ahead.
Goal is now scored per calendar month (ledger.json 'months', table in LEDGER.md): us vs QQQ vs SPY, from the last run of the month before.
| Calendar months | C5 ahead of QQQ / of both QQQ+SPY | C6 | avg lead per month C5 / C6 |
|---|---|---|---|
| 2000-12 | 57% / 41% | 61% / 49% | +1.04 / +0.99 |
| 2013-now | 48% / 38% | 68% / 61% | +0.46 / +0.84 |
| last 3y | 59% / 43% | 65% / 62% | +0.54 / +0.51 |
- 1.1x-1.4x all score about the same (plateau); 1.3x is the middle. 16 other markets, any 21-day stretch: ahead 59% (C5 50%), average lead positive in 16/16 (C5 14/16).
- Yearly / worst drop: since 2000 +19.6% / -57.9% (C5 +18.0 / -53.0); last 10y +35.6 / -31.4 (C5 +29.2 / -30.0); last 3y +26.0 / -28.8 (C5 +27.9 / -25.5).
- COSTS OF THE SWITCH: (1) last 12 full months (to Nov 2026) C6 +1.1% vs C5 +10.8%, QQQ +6.8%, SPY +8.4%. (2) Sideways edge mostly lost: flat 6-month windows since 2000
  -1.0% vs QQQ +0.4% (ahead 37%); last 10y +4.1 vs -0.1 (56%). (3) Months QQQ falls: ahead only 37% (C5 63%). (4) Months that start in a downtrend: ahead 43%.
  (5) A day late cuts the lead from ~+0.8 to +0.2 a month; 0.20%/side cost cuts it to about the same. (6) Same history as every earlier test.
- Tested and rejected: locking in a lead by switching to plain QQQ (ahead 80%+ of months, but smaller leads, no gain vs the better of QQQ/SPY, and -80% drops in 2000-02);
  monthly rotation into the strongest of 20 ETFs (ahead 38-55%); holding some QQQ in downtrends (same hit rate, much deeper drops); 1.5-2x ride (bigger lead, fewer months, deeper drops).
- Revert: CFG strat='C5', c5_ride=0.6. Research: bin/monthly1..3.py.

## C5 (2026-12-24 to 12-28) = dip buying + a 0.6x ride in calm uptrends
User request 2026-12-24: "make it beat QQQ in rising markets too". C4 lagged QQQ slightly in rising windows because it sat in T-bills between dips.
- Same three dip rules as C4 at full weight (2x in an uptrend, 1.5x in a downtrend). New: while QQQ's trend is up and 10-day vol < 40%,
  exposure never falls below 0.6x. Replaces C4's 10% trend sleeve. Held as exposure/2 in QLD, the rest SGOV. Revert: CFG strat='C4' or 'C3'.
- Average result per 6 months minus QQQ (share of windows ahead), costs on both legs:

| Market | 2000-2012 | 2013-now |
|---|---|---|
| falling | +17.9 | +9.8 |
| flat (+/-5%) | +1.0 (47%) | +2.9 (60%) |
| rising | +0.9 (45%) | +2.3 (53%) |

- Return / worst drop: since 2000 +18.0% / -53% (QQQ +7.7 / -83); last 10y +29.2% / -30% (C4 +24.9 / -28.8, C3 core +35.3 / -28.3, QQQ +19.8 / -35.1);
  last 3y +27.9% / -25.5% (QQQ +19.3 / -22.8: deeper drop than QQQ here).
- Why 0.6x: smooth dial (bin/rising2.py). 0.5-0.75x beat QQQ in all three market types in both eras; 0.9x+ loses the flat edge before 2013.
  0.6x has the best worst cell and stays ahead at 0.20% cost.
- Weak spots: (1) average edge, not every time: about half of rising windows are behind QQQ; big straight-line years lag (2010, 2012, 2019, 2023).
  (2) TIMING: next-open fills cut the rising edge to about zero; a full day late turns it negative. The 15:45 run must not be missed.
  (3) On 16 other markets the rising edge did not carry over (ahead in 4, avg -0.9); flat edge did in 10 (avg +0.8).
  (4) Another ~30 variants on the same history; treat live results as the real test.
- Research: bin/rising1..3.py. Weekly: bin/live_check.py, bin/live_parity.py.

## C4 (designed 2026-12-24, replaced the same day before its first run) = 90% dip buying + 10% trend on the Nasdaq-100
User request 2026-12-24: "make a strategy that beats QQQ in sideways markets too". Replaces C3; revert with CFG strat='C3'.
- Dips (90%, three equal rules on QQQ daily bars): RSI2 < 10; RSI2 < 25; close in the bottom 20% of the day's range.
  Buy at the close, sell when QQQ closes above the previous day's high or after 10 trading days. Size 2x in an uptrend, 1.5x in a downtrend.
- Trend (10%): 2x while QQQ is above its 175-day average (+/-2% band) and 10-day vol < 40%.
- Held as exposure/2 in QLD, the rest SGOV. No single-stock trades. Fund payouts are credited (bin/live_daily.py credit_payouts).
- Costs in all tests: 0.05% on BOTH legs (same as the live engine), real T-bill rates, dividends, synthetic 2x before 2006.

| Span | C4 | C3 core | QQQ |
|---|---|---|---|
| 2000-2012 | +9.9%/yr DD -49.5% | -1.1% DD -66.3% | -3.6% DD -83.0% |
| 2013-now | +22.4% DD -28.8% | +30.0% DD -43.8% | +19.3% DD -35.1% |
| last 10y | +24.9% DD -28.8% | +35.3% DD -28.3% | +19.8% DD -35.1% |
| flat 6-month windows (QQQ within +/-5%), 2000-now | +2.2%, beats QQQ 54% | -9.6%, 16% | +0.4% |
| flat windows, last 10y | +5.8%, 69% | -3.1%, 29% | -0.1% |

- RULE EXCEPTION, stated openly: C4 does NOT beat C3 on 10y return, so it fails the core change rule. Adopted because C3 breaks goal 1
  on longer data (DD -43.8% in 2015-16 vs QQQ -35.1%; it lost money 2000-2012) and because the user asked for flat-market performance.
- CORRECTION: the C3/C2/C1 numbers below start in Oct 2017, just after a -43.8% drop. Do not quote "-24% / -28% worst drop" as its history.
- Weak spots: lags QQQ in strong rising years (2012, 2019, 2023); flat-window edge is only 54% of windows since 2000 and gone at
  0.2% cost; still loses in some flat periods (2001, 2015, 2018); other markets: beat holding in flat windows in 10 of 16, avg +1.2%.
- Selection caveat: ~150 variants looked at over the same history, so there is no truly unseen Nasdaq test. The 10% trend share was picked
  after 20% only tied QQQ in flat windows before 2013 (less trend = better flat, worse booms; smooth, not a spike).
- Research: bin/sideways1..6.py, bin/sideways_lib.py. 
- Idea queue: half of idle cash in gold while gold trends up helped every span (+2-3%/yr) but leans on gold's 2020s rally; not adopted.

## C3 (2026-12-16 to 12-24) = C2, but no new stock trades while the market trend is down
When the core is OUT (QQQ trend down or too volatile), B2 opens no new trades; open ones run to their normal exits and
all spare cash is swept into SGOV. When the core is IN: 80% QLD + 20% B2 as before.
- Why: live Dec 7-16 (trend down): 17 B2 trades, 71% wins but -$18.74 (losers -5 to -6% vs winners +1.4%).
- 10y (bin/satellite_weight.py): 0% B2 when OUT +27.3%/yr DD -23.1% vs C2 +27.1% DD -23.7%; first 5y +31.3% vs +30.9%,
  last 5y +23.4% vs +23.4% (DD -23.1 vs -23.7). Monotonic: every extra % of B2 while OUT lowers return and deepens DD.

## C2 (2026-12-07 to 12-16) = C1 + volatility crash guard on the core
Core holds QLD only while the QQQ trend is IN (rule below) AND QQQ's 10-day volatility (annualized) is under 40%;
otherwise SGOV. Leveraged ETFs lose most in fast, violent markets; this steps aside when the market gets violent.
- 10y (bin/c1_check.py): core +33.3%/yr DD -28.3% (was +29.4% / -38.7%); C2 80/20 blend +29.6%/yr DD -23.7%
  (C1 was +26.5% / -31.3%). QQQ +17.7% / -35.6%, SPY +12.4% / -34.1%.
- Robustness (bin/core_ideas.py): 10-day lookback with thresholds 35/40/45% all >= the plain core in every column
  (full 10y, each 5y half). Honest caveat: most of the gain comes from one event (Feb-Mar 2020 crash); in the second
  5y half the guard changed little (+25.1% -> +25.1%, same DD). Adopted as a risk control, not a profit engine.
- Ideas tested 2026-12-07 and rejected: SMA50>SMA200 dual filter (worse), GLD/TLT instead of T-bills when OUT
  (deeper drawdowns), TQQQ (more return but DD -53%), band 1% or 3% (worse).

## C1 (base of C2): 80% trend core + 20% B2 satellite
Why: B2 alone made ~+10%/yr over 10 years, less than simply holding SPY (+12.4%) or QQQ (+17.7%). C1 adds a core that
captures the index trend with 2x exposure and steps aside into T-bills in downtrends.
- Core (80% of equity): hold QLD (2x Nasdaq-100) while QQQ is in an uptrend, else SGOV (T-bills).
  Trend: QQQ close vs its 175-day SMA with a +/-2% band (switch IN above SMA x 1.02, OUT below SMA x 0.98; in between keep
  the last state). Checked at the 15:45 run. Rebalance to 80% only when off by more than 5%.
- Satellite (20% of equity): B2 rules below, 6 slots of (20% of equity)/6 each, fractional shares.
- 10y backtest (2017-2026, bin/c1_check.py): core alone +29.4%/yr DD -38.7%; C1 80/20 +26.5%/yr DD -31.3%;
  QQQ +17.7%/yr DD -35.6%; SPY +12.4%/yr DD -34.1%. SMA 150-200 all gave +25-30%/yr core (a plateau, not a lucky point);
  QLD buy-and-hold +27%/yr but DD -64%.
- Caveats: one decade that favoured the Nasdaq; 2x ETFs decay in choppy markets; the switch whipsaws (core -8% in 2026
  YTD); in a fast crash the core can lose ~2x the index before the switch fires. Unproven live.
- State on 2026-12-07: QQQ 654 vs SMA175 697 -> OUT since 2026-11-05, core holds SGOV until QQQ closes above ~711.

## Satellite rules: B2 = B1 + take-profit in every session, 5-day hold, 6 slots
New market hours from 2026-12-06: Nasdaq / NYSE Arca trade 23/5 (overnight 21:00-04:00, early 04:00-09:30,
regular 09:30-16:00, late 16:00-20:00 ET). B2 uses them for EXITS only: a take-profit limit at entry x 1.015
works in every session. Checks: 20:05 ET (after-hours), 09:25 ET (overnight + pre-market), 15:45 run (regular hours).
Extended-hours fills are counted only when a 5m bar CLOSES at/above the target (thin markets, odd prints).
Stops stay on regular-hours prices. Entries stay at the 15:45 regular-session price (liquid; matches the research).
- Research, 60 days of 5m bars incl. pre/after-hours (bin/research_ext.py, CONS=1): all B1 signals 66% wins +0.04%/trade;
  with +1.5% take-profit 84% wins, +0.40%/trade, both halves positive (+0.28% / +0.52%).
- 2y portfolio sim, regular hours only (stricter): B1 340 trades 65% wins +15.5% DD -17.8%;
  B2 (tp 1.5%, 5-day hold, 6 slots) 725 trades 76% wins +14.2% DD -7.3%. Neighbours (tp 1.5-2%, hold 5) all +12-16%.

## Previous strategy: B1 (2026-12-04 to 2026-12-06, no live trades)
Daily IBS pullback in strong stocks. One run per trading day at ~15:45 ET (`bin/live_daily.py run`).
- Setup: close > 200-day SMA, down day, IBS=(C-L)/(H-L) < 0.10, price > $10, 20d $vol > $20M.
- Rank: strongest 60-day momentum first. Max 5 open, size = equity/5.
- Exits: stop entry - 3xATR10 (on the day's low), sell when RSI(2) > 70, or after 10 trading days.
- Research (2y daily, ~250 large caps, cost 0.05%/side): all signals ~65% wins, +0.3-0.5%/trade in BOTH years.
  Portfolio sim (5 slots, momentum rank): 340 trades, 65% wins, +15.5%, max drawdown -17.8%, 4 of 5 quarters positive.
- Caveats: survivorship (today's large caps), a mostly rising market, close-fill assumption (we fill at 15:45 price),
  and portfolio results were sensitive to small changes (8 slots or a 2xATR stop turned negative). Unproven live.

## History
- Nov 4 - Dec 3: intraday opening-range breakout (A, A2, A3, A4). 22 trades, 6 wins (27%), -$140.39. Retired:
  low win rate live, tiny 60-day intraday sample, most trades closed flat without reaching the target.
- Dec 4: container restart lost the old setup; balance carried over at $4,872.56 (last confirmed).

## Change rule (weekly, Friday after close: bin/weekly.sh)
Change settings only if a candidate is positive in BOTH halves of the 2y data, has >=300 trades per half, and beats
the current settings in the portfolio sim on return AND drawdown. Note in the log below what changed and why.
Many settings are tried each run, so a slightly better number is usually noise.

## Tuning log
- 2026-12-04: switched A4 (intraday ORB) -> B1 at the user's request to change whatever is needed for a higher win rate.
- 2026-12-07: B1 -> B2 (take-profit +1.5% in all sessions incl. the new 23/5 hours, hold 5, slots 6): more trades, higher win rate, lower drawdown, similar profit.
- 2026-12-07: B2 -> C1 (80% QLD/SGOV trend core + 20% B2). User: holding QQQ/VOO beat B2. 10y: C1 +26.5%/yr vs QQQ +17.7%, DD -31% vs -36%.
- 2026-12-07: C1 -> C2 (add 10-day vol < 40% crash guard to the core). 10y blend +29.6%/yr DD -23.7%.
- 2026-12-16: C2 -> C3 (no new stock trades while the core is OUT; spare cash to T-bills). Live B2 in the downtrend lost money; 10y backtest better on return and drawdown in both halves.
- 2026-12-24: C3 -> C4 (dip buying first, trend second) at the user's request for flat markets. See the C4 section for the rule exception.
- 2026-12-29: C6 -> C7 (early re-entry above the 20- and 50-day averages) at the user's request for January.
- SECOND FORECAST for Jan 2027 with C7 (do not edit; score both on Jan 29), if QQQ still starts January above both averages: typical us +4.2%, QQQ +3.5%, SPY +1.8%;
  8-in-10 range us -7.4..+10.8. Raw odds: ahead of QQQ 82%, both 65%; discounted for the small sample and the rule being chosen for this case: ~55-60% for both.
- FORECAST for Jan 2027 (made 2026-12-28, do not edit; score it on Jan 29): typical (median) us +1.9%, QQQ +2.5%, SPY +1.4%; 8-in-10 range us -4.5..+5.9, QQQ -8.7..+8.6, SPY -5.5..+6.2.
  Chance ahead of QQQ ~40-50%, of SPY ~50-55%, of both ~30-45%. Basis: bin/month_odds.py 19 (19-day stretches from trend down, gap -6..-1%, no dip on; 279 starts but only ~35 separate episodes).
- 2026-12-28: C5 -> C6 (ride 0.6x -> 1.3x) at the user's request to win month by month. Gives up most of the sideways edge.
- 2026-12-24: C4 -> C5 (0.6x ride in calm uptrends) at the user's request for rising markets. Higher return, 1-3 points deeper drop.
  Change rule for the core: keep SMA/band unless a neighbour beats it on 10y return AND drawdown AND both 5y halves.

## Goal (user, 2026-12-04 / 12-07)
1. Beat index ETFs (QQQ, VOO/SPY) on total return, with a drawdown no worse than theirs.
2. Aim as close to 100% wins as possible while staying profitable; keep raising the win rate every week.
3. Standing directive (2026-12-07): always run whichever strategy is best; keep iterating and self-improving
   until the goal is met. Adopt a better strategy WITHOUT waiting for approval (paper only), as long as it passes
   the change rules, and tell the user what changed and why.
Never take a higher win rate that loses money (tiny targets / no stops look good until one big loss).

## Idea queue (test in research/portsim, adopt only per the change rule)
- 2027-01-01 weekly: no change to C7. Week (Dec 24 - Dec 31) live -1.6% vs QQQ -2.7%, SPY -2.3%. The early re-entry bought Dec 29 and was switched off Dec 30:
  it cost ~$55 (~1.1%) vs C6, which would have been about -0.5%. One whipsaw is not evidence; the tests include many. Live fills match the backtest signal on every day.
  Odds from starts like now (downtrend, dip on, gap -9..-3%; 358 starts, ~33 episodes, next 19 days): beat QQQ 58%, SPY 57%, both 45%; typical +1.2%, 8-in-10 range -5.6..+10.2%.
  weekly.sh now runs its checks in parallel after filling the shared price cache (~30 seconds).
- 2026-12-25 weekly: no change to C5 (one day old; re-tuning on the same history adds nothing). New check bin/fill_time_check.py: deciding and
  filling at 15:30 ET instead of the close costs little (Feb 2024-now, market part only: +24.5%/yr vs +26.2%, same worst drop ~-25%; QQQ +17.2% / -22.9%);
  exposure matches the close-based signal on 89% of days. So the 15:45 run is a fair stand-in for the backtest.
- 2026-12-18 weekly (bin/core_ideas2.py, 10y, vol guard kept): earlier re-entry does NOT pay. Current in+2%/out-2%: +33.1%/yr DD -28.3%. in+0/out-2 +32.4% DD -32.7%; in+1/out-2 +32.3% DD -33.8%; in+2/out-3 +32.3% DD -28.3%; in+2/out-1 +32.7% DD -33.1%; half QLD when above avg +32.9% DD -29.1%. Keep. Live week: 12 stock trades, 6 wins, -$44 (5 stop/time losses of ~-$8..-12 from entries made in the sell-off); B2 2y sim still +6.9% win 75% DD -7.5%. No change.
- 2026-12-04 tested: selling sooner (RSI2 > 50 or 60) did NOT raise wins (62-66%) and turned profit negative. Keep RSI2 > 70.
- 2026-12-11 tested (bin/satellite_weight.py): more money in stock trades while the core is in T-bills (40-100% instead of 20%) made 10y return lower (27.6 -> 26.7%/yr) and drawdown deeper (-24 -> -35%). B2 alone: +9.4%/yr, only +3.2%/yr in the last 5y. Keep 20%.
- 2026-12-11 weekly: profit target sweep (2y sim, 6 slots, hold 5): 1.25% +8.9% wins 78% DD -7.5%; 1.5% (current) +10.3% 75% -7.4%; 1.75% +12.1% 74% -7.9%; 2% +18.8% 72% -8.9%; 2.5% +18.3% 69% -9.8%. Higher target = more profit, fewer wins, a bit deeper drawdown: fails the rule (must beat on return AND drawdown). Watch: 2% if live data keeps confirming. Also rejected: RSI(2)<10 entries (+6.1%, DD -19.6%), no stop (+7.9%), hold 7 days (-1.9%).
- Core ideas (C1): dual filter (QQQ > SMA175 AND SMA50 > SMA200); volatility filter (stay in T-bills when QQQ
  20d vol is extreme); faster exit / slower entry bands; GLD or TLT instead of SGOV when OUT; 3x (TQQQ) at a
  smaller weight; core/satellite weight; momentum rotation among QQQ/SPY/sector ETFs.
- Next: double-oversold entry (IBS < 0.1 AND RSI2 < 10); skip entries in the days before earnings;
  market regime filter (SPY above 50-day / VIX level); sector-strength rank; wait-for-confirmation entry
  (buy next day only if it opens/holds above the signal low); scale-out half at +1 ATR.
