package com.xauclock;

/**
 * Records the spot previous close from the spot quotes this app itself receives (no other source, nothing
 * estimated). The close of a session is the last spot quote of that session, accepted only when it is from the
 * final 15 minutes before 17:00 New York; otherwise that session has no recorded close. The previous close is
 * given only for the session immediately before the quote's own session, so an old value is never shown.
 * Quotes received while the market is closed count for the session that just ended (Market.effectiveTime).
 * Pure Java; the state is saved and restored as a short string.
 */
final class SpotClose {
    static final long CLOSE_WINDOW_MS = 15 * 60_000L;

    private int curSession = 0;     // session of the latest quote seen
    private double curPrice = Double.NaN;
    private long curTime = 0;
    private int closeSession = 0;   // the most recent session with an accepted close
    private double closePrice = Double.NaN;

    /** Feed every good spot quote (price, the source's quote time). */
    synchronized void onQuote(double price, long timeMs) {
        if (!(price > 0) || timeMs <= 0) return;
        timeMs = Market.effectiveTime(timeMs);
        int s = Market.sessionOf(timeMs);
        if (s < curSession) return;                       // out-of-order quote from an older session
        if (s > curSession) roll();
        if (timeMs >= curTime || s > curSession) {
            curSession = s;
            curPrice = price;
            curTime = timeMs;
        }
    }

    private void roll() {
        if (curSession != 0 && curTime >= Market.sessionCloseMs(curSession) - CLOSE_WINDOW_MS
                && curTime < Market.sessionCloseMs(curSession)) {
            closeSession = curSession;
            closePrice = curPrice;
        }
    }

    /** The recorded close of the session before the one that contains timeMs, or NaN. */
    synchronized double previousCloseFor(long timeMs) {
        int s = Market.sessionOf(Market.effectiveTime(timeMs));
        int prev = Market.previousSession(s);
        if (closeSession == prev) return closePrice;
        // The latest session may have ended without a newer quote arriving yet: it qualifies the same way.
        if (curSession == prev && curTime >= Market.sessionCloseMs(curSession) - CLOSE_WINDOW_MS
                && curTime < Market.sessionCloseMs(curSession)) return curPrice;
        return Double.NaN;
    }

    synchronized String save() {
        return curSession + ";" + curPrice + ";" + curTime + ";" + closeSession + ";" + closePrice;
    }

    synchronized void restore(String s) {
        if (s == null) return;
        try {
            String[] p = s.split(";");
            int a = Integer.parseInt(p[0]); double b = Double.parseDouble(p[1]); long c = Long.parseLong(p[2]);
            int d = Integer.parseInt(p[3]); double e = Double.parseDouble(p[4]);
            curSession = a; curPrice = b; curTime = c; closeSession = d; closePrice = e;
        } catch (RuntimeException ignored) {
            // corrupt or old format: start empty
        }
    }
}
