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
PAPER = "A1"
PAPER_WIDTH, PAPER_HEIGHT = 841.0, 594.0
MARGIN = 25.4
ITEM_GAP = 10.16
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

def placements(designators=None):
    """One entry per symbol unit to place: BOM designators in BOM order, then the module-holes units."""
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
    if entry["part"] is None:
        return {"Value": str(s_expression.property_value(symbol, "Value") or "module"),
                "Footprint": design_sources.read_parts_table()["module"]["Footprint"],
                "Datasheet": str(s_expression.property_value(symbol, "Datasheet") or "")}
    part = entry["part"]
    return {"Value": part["Name"], "Footprint": part["Footprint"],
            "Datasheet": build_kicad_library.project_datasheet_link(part["Datasheet"]),
            "Manufacturer": part["Manufacturer"], "Manufacturer Part": part["Manufacturer Part"],
            "LCSC": part["Supplier Part"] if part["Supplier"] == "LCSC" else ""}


# ---------------------------------------------------------------- layout

def flow_layout(entries, left, top, right):
    """Place entries left to right, wrapping at `right`; each entry's origin goes where its extent fits.
    Returns the bottom edge used."""
    x, y, row_height = left, top, 0.0
    for entry in entries:
        minimum_x, minimum_y, maximum_x, maximum_y = entry["extent"]
        width, height = maximum_x - minimum_x + ITEM_GAP, maximum_y - minimum_y + ITEM_GAP + 2 * 2.54
        if x > left and x + width > right:
            x, y, row_height = left, y + row_height, 0.0
        # the symbol's y-up maximum is the top edge on the sheet
        entry["origin"] = (snap(x - minimum_x + ITEM_GAP / 2), snap(y + maximum_y + ITEM_GAP / 2 + 2.54))
        x += width
        row_height = max(row_height, height)
    return y + row_height


# ---------------------------------------------------------------- schematic tree

def property_node(name, value, x, y, hidden=False, justify=None):
    effects = ["effects", ["font", ["size", FIELD_SIZE, FIELD_SIZE]]]
    if justify:
        effects.append(["justify", justify])
    if hidden:
        effects.append(["hide", "yes"])
    return ["property", Quoted(name), Quoted(value), ["at", x, y, 0], effects]


def symbol_instance(entry, root_uuid):
    x, y = entry["origin"]
    minimum_x, minimum_y, maximum_x, maximum_y = entry["extent"]
    reference = entry["reference"]
    key = f"{reference}/unit {entry['unit']}"
    fields = instance_fields(entry)
    node = ["symbol", ["lib_id", Quoted(entry["symbol"])], ["at", x, y, 0], ["unit", entry["unit"]],
            ["exclude_from_sim", "no"], ["in_bom", "yes" if entry["in bill"] else "no"], ["on_board", "yes"],
            ["dnp", "no"], ["uuid", stable_uuid(key)],
            property_node("Reference", reference, snap(x + minimum_x), snap(y - maximum_y - 2.54), justify="left"),
            property_node("Value", fields["Value"], snap(x + minimum_x), snap(y - minimum_y + 2.54), justify="left")]
    for name in ("Footprint", "Datasheet", "Manufacturer", "Manufacturer Part", "LCSC"):
        if name in fields:
            node.append(property_node(name, fields[name], x, y, hidden=True))
    for number, *_ in entry["pins"]:
        node.append(["pin", Quoted(number), ["uuid", stable_uuid(f"{reference}/pin {number}")]])
    node.append(["instances", ["project", Quoted(design_sources.PROJECT_NAME),
                               ["path", Quoted("/" + str(root_uuid)), ["reference", Quoted(reference)],
                                ["unit", entry["unit"]]]]])
    return node


def schematic_tree(placed):
    root_uuid = stable_uuid("root sheet")
    library_symbols = []
    seen = set()
    for entry in placed:
        if entry["symbol"] not in seen:
            seen.add(entry["symbol"])
            library_symbols.append(embedded_symbol(entry["symbol"]))
    items = [symbol_instance(entry, root_uuid) for entry in placed]
    return (["kicad_sch", ["version", SCHEMATIC_FORMAT_VERSION], ["generator", Quoted(GENERATOR_NAME)],
             ["generator_version", Quoted("9.0")], ["uuid", root_uuid], ["paper", Quoted(PAPER)],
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
    parser.add_argument("--designators", help="comma-separated designators to place (default: every BOM part and "
                                              f"the module holes {design_sources.MODULE_HOLES_REFERENCE})")
    arguments = parser.parse_args()
    designators = None if not arguments.designators else [d.strip() for d in arguments.designators.split(",")]
    placed = placements(designators)
    bottom = flow_layout(placed, MARGIN, MARGIN, PAPER_WIDTH - MARGIN)
    if bottom > PAPER_HEIGHT - MARGIN:
        raise SystemExit(f"layout needs {bottom:.0f} mm; the {PAPER} sheet is {PAPER_HEIGHT:.0f} mm high")
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    path = arguments.output_directory / (design_sources.PROJECT_NAME + ".kicad_sch")
    path.write_text(s_expression.dump(schematic_tree(placed)) + "\n", encoding="utf-8")
    write_project_file(arguments.output_directory)
    print(f"wrote {path}: {len(placed)} symbol units")


if __name__ == "__main__":
    main()
