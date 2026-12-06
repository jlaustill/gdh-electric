"""Minimal reader and writer for KiCad s-expression files (stdlib only).

Shared by build_kicad_library.py and check_kicad_library.py. A parsed node is a Python list. Bare atoms are
`str`; quoted strings are `Quoted` (a `str` subclass), so the writer can restore the quotes. Nothing here executes
or evaluates file content, so it is safe on untrusted files such as an easyeda2kicad conversion.

build_kicad_library.py is the provenance record of modules/mcu-stm32h725/v0.0.1/kicad/; the files there are the
source of truth. Do not re-run the build over hand edits to them.
"""


class Quoted(str):
    """A string that was quoted in the source file."""


def tokenize(text):
    tokens = []
    index = 0
    length = len(text)
    while index < length:
        character = text[index]
        if character in " \t\r\n":
            index += 1
        elif character == "(" or character == ")":
            tokens.append(character)
            index += 1
        elif character == '"':
            index += 1
            pieces = []
            while True:
                if index >= length:
                    raise ValueError("unterminated string")
                character = text[index]
                if character == "\\":
                    following = text[index + 1]
                    pieces.append({"n": "\n", "t": "\t", "\\": "\\", '"': '"'}.get(following, "\\" + following))
                    index += 2
                elif character == '"':
                    index += 1
                    break
                else:
                    pieces.append(character)
                    index += 1
            tokens.append(Quoted("".join(pieces)))
        else:
            start = index
            while index < length and text[index] not in " \t\r\n()\"":
                index += 1
            tokens.append(text[start:index])
    return tokens


def parse(text):
    tokens = tokenize(text)
    stack = [[]]
    for token in tokens:
        if token == "(" and not isinstance(token, Quoted):
            stack.append([])
        elif token == ")" and not isinstance(token, Quoted):
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(token)
    if len(stack) != 1:
        raise ValueError("unbalanced parentheses")
    if len(stack[0]) != 1:
        raise ValueError("expected one top-level expression")
    return stack[0][0]


def quote(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return '"' + escaped + '"'


def atom_text(atom):
    if isinstance(atom, Quoted):
        return quote(atom)
    if isinstance(atom, float):
        text = ("%.6f" % atom).rstrip("0").rstrip(".")
        return "0" if text in ("-0", "") else text
    return str(atom)


def is_short(node):
    return all(not isinstance(item, list) for item in node)


def dump(node, indent=0):
    """Write a node with one sub-list per line; lists of atoms stay on one line."""
    if not isinstance(node, list):
        return atom_text(node)
    if is_short(node):
        return "(" + " ".join(atom_text(item) for item in node) + ")"
    lines = []
    head = []
    rest_index = 0
    for rest_index, item in enumerate(node):
        if isinstance(item, list):
            break
        head.append(atom_text(item))
    else:
        rest_index = len(node)
    lines.append("(" + " ".join(head))
    for item in node[rest_index:]:
        lines.append("\t" * (indent + 1) + dump(item, indent + 1))
    lines.append("\t" * indent + ")")
    return "\n".join(lines)


# ---------------------------------------------------------------- tree helpers

def head(node):
    return node[0] if isinstance(node, list) and node else None


def children(node, name):
    return [item for item in node if isinstance(item, list) and item and item[0] == name]


def child(node, name):
    found = children(node, name)
    return found[0] if found else None


def property_value(symbol, name):
    for item in children(symbol, "property"):
        if item[1] == name:
            return item[2]
    return None
