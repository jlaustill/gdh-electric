"""Tests for route_escape.py, the escape stage between route_critical.py and route_remaining.py (KiCad plan Task 10).
Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest docs/superpowers/specs/mcu-kicad/test_route_escape.py (needs KiCad 9's pcbnew)
"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import route_critical  # noqa: E402
import route_escape  # noqa: E402
import stage_boards  # noqa: E402

HEADER = "Net,Layer,Width,Points,Source\n"
# PD6 from pin 120 in under the body to a via, then L4 north-east to R inner 24 (census24's path, scratch pd6.py)
PD6_ROWS = (HEADER
            + "PD6,F.Cu,0.15,5.79 0.5;5.79 -0.82;5.83 -0.86,test\n"
            + "PD6,via,0.6,5.83 -0.86,test\n"
            + "PD6,B.Cu,0.15,5.83 -0.86;5.83 2.49;7.95 4.61;11.18 4.61;14.92 8.35;14.92 14;17.74 16.82;18.17 16.82;"
              "22.68 21.32;22.68 22.68;24.13 24.13,test\n")


def table(tmp_path, text):
    path = tmp_path / "escape-routes.csv"
    path.write_text(text, encoding="utf-8")
    return path


def group_items(board, name):
    return [item for group in board.Groups() if str(group.GetName()) == name for item in group.GetItems()]


def test_the_table_gives_each_row_its_net_layer_width_points_and_source_in_order(tmp_path):
    pieces = route_escape.read_escape_routes(table(tmp_path, PD6_ROWS))
    assert [(piece.net, piece.layer, piece.width) for piece in pieces] == [("PD6", "F.Cu", 0.15), ("PD6", "via", 0.6),
                                                                          ("PD6", "B.Cu", 0.15)]
    assert pieces[0].points == [(5.79, 0.5), (5.79, -0.82), (5.83, -0.86)]
    assert pieces[1].points == [(5.83, -0.86)] and pieces[2].points[-1] == (24.13, 24.13)
    assert {piece.source for piece in pieces} == {"test"}


@pytest.mark.parametrize("row", ["PD6,In1.Cu,0.15,0 0;1 0,test", "PD6,F.Cu,0.15,0 0,test", "PD6,via,0.6,0 0;1 0,test",
                                 "PD6,F.Cu,0,0 0;1 0,test", "PD6,F.Cu,0.15,0 0;1 0,", "PD6,F.Cu,0.15,0 0;one 0,test"])
def test_a_row_with_another_layer_too_few_or_too_many_points_no_width_or_no_source_is_refused(tmp_path, row):
    with pytest.raises(ValueError):
        route_escape.read_escape_routes(table(tmp_path, HEADER + row + "\n"))


def test_a_source_with_an_unquoted_comma_is_refused_not_cut_at_the_comma(tmp_path):
    """csv.DictReader puts the fields past the header's five under the key None: unrefused, a Source with a bare comma
    reaches the board cut at the comma (the top-right outer lanes' Source read "top-right outer lanes: PA14")."""
    with pytest.raises(ValueError, match="quote"):
        route_escape.read_escape_routes(table(tmp_path, HEADER + "PD6,F.Cu,0.15,0 0;1 0,lanes: PA14, PA15\n"))


def test_a_table_with_another_header_is_refused(tmp_path):
    with pytest.raises(ValueError):
        route_escape.read_escape_routes(table(tmp_path, "Net,Layer,Points\nPD6,F.Cu,0 0;1 0\n"))


def test_each_piece_is_laid_as_it_stands_locked_in_the_escape_group(tmp_path):
    """Every segment and via of the table on the board at its coordinates, in group stage:escape, the group and each
    item locked (route_remaining.py exports locked copper as fixed and deletes only stage:remaining)."""
    board = stage_boards.critical_board()
    count = route_escape.lay_escape(board, route_escape.read_escape_routes(table(tmp_path, PD6_ROWS)))
    items = group_items(board, route_escape.ESCAPE_GROUP)
    assert count == len(items) == 2 + 1 + 10
    assert all(item.IsLocked() for item in items)
    assert all(group.IsLocked() for group in board.Groups() if str(group.GetName()) == route_escape.ESCAPE_GROUP)
    via = next(item for item in items if item.GetClass() == "PCB_VIA")
    assert route_critical.document_point(via.GetPosition()) == pytest.approx((5.83, -0.86), abs=1e-6)
    ends = {tuple(round(value, 4) for value in route_critical.document_point(point))
            for item in items if item.GetClass() == "PCB_TRACK" for point in (item.GetStart(), item.GetEnd())}
    assert {(5.79, 0.5), (22.68, 21.32), (24.13, 24.13)} <= ends


def test_a_piece_on_another_nets_copper_stops_the_stage_naming_it(tmp_path):
    """PD6 west along the pad row from pin 120 and back runs over pin 121's pad: the stage stops, naming the piece, and
    the board keeps no escape copper (the table's coordinates hold only for the placement they were laid on)."""
    board = stage_boards.critical_board()
    rows = PD6_ROWS + "PD6,F.Cu,0.15,5.79 0.5;4.79 0.5;5.79 0.5,across pin 121\n"
    with pytest.raises(SystemExit, match="across pin 121"):
        route_escape.lay_escape(board, route_escape.read_escape_routes(table(tmp_path, rows)))
    assert not group_items(board, route_escape.ESCAPE_GROUP)
    assert not [item for item in board.GetTracks() if str(item.GetNetname()) == "PD6"]


def test_laying_again_replaces_the_stage(tmp_path):
    board = stage_boards.critical_board()
    pieces = route_escape.read_escape_routes(table(tmp_path, PD6_ROWS))
    first = route_escape.lay_escape(board, pieces)
    assert route_escape.lay_escape(board, pieces) == first == len(group_items(board, route_escape.ESCAPE_GROUP))


def test_a_piece_that_meets_its_net_only_by_overlap_stops_the_stage_naming_its_end(tmp_path):
    """Freerouting joins wires only at a common end or inside a pad or via. Two pieces whose copper overlaps 0.04 mm
    apart look joined to KiCad, but Freerouting routes the net again (PA0 looped the board in pipe1): the stage
    refuses such a table, naming the loose end."""
    board = stage_boards.critical_board()
    rows = PD6_ROWS.replace("5.83 2.49;7.95 4.61;11.18 4.61", "5.83 2.49;7.95 4.61,test\nPD6,B.Cu,0.15,7.99 4.61;11.18 4.61")
    with pytest.raises(SystemExit, match=r"loose.*\(7\.95, 4\.61\)"):
        route_escape.lay_escape(board, route_escape.read_escape_routes(table(tmp_path, rows)))
    assert not group_items(board, route_escape.ESCAPE_GROUP)


TOP_RIGHT_BUS = {"PD2": 20, "PD3": 21, "PD4": 22, "PD5": 23, "PD6": 24, "PD7": 25, "PG9": 26, "PG10": 27}


def test_the_top_right_inner_bus_joins_each_pin_to_its_r_inner_hole_through_one_via():
    """Footprint doc §8: pins 114-123's inner-row traces run on L4, one via each. The committed table lays them as one bus
    through the corridor beside U5 to R inner 20-27 [Task 10 ruling]: each net is one copper cluster holding its MCU pin
    and its hole, with exactly one via."""
    board = stage_boards.escaped_board()
    for net, row in TOP_RIGHT_BUS.items():
        clusters, pads = cluster_pads(board, net)
        vias = [item for item in board.GetTracks() if str(item.GetNetname()) == net and item.GetClass() == "PCB_VIA"]
        assert len(clusters) == 1, (net, len(clusters))
        hole = (design_sources.MODULE_HOLES_REFERENCE, f"R-inner-{row}")
        assert hole in pads, (net, pads)
        assert len(vias) == 1, (net, len(vias))


TOP_RIGHT_OUTER = {"PA14": 19, "PA15": 22, "PC10": 23, "PC11": 24, "PC12": 25, "PD0": 27, "PD1": 28}


def cluster_pads(board, net):
    import route_remaining
    clusters = route_remaining.copper_clusters(board, net)
    pads = {(str(item.GetParentFootprint().GetReference()), str(item.GetNumber()))
            for cluster in clusters for item in cluster if item.GetClass() == "PAD"}
    return clusters, pads


def test_the_top_right_outer_lanes_join_each_pin_to_its_r_outer_hole_on_l1_with_no_via():
    """Footprint doc §8: the outer-row traces of the top-right corner stay on L1. The committed table lays PA14, PA15 and
    PC10-PD1 as one L1 bundle past FID3 and over PB3's via to R outer 19 and 22-28 [Task 10 ruling]: one cluster each,
    holding the MCU pin and the hole, with no via and no copper off L1."""
    import pcbnew
    board = stage_boards.escaped_board()
    for net, row in TOP_RIGHT_OUTER.items():
        clusters, pads = cluster_pads(board, net)
        copper = [item for item in board.GetTracks() if str(item.GetNetname()) == net]
        assert len(clusters) == 1, (net, len(clusters))
        assert (design_sources.MODULE_HOLES_REFERENCE, f"R-outer-{row}") in pads, (net, pads)
        assert {item.GetLayer() for item in copper} == {pcbnew.F_Cu}, net
        assert not [item for item in copper if item.GetClass() == "PCB_VIA"], net


def test_boot0s_esd_diode_joins_the_net_on_l1_so_the_net_keeps_two_vias():
    """BOOT0's escape takes two vias (the MCU pin's and R5/R6's); D6 by the button joined through a third (pipe runs:
    BOOT0 3 vias). The table joins D6's pad 1 on L1 round C45 to R6 [Task 10 ruling]: D6, R5, R6, the MCU pin and the
    hole in one cluster, two vias."""
    board = stage_boards.escaped_board()
    clusters, pads = cluster_pads(board, "BOOT0")
    vias = [item for item in board.GetTracks() if str(item.GetNetname()) == "BOOT0" and item.GetClass() == "PCB_VIA"]
    assert len(clusters) == 1
    assert {("D6", "1"), ("R5", "1"), ("R6", "2"), (design_sources.microcontroller_designator(), "135")} <= pads
    assert len(vias) == 2


def test_the_rail_ground_switch_gate_joins_r14_to_q4s_gate_on_l1():
    """RAIL_GROUND_SWITCH_GATE's four pads sat in three L1 islands ({Q3, R15}, {Q4}, {R14}): Freerouting joined them
    through four vias. VBUS_PROTECTED's leg beside Q4 moves to x 6.97, which opens an L1 lane from R14 up past Q4's drain
    pad to Q4's gate [Task 10 ruling]: after the escape stage R14 and Q4's gate are one cluster with no via, so the
    remaining route needs two vias at most (one L4 hop to Q3 and R15)."""
    board = stage_boards.escaped_board()
    clusters, pads = cluster_pads(board, "RAIL_GROUND_SWITCH_GATE")
    joined = [cluster for cluster in clusters
              if {("R14", "2"), ("Q4", "1")} <= {(str(item.GetParentFootprint().GetReference()), str(item.GetNumber()))
                                                  for item in cluster if item.GetClass() == "PAD"}]
    vias = [item for item in board.GetTracks()
            if str(item.GetNetname()) == "RAIL_GROUND_SWITCH_GATE" and item.GetClass() == "PCB_VIA"]
    assert joined
    assert vias == []


def test_vins_charge_pump_capacitors_join_c45_west_of_their_pads_inside_boot0s_branch():
    """BOOT0's L1 branch round C45 closes the area round U3's VIN pin 3 and C41/C42's VIN pads, whose charge-pump pads
    (y 10.68) wall them off from VIN to the north: rest4 left them apart. The escape stage joins them to C45's VIN pad up
    the strip west of C42, BOOT0's leg moved out to x -13.12 to make room [Task 10 ruling]."""
    board = stage_boards.escaped_board()
    clusters, pads = cluster_pads(board, "VIN")
    wanted = {("C41", "2"), ("C42", "2"), ("U3", "3"), ("C45", "1")}
    assert any(wanted <= {(str(item.GetParentFootprint().GetReference()), str(item.GetNumber()))
                          for item in cluster if item.GetClass() == "PAD"} for cluster in clusters)
    assert not [item for item in board.GetTracks() if str(item.GetNetname()) == "VIN" and item.GetClass() == "PCB_VIA"
                and item.GetParentGroup() and str(item.GetParentGroup().GetName()) == "stage:escape"]


def test_the_boot0_button_net_joins_r6_to_the_button_on_l1_outside_boot0s_branch():
    """R6's button pad sits outside BOOT0's L1 branch and the button inside its reach: BOOT0's L4 run from R5 out to its
    hole walls L4 off, so Freerouting left them apart (rest5). The escape stage joins them on L1 up the strip between
    BOOT0's west leg and R12, west of SW2's 3V3 pad and under the button between its pad rows [Task 10 ruling]."""
    board = stage_boards.escaped_board()
    clusters, pads = cluster_pads(board, "BOOT0_BUTTON")
    assert any({("R6", "1"), ("SW2", "2")} <= {(str(item.GetParentFootprint().GetReference()), str(item.GetNumber()))
                                               for item in cluster if item.GetClass() == "PAD"} for cluster in clusters)
    assert not [item for item in board.GetTracks()
                if str(item.GetNetname()) == "BOOT0_BUTTON" and item.GetClass() == "PCB_VIA"]
