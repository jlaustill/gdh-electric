#!/usr/bin/python3
"""The final consistency check of the mcu-stm32h725 v0.0.1 module (KiCad plan Task 12): every check of the KiCad plan
run again, and the cross-file comparisons between the docs, the design tables, the schematic, the board and the
module-folder outputs. The groups run in this order and the check stops at the first group that fails:

- Docs <-> sources: check_pinmap.py, check_kicad_library.py and design_sources.py --self-test pass.
- Docs <-> schematic: a fresh generate_schematic.py run is byte-identical to the committed .kicad_sch, and
  check_netlist.py passes on its netlist.
- Schematic <-> board: ERC and DRC (schematic parity, every severity) pass check_report.py; the parity list is empty.
- Board: check_board.py --stage finished passes.
- BOM <-> schematic: kicad-cli's BOM lists, per Manufacturer Part, the BOM.csv designators; each row's designator count
  is its Quantity.
- BOM <-> board <-> pick-and-place: PickAndPlace.csv lists the BOM.csv designators, each at its placement.csv position
  and rotation; the module-holes footprint is in neither file.
- Outputs <-> schematic and board: a fresh export_outputs.py run compares equal with the committed files; the Edge.Cuts
  Gerber spans the fit-test.scad board size.
- Docs <-> BOM: the row and placement counts of footprint doc section 9 ("BOM status") are BOM.csv's.
- Docs <-> README: the module README's pin table is the footprint doc section 8 pin map, its BOM counts are
  BOM.csv's, and every file it links to exists.
- Datasheets: every BOM Datasheet path is a PDF that exists; every other PDF in datasheets/ is a kept supporting file
  (fabrication-notes.md, "Datasheet folder convention": one copy per part, rejects deleted, two J1 files and the
  TDK capacitor catalog kept).
- Hygiene: no scratch, home or SDD-workspace path in a file committed since the plan began; no __pycache__.

Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B check_outputs.py
Prints one PASS / FAIL / INFO line per check and ends with ALL CHECKS PASSED; the exit status is 0 only without FAIL.
Needs KiCad 9.0.9 (kicad-cli, pcbnew), inkscape, pdftotext (check_pinmap.py) and git.
"""

import csv
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import check_pinmap  # noqa: E402  (design_sources puts mcu-footprint on the path)

SCRIPTS = design_sources.SCRIPT_DIRECTORY
FOOTPRINT_SCRIPTS = SCRIPTS.parent / "mcu-footprint"
MODULE = design_sources.MODULE_VERSION_DIRECTORY
SCHEMATIC_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_sch")
BOARD_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pcb")
PLAN_BASE = "b32450d"  # the commit the KiCad plan started from: every file it committed was added or changed after it
# PDFs in datasheets/ that are not a BOM row's own sheet. The two J1 files stay by the owner's answer to question 8.
# The TDK catalog stays as one copy: the design documents cite its pages for the ten TDK capacitor rows, whose own
# files are TDK's per-part sheets since 2026-12-11 (footprint doc section 9, to-do 2).
KEPT_DATASHEETS = ("2012670005-customer-drawing_RS.pdf", "Molex-USB-Type-C-family_987651-4081.pdf",
                   "TDK-CGA-high-temperature-catalog_20190401.pdf")
LOCAL_PATH = re.compile(rb"(/tmp/|/home/|\.superpowers/)[A-Za-z0-9_.-]")  # a path, not a pattern naming the prefix
POSITION_TOLERANCE = 0.0005  # mm: placement.csv keeps three decimals
BOM_STATUS = re.compile(r"\*\*BOM status:[^\n]*? has (\d+) rows and (\d+) placements")
README_PATH = MODULE / "README.md"
README_PIN_TABLE_HEADER = "| Position | L outer |"
README_BOM_COUNTS = re.compile(r"`BOM\.csv` \| (\d+) rows, (\d+) placements")
README_LINK = re.compile(r"\]\(([^)\s]+)\)")
GERBER_FORMAT = re.compile(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%")
GERBER_OPERATION = re.compile(r"^(?:X(-?\d+))?(?:Y(-?\d+))?D0[123]\*$", re.MULTILINE)


def gerber_extent(text):
    """(width, height) in mm spanned by a Gerber file's coordinates (millimetre units, its own format statement)."""
    found = GERBER_FORMAT.search(text)
    if not found or "%MOMM*%" not in text:
        raise ValueError("not a millimetre Gerber with a format statement")
    scale = 10 ** int(found.group(2))
    x = y = 0
    xs, ys = [], []
    for match in GERBER_OPERATION.finditer(text):
        x = int(match.group(1)) if match.group(1) is not None else x
        y = int(match.group(2)) if match.group(2) is not None else y
        xs.append(x)
        ys.append(y)
    return ((max(xs) - min(xs)) / scale, (max(ys) - min(ys)) / scale)


def bom_status_counts(text):
    """(rows, placements) from the footprint doc's "BOM status" line. Raises ValueError when there is none."""
    found = BOM_STATUS.search(text)
    if not found:
        raise ValueError("no 'BOM status' line with row and placement counts")
    return int(found.group(1)), int(found.group(2))


def split_designators(text):
    return {part.strip() for part in text.split(",") if part.strip()}


def schematic_bill_differences(bom_rows, exported_rows):
    """Differences between BOM.csv rows and kicad-cli's BOM grouped by Manufacturer Part: a part whose designators
    differ, or a BOM row whose designator count is not its Quantity."""
    differences = []
    wanted, found = {}, {}
    for row in bom_rows:
        designators = split_designators(row["Designator"])
        wanted.setdefault(row["Manufacturer Part"], set()).update(designators)
        if len(designators) != int(row["Quantity"]):
            differences.append(f"{row['Manufacturer Part']}: {len(designators)} designators, Quantity {row['Quantity']}")
    for row in exported_rows:
        found.setdefault(row["Manufacturer Part"], set()).update(split_designators(row["Reference"]))
    for part in sorted(set(wanted) | set(found)):
        if wanted.get(part, set()) != found.get(part, set()):
            differences.append(f"{part}: BOM.csv {sorted(wanted.get(part, set()))}, schematic "
                               f"{sorted(found.get(part, set()))}")
    return differences


def millimetres(text):
    if not text.endswith("mm"):
        raise ValueError(f"{text!r} has no mm suffix")
    return float(text[:-2])


def same_angle(first, second):
    return abs((float(first) - float(second) + 180.0) % 360.0 - 180.0) < 1e-6


def pick_and_place_differences(rows, bom_designators, placement, holes_reference):
    """Differences between PickAndPlace.csv rows, the BOM designators and placement.csv ({designator: X, Y, Rotation})."""
    listed = [row["Designator"] for row in rows]
    differences = []
    if set(listed) != set(bom_designators) or len(listed) != len(set(listed)):
        differences.append(f"designators: not in the BOM {sorted(set(listed) - set(bom_designators))}, not listed "
                           f"{sorted(set(bom_designators) - set(listed))}, repeated "
                           f"{sorted({name for name in listed if listed.count(name) > 1})}")
    if holes_reference in listed or holes_reference in bom_designators:
        differences.append(f"the module holes ({holes_reference}) are listed")
    for row in rows:
        place = placement.get(row["Designator"])
        if place is None:
            continue
        x, y = millimetres(row["Mid X"]), millimetres(row["Mid Y"])
        if abs(x - float(place["X"])) > POSITION_TOLERANCE or abs(y - float(place["Y"])) > POSITION_TOLERANCE \
                or not same_angle(row["Rotation"], place["Rotation"]):
            differences.append(f"{row['Designator']}: ({x}, {y}, {row['Rotation']}) against placement.csv "
                               f"({place['X']}, {place['Y']}, {place['Rotation']})")
    return differences


def local_paths(data):
    """The scratch, home and SDD-workspace paths in a file's bytes (each as its prefix and first path character)."""
    return [match.group(0).decode("utf-8", errors="replace") for match in LOCAL_PATH.finditer(data)]


def datasheet_problems(bom_rows, module_directory, kept=KEPT_DATASHEETS):
    """{"missing": BOM Datasheet paths with no file, "not a PDF": files that do not start with %PDF, "neither": PDFs
    in datasheets/ that are no BOM row's sheet and not a kept supporting file}."""
    module_directory = pathlib.Path(module_directory)
    paths = sorted({row["Datasheet"] for row in bom_rows})
    missing = [path for path in paths if not (module_directory / path).is_file()]
    not_pdf = [path for path in paths if (module_directory / path).is_file()
               and not (module_directory / path).read_bytes().startswith(b"%PDF")]
    named = {pathlib.Path(path).name for path in paths}
    neither = sorted(path.name for path in (module_directory / "datasheets").glob("*.pdf")
                     if path.name not in named and path.name not in kept)
    return {"missing": missing, "not a PDF": not_pdf, "neither": neither}


def readme_pin_table_differences(readme_text, pin_rows):
    """Where the module README's pin table departs from the pin map rows: a hole with another name or with none, and
    a (TT) mark that is not the pin map's. A README without the table is one difference."""
    view = check_pinmap.parse_board_view(readme_text, header=README_PIN_TABLE_HEADER, first_signal_column=1)
    if view is None:
        return ["no pin table"]
    holes = {(row["side"], row["row"], row["position"]) for row in pin_rows} | set(view)
    mismatches, wrong_marks = check_pinmap.board_view_differences(view, pin_rows, holes)
    return [f"{side} {row} {position}" for side, row, position in sorted(mismatches)] + wrong_marks


def readme_bom_counts(text):
    """(rows, placements) from the module README's `BOM.csv` line. Raises ValueError when there is none."""
    found = README_BOM_COUNTS.search(text)
    if not found:
        raise ValueError("no 'BOM.csv' line with row and placement counts")
    return int(found.group(1)), int(found.group(2))


def readme_missing_links(text, directory):
    """The link and picture targets of the README that are files and do not exist, read from `directory`. A link to
    a section of the page or to a web address is not a file."""
    targets = sorted({target for target in README_LINK.findall(text)
                      if not target.startswith("#") and "://" not in target})
    return [target for target in targets if not (pathlib.Path(directory) / target.split("#")[0]).exists()]


def run(command, cwd=None):
    """(exit status, output) of one command."""
    result = subprocess.run([str(part) for part in command], capture_output=True, text=True, cwd=cwd)
    return result.returncode, result.stdout + result.stderr


def last_line(output):
    lines = [line for line in output.splitlines() if line.strip() and "Debug:" not in line]
    return lines[-1] if lines else ""


def tool_check(report, group, label, command, passed_text="ALL CHECKS PASSED"):
    """A PASS line when the command exits 0 (and prints passed_text, if given); else FAIL and its last lines."""
    status, output = run(command)
    passed = status == 0 and (passed_text is None or passed_text in output)
    report.check(passed, f"{group}: {label} ({last_line(output)[:120]})")
    if not passed:
        for line in [line for line in output.splitlines() if "Debug:" not in line][-8:]:
            report.info(f"  {line[:200]}")
    return passed


PYTHON = [sys.executable, "-I", "-B"]


def check_docs_and_sources(scratch, report):
    group = "Docs <-> sources"
    tool_check(report, group, "check_pinmap.py", PYTHON + [FOOTPRINT_SCRIPTS / "check_pinmap.py"])
    tool_check(report, group, "check_kicad_library.py", PYTHON + [FOOTPRINT_SCRIPTS / "check_kicad_library.py",
                                                                 "--scratch-directory", scratch / "library"],
               passed_text="0 failure(s)")
    tool_check(report, group, "design_sources.py --self-test", PYTHON + [SCRIPTS / "design_sources.py", "--self-test"])


def check_docs_and_schematic(scratch, report):
    group = "Docs <-> schematic"
    directory = scratch / "schematic"
    if tool_check(report, group, "generate_schematic.py runs", PYTHON + [SCRIPTS / "generate_schematic.py",
                                                                         "--output-directory", directory],
                  passed_text=None):
        fresh = directory / SCHEMATIC_PATH.name
        report.check(fresh.is_file() and fresh.read_bytes() == SCHEMATIC_PATH.read_bytes(),
                     f"{group}: a fresh schematic is byte-identical to the committed {SCHEMATIC_PATH.name}")
    netlist = scratch / "netlist.net"
    status, output = run(["kicad-cli", "sch", "export", "netlist", "-o", netlist, SCHEMATIC_PATH])
    report.check(status == 0, f"{group}: kicad-cli exports the committed schematic's netlist")
    tool_check(report, group, "check_netlist.py", PYTHON + [SCRIPTS / "check_netlist.py", netlist])


def check_schematic_and_board(scratch, report):
    group = "Schematic <-> board"
    erc, drc = scratch / "erc.json", scratch / "drc.json"
    run(["kicad-cli", "sch", "erc", "--severity-all", "--format", "json", "-o", erc, SCHEMATIC_PATH])
    tool_check(report, group, "ERC: check_report.py", PYTHON + [SCRIPTS / "check_report.py", "--kind", "erc", erc])
    run(["kicad-cli", "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", drc, BOARD_PATH])
    tool_check(report, group, "DRC: check_report.py", PYTHON + [SCRIPTS / "check_report.py", "--kind", "drc", drc])
    parity = json.loads(drc.read_text(encoding="utf-8")).get("schematic_parity", ["no report"]) if drc.is_file() \
        else ["no report"]
    report.check(not parity, f"{group}: the DRC's schematic parity list is empty ({len(parity)} entries)")


def check_board(scratch, report):
    tool_check(report, "Board", "check_board.py --stage finished",
               PYTHON + [SCRIPTS / "check_board.py", "--stage", "finished"])


def check_bom_and_schematic(scratch, report):
    group = "BOM <-> schematic"
    exported = scratch / "schematic-bom.csv"
    status, output = run(["kicad-cli", "sch", "export", "bom", "--fields", "Reference,Manufacturer Part",
                          "--labels", "Reference,Manufacturer Part", "--group-by", "Manufacturer Part",
                          "--ref-range-delimiter", "", "-o", exported, SCHEMATIC_PATH])
    if not report.check(status == 0, f"{group}: kicad-cli exports the schematic's BOM"):
        return
    with open(exported, encoding="utf-8", newline="") as handle:
        exported_rows = list(csv.DictReader(handle))
    bom_rows = design_sources.read_bill_of_materials()
    differences = schematic_bill_differences(bom_rows, exported_rows)
    designators = sum(len(split_designators(row["Designator"])) for row in bom_rows)
    quantity = sum(int(row["Quantity"]) for row in bom_rows)
    report.check(not differences and designators == quantity,
                 f"{group}: per Manufacturer Part the schematic lists BOM.csv's designators; {designators} designators, "
                 f"Quantity sum {quantity} (differences: {differences[:4] or 'none'})")


def check_bom_board_and_pick_and_place(scratch, report):
    group = "BOM <-> board <-> pick-and-place"
    with open(MODULE / "PickAndPlace.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    bom_designators = {designator for row in design_sources.read_bill_of_materials()
                       for designator in split_designators(row["Designator"])}
    differences = pick_and_place_differences(rows, bom_designators, design_sources.read_placement(),
                                             design_sources.MODULE_HOLES_REFERENCE)
    report.check(not differences, f"{group}: PickAndPlace.csv lists the {len(bom_designators)} BOM designators at their "
                                  f"placement.csv positions, without the module holes (differences: "
                                  f"{differences[:4] or 'none'})")


def check_outputs_against_design(scratch, report):
    group = "Outputs <-> schematic and board"
    tool_check(report, group, "a fresh export_outputs.py run compares equal with the committed files",
               PYTHON + [SCRIPTS / "export_outputs.py", "--output-directory", scratch / "outputs", "--compare-with",
                         MODULE])
    with zipfile.ZipFile(MODULE / "Gerber.zip") as archive:
        edge = next(name for name in archive.namelist() if "Edge_Cuts" in name)
        width, length = gerber_extent(archive.read(edge).decode("utf-8"))
    import check_board  # the fit-test.scad reader the board checks use
    variables = check_board.scad_variables()
    report.check(abs(width - variables["board_width"]) < 1e-6 and abs(length - variables["board_length"]) < 1e-6,
                 f"{group}: {edge} spans {width} x {length} mm, fit-test.scad's {variables['board_width']} x "
                 f"{variables['board_length']} mm")


def check_docs_and_bom(scratch, report):
    group = "Docs <-> BOM"
    rows, placements = bom_status_counts(design_sources.FOOTPRINT_DOCUMENT.read_text(encoding="utf-8"))
    bom_rows = design_sources.read_bill_of_materials()
    quantity = sum(int(row["Quantity"]) for row in bom_rows)
    report.check((rows, placements) == (len(bom_rows), quantity),
                 f"{group}: footprint doc section 9 states {rows} rows and {placements} placements; BOM.csv has "
                 f"{len(bom_rows)} and {quantity}")


def check_docs_and_readme(scratch, report):
    group = "Docs <-> README"
    text = README_PATH.read_text(encoding="utf-8")
    differences = readme_pin_table_differences(text, design_sources.read_pin_map())
    report.check(not differences, f"{group}: the README's pin table names every hole as the footprint doc section 8 "
                                  f"pin map does, with its (TT) marks (differences: {differences or 'none'})")
    bom_rows = design_sources.read_bill_of_materials()
    counts = (len(bom_rows), sum(int(row["Quantity"]) for row in bom_rows))
    report.check(readme_bom_counts(text) == counts,
                 f"{group}: the README states {readme_bom_counts(text)} rows and placements; BOM.csv has {counts}")
    missing = readme_missing_links(text, MODULE)
    report.check(not missing, f"{group}: every file the README links to exists (missing: {missing or 'none'})")


def check_datasheets(scratch, report):
    problems = datasheet_problems(design_sources.read_bill_of_materials(), MODULE)
    report.check(not any(problems.values()), f"Datasheets: every BOM sheet exists and is a PDF; every other PDF is a "
                                             f"kept supporting file ({problems})")


def check_hygiene(scratch, report):
    group = "Hygiene"
    root = design_sources.REPOSITORY_ROOT
    status, output = run(["git", "diff", "--name-only", "--diff-filter=AM", PLAN_BASE, "HEAD"], cwd=root)
    names = [name for name in output.splitlines() if name.strip()]
    found = {}
    for name in names:
        path = root / name
        if path.is_file():
            data = path.read_bytes()
            if b"\0" not in data[:8192]:  # text only: a PDF or PNG holds no path a reader follows
                hits = local_paths(data)
                if hits:
                    found[name] = hits[:3]
    report.check(status == 0 and not found, f"{group}: no scratch, home or SDD-workspace path in the {len(names)} files "
                                            f"committed since {PLAN_BASE} (found: {found or 'none'})")
    caches = [str(pathlib.Path(directory).relative_to(root)) for directory, subdirectories, _ in os.walk(root)
              if ".git" not in pathlib.Path(directory).relative_to(root).parts
              and pathlib.Path(directory).name == "__pycache__"]
    report.check(not caches, f"{group}: no __pycache__ in the repository ({caches[:4] or 'none'})")


CHECK_GROUPS = [("Docs <-> sources", check_docs_and_sources), ("Docs <-> schematic", check_docs_and_schematic),
                ("Schematic <-> board", check_schematic_and_board), ("Board", check_board),
                ("BOM <-> schematic", check_bom_and_schematic),
                ("BOM <-> board <-> pick-and-place", check_bom_board_and_pick_and_place),
                ("Outputs <-> schematic and board", check_outputs_against_design), ("Docs <-> BOM", check_docs_and_bom),
                ("Docs <-> README", check_docs_and_readme), ("Datasheets", check_datasheets),
                ("Hygiene", check_hygiene)]


def main():
    report = design_sources.CheckReport()
    with tempfile.TemporaryDirectory(prefix="gdh-check-outputs-") as scratch_name:
        scratch = pathlib.Path(scratch_name)
        for name, function in CHECK_GROUPS:
            before = report.failures
            report.run(name, lambda function=function: function(scratch, report))
            if report.failures > before:
                print(f"stopped at '{name}': the groups after it did not run")
                break
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
