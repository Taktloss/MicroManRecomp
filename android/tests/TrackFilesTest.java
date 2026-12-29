package io.github.taktloss.micromaniacs;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

public final class TrackFilesTest {
    static File zip(File dir, String name, String... entries) throws IOException {
        File to = new File(dir, name);
        try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(to.toPath()))) {
            for (String e : entries) {
                out.putNextEntry(new ZipEntry(e));
                out.write(("in " + e).getBytes());
            }
        }
        return to;
    }

    public static void main(String[] args) throws IOException {
        File dir = new File(args[0], "tracks"), into = new File(dir, "into");
        into.mkdirs();
        long plenty = 1L << 40;

        File one = zip(dir, "one.psxmod", "manifest.toml", "assets/x.psxmod");
        GameFilesTest.check(TrackFiles.packages(one, into, plenty).equals(List.of(one)), "a package is itself");

        File many = zip(dir, "many.zip", "read me.txt", "a/", "a/One.psxmod", "../../Two.PSXMOD", "__MACOSX/a/._One.psxmod");
        List<File> got = TrackFiles.packages(many, into, plenty);
        GameFilesTest.check(got.size() == 2 && got.get(0).getParentFile().equals(into) && got.get(1).getParentFile().equals(into), "two, both in the folder");
        GameFilesTest.check(new String(Files.readAllBytes(got.get(1).toPath())).equals("in ../../Two.PSXMOD"), "content");
        GameFilesTest.check(TrackFiles.packages(zip(dir, "other.zip", "photo.png"), into, plenty).isEmpty(), "no track in it");

        try {
            File text = new File(dir, "text.psxmod");
            Files.write(text.toPath(), "text".getBytes());
            TrackFiles.packages(text, into, plenty);
            GameFilesTest.check(false, "no zip");
        } catch (GameFiles.NoSpace e) {
            GameFilesTest.check(false, "not a matter of space");
        } catch (IOException expected) { }
        try {
            TrackFiles.copy(new ByteArrayInputStream(new byte[2000]), new File(into, "big"), (50L << 20) + 1000);
            GameFilesTest.check(false, "no room");
        } catch (GameFiles.NoSpace expected) { }
        System.out.println("track files ok");
    }
}
