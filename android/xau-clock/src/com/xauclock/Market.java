package com.xauclock;

import java.util.Calendar;
import java.util.TimeZone;

/**
 * Gold (spot OTC and COMEX GC on Globex) trading hours, New York time:
 * Sunday 18:00 to Friday 17:00, with a daily break 17:00-18:00 Monday to Thursday.
 * Exchange holidays are not modelled; on a holiday the quote simply ages and is shown as STALE.
 */
final class Market {
    private static final TimeZone NY = TimeZone.getTimeZone("America/New_York");

    private Market() {}

    static boolean isOpen(long nowMs) {
        Calendar c = Calendar.getInstance(NY);
        c.setTimeInMillis(nowMs);
        int dow = c.get(Calendar.DAY_OF_WEEK);
        int hour = c.get(Calendar.HOUR_OF_DAY);
        switch (dow) {
            case Calendar.SATURDAY: return false;
            case Calendar.SUNDAY:   return hour >= 18;
            case Calendar.FRIDAY:   return hour < 17;
            default:                return hour != 17;     // Mon-Thu: 17:00-17:59 break
        }
    }

    /**
     * The trading session a moment belongs to, as the New York date (yyyymmdd) of the 17:00 close that ends it.
     * 17:00 or later rolls to the next day; a Saturday or Sunday session id rolls to Monday.
     */
    static int sessionOf(long ms) {
        Calendar c = Calendar.getInstance(NY);
        c.setTimeInMillis(ms);
        if (c.get(Calendar.HOUR_OF_DAY) >= 17) c.add(Calendar.DAY_OF_MONTH, 1);
        int dow = c.get(Calendar.DAY_OF_WEEK);
        if (dow == Calendar.SATURDAY) c.add(Calendar.DAY_OF_MONTH, 2);
        else if (dow == Calendar.SUNDAY) c.add(Calendar.DAY_OF_MONTH, 1);
        return ymd(c);
    }

    /** 17:00 New York on the session's date, in epoch ms. */
    static long sessionCloseMs(int session) {
        Calendar c = Calendar.getInstance(NY);
        c.clear();
        c.set(session / 10000, (session / 100) % 100 - 1, session % 100, 17, 0, 0);
        return c.getTimeInMillis();
    }

    /** The session before this one: the previous weekday (holidays are not modelled). */
    static int previousSession(int session) {
        Calendar c = Calendar.getInstance(NY);
        c.clear();
        c.set(session / 10000, (session / 100) % 100 - 1, session % 100, 12, 0, 0);
        do { c.add(Calendar.DAY_OF_MONTH, -1); }
        while (c.get(Calendar.DAY_OF_WEEK) == Calendar.SATURDAY || c.get(Calendar.DAY_OF_WEEK) == Calendar.SUNDAY);
        return ymd(c);
    }

    /** The most recent 17:00 New York close at or before ms (weekdays only; holidays not modelled). */
    static long lastCloseAtOrBefore(long ms) {
        Calendar c = Calendar.getInstance(NY);
        c.setTimeInMillis(ms);
        c.set(Calendar.HOUR_OF_DAY, 17);
        c.set(Calendar.MINUTE, 0);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        if (c.getTimeInMillis() > ms) c.add(Calendar.DAY_OF_MONTH, -1);
        while (c.get(Calendar.DAY_OF_WEEK) == Calendar.SATURDAY || c.get(Calendar.DAY_OF_WEEK) == Calendar.SUNDAY)
            c.add(Calendar.DAY_OF_MONTH, -1);
        return c.getTimeInMillis();
    }

    /**
     * The moment a quote counts for: itself while the market is open; while it is closed (daily break, weekend),
     * the last instant of the session that just ended. So on a weekend both spot and futures compare Friday's
     * price with Thursday's close, as the futures source does.
     */
    static long effectiveTime(long ms) {
        return isOpen(ms) ? ms : lastCloseAtOrBefore(ms) - 1;
    }

    private static int ymd(Calendar c) {
        return c.get(Calendar.YEAR) * 10000 + (c.get(Calendar.MONTH) + 1) * 100 + c.get(Calendar.DAY_OF_MONTH);
    }
}
