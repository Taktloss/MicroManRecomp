#include "mm_look.h"

#include <cstring>

#include "cpu_state.h"
#include "gpu.h"
#include "gpu_hd_textures.h"
#include "mod_plugins.h"
#include "spu_shadow.h"

extern "C" int psx_debug_display_aspect(int num, int den, int adaptive);

namespace mm {
namespace {

/* What the runtime changes at once through the options of its own mods, and what the console did there. */
const struct { const char *package, *feature, *option, *plain; } kLive[7] = {
    {"psx.enhancement.internal-resolution", "internal-resolution", "resolution", "1x"},
    {"psx.enhancement.image-filtering", "image-filtering", "texture_filtering", "nearest"},
    {"psx.enhancement.image-filtering", "image-filtering", "dithering", "native"},
    {"psx.enhancement.image-filtering", "image-filtering", "upscaling", "off"},
    {"psx.enhancement.post-processing", "post-processing", "antialiasing", "off"},
    {"psx.enhancement.post-processing", "post-processing", "bloom", "off"},
    {"mmr.occlusion", "occlusion", "strength", "off"},
};

}

/* The shape of the picture. Only there where the wide one was chosen; in a network game it is the host's for all. */
void Look::wide(bool on) {
    char aspect[16] = "";
    if (!psx_mod_option_value("mmr.widescreen", "widescreen", "aspect", aspect, sizeof aspect)) return;
    psx_debug_display_aspect(on ? 16 : 4, on ? 9 : 3, 0);
    if (on && !std::strcmp(aspect, "fit")) psx_debug_display_aspect(0, 0, 1);
    narrow_ = !on;
}

void Look::leave_improvements() {
    plain_ = true;
    hd_ = gpu_hd_textures_shown();
    edges_ = gte_geometry_correction_enabled();
    textures_ = gpu_texture_correction_enabled();
    gpu_hd_textures_set_shown(0);
    if (edges_) gte_geometry_correction_set(0);
    if (textures_) gpu_texture_correction_set(0);
    sound_ = spu_shadow_enabled();
    if (sound_) spu_shadow_set_enabled(0);
    for (int i = 0; i < 7; i++) {
        const auto &l = kLive[i];
        values_[i][0] = 0;
        if (psx_mod_option_value(l.package, l.feature, l.option, values_[i], sizeof values_[i]))
            psx_mod_set_option_live(l.package, l.feature, l.option, l.plain);
    }
}

void Look::restore() {
    if (narrow_) wide(true);
    if (!plain_) return;
    plain_ = false;
    gpu_hd_textures_set_shown(hd_);
    if (edges_) gte_geometry_correction_set(1);
    if (textures_) gpu_texture_correction_set(1);
    if (sound_) {
        spu_shadow_set_enabled(1);
        spu_shadow_reset();
    }
    for (int i = 0; i < 7; i++)
        if (values_[i][0]) psx_mod_set_option_live(kLive[i].package, kLive[i].feature, kLive[i].option, values_[i]);
}

void Look::tick(bool original, bool online) {
    if (original && !plain_) leave_improvements();
    if (!original && plain_) restore();
    if (original && !narrow_ && !online) wide(false);
    if (narrow_ && online) wide(true);
}

}
