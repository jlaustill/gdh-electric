"""Tests for update_board_parts.py: a part change that moves no copper reaches the board's footprints, and nothing
else in the board file changes. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_update_board_parts.py
"""

import copy
import pathlib
import shutil
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_netlist  # noqa: E402
import create_board  # noqa: E402
import design_sources  # noqa: E402
import update_board_parts  # noqa: E402

pcbnew = pytest.importorskip("pcbnew")

CRYSTAL = "Y2"                # a part with a footprint of the project library
CAPACITOR = "C35"             # a part with a footprint of KiCad's bundled library
FOUR_PAD_CRYSTAL = "gdh-mcu-stm32h725:Crystal_SMD_ECS_ECX-33B2Q-4Pin_3.2x2.5mm"


@pytest.fixture(scope="module")
def committed_netlist():
    return check_netlist.export_netlist(create_board.SCHEMATIC_PATH)


@pytest.fixture
def netlist(committed_netlist):
    """The committed schematic's netlist, free to change in one test."""
    return copy.deepcopy(committed_netlist)


@pytest.fixture
def board_path(tmp_path):
    """The board in a copy of the committed KiCad project."""
    project = tmp_path / "kicad"
    shutil.copytree(design_sources.KICAD_DIRECTORY, project)
    return project / create_board.BOARD_PATH.name


def footprint_of(board, reference):
    return next(footprint for footprint in board.GetFootprints() if str(footprint.GetReference()) == reference)


def changed_lines(first, second):
    """The line pairs that differ between two files with the same number of lines."""
    old, new = first.read_text(encoding="utf-8").splitlines(), second.read_text(encoding="utf-8").splitlines()
    assert len(old) == len(new)
    return [(before.strip(), after.strip()) for before, after in zip(old, new) if before != after]


def library_variant(directory, source_identifier, name, replacements=()):
    """A loader for one footprint named `name`: a copy of the project library's `source_identifier` file with each
    (old, new) text of `replacements` exchanged. The netlist asks for it as gdh-mcu-stm32h725:<name>."""
    library = directory / "variant.pretty"
    library.mkdir()
    text = design_sources.footprint_path(source_identifier).read_text(encoding="utf-8")
    old_name = design_sources.split_library_identifier(source_identifier)[1]
    for old, new in [(f'"{old_name}"', f'"{name}"'), *replacements]:
        assert old in text, old
        text = text.replace(old, new)
    (library / (name + ".kicad_mod")).write_text(text, encoding="utf-8")

    def load(identifier):
        nickname, item = design_sources.split_library_identifier(identifier)
        footprint = pcbnew.FootprintLoad(str(library), item)
        footprint.SetFPID(pcbnew.LIB_ID(nickname, item))
        return footprint
    return load


def ask_for(netlist, reference, identifier):
    """Make the netlist ask for another footprint for one part, as a schematic with a changed symbol does."""
    component = netlist["components"][reference]
    old = component["footprint"]
    component["footprint"] = component["fields"]["Footprint"] = identifier
    return old


def library_texts(identifier):
    footprint = create_board.load_footprint(identifier)
    return str(footprint.GetLibDescription()), str(footprint.GetKeywords())


# ---------------------------------------------------------------- the repository's own files

def test_the_committed_board_holds_the_parts_of_the_committed_schematic(committed_netlist):
    board = pcbnew.LoadBoard(str(create_board.BOARD_PATH))

    assert update_board_parts.board_differences(board, committed_netlist) == {}


def test_an_update_of_the_committed_board_changes_no_byte(board_path, committed_netlist):
    before = board_path.read_bytes()

    assert update_board_parts.update(board_path, committed_netlist) == []
    assert board_path.read_bytes() == before


def test_the_check_run_passes_on_the_committed_board(board_path, capsys):
    assert update_board_parts.main(["--check", "--board", str(board_path)]) == 0
    assert "no difference" in capsys.readouterr().out


# ---------------------------------------------------------------- what an update takes from the netlist

def test_a_new_value_reaches_the_footprint(board_path, netlist):
    netlist["components"][CAPACITOR]["value"] = "4pF"

    changes = update_board_parts.update(board_path, netlist)

    assert [(reference, what, wanted) for reference, what, found, wanted in changes] == [(CAPACITOR, "Value", "4pF")]
    assert str(footprint_of(pcbnew.LoadBoard(str(board_path)), CAPACITOR).GetValue()) == "4pF"


def test_a_new_field_text_reaches_the_footprint(board_path, netlist):
    netlist["components"][CAPACITOR]["fields"]["Manufacturer Part"] = "ANOTHER-PART"

    changes = update_board_parts.update(board_path, netlist)

    assert [(reference, what, wanted) for reference, what, found, wanted in changes] == \
        [(CAPACITOR, "Manufacturer Part", "ANOTHER-PART")]
    footprint = footprint_of(pcbnew.LoadBoard(str(board_path)), CAPACITOR)
    assert str(footprint.GetFieldByName("Manufacturer Part").GetText()) == "ANOTHER-PART"


def test_an_update_changes_only_the_lines_of_the_changed_texts(board_path, netlist):
    netlist["components"][CAPACITOR]["value"] = "4pF"
    netlist["components"][CRYSTAL]["fields"]["LCSC"] = "C0000000"
    old_value = str(footprint_of(pcbnew.LoadBoard(str(board_path)), CAPACITOR).GetValue())
    old_code = str(footprint_of(pcbnew.LoadBoard(str(board_path)), CRYSTAL).GetFieldByName("LCSC").GetText())

    update_board_parts.update(board_path, netlist)

    assert sorted(changed_lines(create_board.BOARD_PATH, board_path)) == sorted([
        (f'(property "Value" "{old_value}"', '(property "Value" "4pF"'),
        (f'(property "LCSC" "{old_code}"', '(property "LCSC" "C0000000"'),
    ])


def test_a_footprint_of_the_same_copper_under_another_name_is_taken(board_path, netlist, tmp_path):
    old = ask_for(netlist, CRYSTAL, "gdh-mcu-stm32h725:Renamed_Crystal")
    description, keywords = library_texts(old)
    load = library_variant(tmp_path, old, "Renamed_Crystal", [(f'"{description}"', '"the same pads, renamed"'),
                                                              (f'"{keywords}"', '"renamed crystal"')])

    changes = update_board_parts.update(board_path, netlist, load_footprint=load)

    assert [(reference, what, wanted) for reference, what, found, wanted in changes] == \
        [(CRYSTAL, "footprint", "gdh-mcu-stm32h725:Renamed_Crystal")]
    footprint = footprint_of(pcbnew.LoadBoard(str(board_path)), CRYSTAL)
    assert update_board_parts.footprint_identifier(footprint) == "gdh-mcu-stm32h725:Renamed_Crystal"
    assert str(footprint.GetLibDescription()) == "the same pads, renamed"
    assert str(footprint.GetKeywords()) == "renamed crystal"


def test_a_renamed_footprint_keeps_its_place_its_nets_and_its_pads(board_path, netlist, tmp_path):
    old = ask_for(netlist, CRYSTAL, "gdh-mcu-stm32h725:Renamed_Crystal")
    description, keywords = library_texts(old)
    load = library_variant(tmp_path, old, "Renamed_Crystal", [(f'"{description}"', '"the same pads, renamed"'),
                                                              (f'"{keywords}"', '"renamed crystal"')])

    update_board_parts.update(board_path, netlist, load_footprint=load)

    lines = changed_lines(create_board.BOARD_PATH, board_path)
    assert sorted(before.split('"')[0] for before, after in lines) == ["(descr ", "(footprint ", "(tags "]


def test_a_footprint_with_pads_25_micrometres_away_stops_the_update_and_leaves_the_file(board_path, netlist, tmp_path):
    """Micro Crystal draws the CM7V-T1A's pads with a gap of 1.5 mm. Until 2026-12-12 the board's copper had 1.55 mm,
    Abracon's gap: a part change must not take such a footprint in silence."""
    before = board_path.read_bytes()
    old = ask_for(netlist, CRYSTAL, "gdh-mcu-stm32h725:Moved_Pads")
    load = library_variant(tmp_path, old, "Moved_Pads", [("(at -1.25 0)", "(at -1.275 0)"),
                                                         ("(at 1.25 0)", "(at 1.275 0)")])
    netlist["components"][CAPACITOR]["value"] = "4pF"

    with pytest.raises(SystemExit) as stopped:
        update_board_parts.update(board_path, netlist, load_footprint=load)

    assert CRYSTAL in str(stopped.value) and "create_board.py" in str(stopped.value)
    assert board_path.read_bytes() == before


def test_a_footprint_with_another_drawing_stops_the_update(board_path, netlist, tmp_path):
    old = ask_for(netlist, CRYSTAL, "gdh-mcu-stm32h725:Longer_Silkscreen_Line")
    load = library_variant(tmp_path, old, "Longer_Silkscreen_Line", [("(start -0.55 -1.02)", "(start -0.6 -1.02)")])

    with pytest.raises(SystemExit) as stopped:
        update_board_parts.update(board_path, netlist, load_footprint=load)

    assert CRYSTAL in str(stopped.value)


def test_a_footprint_with_another_number_of_pads_stops_the_update(board_path, netlist):
    ask_for(netlist, CRYSTAL, FOUR_PAD_CRYSTAL)

    with pytest.raises(SystemExit) as stopped:
        update_board_parts.update(board_path, netlist)

    assert CRYSTAL in str(stopped.value)


def test_a_netlist_field_that_the_footprint_does_not_hold_stops_the_update(board_path, netlist):
    netlist["components"][CAPACITOR]["fields"]["Tolerance"] = "1 %"

    with pytest.raises(SystemExit) as stopped:
        update_board_parts.update(board_path, netlist)

    assert "C35" in str(stopped.value) and "Tolerance" in str(stopped.value)


def test_a_netlist_part_with_no_footprint_stops_the_update(board_path, netlist):
    netlist["components"]["C999"] = copy.deepcopy(netlist["components"][CAPACITOR])

    with pytest.raises(SystemExit) as stopped:
        update_board_parts.update(board_path, netlist)

    assert "C999" in str(stopped.value)


def test_a_difference_is_listed_under_its_reference_with_the_text_the_netlist_wants(board_path, netlist):
    board = pcbnew.LoadBoard(str(board_path))
    netlist["components"][CAPACITOR]["value"] = "4pF"

    differences = update_board_parts.board_differences(board, netlist)

    assert list(differences) == [CAPACITOR]
    assert [(what, wanted) for what, found, wanted in differences[CAPACITOR]] == [("Value", "4pF")]
