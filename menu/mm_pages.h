/* The pages of the menu, the same before the start and inside the game. What the computer and the game can do is
 * behind Host; the mods come through recomp-ui's own interface to them. */
#ifndef MM_PAGES_H
#define MM_PAGES_H

#include <map>
#include <memory>

#include "mm_android.h"
#include "mm_core.h"
#include "recomp_launcher.h"

namespace mm {

enum class Set { Fullscreen, Vsync, Smooth, HdShown, Volume, AudioDevice, Player1, Player2, Player3, Player4, Card1, Card2, Depth3d, ScreenSize, ScreenDistance, Count };
struct Choice { std::vector<std::string> names; int now = 0; };
Choice volume_choice(int percent);      /* in steps of 5 */

/* The very first start, before there is a game: the builder's tools, the disc, the building. */
struct SetupView {
    enum class Step { Tools, Disc } step = Step::Tools;
    bool newer = false;            /* the tools are there, but there are newer ones */
    bool working = false;
    float progress = -1;           /* below 0: no number known */
    bool disc_fits = false;
    bool build = true;             /* false: the game is there already, only its disc is missing */
    bool again = false;            /* there was a game here, of another version */
    std::string detail, error;     /* in the words of the builder */
    std::string folder;            /* where all this is, when another place can be chosen */
};

class Host {
public:
    virtual ~Host() = default;
    virtual bool in_game() const { return false; }
    virtual bool netplay() const { return false; }
    virtual bool vr() const { return false; }                   /* in a headset: no start menu before the game, so its pages are all inside */
    virtual bool has_main_menu() const { return true; }          /* the phone app starts straight into the game */
    virtual const RecompLauncherCModProvider *mods() const { return nullptr; }

    virtual bool has(Set) const { return false; }
    virtual Choice get(Set) const { return {}; }
    virtual void set(Set, int) {}
    virtual bool later(Set) const { return false; }              /* takes effect with the next start */

    /* option null: the switch itself, "true" or "false" */
    virtual bool mod_set(const std::string &package, const std::string &feature, const char *option, const std::string &value) = 0;
    virtual bool mod_live(const std::string &, const std::string &) const { return false; }
    virtual bool mod_online(const std::string &, const std::string &) const { return false; }   /* the player's own even in a network game */
    virtual std::string mod_error() const { return ""; }
    virtual bool add_package(const std::string &) { return false; }

    virtual bool original() const { return false; }              /* the look of the console instead of the improvements */
    virtual void set_original(bool) {}

    virtual void language_changed() {}
    virtual std::string disc() const { return ""; }              /* its path; empty: none */
    virtual bool has_kept() const { return false; }              /* where the player left off is saved, and can go on */
    virtual void choose_disc(const std::string &) {}
    virtual bool has_editor() const { return false; }
    virtual void open_editor() {}
    virtual const SetupView *setup() { return nullptr; }         /* null: all is set up */
    virtual void setup_next() {}                                 /* does the step that is shown */
    virtual void setup_skip() {}                                 /* goes on with the tools that are there */
    virtual void setup_tools(const std::string &) {}             /* takes them from this file */
    virtual AndroidView *android() { return nullptr; }           /* null: no app can be built here */

    enum class Go { Play, Continue, Netplay, OldKeys, OldSettings, OldMenu, OldSetup, Folder, Resume, Restart, MainMenu, Quit };
    virtual void go(Go) = 0;
};

class Pages : public Source {
public:
    explicit Pages(Host &host) : host_(host) {}
    Screen screen(const std::string &id, const std::string &tab) override;
    void change(Menu &, const std::string &screen, const std::string &row, int dir) override;
    void accept(Menu &, const std::string &screen, const std::string &row) override;
    void leave(Menu &) override;
    std::string back_label() override;
    void first_look();      /* before the first start ever: the improvements, unless something is set already */

    void tick(Menu &);      /* once a picture: what the work on the app wants of the menu */
    void say(const std::string &message) { message_ = message; }

private:
    struct Feature { RecompLauncherCModFeature f; std::vector<RecompLauncherCModOption> options; };
    void read_mods();
    const Feature *find(const std::string &feature) const;
    std::string value(const Feature &, const RecompLauncherCModOption &) const;
    bool enabled(const Feature &) const;
    void set_mod(const Feature &, const char *option, const std::string &value);
    std::vector<std::string> choices(const Feature &, const RecompLauncherCModOption &, std::vector<std::string> *names) const;

    bool hd_live(const Feature &) const;
    Row feature_row(const Feature &) const;
    Row option_row(const Feature &, const RecompLauncherCModOption &) const;
    void add_feature(Screen &, const char *feature, std::vector<const char *> options = {});
    void add_set(Screen &, Set, const std::string &label, const std::string &help);
    bool best() const;      /* everything as we recommend it */
    void set_best();
    void picture(Screen &), sound(Screen &), controls(Screen &), game(Screen &), headset(Screen &);
    void cheats(Screen &), others(Screen &), tracks(Screen &);
    void setup(const SetupView &, Screen &);
    void files(Screen &, const std::string &folder);
    void turn_mod(const std::string &row, int dir);

    Host &host_;
    std::vector<std::unique_ptr<Feature>> features_;
    std::map<std::string, std::string> posted_;   /* in the game a change is done a moment later */
    std::string message_, folder_;
    enum class For { Mod, Disc, Tools } for_ = For::Mod;
};

}
#endif
