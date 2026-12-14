# XAU/USD tick relay (display only)

Streams XAU/USD ticks to the website's live chip and forming candle, at most 4 updates a second. Each new page also
gets the last 4 hours of per-minute OHLC (`bars` in the hello, recorded while anyone is watching), so a page opened or
reloaded mid-bar rebuilds every candle the engine has not closed yet, a spike included (operator 2026-12-01).
The engine never reads them: signals come from closed bars, and the forward test is unaffected.

```
Finnhub WebSocket ──(one connection, key in a Worker secret)──► Cloudflare Worker + Durable Object hub
                                                                 └──► every open browser tab (wss://…/stream)
```

- **One** upstream connection, opened while someone is watching and closed when the last viewer leaves.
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
