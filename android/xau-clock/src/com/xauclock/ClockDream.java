package com.xauclock;

import android.service.dreams.DreamService;

/** The Android system screen saver (Settings > Display > Screen saver > Gold Clock). Touch wakes the phone. */
public final class ClockDream extends DreamService {
    private ClockScreen screen;

    @Override
    public void onAttachedToWindow() {
        super.onAttachedToWindow();
        setInteractive(false);
        setFullscreen(true);
        setScreenBright(true);
        screen = new ClockScreen(this, false);
        setContentView(screen);
    }

    @Override
    public void onDreamingStarted() {
        super.onDreamingStarted();
        if (screen != null) screen.start();
    }

    @Override
    public void onDreamingStopped() {
        if (screen != null) screen.stop();
        super.onDreamingStopped();
    }

    @Override
    public void onDetachedFromWindow() {
        if (screen != null) screen.stop();
        super.onDetachedFromWindow();
    }
}
