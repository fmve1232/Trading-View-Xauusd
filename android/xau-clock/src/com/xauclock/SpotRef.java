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
        return Market.sessionOf(refTimeMs) == Market.sessionOf(liveTimeMs);
    }
}
