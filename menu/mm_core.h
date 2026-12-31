/* What the menu shows and where its one cursor stands. No SDL, no ImGui, no game: a Source says what the rows are
 * and does what they ask for. Coordinates are those of a picture of 1280 x 720; the drawing scales it. */
#ifndef MM_CORE_H
#define MM_CORE_H

#include <string>
#include <vector>

namespace mm {

enum class Key { Up, Down, Left, Right, Accept, Back, TabPrev, TabNext };
enum class Device { Keyboard, Gamepad, Mouse };
enum class Kind { Action, Switch, Choice, Progress, Info, Text };   /* from Progress on only to read; Text: over two lines */
enum class Zone { Tabs, Rows };

struct Row {
    std::string id, label, value, help;
    Kind kind = Kind::Action;
    bool on = false;         /* Switch */
    float progress = 0;      /* Progress, 0 to 1; below 0: no number known */
    bool enabled = true;
    bool restart = false;    /* takes effect with the next start */
    int load = -1;           /* what it asks of the graphics card: 0 nothing to 3 a lot; -1: nothing to say about it */
    std::string confirm;     /* asked before it is done: a second press does it */
};

struct Tab { std::string id, label; };

struct Screen {
    std::string id, title;
    bool start = false;      /* the first page: logo and few large entries */
    std::vector<Tab> tabs;   /* without the way back, which the menu adds */
    std::vector<Row> rows;
    std::string main;        /* the row this page is about: with the mouse it is a button at the bottom, too */
    std::string empty;       /* said when there are no rows */
    std::string status;      /* the line at the bottom */
    struct { bool shown = false, on = false; int enlarge = 0; } hd;      /* the picture of what HD textures change */
};

class Menu;

class Source {
public:
    virtual ~Source() = default;
    virtual Screen screen(const std::string &id, const std::string &tab) = 0;
    virtual void change(Menu &, const std::string &screen, const std::string &row, int dir) = 0;
    virtual void accept(Menu &, const std::string &screen, const std::string &row) = 0;
    virtual void leave(Menu &) = 0;   /* back on the first page */
    virtual std::string back_label() = 0;
};

struct Rect {
    float x, y, w, h;
    bool has(float px, float py) const { return px >= x && px < x + w && py >= y && py < y + h; }
};
struct Hit { Zone zone; int index; Rect r; };
/* At the bottom, drawn where the letters end: the way back, or the row Screen::main names. */
struct Button { bool back; Rect r; };

struct Cursor { Zone zone = Zone::Rows; int index = -1; };

class Menu {
public:
    Menu(Source &source, const std::string &first);

    void key(Key k, Device d);
    void mouse_move(float x, float y);
    void click(float x, float y);
    void wheel(int dir);

    void open(const std::string &screen, const std::string &tab = "");
    void back();
    void reset();              /* to the first page */
    void refresh();            /* ask the source again; the cursor stays on its row */
    /* The window is to be closed: true when that needs no question, or the question was there already. Else it is asked
     * now, on this row of the first page. */
    bool may_close(const std::string &row);
    void stand(const std::string &row);   /* put the cursor there, if it is among the rows */

    const Screen &screen() const { return now_; }
    const Cursor &cursor() const { return at_.cursor; }
    int open_tab() const { return tab_index(); }  /* counted with the way back at 0 */
    const std::string &tab() const { return at_.tab; }
    int first_row() const { return at_.scroll; }
    int visible_rows() const;
    size_t depth() const { return stack_.size() + 1; }
    Device device() const { return device_; }
    bool asking() const { return !asked_.empty(); }
    std::string help() const;
    std::vector<Hit> hits() const;
    void place_buttons(const std::vector<Button> &b) const { buttons_ = b; }   /* told by the one that draws */
    const Button *button_at(float x, float y) const;
    bool over(const Rect &r) const { return device_ == Device::Mouse && r.has(mx_, my_); }
    const Row *main_row() const;           /* only when it can be done */

private:
    struct Place {
        std::string screen, tab, row;
        Cursor cursor;
        int scroll = 0;
    };
    int tab_index() const;
    int tab_count() const { return now_.tabs.empty() ? 0 : (int)now_.tabs.size() + 1; }
    bool can_stand(int row) const;
    int near_row(int from, int dir) const;
    void set_row(int row);
    void set_tab(int index);
    void step(int dir);
    void act();
    void turn(int dir);
    void show();
    void keep_scroll();

    Source &source_;
    Screen now_;
    Place at_;
    std::vector<Place> stack_;
    std::string asked_;
    mutable std::vector<Button> buttons_;
    Device device_ = Device::Keyboard;
    float mx_ = -1, my_ = -1;
};

}
#endif
