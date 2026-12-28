"""The languages of the editor. The German text is the key: T("Punkt %d fehlt.") % 3 is that text, a str like any other,
which also knows how to say itself in another language (translate). So everything that computes, compares and prints goes
on in German, and only the server, which knows what language a page is in, translates what it answers.

The dictionaries are those of the page: editor/sprachen/<language>.json, {German: other language}. What is missing there
is English, and German after that. The placeholders of a translation are those of the German text; where they have to
change places they get numbers: "%2$s … %1$d".

Two sentences may follow each other with +, but a sentence is never made of pieces: other languages have another order."""
import json
import os
import re
import sys

LANGUAGES = "de", "en", "fr", "es", "it"
OWN, SECOND = "de", "en"
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "editor", "sprachen")
HINT = "Hinweis: "
PASS_ON = "MMTRACK_TEXTE"       # in the environment: say writes for unpacked, not for people
_MARK = "\x1f"
_HOLDER = re.compile(r"%(?:(\d+)\$)?([-0-9.]*)([sdrxXf%])")
_known = {}


def _dictionary(language):
    if language not in _known:
        try:
            with open(os.path.join(FOLDER, language + ".json"), encoding="utf-8") as fh:
                _known[language] = json.load(fh)
        except OSError:                     # without the editor, in Blender
            _known[language] = {}
    return _known[language]


def language(wanted):
    """The language for what a page asks for: German without a word, English for one we do not speak."""
    if not wanted:
        return OWN
    short = wanted.lower().replace("_", "-").split("-")[0]
    return short if short in LANGUAGES else SECOND


def _word(key, lang):
    if lang == OWN:
        return key
    if key.startswith(HINT) and key != HINT + "%s":         # a label before a whole text
        return _word(HINT + "%s", lang).replace("%s", _word(key[len(HINT):], lang))
    return _dictionary(lang).get(key) or _dictionary(SECOND).get(key) or key


def _fill(pattern, args):
    """pattern % args, where placeholders may have numbers."""
    rest = iter(args)

    def one(m):
        number, width, kind = m.groups()
        if kind == "%":
            return "%"
        return ("%" + width + kind) % (args[int(number) - 1] if number else next(rest),)
    return _HOLDER.sub(one, pattern)


class Text(str):
    """A German text that can be translated. key: with its placeholders; args: what goes into them."""

    def __new__(cls, key, args=()):
        self = super().__new__(cls, _fill(key, args) if args else key)
        self.key, self.args = key, args
        return self

    def __mod__(self, args):
        args = args if isinstance(args, tuple) else (args,)
        kinds = [m[3] for m in _HOLDER.finditer(self.key) if m[3] != "%"]
        if len(kinds) != len(args):
            raise TypeError("%d values for %r" % (len(args), self.key))
        return Text(self.key, tuple(_plain(kind, a) for kind, a in zip(kinds, args)))

    def __add__(self, other):
        return _joined([self, other], "")

    def __radd__(self, other):
        return _joined([other, self], "")

    def __str__(self):                      # str(an exception) stays what it is
        return self

    def __reduce__(self):
        return Text, (self.key, self.args)

    def said(self, lang):
        """Itself in a language."""
        word = _word(self.key, lang)
        return _fill(word, tuple(a.said(lang) if isinstance(a, Text) else a for a in self.args)) if self.args else word

    def swapped(self, others):
        """The same text with other parts: others is {a part as it is in German: what stands there instead}."""
        if str.__str__(self) in others:
            return others[str.__str__(self)]
        if not any(isinstance(a, Text) for a in self.args):
            return self
        return Text(self.key, tuple(a.swapped(others) if isinstance(a, Text) else a for a in self.args))


def without_hint(text):
    """A hint without the word before it."""
    if not isinstance(text, Text):
        return text.removeprefix(HINT)
    if text.key == HINT + "%s":
        return text.args[0]
    return Text(text.key[len(HINT):], text.args) if text.key.startswith(HINT) else text


def _plain(kind, value):
    if isinstance(value, BaseException):
        value = str(value)
    if kind == "s":
        return value if isinstance(value, (str, int)) else str(value)
    if kind == "r":
        return _Shown(repr(value))
    return value if kind == "f" else int(value)


class _Shown(str):
    """What %r makes of a value: it is not shown as a value once more."""

    def __repr__(self):
        return str.__str__(self)

    def __reduce__(self):
        return _Shown, (str.__str__(self),)


T = Text


def _joined(parts, between):
    return Text(between.replace("%", "%%").join(["%s"] * len(parts)), tuple(parts))


def listed(parts, between=", "):
    """between.join(parts), of texts."""
    parts = list(parts)
    return _joined(parts, between) if parts else ""


def both(parts):
    """The parts with "and" between them."""
    first, *rest = parts
    for p in rest:
        first = T("%s und %s") % (first, p)
    return first


def translate(answer, lang):
    """An answer of dicts and lists with every Text in it said in a language."""
    if isinstance(answer, Text):
        return answer.said(lang)
    if isinstance(answer, dict):
        return {k: translate(v, lang) for k, v in answer.items()}
    if isinstance(answer, (list, tuple)):
        if answer and isinstance(answer[0], (int, float)):      # a place: there are thousands
            return answer
        return [translate(v, lang) for v in answer]
    return answer


# ---- from one process to another

def _packed(text):
    return {"t": text.key, "a": [_packed(a) if isinstance(a, Text) else ["r", a] if isinstance(a, _Shown) else a
                                  for a in text.args]}


def _unpacked(j):
    return Text(j["t"], tuple(_unpacked(a) if isinstance(a, dict) else _Shown(a[1]) if isinstance(a, list) else a
                              for a in j["a"]))


def say(text, file=None):
    """print, also for unpacked where the process that started this one wants it."""
    if os.environ.get(PASS_ON) and isinstance(text, Text):
        text = _MARK + json.dumps(_packed(text))
    print(text, file=file or sys.stdout)


def unpacked(line):
    """A line of the output of another process as the Text that say was given, where it was one."""
    if not line.startswith(_MARK):
        return line
    try:
        return _unpacked(json.loads(line[1:]))
    except (ValueError, KeyError, TypeError):
        return line[1:]
