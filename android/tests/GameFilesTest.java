package io.github.taktloss.micromaniacs;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Runs on the computer: javac with GameFiles.java, then java. */
public final class GameFilesTest {
    static final long PLENTY = 1L << 40;

    static final class App implements GameFiles.Source {
        final Map<String, byte[]> files = new TreeMap<>();
        String breakAt = "";
        int opened;

        App put(String path, String text) {
            files.put(path, text.getBytes());
            return this;
        }

        @Override
        public InputStream open(String path) throws IOException {
            if (path.equals("files.txt")) return new ByteArrayInputStream(list());
            opened++;
            byte[] all = files.get(path);
            if (all == null) throw new FileNotFoundException(path);
            if (!path.equals(breakAt)) return new ByteArrayInputStream(all);
            return new InputStream() {
                int at;

                @Override
                public int read() throws IOException {
                    if (at >= all.length / 2) throw new IOException("cut");
                    return all[at++];
                }
            };
        }

        byte[] list() throws IOException {
            StringBuilder s = new StringBuilder();
            try {
                for (Map.Entry<String, byte[]> e : files.entrySet()) {
                    StringBuilder hex = new StringBuilder();
                    for (byte b : MessageDigest.getInstance("SHA-256").digest(e.getValue())) hex.append(String.format("%02x", b));
                    s.append(e.getValue().length).append(' ').append(hex).append(' ').append(e.getKey()).append('\n');
                }
            } catch (java.security.NoSuchAlgorithmException e) {
                throw new IOException(e);
            }
            return s.toString().getBytes();
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }

    static String text(File dir, String path) throws IOException {
        return new String(Files.readAllBytes(new File(dir, path).toPath()));
    }

    static App app() {
        return new App().put("disc/track1.bin", "t".repeat(3000)).put("disc/game.cue", "cue").put("game.toml", "one")
                .put("settings.toml", "ours").put("menu.ini", "de").put("mods/state.toml", "tracks 1").put("mods/old.bin", "old");
    }

    static boolean sync(App a, File dir) throws IOException {
        return GameFiles.sync(a, dir, PLENTY, (d, t) -> check(d <= t, "progress"));
    }

    static void firstStartCopiesAll(File dir) throws IOException {
        App a = app();
        check(sync(a, dir), "something to do");
        for (String p : a.files.keySet()) check(text(dir, p).equals(new String(a.files.get(p))), p);
        check(text(dir, ".ready").equals(new String(a.list())), ".ready");
        check(!new File(dir, ".part").exists(), ".part gone");
        a.opened = 0;
        check(!sync(a, dir) && a.opened == 0, "nothing the second time");
    }

    static void tooLittleSpace(File dir) throws IOException {
        try {
            GameFiles.sync(app(), dir, 1000, (d, t) -> {});
            check(false, "must refuse");
        } catch (GameFiles.NoSpace e) {
            check(e.missing > 2000, "says how much");
        }
        check(!new File(dir, ".ready").exists() && !new File(dir, "game.toml").exists(), "nothing half done");
        check(sync(app(), dir), "goes on with room");
    }

    static void brokenCopyIsRepeated(File dir) throws IOException {
        App a = app();
        a.breakAt = "disc/track1.bin";
        try {
            sync(a, dir);
            check(false, "must break");
        } catch (IOException expected) {
            check(!new File(dir, ".ready").exists() && !new File(dir, "disc/track1.bin").exists(), "no half file");
        }
        a.breakAt = "game.toml";
        try {
            sync(a, dir);
            check(false, "must break again");
        } catch (IOException expected) { }
        a.breakAt = "";
        a.opened = 0;
        check(sync(a, dir), "second try");
        check(text(dir, "disc/track1.bin").length() == 3000, "whole");
        check(a.opened == a.files.size() - 2, "what was finished is not copied again: " + a.opened);
    }

    /** Killed in the middle: what lies there half does not take the room for the second try. */
    static void leftoversMakeRoom(File dir) throws IOException {
        App a = app();
        new File(dir, "disc").mkdirs();
        Files.write(new File(dir, "disc/track1.bin.new").toPath(), new byte[2500]);
        long need = (50L << 20) + 3000 + "cue".length() + "one".length() + "ours".length() + "de".length() + "tracks 1".length() + "old".length();
        check(GameFiles.sync(a, dir, need - 2500, (d, t) -> {}), "enough with the leftover gone");
        a.breakAt = "disc/track1.bin";
        new File(dir, "disc/track1.bin").delete();
        try {
            sync(a, dir);
            check(false, "must break");
        } catch (IOException expected) { }
        check(!new File(dir, "disc/track1.bin.new").exists(), "nothing half is left");
    }

    static void updateKeepsThePlayersFiles(File dir) throws IOException {
        App a = app();
        sync(a, dir);
        new File(dir, "saves").mkdirs();
        Files.write(new File(dir, "saves/card1.mcd").toPath(), "record".getBytes());
        Files.write(new File(dir, "settings.toml").toPath(), "player".getBytes());
        Files.write(new File(dir, "menu.ini").toPath(), "fr".getBytes());
        Files.write(new File(dir, "mods/state.toml").toPath(), "player's".getBytes());
        a.put("game.toml", "two").put("settings.toml", "ours 2").put("menu.ini", "it");
        a.files.remove("mods/old.bin");
        a.opened = 0;
        check(sync(a, dir), "update");
        check(a.opened == 1, "only what changed, not the disc: " + a.opened);
        check(text(dir, "game.toml").equals("two"), "game.toml");
        check(text(dir, "saves/card1.mcd").equals("record"), "saves");
        check(text(dir, "settings.toml").equals("player") && text(dir, "menu.ini").equals("fr"), "settings");
        check(text(dir, "mods/state.toml").equals("player's"), "same choice in the app: the player's stays");
        check(!new File(dir, "mods/old.bin").exists(), "gone from the app, gone here");
        a.put("mods/state.toml", "tracks 2");
        check(sync(a, dir) && text(dir, "mods/state.toml").equals("tracks 2"), "a new choice made on the computer arrives");
    }

    /** Tracks added on the device: a new app neither deletes nor replaces them, and their switches are handed on. */
    static void updateKeepsAddedTracks(File dir) throws IOException {
        App a = app().put("mods/installed/t.app/1/x", "app 1").put("mods/installed/t.both/1/x", "app's");
        sync(a, dir);
        a.put("mods/state.toml", "tracks 1b");
        sync(a, dir);
        check(!new File(dir, "mods/state.old").exists(), "nothing added, nothing to hand on");
        Files.write(new File(dir, "mods/own.txt").toPath(), "t.own\nt.both\n".getBytes());
        new File(dir, "mods/installed/t.own/1").mkdirs();
        Files.write(new File(dir, "mods/installed/t.own/1/x").toPath(), "own".getBytes());
        Files.write(new File(dir, "mods/installed/t.both/1/x").toPath(), "player's newer".getBytes());
        Files.write(new File(dir, "mods/state.toml").toPath(), "with own".getBytes());
        check(!sync(a, dir), "nothing to do");
        a.files.remove("mods/installed/t.app/1/x");
        a.put("mods/installed/t.both/1/x", "app's 2").put("mods/state.toml", "tracks 2");
        check(sync(a, dir), "update");
        check(!new File(dir, "mods/installed/t.app/1/x").exists() && text(dir, "mods/installed/t.own/1/x").equals("own"), "own stays");
        check(text(dir, "mods/installed/t.both/1/x").equals("player's newer"), "and is not replaced");
        check(text(dir, "mods/state.toml").equals("tracks 2") && text(dir, "mods/state.old/state.toml").equals("with own"), "both choices are there");
        a.put("mods/state.toml", "tracks 3");
        sync(a, dir);
        check(text(dir, "mods/state.old/state.toml").equals("with own"), "the one with the player's switches, until it is merged");
        a.files.remove("mods/installed/t.both/1/x");
        sync(a, dir);
        check(text(dir, "mods/installed/t.both/1/x").equals("player's newer"), "gone from the app, still the player's");
        Files.write(new File(dir, "mods/own.txt").toPath(), "t.own\n".getBytes());
        a.put("mods/installed/t.both/1/x", "app's 3");
        new File(dir, "mods/installed/t.both/1/x").delete();
        check(sync(a, dir) && text(dir, "mods/installed/t.both/1/x").equals("app's 3"), "taken away: the app's is back");
    }

    static void whichDisc(File dir) throws IOException {
        check(GameFiles.disc(dir).isEmpty(), "not known");
        sync(app(), dir);
        String is = GameFiles.disc(dir);
        check(is.length() == 64, "inside");
        File other = new File(dir, "small");
        sync(small(app()), other);
        check(GameFiles.disc(other).equals(is), "brought by the player");
    }

    static void damagedFile(File dir) throws IOException {
        App a = app();
        sync(a, dir);
        Files.write(new File(dir, "disc/track1.bin").toPath(), "short".getBytes());
        check(sync(a, dir) && text(dir, "disc/track1.bin").length() == 3000, "wrong length is copied again");
        new File(dir, "game.toml").delete();
        check(sync(a, dir) && text(dir, "game.toml").equals("one"), "missing file comes back");
    }

    /** An app without the disc: the player brings its files. */
    static App small(App full) throws IOException {
        App a = new App();
        a.files.putAll(full.files);
        a.files.remove("disc/track1.bin");
        for (String l : new String(full.list()).split("\n"))
            if (l.endsWith("disc/track1.bin")) a.put("disc.txt", l + "\tMy (Track 1).bin\n");
        return a;
    }

    static InputStream in(String s) {
        return new ByteArrayInputStream(s.getBytes());
    }

    static void ownDisc(File dir) throws IOException {
        App full = app(), a = small(full);
        sync(a, dir);
        List<GameFiles.Track> lacks = GameFiles.missing(dir);
        check(lacks.size() == 1 && lacks.get(0).name.equals("My (Track 1).bin") && lacks.get(0).size == 3000, "asks for it");
        try {
            GameFiles.take(in("x".repeat(3000)), dir, 3000, lacks, PLENTY, (d, t) -> {});
            check(false, "another disc of the same size");
        } catch (GameFiles.WrongFile expected) { }
        check(GameFiles.missing(dir).size() == 1 && !new File(dir, "disc/track1.bin.new").exists(), "nothing taken");
        try {
            GameFiles.take(in("t".repeat(3000)), dir, 3000, lacks, 1000, (d, t) -> {});
            check(false, "no room");
        } catch (GameFiles.NoSpace expected) { }
        GameFiles.take(in("t".repeat(3000)), dir, 3000, lacks, PLENTY, (d, t) -> {});
        check(GameFiles.missing(dir).isEmpty(), "complete");
        a.put("game.toml", "two");
        sync(a, dir);
        check(GameFiles.missing(dir).isEmpty() && text(dir, "game.toml").equals("two"), "an update does not ask again");
        Files.write(new File(dir, "disc/track1.bin").toPath(), "short".getBytes());
        check(GameFiles.missing(dir).size() == 1, "damaged");
    }

    /** Some places, a cloud for one, do not say how long a file is. */
    static void filesOfUnknownLength(File dir) throws IOException {
        App a = app();
        a.put("disc/track2.bin", "v".repeat(500));
        String list = "";
        for (String l : new String(a.list()).split("\n")) if (l.contains("disc/track")) list += l + "\tT\n";
        a.files.remove("disc/track1.bin");
        a.files.remove("disc/track2.bin");
        a.put("disc.txt", list);
        sync(a, dir);
        check(GameFiles.missing(dir).size() == 2, "both");
        for (String wrong : new String[] {"", "v".repeat(499), "w".repeat(500), "t".repeat(3001), "t".repeat(9000)})
            try {
                GameFiles.take(in(wrong), dir, -1, GameFiles.missing(dir), PLENTY, (d, t) -> {});
                check(false, "wrong file of " + wrong.length());
            } catch (GameFiles.WrongFile expected) { }
        check(GameFiles.missing(dir).size() == 2 && new File(dir, "disc").list((d, n) -> n.endsWith(".new")).length == 0, "nothing taken");
        long[] top = {0};
        GameFiles.take(in("v".repeat(500)), dir, -1, GameFiles.missing(dir), PLENTY, (d, t) -> top[0] = Math.max(top[0], d * 1000 / t));
        check(top[0] <= 1000 && GameFiles.missing(dir).size() == 1 && text(dir, "disc/track2.bin").startsWith("v"), "the second, told by its content");
        GameFiles.take(in("t".repeat(3000)), dir, 0, GameFiles.missing(dir), PLENTY, (d, t) -> {});
        check(GameFiles.missing(dir).isEmpty() && text(dir, "disc/track1.bin").startsWith("t"), "complete");
    }

    static void fromOneKindToTheOther(File dir) throws IOException {
        App full = app();
        sync(full, dir);
        check(GameFiles.missing(dir).isEmpty(), "the disc is in the app");
        sync(small(full), dir);
        check(GameFiles.missing(dir).isEmpty(), "the disc of the big app stays");
        App other = small(new App().put("disc/track1.bin", "u".repeat(3000)));
        sync(other, dir);
        check(GameFiles.missing(dir).size() == 1, "not for another disc");
        sync(full, dir);
        check(GameFiles.missing(dir).isEmpty() && text(dir, "disc/track1.bin").startsWith("t"), "and back");
    }

    interface Test {
        void run(File dir) throws IOException;
    }

    public static void main(String[] args) throws IOException {
        Test[] all = {GameFilesTest::firstStartCopiesAll, GameFilesTest::tooLittleSpace, GameFilesTest::brokenCopyIsRepeated, GameFilesTest::leftoversMakeRoom,
                GameFilesTest::updateKeepsThePlayersFiles, GameFilesTest::updateKeepsAddedTracks, GameFilesTest::whichDisc, GameFilesTest::damagedFile,
                GameFilesTest::ownDisc, GameFilesTest::filesOfUnknownLength, GameFilesTest::fromOneKindToTheOther};
        for (int i = 0; i < all.length; i++) {
            Path dir = Path.of(args[0], "case" + i);
            Files.createDirectories(dir);
            all[i].run(dir.toFile());
        }
        System.out.println("game files ok");
    }
}
