"""Failing-case tests for check_board.py (KiCad plan Review Focus 1, 2 and 4, and the in-line rail link): each wrong board
the plan names, made by changing the committed board in memory, must fail the check that guards against it. Dedicated
to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_check_board.py
"""

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_board  # noqa: E402
import check_netlist  # noqa: E402
import design_sources  # noqa: E402

pcbnew = pytest.importorskip("pcbnew")


@pytest.fixture(scope="module")
def netlist():
    return check_netlist.export_netlist(check_board.SCHEMATIC_PATH)


@pytest.fixture
def board():
    return pcbnew.LoadBoard(str(check_board.BOARD_PATH))


def run(check, board, netlist, capsys):
    """(failures, the FAIL lines) of one check function on board."""
    report = design_sources.CheckReport()
    check(board, netlist, report)
    return report.failures, [line for line in capsys.readouterr().out.splitlines() if line.startswith("FAIL")]


@pytest.mark.parametrize("check", [check_board.check_created, check_board.check_placed, check_board.check_flat_bottom,
                                   check_board.check_rail_ground, check_board.check_inline_rails])
def test_the_committed_board_passes(check, board, netlist, capsys):
    failures, lines = run(check, board, netlist, capsys)
    assert failures == 0, lines


def test_the_module_holes_mirrored_in_y_fail_the_hole_positions(board, netlist, capsys):
    holes = board.FindFootprintByReference(design_sources.MODULE_HOLES_REFERENCE)
    for pad in holes.Pads():
        position = pad.GetFPRelativePosition()
        pad.SetFPRelativePosition(pcbnew.VECTOR2I(position.x, -position.y))
    failures, lines = run(check_board.check_created, board, netlist, capsys)
    assert any("hole positions" in line for line in lines), lines


def test_the_microcontroller_turned_a_quarter_fails_its_orientation(board, netlist, capsys):
    microcontroller = board.FindFootprintByReference(design_sources.microcontroller_designator())
    microcontroller.SetOrientationDegrees(microcontroller.GetOrientationDegrees() + 90)
    failures, lines = run(check_board.check_placed, board, netlist, capsys)
    assert any("pin 1 toward the (-x, +y) corner" in line for line in lines), lines


def test_a_part_flipped_to_the_back_fails_the_flat_bottom(board, netlist, capsys):
    part = board.FindFootprintByReference("C10")
    part.Flip(part.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    failures, lines = run(check_board.check_flat_bottom, board, netlist, capsys)
    assert any("no footprint on the back" in line for line in lines), lines


def test_a_via_open_on_the_back_fails_the_flat_bottom(board, netlist, capsys):
    via = next(item for item in board.GetTracks() if item.GetClass() == "PCB_VIA")
    via.SetBackTentingMode(pcbnew.TENTING_MODE_NOT_TENTED)
    failures, lines = run(check_board.check_flat_bottom, board, netlist, capsys)
    assert lines == [line for line in lines if "every via covered on the back (1 open" in line] and failures == 1, lines


def test_a_module_ground_via_on_a_ground_leg_drain_fails_the_rail_ground(board, netlist, capsys):
    drain = next(pad for pad in board.FindFootprintByReference("Q3").Pads() if str(pad.GetNumber()) == "3")
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(drain.GetPosition())
    via.SetWidth(pcbnew.FromMM(0.6))
    via.SetDrill(pcbnew.FromMM(0.3))
    via.SetNet(board.FindNet("GND"))
    board.Add(via)
    failures, lines = run(check_board.check_rail_ground, board, netlist, capsys)
    assert any("GND on Q3.3" in line for line in lines), lines


def test_the_inline_rail_link_names_each_legs_resistance(board, netlist, capsys):
    report = design_sources.CheckReport()
    check_board.check_inline_rails(board, netlist, report)
    output = capsys.readouterr().out
    legs = dict(re.findall(r"(VIN|RAIL_GND) (\d+) mOhm at 20 °C", output))
    assert report.failures == 0 and set(legs) == {"VIN", "RAIL_GND"}, output
    assert all(int(value) <= check_board.INLINE_RAIL_LINK_LIMIT for value in legs.values()), legs


def test_a_narrowed_inline_rail_run_fails_the_link_limit(board, netlist, capsys):
    for item in check_board.group_items(board, check_board.INLINE_RAIL_GROUP):
        if item.GetClass() == "PCB_TRACK" and str(item.GetNetname()) == "VIN" and item.GetLayer() == pcbnew.B_Cu:
            item.SetWidth(pcbnew.FromMM(0.15))
    failures, lines = run(check_board.check_inline_rails, board, netlist, capsys)
    assert failures == 1 and "VIN" in lines[0], lines


def test_the_link_resistance_of_a_track_is_its_strip_resistance():
    # 100 mm of 0.4 mm, 1 oz (35 um) copper at 20 °C: 1.72e-8 * 0.1 / (0.4e-3 * 35e-6) = 0.1229 ohm
    assert check_board.resistance_milliohms(100.0, 0.4, 1.0, 20.0) == pytest.approx(122.86, abs=0.01)
