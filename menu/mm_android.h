/* The page that builds the Android app: what it knows, what it shows, what comes next. The work itself is done by
 * tools/android_app.py, which reports in lines of JSON; AndroidJob runs it. */
#ifndef MM_ANDROID_H
#define MM_ANDROID_H

#include <memory>
#include <string>
#include <vector>

#include "mm_core.h"

namespace mm {

enum class Task { None, Check, License, Accept, Fetch, Build, Devices, Push, Install };

struct AndroidView {
    struct Missing { std::string id, name, hint; long long size = 0; };
    struct Device { std::string serial, name, state, hint; };

    bool checked = false;
    std::vector<Missing> missing, lacking;   /* the second while the tool is still counting */
    std::string license, license_sha1;
    int license_page = 0;
    bool license_seen = false;       /* down to its end */

    bool vr_possible = false;        /* the source of the headset's version is there, too */
    bool vr = false;                 /* the page is about that one */
    bool with_disc = true;           /* else the player chooses it on the device */
    long long app_size = 0;          /* 0: no app yet */
    std::string app_time;
    std::vector<Device> devices, found;
    bool devices_known = false;
    std::string device;              /* the chosen one */
    std::string target;              /* the one that was shown when the button was pressed */

    Task task = Task::None;          /* running */
    Task wanted = Task::None;        /* asked for by the page, started by AndroidJob */
    bool stop = false;
    std::string step;
    long long done = 0, total = 0;

    std::string error, detail;       /* the code, and the tool's own words */
    Task failed = Task::None;
    Task finished = Task::None;      /* went well just now */
    std::string open, stand;         /* a page to open, a row to stand on: once */

    bool working() const { return task != Task::None && task != Task::Check && task != Task::Devices; }
    bool building() const { return task == Task::Build || task == Task::Fetch; }
};

/* One line of the tool. What is not a whole event is passed over. */
void android_event(AndroidView &, const std::string &line);

const AndroidView::Device *android_device(const AndroidView &);
std::string android_status(const AndroidView &);        /* for the line at the bottom of every page */
void android_rows(const AndroidView &, Screen &);
void android_license(const AndroidView &, Screen &);
void android_change(AndroidView &, const std::string &row, int dir);
/* true: leave the page of the licence */
bool android_accept(AndroidView &, const std::string &row);

/* The tool as a child process. It ends with the menu. */
class AndroidJob {
public:
    AndroidJob(std::string root, std::string program);
    ~AndroidJob();
    /* once a picture: reads what the tool said, starts what is wanted */
    void tick(AndroidView &, const std::string &disc, bool page_open);

    static bool possible(const std::string &root);      /* the source and the made code are there */
    static bool vr_possible(const std::string &root);
    static void look_at_app(AndroidView &, const std::string &program);

private:
    struct Child;
    void start(AndroidView &, Task, const std::string &disc);
    std::string root_, program_;
    std::unique_ptr<Child> child_;
    unsigned long long next_look_ = 0;
};

}
#endif
