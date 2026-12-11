"""Tests for check_outputs.py (KiCad plan Task 12). Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_check_outputs.py
"""

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_outputs  # noqa: E402

EDGE = ("%FSLAX46Y46*%\n%MOMM*%\nD10*\nX-27940000Y35560000D02*\nX27940000Y35560000D01*\nX27940000Y-35560000D01*\n"
        "X-27940000Y-35560000D01*\nX-27940000Y35560000D01*\nM02*\n")


def test_the_edge_gerber_extent_is_read_from_its_coordinates():
    assert check_outputs.gerber_extent(EDGE) == pytest.approx((55.88, 71.12))


def test_a_coordinate_left_out_keeps_its_last_value():
    text = "%FSLAX46Y46*%\n%MOMM*%\nX0Y0D02*\nX10000000D01*\nY5000000D01*\nM02*\n"
    assert check_outputs.gerber_extent(text) == pytest.approx((10.0, 5.0))


def test_the_bom_status_counts_come_from_the_footprint_docs_line():
    text = "- **BOM status: complete and decided [Task 7c, 2026-12-06].** `BOM.csv` has 43 rows and 93 placements.\n"
    assert check_outputs.bom_status_counts(text) == (43, 93)
    with pytest.raises(ValueError):
        check_outputs.bom_status_counts("no status line")


BOM = [{"Manufacturer Part": "GCJ188R91H104KA01D", "Designator": "C1,C2", "Quantity": "2"},
       {"Manufacturer Part": "ESR10EZPF1002", "Designator": "R4", "Quantity": "1"}]


def test_the_schematic_bill_matches_when_each_part_has_the_same_designators():
    exported = [{"Reference": "C2,C1", "Manufacturer Part": "GCJ188R91H104KA01D"},
                {"Reference": "R4", "Manufacturer Part": "ESR10EZPF1002"}]
    assert check_outputs.schematic_bill_differences(BOM, exported) == []


def test_a_designator_under_another_part_or_a_wrong_quantity_is_a_difference():
    exported = [{"Reference": "C1", "Manufacturer Part": "GCJ188R91H104KA01D"},
                {"Reference": "C2,R4", "Manufacturer Part": "ESR10EZPF1002"}]
    assert len(check_outputs.schematic_bill_differences(BOM, exported)) == 2
    wrong_quantity = [dict(BOM[0], Quantity="3"), BOM[1]]
    exported_same = [{"Reference": "C1,C2", "Manufacturer Part": "GCJ188R91H104KA01D"},
                     {"Reference": "R4", "Manufacturer Part": "ESR10EZPF1002"}]
    assert check_outputs.schematic_bill_differences(wrong_quantity, exported_same)


PLACEMENT = {"C1": {"X": -10.682, "Y": -3.146, "Rotation": 180.0}, "C2": {"X": -10.65, "Y": -4.711, "Rotation": 180.0},
             "R4": {"X": 1.0, "Y": 2.0, "Rotation": 0.0}, "FID1": {"X": 0.0, "Y": 0.0, "Rotation": 0.0}}


def pick(designator, x, y, rotation):
    return {"Designator": designator, "Mid X": f"{x}mm", "Mid Y": f"{y}mm", "Rotation": rotation}


def test_pick_and_place_matches_the_bom_designators_and_the_placement():
    rows = [pick("C1", -10.682, -3.146, "180"), pick("C2", -10.65, -4.711, "-180"), pick("R4", 1, 2, "0")]
    assert check_outputs.pick_and_place_differences(rows, {"C1", "C2", "R4"}, PLACEMENT, "J2") == []


@pytest.mark.parametrize("rows", [
    [pick("C1", -10.682, -3.146, "180"), pick("C2", -10.65, -4.711, "180")],  # R4 missing
    [pick("C1", -10.682, -3.146, "180"), pick("C2", -10.65, -4.711, "180"), pick("R4", 1.1, 2, "0")],  # moved
    [pick("C1", -10.682, -3.146, "180"), pick("C2", -10.65, -4.711, "90"), pick("R4", 1, 2, "0")],  # turned
    [pick("C1", -10.682, -3.146, "180"), pick("C2", -10.65, -4.711, "180"), pick("R4", 1, 2, "0"),
     pick("J2", 0, 0, "0")]])  # the module holes listed
def test_a_missing_moved_turned_or_module_holes_row_is_a_difference(rows):
    assert check_outputs.pick_and_place_differences(rows, {"C1", "C2", "R4"}, PLACEMENT, "J2")


def test_scratch_and_home_paths_are_found_but_a_pattern_naming_them_is_not():
    scratch = "/" + "tmp/" + "gdh-check/report.json"
    home = "/" + "home/" + "someone/notes"
    workspace = "." + "superpowers/" + "sdd/ledger"
    assert check_outputs.local_paths(f"see {scratch} and {home}, {workspace}".encode()) == [scratch[:6], home[:7],
                                                                                         workspace[:14]]
    assert check_outputs.local_paths(b're.search(r"/' + b'tmp/|/' + b'home/", text)') == []


def test_every_pdf_is_a_bom_sheet_or_one_the_owner_kept(tmp_path):
    (tmp_path / "datasheets").mkdir()
    for name in ("A_C1.pdf", "kept.pdf", "rejected.pdf"):
        (tmp_path / "datasheets" / name).write_bytes(b"%PDF-1.4")
    bom = [{"Datasheet": "datasheets/A_C1.pdf"}, {"Datasheet": "datasheets/missing.pdf"}]
    problems = check_outputs.datasheet_problems(bom, tmp_path, kept=("kept.pdf",))
    assert problems == {"missing": ["datasheets/missing.pdf"], "not a PDF": [], "neither": ["rejected.pdf"]}


README_TABLE = """The table reads like the picture.

| Position | L outer | L inner | R inner | R outer |
|---|---|---|---|---|
| 2 | PB0 (TT) | PE9 (TT) | PB14 | **GND** |
| 1 | PB1 | PE10 | PE15 | PE11 |

The outer rows carry the signals.
"""
# The fields of check_pinmap.parse_pin_map that the comparison reads.
PIN_ROWS = [{"side": "L", "row": "outer", "position": 2, "signal": "PB0", "structure": "TT_a"},
            {"side": "L", "row": "inner", "position": 2, "signal": "PE9", "structure": "TT_a"},
            {"side": "R", "row": "inner", "position": 2, "signal": "PB14", "structure": "FT_h"},
            {"side": "R", "row": "outer", "position": 2, "signal": "GND", "structure": "—"},
            {"side": "L", "row": "outer", "position": 1, "signal": "PB1", "structure": "FT_a"},
            {"side": "L", "row": "inner", "position": 1, "signal": "PE10", "structure": "FT_ha"},
            {"side": "R", "row": "inner", "position": 1, "signal": "PE15", "structure": "FT_h"},
            {"side": "R", "row": "outer", "position": 1, "signal": "PE11", "structure": "FT_ha"}]


def test_a_readme_pin_table_that_matches_the_pin_map_has_no_difference():
    assert check_outputs.readme_pin_table_differences(README_TABLE, PIN_ROWS) == []


@pytest.mark.parametrize("old, new", [
    ("| PB14 |", "| PB15 |"),                                # a wrong name
    ("PE9 (TT)", "PE9"),                                     # a 4.0 V mark left out
    ("| PE11 |", "| PE11 (TT) |"),                           # a 4.0 V mark on a 5 V pin
    ("| 1 | PB1 | PE10 | PE15 | PE11 |\n", ""),              # a position left out
    ("| Position | L outer |", "| Pos | L outer |")])        # no table found
def test_a_readme_pin_table_that_departs_from_the_pin_map_is_a_difference(old, new):
    text = README_TABLE.replace(old, new)

    assert text != README_TABLE
    assert check_outputs.readme_pin_table_differences(text, PIN_ROWS)


def test_the_readme_bom_counts_are_read_from_its_file_table():
    assert check_outputs.readme_bom_counts("| `BOM.csv` | 43 rows, 93 placements. UTF-8, tab-delimited |") == (43, 93)
    with pytest.raises(ValueError):
        check_outputs.readme_bom_counts("no counts here")


def test_a_readme_link_to_a_file_that_does_not_exist_is_reported(tmp_path):
    (tmp_path / "Picture.png").write_bytes(b"png")
    (tmp_path / "kicad").mkdir()
    (tmp_path / "kicad" / "notes.md").write_text("notes", encoding="utf-8")
    text = ("![top](Picture.png) [notes](kicad/notes.md) [gone](docs/gone.md) [section](#test-status) "
            "[issue](https://example.org/issues/1)")

    assert check_outputs.readme_missing_links(text, tmp_path) == ["docs/gone.md"]
