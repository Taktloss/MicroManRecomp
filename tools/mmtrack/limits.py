"""How much a circuit's data block may grow (NOTES.md, "Strecken-Editor Teil 3a: Speichergrenze").

The game streams a .GT; of it only ONE entry's data block stays in the heap, at its exact size
(VRAM and sound parts go to VRAM/SPU). The heap ends at 0x801FFF00, the stack grows down into
its free tail. MEASURED_FREE is that free tail in the race, measured per circuit in the worst
case the game allows (Vs over netplay, 8 players, 5 different characters; bonus circuits: the
challenge with 5 racers), 2026-12-15.

The characters' data blocks (one per distinct character, at most 5) come from the vehicle file
of the circuit (flags & 0xF: 0 RUN.GC, 1 RUNSL.GC, 2 RIDE.GC, 3 SKATE.GC, 12 characters each).
The 8-player runs used five fixed characters (GC entries 1, 2, 4, 5, 6); CHARACTER_EXTRA is what
the five heaviest entries of the vehicle file need on top (bonus circuits, measured with random
challenge opponents: heaviest five minus lightest five). A data block may grow by the free tail
minus CHARACTER_EXTRA minus RESERVE (user decision: 16 KB, for the stack and allocations the
measurement did not see).
Over the limit the game's malloc hits a `break`: a crash, no clean error."""

RESERVE = 16384

# data-block sizes per character, from the MUNG headers of MANIACS/DATA/<vehicle>.GC
_GC = {
    0: [58160, 60152, 63552, 61696, 60644, 57792, 59548, 61884, 52604, 64400, 59972, 57700],
    1: [70520, 72944, 73584, 74920, 74516, 73032, 73852, 74856, 66540, 81152, 72188, 72388],
    2: [33068, 32924, 30612, 31012, 31976, 30492, 32608, 31416, 25560, 29996, 32024, 25360],
    3: [50144, 49124, 45912, 46272, 48596, 46524, 49228, 49668, 41172, 50804, 48512, 44692],
}
_MEASURED_SET = (1, 2, 4, 5, 6)


def _extra(vehicle, measured_set):
    sizes = _GC[vehicle]
    heaviest = sum(sorted(sizes, reverse=True)[:5])
    used = sum(sizes[i] for i in measured_set) if measured_set else sum(sorted(sizes)[:5])
    return heaviest - used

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
    return _extra(VEHICLE[t], None if t in BONUS else _MEASURED_SET)


def max_data_growth(track):
    """Bytes a circuit's data block may grow over the original; KeyError for unknown circuits."""
    t = track.upper()
    return MEASURED_FREE[t] - character_extra(t) - RESERVE
