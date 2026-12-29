package io.github.taktloss.micromaniacs;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.content.res.AssetFileDescriptor;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.GZIPInputStream;

/** Unpacks the game on the first start and after an update, then starts it. */
public class StartActivity extends Activity {
    private static final int BLUE = Color.rgb(11, 40, 120), GREEN = Color.rgb(190, 235, 40);

    private TextView text;
    private ProgressBar bar;
    private Button choose;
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
        choose = new Button(this);
        choose.setText(R.string.choose_disc);
        choose.setVisibility(Button.GONE);
        choose.setOnClickListener(v -> startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                .putExtra(DocumentsContract.EXTRA_INITIAL_URI, DocumentsContract.buildDocumentUri(
                        "com.android.externalstorage.documents", "primary:Download")), 1));
        box.addView(choose, new LinearLayout.LayoutParams(-2, -2));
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
        play("");
    }

    /** Starts the game, or asks for what is missing of the player's own disc. */
    private void play(String before) {
        List<GameFiles.Track> lacks;
        try {
            lacks = GameFiles.missing(getFilesDir());
        } catch (IOException e) {
            show(getString(R.string.failed, String.valueOf(e.getMessage())), -1);
            return;
        }
        if (!lacks.isEmpty()) {
            StringBuilder names = new StringBuilder();
            for (GameFiles.Track t : lacks) names.append('\n').append(t.name);
            show(before + getString(R.string.need_disc, names.toString()), -1);
            runOnUiThread(() -> {
                choose.setVisibility(Button.VISIBLE);
                choose.requestFocus();
            });
            return;
        }
        runOnUiThread(() -> {
            if (gone) return;
            startActivity(new Intent(this, GameActivity.class));
            finish();
        });
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK || data == null) return;
        List<Uri> chosen = new ArrayList<>();
        ClipData many = data.getClipData();
        for (int i = 0; many != null && i < many.getItemCount(); i++) chosen.add(many.getItemAt(i).getUri());
        if (many == null && data.getData() != null) chosen.add(data.getData());
        choose.setVisibility(Button.GONE);
        new Thread(() -> take(chosen), "disc").start();
    }

    /** Which file is which is told by its size, whether it is the right one by its checksum. */
    private void take(List<Uri> chosen) {
        File dir = getFilesDir();
        boolean wrong = false;
        synchronized (StartActivity.class) {
            for (Uri uri : chosen) {
                try (AssetFileDescriptor file = getContentResolver().openAssetFileDescriptor(uri, "r")) {
                    GameFiles.Track track = null;
                    for (GameFiles.Track t : GameFiles.missing(dir)) if (file != null && t.size == file.getLength()) track = t;
                    if (track == null) {
                        wrong = true;
                        continue;
                    }
                    int[] last = {-1};
                    GameFiles.take(file.createInputStream(), dir, track, dir.getUsableSpace(), (done, total) -> {
                        int now = (int) (done * 1000 / total);
                        if (now == last[0]) return;
                        last[0] = now;
                        show(getString(R.string.unpacking, now / 10), now);
                    });
                } catch (GameFiles.NoSpace e) {
                    show(getString(R.string.no_space, (e.missing >> 20) + 1), -1);
                    return;
                } catch (IOException | SecurityException e) {
                    wrong = true;
                }
            }
        }
        play(wrong ? getString(R.string.wrong_disc) + "\n\n" : "");
    }

    private void show(String what, int progress) {
        runOnUiThread(() -> {
            text.setText(what);
            bar.setVisibility(progress < 0 ? ProgressBar.INVISIBLE : ProgressBar.VISIBLE);
            if (progress >= 0) bar.setProgress(progress);
        });
    }
}
