# Gold Clock (Android screen saver)

A full-screen digital clock and date, with live gold prices along the bottom:

| Tile | Source | Refresh |
|---|---|---|
| **XAU/USD spot** | `api.gold-api.com/price/XAU` (same feed as the site's live chip) | every 10 s |
| **Gold futures, COMEX GC** (front month, `GC=F`) | Yahoo Finance chart API | every 30 s |

Display only. It is not part of the engine, the forward test or the alerts, and nothing in `quantum/` or `site/` reads it.

## Install

1. Copy `dist/GoldClock.apk` to the phone and open it. Allow "install unknown apps" for the app you opened it from.
2. **As an app:** open *Gold Clock*. The screen stays on. Tap anywhere to switch between 12- and 24-hour time (this also refreshes the prices).
3. **As the system screen saver:** *Settings → Display → Screen saver* (on some phones: *Daydream*, or under *Advanced*), choose **Gold Clock**, and set *When to start* (e.g. while charging). Touching the screen exits it.
   Some phones (Samsung One UI included) hide or remove the screen-saver setting. On those, open the app while charging instead.

## What the screen shows

A large clock and the date. The prices are one small, dark-grey line at the bottom edge, made to be read up close
by the owner and not to catch a visitor's eye. No label says "gold":

```
XAU 4,212.35 ▲ 8s    GC 4,240.10 +0.27% 9m
```

- `XAU`: spot price, ▲/▼ = direction of the last change.
- `GC`: futures price and % change against the previous close Yahoo reports.
- `8s`, `9m`: the age of each quote, by the source's own timestamp.
- `!` after the age: the quote is stale (older than 3 min for spot, 20 min for futures) while the market is open.
- `?`: the last fetch failed. The last good value stays, with its age.
- `closed`: outside gold trading hours (Sunday 18:00 to Friday 17:00 New York time, daily break 17:00-18:00).
  Exchange holidays are not modelled; on a holiday the age grows and `!` appears.
- `—`: no price received yet. No price is estimated or filled in.
- The layout moves slightly once a minute to avoid burn-in on OLED screens.

## Build

```sh
sudo apt-get install android-sdk-platform-23 aapt dalvik-exchange zipalign apksigner python3-pil openjdk-17-jdk-headless
./build.sh                      # -> dist/GoldClock.apk
JSON_JAR=json-20240303.jar ./test.sh   # off-device tests of the parsers and the market hours (org.json from Maven Central)
```

The signing key is `$KEYSTORE` (default `~/.goldclock/release.jks`, created on first build). It is not kept in this
public repository. An update installs over an older copy only when both are signed with the same key. Otherwise
uninstall the old one first.
