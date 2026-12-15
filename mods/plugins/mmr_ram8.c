/* Micro Maniacs (PAL, SLES-01921): heap and stack in 8 MB RAM.
 *
 * Package: mods/preloaded/packages/mmr.ram8 (hidden feature heap8). It
 * requires psx.enhancement.8mb-ram, so enabling heap8 also switches the
 * framework to the 8 MB memory map. Circuit packages built by
 * `python3 -m tools.mmtrack pack` require heap8 when their data block grows
 * past the 2 MB limit (tools/mmtrack/limits.py, max_data_growth_8mb).
 *
 * Hook: instruction site 0x80050EEC (game.toml mod_instruction_sites), where
 * both start-code paths meet after $sp was set (0x80050EDC/EE0). With 8 MB
 * active the plugin moves $sp 0x801FFFF0 -> 0x807FFFF0 and the heap end
 * word 0x80050ECC 0x801FFF00 -> 0x807FFF00 (read by the allocator
 * 0x8004AB74 via 0x8004ABEC and by 0x8002B498). Heap and stack grow by
 * exactly 0x600000 bytes. Without 8 MB it does nothing, so the game runs
 * exactly as the original.
 *
 * Deterministic: depends only on the committed plan (8 MB on or off), never
 * on host state; netplay peers get the host's plan (NOTES.md, Teil 3b). */

#include <stdint.h>

#include "cpu_state.h"
#include "mod_plugins.h"
#include "psx_memory.h"

#define SITE      0x80050EECu
#define SITE_WORD 0x3C018005u /* lui $at, 0x8005 */
#define HEAP_END  0x80050ECCu
#define STACK_2MB 0x801FFFF0u
#define GROWTH    0x00600000u

static void ram8_start(struct CPUState* cpu, uint32_t address)
{
    (void)address;
    if (!psx_ram_8mb_active()) return;
    /* The a0 == 2 start path keeps the caller's $sp. Only move the heap end
     * together with the stack: a larger heap with the stack left inside it
     * would let big circuits overwrite the stack. Otherwise stay original. */
    if (cpu->gpr[29] != STACK_2MB) {
        psx_mod_counter_add("mmr_ram8.skipped", 1);
        return;
    }
    cpu->gpr[29] = STACK_2MB + GROWTH;
    psx_mod_write_word(HEAP_END, 0x801FFF00u + GROWTH);
    psx_mod_counter_add("mmr_ram8.applied", 1);
}

PSX_MOD_CONSTRUCTOR(mmr_ram8_register)
{
    (void)psx_mod_register_instruction_plugin("mmr.ram8.heap", SITE, SITE_WORD, ram8_start);
}
