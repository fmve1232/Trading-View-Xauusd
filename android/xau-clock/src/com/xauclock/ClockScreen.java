package com.xauclock;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.format.DateFormat;
import android.text.style.ForegroundColorSpan;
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
 * The whole screen: large digital clock and date. Gold prices sit in one small, low-contrast line at the
 * bottom edge, readable by the owner up close but not meant to catch a visitor's eye. No labels say "gold".
 */
public final class ClockScreen extends FrameLayout implements PriceFeed.Listener {

    private static final int C_TEXT = Color.rgb(0xF2, 0xF2, 0xF2);
    private static final int C_DIM = Color.rgb(0x8A, 0x8F, 0x98);
    private static final int C_DATE = Color.rgb(0xB8, 0xBC, 0xC4);
    // Price line: dark greys and muted tones on black, so it reads as part of the background from a distance.
    private static final int P_TEXT = Color.rgb(0x5C, 0x60, 0x68);
    private static final int P_FAINT = Color.rgb(0x3E, 0x41, 0x47);
    private static final int P_UP = Color.rgb(0x2F, 0x6E, 0x55);
    private static final int P_DOWN = Color.rgb(0x7A, 0x3A, 0x3C);
    private static final int P_WARN = Color.rgb(0x7A, 0x62, 0x28);

    private static final long SPOT_STALE_MS = 3 * 60_000L;
    private static final long FUT_STALE_MS = 20 * 60_000L;   // Yahoo futures quotes can lag by minutes

    private final Handler h = new Handler(Looper.getMainLooper());
    private final Random rnd = new Random();
    private final SharedPreferences prefs;
    private final boolean interactive;

    private final LinearLayout content;
    private final TextView time, secs, ampm, date;
    private final TextView quotes;

    private boolean use24h;
    private boolean running;
    private long lastShiftMinute = -1;

    private final DecimalFormat px = new DecimalFormat("#,##0.00", DecimalFormatSymbols.getInstance(Locale.US));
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
        setBackgroundColor(Color.BLACK);
        prefs = ctx.getSharedPreferences("goldclock", Context.MODE_PRIVATE);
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

        content.addView(new View(ctx), new LinearLayout.LayoutParams(1, 0, 1f));

        quotes = text(ctx, P_TEXT, Typeface.create("sans-serif", Typeface.NORMAL));
        quotes.setGravity(Gravity.CENTER);
        quotes.setEllipsize(android.text.TextUtils.TruncateAt.END);
        content.addView(quotes, new LinearLayout.LayoutParams(-1, -2));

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
        // Small: about 11 sp on a typical 1080 x 2400 phone; the line must also fit across a portrait screen.
        float small = Math.min(Math.min(w, ht) * 0.028f, w / 34f);
        px(quotes, small);
        int pad = (int) (Math.min(w, ht) * 0.04f);
        content.setPadding(pad, pad, pad, (int) (pad * 0.6f));
        date.setPadding(0, 0, 0, (int) (clock * 0.10f));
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
        SpannableStringBuilder b = new SpannableStringBuilder();
        quote(b, "XAU", f.spot, now, open, SPOT_STALE_MS, false);
        add(b, "    ", P_FAINT);
        quote(b, "GC", f.fut, now, open, FUT_STALE_MS, true);
        if (!open) add(b, "    closed", P_FAINT);
        quotes.setText(b);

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

    /**
     * One quote: "XAU 4,212.35 ▲ 8s" / "GC 4,240.10 +0.27% 9m".
     * The age is always shown; "!" marks a stale quote (market open) and "?" a failed last fetch.
     */
    private void quote(SpannableStringBuilder b, String code, PriceFeed.Quote q, long now, boolean open,
                       long staleMs, boolean futures) {
        synchronized (q) {
            add(b, code + " ", P_FAINT);
            if (!q.has()) {
                add(b, q.error != null ? "— ?" : "—", q.error != null ? P_WARN : P_FAINT);
                return;
            }
            long a = age(q, now);
            boolean stale = open && a > staleMs;
            add(b, px.format(q.price), stale ? P_FAINT : P_TEXT);
            if (futures && !Double.isNaN(q.prevClose) && q.prevClose > 0) {
                double c = q.price - q.prevClose;
                add(b, " " + pct.format(c / q.prevClose * 100), c > 0 ? P_UP : c < 0 ? P_DOWN : P_FAINT);
            } else if (!futures && q.tick != 0) {
                add(b, q.tick > 0 ? " ▲" : " ▼", q.tick > 0 ? P_UP : P_DOWN);
            }
            add(b, " " + ago(a), P_FAINT);
            if (stale) add(b, "!", P_WARN);
            if (q.error != null) add(b, "?", P_WARN);
        }
    }

    private static void add(SpannableStringBuilder b, String s, int color) {
        int st = b.length();
        b.append(s);
        b.setSpan(new ForegroundColorSpan(color), st, b.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    }

    private static String ago(long ms) {
        long s = ms / 1000;
        if (s < 60) return s + "s";
        long m = s / 60;
        if (m < 60) return m + "m";
        long hr = m / 60;
        if (hr < 48) return hr + "h";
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
}
