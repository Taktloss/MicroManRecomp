"""How much a circuit's data block may grow (NOTES.md, "Strecken-Editor Teil 3a: Speichergrenze").

The game streams a .GT; of it only ONE entry's data block stays in the heap, at its exact size
(VRAM and sound parts go to VRAM/SPU). The heap ends at 0x801FFF00, the stack grows down into
its free tail. MEASURED_FREE is that free tail in the race, measured per circuit in the worst
case the game allows (Vs over netplay, 8 players, 5 different characters; bonus circuits: the
challenge with 5 racers), 2026-12-15. A data block may grow by the free tail minus RESERVE
(user decision: 16 KB, for the stack and allocations the measurement did not see).
Over the limit the game's malloc hits a `break`: a crash, no clean error."""

RESERVE = 16384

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


def max_data_growth(track):
    """Bytes a circuit's data block may grow over the original; KeyError for unknown circuits."""
    return MEASURED_FREE[track.upper()] - RESERVE
