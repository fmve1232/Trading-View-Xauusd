# XAU/USD tick relay (display only)

Streams XAU/USD ticks to the website's live chip and forming candle, at most 4 updates a second. Each new page also
gets the last 4 hours of per-minute OHLC (`bars` in the hello, recorded while anyone is watching), so a page opened or
reloaded mid-bar rebuilds every candle the engine has not closed yet, a spike included (operator 2026-12-01).
The engine never reads them: signals come from closed bars, and the forward test is unaffected.

```
Finnhub WebSocket ──(one connection, key in a Worker secret)──► Cloudflare Worker + Durable Object hub
                                                                 └──► every open browser tab (wss://…/stream)
```

- **One** upstream connection. It is open while someone is watching and, with `ALWAYS_ON = "true"`, while gold trades
  (below); otherwise it closes when the last viewer leaves.
- **Only your site may connect** (`ALLOWED_ORIGINS` in `wrangler.toml`), so nobody else can spend your key.
- The **key never reaches a browser**. Messages from browsers are ignored.
- Cost: Cloudflare Workers free plan (Durable Objects included); Finnhub free plan.

**Macro panel quotes.** The same connection also subscribes to `MACRO_SYMBOLS` (`wrangler.toml`): the six
DXY currency pairs (USD/JPY among them; the site shows it inverted as JPY/USD), WTI and the US 10Y T-note. They go to browsers once a second as
`{type:"macro", q:{symbol:{p,t}}}`, only the symbols that changed. The site computes DXY from the six pairs
with the ICE formula and reads the 10Y yield's direction from the T-note price. If Finnhub does not send a
symbol on your plan, that box simply stays on its 15-minute data. `/health` lists the macro symbols.

**MT5 tick footprint (optional, operator 2026-12-13).** The Expert Advisor `mt5/XAU_Footprint_Sender.mq5`, run in the
operator's own MT5, POSTs the tick footprint of the latest 5-minute candles to `/footprint` every 15 s. Each candle
carries its up-ticks and down-ticks per price level, classed by the tick rule: a PROXY, not orders.

- **Authentication.** A request must carry `Authorization: Bearer <FP_TOKEN>`. `FP_TOKEN` is a Worker secret of 24 or
  more random characters that the operator makes; it is not a broker login. Without it, `/footprint` answers 503.
- **Checks.** Every number is checked: the 5-minute grid, prices, high / low, counts, levels on the step and inside the
  candle, and level totals equal to the candle's. A post with one bad candle is refused with the reason.
- **Fields kept.** Account fields are never read. Unknown fields are dropped.
- **Storage.** The hub keeps 12 hours, saves at most once a minute, sends them in every hello as `fp`, and sends each
  update to the open pages as `{type:"fp", now, meta, bars}`.
- **Status.** `GET /footprint` gives the counts and the last receipt time only, for checking the setup.

The site draws them under the chart (`site/app.js` `renderFp`). The setup is in `mt5/README.md`; the tests are in
`tests/relay.test.mjs`, `tests/test_site_footprint.py` and `tests/test_mt5_footprint_ea.py`.

**Cloud footprint, 24/7, no PC (operator 2026-12-14).** Operator: "I want no dependency on the PC, as my PC can get off
at any time, but I want the real-time data continuously 24/7." With `ALWAYS_ON = "true"` (`wrangler.toml`) the hub keeps
the Finnhub gold stream open whenever gold trades, with or without a viewer, and builds the same 5-minute footprint from
it. The PC's footprint stays as it was. The page shows **Cloud 24/7** by default, and **MT5 PC** is one click away.

- **What it counts.** Every OANDA gold price the relay receives from Finnhub, classed by the same tick rule as the EA and
  `quantum/mt5.py`. Prices sit on $0.50 levels.
  - An unchanged price keeps the last direction.
  - The first price after a (re)connect only seeds the rule: it is counted in the candle's ticks but not classed.
  - The feed carries no spread, so the spread cell shows `—`.
  - It is a PROXY, not orders, as the EA's footprint is.
  - OANDA's prices are not your broker's, so the counts differ from the PC's.
- **When it runs.**
  - Gold's hours are the scheduler's `goldShut` rule: shut Friday 17:00 to Sunday 18:00 New York, and 17:00 to 18:00
    New York every day.
  - While gold is shut, the stream closes unless a page is open.
  - The macro symbols are subscribed only while a page is open, so nobody watching means gold messages only.
- **Restarts.**
  - The hub sets an alarm every minute, which reopens the stream after a drop.
  - The Worker's 5-minute cron (`[triggers]`) wakes the hub after a deploy or an eviction.
  - The candles are saved at most once a minute (`fpc:<t>` keys) and kept 12 hours.
- **What a page gets.** Each hello carries them as `fpc`. The open pages get `{type:"fpc", now, meta, bars}` once a
  second while ticks arrive (operator, 18 Dec: "I want to get data live to be updated on each second"; it was every 5 s).
  Cloudflare does not bill outgoing WebSocket messages, so this costs nothing; the upstream messages and the budget are
  unchanged.
- **Safety budget (`TAPE_MAX_MSGS`, default 1,000,000 messages a UTC day; 60,000 until 15 Dec).**
  - Why: if a free-plan limit runs out, every Durable Object operation on the account fails until 00:00 UTC, the fast
    lane's included. Nothing is charged.
  - Duration: one object held open all day is 86,400 s × 128 MB = about 11,060 GB-s, against the free plan's 13,000 GB-s
    a day. The fast lane uses about 370 GB-s a day. This bound holds whatever the message count.
  - Requests: the free plan allows 100,000 a day. Cloudflare bills incoming messages on a WebSocket a Durable Object
    *accepts* at 20 messages per request. **How messages on the outbound connection to Finnhub count is not
    documented.** Measured on 15 Dec (stream-relay run 49486379457): 235,361 messages between 00:00 and 07:16 UTC, about
    9 a second, and the Durable Object still answered every call. So they do not count one request each, or the free
    100,000 would have run out. At the documented 20 messages a request, a full day at that rate (about 778,000) is
    about 39,000 requests, plus about 3,000 for the fast lane and the alarms.
  - When the day's count reaches the budget, the always-on stream stops until 00:00 UTC. A page that is open still
    streams, and the strip says PAUSED.
  - Every message counts, a viewer's included.
- **Checking it.**
  - `/health` shows `always_on` and `tape_budget`.
  - After each deploy, the `stream-relay` workflow waits up to 7 minutes and reports in its run summary: **live** (the
    stream is open, with a gold tick in the last 2 minutes), **shut** (gold is shut), or a warning. It reads only the two
    public endpoints.
  - `GET /footprint` shows `cloud`: the day's message count, the last tick time, the candles stored, and whether the
    stream is open or paused.
  - The Cloudflare dashboard (*Workers & Pages → xau-stream → Metrics*, and *Durable Objects*) shows the account's real
    usage. Check it the first days after the deploy.
  - `GET /tape` (operator, 16 Dec: "please ensure that we have an independent and cloud source of live tick data before
    implementation") gives:
    - the stream's state;
    - its per-minute gold bars (4 h);
    - its 5-minute tick candles without their price levels.

    It is read only and needs no key. It opens no stream, adds no viewer and writes nothing. It shows the same prices
    every page's hello carries.

    The hourly `tick-source-check` workflow reads it once an hour and compares it with Twelve Data, COMEX futures and
    Dukascopy (`docs/data/TICK_SOURCE_CHECK.md`). That is one Durable Object request an hour.
- **Switching it off.** Set `ALWAYS_ON = "false"` in `wrangler.toml` and push. The relay is then as before: open only
  while someone watches.
- **Measured.** The first budget, 60,000, ran out at about 02:00 UTC on 15 Dec, leaving the always-on stream paused
  (it stayed live only because a page was open). The operator approved 1,000,000 ("Yes please", 15 Dec): a full day at
  the measured rate with about 28 % to spare. If it is still reached, the strip shows PAUSED for the rest of that UTC
  day and `GET /footprint` shows the count. Check the request count in the Cloudflare dashboard the first days.

## Setup (about 10 minutes, one time)

1. **Finnhub:** sign up at https://finnhub.io and copy your API key.
2. **Cloudflare:** sign up at https://dash.cloudflare.com (free), then:
   - *My Profile → API Tokens → Create Token →* template **Edit Cloudflare Workers** → copy the token;
   - copy your **Account ID** (shown on the Workers & Pages overview page).
3. **GitHub:** go to *Settings → Secrets and variables → Actions → New repository secret*. Add three secrets:
   `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` and `FINNHUB_KEY`.
4. **Deploy:** go to *Actions → stream-relay → Run workflow*. The run summary prints the stream address,
   `wss://xau-stream.<your-subdomain>.workers.dev/stream`.
5. **Connect the site:** go to *Settings → Secrets and variables → Actions → **Variables** → New variable*,
   name it `STREAM_URL`, and paste that address. The site picks it up on its next run (within 15 minutes).

Check it at `https://xau-stream.<your-subdomain>.workers.dev/health`. It should show `{"ok":true,…,"key":true}`.
The live chip shows **stream** when ticks are arriving. Hover over it to see the relay status.

## If no ticks arrive

The chip keeps using the 60-second gold-api price, and its tooltip shows the relay status:

| Status | Meaning |
|---|---|
| `no Finnhub key configured` | The `FINNHUB_KEY` secret is missing: add it and run the workflow again. |
| `upstream: …` | Finnhub refused (e.g. the symbol is not on your plan). Try another symbol in `wrangler.toml`, e.g. `SYMBOL = "FXCM:XAU/USD"`. |
| `live`, but no ticks | The market is closed, or Finnhub sends no gold ticks on the free plan. |

Streaming gold on Finnhub's free plan has **not been verified** yet. The first deploy will show whether it works.
