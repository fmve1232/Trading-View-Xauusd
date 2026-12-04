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

        System.out.println(fails == 0 ? "ALL PASS" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
