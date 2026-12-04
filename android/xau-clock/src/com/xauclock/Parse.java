package com.xauclock;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/** Pure parsing of the two sources (no Android classes besides org.json), so it can be tested off-device. */
final class Parse {
    private Parse() {}

    /** gold-api.com: {"price": 4212.3, "updatedAt": "2026-12-04T10:15:30Z", ...} -> {price, sourceTimeMs}. */
    static double[] spot(String body) throws Exception {
        JSONObject j = new JSONObject(body);
        double p = j.getDouble("price");
        if (!valid(p)) throw new Exception("bad price");
        return new double[] {p, parseIso(j.optString("updatedAt", ""))};
    }

    /**
     * Yahoo chart API: chart.result[0].meta.regularMarketPrice / regularMarketTime (s) / chartPreviousClose,
     * falling back to the last non-null 1-minute close -> {price, sourceTimeMs, prevClose or NaN}.
     */
    static double[] futures(String body) throws Exception {
        JSONObject chart = new JSONObject(body).getJSONObject("chart");
        JSONArray res = chart.optJSONArray("result");
        if (res == null || res.length() == 0) throw new Exception("no result");
        JSONObject r0 = res.getJSONObject(0);
        JSONObject meta = r0.getJSONObject("meta");
        double p = meta.optDouble("regularMarketPrice", Double.NaN);
        long ts = meta.optLong("regularMarketTime", 0) * 1000L;
        if (!valid(p)) {
            p = Double.NaN;
            ts = 0;
            JSONArray t = r0.optJSONArray("timestamp");
            JSONObject ind = r0.optJSONObject("indicators");
            JSONArray q = ind == null ? null : ind.optJSONArray("quote");
            JSONArray c = q == null || q.length() == 0 ? null : q.getJSONObject(0).optJSONArray("close");
            if (c != null) {
                for (int i = c.length() - 1; i >= 0; i--) {
                    if (!c.isNull(i)) {
                        p = c.getDouble(i);
                        ts = t != null && i < t.length() ? t.getLong(i) * 1000L : 0;
                        break;
                    }
                }
            }
        }
        if (!valid(p)) throw new Exception("no price");
        double pc = meta.optDouble("chartPreviousClose", Double.NaN);
        if (!valid(pc)) pc = meta.optDouble("previousClose", Double.NaN);
        if (!valid(pc)) pc = Double.NaN;
        return new double[] {p, ts, pc};
    }

    /**
     * Stooq daily CSV (Date,Open,High,Low,Close[,Volume]) -> {lastClose, lastYmd, prevClose, prevYmd} from the
     * last two rows. Anything else (a "No data" page, a limit notice, HTML) is rejected.
     */
    static double[] stooqDaily(String body) throws Exception {
        String[] lines = body.trim().split("\\r?\\n");
        if (lines.length < 3 || !lines[0].trim().toLowerCase(java.util.Locale.US).startsWith("date,open,high,low,close"))
            throw new Exception(lines.length == 0 ? "empty" : "not csv");
        double[] last = stooqRow(lines[lines.length - 1]);
        double[] prev = stooqRow(lines[lines.length - 2]);
        return new double[] {last[1], last[0], prev[1], prev[0]};
    }

    /** "2026-12-04,3750.1,3790.0,3745.2,3787.1" -> {20261204, close}. */
    private static double[] stooqRow(String line) throws Exception {
        String[] f = line.trim().split(",");
        if (f.length < 5 || !f[0].matches("\\d{4}-\\d{2}-\\d{2}")) throw new Exception("bad row");
        int ymd = Integer.parseInt(f[0].replace("-", ""));
        double c = Double.parseDouble(f[4]);
        if (!valid(c)) throw new Exception("bad close");
        return new double[] {ymd, c};
    }

    /**
     * The website's data/1h.json (GitHub Pages, written by quantum/pipeline.py): meta.price_source and the hourly
     * chart (chart.t = bar open, epoch s; chart.c = close). Returns {prevClose, lastClose, lastBarOpenMs} where
     * prevClose is the close of the bar that ends at 17:00 New York of the session before liveTimeMs's session
     * (NaN if that bar is not in the file), and the price source as text in src[0].
     */
    static double[] site1h(String body, long liveTimeMs, String[] src) throws Exception {
        JSONObject j = new JSONObject(body);
        String ps = j.getJSONObject("meta").optString("price_source", "");
        if (src != null && src.length > 0) src[0] = ps;
        JSONObject ch = j.getJSONObject("chart");
        JSONArray t = ch.getJSONArray("t");
        JSONArray c = ch.getJSONArray("c");
        int n = Math.min(t.length(), c.length());
        if (n == 0) throw new Exception("no bars");
        int last = n - 1;
        while (last >= 0 && c.isNull(last)) last--;
        if (last < 0) throw new Exception("no closes");
        int session = Market.sessionOf(Market.effectiveTime(liveTimeMs));
        long wantOpenS = Market.sessionCloseMs(Market.previousSession(session)) / 1000L - 3600L;
        double prev = Double.NaN;
        for (int i = last; i >= 0; i--) {
            long ti = t.getLong(i);
            if (ti == wantOpenS) {
                if (!c.isNull(i)) prev = c.getDouble(i);
                break;
            }
            if (ti < wantOpenS) break;
        }
        if (!valid(prev)) prev = Double.NaN;
        return new double[] {prev, c.getDouble(last), t.getLong(last) * 1000L};
    }

    private static boolean valid(double v) {
        return v > 0 && !Double.isInfinite(v);   // false for NaN too
    }

    /** ISO-8601 like 2026-12-04T10:15:30Z, with optional fraction or +hh:mm offset. 0 if unparseable. */
    static long parseIso(String s) {
        if (s == null || s.isEmpty()) return 0;
        String x = s.trim().replaceFirst("\\.\\d+", "");
        if (x.endsWith("Z")) x = x.substring(0, x.length() - 1) + "+0000";
        else x = x.replaceFirst("([+-]\\d\\d):(\\d\\d)$", "$1$2");
        try {
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssZ", Locale.US);
            f.setTimeZone(TimeZone.getTimeZone("UTC"));
            f.setLenient(false);
            Date d = f.parse(x);
            return d == null ? 0 : d.getTime();
        } catch (Exception e) {
            return 0;
        }
    }
}
