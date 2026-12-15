# MT5 tick footprint from your PC ($0, display only)

The website shows a **tick footprint** under its chart: for each candle, how many times the price ticked **up** and
**down** at each price level. The numbers come from your own MetaTrader 5, through a small Expert Advisor (EA) that you
run on your PC.

```
your MT5 (XAU_Footprint_Sender EA) --HTTPS POST every 15 s--> your Cloudflare relay (/footprint)
                                                                └──► every open page of the website (strip under the chart)
```

**Optional since 14 Dec 2026.** The relay now builds a footprint itself, 24/7, from the OANDA gold prices it receives
(**Cloud 24/7** on the strip; `relay/README.md`), so the strip no longer depends on your PC. This EA still works and is
shown under **MT5 PC**: your broker's own prices and spread, while your PC is on.

## What it is, and what it is not

- **A PROXY, not orders.** A *tick* is a change in your broker's bid or ask price. Each tick is classed by the tick rule:
  - a mid price higher than the last one is an **up-tick** (counted as buying);
  - a lower one is a **down-tick** (counted as selling);
  - an unchanged one keeps the last direction.

  This is the same rule as `quantum/mt5.py`. Spot gold has no central exchange, so no source has its real traded volume
  or real buy and sell orders.
- **Display only.** The engine, the alerts, the phone notifications and the forward test never read it. It makes no
  decision and gives no signal.
- **The EA never trades.**
  - It places, changes and closes no order.
  - It does not need *Algo Trading* switched on.
  - It does not read your account number, login, password, balance or server name, and sends none of them.
  - The tests check its source for every trading and account function (`tests/test_mt5_footprint_ea.py`).
- **What leaves your PC.** For each 5-minute candle it sends:
  - the open, high, low and close of the mid price;
  - the tick count and the average spread;
  - the up-ticks and down-ticks at each $0.50 level;
  - the symbol name and your server's offset from UTC.

  Anyone who opens the website can see these counts.
- **Cost: $0.** The EA is free, MT5 is free, and the relay runs on Cloudflare's free Workers plan, which you already use
  for the live price chip. Your PC must be on, with MT5 open, for the strip to update.

## Setup (one time, about 15 minutes)

You do every step yourself. **Never paste the write key, your MT5 password or your login into a chat**, including this
one.

1. **Make a write key.** This is a random password for the footprint only. It is not your MT5 password.
   - On Windows, open *PowerShell* and run this line (it uses Windows' secure random generator):

     ```
     $b = New-Object byte[] 30; (New-Object Security.Cryptography.RNGCryptoServiceProvider).GetBytes($b); [Convert]::ToBase64String($b)
     ```

   - Copy the 40 characters it prints. You need them in steps 2 and 5.
2. **Store it in GitHub.**
   - Go to the repository's *Settings → Secrets and variables → Actions → New repository secret*.
   - Name: `FP_TOKEN`. Value: the key from step 1.
   - Save it as a **secret**, not a variable.
3. **Update the relay.**
   - Go to *Actions → stream-relay → Run workflow*. The workflow also runs by itself when this change is merged.
   - When the run finishes, its summary shows the EA's address, for example
     `https://xau-stream.<your-subdomain>.workers.dev/footprint`.
   - The secret check in the summary must say `FP_TOKEN: found`.
4. **Allow the address in MT5.**
   - In MT5, open *Tools → Options → Expert Advisors*.
   - Tick **Allow WebRequest for listed URL**.
   - Add `https://xau-stream.<your-subdomain>.workers.dev` (the address from step 3, without `/footprint`).
   - Click OK.
5. **Install the EA.**
   - In MT5, open *File → Open Data Folder*, then the folders `MQL5` → `Experts`.
   - Copy `XAU_Footprint_Sender.mq5` from this folder of the repository into `Experts`.
   - In MT5, open *Tools → MetaQuotes Language Editor*, open the file and press **F7 (Compile)**. The bottom panel must
     say **0 errors**. This file was written without a MetaTrader compiler, so this is its first compile. If it shows
     an error, send a screenshot of the error lines (they contain no account data).
   - Back in MT5, in the *Navigator* panel, right-click *Expert Advisors → Refresh*.
6. **Start it.**
   - Open an **XAUUSD** chart. Any timeframe works. Use a chart that has no other EA on it.
   - Drag **XAU_Footprint_Sender** onto the chart.
   - On the *Inputs* tab:
     - `InpUrl`: the address from step 3, ending in `/footprint`;
     - `InpToken`: the key from step 1;
     - leave the rest as they are.
   - On the *Common* tab, *Allow Algo Trading* can stay **off**: the EA never trades.
   - Click OK.
7. **Check it.**
   - The chart's top-left corner shows `Status: sending the last 12 h`, then `Status: live`.
   - In a browser, `https://xau-stream.<your-subdomain>.workers.dev/footprint` shows `stored` (the number of 5-minute
     candles held) and `last_received_ms`. It shows no prices.
   - On the website, the **Tick footprint** strip under the chart shows **LIVE**.

Your PC's clock and time zone must be right: in Windows, *Settings → Time & language*, turn on **Set time
automatically**. The EA converts your broker's server time to UTC with them. The strip shows the broker close minus the
chart's close; a large difference (more than $3) means the clock or time zone is wrong.

## Reading the strip

- **One column per candle** of the chart's timeframe. The 5-minute candles are added up to 15m, 30m, 1h or 4h. The
  newest column is on the right, and the forming candle is marked `·f`.
- **Each cell is `down-ticks × up-ticks`** in that price band.
  - Green cells have more up-ticks; red cells have more down-ticks. A stronger colour means a bigger difference.
  - The boxed cell has the most ticks in its candle.
  - The bar on a cell's left edge marks the candle's body (green or red) or its wick (grey).
- **The band size** is shown above the price column (for example `$1.00`). It is chosen so that a typical candle fills
  about 12 rows; the strip scrolls up and down.
- **Header and footer.**
  - The header gives each candle's time and its Δ (up-ticks minus down-ticks).
  - The footer gives its tick count and average spread.
  - `2/3 parts` means some 5-minute pieces are missing because the PC was off then.
- **Crosshair.** Moving the crosshair over the chart highlights that candle's column.
- **History.** The relay keeps the last 12 hours.

| Strip status | Meaning |
|---|---|
| LIVE | The EA was heard within 90 s. |
| STALE | Last heard 90 s to 3 min ago. |
| OFFLINE | Not heard for more than 3 min: MT5, the PC or the EA is off. |
| NOT CONNECTED | The relay has never received anything from the EA. |
| UNAVAILABLE | The relay is not updated yet, or the site has no relay address. |

## Troubleshooting (the EA's status line on the chart)

| Status | Fix |
|---|---|
| `MT5 blocks the address …` | Step 4: the address is not in the allowed list, or the box is not ticked. |
| `relay answered HTTP 401 …` | The key in the EA differs from the `FP_TOKEN` secret. Copy it again. |
| `relay answered HTTP 503 …` | The relay has no `FP_TOKEN` yet. Do steps 2 and 3. |
| `relay answered HTTP 400: …` | The relay refused the data. The text after it says why; send it with a screenshot. |
| `ticks not loaded yet …` | MT5 is still downloading tick history; it retries by itself. |
| `no connection …` | The internet connection, or Cloudflare, is down; it retries by itself. |

## Limits

- **The PC must be on.** While it is off, the strip shows OFFLINE and those candles have no footprint.
- **On restart, the EA sends the last 12 hours again.** It also does this after any failed send that later succeeds.
- **Request volume.**
  - While prices move, the EA sends one request every 15 s: at most 5,760 a day.
  - When nothing changes (market shut), it sends one a minute.
  - This is well under the free Workers plan's daily request limit. You can see the usage under *Workers & Pages* in the
    Cloudflare dashboard. On the free Workers plan (the one the relay's setup uses) nothing is charged; check that the
    dashboard shows that plan.
- **Your prop firm's rules on Expert Advisors still apply.** This EA never trades.
- **Not tested end to end yet.** The relay code, the website strip and the EA's algorithm are tested in the repository.
  The EA itself first compiles and runs on your PC (step 5).
