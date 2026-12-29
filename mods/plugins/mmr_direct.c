/* Micro Maniacs (PAL, SLES-01921): without the intro, or straight into a race.
 *
 * Package: mods/preloaded/packages/mmr.direct, both features off by default.
 *   skip-intro  for everybody: the films before the menu are skipped, and with
 *               a language chosen also the screen with the flags.
 *   direct      hidden, for the track editor: only the test folder of
 *               `python3 -m tools.mmtrack edit` enables it. Goes on to a race.
 *
 * The main loop 0x80047490 changes the module (INTRO, FRONTEND, ... GAME) when
 * the variables at 0x80068A58 ask for it; 0x800478A4 fills them in. This
 * plugin (NOTES.md, Direktstart; skip-intro only does the first step)
 *   1. presses Start until INTRO is over: its films run in a loop of their own
 *      that looks at the pad, not at those variables;
 *   2. waits until FRONTEND has set up the race choice at 0x80065A0C, which
 *      nothing else does;
 *   3. asks for PRERACE with the choice that CHARSEL and TRACKSEL leave for a
 *      Challenge race with four rivals;
 *   4. presses Start for "PRESS START" and is over with the race; the menu
 *      after it is the usual one.
 * In netplay it does nothing. */

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "mod_plugins.h"
#include "psx_netplay.h"
#include "savestate.h"

#define LOAD_DATA   0x80068A58u /* u8: the module takes data from the last one */
#define LOAD_BUSY   0x80068A59u /* u8 */
#define LOAD_ASKED  0x80068A5Au /* u8 */
#define MODULE      0x80068A5Cu /* u32 */
#define LOAD_ARG    0x80068A68u /* u32 */
#define LOAD_DONE   0x80068A6Cu /* u32: called when it is loaded */
#define AFTER_TRACK 0x8003B7E0u /* what TRACKSEL passes there */

#define CHOICE_SET  0x80065A4Cu /* best time of player 1: 0x7FFFFFFF once FRONTEND set the choice up */
#define NO_TIME     0x7FFFFFFFu

enum { M_FRONTEND = 1, M_GAME = 2, M_PRERACE = 3 };
/* The screen with the flags: SCREEN is 4 while it is there, LANGUAGE follows
 * the flag that is lit (0 English, French, German, Spanish, 4 Italian). */
#define SCREEN      0x80065A18u
#define FLAGS       4u
#define LANGUAGE    0x800698D4u /* u8 */
#define LANGUAGE_KEPT 0x80065DB0u /* u32: what Confirm stores */

enum { WAIT_INTRO, WAIT_FLAGS, WAIT_FRONTEND, WAIT_PRERACE, CONFIRM, OVER };

/* The choice as the menu leaves it. The track is in the low 6 bits of the
 * first word (0x8002F774); the meaning of the other values is not known one
 * by one. */
#define CHOICE_TRACK 0x80065A10u
#define CHOICE_MODE  0x00682A80u
static const struct { uint32_t at, value; } k_choice[] = {
    {0x80065A14u, 0x0008050Fu}, {0x80065A18u, 0x001FFE02u}, {0x80065A1Cu, 0x000000FFu},
    {0x80065A20u, 0x01030000u}, {0x80065A28u, 0x7FFFFFFFu},
    /* one block of 0x30 bytes for each figure */
    {0x80065A44u, 2u}, {0x80065A58u, 1u}, {0x80065A60u, 7u}, {0x80065A68u, 1u}, {0x80065A84u, 0x00FF0000u},
    {0x80065A90u, 2u}, {0x80065AB4u, 0x00FF0000u}, {0x80065AB8u, 3u}, {0x80065AC0u, 3u}, {0x80065AC8u, 1u},
    {0x80065AE4u, 0x00FF0000u}, {0x80065AE8u, 4u}, {0x80065AF0u, 1u}, {0x80065B14u, 0x00FF0000u},
    {0x80065B18u, 2u}, {0x80065B28u, 1u}, {0x80065B44u, 0x00FF0000u}, {0x80065B74u, 0x00FF0000u},
    {0x80065B88u, 1u}, {0x80065BA4u, 0x00FF0000u}, {0x80065BB0u, 0x8Fu}, {0x80065D3Cu, 1u},
};

#define PAD_START 0x0008u /* active low */
#define PAD_RIGHT 0x0020u
#define PAD_CROSS 0x4000u
#define PRESSED   6u      /* VBlanks */
#define EVERY     20u
#define NO_FLAGS  150u    /* so long without them: a memory card knows the language */

static int g_state = OVER, g_race;
static int g_language = -1;
static uint32_t g_track, g_wait, g_button, g_states;

/* A saved game was loaded meanwhile: its buttons belong to the player. MODULE does not tell, it is
 * M_GAME during the intro, too. */
static int saved_game(void)
{
    PSXSavestateStatus now;
    savestate_get_status(&now);
    return now.generation != g_states && now.last_load && now.last_ok;
}

static int press_button(const PSXModPadFrame *frame, PSXModPadOutput *out)
{
    (void)frame;
    if (g_wait % EVERY < PRESSED && !saved_game()) out->buttons &= ~g_button;
    return 1;
}

static void go(int state)
{
    static const PSXModPadTransform press = {
        sizeof press,
        PSX_MOD_PAD_TYPE_BIT(PSX_MOD_PAD_DIGITAL) | PSX_MOD_PAD_TYPE_BIT(PSX_MOD_PAD_DUALSHOCK) |
            PSX_MOD_PAD_TYPE_BIT(PSX_MOD_PAD_JOGCON) | PSX_MOD_PAD_TYPE_BIT(PSX_MOD_PAD_NEGCON),
        PSX_MOD_PAD_DIGITAL, press_button};
    g_button = state == WAIT_FLAGS ? 0 : PAD_START;
    (void)psx_mod_set_pad_transform(0, state == WAIT_INTRO || state == WAIT_FLAGS || state == CONFIRM ? &press : NULL);
    g_state = state;
    g_wait = 0;
}

static int loaded(uint32_t module)
{
    return psx_mod_read_word(MODULE) == module && !psx_mod_read_byte(LOAD_DATA) &&
           !psx_mod_read_byte(LOAD_BUSY) && !psx_mod_read_byte(LOAD_ASKED);
}

static void ask(uint32_t module, uint32_t done)
{
    psx_mod_write_word(LOAD_DONE, done);
    psx_mod_write_word(LOAD_ARG, 1);
    psx_mod_write_word(MODULE, module);
    psx_mod_write_byte(LOAD_DATA, 1);
    psx_mod_write_byte(LOAD_ASKED, 1); /* last: the main loop looks at it */
}

static void begin(void)
{
    PSXSavestateStatus now;
    savestate_get_status(&now);
    g_states = now.generation;
    go(WAIT_INTRO);
}

static void skip_activate(void)
{
    static const char *const names[] = {"english", "french", "german", "spanish", "italian"};
    char value[16];
    g_language = -1;
    if (psx_mod_current_option_value("language", value, sizeof value))
        for (int i = 0; i < 5; i++)
            if (!strcmp(value, names[i])) g_language = i;
    if (!g_race) begin();
}

static void direct_activate(void)
{
    char value[16];
    g_track = 32;
    if (psx_mod_current_option_value("track", value, sizeof value)) {
        long n = strtol(value, NULL, 10);
        if (n >= 0 && n <= 40) g_track = (uint32_t)n;
    }
    g_race = 1;
    begin();
}

static void step(void)
{
    if (g_state == OVER || !psx_mod_game_started()) return;
    if (saved_game()) {
        go(OVER);
        return;
    }
    if (psx_netplay_active()) { /* psx_mod_netplay_is_active() is for games with a profile */
        go(OVER);
        return;
    }
    g_wait++;
    switch (g_state) {
    case WAIT_INTRO:
        if (psx_mod_read_word(MODULE) == M_FRONTEND) go(g_race ? WAIT_FRONTEND : g_language >= 0 ? WAIT_FLAGS : OVER);
        break;
    case WAIT_FLAGS:
        if (!loaded(M_FRONTEND) || psx_mod_read_word(CHOICE_SET) != NO_TIME) {
            g_wait = PRESSED; /* counts from when the menu is there, and nothing is pressed yet */
        } else if (psx_mod_read_word(SCREEN) == FLAGS) {
            if (g_wait % EVERY == 0) g_button = psx_mod_read_byte(LANGUAGE) == g_language ? PAD_CROSS : PAD_RIGHT;
        } else if (g_button == PAD_CROSS || g_wait > NO_FLAGS) {
            go(OVER);
        }
        break;
    case WAIT_FRONTEND:
        if (!loaded(M_FRONTEND) || psx_mod_read_word(CHOICE_SET) != NO_TIME) break;
        for (uint32_t i = 0; i < sizeof k_choice / sizeof *k_choice; i++)
            psx_mod_write_word(k_choice[i].at, k_choice[i].value);
        psx_mod_write_word(CHOICE_TRACK, CHOICE_MODE | g_track);
        ask(M_PRERACE, AFTER_TRACK);
        go(WAIT_PRERACE);
        break;
    case WAIT_PRERACE:
        if (g_language >= 0) { /* again and again: the change of the module sets it back to English */
            psx_mod_write_word(LANGUAGE_KEPT, (uint32_t)g_language);
            psx_mod_write_byte(LANGUAGE, (uint8_t)g_language);
        }
        if (loaded(M_PRERACE)) go(CONFIRM);
        break;
    case CONFIRM:
        if (loaded(M_GAME)) go(OVER); /* PRERACE asks for it while it still waits for Start */
        break;
    }
}

/* With both features on, the one that goes further does the work. */
static void skip_vblank(void)
{
    if (!g_race) step();
}

static void direct_vblank(void)
{
    if (g_race) step();
}

PSX_MOD_CONSTRUCTOR(mmr_direct_register)
{
    psx_mod_register_activation_plugin("mmr.direct.skip-intro", skip_activate);
    psx_mod_register_vblank_plugin("mmr.direct.skip-intro", skip_vblank);
    psx_mod_register_activation_plugin("mmr.direct.start", direct_activate);
    psx_mod_register_vblank_plugin("mmr.direct.start", direct_vblank);
}
