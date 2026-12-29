/* The displays of a race at the edges of a wide picture.
 *
 * The game builds them as one run of packets in its packet store, for a
 * picture of 4:3. hud_edges walks such a run and names, for every flat piece,
 * the edge it belongs to: the one on whose side its middle lies. What lies in
 * the middle quarter stays there and is not named: the bar with the points
 * between two players, which the game centres (0x80098A90). All other
 * displays end well before it. */
#ifndef MMR_HUD_H
#define MMR_HUD_H

#include <stdint.h>
#include <string.h>

/* Words of a drawing command, 0 for everything that is none of the displays. */
static inline uint32_t hud_words(uint32_t code)
{
    if (code >= 0x20 && code < 0x40) {
        uint32_t corners = code & 8 ? 4 : 3, gouraud = code & 0x10, textured = code & 4;
        return 1 + corners * (textured ? 2 : 1) + (gouraud ? corners - 1 : 0);
    }
    if (code >= 0x60 && code < 0x80)
        return 2 + (code & 4 ? 1 : 0) + (code & 0x18 ? 0 : 1);
    return 0;
}

static inline int32_t hud_x(uint32_t xy) { return (int16_t)(xy & 0xFFFF); }

/* The packets from `from` up to `to`; `put` gets the word before the colour
 * and -1 for the left edge or 1 for the right one. All or nothing: a run that
 * is not made of whole packets names no piece. Returns how many it named. */
static inline int hud_edges(uint32_t (*read)(uint32_t), void (*put)(uint32_t, int),
                            uint32_t from, uint32_t to, int32_t width)
{
    int count = 0;
    for (int pass = 0; pass < 2; pass++) {
        for (uint32_t at = from; at != to;) {
            uint32_t length = read(at) >> 24, end = at + 4 + 4 * length;
            if (at > to || !length || length > 16 || end > to) return 0;
            for (uint32_t w = at + 4; pass && w < end;) {
                uint32_t code = read(w) >> 24, words = hud_words(code);
                if (!words) { w += 4; continue; }
                if (w + 4 * words > end) break;
                int32_t low = hud_x(read(w + 4)), high = low;
                if (code >= 0x60) {
                    static const uint8_t fixed[4] = {0, 1, 8, 16};
                    uint32_t size = code >> 3 & 3;
                    high += size ? fixed[size] : hud_x(read(w + 4 * words - 4));
                } else {
                    uint32_t corners = code & 8 ? 4 : 3, step = 1 + (code & 4 ? 1 : 0) + (code & 0x10 ? 1 : 0);
                    for (uint32_t i = 1; i < corners; i++) {
                        int32_t x = hud_x(read(w + 4 + 4 * step * i));
                        if (x < low) low = x;
                        if (x > high) high = x;
                    }
                }
                if (4 * (low + high) < 3 * width || 4 * (low + high) > 5 * width) {
                    put(w - 4, low + high < width ? -1 : 1);
                    count++;
                }
                w += 4 * words;
            }
            at = end;
        }
    }
    return count;
}

#endif
