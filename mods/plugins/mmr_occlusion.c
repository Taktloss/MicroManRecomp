/* Micro Maniacs (PAL, SLES-01921) ambient occlusion as a trusted static plugin.
 *
 * Package: mods/preloaded/packages/mmr.occlusion. The shadows are a post effect
 * (occlusion.pfx beside the manifest) that reads the depth of the picture. The
 * plugin only switches the depth buffer and the effect on and off. It never
 * touches the game's memory, so it is host_only: free for every player in
 * netplay.
 *
 * There is one place for a post effect of the player's own; a preset chosen in
 * Post Processing goes first. */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <SDL3/SDL.h>

#include "gpu.h"
#include "gpu_gl_renderer.h"
#include "host_overlay.h"
#include "mod_plugins.h"

#define ID     "mmr.occlusion"
#define PRESET "mods/bundled/mmr.occlusion/1.0.0/occlusion.pfx"
#define TRIES  3

static float g_power;      /* how dark it gets at most, 0: off */
static int g_ours, g_tries, g_depth_before, g_across, g_down;

static float power_of(const char *value)
{
    if (!strcmp(value, "off")) return 0.0f;
    if (!strcmp(value, "light")) return 0.25f;
    if (!strcmp(value, "strong")) return 0.65f;
    return 0.45f;
}

/* The camera of this game flies close past plants. The renderer asks the C
 * library, and SDL's own function does not reach that one on Windows. */
static void near_things_too(void)
{
    if (getenv("PSX_PGXP_DEPTH_NEAR")) return;
#ifdef _WIN32
    _putenv_s("PSX_PGXP_DEPTH_NEAR", "0");
#else
    setenv("PSX_PGXP_DEPTH_NEAR", "0", 0);
#endif
}

static int preset_of_the_player(void)
{
    char value[16] = "";
    return psx_mod_option_value("psx.enhancement.post-processing", "post-processing", "shader", value, sizeof value) &&
           !strcmp(value, "on");
}

/* How many points the picture is drawn with, across in 4:3 and down. The game
 * and the player can change it at any time. */
static void grid(void)
{
    GlScaleInfo info;
    GpuDisplayInfo shown;
    int scale = gl_renderer_scale_info(&info) && info.effective > 0 ? info.effective : 4;
    int across, down;
    gpu_get_display_info(&shown);
    if (!shown.width || !shown.height) return;
    across = scale * (int)shown.width;
    down = scale * (int)shown.height;
    if (across == g_across && down == g_down) return;
    g_across = across;
    g_down = down;
    psx_host_set_post_uniform("u_grid", (float)across, (float)down, (float)scale, 0.0f);
}

static void off(void)
{
    if (!g_ours) return;
    g_ours = 0;
    gl_renderer_set_pgxp_depth(g_depth_before);
    if (!preset_of_the_player()) gl_renderer_set_post_shader("");
}

/* Looked at every VBlank: a live change of another picture setting puts the
 * post effects back to what the settings say. */
static void vblank(void)
{
    char path[1024];
    const char *base;
    if (g_power <= 0.0f || preset_of_the_player()) { off(); return; }
    grid();
    if (g_ours && gl_renderer_post_shader_loaded()) { g_tries = 0; return; }
    if (g_tries >= TRIES || !(base = SDL_GetBasePath())) return;
    g_tries++;
    if (!g_ours) {
        near_things_too();
        g_depth_before = gl_renderer_get_pgxp_depth();
        gl_renderer_set_pgxp_depth(1);
        g_ours = 1;
    }
    snprintf(path, sizeof path, "%s%s", base, PRESET);
    psx_host_set_post_uniform("u_power", g_power, 0.0f, 0.0f, 0.0f);
    gl_renderer_set_post_shader(path);
}

static void activate(void)
{
    char value[16] = "normal";
    psx_mod_current_option_value("strength", value, sizeof value);
    g_power = power_of(value);
    g_tries = 0;
}

static int changed(const char *option, const char *value)
{
    if (strcmp(option, "strength")) return 0;
    g_power = power_of(value);
    g_tries = 0;
    if (g_power > 0.0f) psx_host_set_post_uniform("u_power", g_power, 0.0f, 0.0f, 0.0f);
    else off();
    return 1;
}

static void reset(void)
{
    g_power = 0.0f;
    off();
}

PSX_MOD_CONSTRUCTOR(mmr_occlusion_register)
{
    psx_mod_register_activation_plugin(ID, activate);
    psx_mod_register_session_reset_plugin(ID, reset);
    psx_mod_register_vblank_plugin(ID, vblank);
    psx_mod_register_option_changed_plugin(ID, changed);
}
