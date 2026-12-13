# QPEE-SW1 step 2: Dukascopy data access and terms (2026-12-11)

## Access (route A, approved by the operator 2026-12-10)

- **Network.** `datafeed.dukascopy.com` was added to this session's environment (Default) through the approval card.
- **Behaviour of the feed.**
  - The first two requests were refused: HTTP 429, "Too Many Requests. For instructions, see: https://wiki.dukascopy.com/en/development/data-export/".
  - A single retry minutes later returned the file normally: HTTP 200, 16,470 bytes.
  - **The free feed serves files but throttles quick requests.**
- **What Dukascopy documents for bulk downloads.** Its data-export page describes an Amazon S3 archive set to **Requester Pays**: the downloader pays AWS for every request and transfer, which needs an AWS account with payment details.
  - **Not used:** zero expenditure is mandatory (operator, 2026-11 / 2026-12).
- **Third-party reports, not confirmed by Dukascopy.** Some developers say the free feed has refused bulk downloads since October 2026 (HTTP 202 / 429) or sits behind a bot challenge.
- **What the downloader does about it.** One request at a time, an adaptive pause, a growing back-off after any refusal, and a stop after eight refusals in a row. It never tries to get round a refusal, and it uses no other host and no disguised client.
- **If the feed stops serving:** the registration's route B (the operator's PC) applies, with the same downloader.

## Terms (read through search excerpts; the pages themselves are blocked from this session)

| Source | What it says (excerpt) | Bearing on this study |
|---|---|---|
| [Dukascopy Bank SA, Terms of Use](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) | use limited to "your own non-commercial use and benefit"; "You may not recirculate, redistribute or publish the analysis and presentation included in the WEBSITE without DUKASCOPY's prior written consent." | Private, non-commercial research; the data is never redistributed or published; only aggregate statistics are committed. |
| [Dukascopy Europe, Terms of Use](https://www.dukascopy.com/europe/english/legal-pages/terms-of-use/) | the website and its information "may not be used to construct a database of any kind, nor may it be stored in databases for access by you or any third party." | **Open question for the operator.** The study keeps a private local cache of the files to analyse them. That is the Europe entity's website text; the datafeed is the Swiss bank's. Its application to a private research cache is not established. |
| [Dukascopy wiki, Historical Price Data](https://wiki.dukascopy.com/en/development/data-export) | bulk access through an S3 bucket with **Requester Pays** (`aws s3 sync --request-payer requester`) | Paid, so not used. |

## Data rule kept in the code

- The cache must be **outside the repository** (`qpee_sweep_data.main` refuses a path inside it).
- Raw files and minute bars are never committed. Only aggregate results go to `research/results/`.

## Disclosure

- **One hour checked.** 2015-05-04 10:00 UTC (development partition) was decoded once to check the file format and the price divisor: 4,284 ticks, ask $1,183.439, bid $1,183.139, so the divisor is 1,000.
- No event, feature or outcome has been computed.

## Route A pilot (2026-12-11, cloud session)

Two trading days were requested politely: one file at a time, at least 0.5 s apart, backing off on every refusal. The pilot ran for 30 minutes from 17:52 UTC.

- **Fetched:** 13 of 48 hour files, about 26 files per hour. The feed let a few files through, then reset connections during the TLS handshake or answered HTTP 503 for several minutes at a time.
- **Files check out:** the 13 files decode correctly (4 Jan 2010: bid $1,093–$1,118, median spread about $0.50, no crossed quotes, every tick inside its hour). This checks the data only; no event or outcome was formed.
- **Timeline at that rate:**
  - development + validation (2010–2017) need 50,460 hour files, about 80 days;
  - all 10 years need 63,092 files, about 100 days.
- **Verdict:** route A is not workable from this cloud session. The registration's fallback is route B: download on the operator's own PC.

## GitHub runner probe (2026-12-11)

Four GitHub runners each requested one trading day (24 hour files), one request at a time.

- **Result:** 31 of 96 requests answered HTTP 200, each taking 6–27 s. The rest got HTTP 503 or timed out, so each runner manages about 150 files per hour.
- **What that means:** one runner would need about 17 days for 63,092 files. Spreading the download over many runners to beat that per-server limit would circumvent Dukascopy's rate limiting, so it was not done.
- **Outcome:** the study moved to HistData under amendment QPEE-SW1-A1. Nothing from these responses was stored.
