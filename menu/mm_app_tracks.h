/* The tracks of the Android app: what its start page (android/java) shows and does. Packages are read, checked and
 * switched by the same code as on the computer (psxrecomp, ModPackageManager). */
#ifndef MM_APP_TRACKS_H
#define MM_APP_TRACKS_H

#include <filesystem>
#include <string>
#include <vector>

namespace mm {

struct AppTrack {
    std::string id, name;    /* id: of the package, with "/" and the feature where it has several tracks */
    std::string package;     /* the name of that package, "" where the track is alone in it */
    bool on = false;
    bool own = false;        /* added by the player here: can be taken away again */
};

/* the numbers are known to Tracks.java */
enum class Added { Ok = 0, Broken = 1, NoTrack = 2, OtherDisc = 3, Failed = 4, Full = 5 };

class AppTracks {
public:
    /* mods: the game's folder of that name */
    explicit AppTracks(std::filesystem::path mods) : mods_(std::move(mods)) {}

    std::vector<AppTrack> list() const;
    /* Puts the package in its place and switches it on; one of the same id is replaced. disc: SHA-256 of the disc here,
     * "" when not known. A track whose place on the second page is taken gets a free one. Nothing is changed unless the answer is Ok. */
    Added add(const std::filesystem::path &file, const std::string &disc);
    bool set(const std::string &id, bool on);
    bool remove(const std::string &id);      /* the whole package, with its other tracks */
    /* After a new app has brought its own choice (GameFiles.java keeps the old one in state.old): the tracks the
     * player added keep theirs. */
    bool merge();      /* at every start; also puts right what an app ended halfway has left, and looks after the pictures */

private:
    std::vector<std::string> own() const;
    void pictures() const;
    void recover() const;
    bool write_own(const std::vector<std::string> &ids) const;
    std::filesystem::path mods_;
};

}

#endif
