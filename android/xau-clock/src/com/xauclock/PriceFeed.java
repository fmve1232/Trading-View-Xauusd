package com.xauclock;

import android.os.Handler;
import android.os.Looper;


import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

/**
 * Polls two public quotes. Nothing is computed or estimated: a value is shown only as the source sent it,
 * with the source's own timestamp, and the last good value is kept (and marked stale by the screen) when a
 * fetch fails.
 *
 *  SPOT    XAU/USD   https://api.gold-api.com/price/XAU            {"price":..., "updatedAt":"ISO-8601"}
 *  FUTURES COMEX GC  https://query1.finance.yahoo.com/v8/finance/chart/GC=F   chart.result[0].meta
 */
public final class PriceFeed {

    public static final class Quote {
        public double price = Double.NaN;
        public double prevClose = Double.NaN;   // futures only (previous settlement per Yahoo)
        public long sourceTimeMs = 0;            // the source's own quote time
        public long fetchedAtMs = 0;             // when this phone last received a good value
        public long lastAttemptMs = 0;
        public String error = null;              // last error, null if the last attempt succeeded
        public int tick = 0;                     // +1 / -1 / 0 versus the previous distinct value
        public boolean has() { return !Double.isNaN(price); }
    }

    public interface Listener { void onQuotes(); }

    private static final PriceFeed INSTANCE = new PriceFeed();
    public static PriceFeed get() { return INSTANCE; }

    public final Quote spot = new Quote();
    public final Quote fut = new Quote();

    private static final String SPOT_URL = "https://api.gold-api.com/price/XAU";
    private static final String[] FUT_URLS = {
            "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1m&range=1d",
            "https://query2.finance.yahoo.com/v8/finance/chart/GC=F?interval=1m&range=1d",
    };
    private static final long SPOT_EVERY_S = 10;
    private static final long FUT_EVERY_S = 30;

    private final Handler main = new Handler(Looper.getMainLooper());
    private final List<Listener> listeners = new ArrayList<>();
    private ScheduledExecutorService exec;
    private ScheduledFuture<?> spotJob, futJob;

    private PriceFeed() {}

    /** Reference-counted by listeners: polling runs only while something is on screen. */
    public synchronized void addListener(Listener l) {
        if (!listeners.contains(l)) listeners.add(l);
        if (exec == null) {
            exec = Executors.newSingleThreadScheduledExecutor();
            spotJob = exec.scheduleWithFixedDelay(new Runnable() { public void run() { pollSpot(); } }, 0, SPOT_EVERY_S, TimeUnit.SECONDS);
            futJob = exec.scheduleWithFixedDelay(new Runnable() { public void run() { pollFut(); } }, 0, FUT_EVERY_S, TimeUnit.SECONDS);
        }
    }

    public synchronized void removeListener(Listener l) {
        listeners.remove(l);
        if (listeners.isEmpty() && exec != null) {
            spotJob.cancel(true);
            futJob.cancel(true);
            exec.shutdownNow();
            exec = null;
        }
    }

    /** Fetch both now (e.g. on tap). */
    public synchronized void refreshNow() {
        if (exec != null) {
            exec.execute(new Runnable() { public void run() { pollSpot(); } });
            exec.execute(new Runnable() { public void run() { pollFut(); } });
        }
    }

    private void notifyListeners() {
        main.post(new Runnable() {
            public void run() {
                List<Listener> copy;
                synchronized (PriceFeed.this) { copy = new ArrayList<>(listeners); }
                for (Listener l : copy) l.onQuotes();
            }
        });
    }

    private static void accept(Quote q, double price, long srcMs) {
        synchronized (q) {
            if (q.has() && price != q.price) q.tick = price > q.price ? 1 : -1;
            q.price = price;
            q.sourceTimeMs = srcMs;
            q.fetchedAtMs = System.currentTimeMillis();
            q.error = null;
        }
    }

    private void pollSpot() {
        synchronized (spot) { spot.lastAttemptMs = System.currentTimeMillis(); }
        try {
            double[] r = Parse.spot(http(SPOT_URL));
            accept(spot, r[0], (long) r[1]);
        } catch (Throwable e) {
            synchronized (spot) { spot.error = shortErr(e); }
        }
        notifyListeners();
    }

    private void pollFut() {
        synchronized (fut) { fut.lastAttemptMs = System.currentTimeMillis(); }
        Throwable last = null;
        for (String url : FUT_URLS) {
            try {
                double[] r = Parse.futures(http(url));
                accept(fut, r[0], (long) r[1]);
                synchronized (fut) { fut.prevClose = r[2]; }
                notifyListeners();
                return;
            } catch (Throwable e) {
                last = e;
            }
        }
        synchronized (fut) { fut.error = shortErr(last); }
        notifyListeners();
    }

    private static String http(String u) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(u).openConnection();
        try {
            c.setConnectTimeout(8000);
            c.setReadTimeout(8000);
            c.setUseCaches(false);
            c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android) GoldClock/1.0");
            c.setRequestProperty("Accept", "application/json");
            c.setRequestProperty("Cache-Control", "no-cache");
            int code = c.getResponseCode();
            if (code != 200) throw new Exception("HTTP " + code);
            InputStream in = c.getInputStream();
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
                if (out.size() > 2_000_000) throw new Exception("response too large");
            }
            return out.toString("UTF-8");
        } finally {
            c.disconnect();
        }
    }

    private static String shortErr(Throwable e) {
        if (e == null) return "error";
        String m = e.getMessage();
        if (e instanceof java.net.UnknownHostException) return "no internet";
        if (e instanceof java.net.SocketTimeoutException) return "timeout";
        if (m == null || m.isEmpty()) m = e.getClass().getSimpleName();
        return m.length() > 40 ? m.substring(0, 40) : m;
    }
}
