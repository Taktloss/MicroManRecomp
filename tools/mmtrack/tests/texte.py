"""Finds the texts of the editor in its sources: those that are said in the language of the page, and those that somebody
forgot. For test_sprache."""
import ast
import glob
import os
import re
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
PAGE = os.path.join(TOOL, "editor")
PLACES = re.compile(r"%(?:\d+\$)?[-0-9.]*[sdrxXf%]|\{\w+\}")
GERMAN = re.compile(r"[äöüßÄÖÜ„“]|[A-ZÄÖÜ]?[a-zäöü]{2,}[,:]? [A-ZÄÖÜa-zäöü]{2,}|^[A-ZÄÖÜ][a-zäöüß]{2,}[-a-zäöüß]*$|"
                    r"^(oder|und|keine|sie|durch|gemischt)$")


def bare(text):
    """A text without its placeholders."""
    return PLACES.sub("", text)


def worded(text):
    return bool(re.search(r"[^\W\d_]{2}", bare(text)))


# ---- Python

def python_files():
    return sorted(glob.glob(os.path.join(TOOL, "*.py")))


def python(path):
    """([(line, text)] in T(...), [(line, text)] of all others but the docstrings)."""
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    said, docs = {}, set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) \
                and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "T":
            assert len(n.args) == 1 and isinstance(n.args[0], ast.Constant), "%s:%d: T needs a plain text" % (path, n.lineno)
            said[id(n.args[0])] = n.lineno, n.args[0].value
    rest = [(n.lineno, n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and id(n) not in docs and id(n) not in said]
    return list(said.values()), rest


# ---- JavaScript

_TOKEN = re.compile(r"""(?P<space>\s+)|(?P<comment>//[^\n]*|/\*.*?\*/)|(?P<string>"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')
    |(?P<name>[A-Za-z_$\#][\w$]*)|(?P<number>\d[\w.]*)|(?P<other>.)""", re.S | re.X)
_REGEX = re.compile(r"/(?:[^/\\\[\n]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[a-z]*")
CALLS = {"t": 1, "tn": 2, "satz": 1}        # how many of the last arguments before the values are texts


def _unquoted(s):
    return ast.literal_eval(s) if "\\/" not in s else s[1:-1]


def javascript(source):
    """[(position, end, text, the function it is an argument of or None)] of all strings; of a template its parts."""
    out, stack, at, before = [], [], 0, ""
    while at < len(source):
        if source[at] == "`" or stack and stack[-1] == "`" and source[at] == "}":
            at = _template(source, at, out, stack)
            before = ")"
            continue
        if source[at] == "/" and source[at + 1:at + 2] not in "/*" and (before in "=(,:[!&|?{};" or before in ("", "return")):
            m = _REGEX.match(source, at)
            at, before = m.end(), ")"
            continue
        m = _TOKEN.match(source, at)
        kind, word, at = m.lastgroup, m.group(), m.end()
        if kind in ("space", "comment"):
            continue
        if kind == "string":
            calls = [s for s in stack if s != "`"]
            out.append((m.start(), m.end(), _unquoted(word), calls[-1] if stack and stack[-1] != "`" and calls else None))
        elif word in "([{" and word:
            stack.append(before if word == "(" and re.match(r"[\w$]+$", before) else word)
        elif word in ")]}" and stack:
            stack.pop()
        before = word
    return out


def _template(source, at, out, stack):
    """From a ` or the } that ends a value in one to the next value or its end."""
    if source[at] == "}":
        stack.pop()
    begin = at + 1
    at = begin
    while True:
        if source[at] == "\\":
            at += 2
        elif source[at] == "`":
            out.append((begin, at, source[begin:at], None))
            return at + 1
        elif source.startswith("${", at):
            out.append((begin, at, source[begin:at], None))
            stack.append("`")
            return at + 2
        else:
            at += 1


def script_files():
    return sorted(glob.glob(os.path.join(PAGE, "*.js")))


def script(path):
    """The same as python for a file of the page."""
    with open(path, encoding="utf-8") as fh:
        source = fh.read()
    found = javascript(source)
    line = lambda at: source.count("\n", 0, at) + 1                 # noqa: E731
    return ([(line(a), s) for a, _, s, call in found if call in CALLS],
            [(line(a), s) for a, _, s, call in found if call not in CALLS])


# ---- the page

class _Page(HTMLParser):
    SAID = "title", "aria-label", "placeholder", "alt"

    def __init__(self):
        super().__init__()
        self.found, self._quiet = [], 0

    def handle_starttag(self, tag, attrs):
        self._quiet += tag in ("script", "style")
        self.found += [(self.getpos()[0], v) for k, v in attrs if k in self.SAID]

    def handle_endtag(self, tag):
        self._quiet -= tag in ("script", "style")

    def handle_data(self, data):
        if not self._quiet and worded(data):
            self.found.append((self.getpos()[0], data.strip()))


def page():
    p = _Page()
    with open(os.path.join(PAGE, "index.html"), encoding="utf-8") as fh:
        p.feed(fh.read())
    return [(n, s) for n, s in p.found if worded(s)]
