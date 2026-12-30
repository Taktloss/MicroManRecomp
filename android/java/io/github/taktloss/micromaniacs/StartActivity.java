package io.github.taktloss.micromaniacs;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.content.res.AssetFileDescriptor;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.fonts.Font;
import android.graphics.fonts.FontFamily;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.zip.GZIPInputStream;

/** Unpacks the game on the first start and after an update, asks for what is missing of the disc, then shows the page
 *  from which the game is started and tracks are added. */
public class StartActivity extends Activity {
    private static final int DISC = 1, TRACKS = 2;

    /** One thing after the other, also when the screen is opened again while the first one still copies. */
    private static final ExecutorService WORK = Executors.newSingleThreadExecutor();

    private MenuLook look;
    /** Builds what is on the screen, again when its size changes. */
    private Runnable screen;
    /** Only on the pages that have them. */
    private TextView text, first;
    private MenuLook.Bar bar;
    private Button play;
    private ScrollView list;
    private View hints;
    /** To the page before, on those that have one. */
    private Runnable back;
    private volatile boolean gone;

    @Override
    @SuppressWarnings("deprecation")        // its successor only came with Android 11
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        Window window = getWindow();
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        window.getAttributes().layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        window.setBackgroundDrawable(new ColorDrawable(0xFF0A2378));
        window.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        look = new MenuLook(this, font(true), font(false), () -> {
            if (screen != null) screen.run();
        });
        setContentView(look);
        look.getViewTreeObserver().addOnTouchModeChangeListener(touch -> device());
        busy("", -1);
        WORK.execute(this::unpack);
    }

    /** The letters of the game's menu; without them (no code for this device) those of Android. */
    private Typeface font(boolean bold) {
        File file = new File(getCacheDir(), bold ? "bold.ttf" : "plain.ttf");
        File fresh = new File(getCacheDir(), file.getName() + ".new");       // the old one may still be in use
        try {
            try (OutputStream out = new FileOutputStream(fresh)) {
                out.write(Tracks.font(bold));
            }
            if (!fresh.renameTo(file)) throw new IOException("rename " + fresh);
            return new Typeface.CustomFallbackBuilder(new FontFamily.Builder(new Font.Builder(file).build()).build())
                    .setSystemFallback("sans-serif").build();
        } catch (IOException | LinkageError e) {
            return Typeface.create(Typeface.DEFAULT, bold ? Typeface.BOLD_ITALIC : Typeface.NORMAL);
        }
    }

    private void set(Runnable now) {
        screen = now;
        if (look.measured()) now.run();
    }

    @Override
    protected void onDestroy() {
        gone = true;
        super.onDestroy();
    }

    /** The disc is packed as .gz. Read as a file: open() would map the whole disc into memory, and Android ends apps that take that much. */
    static InputStream asset(AssetManager app, String path) throws IOException {
        try {
            return app.openFd(path).createInputStream();
        } catch (FileNotFoundException packed) {
            return new GZIPInputStream(app.openFd(path + ".gz").createInputStream(), 1 << 16);
        }
    }

    private GameFiles.Progress progress(int what) {
        int[] last = {-1};
        return (done, total) -> {
            int now = total > 0 ? (int) (done * 1000 / total) : 0;
            if (now == last[0]) return;
            last[0] = now;
            show(getString(what, now / 10), now);
        };
    }

    private void unpack() {
        File dir = getFilesDir();
        try {
            GameFiles.sync(path -> asset(getAssets(), path), dir, dir.getUsableSpace(), progress(R.string.unpacking));
        } catch (GameFiles.NoSpace e) {
            show(noSpace(e), -1);
            return;
        } catch (IOException e) {
            show(getString(R.string.failed, String.valueOf(e.getMessage())), -1);
            return;
        }
        ready("");
    }

    /** The start page, or the question for what is missing of the player's own disc. */
    private void ready(String before) {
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
            String ask = before + getString(R.string.need_disc, names.toString());
            runOnUiThread(() -> set(() -> askDisc(ask)));
            return;
        }
        try {
            Tracks.merge(mods());
        } catch (LinkageError e) {
            // the page says so, and the game can still be started
        }
        page("", null, false);
        figure();
    }

    /** One of the open figures in the capsule, another one each time, as on the computer. */
    private void figure() {
        File[] discs = new File(getFilesDir(), "disc").listFiles((d, n) -> n.startsWith("game."));
        int index = new Random().nextInt(8);
        try {
            int[] all = discs != null && discs.length > 0 ? Tracks.figure(discs[0].getPath(), index) : null;
            if (all == null) return;
            Bitmap b = Bitmap.createBitmap(all, 2, all[0], all[0], all[1], Bitmap.Config.ARGB_8888);
            String name = Tracks.figureName(index);
            runOnUiThread(() -> look.figure(b, name));
        } catch (LinkageError e) {
            // the capsule stays empty
        }
    }

    private String mods() {
        return new File(getFilesDir(), "mods").getPath();
    }

    // ---- the pages

    /** Reads the tracks and shows a page anew. at: the track whose switch was used and keeps the focus. */
    private void page(String message, String at, boolean ofTracks) {
        List<Tracks.Track> tracks = new ArrayList<>();
        String say = message;
        try {
            tracks = Tracks.all(new File(mods()));
        } catch (LinkageError e) {
            say = getString(R.string.track_failed);
        }
        List<Tracks.Track> all = tracks;
        String what = say;
        runOnUiThread(() -> {
            if (!gone) set(ofTracks ? () -> tracks(all, what, at) : () -> start(all, what));
        });
    }

    private void clear(MenuLook.Page page) {
        look.removeAllViews();
        look.show(page);
        text = first = null;
        bar = null;
        play = null;
        hints = null;
        list = null;
        back = page == MenuLook.Page.CARD ? () -> page("", null, false) : null;
    }

    private Button entry(int what, float x, float y, float w, float h, float size, View.OnClickListener then) {
        Button b = look.entry(new Button(this), getString(what), size);
        b.setOnClickListener(then);
        look.put(b, x, y, w, h);
        return b;
    }

    private TextView label(String what, float x, float y, float w, float size, int color) {
        TextView t = look.text(new TextView(this), what, look.plain, size, color);
        look.put(t, x, y, w, -1);
        return t;
    }

    private void start(List<Tracks.Track> tracks, String message) {
        clear(MenuLook.Page.START);
        int y = 222;
        if (kept()) {
            first = entry(R.string.resume, 72, y, 360, 54, 25, v -> play(true));
            y += 62;
        }
        play = entry(R.string.play, 72, y, 360, 54, 25, v -> play(false));
        if (first == null) first = play;
        entry(R.string.tracks, 72, y + 62, 360, 54, 25, v -> WORK.execute(() -> page("", "", true)));
        entry(R.string.quit, 72, y + 124, 360, 54, 25, v -> finish());
        label(message, 100, y + 208, 540, 18, MenuLook.PALE);
        foot(tracks);
        first.requestFocus();
        device();
    }

    private void askDisc(String ask) {
        clear(MenuLook.Page.START);
        label(ask, 78, 204, 570, 18, MenuLook.PALE);
        first = entry(R.string.choose_disc, 72, 560, 360, 54, 25, v -> choose(DISC));
        foot(new ArrayList<>());
        first.requestFocus();
        device();
    }

    private void tracks(List<Tracks.Track> tracks, String message, String at) {
        int scrolled = list != null ? list.getScrollY() : 0;
        clear(MenuLook.Page.CARD);
        entry(R.string.back, 72, 150, 270, 46, 21, v -> onBackPressed());
        View focus = entry(R.string.add_tracks, 72, 204, 270, 46, 21, v -> choose(TRACKS));
        look.put(look.text(new TextView(this), getString(R.string.tracks), look.bold, 28, MenuLook.WHITE), 426, 62, 748, -1);

        LinearLayout rows = new LinearLayout(this);
        rows.setOrientation(LinearLayout.VERTICAL);
        for (Tracks.Track t : tracks) {
            LinearLayout line = new LinearLayout(this);
            Switch on = look.row(new Switch(this), t.name, 20);
            on.setThumbDrawable(look.pill(true));
            on.setTrackDrawable(look.pill(false));
            on.setShowText(false);
            on.setThumbTextPadding(0);
            on.setSwitchMinWidth(look.px(58));
            on.setChecked(t.on);
            on.setOnCheckedChangeListener((v, now) ->
                    WORK.execute(() -> page(Tracks.set(mods(), t.id, now) ? "" : getString(R.string.track_failed), t.id, true)));
            line.addView(on, new LinearLayout.LayoutParams(0, look.px(54), 1));
            if (t.own) {
                Button remove = look.row(new Button(this), getString(R.string.remove), 18);
                remove.setTextColor(MenuLook.SKY);
                remove.setContentDescription(removeAsk(t));
                remove.setOnClickListener(v -> remove(t));
                line.addView(remove, new LinearLayout.LayoutParams(-2, look.px(54)));
            }
            LinearLayout.LayoutParams below = new LinearLayout.LayoutParams(-1, -2);
            below.bottomMargin = look.px(5);
            rows.addView(line, below);
            if (t.id.equals(at) || rows.getChildCount() == 1 && "".equals(at)) focus = on;
        }
        list = new ScrollView(this);
        list.setScrollbarFadingEnabled(false);      // there may be more below
        list.addView(rows);
        look.put(list, 426, 118, 748, 476);
        if (tracks.isEmpty()) label(getString(R.string.no_tracks), 444, 140, 712, 20, MenuLook.SKY);
        label(message.isEmpty() ? getString(R.string.tracks_help) : message, 426, 610, 748, 18, MenuLook.PALE).setMaxLines(2);
        foot(tracks);
        focus.requestFocus();
        device();
        ScrollView now = list;
        if (scrolled > 0) now.post(() -> now.scrollTo(0, scrolled));
    }

    private void foot(List<Tracks.Track> tracks) {
        int on = 0;
        for (Tracks.Track t : tracks) if (t.on) on++;
        if (!tracks.isEmpty()) label(getString(R.string.tracks_on, on, tracks.size()), 72, 685, 500, 18, MenuLook.SKY);
        LinearLayout keys = new LinearLayout(this);
        keys.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        boolean sony = false;
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d != null && (d.getSources() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD) sony |= d.getVendorId() == 0x054C;
        }
        String[] signs = {sony ? "✕" : "A", getString(R.string.key_accept), sony ? "○" : "B", getString(R.string.key_back)};
        for (int i = 0; i < (back != null ? 4 : 2); i++) {
            TextView t = look.text(new TextView(this), signs[i], look.plain, 18, i % 2 == 0 ? MenuLook.INK : MenuLook.SKY);
            if (i % 2 == 0) {
                GradientDrawable round = new GradientDrawable();
                round.setColor(MenuLook.PALE);
                round.setCornerRadius(look.px(13));
                t.setBackground(round);
                t.setGravity(Gravity.CENTER);
            }
            LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(i % 2 == 0 ? look.px(28) : -2, i % 2 == 0 ? look.px(26) : -2);
            p.leftMargin = look.px(i % 2 == 0 ? 22 : 7);
            keys.addView(t, p);
        }
        hints = keys;
        look.put(keys, 700, 680, 508, 34);
    }

    /** With a finger nothing has the focus: the first entry is marked all the same. The keys only help with a gamepad. */
    private void device() {
        boolean touch = look.isInTouchMode();
        if (first != null) first.setActivated(touch);
        if (hints != null) hints.setVisibility(touch ? View.INVISIBLE : View.VISIBLE);
    }

    @Override
    public void onBackPressed() {
        if (back != null) WORK.execute(back);
        else super.onBackPressed();
    }

    private boolean kept() {
        try {
            return Tracks.kept(getFilesDir().getPath());
        } catch (LinkageError e) {
            return false;
        }
    }

    private void play(boolean goOn) {
        WORK.execute(() -> runOnUiThread(() -> {        // after what is still being switched
            if (gone || isFinishing()) return;
            startActivity(new Intent(this, GameActivity.class).putExtra(GameActivity.CONTINUE, goOn));
            finish();
        }));
    }

    private String removeAsk(Tracks.Track t) {
        return t.pack.isEmpty() ? getString(R.string.remove_ask, t.name) : getString(R.string.remove_ask_pack, t.pack);
    }

    private void remove(Tracks.Track t) {
        set(() -> {
            clear(MenuLook.Page.BUSY);
            back = () -> page("", t.id, true);
            label(removeAsk(t), 426, 288, 428, 20, MenuLook.WHITE).setMaxLines(2);
            first = entry(R.string.keep, 412, 350, 456, 46, 21, v -> onBackPressed());
            entry(R.string.remove, 412, 402, 456, 46, 21, v -> {
                busy("", -1);          // a second tap finds nothing to press
                WORK.execute(() -> page(Tracks.remove(mods(), t.id) ? "" : getString(R.string.track_failed), "", true));
            });
            first.requestFocus();
            device();
        });
    }

    /** Start on the gamepad, wherever the focus is. */
    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        if (e.getKeyCode() == KeyEvent.KEYCODE_BUTTON_START && play != null && first != null && play.isShown()) {
            if (e.getAction() == KeyEvent.ACTION_UP) first.performClick();
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    // ---- files the player chooses

    private void choose(int what) {
        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                .putExtra(DocumentsContract.EXTRA_INITIAL_URI, DocumentsContract.buildDocumentUri(
                        "com.android.externalstorage.documents", "primary:Download")), what);
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK || data == null) return;
        List<Uri> chosen = new ArrayList<>();
        ClipData many = data.getClipData();
        for (int i = 0; many != null && i < many.getItemCount(); i++) chosen.add(many.getItemAt(i).getUri());
        if (many == null && data.getData() != null) chosen.add(data.getData());
        busy("", -1);
        WORK.execute(() -> {
            if (request == DISC) take(chosen);
            else add(chosen);
        });
    }

    /** Which file is which is told by its content: the player may choose them in any order, from any place. */
    private void take(List<Uri> chosen) {
        File dir = getFilesDir();
        boolean wrong = false;
        for (Uri uri : chosen) {
            try (AssetFileDescriptor file = getContentResolver().openAssetFileDescriptor(uri, "r")) {
                if (file == null) throw new IOException("no file");
                GameFiles.take(file.createInputStream(), dir, file.getLength(), GameFiles.missing(dir), dir.getUsableSpace(), progress(R.string.unpacking));
            } catch (GameFiles.NoSpace e) {
                show(noSpace(e), -1);
                return;
            } catch (IOException | RuntimeException e) {         // whatever another app answers
                wrong = true;
            }
        }
        ready(wrong ? getString(R.string.wrong_disc) + "\n\n" : "");
    }

    private void add(List<Uri> chosen) {
        File aside = new File(getCacheDir(), "tracks");
        int[] count = new int[Tracks.FULL + 1];
        String space = "";
        empty(aside);
        try {
            if (!aside.mkdirs()) throw new IOException("mkdir " + aside);
            String disc = GameFiles.disc(getFilesDir());
            for (int i = 0; i < chosen.size(); i++) {
                GameFiles.Progress progress = progress(R.string.adding);
                progress.at(i, chosen.size());
                File file = new File(aside, "chosen");
                List<File> packages = new ArrayList<>();
                try (InputStream in = getContentResolver().openInputStream(chosen.get(i))) {
                    if (in == null) throw new IOException("no file");
                    TrackFiles.copy(in, file, aside.getUsableSpace());
                    packages = TrackFiles.packages(file, aside, aside.getUsableSpace());
                } catch (GameFiles.NoSpace e) {
                    throw e;
                } catch (IOException | RuntimeException e) {     // whatever another app answers or a damaged zip does
                    count[Tracks.BROKEN]++;
                    continue;
                }
                if (packages.isEmpty()) count[Tracks.NO_TRACK]++;
                for (int k = 0; k < packages.size(); k++) {
                    count[Tracks.add(mods(), packages.get(k).getPath(), disc)]++;
                    progress.at((long) i * packages.size() + k + 1, (long) chosen.size() * packages.size());
                }
            }
        } catch (GameFiles.NoSpace e) {
            space = noSpace(e);
        } catch (IOException | LinkageError e) {
            count[Tracks.FAILED]++;
        }
        empty(aside);
        StringBuilder say = new StringBuilder();
        if (count[Tracks.OK] > 0) say.append(getString(R.string.added, count[Tracks.OK])).append(' ');
        if (!space.isEmpty()) say.append(space).append(' ');         // first: there is room for two lines
        int[] why = {0, R.string.track_broken, R.string.track_none, R.string.track_other_disc, R.string.track_failed, R.string.track_full};
        for (int i = 1; i < why.length; i++) if (count[i] > 0) say.append(getString(why[i])).append(' ');
        page(say.toString().trim(), "", true);
    }

    private static void empty(File folder) {
        File[] in = folder.listFiles();
        if (in != null) for (File f : in) f.delete();
        folder.delete();
    }

    // ---- how it looks

    private String noSpace(GameFiles.NoSpace e) {
        return getString(R.string.no_space, (e.missing >> 20) + 1);
    }

    /** The card with the bar; below 0 there is nothing to count. */
    private void busy(String what, int progress) {
        Runnable build = () -> {
            clear(MenuLook.Page.BUSY);
            text = label(what, 420, 288, 440, 20, MenuLook.WHITE);
            text.setGravity(Gravity.CENTER);
            bar = new MenuLook.Bar(this);
            bar.at(Math.max(0, progress));
            bar.setVisibility(progress < 0 ? View.INVISIBLE : View.VISIBLE);
            look.put(bar, 432, 412, 416, 18);
        };
        if (bar == null) {
            set(build);
            return;
        }
        screen = build;         // it is there already, and this comes a thousand times
        text.setText(what);
        bar.at(Math.max(0, progress));
        bar.setVisibility(progress < 0 ? View.INVISIBLE : View.VISIBLE);
    }

    private void show(String what, int progress) {
        runOnUiThread(() -> busy(what, progress));
    }
}
