package com.xauclock;

/** Cross-check for an outside spot previous close (Yahoo XAUUSD=X). Pure Java. */
final class SpotRef {
    static final double MAX_GAP = 0.0025;   // 0.25%: spot sources agree to ~0.05%; GC sits ~0.6% above spot

    private SpotRef() {}

    /**
     * Accept the outside previous close only if its current price agrees with the live spot within
     * MAX_GAP (so it is a spot quote, not futures) and both quotes are in the same session.
     */
    static boolean accept(double livePrice, long liveTimeMs, double refPrice, long refTimeMs, double refPrevClose) {
        if (!(livePrice > 0) || !(refPrice > 0) || !(refPrevClose > 0)) return false;
        if (Double.isInfinite(refPrevClose) || refTimeMs <= 0 || liveTimeMs <= 0) return false;
        if (Math.abs(refPrice - livePrice) / livePrice > MAX_GAP) return false;
        return Market.sessionOf(Market.effectiveTime(refTimeMs)) == Market.sessionOf(Market.effectiveTime(liveTimeMs));
    }

    /**
     * Stooq daily bars: accept the previous bar's close only if the latest bar's close agrees with the live spot
     * within MAX_GAP and the latest bar is no more than 4 days old (so it is today's / the last trading day's bar).
     * r = {lastClose, lastYmd, prevClose, prevYmd}.
     */
    static boolean acceptDaily(double livePrice, long nowMs, double[] r) {
        if (r == null || !(livePrice > 0) || !(r[0] > 0) || !(r[2] > 0) || Double.isInfinite(r[2])) return false;
        if (Math.abs(r[0] - livePrice) / livePrice > MAX_GAP) return false;
        long lastDayMs = ymdToUtcMs((int) r[1]);
        return lastDayMs > 0 && nowMs - lastDayMs <= 4L * 86_400_000L && lastDayMs - nowMs <= 86_400_000L
                && (int) r[3] < (int) r[1];
    }

    /**
     * The website's previous close: only when the site's price source is spot XAU/USD (Twelve Data XAU/USD or
     * Yahoo XAUUSD=X; never GC futures or SYNTHETIC) and its latest hourly close is within 1% of the live spot
     * (the site's last bar can be up to about an hour old, so the band is wider than for live quotes).
     */
    static boolean acceptSite(String priceSource, double livePrice, double[] r) {
        if (priceSource == null || r == null || !(livePrice > 0) || !(r[0] > 0) || Double.isInfinite(r[0])) return false;
        boolean spot = priceSource.startsWith("twelvedata:XAU/USD") || priceSource.contains("XAUUSD=X");
        if (!spot) return false;
        return r[1] > 0 && Math.abs(r[1] - livePrice) / livePrice <= 0.01;
    }

    static long ymdToUtcMs(int ymd) {
        java.util.Calendar c = java.util.Calendar.getInstance(java.util.TimeZone.getTimeZone("UTC"));
        c.clear();
        c.set(ymd / 10000, (ymd / 100) % 100 - 1, ymd % 100, 0, 0, 0);
        return c.getTimeInMillis();
    }
}
