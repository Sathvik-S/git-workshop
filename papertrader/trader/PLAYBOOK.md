# Paper trader playbook (LOCAL PAPER LEDGER ONLY, never a broker order)

Code and ledger live in this repo (papertrader/) on branch claude/plugin-marketplace-day-trader-7kohau.
Commit and push trader/ after every run, so a container restart can never lose the ledger again
(it did on 2026-12-04: the old scratchpad engine, ledger and research were wiped).

## Fresh-container setup (run first if papertrader/data is missing)
    cd /home/user/git-workshop && git fetch origin claude/plugin-marketplace-day-trader-7kohau && git checkout claude/plugin-marketplace-day-trader-7kohau && git pull --ff-only
    # live run needs only bin/live_daily.py (fetches its own data); research needs:
    python3 -I papertrader/bin/fetch.py daily

## Current strategy: B2 (since 2026-12-07) = B1 + take-profit in every session, 5-day hold, 6 slots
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

## Goal (user, 2026-12-04)
Aim as close to 100% wins as possible while staying profitable; keep raising the win rate every week.
Never take a higher win rate that loses money (tiny targets / no stops look good until one big loss).

## Idea queue (test in research/portsim, adopt only per the change rule)
- 2026-12-04 tested: selling sooner (RSI2 > 50 or 60) did NOT raise wins (62-66%) and turned profit negative. Keep RSI2 > 70.
- Next: double-oversold entry (IBS < 0.1 AND RSI2 < 10); skip entries in the days before earnings;
  market regime filter (SPY above 50-day / VIX level); sector-strength rank; wait-for-confirmation entry
  (buy next day only if it opens/holds above the signal low); scale-out half at +1 ATR.
