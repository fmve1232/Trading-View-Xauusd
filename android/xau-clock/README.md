# Gold Clock (Android screen saver)

A full-screen digital clock and date, with live gold prices along the bottom:

| Tile | Source | Refresh |
|---|---|---|
| **XAU/USD spot** | `api.gold-api.com/price/XAU` (same feed as the site's live chip) | every 10 s |
| **Gold futures, COMEX GC** (front month, `GC=F`) | Yahoo Finance chart API | every 30 s |

Display only. It is not part of the engine, the forward test or the alerts, and nothing in `quantum/` or `site/` reads it.

## Install

1. Copy `dist/GoldClock.apk` to the phone and open it. Allow "install unknown apps" for the app you opened it from.
2. **As an app:** open *Gold Clock*. While it is open the screen stays on and the phone does not lock on the
   screen-off timer (window keep-screen-on flag, plus a screen wake lock held only while the clock is in front).
   If the phone is locked anyway (power button), the clock shows over the lock screen when the screen comes back
   on; unlocking still needs your PIN. Leaving the app (Home / Back) returns the phone to its normal timer.
   Keep it on the charger: a screen that never turns off uses the battery quickly. Tap anywhere to switch between 12- and 24-hour time (this also refreshes the prices).
3. **As the system screen saver:** *Settings → Display → Screen saver* (on some phones: *Daydream*, or under *Advanced*), choose **Gold Clock**, and set *When to start* (e.g. while charging). Touching the screen exits it.
   Some phones (Samsung One UI included) hide or remove the screen-saver setting. On those, open the app while charging instead.

## Design

Colours from the website's stylesheet (`site/style.css` `:root`): background `--bg` #0b0e13, clock `--text`,
date and seconds `--muted`, a thin rule in the gold `--accent`, and the price panel in `--muted` / `--dim` /
`--bull` / `--bear` / `--warn` blended toward the background so it stays discreet. Prices are in a monospace face,
as the site shows them. Live prices are not taken from the site's tick relay: it accepts only the website itself.

## What the screen shows

A large clock and the date. The gold panel at the bottom is small (about 11 sp) and in dark, muted colours, so
it is readable up close but does not catch a visitor's eye. It carries the full data:

- **XAU/USD spot** and **Gold futures, COMEX GC:** price, ▲/▼ for the direction of the last change, and the $ and %
  change against the previous close (`+37.80  +1.00%  vs prev close`).
  - GC previous close: as Yahoo reports it.
  - Spot previous close: (0) **the website** (`fmve1232.github.io/Trading-View-Xauusd/data/1h.json`, published by
    `quantum/pipeline.py`): the close of the hourly bar ending at 17:00 New York, used only when the site's
    `meta.price_source` is spot XAU/USD (Twelve Data or Yahoo XAUUSD=X; never GC futures or SYNTHETIC) and its
    latest close is within 1% of the live spot. Fetched once per session (~0.5 MB); otherwise (1) recorded by the app itself, the last spot quote in the 15 minutes before the 17:00
    New York close, so it is there when the app or screen saver was running at that time; otherwise (2) Yahoo's
    spot gold `XAUUSD=X` previous close, used only when Yahoo's current price is within 0.25% of the live spot
    (a futures price, about 0.6% above spot, fails this) and from the same session; otherwise (3) Stooq's daily
    XAUUSD bars, the previous bar's close, used only when the latest bar's close is within 0.25% of the live
    spot and that bar is at most 4 days old. With none, the tile shows "prev close n/a · W … · Y … · S …" (W = website) with the
    reason for each outside source: no previous close is estimated.
  - While the market is closed (daily break, weekend), a quote counts for the session that just ended, so at the
    weekend both tiles show Friday's price against Thursday's close.
- **Status line** per price: the source's own quote time and its age. **STALE** (muted amber) when older than
  3 min (spot) or 20 min (futures) during trading hours. **CLOSED** outside gold trading hours: Sunday 18:00 to
  Friday 17:00 New York time, daily break 17:00-18:00. Exchange holidays are not modelled; on a holiday the quote
  ages to STALE. **retrying (…)** when the last fetch failed; the last good value stays with its own time.
- **Footer:** futures minus spot, shown only while both quotes are fresh (indicative: the futures quote can lag),
  and "Gold market closed · reopens 18:00 New York" outside trading hours.
- Before the first good response a price shows "—".
- The layout moves slightly once a minute to avoid burn-in on OLED screens.

## Build

```sh
sudo apt-get install android-sdk-platform-23 aapt dalvik-exchange zipalign apksigner python3-pil openjdk-17-jdk-headless
./build.sh                      # -> dist/GoldClock.apk
JSON_JAR=json-20240303.jar ./test.sh   # off-device tests: parsers, market hours, sessions, spot close (org.json from Maven Central)
```

The signing key is `$KEYSTORE` (default `~/.goldclock/release.jks`, created on first build). It is not kept in this
public repository. An update installs over an older copy only when both are signed with the same key. Otherwise
uninstall the old one first.
