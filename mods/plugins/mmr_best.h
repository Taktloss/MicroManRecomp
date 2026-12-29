/* The best an own circuit has seen: its record, and the fastest lap as a ghost (mmr_extra.c).
 *
 * One small file for each circuit beside the memory cards, named after the bytes of the circuit: another version of
 * it starts afresh. Little endian, the same on every machine:
 *   "MMB1", u32 record, u32 lap, u32 size of the ghost (0: none), the ghost, u32 check over all of it */
#ifndef MMR_BEST_H
#define MMR_BEST_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define BEST_GHOST_MAX 24008u       /* head 8, samples 10 bytes each */
#define BEST_HEAD      16u

typedef struct Best {
    uint32_t record, lap, size;
    uint8_t  ghost[BEST_GHOST_MAX];
} Best;

static uint32_t best_hash(uint32_t h, const uint8_t *p, size_t n)
{
    while (n--) h = (h ^ *p++) * 16777619u;
    return h;
}

static void best_put(uint8_t *p, uint32_t v)
{
    for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> 8 * i);
}

static uint32_t best_get(const uint8_t *p)
{
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

/* A ghost the game can play: its samples lie within its bytes. */
static int best_ghost_ok(const uint8_t *ghost, uint32_t size)
{
    return size > 8 && size <= BEST_GHOST_MAX && 8u + 10u * (ghost[2] | (uint32_t)ghost[3] << 8) == size;
}

/* 1: read; 0: none, or not whole. Then *b is empty. */
static int best_load(const char *path, Best *b)
{
    uint8_t *f = malloc(BEST_HEAD + BEST_GHOST_MAX + 5u);
    FILE *in = f ? fopen(path, "rb") : NULL;
    size_t n = in ? fread(f, 1, BEST_HEAD + BEST_GHOST_MAX + 5u, in) : 0;
    int ok = 0;
    if (in) fclose(in);
    memset(b, 0, sizeof *b);
    if (n >= BEST_HEAD + 4u && !memcmp(f, "MMB1", 4)) {
        uint32_t size = best_get(f + 12);
        ok = size <= BEST_GHOST_MAX && n == BEST_HEAD + size + 4u &&
             best_get(f + n - 4) == best_hash(2166136261u, f, n - 4) && (!size || best_ghost_ok(f + BEST_HEAD, size));
        if (ok) {
            b->record = best_get(f + 4);
            b->lap = best_get(f + 8);
            b->size = size;
            memcpy(b->ghost, f + BEST_HEAD, size);
        }
    }
    free(f);
    return ok;
}

/* Written beside the old file and then put in its place, so a cut never leaves half of one. */
static int best_save(const char *path, const Best *b)
{
    char half[1100];
    size_t n = BEST_HEAD + b->size;
    if (b->size > BEST_GHOST_MAX || snprintf(half, sizeof half, "%s.new", path) >= (int)sizeof half) return 0;
    uint8_t *f = malloc(n + 4u);
    if (!f) return 0;
    memcpy(f, "MMB1", 4);
    best_put(f + 4, b->record);
    best_put(f + 8, b->lap);
    best_put(f + 12, b->size);
    memcpy(f + BEST_HEAD, b->ghost, b->size);
    best_put(f + n, best_hash(2166136261u, f, n));
    FILE *out = fopen(half, "wb");
    int ok = out && fwrite(f, 1, n + 4u, out) == n + 4u;
    if (out && fclose(out)) ok = 0;
    free(f);
#ifdef _WIN32
    if (ok) remove(path);            /* rename does not replace there */
#endif
    if (ok && rename(half, path)) ok = 0;
    if (!ok) remove(half);
    return ok;
}

#endif
