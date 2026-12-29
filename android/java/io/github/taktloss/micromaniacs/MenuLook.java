package io.github.taktloss.micromaniacs;

import android.animation.ValueAnimator;
import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;

/** The look of the game's own menu (menu/mm_draw.cpp has the same numbers): everything stands in a picture of
 *  1280 x 720 that is scaled to the screen and, on another shape of screen, stands in the middle. */
final class MenuLook extends FrameLayout {
    static final int WHITE = 0xFFFFFFFF, PALE = 0xFFEAF8FF, SKY = 0xFFD5EFFF, INK = 0xFF0A1C5C, LIME = 0xFFC3EE2F, CARD = 0xBD071C6C;
    private static final int TROUGH = 0xFF24418F;

    /** What stands behind the entries. */
    enum Page { START, CARD, BUSY }

    /** kind, x, y, size, turn */
    private static final float[][] MICROBES = {{0, 586, 98, 52, .2f}, {2, 545, 454, 44, 0}, {1, 488, 278, 34, .9f}, {0, 626, 324, 34, 0},
            {1, 635, 574, 52, .5f}, {1, 1202, 160, 50, .9f}, {2, 1176, 350, 40, .3f}, {0, 1212, 548, 48, .1f}, {1, 590, 180, 36, -.4f}, {0, 24, 420, 40, .3f}};
    private static final float[][] LEGS = {{14, 38, 10, 46}, {26, 40, 24, 49}, {38, 40, 40, 49}, {48, 36, 53, 43}};
    private static final float[][] BUBBLES = {{812, 560, 7}, {836, 590, 4}, {1030, 572, 6}, {1008, 604, 9}, {1052, 548, 3.5f}, {866, 548, 3}};

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Path path = new Path();
    private final Runnable resized;
    final Typeface bold, plain;
    private Page page = Page.BUSY;
    private Bitmap figure;
    private String name = "";
    private float scale, left, top;

    /** resized: the size of the screen is known or has changed, what stands on it is to be built. */
    MenuLook(Context c, Typeface bold, Typeface plain, Runnable resized) {
        super(c);
        this.bold = bold;
        this.plain = plain;
        this.resized = resized;
        setWillNotDraw(false);
        setFitsSystemWindows(false);
    }

    void show(Page p) {
        page = p;
        invalidate();
    }

    void figure(Bitmap b, String is) {
        figure = b;
        name = is;
        invalidate();
    }

    boolean measured() {
        return scale > 0;
    }

    @Override
    protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        super.onSizeChanged(w, h, oldW, oldH);
        scale = Math.min(w / 1280f, h / 720f);
        left = (w - 1280 * scale) / 2;
        top = (h - 720 * scale) / 2;
        post(resized);
    }

    int px(float n) {
        return Math.round(n * scale);
    }

    /** x, y, w, h in the picture. */
    void put(View v, float x, float y, float w, float h) {
        LayoutParams p = new LayoutParams(px(w), h < 0 ? LayoutParams.WRAP_CONTENT : px(h));
        p.leftMargin = Math.round(left + x * scale);
        p.topMargin = Math.round(top + y * scale);
        addView(v, p);
    }

    <T extends TextView> T text(T t, String what, Typeface font, float size, int color) {
        t.setText(what);
        t.setTypeface(font);
        t.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, size * scale);
        t.setTextColor(color);
        t.setAllCaps(false);
        return t;
    }

    /** An entry of the menu: under the cursor or the finger it is the green drop. */
    <T extends TextView> T entry(T t, String what, float size) {
        text(t, what, bold, size, SKY);
        t.setTextColor(new ColorStateList(new int[][] {{android.R.attr.state_pressed}, {android.R.attr.state_focused}, {android.R.attr.state_activated}, {}},
                new int[] {INK, INK, INK, SKY}));
        t.setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
        t.setStateListAnimator(null);
        t.setMinWidth(0);
        t.setMinHeight(0);
        t.setBackground(new Marked(true));
        t.setPadding(px(28), 0, px(12), px(2));
        t.setSingleLine();
        t.setFocusable(true);
        t.setDefaultFocusHighlightEnabled(false);
        return t;
    }

    /** A row of a card. */
    <T extends TextView> T row(T t, String what, float size) {
        entry(t, what, size);
        t.setTypeface(plain);
        t.setTextColor(PALE);
        t.setBackground(new Marked(false));
        t.setPadding(px(18), 0, px(18), 0);
        return t;
    }

    Drawable pill(boolean knob) {
        return new Pill(knob);
    }

    // ---- the picture behind

    private static float sin(double a) {
        return (float) Math.sin(a);
    }

    private static float cos(double a) {
        return (float) Math.cos(a);
    }

    private Paint fill(int color) {
        paint.reset();
        paint.setFlags(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        paint.setColor(color);
        return paint;
    }

    private Paint line(int color, float width) {
        fill(color).setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(width);
        return paint;
    }

    private Paint shade(float x0, float y0, float x1, float y1, int[] colors, float[] at) {
        fill(WHITE).setShader(new LinearGradient(x0, y0, x1, y1, colors, at, Shader.TileMode.CLAMP));
        return paint;
    }

    @Override
    protected void onDraw(Canvas c) {
        if (!measured()) return;
        boolean moving = ValueAnimator.areAnimatorsEnabled();
        double time = moving ? SystemClock.uptimeMillis() / 1000.0 : 0;
        c.save();
        c.translate(left, top);
        c.scale(scale, scale);
        float x0 = -left / scale, y0 = -top / scale, x1 = 1280 - x0, y1 = 720 - y0;

        /* the light of the microscope */
        RadialGradient light = new RadialGradient(0, 0, 1, new int[] {0xFF1B9DF5, 0xFF0B7BE0, 0xFF0A4FBE, 0xFF0A2378},
                new float[] {0, .45f, .74f, 1}, Shader.TileMode.CLAMP);
        Matrix m = new Matrix();
        m.setScale(.62f * 1280, .88f * 720);
        m.postTranslate(.64f * 1280, .46f * 720);
        light.setLocalMatrix(m);
        fill(WHITE).setShader(light);
        c.drawRect(x0, y0, x1, y1, paint);
        for (int i = 0; i < MICROBES.length; i++) microbe(c, MICROBES[i], time * .35 + i * 1.7);

        boolean large = page != Page.CARD;
        logo(c, large ? 74 : 40, large ? 108 : 70, large ? 62 : 34, large ? 5 : 3.5f);
        if (page == Page.CARD) c.drawRoundRect(392, 44, 1208, 604, 26, 26, fill(CARD));
        else if (page == Page.START) capsule(c, time);
        else c.drawRoundRect(392, 262, 888, 458, 26, 26, fill(0xE6071C6C));
        if (page != Page.BUSY) c.drawRect(x0, 674, x1, y1, fill(0x96071A64));
        c.restore();
        if (moving) postInvalidateDelayed(33);
    }

    private void microbe(Canvas c, float[] a, double t) {
        c.save();
        c.translate(a[1] + 7 * sin(t), a[2] + 6 * cos(t * .8));
        c.rotate((float) Math.toDegrees(a[4] + .18 * Math.sin(t * .6)));
        c.scale(a[3] / 60, a[3] / 60);
        c.translate(-30, -30);
        line(0x4AC9EFFF, 4);
        if (a[0] == 0) {
            c.drawCircle(30, 30, 13, paint);
            for (int i = 0; i < 8; i++) {
                double r = i * Math.PI / 4;
                c.drawLine(30 + 19 * cos(r), 30 + 19 * sin(r), 30 + 27 * cos(r), 30 + 27 * sin(r), paint);
            }
        } else if (a[0] == 1) {
            c.drawOval(8, 21, 52, 39, paint);
            for (float[] l : LEGS) c.drawLine(l[0], l[1], l[2], l[3], paint);
        } else {
            path.rewind();
            for (int i = 0; i < 25; i++) {
                float y = 30 + 8 * sin(i * Math.PI / 6);
                if (i == 0) path.moveTo(6, y);
                else path.lineTo(6 + 2 * i, y);
            }
            c.drawPath(path, paint);
        }
        c.restore();
    }

    private void outlined(Canvas c, String what, float x, float y, float size, float edge, float stretch, Paint.Align align) {
        for (int i = 0; i < 2; i++) {
            if (i == 0) {
                line(INK, 2 * edge);
                paint.setStrokeJoin(Paint.Join.ROUND);
            } else {
                fill(WHITE);
            }
            paint.setTypeface(bold);
            paint.setTextSize(size);
            paint.setTextScaleX(stretch);
            paint.setTextAlign(align);
            c.drawText(what, x, y, paint);
        }
    }

    private void logo(Canvas c, float size, float y, float pitch, float edge) {
        outlined(c, "MICRO", 78, y, size, edge, 1.12f, Paint.Align.LEFT);
        outlined(c, "MANIACS", 78, y + pitch, size, edge, 1.12f, Paint.Align.LEFT);
    }

    private void capsule(Canvas c, double time) {
        final float x = 700, y = 46, w = 452, h = 590, r = 226, level = y + h - 116, mid = x + w / 2;
        for (int i = 1; i <= 6; i++) c.drawRoundRect(x - i * 3, y - i * 3 + 12, x + w + i * 3, y + h + i * 3 + 12, r + i * 3, r + i * 3, fill(0x10061E64));
        c.drawRoundRect(x, y, x + w, y + h, r, r, shade(x, 0, x + w, 0, new int[] {0x6BDCECFF, 0x229CC4F4, 0x57062882, 0x1E9CC4F4, 0x5ADCECFF},
                new float[] {0, .14f, .5f, .86f, 1}));
        if (figure != null) {
            /* wider than the capsule: the figure leans out of it, but not below the surface */
            float fw = 520, fh = fw * figure.getHeight() / figure.getWidth(), up = level + 34 - fh;
            path.rewind();
            path.addRoundRect(x + 4, y + 4, x + w - 4, y + h - 4, r - 4, r - 4, Path.Direction.CW);
            path.addRect(mid - fw / 2, up, mid + fw / 2, level + 1, Path.Direction.CW);
            c.save();
            c.clipPath(path);
            c.drawBitmap(figure, null, new RectF(mid - fw / 2, up, mid + fw / 2, up + fh), fill(WHITE));
            c.restore();
        }
        c.save();
        c.clipRect(x, level, x + w, y + h);
        c.drawRoundRect(x + 4, y + 4, x + w - 4, y + h - 4, r - 4, r - 4, shade(0, level, 0, y + h, new int[] {0xECC9F04F, 0xFA86C30C}, null));
        c.restore();
        float deep = level - (y + h - r), half = (float) Math.sqrt((r - 4) * (r - 4) - deep * deep);
        c.drawLine(mid - half, level + 1, mid + half, level + 1, line(0xFFF4FFD0, 4));
        for (int i = 0; i < BUBBLES.length; i++)
            c.drawCircle(BUBBLES[i][0], BUBBLES[i][1] + 3 * sin(time * 1.3 + i), BUBBLES[i][2], line(0xAAF6FFD8, 2));
        c.drawRoundRect(x + 52, y + 62, x + 76, y + 362, 12, 12, fill(0x46FFFFFF));
        c.drawRoundRect(x + 2, y + 2, x + w - 2, y + h - 2, r - 2, r - 2, line(0xFFBFE6FF, 4));
        if (!name.isEmpty()) outlined(c, name, mid, level + 58, 34, 3.5f, 1, Paint.Align.CENTER);
    }

    // ---- what is marked, and switches

    private abstract static class Drawn extends Drawable {
        @Override
        public boolean isStateful() {
            return true;
        }

        @Override
        protected boolean onStateChange(int[] state) {
            invalidateSelf();
            return true;
        }

        boolean is(int what) {
            for (int s : getState()) if (s == what) return true;
            return false;
        }

        @Override
        public void setAlpha(int alpha) { }

        @Override
        public void setColorFilter(ColorFilter filter) { }

        @Override
        @SuppressWarnings("deprecation")
        public int getOpacity() {
            return PixelFormat.TRANSLUCENT;
        }
    }

    private final class Marked extends Drawn {
        private final boolean drop;

        Marked(boolean drop) {
            this.drop = drop;
        }

        @Override
        public void draw(Canvas c) {
            if (!is(android.R.attr.state_focused) && !is(android.R.attr.state_pressed) && !is(android.R.attr.state_activated)) return;
            c.save();
            c.translate(getBounds().left, getBounds().top);
            c.scale(scale, scale);
            float w = getBounds().width() / scale, h = getBounds().height() / scale, r = h / 2;
            if (!drop) {
                c.drawRoundRect(0, 0, w, h, r, r, fill(0x3D78CDFF));
                c.drawRoundRect(1.5f, 1.5f, w - 1.5f, h - 1.5f, r, r, line(LIME, 3));
            } else {
                c.drawRoundRect(0, 0, w, h, r, r, fill(0xFFF4FFD0));
                c.drawRoundRect(3, 3, w - 3, h - 3, r - 3, r - 3, shade(0, 3, 0, h - 3,
                        new int[] {0xFFE9FF7A, 0xFFC3EE2F, 0xFFA2D414, 0xFFB9E62A}, new float[] {0, .5f, .5f, 1}));
                c.drawRoundRect(8, 5, w - 8, 5 + (h - 6) * .4f, h * .2f, h * .2f, shade(0, 5, 0, 5 + (h - 6) * .4f, new int[] {0xAAFFFFFF, 0x00FFFFFF}, null));
                fill(0xFFF6FFD8);
                c.drawCircle(w - 34, r, 6, paint);
                c.drawCircle(w - 52, r + 6, 3, paint);
                c.drawCircle(w - 43, r - 9, 2, paint);
            }
            c.restore();
        }
    }

    private final class Pill extends Drawn {
        private final boolean knob;

        Pill(boolean knob) {
            this.knob = knob;
        }

        @Override
        public int getIntrinsicWidth() {
            return px(knob ? 29 : 58);
        }

        @Override
        public int getIntrinsicHeight() {
            return px(28);
        }

        @Override
        public void draw(Canvas c) {
            boolean on = is(android.R.attr.state_checked);
            RectF b = new RectF(getBounds());
            if (knob) c.drawCircle(b.centerX(), b.centerY(), 10 * scale, fill(on ? INK : 0xFFA9C6EE));
            else c.drawRoundRect(b.left, b.centerY() - 14 * scale, b.right, b.centerY() + 14 * scale, 14 * scale, 14 * scale, fill(on ? LIME : TROUGH));
        }
    }

    /** The bar of the card that shows how far the work is. */
    static final class Bar extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private int at;

        Bar(Context c) {
            super(c);
            paint.setColor(Color.WHITE);
        }

        void at(int thousandth) {
            at = thousandth;
            invalidate();
        }

        @Override
        protected void onDraw(Canvas c) {
            float w = getWidth(), h = getHeight();
            paint.setColor(TROUGH);
            c.drawRoundRect(0, 0, w, h, h / 2, h / 2, paint);
            paint.setColor(LIME);
            if (at > 0) c.drawRoundRect(0, 0, Math.max(h, w * at / 1000), h, h / 2, h / 2, paint);
        }
    }
}
