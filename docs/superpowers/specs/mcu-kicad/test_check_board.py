"""Failing-case tests for check_board.py (KiCad plan Review Focus 1, 2 and 4, the in-line rail link, the SMPS input loop
and the track bends): each wrong board the plan names, made by changing the committed board in memory, must fail the
check that guards against it. Dedicated to the public domain under CC0 1.0.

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
import finish_board  # noqa: E402
import route_critical  # noqa: E402
import stage_boards  # noqa: E402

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
                                   check_board.check_rail_ground, check_board.check_inline_rails,
                                   check_board.check_3v3, check_board.check_backup_diode_supply,
                                   check_board.check_inductor_gaps, check_board.check_shell_leg_spacing,
                                   check_board.check_enable_spacing,
                                   check_board.check_silkscreen])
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


def test_the_resistance_of_resistors_in_a_row_is_their_sum():
    assert check_board.network_resistance([("a", "b", 2.0), ("b", "c", 3.0)], "a", "c") == pytest.approx(5.0)


def test_the_resistance_of_two_paths_side_by_side_is_their_parallel_value():
    assert check_board.network_resistance([("a", "b", 2.0), ("a", "b", 3.0)], "a", "b") == pytest.approx(1.2)


def test_the_resistance_across_a_bridge_counts_the_current_through_the_bridge():
    # a-b 1, a-c 2, b-d 2, c-d 1, bridge b-c 1: by node analysis 1 A from a to d puts a at 1.4 V
    edges = [("a", "b", 1.0), ("a", "c", 2.0), ("b", "d", 2.0), ("c", "d", 1.0), ("b", "c", 1.0)]
    assert check_board.network_resistance(edges, "a", "d") == pytest.approx(1.4)
    assert check_board.network_resistance(edges, "d", "a") == pytest.approx(1.4)


def test_two_nodes_joined_without_resistance_are_one_node():
    assert check_board.network_resistance([("a", "b", 0.0), ("b", "c", 4.0), ("a", "c", 4.0)], "a", "c") == pytest.approx(2.0)
    assert check_board.network_resistance([("a", "b", 0.0)], "a", "b") == 0.0


def test_nodes_that_no_path_joins_have_no_resistance_between_them():
    assert check_board.network_resistance([("a", "b", 1.0), ("c", "d", 1.0)], "a", "d") is None
    assert check_board.network_resistance([("a", "b", 1.0)], "a", "z") is None


def squares(length, width, layer):
    return length / width


def test_a_link_track_is_cut_where_another_track_ends_on_its_line():
    tracks = [("top", (0.0, 0.0), (4.0, 0.0), 1.0), ("top", (2.0, 0.0), (2.0, 3.0), 0.5)]  # a tee at (2, 0)
    edges = check_board.link_network(tracks, [], [], squares, 0.5)
    assert check_board.network_resistance(edges, ("top", 0.0, 0.0), ("top", 2.0, 3.0)) == pytest.approx(2.0 + 6.0)


def test_a_link_via_joins_the_two_outer_layers_through_its_barrel():
    tracks = [("top", (0.0, 0.0), (2.0, 0.0), 1.0), ("bottom", (2.0, 0.0), (5.0, 0.0), 1.0)]
    edges = check_board.link_network(tracks, [(2.0, 0.0)], [], squares, 0.5, layers=("top", "bottom"))
    assert check_board.network_resistance(edges, ("top", 0.0, 0.0), ("bottom", 5.0, 0.0)) == pytest.approx(2.0 + 0.5 + 3.0)


def test_two_link_vias_in_a_row_share_the_current():
    """Between the two vias the track runs on both layers: one path takes the first via and then the top track, the
    other the bottom track and then the second via."""
    tracks = [("top", (0.0, 0.0), (2.0, 0.0), 1.0), ("top", (2.0, 0.0), (3.0, 0.0), 1.0),
              ("bottom", (2.0, 0.0), (6.0, 0.0), 1.0)]
    edges = check_board.link_network(tracks, [(2.0, 0.0), (3.0, 0.0)], [], squares, 0.5, layers=("top", "bottom"))
    assert check_board.network_resistance(edges, ("top", 0.0, 0.0), ("bottom", 6.0, 0.0)) == pytest.approx(
        2.0 + (0.5 + 1.0) / 2 + 3.0)


def test_a_link_hole_joins_the_two_outer_layers_without_resistance():
    tracks = [("top", (0.0, 0.0), (2.0, 0.0), 1.0), ("bottom", (2.0, 0.0), (5.0, 0.0), 1.0)]
    edges = check_board.link_network(tracks, [], [(2.0, 0.0)], squares, 0.5, layers=("top", "bottom"))
    assert check_board.network_resistance(edges, ("top", 0.0, 0.0), ("bottom", 5.0, 0.0)) == pytest.approx(5.0)


def test_link_copper_that_only_overlaps_is_not_joined():
    """The link's tracks join end to end, at a via or at a hole; one that merely lies over another is not counted as
    joined, so the check asks for the clean joint."""
    tracks = [("top", (0.0, 0.0), (2.0, 0.0), 1.0), ("top", (2.3, 0.2), (5.0, 0.2), 1.0)]
    edges = check_board.link_network(tracks, [], [], squares, 0.5)
    assert check_board.network_resistance(edges, ("top", 0.0, 0.0), ("top", 5.0, 0.2)) is None


def test_the_barrel_of_a_default_via_is_about_a_milliohm_and_a_half():
    # 1.6 mm of barrel, 0.3 mm finished hole, 18 um wall: 1.72e-8 * 1.6e-3 / (pi * 18e-6 * 318e-6) = 1.53 mOhm
    rules = design_sources.read_fabrication_rules()
    assert check_board.via_milliohms(rules, 20.0) == pytest.approx(1.53, abs=0.01)
    assert check_board.via_milliohms(rules, check_board.HOT_COPPER) > check_board.via_milliohms(rules, 20.0)


def bare_board(pieces, vias=()):
    """A bare four-layer board with net VIN: tracks [(layer id, start, end, width)] and vias in document mm. The
    caller keeps the board for as long as it uses the board's items."""
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    net = pcbnew.NETINFO_ITEM(board, "VIN")
    board.Add(net)
    for layer, start, end, width in pieces:
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(pcbnew.VECTOR2I(*(pcbnew.FromMM(value) for value in design_sources.kicad_position(*start))))
        track.SetEnd(pcbnew.VECTOR2I(*(pcbnew.FromMM(value) for value in design_sources.kicad_position(*end))))
        track.SetWidth(pcbnew.FromMM(width))
        track.SetLayer(layer)
        track.SetNet(net)
        board.Add(track)
    for point in vias:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(*(pcbnew.FromMM(value) for value in design_sources.kicad_position(*point))))
        via.SetNet(net)
        board.Add(via)
    return board


def test_copper_on_a_crystal_net_that_the_critical_stage_did_not_lay_fails_the_crystal_check(board, netlist, capsys):
    """Freerouting lays a second wire to a crystal pad it does not take as joined (the scratch build of 2026-12-10: one
    on each LSE net; the board of commit c7d5ff8 had one too). It is on L1, has no via and joins the right pads, so
    only its group tells it from the crystal routing."""
    check = check_board.crystal_check("LSE crystal")
    assert run(check, board, netlist, capsys)[0] == 0
    pad = next(pad for pad in board.FindFootprintByReference("Y2").Pads() if str(pad.GetNetname()) == "LSE_CRYSTAL_OUTPUT")
    track = pcbnew.PCB_TRACK(board)
    track.SetNet(pad.GetNet())
    track.SetLayer(pcbnew.F_Cu)
    track.SetWidth(pcbnew.FromMM(0.2))
    track.SetStart(pad.GetPosition())
    track.SetEnd(pcbnew.VECTOR2I(pad.GetPosition().x + pcbnew.FromMM(0.2), pad.GetPosition().y))  # inside the pad
    board.Add(track)
    group = pcbnew.PCB_GROUP(board)
    group.SetName("stage:test")
    board.Add(group)
    group.AddItem(track)
    failures, lines = run(check, board, netlist, capsys)
    assert failures == 1 and "LSE_CRYSTAL_OUTPUT: 1 items of stage:test" in lines[0], lines


def test_a_right_angle_corner_fails_the_track_bends(capsys):
    board = bare_board([(pcbnew.F_Cu, (0.0, 0.0), (5.0, 0.0), 0.2), (pcbnew.F_Cu, (5.0, 0.0), (5.0, 5.0), 0.2)])
    failures, lines = run(check_board.check_track_bends, board, None, capsys)
    assert failures == 1 and "1 found: {'bend': 1, 'junction': 0, 'corner cut': 0}" in lines[0], lines


def test_the_same_corner_cut_at_45_degrees_passes_the_track_bends(capsys):
    board = bare_board([(pcbnew.F_Cu, (0.0, 0.0), (4.0, 0.0), 0.2), (pcbnew.F_Cu, (4.0, 0.0), (5.0, 1.0), 0.2),
                        (pcbnew.F_Cu, (5.0, 1.0), (5.0, 5.0), 0.2)])
    failures, lines = run(check_board.check_track_bends, board, None, capsys)
    assert failures == 0, lines


def test_a_branch_leaving_a_track_at_45_degrees_fails_the_track_bends(capsys):
    """A tee is allowed square to its track [owner, 2026-12-10]; a branch that leaves at 45 degrees is not."""
    board = bare_board([(pcbnew.F_Cu, (0.0, 0.0), (5.0, 0.0), 0.2), (pcbnew.F_Cu, (5.0, 0.0), (10.0, 0.0), 0.2),
                        (pcbnew.F_Cu, (5.0, 0.0), (8.0, 3.0), 0.2)])
    failures, lines = run(check_board.check_track_bends, board, None, capsys)
    assert failures == 1 and "1 found: {'bend': 0, 'junction': 1, 'corner cut': 0}" in lines[0], lines


def test_the_critical_stage_checks_the_track_bends_and_so_does_the_finished_stage():
    """The critical stage's corners are found before the escape and remaining stages build on that copper."""
    assert check_board.check_track_bends in check_board.WHOLE_BOARD_CRITICAL_CHECKS
    assert check_board.check_track_bends in check_board.FINISHED_CHECKS


def test_the_link_resistance_of_a_leg_is_taken_from_its_farthest_in_line_hole():
    rules = design_sources.read_fabrication_rules()
    board = bare_board([(pcbnew.F_Cu, (0.0, -5.0), (0.0, 0.0), 1.0), (pcbnew.B_Cu, (0.0, 0.0), (0.0, 30.0), 1.0)])
    holes = {"VIN": {"in-line": [(0.0, -5.0), (0.0, 0.0)], "half-pitch": [(0.0, 30.0)]}}
    cold, hot = check_board.link_resistances(list(board.GetTracks()), holes, rules)["VIN"]
    assert cold == pytest.approx(check_board.resistance_milliohms(35.0, 1.0, 1.0, 20.0))
    assert hot == pytest.approx(check_board.resistance_milliohms(35.0, 1.0, 1.0, check_board.HOT_COPPER))


def test_the_link_resistance_counts_a_via_and_shares_the_current_between_two_layers():
    rules = design_sources.read_fabrication_rules()
    barrel, strip = check_board.via_milliohms(rules, 20.0), check_board.resistance_milliohms(10.0, 1.0, 1.0, 20.0)
    holes = {"VIN": {"in-line": [(0.0, 0.0)], "half-pitch": [(0.0, 20.0)]}}
    one_via = bare_board([(pcbnew.F_Cu, (0.0, 0.0), (0.0, 10.0), 1.0), (pcbnew.B_Cu, (0.0, 10.0), (0.0, 20.0), 1.0)],
                         vias=[(0.0, 10.0)])
    assert check_board.link_resistances(list(one_via.GetTracks()), holes, rules)["VIN"][0] == pytest.approx(
        2 * strip + barrel)
    both_layers = bare_board([(pcbnew.F_Cu, (0.0, 0.0), (0.0, 20.0), 1.0), (pcbnew.B_Cu, (0.0, 0.0), (0.0, 20.0), 1.0)])
    assert check_board.link_resistances(list(both_layers.GetTracks()), holes, rules)["VIN"][0] == pytest.approx(strip)


def test_a_link_leg_that_its_copper_does_not_join_has_no_resistance_to_name():
    rules = design_sources.read_fabrication_rules()
    board = bare_board([(pcbnew.F_Cu, (0.0, 0.0), (0.0, 10.0), 1.0), (pcbnew.B_Cu, (0.0, 10.0), (0.0, 20.0), 1.0)])
    holes = {"VIN": {"in-line": [(0.0, 0.0)], "half-pitch": [(0.0, 20.0)]}}
    assert check_board.link_resistances(list(board.GetTracks()), holes, rules) == {"VIN": None}


def test_the_link_resistance_of_a_track_is_its_strip_resistance():
    # 100 mm of 0.4 mm, 1 oz (35 um) copper at 20 °C: 1.72e-8 * 0.1 / (0.4e-3 * 35e-6) = 0.1229 ohm
    assert check_board.resistance_milliohms(100.0, 0.4, 1.0, 20.0) == pytest.approx(122.86, abs=0.01)


def test_a_lone_capacitor_at_a_pin_has_the_reach_of_its_size():
    assert check_board.at_pin_reaches({"C3": (100e-9, 1.73)}) == {"C3": check_board.AT_PIN_REACH}
    assert check_board.at_pin_reaches({"C26": (10e-6, 3.88)}) == {"C26": check_board.BULK_AT_PIN_REACH}


def test_a_bulk_capacitor_on_a_pin_that_has_a_small_one_keeps_the_bulk_reach():
    reaches = check_board.at_pin_reaches({"C2": (100e-9, 1.76), "C28": (2.2e-6, 4.24)})
    assert reaches == {"C2": check_board.AT_PIN_REACH, "C28": check_board.BULK_AT_PIN_REACH}
    reaches = check_board.at_pin_reaches({"C23": (10e-6, 2.20), "C4": (100e-9, 2.73)})  # the bulk one nearer
    assert reaches == {"C23": check_board.BULK_AT_PIN_REACH, "C4": check_board.AT_PIN_REACH}


def test_on_a_pin_with_bulk_capacitors_only_the_nearest_stands_at_the_pin_and_the_rest_behind_it():
    reaches = check_board.at_pin_reaches({"C22": (10e-6, 7.24), "C23": (10e-6, 2.20)})
    assert reaches == {"C23": check_board.AT_PIN_REACH, "C22": check_board.SECOND_BULK_AT_PIN_REACH}
    assert check_board.AT_PIN_REACH < check_board.BULK_AT_PIN_REACH < check_board.SECOND_BULK_AT_PIN_REACH


def test_the_switching_supply_names_its_input_loop_within_the_limit(board, netlist, capsys):
    report = design_sources.CheckReport()
    check_board.check_switching_supply(board, netlist, report)
    output = capsys.readouterr().out
    loop = re.search(r"input loop: (C\d+) ([\d.]+) mm of L1 track from pin 16 \(limit ([\d.]+) mm", output)
    assert report.failures == 0 and loop is not None, output
    assert float(loop.group(2)) <= float(loop.group(3)) == check_board.INPUT_LOOP_LIMIT, output


@pytest.mark.parametrize("check", [check_board.check_placed, check_board.check_switching_supply])
def test_no_limit_the_owner_accepted_at_checkpoint_4_is_printed_as_proposed(check, board, netlist, capsys):
    """The reach of the second bulk capacitor and the input loop's limit [owner, 2026-12-10: checkpoint 4]."""
    report = design_sources.CheckReport()
    check(board, netlist, report)
    lines = capsys.readouterr().out.splitlines()
    assert report.failures == 0, [line for line in lines if line.startswith("FAIL")]
    assert not [line for line in lines if "[proposed" in line]


def test_an_input_loop_over_its_limit_fails_the_switching_supply(board, netlist, capsys, monkeypatch):
    monkeypatch.setattr(check_board, "INPUT_LOOP_LIMIT", 0.5)
    failures, lines = run(check_board.check_switching_supply, board, netlist, capsys)
    assert failures == 1 and "input loop" in lines[0], lines


def test_an_input_capacitor_with_no_ground_via_fails_the_switching_supply(board, netlist, capsys):
    for item in board.GetTracks():
        if item.GetClass() == "PCB_VIA" and str(item.GetNetname()) == "GND":
            item.SetNetCode(0)  # no net: the via is no longer a GND via
    failures, lines = run(check_board.check_switching_supply, board, netlist, capsys)
    assert any("input loop" in line and "0 GND vias" in line for line in lines), lines


def test_a_pad_reaches_a_via_at_the_end_of_a_track_of_two_pieces(board):
    hole = next(pad for pad in check_board.pads_by_designator(board, "J2") if str(pad.GetNetname()) == "PC1")
    net, centre = hole.GetNet(), hole.GetPosition()
    knee = pcbnew.VECTOR2I(centre.x, centre.y - pcbnew.FromMM(1.21))  # in the gap to the next hole up, clear of both pads
    end = pcbnew.VECTOR2I(knee.x - pcbnew.FromMM(0.5), knee.y)
    for start, finish in ((centre, knee), (knee, end)):
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(start)
        track.SetEnd(finish)
        track.SetWidth(pcbnew.FromMM(0.2))
        track.SetLayer(pcbnew.F_Cu)
        track.SetNet(net)
        board.Add(track)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(end)
    via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6))
    via.SetDrill(pcbnew.FromMM(0.3))
    via.SetNet(net)
    board.Add(via)
    assert via.m_Uuid.AsString() in check_board.walk_to_vias(board, hole, pcbnew.F_Cu)


OUTPUT_GROUND_LINE = r"output capacitors' GND pads each reach a GND via on L1 without passing another pad \((.*?)\)"


def test_the_switching_supply_names_each_output_capacitors_ground_vias(board, netlist, capsys):
    report = design_sources.CheckReport()
    check_board.check_switching_supply(board, netlist, report)
    output = capsys.readouterr().out
    line = re.search(r"PASS\s+the " + OUTPUT_GROUND_LINE, output)
    assert line is not None, output
    counts = dict(re.findall(r"(C\d+) (\d+)", line.group(1)))
    assert len(counts) == 2 and all(int(count) >= 1 for count in counts.values()), output


def test_an_output_capacitor_with_no_ground_via_of_its_own_fails_the_switching_supply(board, netlist, capsys):
    capacitor = "C25"
    ground_pad = next(pad for pad in check_board.pads_by_designator(board, capacitor) if str(pad.GetNetname()) == "GND")
    own = check_board.walk_to_vias(board, ground_pad, pcbnew.F_Cu)
    assert own, f"{capacitor} reaches no GND via on the committed board"
    for item in board.GetTracks():
        if item.m_Uuid.AsString() in own:
            item.SetNetCode(0)  # no net: the via is no longer a GND via
    failures, lines = run(check_board.check_switching_supply, board, netlist, capsys)
    found = [re.search(OUTPUT_GROUND_LINE, line) for line in lines]
    assert any(match and f"{capacitor} 0" in match.group(1) for match in found), lines


# ---------------------------------------------------------------- the backup diode's 3V3 feed and the inductors' gaps

BACKUP_FEED = "route_backup_diode_supply"


def add_track(board, net, layer, start, end, width):
    """One track of net on board, from start to end in document mm."""
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(check_board.kicad_vector(*start))
    track.SetEnd(check_board.kicad_vector(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net))
    board.Add(track)
    return track


def add_via(board, net, point):
    """One default via of net on board, at point in document mm."""
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(check_board.kicad_vector(*point))
    via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6))
    via.SetDrill(pcbnew.FromMM(0.3))
    via.SetNet(board.FindNet(net))
    board.Add(via)
    return via


def critical_board_without_backup_feed():
    board = stage_boards.critical_board()
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + BACKUP_FEED)
    return board


def critical_board_with_backup_feed():
    """The committed board as the critical stage leaves it, the backup diode's feed laid again by its function."""
    board = critical_board_without_backup_feed()
    router = route_critical.Router(board, BACKUP_FEED)
    route_critical.route_backup_diode_supply(router)
    router.finish()
    return board


def backup_diode_anode(board):
    diode = route_critical.designator("Backup diode")
    return next(pad for pad in check_board.pads_by_designator(board, diode) if str(pad.GetNetname()) == "3V3")


def test_every_critical_routing_function_has_its_checks():
    assert set(check_board.CRITICAL_CHECKS) == set(route_critical.FUNCTIONS)


def test_the_backup_diodes_feed_passes_its_check(netlist, capsys):
    failures, lines = run(check_board.check_backup_diode_supply, critical_board_with_backup_feed(), netlist, capsys)
    assert failures == 0, lines


def test_a_backup_diode_with_no_via_at_its_pad_fails_its_check(netlist, capsys):
    """The critical stage of commit d87ed32 left the diode's 3V3 pad to the autorouter's supply run."""
    failures, lines = run(check_board.check_backup_diode_supply, critical_board_without_backup_feed(), netlist, capsys)
    assert failures == 1 and "the pad reaches 0 vias on L1" in lines[0], lines


def test_a_backup_diode_fed_through_a_via_that_no_l3_track_leaves_fails_its_check(netlist, capsys):
    """As the autorouter fed it on the board of commit d87ed32: 1.8 mm on L1 to a via, and on from there on L4."""
    board = critical_board_without_backup_feed()
    x, y = check_board.pad_center(backup_diode_anode(board))
    via = (x - 1.66, y - 0.39)
    add_track(board, "3V3", pcbnew.F_Cu, (x, y), via, 0.4)
    add_via(board, "3V3", via)
    add_track(board, "3V3", pcbnew.B_Cu, via, (via[0] - 0.4, via[1] - 0.4), 0.4)
    failures, lines = run(check_board.check_backup_diode_supply, board, netlist, capsys)
    assert failures == 1 and "no L3 track leads from its via into the pour" in lines[0], lines
    assert "the pad reaches" not in lines[0], lines


def test_the_backup_diodes_feed_into_the_pour_is_not_taken_for_a_neck(netlist, capsys):
    failures, lines = run(check_board.check_3v3, critical_board_with_backup_feed(), netlist, capsys)
    assert failures == 0, lines


def test_another_l3_track_into_the_pour_still_fails_the_3v3_check(netlist, capsys):
    board = critical_board_with_backup_feed()
    left = route_critical.pour_box(route_critical.Router(board, "test"))[0]
    y = check_board.pad_center(backup_diode_anode(board))[1] - 1.5  # below the feed, clear of it
    add_track(board, "3V3", pcbnew.In2_Cu, (left - 1.0, y), (left + 0.6, y), 0.4)
    failures, lines = run(check_board.check_3v3, board, netlist, capsys)
    assert failures == 1 and "2 L3 tracks reach the pour" in lines[0], lines


def smps_inductor(board):
    return board.FindFootprintByReference(route_critical.designator("SMPS inductor"))


def test_a_track_of_another_net_between_an_inductors_pads_fails_the_inductor_gaps(netlist, capsys):
    """The autorouter ran the backup diode's 3V3 feed between the SMPS inductor's pads (the board of commit d87ed32)."""
    board = stage_boards.critical_board()
    assert run(check_board.check_inductor_gaps, board, netlist, capsys)[0] == 0
    inductor = smps_inductor(board)
    x, y = check_board.document_point_of(inductor.GetPosition())
    add_track(board, "3V3", pcbnew.F_Cu, (x, y - 1.8), (x, y + 1.1), 0.4)
    failures, lines = run(check_board.check_inductor_gaps, board, netlist, capsys)
    assert failures == 1 and f"{inductor.GetReference()}: track of 3V3" in lines[0], lines


def test_a_via_of_another_net_between_an_inductors_pads_fails_the_inductor_gaps(netlist, capsys):
    board = stage_boards.critical_board()
    inductor = smps_inductor(board)
    add_via(board, "GND", check_board.document_point_of(inductor.GetPosition()))
    failures, lines = run(check_board.check_inductor_gaps, board, netlist, capsys)
    assert failures == 1 and f"{inductor.GetReference()}: via of GND" in lines[0], lines


def test_a_track_of_the_inductors_own_net_in_its_gap_passes_the_inductor_gaps(netlist, capsys):
    board = stage_boards.critical_board()
    inductor = smps_inductor(board)
    pad = next(iter(inductor.Pads()))
    x, y = check_board.document_point_of(inductor.GetPosition())
    add_track(board, str(pad.GetNetname()), pcbnew.F_Cu, check_board.pad_center(pad), (x, y), 0.3)
    assert run(check_board.check_inductor_gaps, board, netlist, capsys)[0] == 0


def test_a_track_of_another_net_under_an_inductor_on_another_layer_passes_the_inductor_gaps(netlist, capsys):
    """The L2 ground plane lies between the inductor and the layers below it."""
    board = stage_boards.critical_board()
    x, y = check_board.document_point_of(smps_inductor(board).GetPosition())
    add_track(board, "3V3", pcbnew.B_Cu, (x, y - 1.8), (x, y + 1.1), 0.4)
    assert run(check_board.check_inductor_gaps, board, netlist, capsys)[0] == 0


def test_the_inductor_gaps_are_checked_at_the_critical_stage_and_at_the_finished_stage():
    assert check_board.check_inductor_gaps in check_board.WHOLE_BOARD_CRITICAL_CHECKS
    assert check_board.check_inductor_gaps in check_board.FINISHED_CHECKS


def shell_leg_edge(board):
    """(x of the right edge, y of the centre) of the receptacle's shell leg that lies farthest toward (+x, +y), in
    document mm: the board has no copper of another net to the right of it."""
    receptacle = board.FindFootprintByReference(check_board.usb_receptacle_designator())
    legs = [pad for pad in receptacle.Pads() if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    leg = max(legs, key=lambda pad: sum(check_board.pad_center(pad)))
    box = check_board.document_box(leg.GetBoundingBox())
    return box[1], check_board.pad_center(leg)[1]


def test_a_track_of_another_net_beside_a_shell_leg_fails_the_shell_leg_spacing(netlist, capsys):
    """The VBUS run passed 0.20 mm from the pad of a soldered shell leg (the board of commit 786f68e)."""
    board = stage_boards.critical_board()
    edge, y = shell_leg_edge(board)
    x = edge + 0.3 + 0.2  # a 0.4 mm track, 0.3 mm from the pad
    add_track(board, "PD6", pcbnew.F_Cu, (x, y - 1.0), (x, y + 1.0), 0.4)
    failures, lines = run(check_board.check_shell_leg_spacing, board, netlist, capsys)
    assert failures == 1 and "L1 track of PD6 at 0.30 mm" in lines[0], lines


def test_a_track_of_another_net_beside_a_shell_leg_on_the_back_fails_the_shell_leg_spacing(netlist, capsys):
    """A shell leg is soldered on the back as well: its hole is open in both masks."""
    board = stage_boards.critical_board()
    edge, y = shell_leg_edge(board)
    x = edge + 0.3 + 0.2
    add_track(board, "PD6", pcbnew.B_Cu, (x, y - 1.0), (x, y + 1.0), 0.4)
    failures, lines = run(check_board.check_shell_leg_spacing, board, netlist, capsys)
    assert failures == 1 and "L4 track of PD6 at 0.30 mm" in lines[0], lines


def test_a_via_of_another_net_beside_a_shell_leg_fails_the_shell_leg_spacing(netlist, capsys):
    board = stage_boards.critical_board()
    edge, y = shell_leg_edge(board)
    add_via(board, "PD6", (edge + 0.3 + 0.3, y))  # a 0.6 mm via, 0.3 mm from the pad
    failures, lines = run(check_board.check_shell_leg_spacing, board, netlist, capsys)
    assert failures == 1 and "L1 via of PD6 at 0.30 mm" in lines[0] and "L4 via of PD6 at 0.30 mm" in lines[0], lines


def test_a_track_at_the_spacing_passes_the_shell_leg_spacing(netlist, capsys):
    board = stage_boards.critical_board()
    edge, y = shell_leg_edge(board)
    x = edge + check_board.SHELL_LEG_SPACING + 0.2
    add_track(board, "PD6", pcbnew.F_Cu, (x, y - 1.0), (x, y + 1.0), 0.4)
    failures, lines = run(check_board.check_shell_leg_spacing, board, netlist, capsys)
    assert not any("PD6" in line for line in lines), lines


def test_a_ground_track_beside_a_shell_leg_passes_the_shell_leg_spacing(netlist, capsys):
    """The shell is on GND: ground copper may touch a leg."""
    board = stage_boards.critical_board()
    edge, y = shell_leg_edge(board)
    add_track(board, "GND", pcbnew.F_Cu, (edge + 0.3, y - 1.0), (edge + 0.3, y + 1.0), 0.4)
    failures, lines = run(check_board.check_shell_leg_spacing, board, netlist, capsys)
    assert not any("of GND" in line for line in lines), lines


def test_a_track_beside_a_shell_leg_on_an_inner_layer_passes_the_shell_leg_spacing(netlist, capsys):
    """No solder reaches an inner layer. The clearance rule holds there."""
    board = stage_boards.critical_board()
    edge, y = shell_leg_edge(board)
    x = edge + 0.3 + 0.2
    add_track(board, "PD6", pcbnew.In2_Cu, (x, y - 1.0), (x, y + 1.0), 0.4)
    failures, lines = run(check_board.check_shell_leg_spacing, board, netlist, capsys)
    assert not any("PD6" in line for line in lines), lines


def test_the_shell_leg_spacing_is_checked_at_the_critical_stage_and_at_the_finished_stage():
    assert check_board.check_shell_leg_spacing in check_board.WHOLE_BOARD_CRITICAL_CHECKS
    assert check_board.check_shell_leg_spacing in check_board.FINISHED_CHECKS


def switch_node_inductor_pad_box(board):
    """(left, right, bottom, top) in document mm of the regulator inductor's pad on the switch node."""
    pad = next(pad for footprint in board.GetFootprints() if len(footprint.Pads()) == 2 for pad in footprint.Pads()
               if str(pad.GetNetname()) == "REGULATOR_SWITCH_NODE")
    return check_board.document_box(pad.GetBoundingBox())


def test_the_enable_track_beside_the_switch_nodes_inductor_pad_fails_the_enable_spacing(netlist, capsys):
    """The autorouter ran the regulator's enable net 0.35 mm below the inductor's switch-node pad, on a board rebuilt
    on 2026-12-12 from the sources of commit 1aa74de with the copper at the USB-C receptacle moved."""
    board = stage_boards.critical_board()
    assert run(check_board.check_enable_spacing, board, netlist, capsys)[0] == 0
    left, right, bottom, top = switch_node_inductor_pad_box(board)
    y = bottom - 0.35 - 0.1  # a 0.2 mm track, 0.35 mm from the pad
    add_track(board, "REGULATOR_ENABLE", pcbnew.F_Cu, (left - 3.0, y), (right + 3.0, y), 0.2)
    failures, lines = run(check_board.check_enable_spacing, board, netlist, capsys)
    assert failures == 1 and "L1 track at 0.35 mm" in lines[0], lines


def test_the_enable_track_under_the_switch_node_on_the_back_passes_the_enable_spacing(netlist, capsys):
    """The L2 ground plane lies between the switch node on L1 and a track on L4."""
    board = stage_boards.critical_board()
    left, right, bottom, top = switch_node_inductor_pad_box(board)
    y = (bottom + top) / 2
    add_track(board, "REGULATOR_ENABLE", pcbnew.B_Cu, (left - 3.0, y), (right + 3.0, y), 0.2)
    assert run(check_board.check_enable_spacing, board, netlist, capsys)[0] == 0


def test_the_enable_spacing_is_checked_at_the_finished_stage():
    assert check_board.check_enable_spacing in check_board.FINISHED_CHECKS


OUTPUT_NOTE = "3V3 is an output: do not connect another supply"
OUTPUT_NOTE_MISSING = f"""(missing: ["'{OUTPUT_NOTE}' on the bottom"])"""  # the end of the silkscreen check's line
OUTPUT_NOTE_CENTRE = (0.0, 0.2)  # mm: on the bottom this is free board under the USB-only note


def without_output_note(board):
    """board with the 3V3 output note taken off both sides."""
    for drawing in list(board.GetDrawings()):
        if drawing.GetClass() == "PCB_TEXT" and check_board.normalised(drawing.GetText()) == OUTPUT_NOTE:
            if drawing.GetParentGroup():
                drawing.GetParentGroup().RemoveItem(drawing)
            board.Delete(drawing)
    return board


def with_output_note(board, layer):
    """board with the 3V3 output note added on layer, over its two lines."""
    text = finish_board.new_text(board, check_board.OUTPUT_ONLY_NOTE, layer, finish_board.LABEL_SIZE)
    finish_board.shift_to(text, OUTPUT_NOTE_CENTRE)
    board.Add(text)
    return board


def silkscreen_lines(board, netlist, capsys):
    check_board.check_silkscreen(board, netlist, design_sources.CheckReport())
    return capsys.readouterr().out.splitlines()


def test_the_silkscreen_check_names_the_output_note_it_finds_on_the_bottom(board, netlist, capsys):
    lines = silkscreen_lines(with_output_note(without_output_note(board), pcbnew.B_SilkS), netlist, capsys)
    assert any(line.startswith("PASS") and OUTPUT_NOTE in line for line in lines), lines


def test_a_bottom_without_the_output_note_fails_the_silkscreen(board, netlist, capsys):
    lines = silkscreen_lines(without_output_note(board), netlist, capsys)
    assert any(line.startswith("FAIL") and line.endswith(OUTPUT_NOTE_MISSING) for line in lines), lines


def test_the_output_note_on_the_top_alone_fails_the_silkscreen(board, netlist, capsys):
    lines = silkscreen_lines(with_output_note(without_output_note(board), pcbnew.F_SilkS), netlist, capsys)
    assert any(line.startswith("FAIL") and line.endswith(OUTPUT_NOTE_MISSING) for line in lines), lines
