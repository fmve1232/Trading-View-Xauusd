// XAU/USD site scheduler: a Cloudflare Worker cron (free plan) that starts the quantum-site
// workflow one minute after each 15-minute bar closes.
//
// Why: GitHub's own cron starts scheduled runs late or drops them (1-2 Oct 2026: 100 of 153 runs,
// median gap 23 min), so on the NFP release of 2 Oct the site was 25 minutes behind. A
// workflow_dispatch call starts a run within seconds. GitHub's cron stays as the backup; its runs
// stand down when a dispatched run started in the last 15 minutes (the `gate` job).
//
// Secret (Worker): GH_DISPATCH_TOKEN, a fine-grained GitHub token for THIS repository only, with
// "Actions: Read and write" and nothing else. It never reaches the site or the repository.
// Every 15 minutes, not 5: four Twelve Data calls a run x 96 runs = 384 of the free 800 a day.

const DOW = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };

// Gold is shut Friday 17:00 -> Sunday 18:00 New York and 17:00-18:00 Monday-Thursday: the same
// rule as quantum/data/sources.gold_shut.
// Exchange holidays, last close to next open: a copy of quantum/holidays.py CLOSED (tests/test_holidays.py keeps them equal).
export const HOLIDAYS = [["2026-12-24T18:45Z", "2026-12-27T23:00Z"], ["2026-12-31T22:00Z", "2027-01-03T23:00Z"], ["2027-03-25T21:00Z", "2027-03-28T22:00Z"]];
const holiday = (d) => HOLIDAYS.some(([a, b]) => d >= new Date(a) && d < new Date(b));

export function goldShut(d) {
  if (holiday(d)) return true;
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", weekday: "short", hour: "numeric", hourCycle: "h23" })
    .formatToParts(d).map((x) => [x.type, x.value]));
  const wd = DOW[p.weekday], h = Number(p.hour);
  return wd === 6 || (wd === 5 && h >= 17) || (wd === 0 && h < 18) || (wd >= 1 && wd <= 4 && h === 17);
}

// A slot runs when gold trades at the slot OR traded two minutes before it: the :01 slot after the
// 17:00 New York close carries the bar that just closed (the last 15m bar of the day, and the 30m /
// 1h / 4h bars closing at the daily close), so its stages reach the phone at once. Until 2026-11-25
// that slot was skipped and left to GitHub's backup cron, which did not start on 23 or 24 Nov: the
// next run was 18:01, an hour late, and those stages were recorded LATE and never sent.
export function runSlot(d) {
  return !goldShut(d) || !goldShut(new Date(d.getTime() - 2 * 60 * 1000));
}

export async function dispatch(env, fetchImpl = fetch) {
  const r = await fetchImpl(`https://api.github.com/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/dispatches`, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, Accept: "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "xau-scheduler" },
    body: JSON.stringify({ ref: env.REF }),
  });
  return r.status;      // 204 = started
}

// Diagnostics without side effects (GET /check). It answers:
// (1) can the token READ the workflow?
// (2) may it DISPATCH? A dispatch to a branch that does not exist returns 422 "No ref found" when
//     the token has Actions write, and 403/404 when it does not. No run is ever started.
// The token itself is never returned; GitHub's message and its permission/expiry headers are.
export async function check(env, fetchImpl = fetch) {
  if (!env.GH_DISPATCH_TOKEN) return { token_set: false };
  const hd = { Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, Accept: "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "xau-scheduler" };
  const base = `https://api.github.com/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}`;
  const msg = async (r) => { try { const j = await r.json(); return String(j.message || j.state || j.name || "").slice(0, 160); } catch (e) { return ""; } };
  const rd = await fetchImpl(base, { headers: hd });
  const wr = await fetchImpl(`${base}/dispatches`, { method: "POST", headers: hd, body: JSON.stringify({ ref: "xau-scheduler-permission-check-no-such-branch" }) });
  const verdict = wr.status === 422 ? "OK: the token may dispatch this workflow"
    : wr.status === 401 ? "BAD TOKEN: expired, revoked or mistyped"
    : wr.status === 403 || wr.status === 404 ? "NO PERMISSION: needs this repository selected and Actions: Read and write"
    : `UNEXPECTED HTTP ${wr.status}`;
  return { token_set: true, verdict, read_status: rd.status, read_message: await msg(rd), dispatch_probe_status: wr.status,
           dispatch_probe_message: await msg(wr), accepted_permissions: wr.headers.get("x-accepted-github-permissions") || rd.headers.get("x-accepted-github-permissions") || "",
           token_expiry: rd.headers.get("github-authentication-token-expiration") || "", repo: env.REPO, workflow: env.WORKFLOW, ref: env.REF };
}

export default {
  async scheduled(event, env, ctx) {
    const when = new Date(event.scheduledTime);
    if (!runSlot(when)) { console.log(`${when.toISOString()} gold shut: no run`); return; }
    if (!env.GH_DISPATCH_TOKEN) { console.log("GH_DISPATCH_TOKEN not set"); return; }
    const st = await dispatch(env);
    console.log(`${when.toISOString()} dispatch -> HTTP ${st}`);   // never logs the token
  },
  async fetch(req, env) {
    const path = req ? new URL(req.url).pathname : "/";
    const body = path === "/check" ? await check(env) : { service: "xau-scheduler", now: new Date().toISOString(), gold_shut: goldShut(new Date()) };
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json", "cache-control": "no-store" } });
  },
};
