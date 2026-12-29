package io.github.taktloss.micromaniacs;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** What the player chose as a track: one package (.psxmod), or a .zip with several of them. */
final class TrackFiles {
    /** More than any of them needs; the game's code has the limits for what is inside a package. */
    private static final int MOST = 100;
    private static final long SPARE = 50L << 20;

    private TrackFiles() {}

    /** Copies what may come from anywhere, its length unknown, into a file. */
    static void copy(InputStream from, File to, long free) throws IOException {
        long left = free - SPARE;
        try (InputStream in = from; OutputStream out = new FileOutputStream(to)) {
            byte[] buffer = new byte[1 << 16];
            for (int n; (n = in.read(buffer)) > 0; ) {
                left -= n;
                if (left < 0) throw new GameFiles.NoSpace(SPARE);
                out.write(buffer, 0, n);
            }
        }
    }

    /** The packages in it, unpacked into the folder where there are several; none when it is something else. */
    static List<File> packages(File chosen, File into, long free) throws IOException {
        List<File> out = new ArrayList<>();
        try (ZipFile zip = new ZipFile(chosen)) {
            if (zip.getEntry("manifest.toml") != null) return Collections.singletonList(chosen);
            long left = free;
            for (ZipEntry e : Collections.list(zip.entries())) {
                if (e.isDirectory() || !e.getName().toLowerCase(Locale.ROOT).endsWith(".psxmod") || e.getName().startsWith("__MACOSX/")) continue;
                if (out.size() == MOST) break;
                File to = new File(into, "track" + out.size() + ".psxmod");      // never a name from the file
                copy(zip.getInputStream(e), to, left);
                left -= to.length();
                out.add(to);
            }
        }
        return out;
    }
}
