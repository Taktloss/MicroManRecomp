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
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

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

    /** Not the file that was asked for. */
    static final class WrongFile extends IOException {
        private static final long serialVersionUID = 1;

        WrongFile(String what) {
            super(what);
        }
    }

    private static final class Entry {
        long size;
        String sha;
    }

    /** A file of the player's disc that is still to come; name is the one it has on the computer. */
    static final class Track {
        private final Entry entry;
        private final String path;
        final String name;
        final long size;

        Track(Entry entry, String path, String name) {
            this.entry = entry;
            this.path = path;
            this.name = name;
            this.size = entry.size;
        }
    }

    /** Only in an app without the disc: size, SHA-256, path, tab, name of each of its files. */
    private static final String DISC = "disc.txt";
    /** The files of the disc that have been checked here. */
    private static final String DISC_THERE = ".disc";

    private static final String DATA_TRACK = "disc/track1.bin";

    private static final String LIST = "files.txt";
    private static final long SPARE = 50L << 20;       // saves, log
    /** From the first start on these belong to the player. */
    private static final String[] PLAYERS = {"settings.toml", "menu.ini", "keybinds.ini", "input.ini"};
    /** The choice of tracks and mods is made on the computer: a new one replaces what the player set here. */
    private static final String CHOICE = "mods/state.toml";

    /** The choice before that one, for the tracks the player added here: Tracks.merge takes them over and deletes it. */
    private static final String CHOICE_BEFORE = "mods/state.old/state.toml";
    /** Written by mm_app_tracks.cpp: the packages the player added here, one on a line. */
    private static final String OWN = "mods/own.txt";
    private static final String PACKAGES = "mods/installed/";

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

        Set<String> own = new HashSet<>();
        File ownList = new File(dir, OWN);
        if (ownList.isFile()) for (String id : new String(read(ownList), StandardCharsets.UTF_8).split("\n")) own.add(id);

        List<String> copy = new ArrayList<>();
        long total = 0;
        for (Map.Entry<String, Entry> e : wanted.entrySet()) {
            if (isOwn(e.getKey(), own)) continue;
            File at = new File(dir, e.getKey());
            Entry was = had.containsKey(e.getKey()) ? had.get(e.getKey()) : begun.get(e.getKey());
            boolean same = was != null && was.sha.equals(e.getValue().sha);
            boolean there = at.isFile();
            if (there && isPlayers(e.getKey())) continue;
            if (there && same && (e.getKey().equals(CHOICE) || at.length() == e.getValue().size)) continue;
            free += drop(new File(dir, e.getKey() + ".new"));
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
            if (path.equals(CHOICE) && !own.isEmpty()) keep(new File(dir, CHOICE), new File(dir, CHOICE_BEFORE));
            done = copyOne(app, path, e, new File(dir, path), done, total, progress);
            try (OutputStream note = new FileOutputStream(part, true)) {
                note.write(line(path, e));
            }
        }
        if (!own.isEmpty() && !wanted.containsKey(CHOICE) && new File(dir, CHOICE).isFile()) keep(new File(dir, CHOICE), new File(dir, CHOICE_BEFORE));
        begun.putAll(had);
        for (String path : begun.keySet())
            if (!wanted.containsKey(path) && !isPlayers(path) && !isOwn(path, own) && !(wanted.containsKey(DISC) && path.startsWith("disc/")))
                new File(dir, path).delete();
        File fresh = new File(dir, ".ready.new");
        try (OutputStream out = new FileOutputStream(fresh)) {
            out.write(listed);
        }
        if (!fresh.renameTo(ready)) throw new IOException("rename " + fresh);
        part.delete();
        return true;
    }

    /** What the player still has to bring; empty when the disc is in the app. */
    static List<Track> missing(File dir) throws IOException {
        List<Track> out = new ArrayList<>();
        File list = new File(dir, DISC), there = new File(dir, DISC_THERE);
        if (!list.isFile()) return out;
        Map<String, Entry> known = there.isFile() ? parse(read(there)) : new LinkedHashMap<>();
        for (Map.Entry<String, Entry> e : parse(read(list)).entrySet()) {
            String[] names = e.getKey().split("\t", 2);
            Track t = new Track(e.getValue(), names[0], names[names.length - 1]);
            File at = new File(dir, t.path);
            if (at.isFile() && at.length() == t.size) {
                Entry was = known.get(t.path);
                if (was != null && was.sha.equals(t.entry.sha)) continue;
                if (sum(at).equals(t.entry.sha)) {       // left by an app that had the disc inside
                    note(there, t);
                    continue;
                }
            }
            out.add(t);
        }
        return out;
    }

    /** Takes one of the files that are missing. Which one is told by its content; size (0 or less: not known) only saves
     *  reading a file that cannot be it. */
    static void take(InputStream in, File dir, long size, List<Track> lacks, long free, Progress progress) throws IOException {
        long most = 0;
        for (Track t : lacks) {
            free += drop(new File(dir, t.path + ".new"));
            if (size <= 0 || t.size == size) most = Math.max(most, t.size);
        }
        if (most == 0) throw new WrongFile("size " + size);
        if (most + SPARE > free) throw new NoSpace(most + SPARE - free);
        File fresh = new File(dir, lacks.get(0).path + ".new");
        fresh.getParentFile().mkdirs();
        try {
            MessageDigest sum = sha256();
            long done = 0;
            try (InputStream from = in; OutputStream out = new FileOutputStream(fresh)) {
                byte[] buffer = new byte[1 << 20];
                for (int n; (n = from.read(buffer)) > 0; ) {
                    done += n;
                    if (done > most) throw new WrongFile("too long");
                    sum.update(buffer, 0, n);
                    out.write(buffer, 0, n);
                    progress.at(done, most);
                }
            }
            String is = hex(sum);
            for (Track t : lacks) {
                if (t.size != done || !t.entry.sha.equals(is)) continue;
                if (!fresh.renameTo(new File(dir, t.path))) throw new IOException("cannot write " + t.path);
                note(new File(dir, DISC_THERE), t);
                return;
            }
            throw new WrongFile("another file");
        } finally {
            drop(fresh);
        }
    }

    private static void note(File there, Track t) throws IOException {
        try (OutputStream out = new FileOutputStream(there, true)) {
            out.write(line(t.path, t.entry));
        }
    }

    private static MessageDigest sha256() throws IOException {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IOException(impossible);
        }
    }

    private static String hex(MessageDigest sum) {
        StringBuilder hex = new StringBuilder();
        for (byte b : sum.digest()) hex.append(String.format("%02x", b));
        return hex.toString();
    }

    private static String sum(File f) throws IOException {
        MessageDigest sum = sha256();
        try (InputStream in = new FileInputStream(f)) {
            byte[] buffer = new byte[1 << 20];
            for (int n; (n = in.read(buffer)) > 0; ) sum.update(buffer, 0, n);
        }
        return hex(sum);
    }

    /** Half a file of a start that was cut off; returns the room it took. */
    private static long drop(File half) {
        long size = half.length();
        return half.delete() ? size : 0;
    }

    private static boolean isOwn(String path, Set<String> own) {
        if (!path.startsWith(PACKAGES)) return false;
        int end = path.indexOf('/', PACKAGES.length());
        return end > 0 && own.contains(path.substring(PACKAGES.length(), end));
    }

    /** One that is there already is from an update that was cut off, and the right one. */
    private static void keep(File now, File before) throws IOException {
        if (!now.isFile() || before.isFile()) return;
        File folder = before.getParentFile(), fresh = new File(before.getPath() + ".new");
        if (!folder.isDirectory() && !folder.mkdirs()) throw new IOException("mkdir " + folder);
        try (OutputStream out = new FileOutputStream(fresh)) {
            out.write(read(now));
        }
        if (!fresh.renameTo(before)) throw new IOException("rename " + fresh);
    }

    /** SHA-256 of the disc's data track, by which a package says what it is for; "" when it is not known. */
    static String disc(File dir) throws IOException {
        for (String list : new String[] {DISC, ".ready"}) {
            File f = new File(dir, list);
            if (!f.isFile()) continue;
            for (Map.Entry<String, Entry> e : parse(read(f)).entrySet())
                if (e.getKey().split("\t")[0].equals(DATA_TRACK)) return e.getValue().sha;
        }
        return "";
    }

    private static boolean isPlayers(String path) {
        for (String p : PLAYERS) if (p.equals(path)) return true;
        return path.startsWith("saves/");
    }

    private static long copyOne(Source app, String path, Entry e, File to, long done, long total, Progress progress)
            throws IOException {
        File parent = to.getParentFile(), fresh = new File(to.getPath() + ".new");
        if (!parent.isDirectory() && !parent.mkdirs()) throw new IOException("mkdir " + parent);
        MessageDigest sum = sha256();
        long size = 0;
        try (InputStream in = app.open(path); FileOutputStream out = new FileOutputStream(fresh)) {
            byte[] buffer = new byte[1 << 20];
            for (int n; (n = in.read(buffer)) > 0; ) {
                out.write(buffer, 0, n);
                sum.update(buffer, 0, n);
                size += n;
                if (size > e.size) break;
                if (size % (32 << 20) < n) out.getFD().sync();      // half a gigabyte must not pile up in memory
                progress.at(done + size, total);
            }
        } catch (IOException e2) {
            drop(fresh);
            throw e2;
        }
        if (size != e.size || !hex(sum).equals(e.sha)) {
            fresh.delete();
            throw new WrongFile("damaged: " + path);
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
