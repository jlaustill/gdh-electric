#!/usr/bin/python3
"""Readers for the files the mcu-stm32h725 v0.0.1 KiCad design is generated from, and the coordinate conversion.

Every script in this directory reads BOM.csv, kicad/parts.csv, the footprint doc's section 8 pin map and the other
design tables through this module, and nothing else parses them. Dedicated to the public domain under CC0 1.0.

Coordinates: the docs use millimetres with y up and the origin at the module centre ("document" coordinates).
KiCad uses y down. kicad_position() and document_position() are the only conversions.

Usage:
    /usr/bin/python3 -I -B design_sources.py --self-test
Stdlib only.
"""

import pathlib
import sys

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIRECTORY))
sys.path.insert(0, str(SCRIPT_DIRECTORY.parent / "mcu-footprint"))
sys.dont_write_bytecode = True  # leave no __pycache__ beside the committed scripts

REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
MODULE_VERSION_DIRECTORY = REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1"
KICAD_DIRECTORY = MODULE_VERSION_DIRECTORY / "kicad"
PROJECT_NAME = "mcu-stm32h725"
BOARD_CENTER_MILLIMETERS = (150.0, 100.0)


import csv
import functools
import re

import build_kicad_library
import check_pinmap
import s_expression

FOOTPRINT_DOCUMENT = REPOSITORY_ROOT / "docs" / "superpowers" / "specs" / "2026-12-05-mcu-footprint-design.md"
LIBRARY_NAME = "gdh-mcu-stm32h725"
PROJECT_SYMBOL_LIBRARY = KICAD_DIRECTORY / (LIBRARY_NAME + ".kicad_sym")
PROJECT_FOOTPRINT_LIBRARY = KICAD_DIRECTORY / (LIBRARY_NAME + ".pretty")
BUNDLED_SYMBOLS = pathlib.Path("/usr/share/kicad/symbols")
BUNDLED_FOOTPRINTS = pathlib.Path("/usr/share/kicad/footprints")
MODULE_HOLES_REFERENCE = "J2"
COORDINATE_DECIMALS = 6  # the docs give two decimals; rounding keeps the conversion exact both ways


def kicad_position(document_x, document_y):
    """KiCad board coordinates (y down) of a point given in document coordinates (y up, origin at the module centre)."""
    return (round(BOARD_CENTER_MILLIMETERS[0] + document_x, COORDINATE_DECIMALS),
            round(BOARD_CENTER_MILLIMETERS[1] - document_y, COORDINATE_DECIMALS))


def document_position(kicad_x, kicad_y):
    """The inverse of kicad_position()."""
    return (round(kicad_x - BOARD_CENTER_MILLIMETERS[0], COORDINATE_DECIMALS),
            round(BOARD_CENTER_MILLIMETERS[1] - kicad_y, COORDINATE_DECIMALS))


def read_tab_separated(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_bill_of_materials():
    """BOM.csv rows, keyed by the header names."""
    return read_tab_separated(MODULE_VERSION_DIRECTORY / "BOM.csv")


def read_parts_table():
    """kicad/parts.csv rows by ID (the BOM ID, or "module" for the module-holes symbol)."""
    return {row["ID"]: row for row in read_tab_separated(KICAD_DIRECTORY / "parts.csv")}


def read_designator_parts():
    """One entry per BOM designator: its BOM row plus Symbol and Footprint from the parts.csv row with the same ID."""
    parts_table = read_parts_table()
    parts = {}
    for row in read_bill_of_materials():
        library_row = parts_table[row["ID"]]
        for designator in row["Designator"].split(","):
            parts[designator.strip()] = dict(row, Symbol=library_row["Symbol"], Footprint=library_row["Footprint"])
    return parts


def read_pin_map():
    """The footprint doc section 8 rows, as check_pinmap.parse_pin_map gives them."""
    return check_pinmap.parse_pin_map(FOOTPRINT_DOCUMENT.read_text(encoding="utf-8"))


MODULE_HOLES_SYMBOL = read_parts_table()["module"]["Symbol"]


def split_library_identifier(identifier):
    library, separator, name = identifier.partition(":")
    if not separator:
        raise ValueError(f"{identifier!r} has no library prefix")
    return library, name


def symbol_library_path(library):
    return PROJECT_SYMBOL_LIBRARY if library == LIBRARY_NAME else BUNDLED_SYMBOLS / (library + ".kicad_sym")


def symbol_exists(identifier):
    library, name = split_library_identifier(identifier)
    path = symbol_library_path(library)
    pattern = re.compile(r'\(symbol "' + re.escape(name) + r'"\s')
    return path.is_file() and pattern.search(path.read_text(encoding="utf-8")) is not None


def footprint_path(identifier):
    library, name = split_library_identifier(identifier)
    directory = PROJECT_FOOTPRINT_LIBRARY if library == LIBRARY_NAME else BUNDLED_FOOTPRINTS / (library + ".pretty")
    return directory / (name + ".kicad_mod")


def footprint_exists(identifier):
    return footprint_path(identifier).is_file()


@functools.lru_cache(maxsize=None)
def project_symbol_table():
    """The project library's top-level symbols by name (parsed once)."""
    tree = s_expression.parse(PROJECT_SYMBOL_LIBRARY.read_text(encoding="utf-8"))
    return {node[1]: node for node in s_expression.children(tree, "symbol")}


@functools.lru_cache(maxsize=None)
def symbol_pin_items(identifier):
    """symbol_pins() as a sorted tuple, so it can be cached."""
    library, name = split_library_identifier(identifier)
    if library == LIBRARY_NAME:
        symbol = project_symbol_table()[name]
    else:
        symbol = build_kicad_library.flatten_bundled_symbol(library, name)
    pins = {}
    for pin in build_kicad_library.all_pins(symbol):
        number = str(s_expression.child(pin, "number")[1])
        pin_name = str(s_expression.child(pin, "name")[1])
        if pins.setdefault(number, pin_name) != pin_name:
            raise ValueError(f"{identifier}: pin {number} is named both {pins[number]!r} and {pin_name!r}")
    return tuple(sorted(pins.items()))


def symbol_pins(identifier):
    """Pin number -> pin name over all units of the symbol a parts.csv identifier (`library:name`) names.

    Works for the project library and for KiCad's bundled libraries (flattened, so `extends` is followed)."""
    return dict(symbol_pin_items(identifier))


# ---------------------------------------------------------------- pin-tie table (kicad/pin-ties.csv)

PIN_TIES_PATH = KICAD_DIRECTORY / "pin-ties.csv"
PIN_TIE_COLUMNS = ["Identifier", "Kind", "First", "Second", "Source", "Reason"]
PIN_TIE_KINDS = ("same_net", "different_net", "net_named", "no_connect", "part_between", "role")
RAIL_NET_NAMES = ("GND", "RAIL_GND", "VIN", "3V3")
NODE_PREFIX = "node:"
PART_BETWEEN_SEPARATOR = "|"
POLARITY_PIN_NAMES = frozenset({"K", "A"})  # a two-pin symbol with a K or an A pin (diode, one-way TVS) has a polarity
MCU_MANUFACTURER_PART = "STM32H725ZGT3"


def read_pin_tie_rows():
    """Every row of kicad/pin-ties.csv (UTF-8, comma-separated), role rows included."""
    with open(PIN_TIES_PATH, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != PIN_TIE_COLUMNS:
            raise ValueError(f"{PIN_TIES_PATH.name} header is {reader.fieldnames}, expected {PIN_TIE_COLUMNS}")
        return list(reader)


def read_pin_ties():
    """The pin-tie rows of every kind except `role`."""
    return [row for row in read_pin_tie_rows() if row["Kind"] != "role"]


def read_designator_roles():
    """Designator -> the sentence saying which position it takes (the `role` rows only)."""
    roles = {}
    for row in read_pin_tie_rows():
        if row["Kind"] != "role":
            continue
        if row["First"] in roles:
            raise ValueError(f"designator {row['First']} has two role rows")
        roles[row["First"]] = row["Second"]
    return roles


def split_pin_reference(reference):
    """`U1.27` -> ("U1", "27"). The designator is everything before the first dot."""
    designator, separator, pin_number = reference.partition(".")
    if not separator or not designator or not pin_number:
        raise ValueError(f"{reference!r} is not a <Designator>.<pin number> reference")
    return designator, pin_number


def part_between_ends(row):
    return row["Second"].split(PART_BETWEEN_SEPARATOR)


def pin_tie_net_names():
    """The names a `net_named` row or a `part_between` end may use: the rail names and the section 8 signals."""
    return set(RAIL_NET_NAMES) | {row["signal"] for row in read_pin_map()}


def designator_symbols():
    """Symbol identifier per designator: every BOM designator plus the module-holes reference."""
    symbols = {designator: part["Symbol"] for designator, part in read_designator_parts().items()}
    symbols[MODULE_HOLES_REFERENCE] = MODULE_HOLES_SYMBOL
    return symbols


def has_polarity(pins):
    """True for a two-pin symbol whose pins are named K and A (or either)."""
    return len(pins) == 2 and bool(POLARITY_PIN_NAMES & set(pins.values()))


def mcu_pins_in_pin_map():
    """LQFP144 pin numbers the footprint doc section 8 table breaks out to holes (as strings)."""
    return {row["lqfp144"] for row in read_pin_map() if row["lqfp144"].isdigit()}


class CheckReport:
    """PASS / FAIL / INFO lines in the format check_pinmap.py prints; ALL CHECKS PASSED only without a FAIL."""

    def __init__(self):
        self.failures = 0

    def check(self, passed, text):
        print(("PASS  " if passed else "FAIL  ") + text)
        if not passed:
            self.failures += 1
        return passed

    def info(self, text):
        print("INFO  " + text)

    def run(self, name, function):
        """Run one check function; an exception becomes a FAIL line instead of a crash."""
        try:
            function()
        except Exception as error:  # a check that cannot run has failed
            self.check(False, f"{name}: {type(error).__name__}: {error}")

    def finish(self):
        if self.failures:
            print(f"{self.failures} check(s) FAILED")
            return 1
        print("ALL CHECKS PASSED")
        return 0


def corner_holes(pin_map):
    """The four holes farthest out: outer rows at positions 1 and 28."""
    outer = [row for row in pin_map if row["row"] == "outer"]
    return [row for row in outer if row["position"] in (1, max(r["position"] for r in outer))]


def self_test():
    report = CheckReport()

    def coordinates():
        pin_map = read_pin_map()
        corners = corner_holes(pin_map)
        report.check(len(corners) == 4, f"four corner holes in the section 8 table (found {len(corners)})")
        round_trip = [(row["x"], row["y"]) for row in corners
                      if document_position(*kicad_position(row["x"], row["y"])) != (row["x"], row["y"])]
        report.check(not round_trip, f"document_position(kicad_position(x, y)) == (x, y) at the corners (wrong: {round_trip})")
        upper = [row for row in corners if row["y"] > 0]
        flipped = [(row["x"], row["y"]) for row in upper
                   if not kicad_position(row["x"], row["y"])[1] < BOARD_CENTER_MILLIMETERS[1]]
        report.check(bool(upper) and not flipped,
                     f"a hole with positive document y lies above the board centre in KiCad (y smaller) (wrong: {flipped})")

    def designators():
        bill = read_bill_of_materials()
        parts = read_designator_parts()
        listed = [designator.strip() for row in bill for designator in row["Designator"].split(",")]
        quantity = sum(int(row["Quantity"]) for row in bill)
        report.check(sorted(parts) == sorted(listed) and len(listed) == len(set(listed)),
                     f"read_designator_parts() designators = BOM.csv designators ({len(parts)} vs {len(listed)})")
        report.check(len(parts) == quantity, f"designator count {len(parts)} = sum of Quantity {quantity}")
        report.check(MODULE_HOLES_REFERENCE not in parts,
                     f"BOM.csv does not use the module-holes reference {MODULE_HOLES_REFERENCE}")
        report.check(bool(MODULE_HOLES_SYMBOL), f"module-holes symbol from parts.csv: {MODULE_HOLES_SYMBOL}")

    def library_entries():
        parts = read_designator_parts()
        symbols = {part["Symbol"] for part in parts.values()} | {MODULE_HOLES_SYMBOL}
        footprints = {part["Footprint"] for part in parts.values()} | {read_parts_table()["module"]["Footprint"]}
        missing = sorted({name for name in symbols if not symbol_exists(name)}
                         | {name for name in footprints if not footprint_exists(name)})
        report.check(not missing, f"every Symbol and Footprint resolves to the project library or /usr/share/kicad "
                                  f"(missing: {missing or 'none'})")

    def symbol_pin_reader():
        resistor = symbol_pins("Device:R")
        report.check(resistor == {"1": "~", "2": "~"}, f"symbol_pins('Device:R') = {resistor} (bundled, flattened)")
        parts = read_designator_parts()
        receptacle = symbol_pins(parts["J1"]["Symbol"])
        report.check(len(receptacle) == 25 and receptacle.get("SHIELD") == "SHIELD",
                     f"symbol_pins(J1) has 25 pins, SHIELD among them ({len(receptacle)} pins)")
        mcu = symbol_pins(next(part["Symbol"] for part in parts.values()
                               if part["Manufacturer Part"] == MCU_MANUFACTURER_PART))
        report.check(len(mcu) == 144 and mcu.get("27") == "NRST" and mcu.get("15") == "VLXSMPS",
                     f"symbol_pins(MCU) has 144 pins, 27 = NRST, 15 = VLXSMPS ({len(mcu)} pins)")
        holes = symbol_pins(MODULE_HOLES_SYMBOL)
        rail = sorted({name for number, name in holes.items() if not number.startswith(("L-", "R-"))})
        report.check(len(holes) == 124 and rail == ["RAIL_GND", "VIN"],
                     f"symbol_pins(module holes): 124 pads over all units, rail pads named {rail} ({len(holes)} pads)")
        empty = sorted({part["Symbol"] for part in parts.values() if not symbol_pins(part["Symbol"])})
        report.check(not empty, f"symbol_pins() finds pins for every BOM symbol (none: {empty or 'none'})")

    def pin_tie_table():
        rows = read_pin_tie_rows()
        report.info(f"{PIN_TIES_PATH.name}: {len(rows)} rows")
        bill = read_bill_of_materials()
        symbols = designator_symbols()
        pins_by_designator = {designator: symbol_pins(symbol) for designator, symbol in symbols.items()}
        net_names = pin_tie_net_names()

        bad_kinds = sorted({row["Kind"] for row in rows} - set(PIN_TIE_KINDS))
        report.check(not bad_kinds, f"every Kind is one of {', '.join(PIN_TIE_KINDS)} (other: {bad_kinds or 'none'})")
        identifiers = [row["Identifier"] for row in rows]
        repeated = sorted({name for name in identifiers if identifiers.count(name) > 1})
        report.check(all(identifiers) and not repeated,
                     f"every Identifier is present and unique (repeated: {repeated or 'none'})")
        empty_text = [row["Identifier"] for row in rows if not row["Source"].strip() or not row["Reason"].strip()]
        report.check(not empty_text, f"no Source or Reason is empty (empty: {empty_text or 'none'})")

        # Every pin reference: designator in BOM.csv (or the module holes) and a pin number its symbol has.
        references = []  # (row identifier, reference, place)
        node_uses = {}
        bad_ends = []
        for row in rows:
            kind = row["Kind"]
            if kind in ("same_net", "different_net"):
                references += [(row["Identifier"], row["First"], "First"), (row["Identifier"], row["Second"], "Second")]
            elif kind in ("net_named", "no_connect"):
                references.append((row["Identifier"], row["First"], "First"))
            elif kind == "part_between":
                ends = part_between_ends(row)
                if len(ends) != 2:
                    bad_ends.append(f"{row['Identifier']}: {len(ends)} ends")
                for end in ends:
                    if end.startswith(NODE_PREFIX):
                        if not end[len(NODE_PREFIX):].strip():
                            bad_ends.append(f"{row['Identifier']}: empty node name")
                        node_uses[end] = node_uses.get(end, 0) + 1
                    elif end not in net_names:
                        references.append((row["Identifier"], end, "end"))
        unknown = []
        for identifier, reference, place in references:
            try:
                designator, pin_number = split_pin_reference(reference)
            except ValueError:
                unknown.append(f"{identifier}: {reference!r}")
                continue
            pins = pins_by_designator.get(designator)
            if pins is None or pin_number not in pins:
                unknown.append(f"{identifier}: {reference}")
            elif place == "end" and designator != MODULE_HOLES_REFERENCE and len(pins) < 3:
                bad_ends.append(f"{identifier}: {reference} is a pin of a two-pin part")
        report.check(not unknown, f"every pin reference ({len(references)}) names a BOM designator or "
                                  f"{MODULE_HOLES_REFERENCE} and a pin its symbol has (unknown: {unknown or 'none'})")
        single_nodes = sorted(name for name, count in node_uses.items() if count < 2)
        report.check(not bad_ends and not single_nodes,
                     f"part_between: two ends each, ends are a pin of a part with three or more pins, a module-holes "
                     f"pad, a fixed net name or a node used at least twice (wrong: {bad_ends or 'none'}; "
                     f"node used once: {single_nodes or 'none'})")
        bad_names = [row["Identifier"] for row in rows if row["Kind"] == "net_named" and row["Second"] not in net_names]
        report.check(not bad_names, f"net_named rows name {', '.join(RAIL_NET_NAMES)} or a section 8 signal "
                                    f"(other: {bad_names or 'none'})")
        bad_no_connect = [row["Identifier"] for row in rows if row["Kind"] == "no_connect" and row["Second"]]
        bad_pairs = [row["Identifier"] for row in rows
                     if row["Kind"] in ("same_net", "different_net") and row["First"] == row["Second"]]
        report.check(not bad_no_connect and not bad_pairs,
                     f"no_connect rows leave Second empty; same_net/different_net rows join two different pins "
                     f"(wrong: {bad_no_connect + bad_pairs or 'none'})")

        # part_between: one row per placement of every two-pin part without polarity.
        two_pin_parts = {}
        three_pin_rows = []
        parts_table = read_parts_table()
        for row in bill:
            pins = symbol_pins(parts_table[row["ID"]]["Symbol"])
            if len(pins) == 2 and not has_polarity(pins):
                two_pin_parts[row["Manufacturer Part"]] = int(row["Quantity"])
            elif len(pins) >= 3:
                three_pin_rows.append(row)
        between_counts = {}
        for row in rows:
            if row["Kind"] == "part_between":
                between_counts[row["First"]] = between_counts.get(row["First"], 0) + 1
        not_two_pin = sorted(set(between_counts) - set(two_pin_parts))
        report.check(not not_two_pin, f"part_between rows name the Manufacturer Part of a two-pin part without "
                                      f"polarity (other: {not_two_pin or 'none'})")
        wrong_counts = {part: (between_counts.get(part, 0), quantity) for part, quantity in two_pin_parts.items()
                        if between_counts.get(part, 0) != quantity}
        report.check(not wrong_counts, f"part_between rows per two-pin part without polarity = BOM Quantity, "
                                       f"{len(two_pin_parts)} parts (rows, Quantity wrong: {wrong_counts or 'none'})")

        # role: one row per designator of a part with three or more pins whose BOM row has several designators.
        needing_role = {designator.strip() for row in three_pin_rows if int(row["Quantity"]) > 1
                        for designator in row["Designator"].split(",")}
        role_rows = [row for row in rows if row["Kind"] == "role"]
        role_designators = [row["First"] for row in role_rows]
        report.check(sorted(role_designators) == sorted(needing_role) and all(row["Second"].strip() for row in role_rows),
                     f"one role row with a sentence for each designator of a multi-designator part with three or more "
                     f"pins (needed {sorted(needing_role)}, found {sorted(role_designators)})")
        report.check(read_designator_roles() == {row["First"]: row["Second"] for row in role_rows}
                     and len(read_pin_ties()) == len(rows) - len(role_rows),
                     "read_designator_roles() holds the role rows and read_pin_ties() every other row")

        # Coverage: every pin of every part with a polarity or three or more pins, MCU section 8 pins excepted.
        mentioned = {reference for _, reference, _ in references}
        exempt_mcu_pins = mcu_pins_in_pin_map()
        uncovered = []
        for designator, part in read_designator_parts().items():
            pins = pins_by_designator[designator]
            if len(pins) < 3 and not has_polarity(pins):
                continue
            for pin_number in pins:
                if part["Manufacturer Part"] == MCU_MANUFACTURER_PART and pin_number in exempt_mcu_pins:
                    continue
                if f"{designator}.{pin_number}" not in mentioned:
                    uncovered.append(f"{designator}.{pin_number}")
        report.check(not uncovered, f"every pin of every part with a polarity or three or more pins is in a row, "
                                    f"MCU pins in the section 8 table excepted (missing: {uncovered or 'none'})")

        # Consistency: same_net groups carry at most one name, different_net never inside one group,
        # and a no_connect pin is in no other row.
        parent = {}

        def root(item):
            parent.setdefault(item, item)
            while parent[item] != item:
                parent[item] = parent[parent[item]]
                item = parent[item]
            return item

        for row in rows:
            if row["Kind"] == "same_net":
                parent[root(row["First"])] = root(row["Second"])
            elif row["Kind"] == "net_named":
                parent[root(row["First"])] = root("net " + row["Second"])
        names_by_group = {}
        for item in list(parent):
            if item.startswith("net "):
                names_by_group.setdefault(root(item), set()).add(item[4:])
        clashing = sorted(sorted(names) for names in names_by_group.values() if len(names) > 1)
        joined = [row["Identifier"] for row in rows
                  if row["Kind"] == "different_net" and root(row["First"]) == root(row["Second"])]
        no_connect_pins = {row["First"] for row in rows if row["Kind"] == "no_connect"}
        kind_by_identifier = {row["Identifier"]: row["Kind"] for row in rows}
        reused = sorted(reference for identifier, reference, _ in references
                        if reference in no_connect_pins and kind_by_identifier[identifier] != "no_connect")
        report.check(not clashing and not joined and not reused,
                     f"rows agree: no net carries two names (clash: {clashing or 'none'}), no different_net pair is "
                     f"joined by same_net rows (joined: {joined or 'none'}), no no_connect pin is in another row "
                     f"(reused: {reused or 'none'})")

    report.run("coordinates", coordinates)
    report.run("designators", designators)
    report.run("library entries", library_entries)
    report.run("symbol pins", symbol_pin_reader)
    report.run("pin ties", pin_tie_table)
    return report.finish()


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        raise SystemExit(__doc__)
    sys.exit(self_test())
