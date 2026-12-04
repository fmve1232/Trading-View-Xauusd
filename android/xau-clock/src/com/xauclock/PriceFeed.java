package com.xauclock;

import android.content.Context;
import android.content.SharedPreferences;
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
 *
 * Spot previous close, in this order:
 *  0. the website (fmve1232.github.io/Trading-View-Xauusd data/1h.json): the close of the hourly bar ending at
 *     17:00 New York, only when the site's price source is spot XAU/USD (SpotRef.acceptSite);
 *  1. recorded by this app: the last spot quote before the 17:00 New York close (SpotClose);
 *  2. Yahoo spot gold XAUUSD=X chartPreviousClose, used only when Yahoo's current price is within
 *     0.25% of the live spot (a futures price, ~0.6% above spot, fails this) and from the same session;
 *  3. Stooq daily XAUUSD: the previous daily bar's close, used only when the latest bar's close is within
 *     0.25% of the live spot and that bar is at most 4 days old.
 * With none, the spot change is not shown and prevNote says why, in a few words.
 */
public final class PriceFeed {

    public static final class Quote {
        public double price = Double.NaN;
        public double prevClose = Double.NaN;   // previous close (futures: Yahoo; spot: see class comment)
        public String prevSource = null;         // spot: "recorded", "Yahoo" or "Stooq"
        public String prevNote = null;           // spot: why there is no previous close, if there is none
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
    private static final String[] SPOT_REF_URLS = {
            "https://query1.finance.yahoo.com/v8/finance/chart/XAUUSD=X?interval=1m&range=1d",
            "https://query2.finance.yahoo.com/v8/finance/chart/XAUUSD=X?interval=1m&range=1d",
    };
    private static final long SPOT_REF_EVERY_S = 5 * 60;
    private static final long SPOT_EVERY_S = 10;
    private static final long FUT_EVERY_S = 30;

    private final Handler main = new Handler(Looper.getMainLooper());
    private final List<Listener> listeners = new ArrayList<>();
    private ScheduledExecutorService exec;
    private ScheduledFuture<?> spotJob, futJob, refJob;

    private final SpotClose recorder = new SpotClose();
    private SharedPreferences prefs;
    private String savedRecorder = null;
    // Yahoo spot reference: {price, quoteTimeMs, prevClose}, or null
    private double[] yahooSpot = null;
    private String yahooNote = "waiting";
    static final String SITE_1H = "https://fmve1232.github.io/Trading-View-Xauusd/data/1h.json";
    // website: {prevClose, lastClose, lastBarOpenMs} for siteSession, its price source, and a note
    private double[] siteSpot = null;
    private String siteSource = null;
    private int siteSession = 0;
    private String siteNote = "waiting";
    // Stooq daily: {lastClose, lastYmd, prevClose, prevYmd}, or null
    private double[] stooqSpot = null;
    private String stooqNote = "waiting";

    private PriceFeed() {}

    /** Once, with any context: restores the recorded spot close. */
    public synchronized void init(Context ctx) {
        if (prefs != null) return;
        prefs = ctx.getApplicationContext().getSharedPreferences("goldclock", Context.MODE_PRIVATE);
        recorder.restore(prefs.getString("spotClose", null));
    }

    /** Reference-counted by listeners: polling runs only while something is on screen. */
    public synchronized void addListener(Listener l) {
        if (!listeners.contains(l)) listeners.add(l);
        if (exec == null) {
            exec = Executors.newSingleThreadScheduledExecutor();
            spotJob = exec.scheduleWithFixedDelay(new Runnable() { public void run() { pollSpot(); } }, 0, SPOT_EVERY_S, TimeUnit.SECONDS);
            futJob = exec.scheduleWithFixedDelay(new Runnable() { public void run() { pollFut(); } }, 0, FUT_EVERY_S, TimeUnit.SECONDS);
            refJob = exec.scheduleWithFixedDelay(new Runnable() { public void run() { pollSpotRef(); } }, 2, SPOT_REF_EVERY_S, TimeUnit.SECONDS);
        }
    }

    public synchronized void removeListener(Listener l) {
        listeners.remove(l);
        if (listeners.isEmpty() && exec != null) {
            spotJob.cancel(true);
            futJob.cancel(true);
            refJob.cancel(true);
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
            long t = r[1] > 0 ? (long) r[1] : System.currentTimeMillis();
            accept(spot, r[0], (long) r[1]);
            recorder.onQuote(r[0], t);
            persistRecorder();
            updateSpotPrev(r[0], t);
        } catch (Throwable e) {
            synchronized (spot) { spot.error = shortErr(e); }
        }
        notifyListeners();
    }

    /** Chooses the spot previous close: the app's own record first, then a cross-checked Yahoo value. */
    private void updateSpotPrev(double price, long t) {
        double pc = Double.NaN;
        String src = null;
        String note = null;
        double[] w;
        String wSrc, wn;
        int wSess;
        synchronized (this) { w = siteSpot; wSrc = siteSource; wSess = siteSession; wn = siteNote; }
        if (w != null) {
            if (wSess != Market.sessionOf(Market.effectiveTime(t))) wn = "old session";
            else if (Double.isNaN(w[0])) wn = "no 17:00 bar";
            else if (wSrc == null || wSrc.contains("GC") || wSrc.startsWith("SYNTH")) wn = "source " + wSrc;
            else if (!SpotRef.acceptSite(wSrc, price, w)) wn = "check failed";
            else { pc = w[0]; src = "website"; }
        }
        if (Double.isNaN(pc)) {
            pc = recorder.previousCloseFor(t);
            src = "recorded";
        }
        if (Double.isNaN(pc)) {
            pc = Double.NaN;
            src = null;
            double[] y, st;
            String yn, sn;
            synchronized (this) { y = yahooSpot; st = stooqSpot; yn = yahooNote; sn = stooqNote; }
            if (y != null && SpotRef.accept(price, t, y[0], (long) y[1], y[2])) {
                pc = y[2];
                src = "Yahoo";
            } else if (st != null && SpotRef.acceptDaily(price, System.currentTimeMillis(), st)) {
                pc = st[2];
                src = "Stooq";
            } else {
                if (y != null) yn = "check failed";
                if (st != null) sn = "check failed";
                note = "W " + wn + " · Y " + yn + " · S " + sn;
            }
        }
        synchronized (spot) {
            spot.prevClose = pc;
            spot.prevSource = src;
            spot.prevNote = note;
        }
    }

    private void persistRecorder() {
        String s = recorder.save();
        if (prefs != null && !s.equals(savedRecorder)) {
            prefs.edit().putString("spotClose", s).apply();
            savedRecorder = s;
        }
    }

    private void pollSpotRef() {
        pollSite();
        String yErr = null;
        boolean yOk = false;
        for (String url : SPOT_REF_URLS) {
            try {
                double[] r = Parse.futures(http(url));     // same chart format as GC=F
                synchronized (this) { yahooSpot = r; yahooNote = "ok"; }
                yOk = true;
                break;
            } catch (Throwable e) {
                yErr = shortErr(e);                      // try the next host
            }
        }
        if (!yOk) synchronized (this) { yahooSpot = null; yahooNote = yErr; }
        try {
            double[] r = Parse.stooqDaily(http(stooqUrl(System.currentTimeMillis())));
            synchronized (this) { stooqSpot = r; stooqNote = "ok"; }
        } catch (Throwable e) {
            synchronized (this) { stooqSpot = null; stooqNote = shortErr(e); }
        }
        double p; long t;
        synchronized (spot) { p = spot.price; t = spot.sourceTimeMs > 0 ? spot.sourceTimeMs : spot.fetchedAtMs; }
        if (!Double.isNaN(p)) { updateSpotPrev(p, t); notifyListeners(); }
    }

    /** The website's hourly file: fetched once per session once it has the close (it is ~0.5 MB). */
    private void pollSite() {
        long t;
        synchronized (spot) { t = spot.sourceTimeMs > 0 ? spot.sourceTimeMs : (spot.fetchedAtMs > 0 ? spot.fetchedAtMs : System.currentTimeMillis()); }
        int session = Market.sessionOf(Market.effectiveTime(t));
        synchronized (this) {
            if (siteSpot != null && siteSession == session && !Double.isNaN(siteSpot[0])) return;   // have it
        }
        try {
            String[] src = new String[1];
            double[] r = Parse.site1h(http(SITE_1H), t, src);
            synchronized (this) {
                siteSpot = r;
                siteSource = src[0];
                siteSession = session;
                siteNote = Double.isNaN(r[0]) ? "no 17:00 bar yet" : "ok";
            }
        } catch (Throwable e) {
            synchronized (this) { siteNote = shortErr(e); }
        }
    }

    /** Stooq daily XAUUSD for the last 14 days. */
    static String stooqUrl(long nowMs) {
        java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyyMMdd", java.util.Locale.US);
        f.setTimeZone(java.util.TimeZone.getTimeZone("UTC"));
        return "https://stooq.com/q/d/l/?s=xauusd&i=d&d1=" + f.format(new java.util.Date(nowMs - 14L * 86_400_000L))
                + "&d2=" + f.format(new java.util.Date(nowMs + 86_400_000L));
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
