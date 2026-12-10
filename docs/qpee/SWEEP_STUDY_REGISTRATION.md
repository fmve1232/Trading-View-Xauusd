# QPEE-SW1: the liquidity-sweep study (registration summary, 2026-12-10)

The binding record is `research/registrations/QPEE-SW1.json`. This page explains it in plain words.

**Status:** written, **not yet approved to run**. Nothing is downloaded or run until the operator approves the registration and chooses how the data is fetched.

## The question

When gold sweeps a major liquidity level, it pokes through and closes back inside. Is there a kind of sweep, and a real-time entry after it, from which price reaches **+$15 / +$20 before the stop** more often than random entries, and makes money after costs, on years this project has never looked at?

## Why a new study, when sweeps have failed before

- **What failed.** Sweeps failed on 2020–2026 bar data in every earlier study (B2, B16, B21, B31, B34, B36, B37).
- **Live record so far** (6 Nov – 10 Dec 2026):
  - sweep setups reached +$15 before −$13 **40% of the time, against 46% for random entries**;
  - breakouts 51%;
  - the liquidity-grab alert 21 wins / 18 losses.
- **What is new here:**
  1. **Data nobody has used:** Dukascopy tick data 2010–2019.
  2. **The sweep measured inside the candle:** how fast price rejects the level, how far it pierced, how busy the market was, and buying against selling pressure on the quotes.
  3. **Real entries:** every market entry fills **60 seconds after the signal**, at the real ask (buy) or bid (sell), as if entered by hand from a phone alert.
  4. **Both sides tested:** reversal after the sweep, and continuation through the level, because the live data leans that way.
  5. **A sealed final test** on 2018–2019.

## What is tested

**Levels:**
- previous day high / low;
- previous week high / low;
- today's Asia high / low (swept in London or New York);
- today's London high / low (swept in New York);
- equal highs / lows (from 15-minute swing points).

A level counts only until a 15-minute candle closes beyond it.

**The sweep:** a 15-minute candle that trades through the level and closes back inside. Only the first sweep of each level counts.

**Four entries, each with its own rule fixed in advance:**

| Entry | What it does |
|---|---|
| R1 | Reverse immediately: market, 60 s after the sweep candle closes |
| R2 | Reverse on a retest: limit order at the swept level for 60 minutes |
| R3 | Reverse after displacement: market, 60 s after a 15-minute close beyond the sweep candle's other end (within the next hour) |
| C1 | Continue: market, 60 s after price closes back through the level (within the next hour) |

**Stops and targets:**
- **Stop:** just beyond the sweep's wick, by about 50 cents in today's prices; at least about $5 and at most about $30, otherwise not taken. A fixed $13 stop is also shown.
- **Targets:** +$15 and +$20.
- Distances are scaled to gold's price in each year, so +$15 today is the same share of price as about +$4.4 at $1,050 in 2015.

**Fills:**
- Stops and targets are resolved tick by tick: no guessing which came first inside a candle.
- A stop fills at the actual tick, so real slippage is included.

**Costs:**
- Today's FundedNext costs (spread by hour, 0.0016% commission, swap), so a pass means something today.
- Also shown: the real spread of those years, and zero cost (pure direction).

**Comparison:** each entry is compared with random entries in the same week, at the same time of day (±60 min), in the same volatility, same direction, with the same stop and target.

## The only place choices are made

- **Development (2010–2015).** For each entry and target, one filter may be chosen from a fixed list of 15 rules:
  - none;
  - the fastest or slowest third of the rejection speed, penetration depth, market activity or quote imbalance;
  - with or against the 4-hour trend;
  - London / New York or Asia / late;
  - a major level (previous day or week) or a session or equal level.
- **How the filter is chosen:** the rule with the best worst-case profit on development, among rules with at least 300 trades. All 120 rule results are published.
- **Validation (2016–2017).** Read once. A candidate passes only if:
  - it beats matched random entries (multiple-testing corrected); and
  - its profit per trade after today's costs is above zero, with 95% confidence.
- **Sealed test (2018–2019).** Opened once, only for candidates that passed validation, with the same two conditions and at least 600 trades.

## What the operator gets

- **If a candidate passes the sealed test:**
  - its exact rule, entry, stop, targets, $650 sizing and measured hit rate;
  - a proposal for a silent forward test on the live website;
  - only after that, phone ENTRY alerts.
- **If nothing passes:** the verdict is **"NO SWEEP EDGE FOUND ON UNSEEN DATA"**, and the sweep alerts stay information only. No second attempt is made on these years.
- **90%:** reported honestly. "Supported" only if a sealed cell's lower bound reaches 90% and beats random.

## Data access: the operator's choice

Dukascopy is blocked from this cloud session, and it refuses GitHub's servers. Two routes:

| Route | What you do | Note |
|---|---|---|
| A | Allow `datafeed.dukascopy.com` in the repository's environment settings on claude.ai | Dukascopy may still refuse cloud addresses; if so, route B |
| B | Run the downloader on your own PC (one command; the study runs there) | Dukascopy's data never leaves your PC; only results are committed |

Dukascopy's terms restrict redistribution, so raw ticks are never committed or published.

## Unchanged

Production, the freeze key, Pine v32 and v110, B9 / B15, the 15-minute alerts, ledgers, B36 / B37, and Method E's rejection outside this study. Zero cost.

**NO VALIDATED EDGE = NO TRADE** until a candidate passes the sealed test and a forward test.
