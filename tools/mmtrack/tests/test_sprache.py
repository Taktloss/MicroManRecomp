"""The languages of the editor: every text of it is in every dictionary, the server answers in the language of the page,
and what is saved and built is the same in all."""
import copy
import io
import json
import os
import pickle
import re
import shutil
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import texte  # noqa: E402
from mmtrack import sprache, store  # noqa: E402
from mmtrack.sprache import HINT, LANGUAGES, T, Text, both, listed, translate  # noqa: E402
from test_job import fake  # noqa: E402
from test_schmuck import entry  # noqa: E402
from test_server import BUILD, ServerCase  # noqa: E402

OTHERS = [s for s in LANGUAGES if s != "de"]
# what looks German and is not said by the page: names that go into a package or into Blender, words of the program, and
# what stands on the command line only
PLAIN = {
    "base.py": {"Diy"}, "bruecke.py": {"Der Start braucht"}, "project.py": {"Straße", "fehlt"},
    "curve.py": {"\\bPunkt (\\d+) bei \\("}, "schmuck.py": {"mit"}, "sprache.py": {HINT}, "trackdir.py": {"Punkt 0 "},
    "server.py": {"Fehler: %s", "Connection", "Host", "Origin", "Blade Runners", "All Over The Shop", "Blueprint Sprint",
                  "Half Pipe Dream",
                  "Strecken-Editor: %s\nEr endet von selbst, wenn das Fenster zu ist (oder mit Strg+C).",
                  "Fehler: Der Editor kann nicht starten: %s"},
    "play.py": {"Testing"}, "pack.py": {"Circuit"}, "obstacles.py": {"breite, laenge"},
}
SCREEN = {"api.js": set(), "ansicht3d.js": {"rote deko"}, "app.js": {"fehler kreuzung"},
          "auswahl.js": {"gruppe verbunden"}, "panel.js": {"farben belag", "kacheln texturen"},
          "sprache.js": {"Deutsch", "English", "Italiano"}}
WORDS = re.compile(r"[äöüßÄÖÜ„“]|^[A-Z][a-z]{2,}$|\b(der|die|das|den|dem|ist|sind|nicht|und|oder|eine?[nrsm]?|mit|auf|zu|von|"
                   r"bei|gibt|fehlt|keine?n?|muss|liegt|Punkt|Strecke|Hindernis|Sektion|Bild|Textur|Fehler|Hinweis)\b")


def holders(text):
    """The placeholders of a text with their places, in any order."""
    out, n = [], 0
    for number, kind, name in re.findall(r"%(?:(\d+)\$)?([-0-9.]*[sdrxXf])|\{(\w+)\}", text):
        n += not name
        out.append(name or (int(number or n), kind))
    return sorted(out, key=str)


def dictionary(lang):
    with open(os.path.join(texte.PAGE, "sprachen", lang + ".json"), encoding="utf-8") as fh:
        return json.load(fh, object_pairs_hook=lambda pairs: (list(dict(pairs)) == [k for k, _ in pairs] or 1 / 0,
                                                              dict(pairs))[1])


def said():
    """{text: where it is said} of all of them."""
    out = {HINT + "%s": "sprache.py", "%s und %s": "sprache.py"}
    for path in texte.python_files():
        for line, text in texte.python(path)[0]:
            text = text if text == HINT + "%s" else text.removeprefix(HINT)
            if texte.worded(text) or text in ("%d,%02d", "%d,%d"):
                out[text] = "%s:%d" % (os.path.basename(path), line)
    for line, text in texte.page():
        out[text] = "index.html:%d" % line
    for path in texte.script_files():
        for line, text in texte.script(path)[0]:
            out[text] = "%s:%d" % (os.path.basename(path), line)
    return out


class DictionaryTest(unittest.TestCase):
    def test_the_scan_finds_what_is_there(self):
        there = said()
        self.assertGreater(len(there), 600)
        for text in "Rückgängig", "Hindernis {n}", "Ziegel", "Haus", "Der Editor ist zu.", "Wände ab hier":
            self.assertIn(text, there)
        found = texte.javascript("t(`a ${x ? t('eins') : \"zwei\"} b`, /[\"']/, { a: tn(n, \"drei\", \"vier\") }) // t('nie')")
        self.assertEqual([(s, call) for _, _, s, call in found],
                         [("a ", None), ("eins", "t"), ("zwei", None), (" b", None), ("drei", "tn"), ("vier", "tn")])

    def test_every_text_in_every_language_and_no_other(self):
        there = said()
        for lang in OTHERS:
            d = dictionary(lang)
            with self.subTest(lang):
                self.assertEqual({k: v for k, v in there.items() if not d.get(k)}, {})
                self.assertEqual([k for k in d if k not in there], [])
                self.assertEqual([k for k, v in d.items() if v != v.rstrip() or v[:1].isspace() != k[:1].isspace()], [])

    def test_the_same_placeholders(self):
        for lang in OTHERS:
            wrong = {k: v for k, v in dictionary(lang).items() if holders(k) != holders(v)}
            self.assertEqual(wrong, {}, lang)

    def test_nobody_forgot_a_text(self):
        for path in texte.python_files():
            name = os.path.basename(path)
            if name in ("cli.py", "store.py"):          # for the command line; the letters that umlauts become
                continue
            left = {s for _, s in texte.python(path)[1] if WORDS.search(s) and texte.worded(s)}
            self.assertEqual(left - PLAIN.get(name, set()), set(), name)
        for path in texte.script_files():
            name = os.path.basename(path)
            left = {s for _, s in texte.script(path)[1] if texte.GERMAN.search(s) and texte.worded(s)
                    and "gl_" not in s and not s.startswith(("(prefers", "#", "button, input"))}
            self.assertEqual(left - SCREEN.get(name, set()) - {"Enter"}, set(), name)


class TextTest(unittest.TestCase):
    def test_a_german_text_that_knows_other_languages(self):
        t = T("Hindernis %d: %s") % (3, T("liegt nicht ganz auf der Bodenebene von Sektion %d.") % 7)
        self.assertEqual(t, "Hindernis 3: liegt nicht ganz auf der Bodenebene von Sektion 7.")
        self.assertEqual(t.said("en"), "Obstacle 3: is not completely on the ground of section 7.")
        self.assertEqual(translate({"a": [t], "b": 1}, "de"), {"a": [str(t)], "b": 1})
        self.assertIs(type(json.loads(json.dumps(translate(t, "fr")))), str)

    def test_places_change(self):
        t = T("Hindernis %s: Die Fahrlinie läuft bei (%d, %d) durch %s; erst dort die Fahrlinie über die Brücke oder "
              "weiter an ihr vorbei legen oder die Brücke schließen, vorher gibt es keinen Umweg.") % ("1", 20, 30, "X")
        self.assertIn("runs through X at (20, 30)", t.said("en"))

    def test_a_hint_is_a_word_before_a_text(self):
        t = T(HINT + "Daneben steht bei (%d, %d) eine Wand.") % (1, 2)
        self.assertEqual(t.said("fr"), "Remarque : À côté, il y a un mur en (1, 2).")
        self.assertEqual(sprache.without_hint(t).said("en"), "There is a wall beside it at (1, 2).")

    def test_a_value_is_no_pattern(self):
        for value in "100 %", "%s", "{n}", "%1$s":
            self.assertEqual((T("Bild %s") % value).said("es"), "Imagen " + value)
        self.assertEqual((T("Boden %r: Felder section, index, z (ganze Zahlen) nötig.") % ({"a": "%d"},)).said("en"),
                         "Ground {'a': '%d'}: the fields section, index, z (whole numbers) are needed.")

    def test_an_unknown_text_and_language(self):
        self.assertEqual(T("Das gibt es in keinem Wörterbuch").said("it"), "Das gibt es in keinem Wörterbuch")
        self.assertEqual([sprache.language(s) for s in ("fr-CA", "ES", "pt", "", None, "de_AT")],
                         ["fr", "es", "en", "de", "de", "de"])

    def test_it_survives_copies_processes_and_exceptions(self):
        t = listed([T("Punkt %d") % 1, both([T("Haus"), "Bruno", T("Kiste")])], ": ")
        out = io.StringIO()
        with mock.patch.dict(os.environ, {sprache.PASS_ON: "1"}), redirect_stdout(out):
            sprache.say(t)
        for other in (copy.deepcopy(t), pickle.loads(pickle.dumps(t)), str(ValueError(t)),
                      sprache.unpacked(out.getvalue().rstrip("\n"))):
            self.assertEqual((type(other), other, other.said("en")),
                             (Text, "Punkt 1: Haus und Bruno und Kiste", "Point 1: House and Bruno and Box"))
        self.assertEqual(sprache.unpacked("wrote x"), "wrote x")
        out = io.StringIO()
        with mock.patch.dict(os.environ), redirect_stdout(out):
            os.environ.pop(sprache.PASS_ON, None)
            sprache.say(t)
        self.assertEqual(out.getvalue(), t + "\n")

    def test_other_parts(self):
        t = T("%s und %s") % (T("Punkt %d") % 1, "Punkt 1")
        self.assertEqual(t.swapped({"Punkt 1": T("Punkt %d") % 5}).said("en"), "Point 5 and Punkt 1")


class LanguageOfThePageTest(ServerCase):
    def said(self, lang, name, /, **args):
        """(status, answer) for a page in this language."""
        status, _, body = self.ask("POST", "/api/" + name, json.dumps(args).encode(), X_MMTrack_Sprache=lang)
        return status, json.loads(body)

    def test_names_and_refusals(self):
        want = {None: ("Haus", "Diese Ansicht gibt es nicht."), "de": ("Haus", "Diese Ansicht gibt es nicht."),
                "en": ("House", "There is no such view."), "fr": ("Maison", "Cette vue n'existe pas."),
                "es": ("Casa", "Esa vista no existe."), "it": ("Casa", "Questa vista non esiste."),
                "pt": ("House", "There is no such view.")}
        for lang, (house, no_view) in want.items():
            got = self.said(lang, "start")[1]
            self.assertEqual(next(t["name"] for t in got["teile"] if t["art"] == "haus"), house)
            self.assertEqual(self.said(lang, "ansicht", ansicht="4d"), (400, {"fehler": [no_view]}))

    def test_two_pages_at_the_same_time(self):
        want = {"de": "Diese Ansicht gibt es nicht.", **{s: dictionary(s)["Diese Ansicht gibt es nicht."] for s in OTHERS}}
        langs = list(want) * 12
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(lambda s: self.said(s, "ansicht", ansicht="4d")[1]["fehler"][0], langs))
        self.assertEqual(got, [want[s] for s in langs])

    def test_what_is_wrong_with_a_road(self):
        state = self.api("oeffnen", ordner=self.folder)["zustand"]
        state["stuetzen"][2]["radius"] = 0.01
        for lang, begin in ("de", "Punkt 3: Die Straße ist hier"), ("en", "Point 3: The road is"), ("it", "Punto 3: Qui la strada è"):
            got = self.said(lang, "form", ordner=self.folder, zustand=state, nr=1)[1]["fehler"]
            self.assertTrue(any(m["text"].startswith(begin) for m in got), got)

    def test_the_choice_is_remembered(self):
        self.assertIsNone(self.api("start")["sprache"])
        self.assertEqual(self.refused("sprache", sprache="tlh"), ["Diese Sprache gibt es nicht."])
        self.api("sprache", sprache="es")
        self.assertEqual((self.api("start")["sprache"], self.api("start")["einstellungen"]), ("es", self.paths))
        self.api("einrichten", **self.paths)
        self.assertEqual(store.settings()["sprache"], "es")
        store.save_settings({})                                 # before anything else is set up
        self.api("sprache", sprache="fr")
        self.assertEqual((self.api("start")["sprache"], self.api("start")["einstellungen"]), ("fr", None))

    def test_the_dictionaries_are_served(self):
        for lang in OTHERS:
            status, headers, body = self.ask("GET", "/sprachen/%s.json" % lang)
            self.assertEqual((status, headers["Content-Type"].split(";")[0], json.loads(body)),
                             (200, "application/json", dictionary(lang)))
        self.assertEqual([self.ask("GET", "/sprachen/" + n)[0] for n in ("de.json", "..%2Fapp.js", "")], [404] * 3)

    def test_the_build_speaks_the_language_of_who_asks(self):
        text = ("import sys\nsys.path.insert(0, %r)\nfrom mmtrack.sprache import T, say\n"
                "say(T('Fehler: %%s') %% (T('Die Straße hat %%d Punkte, nötig sind mindestens %%d; Punkte hinzufügen.') %% (2, 4)))\n"
                "say(T('Hinweis: Daneben steht bei (%%d, %%d) eine Wand.') %% (1, 2))\nprint('wrote it')\nsys.exit(1)"
                % os.path.join(HERE, "..", ".."))
        with fake(text):
            n = self.api("bauen", ordner=self.folder)["auftrag"]
            while not self.api("auftrag", auftrag=n)["fertig"]:
                pass
        for lang, *want in (("de", "Die Straße hat 2 Punkte, nötig sind mindestens 4; Punkte hinzufügen.",
                             "Hinweis: Daneben steht bei (1, 2) eine Wand."),
                            ("en", "The road has 2 points, but at least 4 are needed; add points.",
                             "Note: There is a wall beside it at (1, 2).")):
            got = self.said(lang, "auftrag", auftrag=n)[1]["zeilen"]
            self.assertEqual([m["text"] for m in got], [*want, "wrote it"])
            self.assertEqual([m.get("art") for m in got], ["fehler", None, None])

    def test_what_is_saved_and_built_is_the_same(self):
        """The package comes from the folder and from what the build is called with; it is told no language."""
        build = BUILD + ("\nopen(os.path.join(f, 'aufruf'), 'w').write(repr((sys.argv[2:], sorted(k for k in os.environ "
                         "if 'MMTRACK' in k))))")
        found = []
        with open(os.path.join(self.folder, "track.json"), "rb") as fh:
            before = fh.read()
        for lang in LANGUAGES:
            shutil.rmtree(self.root)
            os.makedirs(self.folder)
            with open(os.path.join(self.folder, "track.json"), "wb") as fh:
                fh.write(before)
            self.server.editor._open.clear()
            self.assertEqual(self.said(lang, "sprache", sprache=lang)[0], 200)
            got = self.said(lang, "oeffnen", ordner=self.folder)[1]
            state = got["zustand"]
            state["stuetzen"][2]["ort"][0] += 1.5
            state["deko"].append(entry("haus", mitte=state["stuetzen"][0]["ort"][:2]))
            state["deko"][-1]["stile"] = {k: "farbe:808080" for k in state["deko"][-1]["stile"]}
            status, saved = self.said(lang, "speichern", ordner=self.folder, zustand=state, stand=got["stand"])
            self.assertEqual(status, 200, saved)
            with fake(build):
                begun = self.said(lang, "bauen", ordner=self.folder)[1]
                self.assertIn("auftrag", begun, begun)
                n = begun["auftrag"]
                while not self.said(lang, "auftrag", auftrag=n)[1]["fertig"]:
                    pass
            files = {}
            for top, _, names in os.walk(self.root):
                for name in names:
                    with open(os.path.join(top, name), "rb") as fh:
                        files[os.path.join(top, name)] = fh.read()
            found.append(files)
        self.assertTrue(any(p.endswith("aufruf") for p in found[0]), list(found[0]))
        for other in found[1:]:
            self.assertEqual(other, found[0])


if __name__ == "__main__":
    unittest.main()
