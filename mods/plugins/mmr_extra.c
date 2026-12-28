/* Micro Maniacs (PAL, SLES-01921): circuits beside the 41 of the game.
 *
 * Packages: mods/preloaded/packages/mmr.extra (hidden, the core plugin) and
 * one package for each circuit, built by tools/mmtrack/pack.py. Such a package
 * requires the core and enables mmr.extra.01 ... mmr.extra.32 with
 *   gt    the circuit file as raw Mode-2 sectors (2336 bytes each)
 *   tt    its time trial ghost in the same form (optional)
 *   info  struct Info below: template, sizes, name, outline and picture
 *
 * The track selection gets a second page. L1/R1 changes it, in time trial and
 * versus. Every dot of the grid stands for one own circuit there, in the order
 * of the plugin numbers. Confirming one selects the number of its template, so
 * the rest of the game sees one of its own 41 circuits.
 *
 * Nothing of the original is replaced. The hooks answer instead of the game
 * while an own circuit is shown or was chosen: its name, its file, its picture
 * and outline, and its record. The record of the template is never touched.
 *
 * Everything that changes lies in guest memory (struct State), so savestates
 * and netplay carry it; the host only keeps the immutable bytes of the plan.
 * A state of another plan has another mark and is set up anew. */

#include <stddef.h>
#include <stdint.h>
#include <string.h>

#include "cpu_state.h"
#include "mod_plugins.h"

#define CORE        "mmr.extra.core"
#define MAX_EXTRA   32
#define DOTS        32u
#define TRACKS      41u

/* the program */
#define CHOICE      0x80065A10u /* u32: bits 0-5 the circuit, 6-8 the mode */
#define RECORDS     0x80065BB4u /* 41 x {u32 time, u32} */
#define OPEN        0x80065CFCu /* u16[41]: bit 0, the circuit can be chosen */
#define MIRROR      0x80067FB8u /* u32[41]: place of a circuit in the lists of the menu, modes 0-3 */
#define PADS        0x80076548u /* u16[8]: held buttons */
#define LANGUAGE    0x800698D4u /* u8: English, French, German, Spanish, Italian */
#define PAD_L1      0x0400u
#define PAD_R1      0x0800u
#define F_NAME      0x8002FD28u /* (circuit) -> name */
#define F_FIND      0x80046DCCu /* (u32 out[2], path) -> found; out = place, size */
#define F_TEXT      0x80052974u /* (number) -> text in the chosen language */
#define TEXT_TITLE  0x1Bu

/* TRACKSEL.BIN */
#define F_INIT      0x8008BCE8u /* (list of pictures) */
#define F_SHOW      0x8008BD10u /* (circuit) loads its outline and picture */
#define F_POPUP     0x8008F6A8u /* (circuit) loads the picture of a bonus circuit */
#define F_LEAVE     0x8008C538u /* (1 or 3: chosen; else: back) */
#define F_FRAME     0x8008E248u
#define FRAME_WORD  0x27BDFFC0u
#define SHOWN       0x800905E8u /* i16: circuit whose picture is loaded */
#define OUTLINES    0x80090788u /* pointers to the lists */
#define PICTURES    0x8009079Cu
#define GRID        0x800907E0u /* six lists of dots: four columns, two of bonus circuits */
#define FOCUS       0x800907FCu /* the list with the cursor */

enum { M_VERSUS = 1, M_TIME = 3 };

typedef struct Info {
    char     magic[4];  /* "MMX1" */
    uint32_t template_track, gt_size, tt_size, record, points, picture_size;
    char     name[24], file[12];
    /* then points x 8 bytes, then the picture */
} Info;

typedef struct Extra {
    const uint8_t *info;
    uint32_t gt_lba, tt_lba;
} Extra;

typedef struct State {
    uint32_t mark, page, chosen, context, held;
    uint32_t outlines, pictures;    /* the lists of the game */
    uint32_t back;                  /* circuit under the cursor of page 1 */
    uint32_t record[MAX_EXTRA];
    uint16_t open[TRACKS + 1];      /* as OPEN, for page 2 */
    char     name[MAX_EXTRA][24];
    char     title[48];
} State;
#define AT(field) (g_state + (uint32_t)offsetof(State, field))

#define LISTS_SIZE  0x6000u
#define PICTURE_MAX 0x4000u
#define POINTS_MAX  256u

/* immutable while a plan is active */
static Extra g_extra[MAX_EXTRA];
static uint32_t g_state, g_lists;

/* ---- the plan */

static void reset(void)
{
    memset(g_extra, 0, sizeof g_extra);
    g_state = g_lists = 0;
}

static void core_activate(void)
{
    g_state = psx_mod_alloc_guest_memory((uint32_t)sizeof(State), 4);
    g_lists = psx_mod_alloc_guest_memory(LISTS_SIZE, 4);
    if (!g_state || !g_lists) {
        g_state = 0;
        psx_mod_counter_add("mmr_extra.no_memory", 1);
    }
}

static int extent(const char *id, uint32_t size, uint32_t *lba)
{
    const uint8_t *bytes = 0;
    uint64_t have = 0;
    uint32_t sectors = (size + 2047u) / 2048u;
    return size && psx_mod_current_resource_bytes(id, &bytes, &have) && bytes &&
           have == (uint64_t)sectors * 2336u && psx_mod_append_disc_extent(id, 0, sectors, lba);
}

static void add(int slot)
{
    const uint8_t *bytes = 0;
    uint64_t size = 0;
    Extra e = {0, 0, 0};
    Info info;
    if (!psx_mod_current_resource_bytes("info", &bytes, &size) || !bytes || size < sizeof info) goto bad;
    memcpy(&info, bytes, sizeof info);
    if (memcmp(info.magic, "MMX1", 4) || info.template_track >= TRACKS || info.points < 4 ||
        info.points > POINTS_MAX || info.picture_size > PICTURE_MAX || (info.picture_size & 3) ||
        size != sizeof info + 8u * info.points + info.picture_size || info.name[23] || info.file[11])
        goto bad;
    if (!extent("gt", info.gt_size, &e.gt_lba)) goto bad;
    if (info.tt_size && !extent("tt", info.tt_size, &e.tt_lba)) goto bad;
    e.info = bytes;
    g_extra[slot] = e;
    return;
bad:
    psx_mod_counter_add("mmr_extra.refused", 1);
}

static Info info_of(int slot)
{
    Info info;
    memcpy(&info, g_extra[slot].info, sizeof info);
    return info;
}

/* ---- guest memory */

static uint32_t rd(uint32_t at) { return psx_mod_read_word(at); }
static void wr(uint32_t at, uint32_t value) { psx_mod_write_word(at, value); }

static void put(uint32_t at, const void *from, uint32_t size)
{
    const uint8_t *p = from;
    for (uint32_t i = 0; i < size; i++) psx_mod_write_byte(at + i, p[i]);
}

static uint32_t mark(void)
{
    uint32_t h = 2166136261u;
    for (int i = 0; i < MAX_EXTRA; i++) {
        if (!g_extra[i].info) continue;
        h = (h ^ (uint32_t)i) * 16777619u;
        h = (h ^ g_extra[i].gt_lba) * 16777619u;
        for (uint32_t k = 0; k < sizeof(Info); k++) h = (h ^ g_extra[i].info[k]) * 16777619u;
    }
    return h | 1u;
}

/* The state in guest memory, or 0 without own circuits. */
static int ready(void)
{
    static uint32_t known;
    static const uint8_t *known_for[MAX_EXTRA];
    int any = 0, same = 1;
    if (!g_state) return 0;
    for (int i = 0; i < MAX_EXTRA; i++) {
        any |= g_extra[i].info != 0;
        same &= g_extra[i].info == known_for[i];
        known_for[i] = g_extra[i].info;
    }
    if (!any) return 0;
    if (!same || !known) known = mark();
    if (rd(AT(mark)) == known) return 1;
    State s;
    memset(&s, 0, sizeof s);
    s.mark = known;
    for (int i = 0; i < MAX_EXTRA; i++) {
        if (!g_extra[i].info) continue;
        Info info = info_of(i);
        memcpy(s.name[i], info.name, sizeof info.name);
        s.record[i] = info.record;
    }
    put(g_state, &s, sizeof s);
    return 1;
}

static uint32_t mode(void) { return rd(CHOICE) >> 6 & 7u; }
static uint32_t current(void) { return rd(CHOICE) & 0x3Fu; }

/* Page 2 is filled from the top left. The number of a dot runs from the bottom. */
static int slot_of(uint32_t dot)
{
    if (dot >= DOTS) return -1;
    uint32_t wanted = (31u - dot) / 4u * 4u + dot % 4u;
    for (int i = 0; i < MAX_EXTRA; i++)
        if (g_extra[i].info && !wanted--) return i;
    return -1;
}

/* The own circuit that stands for this number at the moment, or -1. */
static int own(uint32_t track)
{
    if (!ready()) return -1;
    if (rd(AT(page))) return slot_of(track);
    uint32_t chosen = rd(AT(chosen));
    if (!chosen || chosen > MAX_EXTRA || !g_extra[chosen - 1].info || rd(AT(context)) != (rd(CHOICE) & 0x1FFu) ||
        info_of((int)chosen - 1).template_track != track)
        return -1;
    return (int)chosen - 1;
}

static int in_menu(void) { return rd(F_FRAME) == FRAME_WORD; }

/* ---- the page */

static void set_current(uint32_t track) { wr(CHOICE, (rd(CHOICE) & ~0x3Fu) | track); }

static uint32_t dots_in(uint32_t list) { return rd(list + 8u) >> 20 & 0x3Fu; }

static int grid(uint32_t lists[6])
{
    for (uint32_t i = 0; i < 6; i++) {
        lists[i] = rd(GRID + 4u * i);
        if (lists[i] < 0x80010000u || lists[i] >= 0x80800000u || dots_in(lists[i]) > 12) return 0;
    }
    return 1;
}

static void turn(uint32_t page, const uint32_t lists[6])
{
    if (page == rd(AT(page))) return;
    uint32_t track = page ? 28u : rd(AT(back));
    if (page) wr(AT(back), current());
    wr(AT(page), page);
    /* the cursor: as 0x8008C780 sets it */
    uint32_t list, row;
    if (track < 32) { list = lists[track & 3u]; row = (31u - track) >> 2; }
    else { list = lists[0]; row = 8; track = 32; }
    wr(FOCUS, list);
    psx_mod_write_byte(list + 0x2Cu, (uint8_t)row);
    /* the drawing opens the dots of this page a moment later; until then the cursor would leave a closed one */
    psx_mod_write_byte(list + 0x5Cu + 0x20u * row, 0xFFu);
    set_current(track);
    psx_mod_write_half(SHOWN, 0xFFFFu);
}

static void frame(struct CPUState *cpu, uint32_t address)
{
    (void)cpu; (void)address;
    uint32_t lists[6], held = 0, before, focus;
    if (!in_menu() || !ready()) return;
    for (uint32_t i = 0; i < 8; i++) held |= psx_mod_read_half(PADS + 2u * i);
    held &= PAD_L1 | PAD_R1;
    before = rd(AT(held));
    wr(AT(held), held);
    if (!(held & ~before) || (mode() != M_TIME && mode() != M_VERSUS) || !grid(lists)) return;
    focus = rd(FOCUS);
    for (uint32_t i = 0; i < 6; i++)
        if (lists[i] == focus) {
            turn(!rd(AT(page)), lists);
            return;
        }
}

static void init(struct CPUState *cpu, uint32_t address)
{
    (void)cpu; (void)address;
    if (!in_menu() || !ready()) return;
    wr(AT(page), 0);
    wr(AT(chosen), 0);
    wr(AT(outlines), 0);
    wr(AT(pictures), 0);
}

static void leave(struct CPUState *cpu, uint32_t address)
{
    (void)address;
    if (!in_menu() || !ready() || !rd(AT(page))) return;
    uint32_t how = cpu->gpr[4];
    int slot = slot_of(current());
    wr(AT(page), 0);
    if ((how != 1 && how != 3) || slot < 0) return;
    set_current(info_of(slot).template_track);
    wr(AT(chosen), (uint32_t)slot + 1u);
    wr(AT(context), rd(CHOICE) & 0x1FFu);
}

/* ---- the answers */

static void name(struct CPUState *cpu, uint32_t address)
{
    (void)address;
    int slot = own(cpu->gpr[4]);
    if (slot < 0) return;
    cpu->gpr[2] = AT(name) + 24u * (uint32_t)slot;
    (void)psx_mod_finish_function(cpu);
}

static void find(struct CPUState *cpu, uint32_t address)
{
    (void)address;
    char path[64];
    int slot = own(current());
    if (slot < 0 || rd(AT(page))) return;
    uint32_t n = 0;
    for (; n < sizeof path - 1; n++)
        if (!(path[n] = (char)psx_mod_read_byte(cpu->gpr[5] + n))) break;
    path[n] = 0;
    Info info = info_of(slot);
    const char *file = strrchr(path, '\\');
    size_t length = strlen(info.file);
    file = file ? file + 1 : path;
    if (strncmp(file, info.file, length) || file[length] != '.') return;
    int gt = !strncmp(file + length, ".GT", 3), tt = !strncmp(file + length, ".TT", 3);
    if (!gt && !(tt && info.tt_size)) return;
    wr(cpu->gpr[4], gt ? g_extra[slot].gt_lba : g_extra[slot].tt_lba);
    wr(cpu->gpr[4] + 4u, gt ? info.gt_size : info.tt_size);
    cpu->gpr[2] = 1;
    psx_mod_counter_add(gt ? "mmr_extra.gt" : "mmr_extra.tt", 1);
    (void)psx_mod_finish_function(cpu);
}

static void lists_back(void)
{
    if (rd(AT(outlines))) wr(OUTLINES, rd(AT(outlines)));
    if (rd(AT(pictures))) wr(PICTURES, rd(AT(pictures)));
    wr(AT(outlines), 0);
    wr(AT(pictures), 0);
}

/* The game walks both lists up to the place of the circuit. Ours are empty up to there. */
static void show(struct CPUState *cpu, uint32_t address)
{
    (void)address;
    if (!in_menu() || !ready()) return;
    uint32_t track = cpu->gpr[4];
    int slot = own(track);
    lists_back();
    if (slot < 0 || track >= TRACKS) return;
    Info info = info_of(slot);
    uint32_t place = mode() < 4 ? rd(MIRROR + 4u * track) : track, at = g_lists;
    if (place >= TRACKS) return;
    const uint8_t *points = g_extra[slot].info + sizeof info;
    wr(AT(outlines), rd(OUTLINES));
    wr(AT(pictures), rd(PICTURES));
    wr(OUTLINES, at);
    for (uint32_t i = 0; i <= place; i++, at += 16) {
        put(at, "SPL", 4);
        wr(at + 4, 0);
        wr(at + 8, i == place ? info.points : 0);
        wr(at + 12, 16);
    }
    put(at, points, 8u * info.points);
    at += 8u * info.points;
    wr(PICTURES, at);
    for (uint32_t i = 0; i < place; i++, at += 4) wr(at, 0);
    wr(at, info.picture_size);
    put(at + 4, points + 8u * info.points, info.picture_size);
}

static void popup(struct CPUState *cpu, uint32_t address)
{
    (void)cpu; (void)address;
    if (in_menu() && ready()) lists_back();
}

/* The heading of the grid names the page, and below it the button for the other one. The game draws _ as a space but
 * breaks no line there; with a space before the newline its line breaking (0x80053780) never ends. */
static void text(struct CPUState *cpu, uint32_t address)
{
    static const char *const title[5][2] = {
        {"TRACK_SELECT\nL1/R1: MY TRACKS", "MY_TRACKS\nL1/R1: ORIGINALS"},
        {"CHOIX_PISTE\nL1/R1: MES PISTES", "MES_PISTES\nL1/R1: ORIGINALES"},
        {"STRECKENWAHL\nL1/R1: EIGENE", "EIGENE_STRECKEN\nL1/R1: ORIGINALE"},
        {"SELEC._PISTA\nL1/R1: MIS PISTAS", "MIS_PISTAS\nL1/R1: ORIGINALES"},
        {"SCELTA_PISTA\nL1/R1: MIE PISTE", "MIE_PISTE\nL1/R1: ORIGINALI"}};
    (void)address;
    if (cpu->gpr[4] != TEXT_TITLE || !in_menu() || (mode() != M_TIME && mode() != M_VERSUS) || !ready()) return;
    uint32_t language = psx_mod_read_byte(LANGUAGE);
    const char *s = title[language > 4 ? 0 : language][rd(AT(page)) != 0];
    put(AT(title), s, (uint32_t)strlen(s) + 1u);
    cpu->gpr[2] = AT(title);
    (void)psx_mod_finish_function(cpu);
}

static uint32_t record(const struct CPUState *cpu, uint32_t pc, uint32_t instruction, uint32_t at)
{
    (void)cpu; (void)pc; (void)instruction;
    if (at < RECORDS || at >= RECORDS + 8u * TRACKS || (at - RECORDS) % 8u) return at;
    int slot = own((at - RECORDS) / 8u);
    return slot < 0 ? at : AT(record) + 4u * (uint32_t)slot;
}

/* The dots of page 2: the drawing of the grid opens and closes them by these bits. It also sets those of the bonus
 * circuits, which stay closed there. */
static uint32_t open_dot(const struct CPUState *cpu, uint32_t pc, uint32_t instruction, uint32_t at)
{
    (void)cpu; (void)pc; (void)instruction;
    if (at < OPEN || at >= OPEN + 2u * TRACKS || (at & 1u) || !in_menu() || !ready() || !rd(AT(page))) return at;
    uint32_t mine = AT(open) + (at - OPEN);
    psx_mod_write_half(mine, slot_of((at - OPEN) / 2u) >= 0);
    return mine;
}
static const uint32_t k_open[][2] = {
    {0x800875B8u, 0x944302F0u}, {0x8008764Cu, 0x944202F0u}, {0x80087948u, 0x946202F0u},
    {0x80087960u, 0x946202F0u}, {0x8008796Cu, 0xA46202F0u},
};

/* every place of the game that reads or writes the time of a record: {address, instruction} */
static const uint32_t k_record[][2] = {
    {0x8002EC5Cu, 0x8C4201A8u}, {0x8002ECF4u, 0xAC4301A8u}, {0x8002F740u, 0x8C4201A8u},
    {0x800438D0u, 0x8CA201A8u}, {0x800438F8u, 0xACA301A8u},
    {0x80086C08u, 0x8E0401A8u}, {0x8008C6ACu, 0x8C4201A8u}, {0x8008C6CCu, 0x8C4201A8u},
    {0x8008C70Cu, 0x8C4201A8u}, {0x8008C72Cu, 0x8C4201A8u},
    {0x8009E92Cu, 0x8C4401A8u}, {0x8009F708u, 0x8C4201A8u}, {0x8009F760u, 0x8C4201A8u},
    {0x800A1894u, 0x8C4201A8u},
};

#define SLOTS(X) \
    X(01) X(02) X(03) X(04) X(05) X(06) X(07) X(08) X(09) X(10) X(11) X(12) X(13) X(14) X(15) X(16) \
    X(17) X(18) X(19) X(20) X(21) X(22) X(23) X(24) X(25) X(26) X(27) X(28) X(29) X(30) X(31) X(32)
#define SLOT_FN(n) static void add_##n(void) { add(1##n - 101); }
SLOTS(SLOT_FN)
#define SLOT_REG(n) psx_mod_register_activation_plugin("mmr.extra." #n, add_##n);

PSX_MOD_CONSTRUCTOR(mmr_extra_register)
{
    psx_mod_register_session_reset_plugin(CORE, reset);
    psx_mod_register_activation_plugin(CORE, core_activate);
    SLOTS(SLOT_REG)
    psx_mod_register_function_entry_plugin(CORE, F_NAME, name);
    psx_mod_register_function_entry_plugin(CORE, F_FIND, find);
    psx_mod_register_function_entry_plugin(CORE, F_TEXT, text);
    psx_mod_register_function_entry_plugin(CORE, F_INIT, init);
    psx_mod_register_function_entry_plugin(CORE, F_SHOW, show);
    psx_mod_register_function_entry_plugin(CORE, F_POPUP, popup);
    psx_mod_register_function_entry_plugin(CORE, F_LEAVE, leave);
    psx_mod_register_function_entry_plugin(CORE, F_FRAME, frame);
    for (unsigned i = 0; i < sizeof k_record / sizeof *k_record; i++)
        psx_mod_register_memory_address_plugin(CORE, k_record[i][0], k_record[i][1], record);
    for (unsigned i = 0; i < sizeof k_open / sizeof *k_open; i++)
        psx_mod_register_memory_address_plugin(CORE, k_open[i][0], k_open[i][1], open_dot);
}
