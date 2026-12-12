"""Tests for design_sources.py helpers the KiCad pipeline scripts share (KiCad plan Task 10). Dedicated to the public
domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest docs/superpowers/specs/mcu-kicad/test_design_sources.py (needs KiCad 9's pcbnew)
"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402


def new_uuids(count=3):
    import pcbnew
    return [pcbnew.KIID().AsString() for _ in range(count)]


def test_seeding_the_uuids_for_a_stage_makes_its_new_items_the_same_uuids_every_run():
    """KiCad saves a board's items in UUID order and exports the Specctra design in that order, and Freerouting's
    result follows the order: with random UUIDs two builds of the same sources route differently (Task 10). Seeded per
    stage, a rerun mints the same UUIDs; another stage mints others, so no two stages' items share one."""
    design_sources.seed_uuids("route_critical")
    first = new_uuids()
    design_sources.seed_uuids("route_critical")
    assert new_uuids() == first
    design_sources.seed_uuids("route_remaining")
    assert not set(new_uuids()) & set(first)


# a table whose last column is prose: its reader, and a file whose one row has an unquoted comma in that column
RAGGED_TABLES = {
    "placement.csv": (design_sources.read_placement,
                      "Designator,X,Y,Rotation,Zone,Source\nJ1,0,33.5,0,USB-C port,at the edge, by the owner's ruling\n"),
    "fabrication-rules.csv": (design_sources.read_fabrication_rules,
                              "Kind,Rule,Value,Unit,Source\ndesign value,track width,0.15,mm,the floor, for now\n"),
}


@pytest.mark.parametrize("name", sorted(RAGGED_TABLES))
def test_a_table_row_with_an_unquoted_comma_in_its_source_is_refused_not_cut_at_the_comma(tmp_path, name):
    """csv.DictReader keeps the fields past the header's under the key None, so the Source would read "at the edge"
    and the rest would be lost unnoticed. Four placement rows written on 2026-12-10 were cut that way."""
    reader, text = RAGGED_TABLES[name]
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="quote"):
        reader(path)


@pytest.mark.parametrize("name", sorted(RAGGED_TABLES))
def test_a_table_row_with_a_quoted_comma_in_its_source_is_read_whole(tmp_path, name):
    reader, text = RAGGED_TABLES[name]
    head, row = text.strip().split("\n")
    fields = row.split(",")
    columns = len(head.split(","))
    quoted = ",".join(fields[:columns - 1]) + ',"' + ",".join(fields[columns - 1:]) + '"'
    path = tmp_path / name
    path.write_text(f"{head}\n{quoted}\n", encoding="utf-8")
    assert len(reader(path)) == 1


def test_saving_a_board_writes_it_and_leaves_no_view_state_file_beside_it(tmp_path):
    """KiCad's SaveBoard also writes the per-user view state (.kicad_prl). It is not a design file."""
    pcbnew = pytest.importorskip("pcbnew")
    path = tmp_path / "board.kicad_pcb"
    path.with_suffix(".kicad_prl").write_text("{}", encoding="utf-8")
    design_sources.save_board(path, pcbnew.BOARD())
    assert path.read_text(encoding="utf-8").startswith("(kicad_pcb")
    assert not path.with_suffix(".kicad_prl").exists()


def test_a_board_that_cannot_be_saved_stops_the_script_and_names_the_path(tmp_path):
    pcbnew = pytest.importorskip("pcbnew")
    path = tmp_path / "no such folder" / "board.kicad_pcb"
    with pytest.raises(SystemExit, match="could not save .*no such folder"):
        design_sources.save_board(path, pcbnew.BOARD())
