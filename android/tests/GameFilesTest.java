package io.github.taktloss.micromaniacs;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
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

    static void damagedFile(File dir) throws IOException {
        App a = app();
        sync(a, dir);
        Files.write(new File(dir, "disc/track1.bin").toPath(), "short".getBytes());
        check(sync(a, dir) && text(dir, "disc/track1.bin").length() == 3000, "wrong length is copied again");
        new File(dir, "game.toml").delete();
        check(sync(a, dir) && text(dir, "game.toml").equals("one"), "missing file comes back");
    }

    interface Test {
        void run(File dir) throws IOException;
    }

    public static void main(String[] args) throws IOException {
        Test[] all = {GameFilesTest::firstStartCopiesAll, GameFilesTest::tooLittleSpace, GameFilesTest::brokenCopyIsRepeated,
                GameFilesTest::updateKeepsThePlayersFiles, GameFilesTest::damagedFile};
        for (int i = 0; i < all.length; i++) {
            Path dir = Path.of(args[0], "case" + i);
            Files.createDirectories(dir);
            all[i].run(dir.toFile());
        }
        System.out.println("game files ok");
    }
}
