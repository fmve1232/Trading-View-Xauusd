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
}
