package com.xauclock;

import android.app.Activity;
import android.content.Context;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.view.View;
import android.view.WindowManager;

/**
 * Full-screen clock you can open from the launcher. While it is open the screen stays on and the phone does not
 * lock on the screen-off timer:
 *  - FLAG_KEEP_SCREEN_ON on the window, and keepScreenOn on the view (the platform's documented way);
 *  - a screen wake lock held only while the clock is in front (some vendor battery savers are stricter about
 *    the window flag alone); released as soon as the app leaves the foreground;
 *  - shown over the lock screen, so if the phone is locked anyway (power button), the clock is what appears
 *    when the screen comes back on. The lock itself is not dismissed: unlocking still needs your PIN.
 */
public final class MainActivity extends Activity {
    private ClockScreen screen;
    private PowerManager.WakeLock wake;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        keepOn();
        screen = new ClockScreen(this, true);
        screen.setKeepScreenOn(true);
        setContentView(screen);
    }

    @SuppressWarnings("deprecation")
    private void keepOn() {
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                | WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 27) {
            // setShowWhenLocked / setTurnScreenOn (API 27), called by name: this app compiles against API 23.
            try {
                Activity.class.getMethod("setShowWhenLocked", boolean.class).invoke(this, true);
                Activity.class.getMethod("setTurnScreenOn", boolean.class).invoke(this, true);
            } catch (Exception ignored) {
                // the window flags above still apply
            }
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        immersive();
        acquireWake();
        screen.start();
    }

    @Override
    protected void onPause() {
        screen.stop();
        releaseWake();
        super.onPause();
    }

    @SuppressWarnings("deprecation")
    private void acquireWake() {
        if (wake == null) {
            PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
            if (pm == null) return;
            wake = pm.newWakeLock(PowerManager.SCREEN_BRIGHT_WAKE_LOCK, "GoldClock:screen");
            wake.setReferenceCounted(false);
        }
        if (!wake.isHeld()) wake.acquire();
    }

    private void releaseWake() {
        if (wake != null && wake.isHeld()) wake.release();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) immersive();
    }

    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }
}
