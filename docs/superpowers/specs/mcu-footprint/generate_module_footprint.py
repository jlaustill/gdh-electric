#!/usr/bin/env python3
"""Generate the KiCad 9 footprint and symbol for the mcu-stm32h725 module's own holes.

Usage:
    python3 -I generate_module_footprint.py [--kicad-directory DIR]

The default directory is modules/mcu-stm32h725/v0.0.1/kicad/. build_kicad_library.py passes its own output
directory. The written files are then the source of truth; this script stays their provenance and check.
Do not re-run it into kicad/ after hand edits to the module footprint or symbol: it overwrites both.

Reads, relative to this script:
- ../2026-12-05-mcu-footprint-design.md, the section 8 pin map table (parsed by check_pinmap.parse_pin_map);
- fit-test.scad: pitch, row x, board size, signal_y() and both rail-y functions, the hole loops in plate(),
  and the top markings this footprint copies to the silkscreen.

Writes, under the KiCad directory (default modules/mcu-stm32h725/v0.0.1/kicad/):
- gdh-mcu-stm32h725.pretty/GDH_MCU_STM32H725_Module.kicad_mod (the whole file);
- gdh-mcu-stm32h725.kicad_sym: inserts or replaces only the GDH_MCU_STM32H725_Module symbol and leaves the
  rest of the library as it is.

Coordinates. The footprint doc and fit-test.scad use y up: the origin is the module center (the rail center),
x runs across the breadboards, y along the rail, the USB-C sits at +y and position 1 at -y. KiCad footprints
use y down, so footprint y = -document y; x is unchanged (L, the -x side, stays on the left).

Pad numbers (also the symbol pin numbers):
- signal holes: <side>-<row>-<position>, from the section 8 table: L-outer-1 ... L-outer-28, L-inner-*,
  R-inner-*, R-outer-*;
- rail holes: <group>-<net>-<index>: in-line-VIN-1..3, in-line-rail-GND-1..3, half-pitch-VIN-1..3,
  half-pitch-rail-GND-1..3. The index rises with document y. "in line" is the -y group (in line with signal
  positions 1-3), "half pitch" the +y group (USB-C end), as the section 2 silkscreen names them. The rail-GND
  holes are not module GND: two MOSFETs block that leg (footprint doc section 6, decision D2), so their symbol
  pins are named RAIL_GND.

Every pad position is cross-checked against the values read or derived from fit-test.scad and against the
section 8 table, before and after writing. Any mismatch prints FAIL and exits with status 1. Exit status 0
means every check passed and both files were written.
"""

import argparse
import ast
import importlib.util
import operator
import pathlib
import re
import sys

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
DOCUMENT_PATH = SCRIPT_DIRECTORY.parent / "2026-12-05-mcu-footprint-design.md"
# Carrier projects place the module symbol too, and their ${KIPRJMOD} is another folder, so the module symbol's
# Datasheet is the footprint doc on GitHub (main branch), not a path.
GITHUB_BLOB_PREFIX = "https://github.com/jlaustill/gdh-electric/blob/main/"
SCAD_PATH = SCRIPT_DIRECTORY / "fit-test.scad"
CHECK_PINMAP_PATH = SCRIPT_DIRECTORY / "check_pinmap.py"
MODULE_VERSION_DIRECTORY = REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1"
KICAD_DIRECTORY = MODULE_VERSION_DIRECTORY / "kicad"
LIBRARY_NAME = "gdh-mcu-stm32h725"
MODULE_NAME = "GDH_MCU_STM32H725_Module"

FOOTPRINT_FORMAT_VERSION = "20241229"
SYMBOL_FORMAT_VERSION = "20241209"
DRILL_MILLIMETERS = 1.0
PAD_DIAMETER_MILLIMETERS = 1.7
EXPECTED_BOARD_WIDTH_MILLIMETERS = 55.88   # 2.2", footprint doc section 2
EXPECTED_BOARD_LENGTH_MILLIMETERS = 71.12  # 2.8"
EXPECTED_SIGNAL_HOLES = 112
EXPECTED_RAIL_HOLES = 12
TABLE_TOLERANCE_MILLIMETERS = 0.005        # the section 8 table gives two decimals
WRITTEN_TOLERANCE_MILLIMETERS = 0.0005     # the files carry four decimals
ROW_ORDER = [("L", "outer"), ("L", "inner"), ("R", "inner"), ("R", "outer")]
ROW_UNIT_NAMES = {("L", "outer"): "Left outer row", ("L", "inner"): "Left inner row",
                  ("R", "inner"): "Right inner row", ("R", "outer"): "Right outer row"}
RAIL_GROUPS = [("in-line", "in_line_rail_y"), ("half-pitch", "half_pitch_rail_y")]
RAIL_NETS = {"VIN": ("VIN", "VIN"), "GND": ("rail-GND", "RAIL_GND")}  # scad label -> (pad part, pin name)


class GenerationError(Exception):
    """The inputs are not in the form this script understands."""


# ---------------------------------------------------------------- inputs

def load_check_pinmap():
    """check_pinmap.py by file path: `python3 -I` leaves this script's directory off sys.path."""
    sys.dont_write_bytecode = True  # leave no __pycache__ beside the committed scripts
    module_specification = importlib.util.spec_from_file_location("check_pinmap", CHECK_PINMAP_PATH)
    module = importlib.util.module_from_spec(module_specification)
    module_specification.loader.exec_module(module)
    return module


OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def evaluate_scad_expression(expression, variables, functions):
    """Evaluate an OpenSCAD arithmetic expression: numbers, names, + - * /, parentheses and one-argument calls
    to functions defined in the scad file. The text is parsed, never executed."""
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError as error:
        raise GenerationError(f"fit-test.scad: cannot read expression {expression!r}") from error
    return evaluate_scad_node(tree.body, variables, functions, expression)


def evaluate_scad_node(node, variables, functions, expression):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.Name):
        if node.id not in variables:
            raise GenerationError(f"fit-test.scad: unknown name {node.id!r} in {expression!r}")
        return variables[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = evaluate_scad_node(node.operand, variables, functions, expression)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](evaluate_scad_node(node.left, variables, functions, expression),
                                        evaluate_scad_node(node.right, variables, functions, expression))
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in functions
            and len(node.args) == 1 and not node.keywords):
        parameter, body = functions[node.func.id]
        argument = evaluate_scad_node(node.args[0], variables, functions, expression)
        return evaluate_scad_expression(body, {**variables, parameter: argument}, functions)
    raise GenerationError(f"fit-test.scad: unsupported expression {expression!r}")


def strip_scad_comments(text):
    return re.sub(r"//[^\n]*", "", text)


def read_scad(scad_text):
    """Top-level assignments and one-argument functions, evaluated."""
    text = strip_scad_comments(scad_text)
    functions = {name: (parameter, body.strip()) for name, parameter, body in re.findall(
        r"^\s*function\s+([a-z_]+)\s*\(\s*([a-z_]+)\s*\)\s*=\s*([^;]+);", text, re.MULTILINE)}
    for required in ("signal_y", "in_line_rail_y", "half_pitch_rail_y"):
        if required not in functions:
            raise GenerationError(f"fit-test.scad: function {required}() not found")
    variables = {}
    for name, expression in re.findall(r"^([a-z_]+)\s*=\s*([^;]+);", text, re.MULTILINE):
        variables[name] = evaluate_scad_expression(expression, variables, functions)
    for required in ("pitch", "pins_per_row", "outer_row_x", "inner_row_x", "board_width", "board_length",
                     "rail_pins_per_net"):
        if required not in variables:
            raise GenerationError(f"fit-test.scad: assignment {required} not found")
    return variables, functions


def scad_module_body(text, module_name):
    match = re.search(r"^module " + module_name + r"\(\)\s*\{(.*?)^\}", text, re.MULTILINE | re.DOTALL)
    if match is None:
        raise GenerationError(f"fit-test.scad: module {module_name}() not found")
    return match.group(1)


def read_scad_holes(scad_text, variables, functions):
    """Every hole_at() position that plate() drills, in document coordinates."""
    body = scad_module_body(strip_scad_comments(scad_text), "plate")
    loops = re.findall(r"for \(index = \[([^:\]]+):([^\]]+)\], side = \[-1, 1\]\) \{([^{}]*)\}", body)
    if len(loops) != 2:
        raise GenerationError(f"fit-test.scad: plate() should hold 2 hole loops, found {len(loops)}")
    holes = []
    for first_text, last_text, loop_body in loops:
        calls = re.findall(r"hole_at\(([^,]+),\s*([^;]+)\);", loop_body)
        if len(calls) != 2:
            raise GenerationError(f"fit-test.scad: each hole loop should call hole_at() twice: {loop_body!r}")
        first = evaluate_scad_expression(first_text, variables, functions)
        last = evaluate_scad_expression(last_text, variables, functions)
        for index in range(int(first), int(last) + 1):
            for side in (-1, 1):
                scope = {**variables, "index": float(index), "side": float(side)}
                for x_text, y_text in calls:
                    holes.append((evaluate_scad_expression(x_text, scope, functions),
                                  evaluate_scad_expression(y_text, scope, functions)))
    return holes


def read_scad_markings(scad_text, variables, functions):
    """The fit-test top markings that this footprint repeats on the silkscreen."""
    body = scad_module_body(strip_scad_comments(scad_text), "top_markings")
    markings = {"texts": [], "row_one_dots": []}
    label_loop = re.search(r"for \(label_y = \[([^\]]+)\]\)", body)
    if label_loop is None:
        raise GenerationError("fit-test.scad: the VIN / GND label loop was not found")
    label_ys = [evaluate_scad_expression(item, variables, functions) for item in label_loop.group(1).split(",")]
    for x_text, y_text, value, size_text in re.findall(
            r'translate\(\[([^,\]]+),\s*([^\]]+)\]\)\s*text\("([^"]+)",\s*size\s*=\s*([\d.]+)', body):
        size = float(size_text)
        x = evaluate_scad_expression(x_text, variables, functions)
        if y_text.strip() == "label_y":
            for label_y in label_ys:
                markings["texts"].append((value, x, label_y, size))
        elif value in ("in line", "half pitch"):
            markings["texts"].append((value, x, evaluate_scad_expression(y_text, variables, functions), size))
    dot = re.search(r"for \(side = \[-1, 1\]\)\s*translate\(\[side \* \(([^)]+)\),\s*([^\]]+)\]\)\s*"
                    r"circle\(d = ([\d.]+)\)", body)
    if dot is None:
        raise GenerationError("fit-test.scad: the row 1 marks were not found")
    dot_x = evaluate_scad_expression(dot.group(1), variables, functions)
    dot_y = evaluate_scad_expression(dot.group(2), variables, functions)
    for side in (-1, 1):
        markings["row_one_dots"].append((side * dot_x, dot_y, float(dot.group(3))))
    found = sorted({value for value, _, _, _ in markings["texts"]})
    if found != ["GND", "VIN", "half pitch", "in line"]:
        raise GenerationError(f"fit-test.scad: unexpected marking texts {found}")
    return markings


# ---------------------------------------------------------------- pads

def kicad_y_from_document_y(document_y):
    return -document_y


def document_y_from_kicad_y(kicad_y):
    return -kicad_y


def close(first, second, tolerance):
    return abs(first - second) <= tolerance


def build_pads(pin_map, variables, functions, markings, report):
    """Pads in document coordinates: dicts with number, x, y, pin name, unit and the source row."""
    pitch = variables["pitch"]
    row_x = {("L", "outer"): -variables["outer_row_x"], ("L", "inner"): -variables["inner_row_x"],
             ("R", "inner"): variables["inner_row_x"], ("R", "outer"): variables["outer_row_x"]}
    pads = []
    table_mismatches = []
    for row in pin_map:
        key = (row["side"], row["row"])
        if key not in row_x:
            raise GenerationError(f"section 8: unknown side/row {key}")
        x = row_x[key]
        y = evaluate_scad_expression(f"signal_y({row['position'] - 1})", variables, functions)
        if not (close(row["x"], x, TABLE_TOLERANCE_MILLIMETERS) and close(row["y"], y, TABLE_TOLERANCE_MILLIMETERS)):
            table_mismatches.append(f"{row['side']}-{row['row']}-{row['position']}: table ({row['x']}, {row['y']}) "
                                    f"scad ({x:.4f}, {y:.4f})")
        pads.append({"number": f"{row['side']}-{row['row']}-{row['position']}", "x": x, "y": y,
                     "name": row["signal"], "unit": ROW_ORDER.index(key) + 1, "table": (row["x"], row["y"])})
    shown = table_mismatches[:5] + ([f"... and {len(table_mismatches) - 5} more"] if len(table_mismatches) > 5 else [])
    report.check(not table_mismatches, "section 8 x/y equal fit-test.scad row x and signal_y(position - 1) for all "
                 f"{len(pin_map)} signal holes (mismatches: {shown or 'none'})")

    net_side = {}
    for value, x, _, _ in markings["texts"]:
        if value in RAIL_NETS:
            net_side.setdefault(value, set()).add(-1 if x < 0 else 1)
    report.check(net_side.get("VIN") == {-1} and net_side.get("GND") == {1},
                 f"fit-test.scad labels put VIN on the -x rail row and GND on the +x rail row ({net_side})")
    for group, function_name in RAIL_GROUPS:
        ys = sorted(evaluate_scad_expression(f"{function_name}({index})", variables, functions)
                    for index in range(int(variables["rail_pins_per_net"])))
        for net, (pad_part, pin_name) in RAIL_NETS.items():
            side = min(net_side[net])
            for index, y in enumerate(ys):
                pads.append({"number": f"{group}-{pad_part}-{index + 1}", "x": side * pitch / 2, "y": y,
                             "name": pin_name, "unit": len(ROW_ORDER) + 1, "table": None})
    return pads


def check_geometry(pin_map, pads, scad_holes, variables, functions, check_pinmap, report):
    pitch = variables["pitch"]
    report.check(close(pitch, check_pinmap.PITCH_MILLIMETERS, 1e-9) and close(pitch, 2.54, 1e-9),
                 f"pitch: fit-test.scad {pitch} = check_pinmap.py {check_pinmap.PITCH_MILLIMETERS} = 2.54 mm")
    report.check(int(variables["pins_per_row"]) == check_pinmap.POSITIONS_PER_ROW == 28,
                 f"positions per row: fit-test.scad {int(variables['pins_per_row'])} = check_pinmap.py "
                 f"{check_pinmap.POSITIONS_PER_ROW} = 28")
    scad_row_x = {("L", "outer"): -variables["outer_row_x"], ("L", "inner"): -variables["inner_row_x"],
                  ("R", "inner"): variables["inner_row_x"], ("R", "outer"): variables["outer_row_x"]}
    report.check(all(close(scad_row_x[key], check_pinmap.ROW_X_MILLIMETERS[key], TABLE_TOLERANCE_MILLIMETERS)
                     for key in ROW_ORDER),
                 "row x: fit-test.scad outer_row_x / inner_row_x = check_pinmap.py ROW_X_MILLIMETERS "
                 f"({', '.join(f'{side} {row} {scad_row_x[(side, row)]:.2f}' for side, row in ROW_ORDER)})")
    report.check(close(variables["outer_row_x"], 10.5 * pitch, 1e-9) and close(variables["inner_row_x"],
                                                                                9.5 * pitch, 1e-9),
                 "row x on the 0.1\" grid from the rail center: outer 10.5 pitch, inner 9.5 pitch")
    report.check(close(variables["board_width"], EXPECTED_BOARD_WIDTH_MILLIMETERS, 1e-9)
                 and close(variables["board_length"], EXPECTED_BOARD_LENGTH_MILLIMETERS, 1e-9),
                 f"board: fit-test.scad {variables['board_width']:.2f} x {variables['board_length']:.2f} mm = "
                 f"{EXPECTED_BOARD_WIDTH_MILLIMETERS} x {EXPECTED_BOARD_LENGTH_MILLIMETERS} mm")
    signal_ys = [evaluate_scad_expression(f"signal_y({index})", variables, functions) for index in range(28)]
    report.check(all(close(signal_ys[index], (index + 1 - 14.5) * pitch, 1e-9) for index in range(28)),
                 f"signal_y(index) = (position - 14.5) x pitch, section 8 convention "
                 f"(position 1 y = {signal_ys[0]:.2f}, position 28 y = {signal_ys[27]:.2f})")
    keys = [(row["side"], row["row"], row["position"]) for row in pin_map]
    complete = sorted(keys) == sorted((side, row, position) for side, row in ROW_ORDER for position in range(1, 29))
    report.check(len(pin_map) == EXPECTED_SIGNAL_HOLES and complete,
                 f"section 8 table: {len(pin_map)} rows, each side/row/position 1-28 exactly once")

    in_line = [pad for pad in pads if pad["number"].startswith("in-line-")]
    half_pitch = [pad for pad in pads if pad["number"].startswith("half-pitch-")]
    in_line_ys = sorted({round(pad["y"], 4) for pad in in_line})
    half_pitch_ys = sorted({round(pad["y"], 4) for pad in half_pitch})
    report.check(in_line_ys == [round(value, 4) for value in signal_ys[:3]],
                 f"in line rail y = signal positions 1-3 (section 2): {in_line_ys}")
    offsets = [((value - signal_ys[0]) / pitch) % 1 for value in half_pitch_ys]
    report.check(all(close(offset, 0.5, 1e-6) for offset in offsets) and all(value > 0 for value in half_pitch_ys),
                 f"half pitch rail y: half a pitch off the signal grid, at the +y (USB-C) end: {half_pitch_ys}")
    rail_xs = sorted({round(pad["x"], 4) for pad in in_line + half_pitch})
    report.check(rail_xs == [round(-pitch / 2, 4), round(pitch / 2, 4)],
                 f"rail x = +-pitch / 2 = +-1.27 mm, the rail's two rows (section 2): {rail_xs}")
    report.check(len(in_line) == len(half_pitch) == EXPECTED_RAIL_HOLES // 2,
                 f"rail holes: {len(in_line)} in line + {len(half_pitch)} half pitch (3 VIN + 3 rail GND each)")

    numbers = [pad["number"] for pad in pads]
    report.check(len(numbers) == len(set(numbers)) == EXPECTED_SIGNAL_HOLES + EXPECTED_RAIL_HOLES,
                 f"pad numbers: {len(numbers)} pads, {len(set(numbers))} unique")
    generated = sorted((round(pad["x"], 4), round(pad["y"], 4)) for pad in pads)
    drilled = sorted((round(x, 4), round(y, 4)) for x, y in scad_holes)
    report.check(generated == drilled and len(set(drilled)) == len(drilled),
                 f"pad positions = the {len(drilled)} holes fit-test.scad plate() drills "
                 f"({len(set(generated) ^ set(drilled))} differ)")
    outer_edge = variables["outer_row_x"] + PAD_DIAMETER_MILLIMETERS / 2
    end_edge = max(abs(pad["y"]) for pad in pads) + PAD_DIAMETER_MILLIMETERS / 2
    report.check(outer_edge < variables["board_width"] / 2 and end_edge < variables["board_length"] / 2,
                 f"{PAD_DIAMETER_MILLIMETERS} mm pads inside the board edge: x {outer_edge:.2f} < "
                 f"{variables['board_width'] / 2:.2f}, y {end_edge:.2f} < {variables['board_length'] / 2:.2f}")


# ---------------------------------------------------------------- s-expression writer and reader

class Quoted(str):
    """A string written with quotes."""


def format_number(value):
    text = f"{round(float(value), 4):.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def atom_text(atom):
    if isinstance(atom, Quoted):
        return '"' + atom.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(atom, (int, float)):
        return format_number(atom)
    return str(atom)


def dump(node, indent=0):
    if all(not isinstance(item, list) for item in node):
        return "(" + " ".join(atom_text(item) for item in node) + ")"
    head = []
    for item in node:
        if isinstance(item, list):
            break
        head.append(atom_text(item))
    lines = ["(" + " ".join(head)]
    for item in node[len(head):]:
        lines.append("\t" * (indent + 1) + (dump(item, indent + 1) if isinstance(item, list) else atom_text(item)))
    lines.append("\t" * indent + ")")
    return "\n".join(lines)


def parse_sexpression(text):
    tokens = re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()"]+', text)
    stack = [[]]
    for token in tokens:
        if token == "(":
            stack.append([])
        elif token == ")":
            if len(stack) < 2:
                raise GenerationError("unbalanced parentheses")
            node = stack.pop()
            stack[-1].append(node)
        elif token.startswith('"'):
            stack[-1].append(Quoted(re.sub(r"\\(.)", r"\1", token[1:-1])))
        else:
            stack[-1].append(token)
    if len(stack) != 1 or len(stack[0]) != 1:
        raise GenerationError("expected one balanced top-level expression")
    return stack[0][0]


def children(node, name):
    return [item for item in node if isinstance(item, list) and item and item[0] == name]


def child(node, name):
    found = children(node, name)
    return found[0] if found else None


# ---------------------------------------------------------------- footprint

def font_effects(size, thickness, justify=None):
    effects = ["effects", ["font", ["size", size, size], ["thickness", thickness]]]
    if justify:
        effects.append(["justify", justify])
    return effects


def footprint_property(name, value, x, y, layer, hidden=False):
    node = ["property", Quoted(name), Quoted(value), ["at", x, y, 0], ["layer", Quoted(layer)]]
    if hidden:
        node.append(["hide", "yes"])
    node.append(font_effects(1, 0.15))
    return node


def footprint_rectangle(half_width, half_length, layer, width):
    return ["fp_rect", ["start", -half_width, -half_length], ["end", half_width, half_length],
            ["stroke", ["width", width], ["type", "solid"]], ["fill", "no"], ["layer", Quoted(layer)]]


def footprint_text(value, x, y, layer, size, thickness):
    return ["fp_text", "user", Quoted(value), ["at", x, y, 0], ["layer", Quoted(layer)],
            font_effects(size, thickness)]


def footprint_tree(pads, variables, markings):
    half_width = variables["board_width"] / 2
    half_length = variables["board_length"] / 2
    description = (f"GDH Electric mcu-stm32h725 v0.0.1 module holes: 4 signal rows of 28 (x = +-24.13 and +-26.67 mm) "
                   f"and a VIN / rail GND group of 3 + 3 at each end (in line at -y, half pitch at +y, x = +-1.27 mm); "
                   f"plated, drill {format_number(DRILL_MILLIMETERS)} mm, pad {format_number(PAD_DIAMETER_MILLIMETERS)}"
                   f" mm. Board outline {format_number(variables['board_width'])} x "
                   f"{format_number(variables['board_length'])} mm on F.Fab (not Edge.Cuts, so a carrier is not cut); "
                   f"no courtyard, so parts under the module on a carrier, or on the module's own board, raise no "
                   f"courtyard overlap. "
                   f"Pad numbers <side>-<row>-<position> and <group>-<net>-<index>. Generated by "
                   f"docs/superpowers/specs/mcu-footprint/generate_module_footprint.py")
    tree = ["footprint", Quoted(MODULE_NAME),
            ["version", FOOTPRINT_FORMAT_VERSION],
            ["generator", Quoted("generate_module_footprint")],
            ["generator_version", Quoted("9.0")],
            ["layer", Quoted("F.Cu")],
            ["descr", Quoted(description)],
            ["tags", Quoted("GDH module breadboard mcu-stm32h725")],
            footprint_property("Reference", "REF**", 0, kicad_y_from_document_y(-half_length - 1.5), "F.SilkS"),
            footprint_property("Value", MODULE_NAME, 0, kicad_y_from_document_y(half_length + 1.5), "F.Fab"),
            footprint_property("Datasheet", "", 0, 0, "F.Fab", hidden=True),
            footprint_property("Description", description, 0, 0, "F.Fab", hidden=True),
            ["attr", "through_hole"],
            footprint_rectangle(half_width, half_length, "F.Fab", 0.1),
            footprint_text("${REFERENCE}", 0, 0, "F.Fab", 1.5, 0.22),
            footprint_text("USB-C end", 0, kicad_y_from_document_y(half_length - 1.0), "F.Fab", 1, 0.15)]
    for value, x, y, size in markings["texts"]:
        tree.append(footprint_text(value, x, kicad_y_from_document_y(y), "F.SilkS", size, round(size * 0.15, 3)))
    for x, y, diameter in markings["row_one_dots"]:
        tree.append(["fp_circle", ["center", x, kicad_y_from_document_y(y)],
                     ["end", x + diameter / 2, kicad_y_from_document_y(y)],
                     ["stroke", ["width", 0.12], ["type", "solid"]], ["fill", "yes"], ["layer", Quoted("F.SilkS")]])
    for pad in pads:
        tree.append(["pad", Quoted(pad["number"]), "thru_hole", "circle", ["at", pad["x"], kicad_y_from_document_y(pad["y"])],
                     ["size", PAD_DIAMETER_MILLIMETERS, PAD_DIAMETER_MILLIMETERS], ["drill", DRILL_MILLIMETERS],
                     ["layers", Quoted("*.Cu"), Quoted("*.Mask")], ["remove_unused_layers", "no"]])
    tree.append(["embedded_fonts", "no"])
    return tree


# ---------------------------------------------------------------- symbol

PIN_LENGTH = 10.16           # long enough to show a pad number such as L-outer-23
RAIL_PIN_LENGTH = 20.32      # long enough for half-pitch-rail-GND-3
BOX_HALF_WIDTH = 6.35       # a row unit: pin names on one side only
RAIL_BOX_HALF_WIDTH = 10.16  # the rail unit: VIN names on the left, RAIL_GND names on the right
GRID = 1.27


def symbol_effects(size=1.27, hidden=False, justify=None):
    effects = ["effects", ["font", ["size", size, size]]]
    if justify:
        effects.append(["justify", justify])
    if hidden:
        effects.append(["hide", "yes"])
    return effects


def symbol_property(name, value, x, y, hidden=True, justify=None):
    return ["property", Quoted(name), Quoted(value), ["at", x, y, 0], symbol_effects(hidden=hidden, justify=justify)]


def symbol_pin(pad, x, y, angle, length):
    return ["pin", "passive", "line", ["at", x, y, angle], ["length", length],
            ["name", Quoted(pad["name"]), symbol_effects()],
            ["number", Quoted(pad["number"]), symbol_effects(1.0)]]


def box_top(rows):
    return round((rows + 1) * 2.54 / 2 / GRID) * GRID


def symbol_unit(unit_number, unit_name, left_pads, right_pads, half_width=BOX_HALF_WIDTH, pin_length=PIN_LENGTH):
    rows = max(len(left_pads), len(right_pads))
    top = box_top(rows)
    unit = ["symbol", Quoted(f"{MODULE_NAME}_{unit_number}_1"),
            ["unit_name", Quoted(unit_name)],
            ["rectangle", ["start", -half_width, top], ["end", half_width, -top],
             ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]]
    for index, pad in enumerate(left_pads):
        if pad is not None:
            unit.append(symbol_pin(pad, -half_width - pin_length, top - 2.54 * (index + 1), 0, pin_length))
    for index, pad in enumerate(right_pads):
        if pad is not None:
            unit.append(symbol_pin(pad, half_width + pin_length, top - 2.54 * (index + 1), 180, pin_length))
    return unit


def symbol_tree(pads):
    datasheet = GITHUB_BLOB_PREFIX + DOCUMENT_PATH.relative_to(REPOSITORY_ROOT).as_posix()
    description = ("GDH Electric mcu-stm32h725 v0.0.1 module, as a carrier board lands it: 112 signal holes in four "
                   "rows of 28 and the VIN / rail GND holes at both ends. Units: left outer, left inner, right inner, "
                   "right outer row (position 1 at the top, the in line end), rail. Pin number = footprint pad number")
    top = box_top(28)
    symbol = ["symbol", Quoted(MODULE_NAME),
              ["pin_names", ["offset", 1.016]],
              ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
              symbol_property("Reference", "A", -BOX_HALF_WIDTH, top + GRID, hidden=False, justify="left"),
              symbol_property("Value", MODULE_NAME, -BOX_HALF_WIDTH, top + 2 * GRID + GRID, hidden=False,
                              justify="left"),
              symbol_property("Footprint", f"{LIBRARY_NAME}:{MODULE_NAME}", 0, 0),
              symbol_property("Datasheet", datasheet, 0, 0),
              symbol_property("Description", description, 0, 0),
              symbol_property("Manufacturer", "GDH Electric", 0, 0),
              symbol_property("Manufacturer Part", "mcu-stm32h725 v0.0.1", 0, 0),
              symbol_property("LCSC", "", 0, 0)]
    for unit_number, key in enumerate(ROW_ORDER, start=1):
        row_pads = sorted((pad for pad in pads if pad["unit"] == unit_number), key=lambda pad: pad["y"])
        if key[0] == "L":
            symbol.append(symbol_unit(unit_number, ROW_UNIT_NAMES[key], row_pads, []))
        else:
            symbol.append(symbol_unit(unit_number, ROW_UNIT_NAMES[key], [], row_pads))
    rail_unit = len(ROW_ORDER) + 1
    left, right = [], []
    for group, _ in RAIL_GROUPS:
        if left:
            left.append(None)
            right.append(None)
        group_pads = [pad for pad in pads if pad["unit"] == rail_unit and pad["number"].startswith(group + "-")]
        left.extend(sorted((pad for pad in group_pads if pad["x"] < 0), key=lambda pad: pad["y"]))
        right.extend(sorted((pad for pad in group_pads if pad["x"] > 0), key=lambda pad: pad["y"]))
    symbol.append(symbol_unit(rail_unit, "Rail (VIN, rail GND)", left, right, RAIL_BOX_HALF_WIDTH, RAIL_PIN_LENGTH))
    symbol.append(["embedded_fonts", "no"])
    return symbol


def find_top_level_symbol(text, name):
    """(start, end) of the library's top-level (symbol "<name>" ...) block, or None. String-aware."""
    opening = f'(symbol "{name}"'
    depth = 0
    in_string = False
    block_start = None
    index = 0
    while index < len(text):
        character = text[index]
        if in_string:
            if character == "\\":
                index += 1
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character == "(":
            depth += 1
            if depth == 2 and block_start is None and text.startswith(opening, index):
                block_start = index
        elif character == ")":
            if depth == 2 and block_start is not None:
                return block_start, index + 1
            depth -= 1
        index += 1
    return None


def footprint_path(kicad_directory):
    return kicad_directory / (LIBRARY_NAME + ".pretty") / (MODULE_NAME + ".kicad_mod")


def symbol_library_path(kicad_directory):
    return kicad_directory / (LIBRARY_NAME + ".kicad_sym")


def display_path(path):
    try:
        return str(path.resolve().relative_to(REPOSITORY_ROOT))
    except ValueError:
        return str(path)


def write_symbol(symbol, library_path):
    block = dump(symbol, indent=1)
    if library_path.exists():
        text = library_path.read_text(encoding="utf-8")
    else:
        text = (f'(kicad_symbol_lib\n\t(version {SYMBOL_FORMAT_VERSION})\n\t(generator "generate_module_footprint")\n'
                f'\t(generator_version "9.0")\n)\n')
    span = find_top_level_symbol(text, MODULE_NAME)
    if span is not None:
        text = text[:span[0]] + block + text[span[1]:]
    else:
        body = text.rstrip()
        if not body.endswith(")"):
            raise GenerationError(f"{library_path}: does not end with ')'")
        text = body[:-1].rstrip() + "\n\t" + block + "\n)\n"
    library_path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- verification of the written files

def verify_written_footprint(pads, scad_holes, report, written_path):
    tree = parse_sexpression(written_path.read_text(encoding="utf-8"))
    written = {}
    duplicates = []
    for node in children(tree, "pad"):
        number = node[1]
        if number in written:
            duplicates.append(number)
        at = child(node, "at")
        written[number] = {"x": float(at[1]), "y": document_y_from_kicad_y(float(at[2])),
                           "kind": (node[2], node[3]), "size": tuple(float(value) for value in child(node, "size")[1:3]),
                           "drill": float(child(node, "drill")[1]), "layers": list(child(node, "layers")[1:])}
    expected = {pad["number"]: pad for pad in pads}
    report.check(not duplicates and sorted(written) == sorted(expected),
                 f"written footprint: {len(written)} pads, names match the generated set "
                 f"(duplicates: {duplicates or 'none'})")
    position_errors = [number for number, pad in expected.items() if number in written and not (
        close(written[number]["x"], pad["x"], WRITTEN_TOLERANCE_MILLIMETERS)
        and close(written[number]["y"], pad["y"], WRITTEN_TOLERANCE_MILLIMETERS))]
    table_errors = [number for number, pad in expected.items() if pad["table"] and number in written and not (
        close(written[number]["x"], pad["table"][0], TABLE_TOLERANCE_MILLIMETERS)
        and close(written[number]["y"], pad["table"][1], TABLE_TOLERANCE_MILLIMETERS))]
    report.check(not position_errors, f"written footprint, y flipped back (document y = -footprint y): every pad at "
                 f"its fit-test.scad position (errors: {position_errors or 'none'})")
    report.check(not table_errors, f"written footprint: every signal pad at its section 8 table x/y "
                 f"(errors: {table_errors or 'none'})")
    written_positions = sorted((round(pad["x"], 3), round(pad["y"], 3)) for pad in written.values())
    drilled = sorted((round(x, 3), round(y, 3)) for x, y in scad_holes)
    report.check(written_positions == drilled, "written footprint positions = fit-test.scad plate() holes")
    form_errors = [number for number, pad in written.items()
                   if pad["kind"] != ("thru_hole", "circle") or pad["drill"] != DRILL_MILLIMETERS
                   or pad["size"] != (PAD_DIAMETER_MILLIMETERS, PAD_DIAMETER_MILLIMETERS)
                   or pad["layers"] != ["*.Cu", "*.Mask"]]
    report.check(not form_errors, f"written footprint: every pad plated through, round {PAD_DIAMETER_MILLIMETERS} mm, "
                 f"drill {DRILL_MILLIMETERS} mm (errors: {form_errors or 'none'})")
    side_errors = [number for number, pad in written.items()
                   if (number.startswith("L-") and pad["x"] >= 0) or (number.startswith("R-") and pad["x"] <= 0)]
    report.check(not side_errors, f"L pads on the -x (left) side, R pads on the +x side (errors: {side_errors or 'none'})")
    position_one = written["L-outer-1"]
    half_pitch_ys = [pad["y"] for number, pad in written.items() if number.startswith("half-pitch-")]
    report.check(kicad_y_from_document_y(position_one["y"]) > 0
                 and all(kicad_y_from_document_y(value) < 0 for value in half_pitch_ys),
                 "in KiCad (y down) position 1 sits at the bottom and the half pitch group (USB-C end) at the top")
    outline = [node for node in children(tree, "fp_rect") if child(node, "layer")[1] == "F.Fab"]
    forbidden = [node[0] for node in tree if isinstance(node, list) and child(node, "layer") is not None
                 and child(node, "layer")[1] in ("Edge.Cuts", "F.CrtYd", "B.CrtYd")]
    report.check(len(outline) == 1 and not forbidden,
                 "board outline on F.Fab; nothing on Edge.Cuts (would cut a carrier) or a courtyard layer")
    return len(written)


def verify_written_symbol(pads, report, library_path):
    text = library_path.read_text(encoding="utf-8")
    occurrences = text.count(f'(symbol "{MODULE_NAME}"')
    span = find_top_level_symbol(text, MODULE_NAME)
    report.check(span is not None and occurrences == 1,
                 f"symbol library holds the {MODULE_NAME} symbol exactly once ({occurrences} found)")
    if span is None:
        return
    symbol = parse_sexpression(text[span[0]:span[1]])
    pins = {}
    duplicates = []
    for unit in children(symbol, "symbol"):
        for pin in children(unit, "pin"):
            number = child(pin, "number")[1]
            if number in pins:
                duplicates.append(number)
            pins[number] = child(pin, "name")[1]
    expected = {pad["number"]: pad["name"] for pad in pads}
    report.check(not duplicates and sorted(pins) == sorted(expected),
                 f"symbol: {len(pins)} pins, pin numbers = footprint pad numbers (duplicates: {duplicates or 'none'})")
    name_errors = [number for number, name in expected.items() if pins.get(number) != name]
    report.check(not name_errors, f"symbol: every pin named after its section 8 signal or rail net "
                 f"(errors: {name_errors or 'none'})")
    units = sorted(unit[1] for unit in children(symbol, "symbol"))
    report.check(len(units) == len(ROW_ORDER) + 1, f"symbol: {len(units)} units ({', '.join(units)})")


# ---------------------------------------------------------------- main

def main():
    parser = argparse.ArgumentParser(description="Generate the mcu-stm32h725 module-holes footprint and symbol.")
    parser.add_argument("--kicad-directory", type=pathlib.Path, default=KICAD_DIRECTORY,
                        help="directory holding gdh-mcu-stm32h725.kicad_sym and .pretty/ (default: %(default)s)")
    arguments = parser.parse_args()
    written_footprint = footprint_path(arguments.kicad_directory)
    library_path = symbol_library_path(arguments.kicad_directory)
    check_pinmap = load_check_pinmap()
    report = check_pinmap.Report()
    try:
        scad_text = SCAD_PATH.read_text(encoding="utf-8")
        variables, functions = read_scad(scad_text)
        scad_holes = read_scad_holes(scad_text, variables, functions)
        markings = read_scad_markings(scad_text, variables, functions)
        pin_map = check_pinmap.parse_pin_map(DOCUMENT_PATH.read_text(encoding="utf-8"))
        pads = build_pads(pin_map, variables, functions, markings, report)
        check_geometry(pin_map, pads, scad_holes, variables, functions, check_pinmap, report)
        if report.failures:
            print(f"{report.failures} check(s) failed before writing; nothing written")
            return 1
        written_footprint.parent.mkdir(parents=True, exist_ok=True)
        written_footprint.write_text(dump(footprint_tree(pads, variables, markings)) + "\n", encoding="utf-8")
        write_symbol(symbol_tree(pads), library_path)
        hole_count = verify_written_footprint(pads, scad_holes, report, written_footprint)
        verify_written_symbol(pads, report, library_path)
    except GenerationError as error:
        print(f"FAIL  {error}")
        return 1
    print(f"wrote {display_path(written_footprint)} ({hole_count} holes) and the {MODULE_NAME} symbol in "
          f"{display_path(library_path)}")
    if report.failures:
        print(f"{report.failures} check(s) failed")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
