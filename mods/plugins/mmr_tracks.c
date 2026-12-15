/* Micro Maniacs (PAL, SLES-01921) circuits larger than the original file.
 *
 * Package: built by `python3 -m tools.mmtrack pack` (tools/mmtrack/pack.py)
 * when a changed circuit no longer fits the original .GT. The package ships
 * the circuit as a hidden, verified resource `gt` and enables the plugin
 * mmr.track.<name> of its feature. On activation the plugin hands those
 * verified bytes to psx_mod_replace_disc_file: the framework places them in
 * an extent behind the disc end and patches the ISO directory record, so the
 * game's own CdSearchFile finds the new position and size (NOTES.md,
 * "Strecken-Editor Teil 3a"). Up to the original size pack keeps using a
 * plain [[overlay]]; this plugin is not involved then.
 *
 * How far a circuit may grow is checked by pack against the per-circuit limit
 * measured in the game (tools/mmtrack/limits.py); the plugin trusts the
 * verified resource and does not re-check it.
 *
 * Deterministic: the replacement depends only on the committed plan's
 * verified bytes, never on host state. The plugins have no netplay class, so
 * the host's plan decides for every peer (content negotiation) and a peer
 * with a different package is refused before the match.
 *
 * One plugin id per circuit: two packages replacing the same circuit fail
 * when the plan is resolved instead of silently layering. */

#include <stdint.h>

#include "mod_plugins.h"

static void replace_track(const char* path)
{
    const uint8_t* bytes = 0;
    uint64_t size = 0;
    uint32_t lba = 0;
    if (!psx_mod_current_resource_bytes("gt", &bytes, &size) || !bytes ||
        size == 0 || size > 0xFFFFFFFFu ||
        !psx_mod_replace_disc_file(path, bytes, (uint32_t)size, &lba))
        psx_mod_counter_add("mmr_tracks.replace_failed", 1);
}

/* The 41 circuit files of MANIACS/TRACK (read from the disc directory). */
#define MMR_TRACKS(X) \
    X(BARBEQUE, barbeque) X(BATH, bath) X(BATHROOM, bathroom)             \
    X(BONUS1, bonus1) X(BONUS2, bonus2) X(BONUS3, bonus3) X(BONUS4, bonus4) \
    X(CONSOLE, console) X(CROQUET, croquet) X(DARKROOM, darkroom)         \
    X(DIY, diy) X(DOMESTIC, domestic) X(FIGEIGHT, figeight)               \
    X(FLUME, flume) X(FLYONBEE, flyonbee) X(FROZENPO, frozenpo)           \
    X(GREENHOU, greenhou) X(HANDHURD, handhurd) X(JAP, jap)               \
    X(JETSKI, jetski) X(KIDPARTY, kidparty) X(LASER, laser)               \
    X(NURSERY, nursery) X(OPERATIN, operatin) X(RAMPSTEP, rampstep)       \
    X(RATMAZE1, ratmaze1) X(RATMAZE2, ratmaze2) X(RESTAURA, restaura)     \
    X(ROLLERCO, rollerco) X(RUNONCAR, runoncar) X(SCAFFOLD, scaffold)     \
    X(SCALECTR, scalectr) X(SK8BOARD, sk8board) X(SLICDICE, slicdice)     \
    X(STUDENT, student) X(TOYSWEEP, toysweep) X(TRAIN1, train1)           \
    X(TRAIN2, train2) X(TURBOTUR, turbotur) X(WARGAME, wargame)           \
    X(WEBWARS, webwars)

#define MMR_TRACK_FN(NAME, id) \
    static void activate_##id(void) { replace_track("MANIACS/TRACK/" #NAME ".GT"); }
MMR_TRACKS(MMR_TRACK_FN)

#define MMR_TRACK_REG(NAME, id) \
    psx_mod_register_activation_plugin("mmr.track." #id, activate_##id);

PSX_MOD_CONSTRUCTOR(mmr_tracks_register)
{
    MMR_TRACKS(MMR_TRACK_REG)
}
