#!/usr/bin/python3
"""Write the mcu-stm32h725 v0.0.1 module-folder outputs from the KiCad design (KiCad plan Task 11): PickAndPlace.csv,
Schematic.svg, Schematic.pdf, Gerber.zip, PCB-Top.svg and Picture.png.

- Schematic.svg: kicad-cli's SVG of the one sheet, no drawing sheet; Schematic.pdf is inkscape's PDF of it (CLAUDE.md).
- Gerber.zip: the four copper layers, both masks, both silkscreens, the front paste and Edge.Cuts, the Gerber job file
  and the plated and non-plated Excellon drill files, all from the drill/place origin (the module centre). The files go
  in exactly as KiCad wrote them, creation dates included; the archive has sorted names and a fixed time.
- PickAndPlace.csv: kicad-cli's front position file in the repository's columns (modules/crd-mcp2562): tab-delimited,
  UTF-8, unquoted header, quoted fields, millimetres with the mm suffix, origin the module centre with y up, so the
  numbers equal placement.csv. Footprint and Comment are the BOM's Footprint and Name; Pad X/Y is pad 1's centre, or
  the first pad's for a part without a pad 1.
- PCB-Top.svg: the front copper, mask, silkscreen and Edge.Cuts on an oversized dark rectangle (CLAUDE.md, "Board
  images"), exported from a copy without the order notes on User.Comments, which sit beside the board and would widen
  the page to them.
- Picture.png: kicad-cli's 3D render of the top, a placeholder until a photo of a built board exists.

The SVG files lose the export time in their <title> line and PickAndPlace.csv has none, so two runs give identical bytes
for those three. --compare-with DIR checks the six files against DIR's: equal bytes for the three, the Gerber.zip
entries equal apart from their creation-date lines, and Schematic.pdf and Picture.png present and not empty.
Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B export_outputs.py [--output-directory DIR] [--compare-with DIR] [--board FILE]
Default output directory: modules/mcu-stm32h725/v0.0.1; default board the module's (--board exports the board files
from another copy, such as a scratch one with a deliberate change). Needs KiCad 9.0.9 (kicad-cli, pcbnew) and inkscape.
"""

import argparse
import csv
import difflib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402

BOARD_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pcb")
SCHEMATIC_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_sch")
PROJECT_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pro")
OUTPUT_NAMES = ("PickAndPlace.csv", "Schematic.svg", "Schematic.pdf", "Gerber.zip", "PCB-Top.svg", "Picture.png")
EXACT_OUTPUTS = ("PickAndPlace.csv", "Schematic.svg", "PCB-Top.svg")  # two runs give the same bytes
PRESENT_OUTPUTS = ("Schematic.pdf", "Picture.png")  # checked only for being there and not empty
GERBER_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu", "F.Mask", "B.Mask", "F.Silkscreen", "B.Silkscreen", "F.Paste",
                 "Edge.Cuts")
TOP_VIEW_LAYERS = ("F.Cu", "F.Mask", "F.Silkscreen", "Edge.Cuts")
PICK_AND_PLACE_COLUMNS = ["Designator", "Footprint", "Mid X", "Mid Y", "Ref X", "Ref Y", "Pad X", "Pad Y", "Layer",
                          "Rotation", "Comment"]
DARK_BACKGROUND = '<rect x="-100000" y="-100000" width="200000" height="200000" fill="#1e1e1e"/>'  # as crd-mcp2562's
PICTURE_SIZE = (1000, 1273)  # pixels, the board's 55.88 x 71.12 mm proportions
ARCHIVE_TIME = (1980, 1, 1, 0, 0, 0)  # the earliest time a zip entry can carry
# the lines that carry the export time (KiCad 9.0.9): a Gerber's X2 attribute and its header comment, the job file's
# field, a drill file's header comment and its X2 comment [Task 11 ruling: the last two and the Gerber comment beside
# the plan's three]
EXPORT_TIME_LINES = (re.compile(r"^%TF\.CreationDate,"), re.compile(r"^G04 Created by KiCad .* date "),
                     re.compile(r'^\s*"CreationDate":'), re.compile(r"^; DRILL file .* date "),
                     re.compile(r"^; #@! TF\.CreationDate,"))
TITLE_EXPORT_TIME = re.compile(r"(<title>[^<]*?) date \d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2} ?(</title>)")


def run(command):
    """Run one command; its output is kept and shown only if it fails."""
    result = subprocess.run([str(part) for part in command], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(str(part) for part in command)} failed:\n{result.stdout}{result.stderr}")


def without_export_time(svg):
    """svg with the export time taken out of its <title> line. Raises ValueError when the line has none."""
    text, count = TITLE_EXPORT_TIME.subn(r"\1\2", svg, count=1)
    if count != 1:
        raise ValueError("no <title> line with an export time")
    return text


def with_dark_background(svg):
    """svg with DARK_BACKGROUND as its first drawn element, right after the <desc> line."""
    end = svg.find("</desc>")
    if end < 0:
        raise ValueError("no <desc> line to put the background after")
    end += len("</desc>")
    return svg[:end] + "\n" + DARK_BACKGROUND + svg[end:]


def millimetres(value):
    """'-10.682mm' from '-10.682000' or -10.682: up to six decimals, no trailing zeros, no '-0'."""
    text = f"{float(value):.6f}".rstrip("0").rstrip(".")
    return ("0" if text in ("-0", "") else text) + "mm"


def angle(value):
    text = f"{float(value):.6f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def pick_and_place_text(positions, bill, first_pads):
    """PickAndPlace.csv's text: positions are kicad-cli's front position rows (Ref, PosX, PosY, Rot, Side) from the
    drill/place origin; bill maps a designator to its BOM row (Name, Footprint); first_pads a designator to its first
    pad's centre in document coordinates. Raises ValueError on a part with no BOM row or not on the top."""
    lines = ["\t".join(PICK_AND_PLACE_COLUMNS)]
    for row in positions:
        designator = row["Ref"]
        if designator not in bill:
            raise ValueError(f"{designator} has a position but no BOM row")
        if row["Side"] != "top":
            raise ValueError(f"{designator} is on the {row['Side']}: the module has parts on the top only")
        middle = [millimetres(row["PosX"]), millimetres(row["PosY"])]
        pad = [millimetres(value) for value in first_pads[designator]]
        fields = [designator, bill[designator]["Footprint"], *middle, *middle, *pad, "T", angle(row["Rot"]),
                  bill[designator]["Name"]]
        lines.append("\t".join(f'"{field}"' for field in fields))
    return "\n".join(lines) + "\n"


def bill_by_designator():
    return {designator.strip(): row for row in design_sources.read_bill_of_materials()
            for designator in row["Designator"].split(",")}


def first_pad_positions(board_path):
    """{designator: (x, y)} of pad 1's centre, or the first pad's for a footprint without a pad 1, in document mm."""
    import pcbnew
    board = pcbnew.LoadBoard(str(board_path))
    positions = {}
    for footprint in board.GetFootprints():
        pads = list(footprint.Pads())
        if not pads:
            continue
        pad = next((pad for pad in pads if str(pad.GetNumber()) == "1"), pads[0])
        point = pad.GetPosition()
        positions[str(footprint.GetReference())] = design_sources.document_position(pcbnew.ToMM(point.x),
                                                                                     pcbnew.ToMM(point.y))
    return positions


def write_zip(files, path):
    """A zip of files under their bare names, sorted, each with ARCHIVE_TIME: the same files give the same bytes."""
    with zipfile.ZipFile(path, "w") as archive:
        for file in sorted(files, key=lambda item: pathlib.Path(item).name):
            entry = zipfile.ZipInfo(pathlib.Path(file).name, ARCHIVE_TIME)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, pathlib.Path(file).read_bytes())


def board_without_comments(scratch, board_path):
    """A copy of the board, beside a copy of the project file, without its User.Comments drawings."""
    import pcbnew
    directory = scratch / "top-view"
    directory.mkdir()
    shutil.copy(PROJECT_PATH, directory / PROJECT_PATH.name)
    board = pcbnew.LoadBoard(str(board_path))
    for drawing in [item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Cmts_User]:
        board.Remove(drawing)
    path = directory / BOARD_PATH.name
    pcbnew.SaveBoard(str(path), board)
    return path


def export(output_directory, board_path=BOARD_PATH):
    """Write the six files into output_directory, from a new scratch directory."""
    output_directory = pathlib.Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gdh-outputs-") as scratch_name:
        scratch = pathlib.Path(scratch_name)
        # schematic: the one sheet's SVG, then inkscape's PDF of it
        sheets = scratch / "schematic"
        run(["kicad-cli", "sch", "export", "svg", "-e", "-o", sheets, SCHEMATIC_PATH])
        svgs = sorted(sheets.glob("*.svg"))
        if len(svgs) != 1:
            raise RuntimeError(f"expected one schematic sheet, kicad-cli wrote {[path.name for path in svgs]}")
        schematic = output_directory / "Schematic.svg"
        schematic.write_text(without_export_time(svgs[0].read_text(encoding="utf-8")), encoding="utf-8")
        run(["inkscape", schematic, "--export-type=pdf", f"--export-filename={output_directory / 'Schematic.pdf'}"])
        # fabrication files, from the drill/place origin
        gerbers = scratch / "gerbers"
        run(["kicad-cli", "pcb", "export", "gerbers", "-o", f"{gerbers}/", "--layers", ",".join(GERBER_LAYERS),
             "--use-drill-file-origin", board_path])
        run(["kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--drill-origin",
             "plot", "-o", f"{gerbers}/", board_path])
        write_zip(sorted(gerbers.iterdir()), output_directory / "Gerber.zip")
        # pick and place
        positions = scratch / "positions.csv"
        run(["kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--use-drill-file-origin",
             "--side", "front", "-o", positions, board_path])
        with open(positions, encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        text = pick_and_place_text(rows, bill_by_designator(), first_pad_positions(board_path))
        (output_directory / "PickAndPlace.csv").write_text(text, encoding="utf-8", newline="")
        # board images
        top_view = scratch / "top.svg"
        run(["kicad-cli", "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet",
             "--layers", ",".join(TOP_VIEW_LAYERS), "-o", top_view, board_without_comments(scratch, board_path)])
        svg = with_dark_background(without_export_time(top_view.read_text(encoding="utf-8")))
        (output_directory / "PCB-Top.svg").write_text(svg, encoding="utf-8")
        run(["kicad-cli", "pcb", "render", "--side", "top", "--width", PICTURE_SIZE[0], "--height", PICTURE_SIZE[1],
             "-o", output_directory / "Picture.png", board_path])


def without_creation_dates(data):
    """The lines of a fabrication file less those that carry the export time (EXPORT_TIME_LINES)."""
    lines = data.decode("utf-8", errors="replace").splitlines()
    return [line for line in lines if not any(pattern.search(line) for pattern in EXPORT_TIME_LINES)]


def first_differences(old_lines, new_lines, limit=4):
    """Up to limit changed lines, '-old' / '+new', from a line diff."""
    changed = [line for line in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0)
               if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    return changed[:limit]


def compare_gerber_archives(new_path, old_path, report):
    with zipfile.ZipFile(new_path) as new, zipfile.ZipFile(old_path) as old:
        new_names, old_names = set(new.namelist()), set(old.namelist())
        shared = sorted(new_names & old_names)
        details = {name: first_differences(without_creation_dates(old.read(name)), without_creation_dates(new.read(name)))
                   for name in shared}
    different = [name for name in shared if details[name]]
    report.check(new_names == old_names and not different,
                 f"Gerber.zip: same entries, equal apart from their creation-date lines (only in the new: "
                 f"{sorted(new_names - old_names) or 'none'}; only in the old: {sorted(old_names - new_names) or 'none'}; "
                 f"different: {different or 'none'})")
    for name in different:
        report.info(f"Gerber.zip {name}: {details[name]}")


def compare_outputs(new_directory, old_directory, report):
    """Check the six files in new_directory against old_directory's (module docstring)."""
    new_directory, old_directory = pathlib.Path(new_directory), pathlib.Path(old_directory)
    missing = [str(directory / name) for name in OUTPUT_NAMES for directory in (new_directory, old_directory)
               if not (directory / name).is_file()]
    report.check(not missing, f"all six outputs on both sides (missing: {missing or 'none'})")
    for name in EXACT_OUTPUTS:
        new, old = new_directory / name, old_directory / name
        if new.is_file() and old.is_file():
            same = new.read_bytes() == old.read_bytes()
            report.check(same, f"{name}: the same bytes")
            if not same:
                old_lines = old.read_text(encoding="utf-8", errors="replace").splitlines()
                new_lines = new.read_text(encoding="utf-8", errors="replace").splitlines()
                report.info(f"{name}: {first_differences(old_lines, new_lines)}")
    if (new_directory / "Gerber.zip").is_file() and (old_directory / "Gerber.zip").is_file():
        compare_gerber_archives(new_directory / "Gerber.zip", old_directory / "Gerber.zip", report)
    for name in PRESENT_OUTPUTS:
        empty = [str(directory / name) for directory in (new_directory, old_directory)
                 if (directory / name).is_file() and (directory / name).stat().st_size == 0]
        report.check(not empty, f"{name}: not empty on either side (empty: {empty or 'none'})")


def main():
    parser = argparse.ArgumentParser(description="Write the module-folder outputs from the KiCad design.")
    parser.add_argument("--output-directory", default=str(design_sources.MODULE_VERSION_DIRECTORY))
    parser.add_argument("--compare-with", help="a folder holding the six files to compare the new ones with")
    parser.add_argument("--board", default=str(BOARD_PATH), help="the board to export (default the module's)")
    arguments = parser.parse_args()
    output_directory = pathlib.Path(arguments.output_directory)
    export(output_directory, pathlib.Path(arguments.board))
    print(f"wrote {', '.join(OUTPUT_NAMES)} to {output_directory}")
    if arguments.compare_with:
        report = design_sources.CheckReport()
        compare_outputs(output_directory, arguments.compare_with, report)
        return report.finish()
    return 0


if __name__ == "__main__":
    status = main()
    # KiCad 9.0.9's pcbnew module can crash (SIGSEGV) while Python tears it down at exit, after every output is written
    # and compared: inside check_outputs.py this script printed its full ALL CHECKS PASSED report and then exited with
    # status -11, three times on 2026-12-19, and never in eleven runs on its own. Leaving without the teardown makes the
    # exit status main()'s own verdict. Every file is closed by then; only the standard streams need a flush.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(status or 0)
