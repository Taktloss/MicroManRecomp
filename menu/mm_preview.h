/* What HD textures change, as a picture for the menu: the same place twice, as the game has it and in HD. The floor is
 * one of our own pictures, the figure comes from the player's disc. */
#ifndef MM_PREVIEW_H
#define MM_PREVIEW_H

#include "mm_figure.h"

namespace mm {

const int PREVIEW_W = 405, PREVIEW_H = 450;      /* one half: three dots for each unit of the menu */

/* Both halves in one picture, the original on the left. figure: as figure_of() gives it, may be empty.
 * enlarge: 2 or 4 as in the game, 0 when it leaves its own pictures alone. */
Picture preview(const Picture &figure, int enlarge);

}
#endif
