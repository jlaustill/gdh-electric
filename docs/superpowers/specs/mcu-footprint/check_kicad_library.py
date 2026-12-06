#!/usr/bin/env python3
"""Check the mcu-stm32h725 v0.0.1 KiCad libraries in modules/mcu-stm32h725/v0.0.1/kicad/.

The files in kicad/ are the source of truth. Run this after any edit to them. build_kicad_library.py is their
provenance record; do not re-run the build over hand edits. This script only reads kicad/. It checks:
- kicad-cli parses both libraries (sym/fp upgrade into the scratch directory) and plots every footprint and
  symbol unit to SVG there;
- every BOM.csv ID has a parts.csv row, and every Symbol and Footprint named there exists (project library or the
  KiCad 9 bundled libraries). Non-generic parts must resolve in the project library;
- each symbol's pin numbers equal its footprint's pad numbers (pads that repeat a number, unnumbered paste pads
  and NPTH pads are listed separately);
- symbol fields against BOM.csv, and every symbol's Datasheet link works: a part symbol's must be
  ${KIPRJMOD}/../datasheets/<file> with ${KIPRJMOD} expanded to the kicad/ folder; the module symbol's must be the
  footprint doc's GitHub URL on main, whose path exists in this working tree. Any other form fails;
- footprints marked "copied unchanged" in parts.csv are byte-identical to the bundled KiCad file;
- the STM32H725ZGTx pin names against DS13311 Table 8 (through check_pinmap.parse_table8; needs pdftotext);
- the USB-C slot geometry from the written file against the Molex drawing. With --easyeda-usb-c it also
  compares the contact and hole centres with an easyeda2kicad conversion of LCSC C565324 (untrusted data, only
  parsed); without it, that comparison is skipped and counted as neither PASS nor FAIL;
- no /tmp or /home path in the kicad/ files.

Usage:
    python3 -I check_kicad_library.py [--kicad-directory DIR] [--scratch-directory DIR] [--easyeda-usb-c FILE]

Stdlib only. Bundled libraries: KICAD9_SYMBOL_DIR / KICAD9_FOOTPRINT_DIR, default /usr/share/kicad/symbols and
/usr/share/kicad/footprints. Exit status 0 means every check passed.
"""

import argparse
import csv
import importlib.util
import os
import pathlib
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True  # leave no __pycache__ beside the committed scripts
SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIRECTORY))  # `python3 -I` leaves the script's own directory off sys.path

import s_expression  # noqa: E402

REPOSITORY = SCRIPT_DIRECTORY.parents[3]
MODULE_VERSION = REPOSITORY / "modules" / "mcu-stm32h725" / "v0.0.1"
LIBRARY_NAME = "gdh-mcu-stm32h725"
BUNDLED_SYMBOLS = pathlib.Path(os.environ.get("KICAD9_SYMBOL_DIR", "/usr/share/kicad/symbols"))
BUNDLED_FOOTPRINTS = pathlib.Path(os.environ.get("KICAD9_FOOTPRINT_DIR", "/usr/share/kicad/footprints"))
GENERIC_SYMBOLS = ("Device:C", "Device:R", "Device:FerriteBead_Small")
COPIED_FOOTPRINT_PATTERN = re.compile(r"footprint: KiCad [\d.]+ ([\w.-]+):(\S+) \(copied unchanged\)")
USB_C_FOOTPRINT = "USB_C_Receptacle_Molex_201267-0005"
MODULE_FOOTPRINT = "GDH_MCU_STM32H725_Module"
MODULE_SYMBOL = "GDH_MCU_STM32H725_Module"
PROJECT_VARIABLE = "${KIPRJMOD}/"
PROJECT_DATASHEET_PREFIX = "${KIPRJMOD}/../"
GITHUB_BLOB_PREFIX = "https://github.com/jlaustill/gdh-electric/blob/main/"


class Report:
    def __init__(self):
        self.failures = 0

    def check(self, passed, message):
        print(("PASS  " if passed else "FAIL  ") + message)
        if not passed:
            self.failures += 1

    def skip(self, message):
        print("SKIP  " + message + ": skipped")


# ---------------------------------------------------------------- library access

def symbol_table(path):
    tree = s_expression.parse(path.read_text(encoding="utf-8"))
    return {node[1]: node for node in s_expression.children(tree, "symbol")}


def resolve_symbol(library_and_name, project_symbols, cache):
    library, name = library_and_name.split(":", 1)
    if library == LIBRARY_NAME:
        return project_symbols.get(name)
    if library not in cache:
        path = BUNDLED_SYMBOLS / (library + ".kicad_sym")
        cache[library] = symbol_table(path) if path.exists() else {}
    symbol = cache[library].get(name)
    while symbol is not None and s_expression.child(symbol, "extends") is not None:
        symbol = cache[library].get(s_expression.child(symbol, "extends")[1])
    return symbol


def footprint_path(library_and_name, kicad_directory):
    library, name = library_and_name.split(":", 1)
    if library == LIBRARY_NAME:
        return kicad_directory / (LIBRARY_NAME + ".pretty") / (name + ".kicad_mod")
    return BUNDLED_FOOTPRINTS / (library + ".pretty") / (name + ".kicad_mod")


def pins_of(symbol):
    found = []

    def walk(node):
        for item in node:
            if isinstance(item, list) and item:
                if item[0] == "pin":
                    found.append((s_expression.child(item, "number")[1], s_expression.child(item, "name")[1]))
                else:
                    walk(item)
    walk(symbol)
    return found


def pads_of(path):
    tree = s_expression.parse(path.read_text(encoding="utf-8"))
    numbered, unnumbered, mechanical = [], [], []
    for pad in s_expression.children(tree, "pad"):
        number, kind = pad[1], pad[2]
        layers = s_expression.child(pad, "layers")[1:]
        if kind == "np_thru_hole":
            mechanical.append(number)
        elif number == "":
            unnumbered.append("/".join(layers))
        else:
            numbered.append(number)
    return numbered, unnumbered, mechanical


# ---------------------------------------------------------------- kicad-cli

def run_kicad_cli(arguments):
    result = subprocess.run(["kicad-cli"] + arguments, capture_output=True, text=True)
    return result.returncode, (result.stdout + result.stderr)


def check_kicad_cli(kicad_directory, scratch, project_symbols, project_footprints, report):
    symbol_library = kicad_directory / (LIBRARY_NAME + ".kicad_sym")
    footprint_library = kicad_directory / (LIBRARY_NAME + ".pretty")
    upgraded_symbols = scratch / "upgraded.kicad_sym"
    upgraded_symbols.unlink(missing_ok=True)
    status, _ = run_kicad_cli(["sym", "upgrade", "--force", "-o", str(upgraded_symbols), str(symbol_library)])
    report.check(status == 0 and upgraded_symbols.is_file(), f"kicad-cli sym upgrade parses the symbol library "
                 f"(exit {status})")
    upgraded_footprints = scratch / "upgraded.pretty"
    status, _ = run_kicad_cli(["fp", "upgrade", "--force", "-o", str(upgraded_footprints), str(footprint_library)])
    written = len(list(upgraded_footprints.glob("*.kicad_mod"))) if upgraded_footprints.exists() else 0
    report.check(status == 0 and written == len(project_footprints),
                 f"kicad-cli fp upgrade parses the footprint library (exit {status}, {written} footprints written)")
    footprint_svgs = scratch / "svg-footprints"
    footprint_svgs.mkdir(parents=True, exist_ok=True)
    status, _ = run_kicad_cli(["fp", "export", "svg", "-o", str(footprint_svgs), str(footprint_library)])
    plotted = sorted(path.stem for path in footprint_svgs.glob("*.svg"))
    report.check(status == 0 and plotted == project_footprints,
                 f"kicad-cli fp export svg: {len(plotted)} SVGs for {len(project_footprints)} footprints (exit {status})")
    symbol_svgs = scratch / "svg-symbols"
    symbol_svgs.mkdir(parents=True, exist_ok=True)
    status, _ = run_kicad_cli(["sym", "export", "svg", "-o", str(symbol_svgs), str(symbol_library)])
    unit_total = sum(max(1, len({unit[1].rsplit("_", 2)[1] for unit in s_expression.children(symbol, "symbol")}
                                - {"0"}))
                     for symbol in project_symbols.values())
    plotted_units = len(list(symbol_svgs.glob("*.svg")))
    report.check(status == 0 and plotted_units == unit_total,
                 f"kicad-cli sym export svg: {plotted_units} SVGs for {len(project_symbols)} symbols ({unit_total} units, "
                 f"exit {status})")


# ---------------------------------------------------------------- parts

def check_parts(kicad_directory, bill, parts, project_symbols, project_footprints, report):
    cache = {}
    print(f"\nproject library: {len(project_symbols)} symbols, {len(project_footprints)} footprints")
    print(f"{'ID':<7}{'Symbol':<42}{'pins':>5}  {'Footprint':<70}{'pads':>5}  result")
    used_symbols, used_footprints = set(), set()
    row_failures = 0
    for row in parts:
        symbol = resolve_symbol(row["Symbol"], project_symbols, cache)
        path = footprint_path(row["Footprint"], kicad_directory)
        problems = []
        if symbol is None:
            problems.append("symbol not found")
        if not path.exists():
            problems.append("footprint not found")
        generic = row["Symbol"].split(":")[0] != LIBRARY_NAME
        if generic and row["Symbol"] not in GENERIC_SYMBOLS:
            problems.append("non-generic part outside the project library")
        if not generic and row["Footprint"].split(":")[0] != LIBRARY_NAME:
            problems.append("project symbol with a bundled footprint")
        pin_count = pad_count = 0
        notes = []
        if symbol is not None and path.exists():
            pins = pins_of(symbol)
            numbered, unnumbered, mechanical = pads_of(path)
            pin_numbers = sorted({number for number, _ in pins})
            pad_numbers = sorted(set(numbered))
            pin_count, pad_count = len(pin_numbers), len(pad_numbers)
            if pin_numbers != pad_numbers:
                problems.append(f"pin numbers {sorted(set(pin_numbers) - set(pad_numbers))} without pad, pad numbers "
                                f"{sorted(set(pad_numbers) - set(pin_numbers))} without pin")
            if len(numbered) != len(pad_numbers):
                notes.append(f"{len(numbered)} numbered pads ({len(numbered) - len(pad_numbers)} repeat a number)")
            if unnumbered:
                notes.append(f"{len(unnumbered)} unnumbered ({', '.join(sorted(set(unnumbered)))})")
            if mechanical:
                notes.append(f"{len(mechanical)} NPTH")
            if len(pins) != len(pin_numbers):
                notes.append(f"{len(pins)} pin entries")
            if not generic:
                used_symbols.add(row["Symbol"].split(":")[1])
                used_footprints.add(row["Footprint"].split(":")[1])
                footprint_field = s_expression.property_value(symbol, "Footprint")
                if footprint_field != row["Footprint"]:
                    problems.append(f"symbol Footprint field {footprint_field!r} differs from parts.csv")
        result = "ok" if not problems else "; ".join(problems)
        if notes:
            result += f" [{'; '.join(notes)}]"
        print(f"{row['ID']:<7}{row['Symbol']:<42}{pin_count:>5}  {row['Footprint']:<70}{pad_count:>5}  {result}")
        row_failures += bool(problems)
    report.check(row_failures == 0, f"every parts.csv row: symbol and footprint exist, pin numbers = pad numbers "
                 f"({row_failures} row(s) with problems)")
    report.check(used_symbols == set(project_symbols), f"every project symbol is used by a parts.csv row (unused: "
                 f"{sorted(set(project_symbols) - used_symbols) or 'none'})")
    report.check(used_footprints == set(project_footprints), f"every project footprint is used by a parts.csv row "
                 f"(unused: {sorted(set(project_footprints) - used_footprints) or 'none'})")


def datasheet_link_problem(symbol_name, link, kicad_directory):
    """None if the link works, else the reason. Part symbols: ${KIPRJMOD}/... expanded to the kicad/ folder (the
    module's KiCad project). The module symbol, which carrier projects use with their own ${KIPRJMOD}: the GitHub
    URL on main of a file that exists in this working tree."""
    if symbol_name == MODULE_SYMBOL:
        if not link.startswith(GITHUB_BLOB_PREFIX):
            return f"not a {GITHUB_BLOB_PREFIX} URL"
        repository_path = link[len(GITHUB_BLOB_PREFIX):]
        if not (REPOSITORY / repository_path).is_file():
            return f"{repository_path} does not exist in the working tree"
        return None
    if not link.startswith(PROJECT_DATASHEET_PREFIX):
        return f"does not start with {PROJECT_DATASHEET_PREFIX}"
    expanded = kicad_directory / link[len(PROJECT_VARIABLE):]
    if not expanded.is_file():
        return f"{expanded} is not a file"
    return None


def check_fields(kicad_directory, bill, parts, project_symbols, report):
    missing_fields, datasheet_problems = [], []
    for name, symbol in sorted(project_symbols.items()):
        for field in ("Value", "Footprint", "Datasheet", "Manufacturer", "Manufacturer Part", "LCSC"):
            if s_expression.property_value(symbol, field) is None:
                missing_fields.append(f"{name}:{field}")
        datasheet = s_expression.property_value(symbol, "Datasheet") or ""
        problem = datasheet_link_problem(name, datasheet, kicad_directory)
        if problem:
            datasheet_problems.append(f"{name}: {datasheet!r} {problem}")
    report.check(not missing_fields, f"every project symbol has Value, Footprint, Datasheet, Manufacturer, "
                 f"Manufacturer Part, LCSC (missing: {missing_fields or 'none'})")
    report.check(not datasheet_problems, f"every project symbol's Datasheet link works ({len(project_symbols)}): parts "
                 f"{PROJECT_DATASHEET_PREFIX}datasheets/<file> with ${{KIPRJMOD}} = the kicad/ folder, the module "
                 f"symbol a {GITHUB_BLOB_PREFIX} URL of a file in this working tree "
                 f"(problems: {datasheet_problems or 'none'})")
    bad_bom = [row["Datasheet"] for row in bill.values() if not (MODULE_VERSION / row["Datasheet"]).is_file()]
    report.check(not bad_bom, f"every BOM.csv Datasheet ({len(bill)} rows, incl. the generic passives) exists "
                 f"(missing: {bad_bom or 'none'})")
    mismatches = []
    for row in parts:
        if row["ID"] in bill and row["Symbol"].startswith(LIBRARY_NAME + ":"):
            symbol = project_symbols[row["Symbol"].split(":")[1]]
            bom_row = bill[row["ID"]]
            lcsc = bom_row["Supplier Part"] if bom_row["Supplier"] == "LCSC" else ""
            for field, expected in (("Datasheet", PROJECT_DATASHEET_PREFIX + bom_row["Datasheet"]),
                                    ("Manufacturer Part", bom_row["Manufacturer Part"]), ("LCSC", lcsc)):
                if s_expression.property_value(symbol, field) != expected:
                    mismatches.append(f"{row['ID']} {field}")
    report.check(not mismatches, f"project symbol Datasheet (= {PROJECT_DATASHEET_PREFIX} + BOM.csv) / Manufacturer "
                 f"Part / LCSC = BOM.csv "
                 f"(mismatches: {mismatches or 'none'})")


def check_copied_footprints(kicad_directory, parts, report):
    copied = {}
    for row in parts:
        match = COPIED_FOOTPRINT_PATTERN.search(row["Source"])
        if match:
            copied[match.group(2)] = BUNDLED_FOOTPRINTS / (match.group(1) + ".pretty") / (match.group(2) + ".kicad_mod")
    different = [name for name, source in sorted(copied.items())
                 if not source.is_file() or source.read_bytes()
                 != (kicad_directory / (LIBRARY_NAME + ".pretty") / (name + ".kicad_mod")).read_bytes()]
    report.check(copied and not different, f"{len(copied)} footprints marked 'copied unchanged' are byte-identical to "
                 f"the bundled KiCad files (different: {different or 'none'})")


def check_microcontroller_pins(project_symbols, report):
    module_specification = importlib.util.spec_from_file_location("check_pinmap", SCRIPT_DIRECTORY / "check_pinmap.py")
    check_pinmap = importlib.util.module_from_spec(module_specification)
    module_specification.loader.exec_module(check_pinmap)
    table8 = check_pinmap.parse_table8(check_pinmap.load_datasheet_lines(MODULE_VERSION / "datasheets/STM32H725ZGT3.pdf"))
    symbol_pins = dict(pins_of(project_symbols["STM32H725ZGTx"]))

    def first_name_part(name):
        return re.split(r"[-(]", name)[0].strip()
    disagreements = [f"{number}: Table 8 {table8.get(number, {}).get('name', '')!r} / symbol "
                     f"{symbol_pins.get(str(number), '')!r}" for number in range(1, 145)
                     if first_name_part(table8.get(number, {}).get("name", ""))
                     != first_name_part(symbol_pins.get(str(number), ""))]
    report.check(len(table8) == 144 and len(symbol_pins) == 144 and not disagreements,
                 f"STM32H725ZGTx symbol pin names = DS13311 Table 8 for pins 1-144 (first name part compared; "
                 f"disagreements: {disagreements or 'none'})")


# ---------------------------------------------------------------- USB-C

def holes_and_copper(path):
    """Per pad: number, hole centre (= pad position in KiCad), copper centre (= position + drill offset), size,
    drill size. Rotation is zero in every pad checked here."""
    tree = s_expression.parse(path.read_text(encoding="utf-8"))
    result = []
    for pad in s_expression.children(tree, "pad"):
        at = s_expression.child(pad, "at")
        x, y = float(at[1]), float(at[2])
        drill = s_expression.child(pad, "drill")
        offset = s_expression.child(drill, "offset") if drill else None
        offset_x, offset_y = (float(offset[1]), float(offset[2])) if offset else (0.0, 0.0)
        size = s_expression.child(pad, "size")
        drill_size = None
        if drill:
            values = [float(item) for item in drill[1:] if not isinstance(item, list) and item != "oval"]
            drill_size = (values[0], values[-1])
        result.append({"number": pad[1], "kind": pad[2], "hole": (x, y), "copper": (x + offset_x, y + offset_y),
                       "size": (float(size[1]), float(size[2])), "drill": drill_size})
    return result


def check_usb_c(kicad_directory, easyeda_path, report):
    """Molex drawing 2012670005 PSD 000 revision C2, sheet 2: rear slots 8.64 apart, front slots 9.24 apart and
    5.36 ahead of the rear ones, front copper 1.25 behind and 0.25 ahead of its 2.10 slot, PCB edge 7.13 ahead of
    the rear slots."""
    pads = holes_and_copper(kicad_directory / (LIBRARY_NAME + ".pretty") / (USB_C_FOOTPRINT + ".kicad_mod"))
    slots = [pad for pad in pads if pad["kind"] == "thru_hole"]
    rear = sorted((pad for pad in slots if pad["size"][1] == 2.1), key=lambda pad: pad["hole"][0])
    front = sorted((pad for pad in slots if pad["size"][1] == 3.6), key=lambda pad: pad["hole"][0])
    if len(rear) != 2 or len(front) != 2:
        report.check(False, f"USB-C: expected 2 rear and 2 front shell slots, found {len(rear)} and {len(front)}")
        return
    board_edge_y = rear[0]["hole"][1] + 7.13

    def near(first, second):
        return abs(first - second) < 0.0011
    behind = [pad["hole"][1] - pad["drill"][1] / 2 - (pad["copper"][1] - pad["size"][1] / 2) for pad in front]
    ahead = [pad["copper"][1] + pad["size"][1] / 2 - (pad["hole"][1] + pad["drill"][1] / 2) for pad in front]
    copper_front = [pad["copper"][1] + pad["size"][1] / 2 for pad in front]
    passed = (all(pad["number"] == "SHIELD" for pad in slots)
              and all(near(pad["hole"][1] - rear[0]["hole"][1], 5.36) for pad in front)
              and near(rear[1]["hole"][0] - rear[0]["hole"][0], 8.64)
              and near(front[1]["hole"][0] - front[0]["hole"][0], 9.24)
              and all(near(value, 1.25) for value in behind) and all(near(value, 0.25) for value in ahead)
              and all(value < board_edge_y for value in copper_front)
              and all(pad["drill"] == (0.6, 2.1) for pad in front) and all(pad["drill"] == (0.6, 1.6) for pad in rear))
    report.check(passed,
                 f"USB-C (written file; hole = pad position, copper = position + drill offset): front minus rear hole "
                 f"{front[0]['hole'][1] - rear[0]['hole'][1]:.2f} (drawing 5.36); slot spacing rear "
                 f"{rear[1]['hole'][0] - rear[0]['hole'][0]:.2f} / front {front[1]['hole'][0] - front[0]['hole'][0]:.2f}"
                 f" (8.64 / 9.24); front copper {behind[0]:.2f} behind and {ahead[0]:.2f} ahead of the slot "
                 f"(1.25 / 0.25); copper front edge {copper_front[0]:.2f} inside the PCB edge {board_edge_y:.2f}; drills "
                 f"0.60 x 1.60 rear, 0.60 x 2.10 front")

    if easyeda_path is None:
        report.skip("USB-C vs easyeda2kicad conversion (no --easyeda-usb-c given)")
        return
    easyeda = holes_and_copper(easyeda_path)
    reference_y = sum(pad["hole"][1] for pad in pads if pad["number"].startswith("A")) / 12
    easyeda_reference_y = sum(pad["hole"][1] for pad in easyeda if pad["number"].startswith("A")) / 12
    ours = {pad["number"]: (pad["hole"][0], pad["hole"][1] - reference_y) for pad in pads if pad["kind"] == "smd"}
    theirs = {pad["number"]: (pad["hole"][0], pad["hole"][1] - easyeda_reference_y) for pad in easyeda
              if pad["kind"] == "smd"}
    contact_deltas = {number: max(abs(ours[number][0] - theirs[number][0]), abs(ours[number][1] - theirs[number][1]))
                      for number in ours if number in theirs}
    our_slots = sorted((round(pad["hole"][0], 2), round(pad["hole"][1] - reference_y, 2)) for pad in slots)
    their_slots = sorted((round(pad["hole"][0], 2), round(pad["hole"][1] - easyeda_reference_y, 2))
                         for pad in easyeda if pad["kind"] == "thru_hole")
    slot_delta = max(max(abs(first[0] - second[0]), abs(first[1] - second[1]))
                     for first, second in zip(our_slots, their_slots)) if len(our_slots) == len(their_slots) else 99
    report.check(sorted(contact_deltas) == sorted(ours) and max(contact_deltas.values()) < 0.011 and slot_delta < 0.011,
                 f"USB-C vs easyeda2kicad (both measured from the A row): 24 contact centres within "
                 f"{max(contact_deltas.values()):.3f} mm, same numbers on the same side (A1 x {ours['A1'][0]} / "
                 f"{theirs['A1'][0]}, B1 x {ours['B1'][0]} / {theirs['B1'][0]}); 4 hole centres within "
                 f"{slot_delta:.3f} mm. EasyEDA draws the front copper concentric with its hole; ours follows the "
                 f"drawing's 0.50 offset")


# ---------------------------------------------------------------- main

def main():
    parser = argparse.ArgumentParser(description="Check the mcu-stm32h725 v0.0.1 KiCad libraries.")
    parser.add_argument("--kicad-directory", type=pathlib.Path, default=MODULE_VERSION / "kicad",
                        help="directory holding the libraries, parts.csv and the tables (default: %(default)s)")
    parser.add_argument("--scratch-directory", type=pathlib.Path,
                        help="where kicad-cli writes its parse check and SVGs (default: a new temporary directory)")
    parser.add_argument("--easyeda-usb-c", type=pathlib.Path,
                        help="easyeda2kicad conversion of LCSC C565324 to compare the USB-C footprint with (optional)")
    arguments = parser.parse_args()
    kicad_directory = arguments.kicad_directory.resolve()
    scratch = arguments.scratch_directory or pathlib.Path(tempfile.mkdtemp(prefix="gdh-kicad-check-"))
    scratch.mkdir(parents=True, exist_ok=True)
    report = Report()
    print(f"checking {kicad_directory}; kicad-cli output in {scratch}")

    with open(MODULE_VERSION / "BOM.csv", encoding="utf-8") as handle:
        bill = {row["ID"]: row for row in csv.DictReader(handle, delimiter="\t")}
    with open(kicad_directory / "parts.csv", encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        header = reader.fieldnames
        parts = list(reader)
    report.check(header == ["ID", "Manufacturer Part", "Symbol", "Footprint", "Source"], f"parts.csv header {header}")
    part_ids = [row["ID"] for row in parts]
    missing = sorted(set(bill) - set(part_ids), key=int)
    extra = sorted(set(part_ids) - set(bill) - {"module"})
    report.check(not missing and not extra and len(part_ids) == len(set(part_ids)) == len(bill) + 1,
                 f"BOM.csv {len(bill)} IDs, parts.csv {len(part_ids)} rows (BOM IDs + module); missing "
                 f"{missing or 'none'}, extra {extra or 'none'}")
    part_mismatch = [row["ID"] for row in parts if row["ID"] in bill
                     and row["Manufacturer Part"] != bill[row["ID"]]["Manufacturer Part"]]
    report.check(not part_mismatch, f"parts.csv Manufacturer Part = BOM.csv (mismatches: {part_mismatch or 'none'})")

    project_symbols = symbol_table(kicad_directory / (LIBRARY_NAME + ".kicad_sym"))
    project_footprints = sorted(path.stem for path in (kicad_directory / (LIBRARY_NAME + ".pretty")).glob("*.kicad_mod"))
    check_kicad_cli(kicad_directory, scratch, project_symbols, project_footprints, report)
    check_parts(kicad_directory, bill, parts, project_symbols, project_footprints, report)
    check_fields(kicad_directory, bill, parts, project_symbols, report)
    check_copied_footprints(kicad_directory, parts, report)
    check_microcontroller_pins(project_symbols, report)
    check_usb_c(kicad_directory, arguments.easyeda_usb_c, report)

    leaked = [str(path.relative_to(kicad_directory)) for path in kicad_directory.rglob("*")
              if path.is_file() and re.search(r"/tmp/|/home/", path.read_text(encoding="utf-8", errors="replace"))]
    report.check(not leaked, f"no /tmp or /home path in the kicad/ files (found in: {leaked or 'none'})")

    module_pads = pads_of(kicad_directory / (LIBRARY_NAME + ".pretty") / (MODULE_FOOTPRINT + ".kicad_mod"))[0]
    signal = sum(1 for pad in module_pads if pad[:2] in ("L-", "R-"))
    print(f"\nmodule footprint holes: {len(module_pads)} ({signal} signal + {len(module_pads) - signal} rail)")
    print(f"{report.failures} failure(s)")
    return 0 if report.failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
