package io.github.taktloss.micromaniacs;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Puts what the app brings along into its own folder, where the game reads and writes files as on a computer.
 * files.txt in the app names every file: size, SHA-256, path. The copy of it in the folder (.ready) is written last
 * and says what is there, so an interrupted start goes on where it stopped and an update copies what changed.
 */
final class GameFiles {
    interface Source {
        InputStream open(String path) throws IOException;
    }

    interface Progress {
        void at(long done, long total);
    }

    static final class NoSpace extends IOException {
        private static final long serialVersionUID = 1;
        final long missing;

        NoSpace(long missing) {
            super("no space: " + missing + " bytes missing");
            this.missing = missing;
        }
    }

    private static final class Entry {
        long size;
        String sha;
    }

    private static final String LIST = "files.txt";
    private static final long SPARE = 50L << 20;       // saves, log
    /** From the first start on these belong to the player. */
    private static final String[] PLAYERS = {"settings.toml", "menu.ini", "keybinds.ini", "input.ini"};
    /** The choice of tracks and mods is made on the computer: a new one replaces what the player set here. */
    private static final String CHOICE = "mods/state.toml";

    private GameFiles() {}

    /** Returns whether anything had to be copied. */
    static boolean sync(Source app, File dir, long free, Progress progress) throws IOException {
        byte[] listed;
        try (InputStream in = app.open(LIST)) {
            listed = all(in);
        }
        Map<String, Entry> wanted = parse(listed);
        File ready = new File(dir, ".ready"), part = new File(dir, ".part");
        Map<String, Entry> had = ready.isFile() ? parse(read(ready)) : new LinkedHashMap<>();
        Map<String, Entry> begun = part.isFile() ? parse(read(part)) : new LinkedHashMap<>();

        List<String> copy = new ArrayList<>();
        long total = 0;
        for (Map.Entry<String, Entry> e : wanted.entrySet()) {
            File at = new File(dir, e.getKey());
            Entry was = had.containsKey(e.getKey()) ? had.get(e.getKey()) : begun.get(e.getKey());
            boolean same = was != null && was.sha.equals(e.getValue().sha);
            boolean there = at.isFile();
            if (there && isPlayers(e.getKey())) continue;
            if (there && same && (e.getKey().equals(CHOICE) || at.length() == e.getValue().size)) continue;
            copy.add(e.getKey());
            total += e.getValue().size;
        }
        if (copy.isEmpty() && had.keySet().equals(wanted.keySet())) return false;
        if (total + SPARE > free) throw new NoSpace(total + SPARE - free);
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("mkdir " + dir);

        // From here on the folder is neither the old game nor the new one until .ready is back.
        try (OutputStream begin = new FileOutputStream(part, true)) {
            for (Map.Entry<String, Entry> e : had.entrySet()) begin.write(line(e.getKey(), e.getValue()));
        }
        if (ready.exists() && !ready.delete()) throw new IOException("delete " + ready);
        long done = 0;
        for (String path : copy) {
            Entry e = wanted.get(path);
            done = copyOne(app, path, e, new File(dir, path), done, total, progress);
            try (OutputStream note = new FileOutputStream(part, true)) {
                note.write(line(path, e));
            }
        }
        begun.putAll(had);
        for (String path : begun.keySet())
            if (!wanted.containsKey(path) && !isPlayers(path)) new File(dir, path).delete();
        File fresh = new File(dir, ".ready.new");
        try (OutputStream out = new FileOutputStream(fresh)) {
            out.write(listed);
        }
        if (!fresh.renameTo(ready)) throw new IOException("rename " + fresh);
        part.delete();
        return true;
    }

    private static boolean isPlayers(String path) {
        for (String p : PLAYERS) if (p.equals(path)) return true;
        return path.startsWith("saves/");
    }

    private static long copyOne(Source app, String path, Entry e, File to, long done, long total, Progress progress)
            throws IOException {
        File parent = to.getParentFile(), fresh = new File(to.getPath() + ".new");
        if (!parent.isDirectory() && !parent.mkdirs()) throw new IOException("mkdir " + parent);
        MessageDigest sum;
        try {
            sum = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IOException(impossible);
        }
        long size = 0;
        try (InputStream in = app.open(path); FileOutputStream out = new FileOutputStream(fresh)) {
            byte[] buffer = new byte[1 << 20];
            for (int n; (n = in.read(buffer)) > 0; ) {
                out.write(buffer, 0, n);
                sum.update(buffer, 0, n);
                size += n;
                if (size % (32 << 20) < n) out.getFD().sync();      // half a gigabyte must not pile up in memory
                progress.at(done + size, total);
            }
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : sum.digest()) hex.append(String.format("%02x", b));
        if (size != e.size || !hex.toString().equals(e.sha)) {
            fresh.delete();
            throw new IOException("damaged in the app: " + path);
        }
        if (to.exists() && !to.delete()) throw new IOException("delete " + to);
        if (!fresh.renameTo(to)) throw new IOException("rename " + fresh);
        return done + size;
    }

    private static byte[] line(String path, Entry e) {
        return (e.size + " " + e.sha + " " + path + "\n").getBytes(StandardCharsets.UTF_8);
    }

    /** InputStream.readAllBytes only came with Android 13. */
    private static byte[] all(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[1 << 16];
        for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
        return out.toByteArray();
    }

    private static byte[] read(File f) throws IOException {
        try (InputStream in = new FileInputStream(f)) {
            return all(in);
        }
    }

    /** A line cut off by a crash is no entry. */
    private static Map<String, Entry> parse(byte[] text) throws IOException {
        Map<String, Entry> all = new LinkedHashMap<>();
        BufferedReader in = new BufferedReader(new InputStreamReader(new ByteArrayInputStream(text), StandardCharsets.UTF_8));
        for (String l; (l = in.readLine()) != null; ) {
            String[] p = l.split(" ", 3);
            if (p.length < 3 || p[1].length() != 64 || p[2].isEmpty() || p[2].startsWith("/") || p[2].contains("..")) continue;
            Entry e = new Entry();
            try {
                e.size = Long.parseLong(p[0]);
            } catch (NumberFormatException broken) {
                continue;
            }
            e.sha = p[1];
            all.put(p[2], e);
        }
        return all;
    }
}
