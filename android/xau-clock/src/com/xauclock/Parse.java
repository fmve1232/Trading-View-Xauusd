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
