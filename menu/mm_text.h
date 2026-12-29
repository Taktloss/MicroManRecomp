/* Every word of the menu, in the five languages of the game. */
#ifndef MM_TEXT_H
#define MM_TEXT_H

#include <string>

namespace mm {

enum class Lang { En, Fr, De, Es, It, Count };   /* the order of the game (0x800698D4) */

enum class Text {
#define MMR_TEXT(id, en, fr, de, es, it) id,
#include "mm_text.inc"
#undef MMR_TEXT
    Count
};

const char *T(Text t);
const char *text_in(Lang l, Text t);
void set_language(Lang l);
Lang language();
const char *language_name(Lang l);      /* in its own words */
const char *language_option(Lang l);    /* the value of mmr.direct's option "language" */

/* The menu's own choice, else the game's, else the computer's, else English. Each may be null or unknown. */
Lang pick_language(const char *saved, const char *game_option, const char *locale);

/* Our words for a mod's switch or option; empty when it has only its own. */
struct ModText { std::string name, help; };
ModText mod_text(const std::string &feature, const std::string &option = "");

std::string fill(const char *pattern, const std::string &a, const std::string &b = "");  /* %1 and %2 */

}
#endif
