"""How much a circuit's data block may grow (NOTES.md, "Strecken-Editor Teil 3a: Speichergrenze").

The game streams a .GT; of it only ONE entry's data block stays in the heap, at its exact size
(VRAM and sound parts go to VRAM/SPU). The heap ends at 0x801FFF00, the stack grows down into
its free tail. MEASURED_FREE is that free tail in the race, measured per circuit in the worst
case the game allows (Vs over netplay, 8 players, 5 different characters; bonus circuits: the
challenge with 5 racers), 2026-12-15.

Each racer's character costs heap besides the circuit (code 0x80034440..0x800347BC, heap walks
2026-12-15). Once per distinct character (at most 5): its data block from the vehicle file
(flags & 0xF: 0 RUN.GC, 1 RUNSL.GC, 2 RIDE.GC, 3 SKATE.GC), its entry of MANIACS/BIN/SA_BIN.MNG and
16 * (1 + three skeleton counts) in one shared block. Once per racer: 1156 + 140 * n bytes, n =
first skeleton count + 2, +1 for character 8. The counts are the same in all four vehicle files.

The 8-player runs used the racers 4 4 1 5 2 2 6 6; CHARACTER_EXTRA is what the heaviest choice
needs on top (5 distinct characters, the three extra racers on the one with the biggest racer
block). Bonus circuits were measured in the challenge (5 racers, random opponents): heaviest five
minus lightest five. A data block may grow by the free tail minus CHARACTER_EXTRA minus LAYOUT
minus RESERVE
(user decision: 16 KB, for the stack and allocations the measurement did not see), never below 0:
some circuits are short of the reserve already with the original file.
Over the limit the game's malloc hits a `break`: a crash, no clean error."""

from itertools import combinations

RESERVE = 16384
# With 8 MB RAM (mods/plugins/mmr_ram8.c) the heap end and the stack move up by exactly this much.
EXPANDED_BYTES = 0x600000

# data-block sizes per character, from the MUNG headers of MANIACS/DATA/<vehicle>.GC
_GC = {
    0: [58160, 60152, 63552, 61696, 60644, 57792, 59548, 61884, 52604, 64400, 59972, 57700],
    1: [70520, 72944, 73584, 74920, 74516, 73032, 73852, 74856, 66540, 81152, 72188, 72388],
    2: [33068, 32924, 30612, 31012, 31976, 30492, 32608, 31416, 25560, 29996, 32024, 25360],
    3: [50144, 49124, 45912, 46272, 48596, 46524, 49228, 49668, 41172, 50804, 48512, 44692],
}
# data-block sizes of MANIACS/BIN/SA_BIN.MNG, one entry per character
_SA = [18816, 13640, 13248, 17456, 16648, 4224, 10624, 11728, 9440, 13392, 10544, 17376]
# skeleton counts (data block of the .GC entry, struct + 0x18, 3 x u16; same in every vehicle file)
_SKELETON = [(12, 12, 0)] * 7 + [(13, 13, 0), (12, 12, 0), (16, 16, 0), (12, 12, 0), (13, 13, 0)]
_MEASURED_RACERS = (4, 4, 1, 5, 2, 2, 6, 6)
# where the free tail came out below the block-size model (other gap placement), per vehicle file;
# 8-player runs with other characters, 2026-12-15 (RIDE: FLYONBEE -1776 and -1648, JETSKI -60)
LAYOUT = {0: 0, 1: 0, 2: 1776, 3: 0}


def character_load(vehicle, c):
    """Heap bytes a character costs once, whatever the number of racers using it."""
    return _GC[vehicle][c] + _SA[c] + 16 * (1 + sum(_SKELETON[c]))


def racer_block(c):
    return 1156 + 140 * (_SKELETON[c][0] + 2 + (1 if c == 8 else 0))


def character_heap(vehicle, racers):
    return (sum(character_load(vehicle, c) for c in set(racers))
            + sum(racer_block(c) for c in racers))


def _worst(vehicle, racers):
    best = 0
    for chosen in combinations(range(12), 5):
        top = max(chosen, key=racer_block)
        best = max(best, character_heap(vehicle, list(chosen) + [top] * (racers - 5)))
    return best


def _lightest(vehicle):
    return min(character_heap(vehicle, list(chosen)) for chosen in combinations(range(12), 5))


MEASURED_FREE = {
    "BATH": 119716,
    "JETSKI": 278144,
    "DARKROOM": 151596,
    "GREENHOU": 43340,
    "FIGEIGHT": 63420,
    "FLYONBEE": 150636,
    "HANDHURD": 130076,
    "CROQUET": 40212,
    "SLICDICE": 80872,
    "TOYSWEEP": 76120,
    "KIDPARTY": 54540,
    "DIY": 132640,
    "CONSOLE": 48452,
    "SK8BOARD": 124160,
    "RUNONCAR": 59572,
    "DOMESTIC": 62172,
    "OPERATIN": 51012,
    "FROZENPO": 49984,
    "RAMPSTEP": 196276,
    "BATHROOM": 73580,
    "STUDENT": 82724,
    "LASER": 101512,
    "TRAIN1": 53236,
    "FLUME": 78348,
    "ROLLERCO": 120920,
    "WEBWARS": 79236,
    "WARGAME": 146488,
    "RESTAURA": 47892,
    "NURSERY": 62760,
    "SCALECTR": 37656,
    "SCAFFOLD": 203984,
    "BARBEQUE": 52860,
    "RATMAZE1": 325552,
    "JAP": 60472,
    "TURBOTUR": 210132,
    "TRAIN2": 87912,
    "RATMAZE2": 232712,
    "BONUS1": 363216,
    "BONUS2": 341188,
    "BONUS3": 375636,
    "BONUS4": 363692,
}


VEHICLE = {
    "BATH": 0,
    "JETSKI": 2,
    "DARKROOM": 0,
    "GREENHOU": 0,
    "FIGEIGHT": 0,
    "FLYONBEE": 2,
    "HANDHURD": 0,
    "CROQUET": 0,
    "SLICDICE": 0,
    "TOYSWEEP": 0,
    "KIDPARTY": 0,
    "DIY": 0,
    "CONSOLE": 0,
    "SK8BOARD": 3,
    "RUNONCAR": 0,
    "DOMESTIC": 0,
    "OPERATIN": 0,
    "FROZENPO": 0,
    "RAMPSTEP": 2,
    "BATHROOM": 0,
    "STUDENT": 0,
    "LASER": 0,
    "TRAIN1": 0,
    "FLUME": 1,
    "ROLLERCO": 0,
    "WEBWARS": 0,
    "WARGAME": 0,
    "RESTAURA": 0,
    "NURSERY": 0,
    "SCALECTR": 0,
    "SCAFFOLD": 0,
    "BARBEQUE": 0,
    "RATMAZE1": 0,
    "JAP": 0,
    "TURBOTUR": 2,
    "TRAIN2": 0,
    "RATMAZE2": 0,
    "BONUS1": 0,
    "BONUS2": 0,
    "BONUS3": 0,
    "BONUS4": 0,
}

BONUS = ("BONUS1", "BONUS2", "BONUS3", "BONUS4")


def character_extra(track):
    t = track.upper()
    v = VEHICLE[t]
    if t in BONUS:
        return _worst(v, 5) - _lightest(v)
    return _worst(v, 8) - character_heap(v, _MEASURED_RACERS)


def max_data_growth(track):
    """Bytes a circuit's data block may grow over the original; KeyError for unknown circuits."""
    t = track.upper()
    return max(0, MEASURED_FREE[t] - character_extra(t) - LAYOUT[VEHICLE[t]] - RESERVE)


def max_data_growth_8mb(track):
    """Bytes a circuit's data block may grow with 8 MB RAM; KeyError for unknown circuits.
    Checked 2026-12-15 (spike, 8 peers, heaviest characters, RATMAZE1 +1500000): free 5086828,
    the model gives 5086700."""
    t = track.upper()
    return MEASURED_FREE[t] + EXPANDED_BYTES - character_extra(t) - LAYOUT[VEHICLE[t]] - RESERVE
