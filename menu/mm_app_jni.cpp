/* Tracks.java of the Android app, answered by mm_app_tracks.cpp. */
#include <jni.h>

#include <chrono>
#include <filesystem>
#include <thread>

#include "mm_app_tracks.h"
#include "mm_figure.h"
#include "psx_menu_host.h"
#include "savestate.h"

namespace {

const unsigned char kBold[] = {
#include "fonts/bold_italic.inc"
};
const unsigned char kPlain[] = {
#include "fonts/text.inc"
};

std::string text(JNIEnv *env, jstring s) {
    const char *p = s ? env->GetStringUTFChars(s, nullptr) : nullptr;
    std::string out = p ? p : "";
    if (p) env->ReleaseStringUTFChars(s, p);
    return out;
}

/* nothing may leave through Java's frames */
template <class F> int guarded(F f, int failed) {
    try { return f(); } catch (...) { return failed; }
}

}

#define TRACKS(type, name) extern "C" JNIEXPORT type JNICALL Java_io_github_taktloss_micromaniacs_Tracks_##name

/* UTF-8 lines "id, name, 0 or 1, 0 or 1, package" with tabs: Java's own strings of C have another way to write some letters */
TRACKS(jbyteArray, list)(JNIEnv *env, jclass, jstring mods) {
    std::string out;
    guarded([&] {
        for (const mm::AppTrack &t : mm::AppTracks(text(env, mods)).list())
            out += t.id + "\t" + t.name + "\t" + (t.on ? "1" : "0") + "\t" + (t.own ? "1" : "0") + "\t" + t.package + "\n";
        return 0;
    }, 0);
    jbyteArray a = env->NewByteArray((jsize)out.size());
    if (a) env->SetByteArrayRegion(a, 0, (jsize)out.size(), reinterpret_cast<const jbyte *>(out.data()));
    return a;
}

TRACKS(jint, add)(JNIEnv *env, jclass, jstring mods, jstring file, jstring disc) {
    return guarded([&] { return (int)mm::AppTracks(text(env, mods)).add(text(env, file), text(env, disc)); }, (int)mm::Added::Failed);
}

TRACKS(jboolean, set)(JNIEnv *env, jclass, jstring mods, jstring id, jboolean on) {
    return (jboolean)guarded([&] { return (int)mm::AppTracks(text(env, mods)).set(text(env, id), on); }, 0);
}

TRACKS(jboolean, remove)(JNIEnv *env, jclass, jstring mods, jstring id) {
    return (jboolean)guarded([&] { return (int)mm::AppTracks(text(env, mods)).remove(text(env, id)); }, 0);
}

TRACKS(jboolean, merge)(JNIEnv *env, jclass, jstring mods) {
    return (jboolean)guarded([&] { return (int)mm::AppTracks(text(env, mods)).merge(); }, 0);
}

TRACKS(jbyteArray, font)(JNIEnv *env, jclass, jboolean bold) {
    const jsize n = (jsize)(bold ? sizeof kBold : sizeof kPlain);
    jbyteArray a = env->NewByteArray(n);
    if (a) env->SetByteArrayRegion(a, 0, n, reinterpret_cast<const jbyte *>(bold ? kBold : kPlain));
    return a;
}

TRACKS(jintArray, figure)(JNIEnv *env, jclass, jstring disc, jint index) {
    std::vector<jint> out;
    guarded([&] {
        mm::Picture small;
        if (!mm::load_figure(text(env, disc), index, small)) return 0;
        mm::Picture p;      /* the disc lies in the folder "disc" of the app's files */
        if (!mm::sharp_figure(std::filesystem::path(text(env, disc)).parent_path().parent_path().string(), small.name, p)) p = mm::enlarged(small, 5);
        out = {p.w, p.h};
        for (size_t i = 0; i + 3 < p.rgba.size(); i += 4)
            out.push_back((jint)((uint32_t)p.rgba[i + 3] << 24 | p.rgba[i] << 16 | p.rgba[i + 1] << 8 | p.rgba[i + 2]));
        return 0;
    }, 0);
    if (out.size() < 3) return nullptr;
    jintArray a = env->NewIntArray((jsize)out.size());
    if (a) env->SetIntArrayRegion(a, 0, (jsize)out.size(), out.data());
    return a;
}

TRACKS(jstring, figureName)(JNIEnv *env, jclass, jint index) { return env->NewStringUTF(mm::figure_name(index)); }

TRACKS(jboolean, kept)(JNIEnv *env, jclass, jstring dir) {
    savestate_set_auto_receipt((text(env, dir) + "/autosave.txt").c_str());
    return (jboolean)(savestate_auto_ready() != 0);
}

/* on Java's thread, while the game goes on in its own */
TRACKS(void, saveNow)(JNIEnv *, jclass) {
    psx_auto_save_request();
    for (int i = 0; i < 50 && psx_auto_save_busy(); i++) std::this_thread::sleep_for(std::chrono::milliseconds(10));
}
