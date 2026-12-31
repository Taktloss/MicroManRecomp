/* Micro Maniacs (PAL, SLES-01921) widescreen as a trusted static plugin.
 *
 * Package: mods/preloaded/packages/mmr.widescreen. Activation only selects the
 * host display aspect; the framework's native-wide path renders the wider
 * view. No guest code is patched (no cull sites), so the game computes the
 * same as at 4:3. The plugin carries no netplay class on purpose: in Vs the
 * visible area is part of the match (NOTES.md, netplay principle), so the
 * host's plan, aspect included, applies to every peer.
 *
 * The displays of a race (lap, times, ability, faces) move to the edges of the
 * wider picture. 0x80099A00 draws them all through one function per mode and
 * nothing else in between, so everything put into the packet store from there
 * to the call behind the switch is a display. The packets themselves keep the
 * game's coordinates; only the renderer shifts them. Messages in the middle of
 * the picture and menus are drawn elsewhere and stay where they are.
 *
 * Behind the results of a race the game lays the picture before over the new
 * one, half transparent, in tiles that cover 4:3 only and have the resolution
 * and colours of the console: the middle looks veiled and the sides do not.
 * The tiles are taken out there. With the secret option "Motion blur" the
 * player asked for them; then the renderer continues them to the edges. */

#include <string.h>

#include "cpu_state.h"
#include "mmr_hud.h"
#include "mod_plugins.h"

#define ID    "mmr.widescreen"
#define STORE 0x80068AFCu /* where the next packet goes */
#define WIDTH 0x80079258u /* i16: width of the picture */
#define BEHIND 0x80023690u /* called once, right after the displays */
#define VIEW   0x80079250u /* the view being built; its list of packets begins at LIST */
#define LIST   0xA4u
#define SECRET 0x80065DA0u /* u16: secret options found; + 4: switched on */
#define BLUR   8u
#define DRAW   0x8004E104u /* (list) hands the finished picture over */

/* GAME.BIN: the displays of each mode, and how the function begins. Other
 * overlays have other code there. */
static const uint32_t k_show[][2] = {
    {0x800B8060u, 0x27BDFFC0u}, {0x800B82C8u, 0x27BDFFA8u}, /* Vs, each for himself and in teams */
    {0x80086570u, 0x3C028008u}, {0x800B72B8u, 0x27BDFFC8u}, {0x80085EC8u, 0x27BDFFD0u},
};
#define SHOWS (sizeof k_show / sizeof *k_show)

static uint32_t g_from, g_to; /* the store when the displays began and when they ended, 0: not yet */

static void widescreen_activate(void)
{
    char value[16] = "16:9";
    psx_mod_current_option_value("aspect", value, sizeof value);
    psx_mod_set_fixed_display_aspect(16, 9);
    if (strcmp(value, "fit") == 0)
        psx_mod_set_adaptive_display_aspect(0, 0);
}

static void show(struct CPUState *cpu, uint32_t address)
{
    (void)cpu;
    g_from = g_to = 0;
    if (psx_mod_widescreen_view_x_margin() <= 0) return;
    for (unsigned i = 0; i < SHOWS; i++)
        if (k_show[i][0] == address && psx_mod_read_word(address) == k_show[i][1])
            g_from = psx_mod_read_word(STORE);
}

static void behind(struct CPUState *cpu, uint32_t address)
{
    (void)cpu; (void)address;
    if (g_from) g_to = psx_mod_read_word(STORE);
}

/* GAME.BIN 0x80099614 puts the tiles into the list of the view, one after the
 * other. Each: tag, page of 15 bits, nothing, then the sprite. They are taken
 * out by the plan alone, never by the size of the window, so that the memory
 * is the same for every player in netplay. */
static void trail(void)
{
    const int wanted = psx_mod_read_half(SECRET) & psx_mod_read_half(SECRET + 4) & BLUR;
    uint32_t at = psx_mod_read_word(VIEW);
    if (at < 0x80010000u || at >= 0x801FFF00u) return;
    at = psx_mod_read_word(at + LIST);
    for (unsigned n = 0; n < 2048; n++) { /* the displays lie before them in the same list */
        at = (at & 0x00FFFFFFu) | 0x80000000u;
        if (at < 0x80010000u || at >= 0x801FFFE0u || (at & 3u)) return;
        const uint32_t tag = psx_mod_read_word(at);
        if (!(tag >> 24)) return; /* the next list */
        if (tag >> 24 == 6 && (psx_mod_read_word(at + 4) & 0xFFFFFF80u) == 0xE1000300u &&
            psx_mod_read_word(at + 12) >> 24 == 0x66) {
            if (wanted) psx_mod_tag_feedback_rect(at + 8);
            else for (unsigned i = 12; i < 28; i += 4) psx_mod_write_word(at + i, 0); /* nothing to draw */
        }
        at = tag;
    }
}

/* The renderer forgets a shift after two VBlanks, and a slow picture takes
 * longer than that to build. So it is only told now. */
static void draw(struct CPUState *cpu, uint32_t address)
{
    (void)cpu; (void)address;
    if (g_to)
        hud_edges(psx_mod_read_word, psx_mod_anchor_hud_primitive, g_from, g_to,
                  (int16_t)psx_mod_read_half(WIDTH));
    g_from = g_to = 0;
    trail();
}

PSX_MOD_CONSTRUCTOR(mmr_widescreen_register)
{
    psx_mod_register_activation_plugin(ID, widescreen_activate);
    for (unsigned i = 0; i < SHOWS; i++)
        psx_mod_register_function_entry_plugin(ID, k_show[i][0], show);
    psx_mod_register_function_entry_plugin(ID, BEHIND, behind);
    psx_mod_register_function_entry_plugin(ID, DRAW, draw);
}
