/* The tracks of the Android app (mm_app_tracks.cpp) with real packages in a folder of their own. */
#include "../mm_app_tracks.h"
#include "mod_packages.h"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>

using namespace mm;
namespace fs = std::filesystem;

static int failed;
#define CHECK(c) do { if (!(c)) { std::printf("%s:%d: %s\n", __FILE__, __LINE__, #c); failed = 1; } } while (0)

static const std::string kDisc(64, 'a'), kOther(64, 'b');
static fs::path desk;

static void write(const fs::path &at, const std::string &what) {
    fs::create_directories(at.parent_path());
    std::ofstream(at, std::ios::binary) << what;
}
static std::string read(const fs::path &at) {
    std::ifstream in(at, std::ios::binary);
    std::ostringstream s;
    s << in.rdbuf();
    return s.str();
}
static std::string manifest(const std::string &id, const std::string &name, const std::string &place, const std::string &group = "Circuits",
                            const std::string &disc = kDisc, const std::string &feature = "extra-circuit", const std::string &version = "1.0.0") {
    return "format_version = 11\nid = \"" + id + "\"\nversion = \"" + version + "\"\nname = \"" + name + "\"\nauthor = \"a\"\ndescription = \"d\"\n"
           "license = \"l\"\nresolver = \"declarative\"\n[[target]]\ngame_id = \"SLES-01921\"\ndisc_sha256 = \"" + disc + "\"\n"
           "[[feature]]\nid = \"" + feature + "\"\nname = \"" + name + "\"\ndescription = \"d\"\ngroup = \"" + group + "\"\ndefault_enabled = false\n"
           "[[plugin]]\nfeature = \"" + feature + "\"\nid = \"" + (feature[0] == 'e' ? "mmr.extra." : "mmr.track.") + place + "\"\n";
}
static fs::path package(const std::string &file, const std::string &text, const std::string &body = "x", const std::string &picture = "") {
    const fs::path from = desk / "make";
    fs::remove_all(from);
    write(from / "manifest.toml", text);
    write(from / "assets/body.bin", body);
    if (!picture.empty()) write(from / "hd" / (picture + ".png"), "picture of " + body);
    const std::string to = (desk / file).string();
    const std::string run = "cd '" + from.string() + "' && rm -f '" + to + "' && python3 -m zipfile -c '" + to + "' manifest.toml assets/" + (picture.empty() ? "" : " hd/");
    CHECK(std::system(run.c_str()) == 0);
    return to;
}
static std::string now(const AppTracks &t) {
    std::string out;
    for (const AppTrack &x : t.list()) out += x.name + (x.on ? "+" : "-") + (x.own ? "own " : "app ");
    return out;
}
#define SAME(a, b) do { const std::string is = (a); if (is != (b)) { std::printf("%s:%d: %s\n", __FILE__, __LINE__, is.c_str()); failed = 1; } } while (0)

int main() {
    /* in the app the game's own code does this */
    for (int i = 1; i <= 32; i++) PSXRecompV4::mod_register_activation_plugin("mmr.extra." + std::string(i < 10 ? "0" : "") + std::to_string(i), [] {});
    for (const char *id : {"mmr.track.diy", "mmr.track.foo"}) PSXRecompV4::mod_register_activation_plugin(id, [] {});
    desk = fs::temp_directory_path() / "mm_app_tracks_test";
    if (const char *at = std::getenv("MM_TEST_DIR")) desk = fs::path(at) / "mm_app_tracks_test";
    fs::remove_all(desk);
    const fs::path mods = desk / "mods";
    /* what the app brings: one track, switched on, and another setting */
    write(mods / "installed/t.app/1.0.0/manifest.toml", manifest("t.app", "App", "11"));
    const std::string choice = "format_version = 2\n[[package]]\nid = \"t.app\"\nversion = \"1.0.0\"\n[[package]]\nid = \"p.hd\"\n"
        "[[feature]]\npackage_id = \"t.app\"\nid = \"extra-circuit\"\nenabled = true\n"
        "[[feature]]\npackage_id = \"p.hd\"\nid = \"hd\"\nenabled = true\n[feature.values]\nenlarge = \"4x\"\n";
    write(mods / "state.toml", choice);
    AppTracks t(mods);
    SAME(now(t), "App+app ");

    CHECK(t.add(package("one.psxmod", manifest("t.one", "Oval äöü", "03")), kDisc) == Added::Ok);
    SAME(now(t), "App+app Oval äöü+own ");
    CHECK(read(mods / "state.toml").find("enlarge = \"4x\"") != std::string::npos);

    /* refused, and nothing has changed */
    const std::string before = read(mods / "state.toml") + read(mods / "own.txt");
    write(desk / "text.psxmod", "no package");
    CHECK(t.add(desk / "text.psxmod", kDisc) == Added::Broken);
    CHECK(t.add(desk / "missing.psxmod", kDisc) == Added::Broken);
    CHECK(t.add(package("cheat.psxmod", manifest("t.cheat", "Cheat", "04", "General", kDisc, "cheat")), kDisc) == Added::NoTrack);
    CHECK(t.add(package("ram.psxmod", manifest("t.ram", "RAM", "04", "Circuits", kDisc, "ram-8mb")), kDisc) == Added::NoTrack);
    CHECK(t.add(package("disc.psxmod", manifest("t.disc", "Disc", "04", "Circuits", kOther)), kDisc) == Added::OtherDisc);
    CHECK(read(mods / "state.toml") + read(mods / "own.txt") == before && !fs::exists(mods / ".new"));
    CHECK(!fs::exists(mods / "installed/t.cheat") && !fs::exists(mods / "installed/t.disc"));

    /* the same track built once more, under the same number */
    CHECK(t.add(package("one.psxmod", manifest("t.one", "Oval 2", "03"), "newer"), kDisc) == Added::Ok);
    CHECK(read(mods / "installed/t.one/1.0.0/assets/body.bin") == "newer");
    SAME(now(t), "App+app Oval 2+own ");

    /* two for one place: the new one moves to a free one, and keeps that when it is built again */
    for (int i = 0; i < 2; i++) CHECK(t.add(package("two.psxmod", manifest("t.two", "Zwei", "03")), "") == Added::Ok);
    SAME(now(t), "App+app Oval 2+own Zwei+own ");
    CHECK(read(mods / "installed/t.two/1.0.0/manifest.toml").find("\"mmr.extra.01\"") != std::string::npos);
    CHECK(read(mods / "installed/t.one/1.0.0/manifest.toml").find("\"mmr.extra.03\"") != std::string::npos);

    /* two in place of the same original: the one switched on last */
    CHECK(t.add(package("r1.psxmod", manifest("t.r1", "R1", "diy", "Circuits", kDisc, "circuit-diy")), kDisc) == Added::Ok);
    CHECK(t.add(package("r2.psxmod", manifest("t.r2", "R2", "diy", "Circuits", kDisc, "circuit-diy")), kDisc) == Added::Ok);
    SAME(now(t), "App+app Oval 2+own R1-own R2+own Zwei+own ");
    CHECK(t.set("t.r1", true));
    SAME(now(t), "App+app Oval 2+own R1+own R2-own Zwei+own ");
    CHECK(t.remove("t.r1") && t.remove("t.r2"));

    /* the pictures in full size lie where the game looks for them, each name once, as long as a track needs them */
    const fs::path hd = mods / "texture-packs/SLES-01921/replacements";
    write(hd / "mine/texupload-b.png", "the player's");
    CHECK(t.add(package("h1.psxmod", manifest("t.h1", "H1", "05"), "one", "texupload-a"), kDisc) == Added::Ok);
    CHECK(t.add(package("h2.psxmod", manifest("t.h2", "H2", "06"), "two", "texupload-a"), kDisc) == Added::Ok);
    CHECK(t.add(package("h3.psxmod", manifest("t.h3", "H3", "07"), "three", "texupload-b"), kDisc) == Added::Ok);
    CHECK(read(hd / "strecken/texupload-a.png") == "picture of one" && !fs::exists(hd / "strecken/texupload-b.png"));
    CHECK(t.set("t.h1", false) && read(hd / "strecken/texupload-a.png") == "picture of two");
    CHECK(t.remove("t.h2") && !fs::exists(hd / "strecken/texupload-a.png"));
    CHECK(t.set("t.h1", true) && fs::remove(hd / "strecken/texupload-a.png") && t.merge() && fs::exists(hd / "strecken/texupload-a.png"));
    CHECK(t.remove("t.h1") && t.remove("t.h3") && read(hd / "mine/texupload-b.png") == "the player's");
    CHECK(t.set("t.app", false) && !t.set("t.none", true));

    /* those of the app come back with it: only switched off */
    CHECK(!t.remove("t.app") && t.remove("t.two") && !fs::exists(mods / "installed/t.two"));
    SAME(now(t), "App-app Oval 2+own ");
    CHECK(!t.remove("../saves"));

    /* a new app with its own choice */
    CHECK(t.merge());
    fs::create_directories(mods / "state.old");
    fs::copy_file(mods / "state.toml", mods / "state.old/state.toml");
    write(mods / "state.toml", choice);
    CHECK(t.merge() && !fs::exists(mods / "state.old"));
    SAME(now(t), "App+app Oval 2+own ");
    CHECK(read(mods / "state.toml").find("enlarge = \"4x\"") != std::string::npos);
    write(mods / "state.old/state.toml", "broken [");
    CHECK(t.merge() && !fs::exists(mods / "state.old"));
    SAME(now(t), "App+app Oval 2+own ");

    /* the player's newer build of a track the app brings: taken away again, the app's comes back and the game must start */
    const auto starts = [&] {
        PSXRecompV4::ModPackageManager m(mods);
        return m.scan() && m.load_state() && m.resolve("SLES-01921", "", kDisc).errors.empty();
    };
    CHECK(t.add(package("x.psxmod", manifest("t.x", "X", "09", "Circuits", kDisc, "extra-circuit", "1.1.0")), kDisc) == Added::Ok);
    CHECK(t.remove("t.x"));
    write(mods / "installed/t.x/1.0.0/manifest.toml", manifest("t.x", "X", "09"));
    CHECK(starts());
    CHECK(t.set("t.x", true));
    std::string wrong = read(mods / "state.toml");       /* the choice of a version that is gone, as an app ended halfway leaves it */
    const std::string its = "id = \"t.x\"\n";
    if (const size_t at = wrong.find(its); at < wrong.size()) wrong.insert(at + its.size(), "version = \"1.1.0\"\n");
    write(mods / "state.toml", wrong);
    CHECK(!starts());
    CHECK(t.merge());
    CHECK(starts());
    SAME(now(t), "App+app Oval 2+own X+app ");

    /* ended while one was being replaced: before the new one was there, and after */
    fs::create_directories(mods / ".replaced");
    fs::rename(mods / "installed/t.one", mods / ".replaced/t.one");
    CHECK(t.merge() && !fs::exists(mods / ".replaced") && read(mods / "installed/t.one/1.0.0/assets/body.bin") == "newer");
    fs::create_directories(mods / ".replaced");
    fs::copy(mods / "installed/t.one", mods / ".replaced/t.one", fs::copy_options::recursive);
    write(mods / "installed/t.one/1.0.0/assets/body.bin", "newest");
    CHECK(t.merge() && !fs::exists(mods / ".replaced") && read(mods / "installed/t.one/1.0.0/assets/body.bin") == "newest");

    /* what the game would refuse at its start is refused here, and the one it would replace stays */
    const std::string intact = read(mods / "state.toml") + read(mods / "own.txt");
    CHECK(t.add(package("one.psxmod", manifest("t.one", "Oval 3", "03") + "[[dependency]]\nid = \"t.nowhere\"\nversion = \"*\"\n", "needy"), kDisc) == Added::Broken);
    CHECK(t.add(package("esc.psxmod", manifest("t.one", "Oval 3", "03", "Circuits", kDisc, "extra-circuit", "1.0.0-a/../../../../../fled")), kDisc) == Added::Broken);
    CHECK(!fs::exists(desk / "fled") && !fs::exists(mods / "fled"));
    std::string aimless = manifest("t.one", "Oval 3", "03");
    aimless.erase(aimless.find("[[target]]"), aimless.find("[[feature]]") - aimless.find("[[target]]"));
    CHECK(t.add(package("aim.psxmod", aimless), kDisc) != Added::Ok);
    CHECK(read(mods / "state.toml") + read(mods / "own.txt") == intact && read(mods / "installed/t.one/1.0.0/assets/body.bin") == "newest");

    /* rebuilt with another feature: what was on in the old one does not switch the new one on */
    CHECK(t.add(package("c.psxmod", manifest("t.c", "C", "diy", "Circuits", kDisc, "circuit-diy")), kDisc) == Added::Ok);
    CHECK(t.add(package("c.psxmod", manifest("t.c", "C", "foo", "Circuits", kDisc, "circuit-foo")), kDisc) == Added::Ok);
    CHECK(t.set("t.c", false));
    fs::create_directories(mods / "state.old");
    fs::copy_file(mods / "state.toml", mods / "state.old/state.toml");
    write(mods / "state.toml", choice);
    CHECK(t.merge());
    SAME(now(t), "App+app C-own Oval 2+own X-app ");

    /* a new app brings a track for the place the player's has: the player's moves */
    write(mods / "installed/t.new/1.0.0/manifest.toml", manifest("t.new", "Neu", "03"));
    CHECK(t.merge() && t.set("t.new", true));
    SAME(now(t), "App+app C-own Neu+app Oval 2+own X-app ");

    /* several in one package: each by itself, on places of their own, taken away together */
    const auto several = [](const char *a, const char *b) {
        std::string text = manifest("t.many", "Alle", a, "Circuits", kDisc, "extra-circuit-t.a");
        const std::string more = manifest("t.many", "Zweite", b, "Circuits", kDisc, "extra-circuit-t.b");
        text.replace(text.rfind("name = \"Alle\""), 13, "name = \"Erste\"");
        return text + more.substr(more.find("[[feature]]"));
    };
    const std::string rest = now(t);
    CHECK(t.add(package("many.psxmod", several("11", "01"), "many", "texupload-m"), kDisc) == Added::Ok);
    SAME(now(t), "App+app C-own Erste+own Neu+app Oval 2+own X-app Zweite+own ");
    const std::string placed = read(mods / "installed/t.many/1.0.0/manifest.toml");
    CHECK(placed.find("\"mmr.extra.02\"") < placed.find("\"mmr.extra.01\"") && placed.find("\"mmr.extra.11\"") == std::string::npos);
    CHECK(t.list()[2].id == "t.many/extra-circuit-t.a" && t.list()[2].package == "Alle" && t.list()[0].package.empty());
    CHECK(!t.set("t.many", false) && t.set("t.many/extra-circuit-t.a", false) && fs::exists(hd / "strecken/texupload-m.png"));
    SAME(now(t), "App+app C-own Erste-own Neu+app Oval 2+own X-app Zweite+own ");
    fs::create_directories(mods / "state.old");
    fs::copy_file(mods / "state.toml", mods / "state.old/state.toml");
    write(mods / "state.toml", choice);
    CHECK(t.merge());
    SAME(now(t), "App+app C-own Erste-own Neu-app Oval 2+own X-app Zweite+own ");
    CHECK(t.set("t.new", true));
    /* built again with its places the other way round: it keeps those it had */
    CHECK(t.add(package("many.psxmod", several("01", "02"), "many", "texupload-m"), kDisc) == Added::Ok);
    CHECK(read(mods / "installed/t.many/1.0.0/manifest.toml") == placed && starts());
    CHECK(t.set("t.many/extra-circuit-t.a", false) && t.set("t.many/extra-circuit-t.b", false) && !fs::exists(hd / "strecken/texupload-m.png"));
    CHECK(t.remove("t.many/extra-circuit-t.b") && !fs::exists(mods / "installed/t.many"));
    SAME(now(t), rest);

    fs::remove_all(desk);
    if (!failed) std::puts("app tracks ok");
    return failed;
}
