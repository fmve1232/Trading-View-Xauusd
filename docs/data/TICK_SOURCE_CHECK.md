# Live tick source check (hourly)

**Status (17 Dec 2026): merged at 14:57 UTC (PR #182); the relay redeployed with `GET /tape` (stream live, a tick at 14:58:00
UTC). The check has not run yet: GitHub's own timer skipped its first two slots (15:09 and 16:09 UTC), so it now also
starts after every site run (below). Nothing has been measured yet, so the verdict is NOT RUN.**

The operator asked on 16 Dec: "Is there any way to incorporate live tick data in decision engine as it may play a vital
role in taking acutal trade decision and calculations of accuracy & probability please ensure that we have an
independent and cloud source of live tick data before implementation". Then: "Yes, build the hourly live-tick check
and open the PR".

This check answers the second half: whether the cloud tick source is continuous and agrees with independent prices.
It does not put ticks into the engine. The engine is frozen by its freeze key. Any use of ticks in the engine needs:
- a written research proposal;
- the operator's approval;
- a restart of the forward test.

## What is compared

| Source | What it is | Role | Calls |
|---|---|---|---|
| Relay `GET /tape` | The cloud stream (Cloudflare Worker, always on): Finnhub's `OANDA:XAU_USD` prices folded into per-minute bars (4 h kept) and 5-minute tick candles. | **Under test** | One Durable Object request an hour (24 a day of the free 100,000) |
| Twelve Data `XAU/USD` 1 min | Spot gold from a different vendor; the engine's own source. | **Reference for the pass rule** | One call per trading hour: about 23 a weekday. The daily total stays within the free 800: pipeline about 480, fast lane at most 192, this check 24, so at most 696. |
| Yahoo `GC=F` 1 min | COMEX gold futures, a different market. | Supplementary. The hour's median futures premium is removed first; the 1-minute return correlation is also shown. | One call an hour, no key |
| Dukascopy hourly ticks | Spot ticks (bid and ask) from a Swiss bank's feed. | Supplementary, tick-level. | One request. One retry after 30 s, only after an HTTP 429. Every refusal is recorded; there is no other retry. |

**cTrader demo (added 18 Dec, shown, never judged).** Once the operator's cTrader demo feed is set up in the relay
(`relay/README.md`), each hour also records two comparisons: OANDA against cTrader, and cTrader against Twelve Data. The report shows their median hourly
medians. The pass rule is unchanged: it was stated before the first check and uses Twelve Data only.

**Dukascopy refusals.** Dukascopy throttles cloud addresses. From GitHub, 31 of 96 probe requests were answered (`docs/qpee/DUKASCOPY_TERMS.md`). Its comparison is therefore outside the pass rule. Its files are read in memory and never stored (its terms: no database, no redistribution).

**What independence means here.** All spot gold prices come from the same interbank market. Agreement with a different vendor therefore shows that the relay's prices and timing are right. It does not show that the feeds have separate origins.

## When

**Schedule.**
- The workflow `tick-source-check` starts after every completed site run. The scheduler worker dispatches the site every 15 minutes while gold trades, because GitHub's own timer delays or drops runs (`scheduler/README.md`). It skipped this check's first two hourly slots on 17 Dec.
- GitHub's timer, every hour at minute 9 UTC, stays as a backup. A manual start can name an hour, and a named hour is re-checked.
- Each run checks the complete hour that ended at least 60 minutes earlier. By then every source has published that hour, and the relay still holds it.
- The first run that reaches an hour checks it. Later runs in that hour find it in the log, spend no call and write nothing, so each hour is checked once.
- A run never logs an hour that has not ended.
- No site runs while gold is shut. Friday's last hour (16:00–17:00 New York) is therefore checked only if the backup timer runs that evening. The report shows the hours checked against the calendar's hours, so such a gap is visible.

**Shut hours.** A run that reaches one of these hours logs it as CLOSED without any call:
- Friday 17:00 to Sunday 18:00 New York;
- the daily 17:00–18:00 New York break, Monday to Thursday.

This calendar is the same as the website pipeline's `gold_shut`, and a test compares the two.

## Each hour's measures and verdict

**Measures.**
- **Coverage:** the reference's trading minutes that the relay also has.
- **Agreement:** the absolute difference in 1-minute closes and in highs and lows, as median, 95th percentile and maximum, plus a $0.05 histogram.
- **Offset:** the signed median difference, relay minus Twelve Data.
- **The relay's state:** stream open, budget paused, the day's messages, the age of its last tick, its tick candles and tick count.

**Verdicts,** tested in this order:

| Verdict | When |
|---|---|
| CLOSED | Under 30 trading minutes on the calendar. No call is made. |
| NO_TRADE | Twelve Data answered with no minute in the hour, and every other source that answered had none either. This covers holidays such as 25 Dec and 1 Jan. It is not a market hour. |
| RELAY_DOWN | `/tape` did not answer. After a network error or a 5xx it gets one retry 15 s later, and the first failure stays in the record. |
| PAUSED | The relay's daily message budget had paused the always-on stream. |
| NO_REFERENCE | Twelve Data did not answer, or it had no minute while another source traded. |
| GAPS | The relay has under 98 % of Twelve Data's minutes. |
| DIVERGENT | The median absolute close difference is over $0.50, or the 95th percentile is over $1.50. |
| OK | None of the above. |

## Pass rule (stated on 17 Dec 2026, before the first check; not to be changed after seeing data)

The rule is applied to the 14 days before the report.

1. **Enough data.** At least 200 market hours must have been checked, and Twelve Data must have answered in at least 95 % of them. CLOSED and NO_TRADE hours are not market hours. If either condition fails, the verdict is **NOT ENOUGH DATA**.
2. **Reach.** The relay answered in at least 99 % of market hours.
3. **Continuity.** Pooled minute coverage is at least 99 %, and no hour was PAUSED.
4. **Agreement.** The pooled median absolute 1-minute close difference is at most $0.50, and the pooled 95th percentile is at most $1.50. Both come from the hourly histograms, to $0.05. A 95th percentile above $5.00 counts as a fail.

**PASS** only when 2–4 all hold. Otherwise the verdict is **FAIL**, with the failing items listed.

**Shown but not judged:**
- the median hourly offset;
- the futures and Dukascopy comparisons;
- the number of market hours on the weekday calendar, so a run that GitHub skipped is visible.

**Why these numbers.**
- The operator's broker spread was measured at $0.37–0.80 (`docs/qpee/PHASE2_STUDY_METHODS.md`). One feed quoting the mid and the other the bid differ by half the spread, $0.19–0.40.
- The $0.50 median allows for that half-spread and for last-tick timing within a minute.
- The $1.50 95th percentile is 15 % of the operator's $10 minimum target.
- 99 % reach allows about 2 failed hours in 14 days.
- 99 % coverage allows about 2 missing minutes in every 230.

## What a PASS means, and what it does not

**A PASS** means the cloud source ran continuously and agreed with an independent vendor for 14 days. It is evidence that the source can be used as data. It is not evidence of an edge.

**The earlier tick study.** QPEE-TF1 (`docs/qpee/TF1_RESULTS.md`) found NO TICK-FLOW EDGE on 2010–2019 ticks. Its result is unchanged by this check.

**The first use a proposal could cover** is measuring forward outcomes (target before stop) on ticks instead of 15-minute bars. That use would make the accuracy and probability figures exact, without changing which signals are given.

**A FAIL** names the failing item. The source is then not ready.

## What is stored, and how to read it

**What is stored.** One JSON line per hour goes on the branch `tickcheck-log`, in the file `tickcheck.jsonl`. It holds counts, coverage, differences, histograms, the relay's state and the verdict. It holds no price, no tick and no key. The run summary shows the 14-day table.

**To read it:**

```sh
git fetch origin tickcheck-log && git show FETCH_HEAD:tickcheck.jsonl > tickcheck.jsonl
python3 audit/tools/tick_source_check.py report --log tickcheck.jsonl --days 14
```

## The relay's `GET /tape`

**What it is.** A read-only endpoint, with no key, like `/health` and `/footprint`. It returns:
- the stream's state;
- the per-minute bars;
- the 5-minute tick candles without their price levels.

These are the same prices every page of the site receives in its hello. The endpoint opens no stream, adds no viewer and writes nothing.

**Exposure.** The endpoint is public. Anyone who knows the relay's address can read 4 hours of minute bars. The site's WebSocket already gives the same data to any visitor.

## Limits

- **The relay's feed.** It is the price stream Finnhub relays for OANDA. It has no bid, ask or spread. Its "ticks" are price updates, not exchange volume.
- **Twelve Data.** It is 1-minute bars, not ticks, so the pass rule compares at 1 minute. Tick-level agreement is shown only against Dukascopy, and only when Dukascopy answers.
- **GitHub's scheduler.** It can start a run late or skip one. A skipped hour is not checked, and the report shows the hours checked against the calendar's hours.
- **Restarts.** The relay redeploys when this change is merged, and it may restart at other times. Its Durable Object then reloads its saved minute bars, which are saved at most once a minute. The first hour after a restart can show a gap. That gap is part of what is measured.

## Tests

| File | What it covers |
|---|---|
| `tests/test_tick_source_check.py` | 16 tests on synthetic data, with no network: parsing, coverage and agreement, the futures premium, Dukascopy decoding, every verdict, holiday hours, the pass rule, records without prices, the key never leaked, the retry rules, no call in a shut hour, no unfinished hour logged, no second check of a logged hour, and the trigger after the site runs. |
| `audit/tools/tick_check_mutation.py` | 30 of 30 mutants killed. |
| `tests/relay.test.mjs` | `GET /tape`: read only, no viewer, no key, candles without levels. |
