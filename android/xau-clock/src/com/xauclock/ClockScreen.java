package com.xauclock;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.text.format.DateFormat;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.Random;

/**
 * The whole screen: large digital clock and date. The gold panel at the bottom carries the same data as
 * version 1.0 (spot and futures price, tick direction, $ and % change for both, quote time and age, futures minus
 * spot, market closed), drawn small and in muted colours so it does not catch a visitor's eye.
 */
public final class ClockScreen extends FrameLayout implements PriceFeed.Listener {

    // The website's palette (site/style.css :root): --bg, --text, --muted, --dim, --accent, --bull, --bear, --warn.
    private static final int C_BG = Color.rgb(0x0B, 0x0E, 0x13);      // --bg
    private static final int C_TEXT = Color.rgb(0xE8, 0xEB, 0xF0);    // --text
    private static final int C_DIM = Color.rgb(0x8B, 0x95, 0xA5);     // --muted
    private static final int C_DATE = Color.rgb(0x8B, 0x95, 0xA5);    // --muted
    // Price panel: the same hues at reduced strength, so it stays discreet.
    private static final int P_TEXT = mute(0x8B95A5, 0.80f);          // prices: --muted
    private static final int P_DIM = mute(0x737D8F, 0.70f);           // labels, times: --dim
    private static final int P_UP = mute(0x22AB94, 0.65f);            // --bull
    private static final int P_DOWN = mute(0xF7525F, 0.60f);          // --bear
    private static final int P_WARN = mute(0xFF9800, 0.60f);          // --warn

    /** The colour blended toward the background by (1 - k). */
    private static int mute(int rgb, float k) {
        int r = (rgb >> 16) & 0xFF, g = (rgb >> 8) & 0xFF, b = rgb & 0xFF;
        return Color.rgb((int) (0x0B + (r - 0x0B) * k), (int) (0x0E + (g - 0x0E) * k), (int) (0x13 + (b - 0x13) * k));
    }

    private static final long SPOT_STALE_MS = 3 * 60_000L;
    private static final long FUT_STALE_MS = 20 * 60_000L;   // Yahoo futures quotes can lag by minutes

    private final Handler h = new Handler(Looper.getMainLooper());
    private final Random rnd = new Random();
    private final SharedPreferences prefs;
    private final boolean interactive;

    private final LinearLayout content;
    private final TextView time, secs, ampm, date;
    private final Tile spotTile, futTile;
    private final TextView footer;
    private final View rule;

    private boolean use24h;
    private boolean running;
    private long lastShiftMinute = -1;

    private final DecimalFormat px = new DecimalFormat("#,##0.00", DecimalFormatSymbols.getInstance(Locale.US));
    private final DecimalFormat chg = new DecimalFormat("+#,##0.00;-#,##0.00", DecimalFormatSymbols.getInstance(Locale.US));
    private final DecimalFormat pct = new DecimalFormat("+0.00'%';-0.00'%'", DecimalFormatSymbols.getInstance(Locale.US));

    private final Runnable ticker = new Runnable() {
        public void run() {
            if (!running) return;
            render();
            long now = System.currentTimeMillis();
            h.postDelayed(this, 1000 - (now % 1000) + 5);
        }
    };

    public ClockScreen(Context ctx, boolean interactive) {
        super(ctx);
        this.interactive = interactive;
        setBackgroundColor(C_BG);
        prefs = ctx.getSharedPreferences("goldclock", Context.MODE_PRIVATE);
        PriceFeed.get().init(ctx);
        use24h = prefs.getBoolean("24h", DateFormat.is24HourFormat(ctx));

        content = new LinearLayout(ctx);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setGravity(Gravity.CENTER_HORIZONTAL);
        addView(content, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));

        content.addView(new View(ctx), new LinearLayout.LayoutParams(1, 0, 1f));

        LinearLayout clockRow = new LinearLayout(ctx);
        clockRow.setOrientation(LinearLayout.HORIZONTAL);
        clockRow.setGravity(Gravity.BOTTOM);
        time = text(ctx, C_TEXT, Typeface.create("sans-serif-thin", Typeface.NORMAL));
        secs = text(ctx, C_DIM, Typeface.create("sans-serif-light", Typeface.NORMAL));
        ampm = text(ctx, C_DIM, Typeface.create("sans-serif-light", Typeface.NORMAL));
        clockRow.addView(time);
        LinearLayout side = new LinearLayout(ctx);
        side.setOrientation(LinearLayout.VERTICAL);
        side.addView(ampm);
        side.addView(secs);
        clockRow.addView(side);
        content.addView(clockRow, new LinearLayout.LayoutParams(-2, -2));

        date = text(ctx, C_DATE, Typeface.create("sans-serif-light", Typeface.NORMAL));
        content.addView(date, new LinearLayout.LayoutParams(-2, -2));
        rule = new View(ctx);                                  // the website's gold accent, as a thin rule
        rule.setBackgroundColor(mute(0xE0B44C, 0.55f));
        content.addView(rule, new LinearLayout.LayoutParams(1, 2));

        content.addView(new View(ctx), new LinearLayout.LayoutParams(1, 0, 1f));

        LinearLayout prices = new LinearLayout(ctx);
        prices.setOrientation(LinearLayout.HORIZONTAL);
        spotTile = new Tile(ctx, "XAU/USD  SPOT");
        futTile = new Tile(ctx, "GOLD FUTURES  COMEX GC");
        LinearLayout.LayoutParams tp = new LinearLayout.LayoutParams(0, -2, 1f);
        prices.addView(spotTile.root, tp);
        LinearLayout.LayoutParams tp2 = new LinearLayout.LayoutParams(0, -2, 1f);
        prices.addView(futTile.root, tp2);
        content.addView(prices, new LinearLayout.LayoutParams(-1, -2));

        footer = text(ctx, P_DIM, Typeface.create("sans-serif", Typeface.NORMAL));
        footer.setGravity(Gravity.CENTER);
        footer.setEllipsize(android.text.TextUtils.TruncateAt.END);
        content.addView(footer, new LinearLayout.LayoutParams(-1, -2));

        if (interactive) {
            setOnClickListener(new OnClickListener() {
                public void onClick(View v) {
                    use24h = !use24h;
                    prefs.edit().putBoolean("24h", use24h).apply();
                    PriceFeed.get().refreshNow();
                    render();
                }
            });
        }
    }

    public void start() {
        if (running) return;
        running = true;
        PriceFeed.get().addListener(this);
        h.removeCallbacks(ticker);
        h.post(ticker);
    }

    public void stop() {
        running = false;
        h.removeCallbacks(ticker);
        PriceFeed.get().removeListener(this);
    }

    @Override public void onQuotes() { if (running) render(); }

    // ---------------------------------------------------------------- layout

    @Override
    protected void onSizeChanged(int w, int ht, int ow, int oh) {
        super.onSizeChanged(w, ht, ow, oh);
        if (w == 0 || ht == 0) return;
        boolean landscape = w > ht;
        float clock = Math.min(w / 3.4f, ht * (landscape ? 0.34f : 0.20f));
        px(time, clock);
        px(secs, clock * 0.24f);
        px(ampm, clock * 0.20f);
        px(date, clock * 0.17f);
        // Small: about 11 sp on a typical 1080 x 2400 phone (the size approved in version 1.1).
        float small = Math.min(Math.min(w, ht) * 0.028f, w / 34f);
        spotTile.size(small);
        futTile.size(small);
        px(footer, small * 0.85f);
        int pad = (int) (Math.min(w, ht) * 0.04f);
        content.setPadding(pad, pad, pad, (int) (pad * 0.6f));
        date.setPadding(0, 0, 0, (int) (clock * 0.10f));
        LinearLayout.LayoutParams rp = (LinearLayout.LayoutParams) rule.getLayoutParams();
        rp.width = (int) (clock * 0.9f);
        rp.height = Math.max(2, (int) (clock * 0.012f));
        rule.setLayoutParams(rp);
        footer.setPadding(0, (int) (small * 0.3f), 0, 0);
        secs.setPadding((int) (clock * 0.06f), 0, 0, (int) (clock * 0.12f));
        ampm.setPadding((int) (clock * 0.06f), 0, 0, 0);
    }

    // ---------------------------------------------------------------- render

    private void render() {
        long now = System.currentTimeMillis();
        Date d = new Date(now);
        time.setText(new SimpleDateFormat(use24h ? "HH:mm" : "h:mm", Locale.getDefault()).format(d));
        secs.setText(new SimpleDateFormat("ss", Locale.US).format(d));
        ampm.setText(use24h ? "" : new SimpleDateFormat("a", Locale.US).format(d));
        date.setText(new SimpleDateFormat("EEEE, d MMMM yyyy", Locale.getDefault()).format(d));

        boolean open = Market.isOpen(now);
        PriceFeed f = PriceFeed.get();
        renderTile(spotTile, f.spot, now, open, SPOT_STALE_MS, false);
        renderTile(futTile, f.fut, now, open, FUT_STALE_MS, true);

        // Futures minus spot, only when both are fresh (the futures quote may lag, so this is indicative).
        String foot;
        synchronized (f.spot) {
            synchronized (f.fut) {
                boolean both = f.spot.has() && f.fut.has()
                        && age(f.spot, now) < SPOT_STALE_MS && age(f.fut, now) < FUT_STALE_MS;
                foot = both ? "Futures − spot  " + chg.format(f.fut.price - f.spot.price) : "";
            }
        }
        if (!open) foot = (foot.isEmpty() ? "" : foot + "   ·   ") + "Gold market closed · reopens 18:00 New York";
        footer.setText(foot);

        // Burn-in protection: move the whole layout a little once a minute.
        long minute = now / 60_000L;
        if (minute != lastShiftMinute && getWidth() > 0) {
            lastShiftMinute = minute;
            float r = Math.min(getWidth(), getHeight()) * 0.02f;
            content.setTranslationX((rnd.nextFloat() * 2 - 1) * r);
            content.setTranslationY((rnd.nextFloat() * 2 - 1) * r);
        }
    }

    private static long age(PriceFeed.Quote q, long now) {
        long t = q.sourceTimeMs > 0 ? q.sourceTimeMs : q.fetchedAtMs;
        return Math.max(0, now - t);
    }

    private String renderTile(Tile t, PriceFeed.Quote q, long now, boolean open, long staleMs, boolean futures) {
        synchronized (q) {
            if (!q.has()) {
                t.price.setText("—");
                t.price.setTextColor(P_DIM);
                t.change.setText("");
                t.status.setTextColor(q.error != null ? P_WARN : P_DIM);
                t.status.setText(q.error != null ? "unavailable · " + q.error : "connecting…");
                return null;
            }
            t.price.setText(px.format(q.price));
            t.price.setTextColor(P_TEXT);
            t.arrow.setText(q.tick > 0 ? "▲ " : q.tick < 0 ? "▼ " : "");
            t.arrow.setTextColor(q.tick > 0 ? P_UP : P_DOWN);

            if (!Double.isNaN(q.prevClose) && q.prevClose > 0) {
                double c = q.price - q.prevClose;
                t.change.setText(chg.format(c) + "  " + pct.format(c / q.prevClose * 100) + "  vs prev close");
                t.change.setTextColor(c > 0 ? P_UP : c < 0 ? P_DOWN : P_DIM);
            } else if (futures) {
                t.change.setText("");
            } else {
                t.change.setText(q.prevNote == null ? "live spot" : "prev close n/a · " + q.prevNote);
                t.change.setTextColor(P_DIM);
            }

            long a = age(q, now);
            long srcT = q.sourceTimeMs > 0 ? q.sourceTimeMs : q.fetchedAtMs;
            String asOf = new SimpleDateFormat(use24h ? "HH:mm:ss" : "h:mm:ss a", Locale.US).format(new Date(srcT));
            String s;
            int col;
            if (!open) {
                s = "CLOSED · last " + asOf;
                col = P_DIM;
            } else if (a > staleMs) {
                s = "STALE · " + ago(a) + " old";
                col = P_WARN;
                t.price.setTextColor(P_DIM);
            } else {
                s = "as of " + asOf + " · " + ago(a) + " ago";
                col = P_DIM;
            }
            if (q.error != null) {
                s += " · retrying (" + q.error + ")";
                col = P_WARN;
            }
            t.status.setText(s);
            t.status.setTextColor(col);
            return s;
        }
    }

    private static String ago(long ms) {
        long s = ms / 1000;
        if (s < 60) return s + "s";
        long m = s / 60;
        if (m < 60) return m + "m";
        long hr = m / 60;
        if (hr < 48) return hr + "h " + (m % 60) + "m";
        return (hr / 24) + "d";
    }

    // ---------------------------------------------------------------- helpers

    private static TextView text(Context ctx, int color, Typeface tf) {
        TextView v = new TextView(ctx);
        v.setTextColor(color);
        v.setTypeface(tf);
        v.setIncludeFontPadding(false);
        v.setSingleLine(true);
        v.setFontFeatureSettings("tnum");   // fixed-width digits: no jitter as the time changes
        return v;
    }

    private static void px(TextView v, float size) {
        v.setTextSize(TypedValue.COMPLEX_UNIT_PX, size);
    }

    private static final class Tile {
        final LinearLayout root;
        final TextView label, arrow, price, change, status;

        Tile(Context ctx, String name) {
            root = new LinearLayout(ctx);
            root.setOrientation(LinearLayout.VERTICAL);
            root.setGravity(Gravity.CENTER_HORIZONTAL);
            label = text(ctx, P_DIM, Typeface.create("sans-serif-medium", Typeface.NORMAL));
            label.setText(name);
            LinearLayout row = new LinearLayout(ctx);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            arrow = text(ctx, P_DIM, Typeface.DEFAULT);
            price = text(ctx, P_TEXT, Typeface.MONOSPACE);   // the website shows prices in its --mono face
            price.setText("—");
            row.addView(arrow);
            row.addView(price);
            change = text(ctx, P_DIM, Typeface.create("sans-serif", Typeface.NORMAL));
            status = text(ctx, P_DIM, Typeface.create("sans-serif", Typeface.NORMAL));
            status.setText("connecting…");
            status.setEllipsize(android.text.TextUtils.TruncateAt.END);
            change.setEllipsize(android.text.TextUtils.TruncateAt.END);
            root.addView(label);
            root.addView(row);
            root.addView(change);
            root.addView(status);
        }

        void size(float p) {
            px(label, p * 0.80f);
            px(arrow, p * 0.80f);
            px(price, p * 1.10f);
            px(change, p * 0.85f);
            px(status, p * 0.80f);
            int pad = (int) (p * 0.25f);
            root.setPadding(pad, pad, pad, pad);
            LinearLayout.LayoutParams lp = (LinearLayout.LayoutParams) root.getLayoutParams();
            if (lp != null) { lp.setMargins(pad / 2, 0, pad / 2, 0); root.setLayoutParams(lp); }
        }
    }
}
