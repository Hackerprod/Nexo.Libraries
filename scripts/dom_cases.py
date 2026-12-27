"""Operaciones reproducibles sobre documentos de autor, sin analizar HTML."""
import argparse
import random


def hex_text(text):
    return text.encode("utf-8").hex() or "_"


class Forest:
    """Los nombres locales identifican nodos incluso al moverlos o cambiar su id."""

    def __init__(self, name):
        self.name = name
        self.step = 0
        self.nodes = ["root"]
        self.ids = {"": None, "absent": None}
        self.emit("new")

    def emit(self, op, *args, case=None):
        self.step += 1
        print(case or f"{self.name}-{self.step}", op, *args)

    def node(self, label, content, parent=None, identifier=None, kind="element"):
        self.emit(kind, label, hex_text(content))
        self.nodes.append(label)
        if identifier is not None:
            self.set(label, "id", identifier)
        if parent is not None:
            self.emit("append", parent, label)

    def set(self, label, key, value):
        self.emit("set", label, hex_text(key), hex_text(value))
        if key.split("\0")[0].lower() == "id":
            self.ids[value.split("\0")[0]] = None

    def get(self, label, key, **kw):
        self.emit("attribute", label, hex_text(key), **kw)

    def token(self, label, token):
        self.emit("class", label, hex_text(token))

    def find(self, identifier, **kw):
        self.emit("find", hex_text(identifier), **kw)

    def snapshot(self):
        # El catálogo enumera también los nodos separados y los id antiguos.
        self.emit("document")
        for label in self.nodes:
            self.emit("inspect", label)
        for identifier in self.ids:
            self.find(identifier)

    def change(self, op, *args, **kw):
        self.emit(op, *args, **kw)
        self.snapshot()


def mixed():
    s = Forest("mixed")
    s.snapshot()
    s.node("lead", "  A\r\n&amp; 👋\0ignored", "root", kind="text")
    s.snapshot()
    s.node("note", "Hola &amp;\0!", "root", kind="comment")
    s.node("nested", "HtMl", "lead")
    s.node("body1", "BODY\0no", "nested", "A\0tail")
    s.node("body2", "body", "note", "A")
    s.snapshot()
    s.find("A\0different")
    s.find("\0A")
    s.node("html1", "HTML", "root")
    s.node("html2", "html", "root")
    s.node("empty", "", "html1")
    s.node("blank", "", "empty", kind="text")
    s.node("silent", "", "blank", kind="comment")
    s.node("unicode", "ÄBGÑ", "silent")
    s.set("html1", "k", "v")
    s.snapshot()
    s.change("append", "root", "html1")
    s.change("remove", "root", "html2")
    s.change("remove", "root", "html1")
    s.change("remove", "root", "lead")
    for label in ("root", "lead", "note", "html1", "empty"):
        for index in (-2147483648, -1, 0, 1, 2, 10000, 2147483647):
            s.emit("at", label, index)
        if label in ("root", "lead", "note"):
            s.set(label, "ID", "bad")
            s.get(label, "ID")
            s.token(label, "a")
        for state in (0, 2147483648, 4294967295, 4294967295, 0):
            s.emit("state", label, state)
    s.snapshot()
    s.node("next", "next", "root")
    s.snapshot()


def siblings():
    s = Forest("siblings")
    s.node("body", "body", "root")
    for name in ("first", "second", "third"):
        s.node(name, "i", "body", "dup")
        s.set(name, "data-label", name)
        s.node(name + "Text", name, name, kind="text")
    s.set("first", "style", "display:none")
    for name in ("x", "y"):
        s.node(name, "b", "body", "other")
    s.snapshot()
    s.emit("inspect", "body", case="control-order")
    s.find("dup", case="control-winner")
    for _ in range(3):
        s.find("dup")
        s.snapshot()
    for label in ("first", "third", "third"):
        s.change("append", "body", label)
    for label in ("third", "second", "first"):
        s.change("remove", "body", label)
    s.set("second", "id", "offline")
    s.snapshot()
    for label in ("second", "first", "third"):
        s.change("append", "body", label)


def branches():
    s = Forest("preorder")
    s.node("body", "body", "root")
    s.node("left", "section", "body")
    s.node("a", "i", "left", "dup")
    s.node("nested", "b", "a", "dup")
    s.node("text", "text", "body", kind="text")
    s.node("note", " comment ", "body", kind="comment")
    s.node("right", "aside", "body")
    s.node("b", "i", "right", "dup")
    s.node("last", "footer", "body", "dup")
    s.snapshot()
    for identifier in ("dup", ""):
        s.set("left", "id", identifier)
        s.snapshot()
    for parent in ("right", "left"):
        s.change("append", parent, "a")
    s.change("remove", "body", "left")
    for label in ("left", "right", "last"):
        s.change("append", "body", label)
    s.change("append", "nested", "left", case="control-rejection")
    s.change("append", "a", "a")
    s.node("next", "next")
    s.snapshot()


def exact_ids():
    s = Forest("rename")
    s.node("body", "body", "root")
    for label, identifier in zip("abcd", ["other", "dup", "dup", "other"]):
        s.node(label, "i", "body", identifier)
    s.snapshot()
    for label, value in (("a", "dup"), ("a", "dup"), ("c", "other"), ("a", "other"),
                         ("b", ""), ("c", "dup"), ("b", "dup"), ("a", "dup"), ("d", "dup")):
        s.set(label, "Id", value)
        s.snapshot()

    s = Forest("exact")
    s.node("body", "body", "root")
    for i, value in enumerate(["A", "a", " A ", " ", "A", "", None, "é", "é", "e\u0301", "named", "named"]):
        tag = "aether-anonymous-flex-item" if i == 10 else "i"
        s.node(f"item{i}", tag, "body", value)
    s.snapshot()
    for value in ["A ", "É", "a\0A", "e\u0301", "é", " A ", " ", "named", ""]:
        s.find(value)
    s.snapshot()


def mutations():
    s = Forest("integrity")
    s.node("body", "body", "root")
    s.node("a", "div", "body", "a")
    s.node("b", "section", "a", "b")
    s.node("c", "span", "b", "c")
    s.node("text", "text", "c", kind="text")
    s.node("middle", "i", "a", "middle")
    s.node("last", "i", "a", "last")
    s.node("tail", "footer", "body", "tail")
    s.emit("state", "a", 13)
    s.set("c", "title", "Contenido")
    s.snapshot()
    for detached in (False, True):
        if detached:
            s.change("remove", "body", "a")
        for _ in range(3):
            for p, c in (("a", "a"), ("b", "a"), ("c", "a"), ("text", "text")):
                s.change("append", p, c)
            s.change("remove", "tail", "c")
        if detached:
            s.change("append", "body", "a")
    for p, c in (("a", "c"), ("tail", "c"), ("a", "middle"), ("a", "middle"), ("b", "c")):
        s.change("append", p, c)
    s.change("remove", "body", "a")
    s.change("append", "body", "a")
    s.change("append", "c", "a")
    s.node("next", "next")
    s.snapshot()

    s = Forest("boundary")
    s.node("origin", "div", "root", "origin")
    s.node("subject", "aether-anonymous-flex-item", "origin", "named")
    s.node("leaf", "span", "subject", "leaf")
    s.node("target", "section", "root", "target")
    s.node("authored", "div", "target", "authored")
    s.snapshot()
    for parent, child in (("subject", "authored"), ("target", "subject")):
        s.change("append", parent, child)
        s.change("remove", parent, child)

    s = Forest("authored")
    s.node("body", "body", "root")
    s.node("host", "div", "body", "host")
    s.node("text", "authored", "host", kind="text")
    s.node("leaf", "span", "host", "leaf")
    s.node("content", "leaf", "leaf", kind="text")
    s.node("target", "section", "body", "target")
    s.node("named", "aether-anonymous-flex-item", "body", "named")
    s.snapshot()
    for child, parent in (("named", "body"), ("host", "body"), ("text", "host")):
        s.change("append", "target", child)
        s.change("append", parent, child)
    s.change("remove", "host", "text")
    s.change("append", "host", "text")
    for label in ("host", "leaf", "target"):
        s.set(label, "id", "dup")
    s.snapshot()
    for _ in range(3):
        s.change("append", "body", "host")
        s.change("append", "body", "target")


def attributes():
    # Variantes de escritura y operaciones manuales de test_html_attribute_case.
    for i, variants in enumerate([
        ("data-x", "DATA-X", "DaTa-X"),
        ("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "AbCdEfGhIjKlMnOpQrStUvWxYz"),
        ("a-b_c.d:e9", "A-B_C.D:E9", "a-B_c.D:e9"),
        ("id", "ID", "Id"), ("class", "CLASS", "cLaSs"), ("style", "STYLE", "StYlE"),
    ]):
        for j, name in enumerate(variants):
            s = Forest(f"variants-{i}-{j}")
            s.node("div", "DiV", "root")
            s.set("div", name, "TaRget & CAFÉ")
            s.snapshot()
            for query in variants:
                s.get("div", query)
            s.snapshot()
            for query in variants:
                for _ in range(2):
                    s.set("div", query, "Literal &amp; URL/Path?Q=ABC")
                    s.snapshot()
    s = Forest("keys")
    s.node("div", "DIV", "root")
    s.get("div", "MISSING")
    s.set("div", "DISABLED", "")
    s.get("div", "DiSaBlEd", case="control-empty")
    s.emit("inspect", "div")
    s.set("div", "DiSaBlEd", "false")
    s.set("div", "", "EmptyName")
    s.get("div", "")
    s.set("div", "DATA-Ä", "CAFÉ")
    s.set("div", "data-ä", "Other")
    s.get("div", "data-Ä", case="control-attribute")
    s.get("div", "data-ä")
    # Prefijos comunes, orden inverso y extremos de UTF-8 válidos en String.
    for name in ["𐀀", "🤍", "é", "Ω", "z", "zzz", "ZA", "Y", "DATa-XX", "data-x", "data-", "data", "a"]:
        s.set("div", name, "V" + name)
    for i in reversed(range(64)):
        s.set("div", f"data-prefix-{i:02}", f"🌎{i}")
    s.set("div", "data-prefix-13\0suffix", "a\0b")
    s.set("div", "\0suffix", "\0ignored")
    s.set("div", "ID\0x", "test\0tail")
    for name in ["data-prefix-13", "DATA-prefix-13\0x", "data-prefix-", "\0", "Id", "id\0tail", "id-a"]:
        s.get("div", name)
    for i in [-1, *range(86), 10000]:
        s.emit("at", "div", i)
    s.snapshot()


def classes():
    s = Forest("classes")
    s.node("div", "div", "root")
    s.token("div", "a")
    for byte in range(128):
        value = "a" + chr(byte) + "B"
        s.set("div", "class", value)
        for token in ["a", "B", value, "", "a B"]:
            s.token("div", token)
        s.get("div", "class")
    for value in ["", " \t\n\f\r", "\t a\vB  a\vB \r", "I\vB", "I Ä İ", "a\u00a0B", "a\u2003B", "a\fB", "é é É"]:
        s.set("div", "ClAsS", value)
        for token in ["", " ", "\t", "a", "B", "a B", "a\vB", "I\vB", "I", "i", "Ä", "ä", "İ",
                      "a\u00a0B", "a\u2003B", "é", "É", "é\0B", value]:
            s.token("div", token)
        s.get("div", "CLASS")
    s.snapshot()


def controls():
    s = Forest("forms")
    for tag in ("input", "button", "textarea", "select", "a", "div", "option"):
        s.node(tag, tag.upper(), "root")
        s.emit("inspect", tag)
        for key, value in [("DISABLED", ""), ("REQUIRED", "false"), ("disabled", "false"),
                           ("required", ""), ("tabindex", "-1"), ("Type", "CheckBox")]:
            s.set(tag, key, value)
            s.emit("inspect", tag)
    for value in ("checkbox", "radio", "CheckBox", "RaDiO", "checkbox ", "radio ", " radio", "", "RADIO\0!"):
        s.set("input", "type", value)
        s.emit("inspect", "input")
    for bits in [*range(16), 15, 0, 2147483648, 4294967295, 0]:
        s.emit("state", "input", bits)
        s.emit("inspect", "input")
    s.emit("state", "input", 7, case="control-state")
    s.snapshot()


def stress():
    rng = random.Random(5052026)
    ids = ["", "a", "b", "A", "á", "a\u0301", " ", "dup", "dup\0X"]
    for trial in range(4):
        s = Forest(f"random-{trial}")
        for i in range(24):
            kind = rng.choice(["element"] * 4 + ["text", "comment"])
            s.node(f"n{i}", rng.choice(["div", "html", "i", "input", "body", "él"]), rng.choice(s.nodes), kind=kind)
        s.snapshot()
        for step in range(1300):
            p, n = rng.choice(s.nodes), rng.choice(s.nodes[1:])
            op = rng.randrange(12)
            if op < 3:
                s.emit("append", p, n)
            elif op == 3:
                s.emit("remove", p, n)
            elif op == 4:
                s.set(n, "ID", rng.choice(ids))
            elif op == 5:
                s.set(n, "class", rng.choice([" x\ty", "a\vB", "ã", "B", ""]))
            elif op == 6:
                s.set(n, rng.choice(["type", "DaTA", "", "required", "tabindex"]), rng.choice(["", "Radio", "-1", "A"]))
            elif op == 7:
                s.emit("state", p, rng.getrandbits(32))
            elif op == 8:
                s.find(rng.choice(ids))
            elif op == 9:
                s.token(n, rng.choice(["x", "a\vB", "B"]))
            elif op == 10:
                s.get(n, rng.choice(["data", "id", "class", "type", ""]))
            else:
                s.emit("inspect", n)
            if step % 50 == 49:
                s.snapshot()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    mixed()
    siblings()
    branches()
    exact_ids()
    mutations()
    attributes()
    classes()
    controls()
    if args.stress:
        stress()
