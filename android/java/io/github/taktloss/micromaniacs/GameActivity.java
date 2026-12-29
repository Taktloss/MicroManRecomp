package io.github.taktloss.micromaniacs;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Bundle;
import android.system.ErrnoException;
import android.system.Os;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;

import org.libsdl.app.SDLActivity;

/** The game itself. Its folder, arguments and log: android_prepare() in the runtime. */
public class GameActivity extends SDLActivity {
    /** In the intent: go on where the game was left. */
    static final String CONTINUE = "continue";

    @Override
    protected String[] getLibraries() {
        return new String[] {"SDL3", "main"};
    }

    /** recomp-ui builds with SDL_MAIN_HANDLED, so main() keeps its name. */
    @Override
    protected String getMainFunction() {
        return "main";
    }

    /** Always landscape, as the manifest says; SDL would follow the shape of the window. */
    @Override
    public void setOrientationBis(int w, int h, boolean resizable, String hint) {
    }

    @Override
    protected void onCreate(Bundle state) {
        try {
            // Small sound buffers run dry on phones.
            Os.setenv("SDL_AUDIO_DEVICE_SAMPLE_FRAMES", "1024", false);
            // The back key opens the menu instead of leaving the game.
            Os.setenv("SDL_ANDROID_TRAP_BACK_BUTTON", "1", false);
            // One core for the game, one for the drawing: together they are too much for a tablet, and the sound runs dry.
            Os.setenv("PSX_RENDER_THREAD", "1", false);
            // Graphics and programs share the memory here. One circuit needs about 160 MiB of HD pictures; more than this
            // only keeps those of the circuits before, until the system swaps and everything crawls.
            Os.setenv("PSX_HD_GL_CACHE_MIB", "256", false);
            // A state: the system ended the game in the background and brings it back now.
            if ((state != null || getIntent().getBooleanExtra(CONTINUE, false)) && Tracks.kept(getFilesDir().getPath()))
                Os.setenv("PSX_LOAD_SLOT", "auto", true);
        } catch (ErrnoException | LinkageError e) {
            // the default works, too
        }
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (!mBrokenLibraries) menuButton();
    }

    /** Opens and leaves the game's menu like the back key, for those who do not know that key: at the top in the middle, where
     *  a race shows nothing. */
    private void menuButton() {
        final float dp = getResources().getDisplayMetrics().density;
        View v = new View(this) {
            private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);

            @Override
            protected void onDraw(Canvas c) {
                final float x = getWidth() / 2f, y = 20 * dp;
                paint.setStyle(Paint.Style.FILL);
                paint.setColor(isPressed() ? 0xc0a4d61e : 0x500a1f66);
                c.drawCircle(x, y, 16 * dp, paint);
                paint.setColor(0xb0ffffff);
                for (int i = -1; i <= 1; i++) c.drawRoundRect(x - 7 * dp, y + (5 * i - 1) * dp, x + 7 * dp, y + (5 * i + 1) * dp, dp, dp, paint);
            }

            @Override
            protected void drawableStateChanged() {
                super.drawableStateChanged();
                invalidate();
            }
        };
        v.setContentDescription(getString(R.string.menu));
        v.setFocusable(false);         // the keys and the gamepad stay with the game
        v.setOnClickListener(w -> {
            onNativeKeyDown(KeyEvent.KEYCODE_BACK);
            onNativeKeyUp(KeyEvent.KEYCODE_BACK);
        });
        addContentView(v, new FrameLayout.LayoutParams((int) (56 * dp), (int) (48 * dp), Gravity.TOP | Gravity.CENTER_HORIZONTAL));
    }

    /** Another app comes to the front, and the system may end this one there. SDL stops the game in super.onPause(). */
    @Override
    protected void onPause() {
        try {
            Tracks.saveNow();
        } catch (LinkageError e) {
            // SDL has already said that the game cannot start
        }
        super.onPause();
    }
}
