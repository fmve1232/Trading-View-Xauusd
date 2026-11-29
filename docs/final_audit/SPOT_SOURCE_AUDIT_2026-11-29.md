# Which gold price production runs on (29 Nov 2026)

The operator asked on 29 Nov: "make sure that we are working on XAUUSD spot rate and all other indicators are for
validation and cross check of the market".

- **Tool:** `audit/tools/spot_source_audit.py` (read-only).
- **Evidence:** `evidence/spot_source_audit_2026-11-29.json`.
- **Records read:** `forward-ledger` at `411047cf5` and `market-data` at `b02bb1dcd`.

## Result: SPOT IN EVERY RUN

| What was checked | Result |
|---|---|
| Production runs in the run manifests | 3,683, from 2026-10-03 10:38 UTC to 2026-11-29 14:29 UTC |
| Runs that fetched Twelve Data XAU/USD spot live, for 5m, 15m, 1h and daily bars | 3,683 of 3,683 for each interval (30m: 1,666 of 1,666 runs since it was added on 2026-11-03 23:49 UTC) |
| Runs that used the Yahoo spot fallback | 0: its store was never written |
| Runs whose price was COMEX futures (GC=F) | 0. Futures can be the price only after both spot sources fail; Twelve Data answered in every run |
| Source recorded on each of the 7 C1 setups the phone has sent | `twelvedata:XAU/USD`, 7 of 7 |
| Any fallback source name anywhere in either record branch's full history | 0 matches for `yahoo:GC=F` and for `yahoo:XAUUSD=X` |

**How it is established.** The manifests do not store the price source, so the tool uses what each run wrote:
- A source's bars are written to the store only when that source answered live in that run (`_fetch_merge` → `store.save`).
- A run that fell back to Yahoo spot would have written `XAUUSD_X_*` files. No run did.

## What the other series do

The entry, stop and targets are XAU/USD spot prices. No other series sets a price. The other series act as follows:

| Series | Role in the frozen engine |
|---|---|
| COMEX gold futures (GC=F) | **Volume** on the spot bars, since spot has no traded volume. Also the GC confirmation layer. Never the price, unless both spot sources fail |
| DXY, US 10-year, EUR/USD, silver, S&P 500, VIX, FRED real yields, CFTC COT | Confirmation and veto inputs: macro votes, correlations and COT extremes in the engine's scores and gates |
| OANDA practice, gold-api.com | Cross-check and display only (`reference.json`, the live chip). The engine never reads them |
| MT5 broker feed | The operator's offset and the display of entry, stop and targets in broker prices. Display only |

The roles of these series are part of the frozen engine (freeze key `1f88aad357497da4:4440d52587f5cc6b`). Changing any
of them restarts the forward test, so nothing here changes them.

## Open item (GA-37, latent, never occurred)

**What happens if spot ever fails.** The frozen fallback still exists. If both spot sources failed in a run, the engine
would price on futures, which trade about $10 to $30 above spot (the engine's own note in `quantum/notify.py`).

**Website.** Its data-quality layer marks such a run BLOCKED.

**Phone path.** It does not block such a run:
- C1 alerts would still be sent. Their `DATA:` line would name the futures source.
- The zone-watch line labels its price "Twelve Data mid" whatever the source.

**Fix.** Blocking or relabelling phone alerts on a non-spot run changes alert conditions, so it is listed for the
operator's approval and is not done here.
