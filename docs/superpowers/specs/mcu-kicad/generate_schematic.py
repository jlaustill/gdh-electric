#!/usr/bin/python3
"""Write the mcu-stm32h725 v0.0.1 schematic (one flat sheet) from the design sources.

Sources, all read through design_sources.py: BOM.csv (designators, values, part numbers), kicad/parts.csv (symbol and
footprint per BOM row), the footprint doc section 8 pin map, and kicad/connections.csv (every other pin's net) once it
exists. The schematic is never edited by hand: change a source and run this again. Two runs give identical bytes
(UUIDs come from uuid5 over a fixed namespace). Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B generate_schematic.py [--output-directory DIR] [--designators A,B,...]
Default output: modules/mcu-stm32h725/v0.0.1/kicad/. A minimal mcu-stm32h725.kicad_pro is written only if none
exists. Stdlib only, plus the KiCad 9.0.9 bundled symbol libraries.
"""

import argparse
import copy
import math
import pathlib
import sys
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402  (also puts ../mcu-footprint on sys.path)
import build_kicad_library  # noqa: E402
import s_expression  # noqa: E402

Quoted = s_expression.Quoted
SCHEMATIC_FORMAT_VERSION = 20250114
GENERATOR_NAME = "gdh_generate_schematic"
GRID = 1.27
PAPERS = (("A1", 841.0, 594.0), ("A0", 1189.0, 841.0))  # the smallest that holds the layout is used
MARGIN = 15.24  # inside KiCad's 10 mm border and its row and column marks
TITLE_BLOCK_SIZE = (120.0, 40.0)  # KiCad's default title block, kept clear in the bottom-right corner
ITEM_GAP = 5.08
BLOCK_GAP = 7.62
BLOCK_PADDING = 3.81
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/jlaustill/gdh-electric/modules/mcu-stm32h725/v0.0.1/schematic")
FIELD_SIZE = 1.27


def stable_uuid(name):
    return Quoted(str(uuid.uuid5(NAMESPACE, name)))


def snap(value):
    return round(round(value / GRID) * GRID, 4)


# ---------------------------------------------------------------- library symbols

_project_symbols = None


def project_symbol_table():
    global _project_symbols
    if _project_symbols is None:
        tree = s_expression.parse(design_sources.PROJECT_SYMBOL_LIBRARY.read_text(encoding="utf-8"))
        _project_symbols = {str(node[1]): node for node in s_expression.children(tree, "symbol")}
    return _project_symbols


def library_symbol(identifier):
    """A standalone copy of the symbol named by a parts.csv identifier ("library:name")."""
    library, name = design_sources.split_library_identifier(identifier)
    if library == design_sources.LIBRARY_NAME:
        return copy.deepcopy(project_symbol_table()[name])
    return build_kicad_library.flatten_bundled_symbol(library, name)


def embedded_symbol(identifier):
    """The lib_symbols copy: the top-level name carries the library prefix, unit names stay as they are."""
    symbol = library_symbol(identifier)
    symbol[1] = Quoted(identifier)
    return symbol


def unit_number(unit_node, symbol_name):
    return int(str(unit_node[1])[len(symbol_name) + 1:].split("_")[0])


def symbol_units(symbol):
    """{unit number: [unit sub-symbol nodes]}; unit 0 (common graphics and pins) is added to every unit."""
    name = str(symbol[1])
    by_unit = {}
    for unit in s_expression.children(symbol, "symbol"):
        by_unit.setdefault(unit_number(unit, name), []).append(unit)
    common = by_unit.pop(0, [])
    if not by_unit:
        return {1: common}
    return {number: common + nodes for number, nodes in sorted(by_unit.items())}


def unit_pins(unit_nodes):
    """[(number, name, x, y, angle, length)] in symbol coordinates (y up)."""
    pins = []
    for node in unit_nodes:
        for pin in s_expression.children(node, "pin"):
            at = s_expression.child(pin, "at")
            length = s_expression.child(pin, "length")
            pins.append((str(s_expression.child(pin, "number")[1]), str(s_expression.child(pin, "name")[1]),
                         float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0,
                         float(length[1]) if length else 0.0))
    return pins


def unit_extent(unit_nodes):
    """(minimum x, minimum y, maximum x, maximum y) of the unit's graphics and pins, symbol coordinates (y up)."""
    xs, ys = [], []

    def add(x, y):
        xs.append(float(x))
        ys.append(float(y))

    for node in unit_nodes:
        for item in node[2:]:
            if not isinstance(item, list) or not item:
                continue
            kind = item[0]
            if kind in ("rectangle",):
                start, end = s_expression.child(item, "start"), s_expression.child(item, "end")
                add(start[1], start[2])
                add(end[1], end[2])
            elif kind in ("polyline", "bezier"):
                for point in s_expression.children(s_expression.child(item, "pts"), "xy"):
                    add(point[1], point[2])
            elif kind == "circle":
                center, radius = s_expression.child(item, "center"), float(s_expression.child(item, "radius")[1])
                add(float(center[1]) - radius, float(center[2]) - radius)
                add(float(center[1]) + radius, float(center[2]) + radius)
            elif kind == "arc":
                for key in ("start", "mid", "end"):
                    point = s_expression.child(item, key)
                    add(point[1], point[2])
            elif kind == "text":
                at = s_expression.child(item, "at")
                add(at[1], at[2])
    for _, _, x, y, angle, length in unit_pins(unit_nodes):
        add(x, y)
        add(x + length * math.cos(math.radians(angle)), y + length * math.sin(math.radians(angle)))
    if not xs:
        return (-2.54, -2.54, 2.54, 2.54)
    return (min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------- what is placed

def placements(designators=None, connection_rows=()):
    """One entry per symbol unit to place: BOM designators in BOM order, then the module-holes units, then (for the
    whole sheet) one power flag per #FLG row."""
    parts = design_sources.read_designator_parts()
    chosen = list(parts) if designators is None else [d for d in parts if d in designators]
    unknown = sorted(set(designators or []) - set(parts) - {design_sources.MODULE_HOLES_REFERENCE})
    if unknown:
        raise SystemExit(f"unknown designators: {', '.join(unknown)}")
    entries = []
    for designator in chosen:
        part = parts[designator]
        entries.append({"reference": designator, "symbol": part["Symbol"], "part": part, "in bill": True})
    if designators is None or design_sources.MODULE_HOLES_REFERENCE in designators:
        entries.append({"reference": design_sources.MODULE_HOLES_REFERENCE, "symbol": design_sources.MODULE_HOLES_SYMBOL,
                        "part": None, "in bill": False})
    if designators is None:
        for flag in sorted({row["Designator"] for row in connection_rows
                            if row["Designator"].startswith(design_sources.POWER_FLAG_PREFIX)}, key=natural_key):
            entries.append({"reference": flag, "symbol": POWER_FLAG_SYMBOL, "part": None, "in bill": False, "flag": True})
    placed = []
    for entry in entries:
        symbol = library_symbol(entry["symbol"])
        for number, nodes in symbol_units(symbol).items():
            placed.append(dict(entry, unit=number, unit_count=len(symbol_units(symbol)), library_symbol=symbol,
                               pins=unit_pins(nodes), extent=unit_extent(nodes)))
    return placed


def instance_fields(entry):
    """Reference, Value, Footprint, Datasheet and the part-number fields of one placed symbol."""
    symbol = entry["library_symbol"]
    if entry.get("flag"):
        return {"Value": "PWR_FLAG", "Footprint": "", "Datasheet": "~"}
    if entry["part"] is None:
        return {"Value": str(s_expression.property_value(symbol, "Value") or "module"),
                "Footprint": design_sources.read_parts_table()["module"]["Footprint"],
                "Datasheet": str(s_expression.property_value(symbol, "Datasheet") or "")}
    part = entry["part"]
    return {"Value": part["Name"], "Footprint": part["Footprint"],
            "Datasheet": build_kicad_library.project_datasheet_link(part["Datasheet"]),
            "Manufacturer": part["Manufacturer"], "Manufacturer Part": part["Manufacturer Part"],
            "LCSC": part["Supplier Part"] if part["Supplier"] == "LCSC" else ""}


# ---------------------------------------------------------------- nets, blocks and text sizes

POWER_FLAG_SYMBOL = "power:PWR_FLAG"
MODULE_HOLES_BLOCK = "Module holes"
BLOCK_ORDER = (MODULE_HOLES_BLOCK,) + design_sources.CONNECTION_BLOCKS
BLOCK_SECTIONS = {  # printed in each block's title
    MODULE_HOLES_BLOCK: "footprint doc §8",
    "MCU decoupling": "circuit blocks doc §4 B1, B2, B11, §9",
    "MCU core supply": "circuit blocks doc §3, §4 B3-B6",
    "Analog supply and reference": "circuit blocks doc §4 B7, B8, §6.2; passives doc §4",
    "Backup supply": "circuit blocks doc §4 B9, §6.1",
    "USB transceiver supply": "circuit blocks doc §4 B10, §6.3",
    "Reset and boot": "circuit blocks doc §4 B12, B13, §6.5, §6.6",
    "HSE crystal": "circuit blocks doc §4 B14",
    "LSE crystal": "circuit blocks doc §4 B15",
    "USB-C port": "USB-C doc §0, §2, §3.2, §6",
    "VBUS protection": "USB-C doc §5.3, §5.4",
    "Power path": "power-path doc §2.2-§2.5, §3.6",
    "Regulator": "power-path doc §3.2, §3.6",
}
DESIGNATOR_ORDER = ("U", "J", "Q", "D", "Y", "L", "FB", "SW", "R", "C", "#FLG")

# Text sizes, measured on kicad-cli 9.0.9's SVG export of the 1.27 mm font (scratch font probe, 2026-12-06): capitals and
# digits 1.20 mm wide (W 1.44), lowercase about 1.0, line pitch 2.0 mm, glyphs up to 0.5 mm above a top-justified anchor,
# a global label 1.7 mm longer than its text and 2.8 mm high. The figures below are rounded up, so boxes that do not
# overlap here do not overlap on the sheet. Labels on a 2.54 mm pin pitch share their outline strokes, as in any KiCad
# sheet, so a label box is 2.5 mm high.
STUB_LENGTH = 2.54
LABEL_HALF_HEIGHT = 1.25
LABEL_EXTRA_LENGTH = 2.0
LINE_PITCH = 2.1
TEXT_TOP_ALLOWANCE = 0.6
TEXT_HEIGHT = 2.0
TITLE_SIZE = 2.54
MINIMUM_FUNCTION_WIDTH = 45.0
# Advance width of each character of KiCad's stroke font at 1.27 mm, measured on a kicad-cli 9.0.9 SVG export (20 copies
# of each character between two X, at 2.54 mm, rasterised at 10 px/mm) and rounded up by 0.03 mm. It covers printable
# ASCII and every other character the sheet uses (BOM values, connections.csv, the library, block titles). The sum of
# advances is more than the drawn ink, so text_width() is an upper bound. A character not listed takes the widest width.
CHARACTER_WIDTH_CLASSES = (
    (0.51, "`"),
    (0.63, "!',.:;Iij"),
    (0.69, "l"),
    (0.75, "^ft"),
    (0.82, "r"),
    (0.87, "()[]{}"),
    (0.94, "~"),
    (1.00, " *JT_vy"),
    (1.06, "Lksxz"),
    (1.12, "?AFVYce§"),
    (1.18, "Eabdghnopqu"),
    (1.24, "$0123456789SXZ|"),
    (1.30, "#BCDGKPR"),
    (1.36, "/HNOQUwµ"),
    (1.48, "%MWΩ"),
    (1.60, "&+-<=>"),
    (1.66, "@"),
    (1.72, "m"),
)
CHARACTER_WIDTHS = {character: width for width, characters in CHARACTER_WIDTH_CLASSES for character in characters}
WIDEST_CHARACTER_WIDTH = max(CHARACTER_WIDTHS.values())


def natural_key(reference):
    prefix = reference.rstrip("0123456789")
    number = reference[len(prefix):]
    order = DESIGNATOR_ORDER.index(prefix) if prefix in DESIGNATOR_ORDER else len(DESIGNATOR_ORDER)
    return (order, prefix, int(number) if number else 0)


def text_width(text, size=FIELD_SIZE):
    """An upper bound on the drawn width of one line of KiCad's stroke font, in mm."""
    total = sum(CHARACTER_WIDTHS.get(character, WIDEST_CHARACTER_WIDTH) for character in text)
    return total * size / 1.27


def wrap(text, width):
    """Greedy word wrap to lines no wider than `width` mm (a single long word keeps its own line)."""
    lines, line = [], ""
    for word in text.split():
        candidate = word if not line else line + " " + word
        if line and text_width(candidate) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + ([line] if line else [])


def union(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def shifted(box, dx, dy):
    return (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)


def overlapping(first, second, gap=0.0):
    return not (first[2] + gap <= second[0] + 1e-9 or second[2] + gap <= first[0] + 1e-9
                or first[3] + gap <= second[1] + 1e-9 or second[3] + gap <= first[1] + 1e-9)


def text_box(x, y, lines, size=FIELD_SIZE):
    """Box of left/top-justified text whose anchor is (x, y)."""
    scale = size / FIELD_SIZE
    return (x, y - TEXT_TOP_ALLOWANCE * scale, x + max(text_width(line, size) for line in lines),
            y + ((len(lines) - 1) * LINE_PITCH + TEXT_HEIGHT) * scale)


def read_pin_nets(connections_path=None):
    """{(designator, pin number): net or NO_CONNECT}, {designator: Block}, {designator: Function}, the table rows."""
    rows = design_sources.read_connections(connections_path)
    nets, blocks, functions = {}, {design_sources.MODULE_HOLES_REFERENCE: MODULE_HOLES_BLOCK}, {}
    for row in rows:
        nets[(row["Designator"], row["Pin number"])] = row["Net"]
        blocks[row["Designator"]] = row["Block"]
        functions[row["Designator"]] = row["Function"]
    for designator, number, net in design_sources.derived_pin_nets():
        nets[(designator, number)] = net
    return nets, blocks, functions, rows


# ---------------------------------------------------------------- one symbol unit, relative to its origin

def stub_direction(pin_angle):
    """Sheet direction (dx, dy) of the stub: away from the body. Symbol y is up, sheet y is down."""
    return (round(-math.cos(math.radians(pin_angle))), round(math.sin(math.radians(pin_angle))))


LABEL_ORIENTATION = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, -1): (90, "left"), (0, 1): (270, "right")}


def pin_name_boxes(entry):
    """Boxes of the pin names KiCad draws inside the body (sheet coordinates relative to the origin), so a name longer
    than its body counts as drawn. Names drawn on the pin line (offset 0) or hidden are skipped."""
    names = s_expression.child(entry["library_symbol"], "pin_names")
    offset = 0.508
    if names is not None:
        if s_expression.child(names, "hide") is not None or "hide" in [str(item) for item in names[1:]]:
            return []
        offset_node = s_expression.child(names, "offset")
        offset = float(offset_node[1]) if offset_node is not None else offset
    if offset == 0:
        return []
    boxes = []
    for _, name, x, y, angle, length in entry["pins"]:
        if name in ("", "~"):
            continue
        start, width = length + offset, text_width(name)
        if round(angle) % 360 == 0:
            boxes.append((x + start, -y - 0.8, x + start + width, -y + 0.8))
        elif round(angle) % 360 == 180:
            boxes.append((x - start - width, -y - 0.8, x - start, -y + 0.8))
        elif round(angle) % 360 == 90:
            boxes.append((x - 0.8, -(y + start + width), x + 0.8, -(y + start)))
        else:
            boxes.append((x - 0.8, -(y - start), x + 0.8, -(y - start) + width))
    return boxes


def unit_layout(entry, nets, function):
    """Stubs, labels, no-connect flags, field and Function text of one unit, in sheet coordinates relative to the symbol
    origin, with the box of everything drawn. Pins at one position (stacked pins) share one stub and label."""
    reference = entry["reference"]
    minimum_x, minimum_y, maximum_x, maximum_y = entry["extent"]
    body = union([(minimum_x, -maximum_y, maximum_x, -minimum_y)] + pin_name_boxes(entry))
    groups = {}
    for pin in entry["pins"]:
        groups.setdefault((pin[2], pin[3]), []).append(pin)
    layout = {"labels": [], "no connects": [], "boxes": [("body", body)]}
    for (pin_x, pin_y), pins in sorted(groups.items()):
        found = {nets.get((reference, pin[0])) for pin in pins}
        if None in found:
            missing = [pin[0] for pin in pins if (reference, pin[0]) not in nets]
            raise SystemExit(f"{reference} pin(s) {', '.join(missing)}: no net in connections.csv or the section 8 table")
        if len(found) != 1:
            raise SystemExit(f"{reference} pins {', '.join(pin[0] for pin in pins)} are stacked but given nets {sorted(found)}")
        net = found.pop()
        start = (pin_x, -pin_y)
        if net == design_sources.NO_CONNECT:
            layout["no connects"].append(start)
            continue
        dx, dy = stub_direction(pins[0][4])
        end = (start[0] + STUB_LENGTH * dx, start[1] + STUB_LENGTH * dy)
        length = text_width(net) + LABEL_EXTRA_LENGTH
        if dx:
            box = (end[0] - length if dx < 0 else end[0], end[1] - LABEL_HALF_HEIGHT,
                   end[0] if dx < 0 else end[0] + length, end[1] + LABEL_HALF_HEIGHT)
        else:
            box = (end[0] - LABEL_HALF_HEIGHT, end[1] - length if dy < 0 else end[1],
                   end[0] + LABEL_HALF_HEIGHT, end[1] if dy < 0 else end[1] + length)
        layout["labels"].append({"start": start, "end": end, "net": net, "orientation": LABEL_ORIENTATION[(dx, dy)],
                                 "key": f"{reference}/unit {entry['unit']}/{pin_x},{pin_y}"})
        layout["boxes"].append(("label " + net, box))
    drawn = union([box for _, box in layout["boxes"]])
    left, line_y = drawn[0], drawn[3] + 1.27
    fields = instance_fields(entry)
    shown_reference = reference + ("E" if entry["unit_count"] > 1 else "")
    layout["reference at"] = (left, line_y)
    layout["value at"] = (left, line_y) if entry.get("flag") else (left + text_width(shown_reference) + 2.54, line_y)
    if not entry.get("flag"):
        layout["boxes"].append(("reference", text_box(left, line_y, [shown_reference])))
    layout["boxes"].append(("value", text_box(*layout["value at"], [fields["Value"]])))
    layout["function lines"] = []
    if function:
        lines = wrap(function, max(drawn[2] - drawn[0], MINIMUM_FUNCTION_WIDTH))
        layout["function at"] = (left, line_y + TEXT_HEIGHT + TEXT_TOP_ALLOWANCE + 0.3)
        layout["function lines"] = lines
        layout["boxes"].append(("function", text_box(*layout["function at"], lines)))
    layout["box"] = union([box for _, box in layout["boxes"]])
    return layout


# ---------------------------------------------------------------- packing

def pack(sizes, width_limit, gap, obstacles=()):
    """Top-left packing: each (width, height) goes to the highest, then leftmost, free spot inside width_limit.
    Returns the (x0, y0, x1, y1) of each, with x0, y0 >= 0."""
    placed = []
    for width, height in sizes:
        taken = placed + list(obstacles)
        candidates = {(0.0, 0.0)}
        for box in taken:
            candidates |= {(box[2] + gap, box[1]), (box[0], box[3] + gap), (0.0, box[3] + gap)}
        for x, y in sorted(candidates, key=lambda point: (point[1], point[0])):
            box = (x, y, x + width, y + height)
            if x >= 0 and y >= 0 and box[2] <= width_limit + 1e-9 and not any(overlapping(box, other, gap) for other in taken):
                placed.append(box)
                break
        else:
            raise SystemExit(f"cannot place an item of {width:.0f} x {height:.0f} mm within {width_limit:.0f} mm")
    return placed


def block_layout(name, units, usable_width):
    """Pack one block's units; return the unit top-left offsets inside the block and the block's size."""
    sizes = [(unit["layout"]["box"][2] - unit["layout"]["box"][0], unit["layout"]["box"][3] - unit["layout"]["box"][1])
             for unit in units]
    area = sum((width + ITEM_GAP) * (height + ITEM_GAP) for width, height in sizes)
    width_limit = max(max(width for width, _ in sizes), min(usable_width - 2 * BLOCK_PADDING, 1.3 * math.sqrt(area)))
    boxes = pack(sizes, width_limit, ITEM_GAP)
    content = union(boxes)
    top = BLOCK_PADDING + TITLE_SIZE * 2
    offsets = [(BLOCK_PADDING + box[0], top + box[1]) for box in boxes]
    width = max(content[2], text_width(block_title(name), TITLE_SIZE)) + 2 * BLOCK_PADDING
    return offsets, (width, top + content[3] + BLOCK_PADDING)


def sheet_layout(placed, nets, blocks, functions):
    """Lay out every unit inside its block and every block on the smallest paper that holds them. Sets each unit's
    origin and returns (paper name, width, height, [(block name, box)])."""
    for unit in placed:
        unit["block"] = blocks.get(unit["reference"], MODULE_HOLES_BLOCK if unit["part"] is None else None)
        if unit["block"] not in BLOCK_ORDER:
            raise SystemExit(f"{unit['reference']}: no Block in connections.csv")
        unit["layout"] = unit_layout(unit, nets, functions.get(unit["reference"], ""))
    names = [name for name in BLOCK_ORDER if any(unit["block"] == name for unit in placed)]
    for paper, paper_width, paper_height in PAPERS:
        usable_width, usable_height = paper_width - 2 * MARGIN, paper_height - 2 * MARGIN
        members = {name: sorted((u for u in placed if u["block"] == name), key=lambda u: (natural_key(u["reference"]), u["unit"]))
                   for name in names}
        inner = {name: block_layout(name, members[name], usable_width) for name in names}
        title_block = (usable_width - TITLE_BLOCK_SIZE[0], usable_height - TITLE_BLOCK_SIZE[1], usable_width, usable_height)
        try:
            boxes = pack([inner[name][1] for name in names], usable_width, BLOCK_GAP, [title_block])
        except SystemExit:
            continue
        if max(box[3] for box in boxes) > usable_height:
            continue
        for name, box in zip(names, boxes):
            for unit, (offset_x, offset_y) in zip(members[name], inner[name][0]):
                drawn = unit["layout"]["box"]
                unit["origin"] = (snap(MARGIN + box[0] + offset_x - drawn[0]), snap(MARGIN + box[1] + offset_y - drawn[1]))
        return paper, paper_width, paper_height, [(name, shifted(box, MARGIN, MARGIN)) for name, box in zip(names, boxes)]
    raise SystemExit("the layout does not fit the largest paper")


def check_overlaps(placed, block_boxes):
    """Fail if any two drawn things overlap: symbol bodies, labels, field and Function text, block titles."""
    drawn = []
    for unit in placed:
        x, y = unit["origin"]
        drawn += [(f"{unit['reference']} unit {unit['unit']} {kind}", shifted(box, x, y)) for kind, box in unit["layout"]["boxes"]]
    for name, box in block_boxes:
        drawn.append((f"block title {name}", text_box(box[0] + BLOCK_PADDING, box[1] + BLOCK_PADDING,
                                                      [block_title(name)], TITLE_SIZE)))
    clashes = [(first[0], second[0]) for index, first in enumerate(drawn) for second in drawn[index + 1:]
               if overlapping(first[1], second[1])]
    if clashes:
        raise SystemExit(f"{len(clashes)} overlaps, first: {clashes[:5]}")
    outside = [(name, unit["reference"]) for name, box in block_boxes for unit in placed if unit["block"] == name
               and not (box[0] <= unit["layout"]["box"][0] + unit["origin"][0] and unit["layout"]["box"][2] + unit["origin"][0] <= box[2]
                        and box[1] <= unit["layout"]["box"][1] + unit["origin"][1] and unit["layout"]["box"][3] + unit["origin"][1] <= box[3])]
    if outside:
        raise SystemExit(f"units outside their block box: {outside[:5]}")


def block_title(name):
    return f"{name} ({BLOCK_SECTIONS[name]})"


# ---------------------------------------------------------------- schematic tree

def effects(size=FIELD_SIZE, hidden=False, justify=("left", "top")):
    node = ["effects", ["font", ["size", size, size]]]
    if justify:
        node.append(["justify", *justify])
    if hidden:
        node.append(["hide", "yes"])
    return node


def property_node(name, value, at, hidden=False, justify=("left", "top")):
    return ["property", Quoted(name), Quoted(value), ["at", round(at[0], 4), round(at[1], 4), 0], effects(hidden=hidden, justify=justify)]


def absolute(point, origin):
    return (round(origin[0] + point[0], 4), round(origin[1] + point[1], 4))


def symbol_instance(unit, root_uuid):
    origin, layout, reference = unit["origin"], unit["layout"], unit["reference"]
    fields = instance_fields(unit)
    node = ["symbol", ["lib_id", Quoted(unit["symbol"])], ["at", origin[0], origin[1], 0], ["unit", unit["unit"]],
            ["exclude_from_sim", "no"], ["in_bom", "yes" if unit["in bill"] else "no"],
            ["on_board", "no" if unit.get("flag") else "yes"], ["dnp", "no"], ["uuid", stable_uuid(f"{reference}/unit {unit['unit']}")],
            property_node("Reference", reference, absolute(layout["reference at"], origin), hidden=bool(unit.get("flag"))),
            property_node("Value", fields["Value"], absolute(layout["value at"], origin))]
    for name in ("Footprint", "Datasheet", "Manufacturer", "Manufacturer Part", "LCSC"):
        if name in fields:
            node.append(property_node(name, fields[name], origin, hidden=True))
    for number, *_ in unit["pins"]:
        node.append(["pin", Quoted(number), ["uuid", stable_uuid(f"{reference}/pin {number}")]])
    node.append(["instances", ["project", Quoted(design_sources.PROJECT_NAME),
                               ["path", Quoted("/" + str(root_uuid)), ["reference", Quoted(reference)],
                                ["unit", unit["unit"]]]]])
    return node


def connection_items(unit):
    origin, layout, items = unit["origin"], unit["layout"], []
    for label in layout["labels"]:
        start, end = absolute(label["start"], origin), absolute(label["end"], origin)
        angle, justify = label["orientation"]
        items.append(["wire", ["pts", ["xy", *start], ["xy", *end]], ["stroke", ["width", 0], ["type", "default"]],
                      ["uuid", stable_uuid(label["key"] + " wire")]])
        items.append(["global_label", Quoted(label["net"]), ["shape", "passive"], ["at", *end, angle],
                      effects(justify=(justify,)), ["uuid", stable_uuid(label["key"] + " label")]])
    for point in layout["no connects"]:
        items.append(["no_connect", ["at", *absolute(point, origin)],
                      ["uuid", stable_uuid(f"{unit['reference']}/unit {unit['unit']}/no connect {point}")]])
    if layout["function lines"]:
        items.append(["text", Quoted("\n".join(layout["function lines"])), ["exclude_from_sim", "no"],
                      ["at", *absolute(layout["function at"], origin), 0], effects(),
                      ["uuid", stable_uuid(f"{unit['reference']}/unit {unit['unit']}/function")]])
    return items


def block_items(block_boxes):
    items = []
    for name, box in block_boxes:
        items.append(["rectangle", ["start", round(box[0], 4), round(box[1], 4)], ["end", round(box[2], 4), round(box[3], 4)],
                      ["stroke", ["width", 0], ["type", "dash"]], ["fill", ["type", "none"]], ["uuid", stable_uuid(f"block {name}")]])
        items.append(["text", Quoted(block_title(name)), ["exclude_from_sim", "no"],
                      ["at", round(box[0] + BLOCK_PADDING, 4), round(box[1] + BLOCK_PADDING, 4), 0], effects(TITLE_SIZE),
                      ["uuid", stable_uuid(f"block title {name}")]])
    return items


def schematic_tree(placed, paper, block_boxes):
    root_uuid = stable_uuid("root sheet")
    library_symbols, seen = [], set()
    for unit in placed:
        if unit["symbol"] not in seen:
            seen.add(unit["symbol"])
            library_symbols.append(embedded_symbol(unit["symbol"]))
    items = block_items(block_boxes)
    for unit in placed:
        items.append(symbol_instance(unit, root_uuid))
        items += connection_items(unit)
    title_block = ["title_block", ["title", Quoted("mcu-stm32h725 v0.0.1")], ["company", Quoted("GDH Electric")],
                   ["rev", Quoted("v0.0.1")],
                   ["comment", 1, Quoted("Generated by generate_schematic.py from BOM.csv, kicad/parts.csv, kicad/connections.csv "
                                         "and the footprint doc section 8 pin map; do not edit by hand")],
                   ["comment", 2, Quoted("Dedicated to the public domain under CC0 1.0")]]
    return (["kicad_sch", ["version", SCHEMATIC_FORMAT_VERSION], ["generator", Quoted(GENERATOR_NAME)],
             ["generator_version", Quoted("9.0")], ["uuid", root_uuid], ["paper", Quoted(paper)], title_block,
             ["lib_symbols"] + library_symbols]
            + items + [["sheet_instances", ["path", Quoted("/"), ["page", Quoted("1")]]], ["embedded_fonts", "no"]])


def write_project_file(directory):
    path = directory / (design_sources.PROJECT_NAME + ".kicad_pro")
    if not path.exists():
        path.write_text('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n    "version": 3\n  }\n}\n'
                        % design_sources.PROJECT_NAME, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--output-directory", type=pathlib.Path, default=design_sources.KICAD_DIRECTORY)
    parser.add_argument("--designators", help="comma-separated designators to place (default: every BOM part, "
                                              f"the module holes {design_sources.MODULE_HOLES_REFERENCE} and the power flags)")
    parser.add_argument("--connections", type=pathlib.Path, help="a connection table other than kicad/connections.csv")
    arguments = parser.parse_args()
    designators = None if not arguments.designators else [d.strip() for d in arguments.designators.split(",")]
    nets, blocks, functions, rows = read_pin_nets(arguments.connections)
    placed = placements(designators, rows)
    paper, _, _, block_boxes = sheet_layout(placed, nets, blocks, functions)
    check_overlaps(placed, block_boxes)
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    path = arguments.output_directory / (design_sources.PROJECT_NAME + ".kicad_sch")
    path.write_text(s_expression.dump(schematic_tree(placed, paper, block_boxes)) + "\n", encoding="utf-8")
    write_project_file(arguments.output_directory)
    print(f"wrote {path}: {len(placed)} symbol units in {len(block_boxes)} blocks on {paper}")


if __name__ == "__main__":
    main()
