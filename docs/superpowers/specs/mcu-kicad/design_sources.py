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
import re

import check_pinmap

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

    report.run("coordinates", coordinates)
    report.run("designators", designators)
    report.run("library entries", library_entries)
    return report.finish()


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        raise SystemExit(__doc__)
    sys.exit(self_test())
