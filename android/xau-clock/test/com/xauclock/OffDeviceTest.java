package com.xauclock;

import java.util.Calendar;
import java.util.TimeZone;

/**
 * Off-device checks of Parse and Market (run by test.sh on a plain JVM with the reference org.json).
 * The payloads follow the documented shapes; they are not live responses.
 */
public final class OffDeviceTest {
    static int fails = 0;
    static void ok(boolean c, String m) { System.out.println((c ? "PASS " : "FAIL ") + m); if (!c) fails++; }
    static boolean threw(Runnable r) { try { r.run(); return false; } catch (RuntimeException e) { return true; } }
    static double[] sp(String s) { try { return Parse.spot(s); } catch (Exception e) { throw new RuntimeException(e); } }
    static double[] fu(String s) { try { return Parse.futures(s); } catch (Exception e) { throw new RuntimeException(e); } }

    static long ny(int y, int mo, int d, int h, int mi) {
        Calendar c = Calendar.getInstance(TimeZone.getTimeZone("America/New_York"));
        c.clear(); c.set(y, mo - 1, d, h, mi, 0);
        return c.getTimeInMillis();
    }

    public static void main(String[] a) {
        // spot
        double[] s = sp("{\"name\":\"Gold\",\"price\":4212.35,\"symbol\":\"XAU\",\"updatedAt\":\"2026-12-04T10:15:30Z\"}");
        ok(s[0] == 4212.35, "spot price");
        ok((long) s[1] == 1796379330000L, "spot updatedAt Z -> epoch ms");
        ok((long) sp("{\"price\":1,\"updatedAt\":\"2026-12-04T10:15:30.123Z\"}")[1] == 1796379330000L, "fractional seconds");
        ok((long) sp("{\"price\":1,\"updatedAt\":\"2026-12-04T05:15:30-05:00\"}")[1] == 1796379330000L, "offset -05:00");
        ok(sp("{\"price\":1}")[1] == 0, "missing updatedAt -> 0 (screen falls back to fetch time)");
        ok(sp("{\"price\":1,\"updatedAt\":\"garbage\"}")[1] == 0, "bad updatedAt -> 0");
        ok(threw(new Runnable() { public void run() { sp("{\"price\":0}"); } }), "zero price rejected");
        ok(threw(new Runnable() { public void run() { sp("{\"price\":-5}"); } }), "negative price rejected");
        ok(threw(new Runnable() { public void run() { sp("{\"error\":\"rate limit\"}"); } }), "error body rejected");
        ok(threw(new Runnable() { public void run() { sp("<html>"); } }), "HTML rejected");

        // futures
        String meta = "{\"chart\":{\"result\":[{\"meta\":{\"symbol\":\"GC=F\",\"regularMarketPrice\":4240.1,"
                + "\"regularMarketTime\":1796379300,\"chartPreviousClose\":4228.6},"
                + "\"timestamp\":[1796379240,1796379300],\"indicators\":{\"quote\":[{\"close\":[4239.0,null]}]}}],\"error\":null}}";
        double[] f = fu(meta);
        ok(f[0] == 4240.1 && (long) f[1] == 1796379300000L && f[2] == 4228.6, "futures from meta");
        String noMeta = "{\"chart\":{\"result\":[{\"meta\":{\"symbol\":\"GC=F\",\"previousClose\":4200},"
                + "\"timestamp\":[1796379240,1796379300],\"indicators\":{\"quote\":[{\"close\":[4239.0,null]}]}}],\"error\":null}}";
        f = fu(noMeta);
        ok(f[0] == 4239.0 && (long) f[1] == 1796379240000L, "fallback: last non-null close and its own time");
        ok(f[2] == 4200, "fallback prevClose from previousClose");
        f = fu("{\"chart\":{\"result\":[{\"meta\":{\"regularMarketPrice\":4240.1}}],\"error\":null}}");
        ok(Double.isNaN(f[2]) && f[1] == 0, "no prevClose -> NaN, no time -> 0");
        ok(threw(new Runnable() { public void run() { fu("{\"chart\":{\"result\":null,\"error\":{\"code\":\"Not Found\"}}}"); } }), "chart.error rejected");
        ok(threw(new Runnable() { public void run() { fu("{\"chart\":{\"result\":[{\"meta\":{}}]}}"); } }), "no price anywhere rejected");
        ok(threw(new Runnable() { public void run() { fu("Too Many Requests"); } }), "429 text body rejected");

        // market hours (New York)
        ok(!Market.isOpen(ny(2026, 12, 5, 12, 0)), "Saturday closed");
        ok(!Market.isOpen(ny(2026, 12, 6, 17, 59)), "Sunday 17:59 closed");
        ok(Market.isOpen(ny(2026, 12, 6, 18, 0)), "Sunday 18:00 open");
        ok(Market.isOpen(ny(2026, 12, 7, 16, 59)), "Monday 16:59 open");
        ok(!Market.isOpen(ny(2026, 12, 7, 17, 30)), "Monday 17:30 daily break");
        ok(Market.isOpen(ny(2026, 12, 7, 18, 0)), "Monday 18:00 open");
        ok(Market.isOpen(ny(2026, 12, 4, 16, 59)), "Friday 16:59 open");
        ok(!Market.isOpen(ny(2026, 12, 4, 17, 0)), "Friday 17:00 closed");
        ok(!Market.isOpen(ny(2026, 12, 4, 20, 0)), "Friday 20:00 closed");
        ok(Market.isOpen(ny(2026, 7, 8, 3, 0)), "summer (EDT) Wednesday 03:00 open");

        // sessions (New York 17:00 close)
        ok(Market.sessionOf(ny(2026, 12, 4, 16, 59)) == 20261204, "Fri 16:59 -> Fri session");
        ok(Market.sessionOf(ny(2026, 12, 4, 17, 0)) == 20261207, "Fri 17:00 -> Mon session");
        ok(Market.sessionOf(ny(2026, 12, 6, 18, 30)) == 20261207, "Sun 18:30 -> Mon session");
        ok(Market.sessionOf(ny(2026, 12, 8, 19, 0)) == 20261209, "Tue 19:00 -> Wed session");
        ok(Market.previousSession(20261207) == 20261204, "Mon's previous session is Fri");
        ok(Market.previousSession(20261209) == 20261208, "Wed's previous session is Tue");
        ok(Market.previousSession(20270101) == 20261231, "across the year end");
        ok(Market.sessionCloseMs(20261204) == ny(2026, 12, 4, 17, 0), "session close is 17:00 NY");

        // recorded spot close
        SpotClose r = new SpotClose();
        r.onQuote(4200.0, ny(2026, 12, 8, 10, 0));
        r.onQuote(4210.5, ny(2026, 12, 8, 16, 58));                      // last quote of Tue, in the window
        ok(r.previousCloseFor(ny(2026, 12, 8, 18, 5)) == 4210.5, "Tue close available before any Wed quote");
        r.onQuote(4215.0, ny(2026, 12, 8, 18, 5));                       // Wed session begins
        ok(r.previousCloseFor(ny(2026, 12, 8, 18, 5)) == 4210.5, "Wed uses Tue close 4210.50");
        r.onQuote(4230.0, ny(2026, 12, 9, 12, 0));
        ok(r.previousCloseFor(ny(2026, 12, 9, 12, 0)) == 4210.5, "still Tue close at Wed noon");
        ok(Double.isNaN(r.previousCloseFor(ny(2026, 12, 10, 12, 0))), "Thu: no recorded Wed close -> NaN (never an older close)");
        SpotClose g = new SpotClose();
        g.onQuote(4200.0, ny(2026, 12, 8, 15, 0));                        // app stopped long before the close
        g.onQuote(4215.0, ny(2026, 12, 8, 19, 0));
        ok(Double.isNaN(g.previousCloseFor(ny(2026, 12, 8, 19, 0))), "last quote 2 h before the close is not a close");
        SpotClose w = new SpotClose();
        w.onQuote(4300.0, ny(2026, 12, 4, 16, 55));                       // Friday close
        w.onQuote(4320.0, ny(2026, 12, 6, 18, 2));                        // Sunday open, Monday session
        ok(w.previousCloseFor(ny(2026, 12, 6, 18, 2)) == 4300.0, "weekend: Mon session uses Fri close");
        SpotClose o = new SpotClose();
        o.onQuote(4210.5, ny(2026, 12, 8, 16, 58));
        o.onQuote(4215.0, ny(2026, 12, 8, 18, 5));
        o.onQuote(4100.0, ny(2026, 12, 8, 16, 59));                       // late, out-of-order quote
        ok(o.previousCloseFor(ny(2026, 12, 8, 18, 5)) == 4210.5, "out-of-order older quote ignored");
        SpotClose back = new SpotClose();
        back.restore(o.save());
        ok(back.previousCloseFor(ny(2026, 12, 8, 18, 5)) == 4210.5, "save / restore keeps the close");
        SpotClose bad = new SpotClose();
        bad.restore("garbage");
        ok(Double.isNaN(bad.previousCloseFor(ny(2026, 12, 8, 18, 5))), "corrupt saved state -> empty");

        // Yahoo spot cross-check
        long t0 = ny(2026, 12, 9, 10, 0);
        ok(SpotRef.accept(3787.11, t0, 3788.0, t0 - 60_000, 3750.0), "Yahoo spot within 0.25% accepted");
        ok(!SpotRef.accept(3787.11, t0, 3808.70, t0, 3770.9), "futures-like price (+0.57%) rejected");
        ok(!SpotRef.accept(3787.11, t0, 3788.0, ny(2026, 12, 8, 10, 0), 3750.0), "different session rejected");
        ok(!SpotRef.accept(3787.11, t0, 3788.0, t0, Double.NaN), "missing prev close rejected");
        ok(!SpotRef.accept(3787.11, t0, 3788.0, 0, 3750.0), "missing Yahoo time rejected");

        // effective time: closed hours count for the session that just ended
        ok(Market.lastCloseAtOrBefore(ny(2026, 12, 5, 10, 0)) == ny(2026, 12, 4, 17, 0), "Sat -> last close Fri 17:00");
        ok(Market.lastCloseAtOrBefore(ny(2026, 12, 7, 9, 0)) == ny(2026, 12, 4, 17, 0), "Mon 09:00 -> last close Fri");
        ok(Market.lastCloseAtOrBefore(ny(2026, 12, 8, 17, 30)) == ny(2026, 12, 8, 17, 0), "Tue break -> Tue 17:00");
        ok(Market.effectiveTime(ny(2026, 12, 8, 10, 0)) == ny(2026, 12, 8, 10, 0), "open: time unchanged");
        ok(Market.sessionOf(Market.effectiveTime(ny(2026, 12, 5, 12, 0))) == 20261204, "Saturday quote counts for Fri session");
        ok(Market.sessionOf(Market.effectiveTime(ny(2026, 12, 8, 17, 30))) == 20261208, "daily-break quote counts for the day that closed");
        SpotClose we = new SpotClose();
        we.onQuote(4290.0, ny(2026, 12, 3, 16, 57));                      // Thu close
        we.onQuote(4300.0, ny(2026, 12, 4, 12, 0));                       // Fri
        we.onQuote(4301.0, ny(2026, 12, 5, 9, 0));                        // Saturday, frozen price, new timestamp
        ok(we.previousCloseFor(ny(2026, 12, 5, 9, 0)) == 4290.0, "weekend: Fri price vs Thu close, like futures");
        ok(we.previousCloseFor(ny(2026, 12, 6, 18, 30)) == 4301.0, "Sunday open: Mon session vs Fri close (Saturday quote = Fri close)");

        // Stooq daily
        String csv = "Date,Open,High,Low,Close\n2026-12-02,3700,3720,3690,3710.4\n2026-12-03,3710,3760,3705,3748.9\n2026-12-04,3749,3795,3740,3786.0\n";
        double[] st;
        try { st = Parse.stooqDaily(csv); } catch (Exception e) { st = null; }
        ok(st != null && st[0] == 3786.0 && st[1] == 20261204 && st[2] == 3748.9 && st[3] == 20261203, "Stooq last two rows");
        String csvV = "Date,Open,High,Low,Close,Volume\r\n2026-12-03,1,2,1,3748.9,0\r\n2026-12-04,1,2,1,3786.0,0\r\n";
        try { st = Parse.stooqDaily(csvV); } catch (Exception e) { st = null; }
        ok(st != null && st[2] == 3748.9, "Stooq with Volume column and CRLF");
        ok(threw(new Runnable() { public void run() { try { Parse.stooqDaily("No data"); } catch (Exception e) { throw new RuntimeException(e); } } }), "Stooq 'No data' rejected");
        ok(threw(new Runnable() { public void run() { try { Parse.stooqDaily("Exceeded the daily hits limit"); } catch (Exception e) { throw new RuntimeException(e); } } }), "Stooq limit notice rejected");
        ok(threw(new Runnable() { public void run() { try { Parse.stooqDaily("<html><body>captcha</body></html>"); } catch (Exception e) { throw new RuntimeException(e); } } }), "Stooq HTML rejected");
        double[] good = {3786.0, 20261204, 3748.9, 20261203};
        long now4 = ny(2026, 12, 4, 15, 0);
        ok(SpotRef.acceptDaily(3787.11, now4, good), "Stooq accepted: last close within 0.25%, bar is today");
        ok(!SpotRef.acceptDaily(3787.11, now4, new double[] {3700.0, 20261204, 3690.0, 20261203}), "Stooq last close 2.3% off rejected");
        ok(!SpotRef.acceptDaily(3787.11, ny(2026, 12, 12, 15, 0), good), "Stooq bar 8 days old rejected");
        ok(!SpotRef.acceptDaily(3787.11, now4, new double[] {3786.0, 20261204, 3748.9, 20261204}), "Stooq rows out of order rejected");
        ok(SpotRef.accept(3787.11, ny(2026, 12, 5, 10, 0), 3787.0, ny(2026, 12, 4, 16, 59), 3750.0), "weekend: Yahoo Fri quote vs Saturday spot accepted");

        // website data/1h.json
        long live = ny(2026, 12, 4, 15, 30);                                   // Fri session; previous = Thu
        long thu16 = ny(2026, 12, 3, 16, 0) / 1000L, thu17 = ny(2026, 12, 3, 17, 0) / 1000L, fri15 = ny(2026, 12, 4, 15, 0) / 1000L;
        String site = "{\"meta\":{\"price_source\":\"twelvedata:XAU/USD\"},\"chart\":{\"t\":[" + (thu16 - 3600) + "," + thu16 + ","
                + thu17 + "," + fri15 + "],\"c\":[3740.0,3748.25,3749.0,3786.4]}}";
        String[] src = new String[1];
        double[] wr;
        try { wr = Parse.site1h(site, live, src); } catch (Exception e) { wr = null; }
        ok(wr != null && wr[0] == 3748.25, "site: close of the 16:00-17:00 NY bar of the previous session");
        ok(wr != null && wr[1] == 3786.4 && wr[2] == fri15 * 1000L && "twelvedata:XAU/USD".equals(src[0]), "site: last close, time, source");
        ok(SpotRef.acceptSite("twelvedata:XAU/USD", 3787.11, wr), "site spot source accepted");
        ok(!SpotRef.acceptSite("yahoo:GC=F", 3787.11, wr), "site futures source rejected");
        ok(!SpotRef.acceptSite("SYNTHETIC", 3787.11, wr), "site synthetic rejected");
        ok(SpotRef.acceptSite("yahoo:XAUUSD=X", 3787.11, wr), "site Yahoo spot source accepted");
        ok(!SpotRef.acceptSite("twelvedata:XAU/USD", 3900.0, wr), "site last close 3% off rejected");
        String noBar = site.replace("," + thu16 + ",", "," + (thu16 - 7200) + ",");
        try { wr = Parse.site1h(noBar, live, src); } catch (Exception e) { wr = null; }
        ok(wr != null && Double.isNaN(wr[0]), "site: missing 16:00 bar -> NaN, never a neighbouring bar");
        try { wr = Parse.site1h(site, ny(2026, 12, 5, 11, 0), src); } catch (Exception e) { wr = null; }
        ok(wr != null && wr[0] == 3748.25, "site on Saturday: Fri session, previous close Thu");
        ok(threw(new Runnable() { public void run() { try { Parse.site1h("<html>404</html>", 1L, null); } catch (Exception e) { throw new RuntimeException(e); } } }), "site 404 page rejected");

        System.out.println(fails == 0 ? "ALL PASS" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
