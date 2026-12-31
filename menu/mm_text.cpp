#include "mm_text.h"

#include <cstring>

namespace mm {
namespace {

const char *const words[][(int)Lang::Count] = {
#define MMR_TEXT(id, en, fr, de, es, it) {en, fr, de, es, it},
#include "mm_text.inc"
#undef MMR_TEXT
};
Lang now = Lang::En;

const struct { const char *name, *option, *locale; } languages[] = {
    {"English", "english", "en"}, {"Français", "french", "fr"}, {"Deutsch", "german", "de"},
    {"Español", "spanish", "es"}, {"Italiano", "italian", "it"},
};

struct Mod { const char *feature, *option; const char *name[5], *help[5]; };
const Mod mods[] = {
#define H(...) {__VA_ARGS__}
    {"infinite-lives", "", H("Lives do not run out", "Vies illimitées", "Leben gehen nicht aus", "Vidas sin fin", "Vite infinite"),
     H("Player 1 always keeps the lives chosen below.", "Le joueur 1 garde toujours les vies choisies dessous.", "Spieler 1 behält immer die unten gewählten Leben.", "El jugador 1 conserva siempre las vidas elegidas abajo.", "Il giocatore 1 tiene sempre le vite scelte sotto.")},
    {"infinite-lives", "count", H("Lives", "Vies", "Leben", "Vidas", "Vite"), H("", "", "", "", "")},
    {"all-characters", "", H("All characters", "Tous les personnages", "Alle Figuren", "Todos los personajes", "Tutti i personaggi"),
     H("The hidden characters can be chosen right away.", "Les personnages cachés sont disponibles tout de suite.", "Die geheimen Figuren sind sofort wählbar.", "Los personajes ocultos se pueden elegir ya.", "I personaggi segreti si possono scegliere subito.")},
    {"all-tracks", "", H("All tracks", "Tous les circuits", "Alle Strecken", "Todos los circuitos", "Tutte le piste"),
     H("Every track of the game can be chosen right away.", "Tous les circuits du jeu sont disponibles tout de suite.", "Jede Strecke des Spiels ist sofort wählbar.", "Todos los circuitos del juego se pueden elegir ya.", "Ogni pista del gioco si può scegliere subito.")},
    {"secret-options", "", H("Secret options", "Options secrètes", "Geheime Optionen", "Opciones secretas", "Opzioni segrete"),
     H("Opens the hidden entries of the game's options.", "Ouvre les entrées cachées des options du jeu.", "Öffnet die versteckten Einträge in den Optionen des Spiels.", "Abre las entradas ocultas de las opciones del juego.", "Apre le voci nascoste nelle opzioni del gioco.")},
    {"skip-intro", "", H("Skip the intro", "Passer l'intro", "Intro überspringen", "Saltar la intro", "Salta l'intro"),
     H("Without films and without the question for the language.", "Sans les films ni la question de la langue.", "Ohne Filme und ohne die Frage nach der Sprache.", "Sin vídeos y sin la pregunta del idioma.", "Senza filmati e senza la domanda sulla lingua.")},
    {"hd-textures", "", H("HD textures", "Textures HD", "HD-Texturen", "Texturas HD", "Texture HD"),
     H("Sharper pictures and displays. F4 switches between HD and original while you play.", "Images et affichages plus nets. F4 passe de HD à l'original en jeu.", "Schärfere Bilder und Anzeigen. F4 schaltet beim Spielen zwischen HD und Original um.", "Imágenes e indicadores más nítidos. F4 cambia entre HD y original al jugar.", "Immagini e indicatori più nitidi. F4 passa da HD all'originale mentre giochi.")},
    {"hd-textures", "enlarge", H("Enlarge textures", "Agrandir les textures", "Texturen vergrößern", "Ampliar texturas", "Ingrandisci texture"),
     H("Smooths the game's own pictures where there is no HD picture.", "Lisse les images du jeu là où il n'y a pas d'image HD.", "Glättet die Bilder des Spiels, wo es kein HD-Bild gibt.", "Suaviza las imágenes del juego donde no hay imagen HD.", "Leviga le immagini del gioco dove manca quella HD.")},
    {"internal-resolution", "resolution", H("Sharpness", "Netteté", "Schärfe", "Nitidez", "Nitidezza"),
     H("How finely the game is drawn. 1x is the original; more needs a stronger computer.", "La finesse du dessin. 1x est l'original ; plus demande un ordinateur plus puissant.", "Wie fein das Spiel gezeichnet wird. 1x ist das Original, mehr braucht einen stärkeren Rechner.", "Con qué detalle se dibuja. 1x es el original; más pide un ordenador más potente.", "Quanto è fine il disegno. 1x è l'originale; di più chiede un computer più potente.")},
    {"crt-filter", "", H("Old TV look", "Effet vieille télé", "Röhrenbild", "Aspecto de tele antigua", "Effetto TV d'epoca"),
     H("Makes the picture look like on an old television.", "L'image ressemble à celle d'une vieille télévision.", "Lässt das Bild aussehen wie auf einem alten Fernseher.", "La imagen se ve como en un televisor antiguo.", "L'immagine sembra quella di un vecchio televisore.")},
    {"crt-filter", "screen_model", H("Television", "Téléviseur", "Fernseher", "Televisor", "Televisore"),
     H("Which old screen gives the colours.", "Quel vieil écran donne les couleurs.", "Welcher alte Bildschirm die Farben vorgibt.", "Qué pantalla antigua da los colores.", "Quale vecchio schermo dà i colori.")},
    {"crt-filter", "scanlines", H("Lines", "Lignes", "Zeilen", "Líneas", "Righe"),
     H("Dark gaps between the lines of the picture.", "Des espaces sombres entre les lignes de l'image.", "Dunkle Lücken zwischen den Bildzeilen.", "Huecos oscuros entre las líneas de la imagen.", "Spazi scuri tra le righe dell'immagine.")},
    {"crt-filter", "scanline_strength", H("How dark the lines are", "Intensité des lignes", "Stärke der Zeilen", "Intensidad de las líneas", "Intensità delle righe"),
     H("In percent.", "En pour cent.", "In Prozent.", "En por ciento.", "In percentuale.")},
    {"image-filtering", "", H("Picture filter", "Filtre d'image", "Bildfilter", "Filtro de imagen", "Filtro immagine"),
     H("Smooths the picture and its textures.", "Lisse l'image et ses textures.", "Glättet das Bild und die Texturen.", "Suaviza la imagen y sus texturas.", "Leviga l'immagine e le texture.")},
    {"image-filtering", "smoothing", H("Smooth picture", "Lissage", "Bild glätten", "Suavizar imagen", "Leviga immagine"),
     H("How the picture is brought to the size of the screen.", "Comment l'image est mise à la taille de l'écran.", "Wie das Bild auf die Größe des Bildschirms kommt.", "Cómo se ajusta la imagen a la pantalla.", "Come l'immagine viene adattata allo schermo.")},
    {"image-filtering", "texture_filtering", H("Smooth textures", "Lisser les textures", "Texturen glätten", "Suavizar texturas", "Leviga texture"),
     H("How textures look from close by.", "Aspect des textures vues de près.", "Wie Texturen aus der Nähe aussehen.", "Cómo se ven las texturas de cerca.", "Come appaiono le texture da vicino.")},
    {"image-filtering", "dithering", H("Dot pattern", "Trame de points", "Punktmuster", "Trama de puntos", "Trama di punti"),
     H("The console mixed colours out of dots. Fine: smaller dots.", "La console mélangeait les couleurs avec des points. Fine : points plus petits.", "Die Konsole mischte Farben aus Punkten. Fine: kleinere Punkte.", "La consola mezclaba colores con puntos. Fine: puntos más pequeños.", "La console mescolava i colori con punti. Fine: punti più piccoli.")},
    {"pgxp", "", H("Steady picture", "Image stable", "Kein Zappeln", "Imagen estable", "Immagine stabile"),
     H("Draws more exactly than the console, so less trembles.", "Dessine plus précisément que la console, donc moins de tremblements.", "Zeichnet genauer als die Konsole, dann zittert weniger.", "Dibuja con más precisión que la consola y tiembla menos.", "Disegna con più precisione della console, così trema meno.")},
    {"pgxp", "geometry", H("Steady edges", "Bords stables", "Ruhige Kanten", "Bordes estables", "Bordi stabili"),
     H("Edges and figures tremble less.", "Les bords et les personnages tremblent moins.", "Kanten und Figuren zittern weniger.", "Los bordes y las figuras tiemblan menos.", "Bordi e personaggi tremano meno.")},
    {"pgxp", "perspective", H("Straight textures", "Textures droites", "Gerade Texturen", "Texturas rectas", "Texture dritte"),
     H("Textures bend less. An experiment: pieces of the ground can be missing.", "Les textures se tordent moins. Expérimental : des bouts de sol peuvent manquer.", "Texturen verziehen sich weniger. Ein Versuch: Es können Stücke vom Boden fehlen.", "Las texturas se deforman menos. Experimental: pueden faltar trozos del suelo.", "Le texture si deformano meno. Sperimentale: possono mancare pezzi di terreno.")},
    {"post-processing", "", H("More effects", "Plus d'effets", "Weitere Effekte", "Más efectos", "Altri effetti"),
     H("Smooth edges and glowing lights.", "Bords lisses et lumières brillantes.", "Glatte Kanten und leuchtende Lichter.", "Bordes suaves y luces brillantes.", "Bordi lisci e luci brillanti.")},
    {"post-processing", "antialiasing", H("Smooth edges", "Lisser les bords", "Kanten glätten", "Suavizar bordes", "Leviga bordi"),
     H("Takes the steps out of slanting lines.", "Efface les marches des lignes obliques.", "Nimmt schrägen Linien die Treppchen.", "Quita los escalones de las líneas inclinadas.", "Toglie i gradini alle linee oblique.")},
    {"post-processing", "bloom", H("Glow", "Éclat", "Leuchten", "Resplandor", "Bagliore"),
     H("Bright places shine a little.", "Les zones claires brillent un peu.", "Helle Stellen strahlen ein wenig.", "Las zonas claras brillan un poco.", "Le zone chiare brillano un po'.")},
    {"post-processing", "bloom_strength", H("How strong the glow is", "Force de l'éclat", "Stärke des Leuchtens", "Fuerza del resplandor", "Forza del bagliore"),
     H("In percent.", "En pour cent.", "In Prozent.", "En por ciento.", "In percentuale.")},
    {"occlusion", "", H("Soft shadows", "Ombres douces", "Weiche Schatten", "Sombras suaves", "Ombre morbide"),
     H("Darker where things touch the ground and in corners.", "Plus sombre là où les objets touchent le sol et dans les coins.", "Dunkler, wo etwas auf dem Boden steht, und in Ecken.", "Más oscuro donde las cosas tocan el suelo y en las esquinas.", "Più scuro dove le cose toccano terra e negli angoli.")},
    {"occlusion", "strength", H("How strong the shadows are", "Force des ombres", "Stärke der Schatten", "Fuerza de las sombras", "Forza delle ombre"),
     H("Only the picture changes, not the race.", "Seule l'image change, pas la course.", "Nur das Bild ändert sich, nicht das Rennen.", "Solo cambia la imagen, no la carrera.", "Cambia solo l'immagine, non la gara.")},
    {"enhanced-audio", "", H("Better sound", "Meilleur son", "Besserer Klang", "Mejor sonido", "Suono migliore"),
     H("Calculates the sounds more finely than the console did.", "Calcule les sons plus finement que la console.", "Rechnet die Klänge feiner als die Konsole.", "Calcula los sonidos con más detalle que la consola.", "Calcola i suoni più finemente della console.")},
    {"rewind", "", H("Rewind", "Rembobiner", "Zurückspulen", "Rebobinar", "Riavvolgi"),
     H("F8 goes back a few seconds. Not in network games.", "F8 revient de quelques secondes. Pas en réseau.", "F8 springt ein paar Sekunden zurück. Nicht im Netzwerkspiel.", "F8 vuelve unos segundos atrás. No en red.", "F8 torna indietro di qualche secondo. Non in rete.")},
#undef H
};

}

static_assert(sizeof words / sizeof *words == (size_t)Text::Count, "a text without words");

const char *text_in(Lang l, Text t) { return words[(int)t][(int)l]; }
const char *T(Text t) { return text_in(now, t); }
void set_language(Lang l) { now = l; }
Lang language() { return now; }
const char *language_name(Lang l) { return languages[(int)l].name; }
const char *language_option(Lang l) { return languages[(int)l].option; }

Lang pick_language(const char *saved, const char *game_option, const char *locale) {
    for (const char *s : {saved, game_option})
        for (int i = 0; s && i < (int)Lang::Count; i++)
            if (!std::strcmp(s, languages[i].option)) return (Lang)i;
    for (int i = 0; locale && i < (int)Lang::Count; i++)
        if (!std::strncmp(locale, languages[i].locale, 2) && !(locale[2] >= 'a' && locale[2] <= 'z')) return (Lang)i;
    return Lang::En;
}

ModText mod_text(const std::string &feature, const std::string &option) {
    for (const Mod &m : mods)
        if (feature == m.feature && option == m.option) return {m.name[(int)now], m.help[(int)now]};
    return {};
}

std::string fill(const char *pattern, const std::string &a, const std::string &b) {
    std::string out;
    for (const char *p = pattern; *p; p++) {
        if (p[0] == '%' && (p[1] == '1' || p[1] == '2')) out += *++p == '1' ? a : b;
        else out += *p;
    }
    return out;
}

}
