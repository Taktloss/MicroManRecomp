package io.github.taktloss.micromaniacs;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** What the game's own code does for the start page (menu/mm_app_jni.cpp): the tracks, and its letters and figures. */
final class Tracks {
    static final int OK = 0, BROKEN = 1, NO_TRACK = 2, OTHER_DISC = 3, FAILED = 4, FULL = 5;

    static final class Track {
        String id, name;
        String pack;            // the name of the package it shares with others, "" when it is alone
        boolean on, own;
    }

    static {
        System.loadLibrary("SDL3");
        System.loadLibrary("main");
    }

    private Tracks() {}

    static List<Track> all(File mods) {
        List<Track> out = new ArrayList<>();
        for (String line : new String(list(mods.getPath()), StandardCharsets.UTF_8).split("\n")) {
            String[] p = line.split("\t", -1);
            if (p.length != 5) continue;
            Track t = new Track();
            t.id = p[0];
            t.name = p[1];
            t.on = p[2].equals("1");
            t.own = p[3].equals("1");
            t.pack = p[4];
            out.add(t);
        }
        return out;
    }

    private static native byte[] list(String mods);

    static native int add(String mods, String file, String disc);

    static native boolean set(String mods, String id, boolean on);

    static native boolean remove(String mods, String id);

    static native boolean merge(String mods);

    /** The letters of the menu, as a font file. */
    static native byte[] font(boolean bold);

    /** One of the figures, 0 to 7, from the disc: width, height, then its dots as ARGB; null when it cannot be read. */
    static native int[] figure(String disc, int index);

    static native String figureName(int index);

    /** The game was left in the middle, and this version can go on there. dir: the folder of the game. */
    static native boolean kept(String dir);

    /** Inside the running game: saves it by itself. Comes back when that is done, after half a second at the latest. */
    static native void saveNow();
}
