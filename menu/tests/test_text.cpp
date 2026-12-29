#include "../mm_text.h"
#include "check.h"
#include <cstring>
using namespace mm;

int main() {
    for (int t = 0; t < (int)Text::Count; t++) {
        const std::string en = text_in(Lang::En, (Text)t);
        for (int l = 0; l < (int)Lang::Count; l++) {
            const std::string s = text_in((Lang)l, (Text)t);
            CHECK(!s.empty());
            for (const char *p : {"%1", "%2"}) CHECK((s.find(p) != s.npos) == (en.find(p) != en.npos));
        }
    }
    for (int l = 0; l < (int)Lang::Count; l++) {
        set_language((Lang)l);
        for (const char *f : {"infinite-lives", "all-characters", "all-tracks", "secret-options", "skip-intro", "hd-textures", "crt-filter", "enhanced-audio", "rewind"}) {
            CHECK(!mod_text(f).name.empty()); CHECK(!mod_text(f).help.empty());
        }
    }
    CHECK(mod_text("somebody-elses").name.empty());
    CHECK(pick_language("italian", "german", "fr_FR") == Lang::It);
    CHECK(pick_language(nullptr, "german", "fr_FR") == Lang::De);
    CHECK(pick_language("", "ask", "fr_FR.UTF-8") == Lang::Fr);
    CHECK(pick_language("klingon", nullptr, "es") == Lang::Es);
    CHECK(pick_language(nullptr, nullptr, "deu") == Lang::En);   /* three letters are another code */
    CHECK(pick_language(nullptr, nullptr, "pl_PL") == Lang::En);
    CHECK(pick_language(nullptr, nullptr, nullptr) == Lang::En);
    CHECK(fill("a %1 b %2", "x%2", "y") == "a x%2 b y");
    std::puts("text ok");
}
