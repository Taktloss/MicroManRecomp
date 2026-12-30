/* tools/android_app.py as a child of the menu. A thread of its own reads what it says, so the work goes on while an
 * old page or the preparation of the game holds the menu. Closing its input is the word to stop: the tool then ends
 * its compilers itself, also when the menu crashes. */
#include "mm_android.h"

#include <atomic>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <mutex>
#include <thread>

#include <SDL3/SDL.h>

#include "mm_text.h"

namespace fs = std::filesystem;

namespace mm {

struct AndroidJob::Child {
    SDL_Process *process = nullptr;
    SDL_IOStream *input = nullptr;
    std::thread reader;
    std::atomic<bool> ended{false};
    std::mutex lock;
    std::vector<std::string> lines;
    std::string last;          /* the last thing said that is no event: the reason, if it breaks */
    Uint64 kill_at = 0;

    void read() {
        SDL_IOStream *out = SDL_GetProcessOutput(process);
        std::string rest;
        char part[4096];
        while (out) {
            const size_t n = SDL_ReadIO(out, part, sizeof part);
            if (!n) {
                if (SDL_GetIOStatus(out) != SDL_IO_STATUS_NOT_READY) break;
                SDL_Delay(10);
                continue;
            }
            rest.append(part, n);
            const std::lock_guard<std::mutex> hold(lock);
            for (size_t end; (end = rest.find('\n')) != rest.npos; rest.erase(0, end + 1)) lines.push_back(rest.substr(0, end));
        }
        SDL_WaitProcess(process, true, nullptr);
        ended = true;
    }
    void stop() {
        if (input) SDL_CloseIO(input);
        input = nullptr;
        if (!kill_at) kill_at = SDL_GetTicks() + 10000;
    }
    ~Child() {
        if (!ended) stop();
        while (!ended) {
            if (SDL_GetTicks() > kill_at) SDL_KillProcess(process, true);
            SDL_Delay(10);
        }
        reader.join();
        SDL_DestroyProcess(process);
    }
};

AndroidJob::AndroidJob(std::string root, std::string program) : root_(std::move(root)), program_(std::move(program)) {}
AndroidJob::~AndroidJob() = default;

bool AndroidJob::possible(const std::string &root) {
#ifdef __linux__
    std::error_code ec;
    if (root.empty() || !fs::exists(fs::u8path(root) / "tools/android_app.py", ec)) return false;
    for (const auto &e : fs::directory_iterator(fs::u8path(root) / "generated", ec)) {
        const std::string name = e.path().filename().u8string(), end = "_dispatch.c";
        if (name.size() > end.size() && !name.compare(name.size() - end.size(), end.size(), end)) return true;
    }
#endif
    (void)root;
    return false;
}

bool AndroidJob::vr_possible(const std::string &root) {
    std::error_code ec;
    return fs::exists(fs::u8path(root) / "vr/vr_input.c", ec) && fs::exists(fs::u8path(root) / "psxrecomp/runtime/src/stereo_depth.c", ec);
}

void AndroidJob::look_at_app(AndroidView &v, const std::string &program) {
    SDL_PathInfo info;
    v.app_size = 0;
    if (!SDL_GetPathInfo((fs::u8path(program) / "android" / (v.vr ? "MicroManiacsVR.apk" : "MicroManiacs.apk")).u8string().c_str(), &info)) return;
    const std::time_t when = (std::time_t)(info.modify_time / 1000000000);
    char text[32] = "";
    if (const std::tm *t = std::localtime(&when)) std::strftime(text, sizeof text, "%d.%m. %H:%M", t);
    v.app_time = text;
    v.app_size = (long long)info.size;
}

void AndroidJob::start(AndroidView &v, Task task, const std::string &disc) {
    std::vector<std::string> args = {"python3", "tools/android_app.py"};
    const auto add = [&](std::initializer_list<std::string> more) { args.insert(args.end(), more); };
    switch (task) {
    case Task::Check: add({"check"}); break;
    case Task::License: add({"license"}); break;
    case Task::Accept: add({"accept-license", "--sha1", v.license_sha1}); break;
    case Task::Fetch: add({"fetch"}); break;
    case Task::Build: add({"build", "--disc", disc, "--from", program_, "--with-disc", v.with_disc || v.vr ? "yes" : "no"}); break;
    case Task::Devices: add({"devices"}); break;
    case Task::Push: case Task::Install:
        add({task == Task::Push ? "push" : "install", "--from", program_, "--serial", v.target});
        break;
    default: return;
    }
    if (v.vr && (task == Task::Check || task == Task::Fetch || task == Task::Build || task == Task::Push || task == Task::Install)) add({"--vr", "yes"});
    add({"--stop-on-stdin-eof"});
    std::vector<const char *> argv;
    for (const auto &a : args) argv.push_back(a.c_str());
    argv.push_back(nullptr);

    SDL_Environment *env = SDL_CreateEnvironment(true);
    SDL_SetEnvironmentVariable(env, "PYTHONUNBUFFERED", "1", true);
    SDL_SetEnvironmentVariable(env, "PYTHONUTF8", "1", true);
    const SDL_PropertiesID p = SDL_CreateProperties();
    SDL_SetPointerProperty(p, SDL_PROP_PROCESS_CREATE_ARGS_POINTER, (void *)argv.data());
    SDL_SetPointerProperty(p, SDL_PROP_PROCESS_CREATE_ENVIRONMENT_POINTER, env);
    SDL_SetStringProperty(p, SDL_PROP_PROCESS_CREATE_WORKING_DIRECTORY_STRING, root_.c_str());
    SDL_SetNumberProperty(p, SDL_PROP_PROCESS_CREATE_STDIN_NUMBER, SDL_PROCESS_STDIO_APP);
    SDL_SetNumberProperty(p, SDL_PROP_PROCESS_CREATE_STDOUT_NUMBER, SDL_PROCESS_STDIO_APP);
    SDL_SetBooleanProperty(p, SDL_PROP_PROCESS_CREATE_STDERR_TO_STDOUT_BOOLEAN, true);
    v.task = task;
    v.stop = false;
    if (SDL_Process *run = SDL_CreateProcessWithProperties(p)) {
        child_ = std::make_unique<Child>();
        child_->process = run;
        child_->input = SDL_GetProcessInput(run);
        child_->reader = std::thread(&Child::read, child_.get());
    } else {
        v.detail = SDL_GetError();
        android_event(v, "{\"event\": \"result\", \"code\": 1}");
    }
    SDL_DestroyProperties(p);
    SDL_DestroyEnvironment(env);
}

void AndroidJob::tick(AndroidView &v, const std::string &disc, bool page_open) {
    if (child_) {
        const bool ended = child_->ended;           /* before the lines are taken: then none is missed */
        std::vector<std::string> lines;
        {
            const std::lock_guard<std::mutex> hold(child_->lock);
            lines.swap(child_->lines);
        }
        for (const std::string &line : lines) {
            if (!line.empty() && line[0] != '{') child_->last = line;
            else android_event(v, line);
        }
        if (v.stop) child_->stop();
        if (child_->kill_at && !ended && SDL_GetTicks() > child_->kill_at) SDL_KillProcess(child_->process, true);
        if (!ended) return;
        if (v.task != Task::None) {                 /* it broke without a word of its own */
            if (v.error.empty()) v.detail = child_->last;
            android_event(v, "{\"event\": \"result\", \"code\": 1}");
        }
        child_.reset();
    }
    const Uint64 now = SDL_GetTicks();
    if (v.wanted != Task::None) {
        const Task t = v.wanted;
        v.wanted = Task::None;
        start(v, t, disc);
        next_look_ = now + 3000;
    } else if (page_open && !v.checked) {
        look_at_app(v, program_);           /* the first time, or now about the other version */
        start(v, Task::Check, disc);
    } else if (page_open && v.app_size && v.missing.empty() && now >= next_look_) {
        start(v, Task::Devices, disc);
        next_look_ = now + 3000;
    }
}

}
