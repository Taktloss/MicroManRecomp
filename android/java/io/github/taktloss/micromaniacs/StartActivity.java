package io.github.taktloss.micromaniacs;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.util.zip.GZIPInputStream;

/** Unpacks the game on the first start and after an update, then starts it. */
public class StartActivity extends Activity {
    private static final int BLUE = Color.rgb(11, 40, 120), GREEN = Color.rgb(190, 235, 40);

    private TextView text;
    private ProgressBar bar;
    private volatile boolean gone;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        float dp = getResources().getDisplayMetrics().density;
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setBackgroundColor(BLUE);
        text = new TextView(this);
        text.setTextColor(Color.WHITE);
        text.setTextSize(20);
        text.setGravity(Gravity.CENTER);
        text.setPadding((int) (40 * dp), 0, (int) (40 * dp), (int) (20 * dp));
        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(1000);
        bar.setProgressTintList(android.content.res.ColorStateList.valueOf(GREEN));
        bar.setVisibility(ProgressBar.INVISIBLE);
        box.addView(text);
        box.addView(bar, new LinearLayout.LayoutParams((int) (360 * dp), (int) (12 * dp)));
        setContentView(box);
        new Thread(this::unpack, "unpack").start();
    }

    @Override
    protected void onDestroy() {
        gone = true;
        super.onDestroy();
    }

    /** The disc is packed as .gz. Read as a file: open() would map the whole disc into memory, and Android ends apps that take that much. */
    private InputStream asset(String path) throws IOException {
        try {
            return getAssets().openFd(path).createInputStream();
        } catch (FileNotFoundException packed) {
            return new GZIPInputStream(getAssets().openFd(path + ".gz").createInputStream(), 1 << 16);
        }
    }

    private void unpack() {
        File dir = getFilesDir();
        int[] last = {-1};
        try {
            synchronized (StartActivity.class) {        // the screen may be opened again while the first one still copies
                GameFiles.sync(this::asset, dir, dir.getUsableSpace(), (done, total) -> {
                    int now = total > 0 ? (int) (done * 1000 / total) : 0;
                    if (now == last[0]) return;
                    last[0] = now;
                    show(getString(R.string.unpacking, now / 10), now);
                });
            }
        } catch (GameFiles.NoSpace e) {
            show(getString(R.string.no_space, (e.missing >> 20) + 1), -1);
            return;
        } catch (IOException e) {
            show(getString(R.string.failed, String.valueOf(e.getMessage())), -1);
            return;
        }
        runOnUiThread(() -> {
            if (gone) return;
            startActivity(new Intent(this, GameActivity.class));
            finish();
        });
    }

    private void show(String what, int progress) {
        runOnUiThread(() -> {
            text.setText(what);
            bar.setVisibility(progress < 0 ? ProgressBar.INVISIBLE : ProgressBar.VISIBLE);
            if (progress >= 0) bar.setProgress(progress);
        });
    }
}
