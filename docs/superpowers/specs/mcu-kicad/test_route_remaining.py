"""Tests for the Specctra design route_remaining gives Freerouting (KiCad plan Task 10). Dedicated to the public domain
under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest docs/superpowers/specs/mcu-kicad/test_route_remaining.py (needs KiCad 9's pcbnew)
"""
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import route_critical  # noqa: E402
import route_remaining  # noqa: E402
import stage_boards  # noqa: E402

KEEPOUT_TOLERANCE = 6  # um: the keep-out's arcs are drawn outside the true outline by at most 5 um, then rounded


def via_keepout_boxes(text, name):
    """Each via keep-out named name in a Specctra design, as layer -> (x min, x max, y min, y max) in um, y up."""
    boxes = {}
    for layer, numbers in re.findall(rf'\(via_keepout "{re.escape(name)}" \(polygon (\S+) 0 ([-0-9 ]+)\)\)', text):
        values = [int(value) for value in numbers.split()]
        boxes[layer] = (min(values[0::2]), max(values[0::2]), min(values[1::2]), max(values[1::2]))
    return boxes


def opening_box(pad, layer, grow):
    """A pad's copper bounding box grown by grow (nm, negative to shrink) and its mask expansion, as (x min, x max,
    y min, y max) in um, y up."""
    box = pad.GetBoundingBox()
    reach = grow + pad.GetSolderMaskExpansion(layer)
    return ((box.GetLeft() - reach) / 1000, (box.GetRight() + reach) / 1000,
            -(box.GetBottom() + reach) / 1000, -(box.GetTop() - reach) / 1000)


def freerouting_shrink(router):
    """How far (nm) each keep-out lies inside its pad's opening: Freerouting keeps a via's copper and the clearance off
    a keep-out (measured on rr15: its vias stood 0.76 mm from the openings of keep-outs grown by 0.3 mm), while
    check_tented_vias keeps only the drill and the soldermask web off the opening."""
    return route_critical.to_nm(router.design("default via diameter") / 2 + router.design("clearance")
                                - router.design("default via drill") / 2 - router.design("soldermask web"))


def test_remaining_design_keeps_vias_off_each_pad_opening_by_the_drill_radius_and_the_web():
    """check_board.py check_tented_vias: a via's drill, grown by the soldermask web, stays off every pad's opening, its
    own net's included. Freerouting ignores (control (via_at_smd off)), so each opening is a via keep-out: an SMD pad's
    on its own side, a hole's on both. Freerouting keeps a via's copper and the clearance off it, so the keep-out lies
    inside the opening by the difference."""
    import pcbnew
    board = stage_boards.critical_board()
    router = route_critical.Router(board, "test")
    shrink = freerouting_shrink(router)
    text = route_remaining.remaining_design(board)
    smd = router.pad("U4", "1")
    boxes = via_keepout_boxes(text, "U4.1 opening")
    assert set(boxes) == {"F.Cu"}
    hole = router.pad(design_sources.MODULE_HOLES_REFERENCE, "R-outer-1")
    hole_boxes = via_keepout_boxes(text, f"{design_sources.MODULE_HOLES_REFERENCE}.R-outer-1 opening")
    assert set(hole_boxes) == {"F.Cu", "B.Cu"}
    for pad, layer, box in ((smd, pcbnew.F_Cu, boxes["F.Cu"]), (hole, pcbnew.F_Cu, hole_boxes["F.Cu"]),
                            (hole, pcbnew.B_Cu, hole_boxes["B.Cu"])):
        expected = opening_box(pad, layer, -shrink)
        assert all(abs(found - wanted) <= KEEPOUT_TOLERANCE for found, wanted in zip(box, expected)), (box, expected)


def test_a_pad_narrower_than_twice_the_shrink_keeps_a_thin_core_along_its_middle():
    """A microcontroller pad (0.3 mm across) would vanish if shrunk by the full difference on each side: its keep-out
    is a thin core along the pad's middle, so a via still keeps the via radius and the clearance off that line."""
    import pcbnew
    board = stage_boards.critical_board()
    router = route_critical.Router(board, "test")
    shrink = freerouting_shrink(router)
    microcontroller = design_sources.microcontroller_designator()
    pad = router.pad(microcontroller, "1")
    size = pad.GetSize(pcbnew.F_Cu)
    assert min(size.x, size.y) < 2 * shrink
    x_min, x_max, y_min, y_max = via_keepout_boxes(route_remaining.remaining_design(board),
                                                   f"{microcontroller}.1 opening")["F.Cu"]
    centre = pad.GetPosition()  # nm, y down; the keep-out is in Specctra's um, y up
    thin = min(x_max - x_min, y_max - y_min)
    assert thin <= 2 * route_remaining.KEEPOUT_CORE * 1000 + KEEPOUT_TOLERANCE
    assert abs((x_min + x_max) / 2 - centre.x / 1000) <= KEEPOUT_TOLERANCE
    assert abs((y_min + y_max) / 2 + centre.y / 1000) <= KEEPOUT_TOLERANCE


# ---------------------------------------------------------------- the run's tracks that end in nothing

def remaining_router():
    board = stage_boards.critical_board()
    return board, route_critical.Router(board, "test", group_name=route_remaining.REMAINING_GROUP)


def track_ends(board):
    return {(str(track.GetNetname()), route_critical.document_point(track.GetStart()),
             route_critical.document_point(track.GetEnd())) for track in board.GetTracks() if track.GetClass() == "PCB_TRACK"}


def test_prune_deletes_the_runs_tracks_that_end_in_nothing_until_none_is_left_and_leaves_other_copper():
    """Freerouting leaves short tails where it meets fixed wiring (census24: 12, DRC track_dangling). A tail off a via
    goes, then the segment it hung from, whose end it was; a dangling track of another stage stays."""
    import pcbnew
    board, router = remaining_router()
    other = route_critical.Router(board, "test", group_name="stage:other")
    anchor = (60.0, 60.0)  # off the board: the tail lies on no copper of the layout (on a track it would not dangle)
    other.via("GND", anchor)
    bend = (anchor[0] + 0.01, anchor[1] + 0.01)
    router.track("GND", pcbnew.F_Cu, [anchor, bend, (bend[0], bend[1] + 0.02)], 0.2)
    other.track("GND", pcbnew.F_Cu, [(8.0, -14.0), (9.0, -14.0)], 0.2)
    removed = route_remaining.prune_dangling_tracks(board, router)

    def rounded(point):
        return tuple(round(value, 3) for value in point)

    assert sorted((rounded(start), rounded(end)) for _, start, end in removed) == sorted(
        [(rounded(anchor), rounded(bend)), (rounded(bend), rounded((bend[0], bend[1] + 0.02)))])
    assert router.items == []
    assert ("GND", (8.0, -14.0), (9.0, -14.0)) in track_ends(board)


def test_prune_keeps_a_dangling_track_whose_removal_would_break_a_join():
    """A track that runs through a pad and ends beyond it dangles for DRC, yet joins the pad (KiCad counts the overlap):
    deleting it would leave the pad unconnected, so it stays."""
    import pcbnew
    board, router = remaining_router()
    pin = router.at(router.pad("U1", "131"))
    hole = router.at(next(pad for pad in router.footprints["J2"].Pads() if str(pad.GetNetname()) == "PB4"))
    router.track("PB4", pcbnew.F_Cu, [pin, (pin[0], hole[1]), (hole[0] - 1.5, hole[1])], 0.2)
    assert route_remaining.prune_dangling_tracks(board, router) == []
    assert len(router.items) == 2


def keepout_boxes(text, name):
    """Each keep-out (wires and vias) named name, as (layer, (x min, x max, y min, y max)) in um, y up."""
    boxes = []
    for layer, numbers in re.findall(rf'\(keepout "{re.escape(name)}" \(polygon (\S+) 0 ([-0-9 ]+)\)\)', text):
        values = [int(value) for value in numbers.split()]
        boxes.append((layer, (min(values[0::2]), max(values[0::2]), min(values[1::2]), max(values[1::2]))))
    return boxes


def test_remaining_design_keeps_copper_the_edge_clearance_off_the_board_edge():
    """fabrication-rules.csv copper to board edge (0.4 mm): Freerouting keeps copper only its clearance off the
    boundary (census24: a 3V3 via 0.38 mm from the edge, DRC copper_edge_clearance). A keep-out strip along each edge,
    as wide as the edge clearance less the clearance (Freerouting keeps copper and the clearance off a keep-out), on
    every copper layer."""
    import pcbnew
    board = stage_boards.critical_board()
    router = route_critical.Router(board, "test")
    text = route_remaining.remaining_design(board)
    outline = next(item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts).GetBoundingBox()
    left, right = outline.GetLeft() / 1000, outline.GetRight() / 1000
    bottom, top = -outline.GetBottom() / 1000, -outline.GetTop() / 1000
    strip = (router.design("copper to board edge") - router.design("clearance")) * 1000
    boxes = keepout_boxes(text, "board edge")
    for layer in route_critical.ALL_COPPER:
        mine = [box for name, box in boxes if name == layer]
        assert any(box[0] <= left and box[1] >= left + strip - 1 and box[2] <= bottom and box[3] >= top for box in mine)
        assert any(box[1] >= right and box[0] <= right - strip + 1 and box[2] <= bottom and box[3] >= top for box in mine)
        assert any(box[2] <= bottom and box[3] >= bottom + strip - 1 and box[0] <= left and box[1] >= right for box in mine)
        assert any(box[3] >= top and box[2] <= top - strip + 1 and box[0] <= left and box[1] >= right for box in mine)


def test_a_guard_end_beside_its_trace_is_tied_by_a_via_over_the_end_where_no_ring_spot_fits():
    """VREF+'s lower guard at its hole (L inner 9), once PA0's L1 run passes below it (bl2's piece): a via fits only in a
    sliver just off the guard, away from VREF+, close enough that the end lies inside its copper, which the ring search
    misses (census25: left open, DRC track_dangling). The tie finds it and needs no stub."""
    import pcbnew
    board, router = remaining_router()
    pieces = route_critical.Router(board, "test", group_name="stage:bottom-left")
    pieces.track("PA0", pcbnew.F_Cu, [(-21.4, -15.15), (-21.465, -15.085), (-25.245, -15.085)], 0.15)
    end = (-23.05, -14.42)
    assert end in [tuple(round(value, 2) for value in route_critical.document_point(point))
                   for _, point in route_critical.open_ground_ends(board)]
    tied, _ = route_remaining.tie_guard_ends(board, router)
    assert (end, "via") in tied
    vias = [route_critical.document_point(item.GetPosition()) for item in router.items if item.GetClass() == "PCB_VIA"]
    assert any(route_critical.distance(via, end) <= router.design("default via diameter") / 2 - route_critical.GUARD_WIDTH / 2
               + 0.01 for via in vias)
    assert not any(item.GetClass() == "PCB_TRACK" and route_critical.distance(route_critical.document_point(item.GetStart()), end) < 0.01
                   for item in router.items)


def test_no_guard_end_is_tied_by_a_stub_that_breaks_the_bend_rule():
    """A tie's stub leaves its guard's end within the bend rule and meets other copper within it (track_bends.py), or
    is not laid. Before the rule a stub might turn up to 135 degrees off its guard: the LSE guard's bottom end, which
    has the crystal's OUT trace straight on, got one that doubled back to a via."""
    board = stage_boards.escaped_board()  # as the stage finds the board: the escape routes leave the ties less room
    router = route_critical.Router(board, "", group_name=route_remaining.REMAINING_GROUP)
    route_remaining.tie_guard_ends(board, router)
    assert route_remaining.keep_bend_rule(router) == (0, 0)  # nothing to cut, nothing to square, nothing left


def net_items(router, net):
    return [item for item in router.items if str(item.GetNetname()) == net]


def detour_pd6(router):
    """PD6 joined already (pin 120, one escape via, L4 to R inner 24); this adds a loop from its L4 run back to the hole
    through two more vias, as Freerouting does when it misses a join."""
    import pcbnew
    router.track("PD6", pcbnew.B_Cu, [(22.68, 21.32), (21.5, 22.9)], 0.15)
    router.via("PD6", (21.5, 22.9))
    router.track("PD6", pcbnew.F_Cu, [(21.5, 22.9), (23.0, 22.9)], 0.15)
    router.via("PD6", (23.0, 22.9))
    router.track("PD6", pcbnew.B_Cu, [(23.0, 22.9), (24.13, 24.13)], 0.15)


def test_repair_deletes_a_nets_remaining_copper_when_the_net_is_joined_without_it():
    board = stage_boards.escaped_board()
    router = route_critical.Router(board, "", group_name=route_remaining.REMAINING_GROUP)
    detour_pd6(router)
    report = route_remaining.repair_nets(board, router, nets=["PD6"])
    assert report == [("PD6", "redundant", 1)]
    assert not net_items(router, "PD6")
    assert len(route_remaining.copper_clusters(board, "PD6")) == 1


def test_repair_deletes_a_nets_remaining_copper_that_the_net_is_joined_without_even_within_the_via_budget():
    """Freerouting lays a second wire to a pad that a fixed track joins in KiCad's sense and not in its own (a track
    that runs through the pad, or ends in it near its edge): on the scratch build of 2026-12-10 one on each LSE
    crystal net, one on the regulator's feedback net. Such copper goes, whatever the net's via count."""
    import pcbnew
    board = stage_boards.escaped_board()
    router = route_critical.Router(board, "", group_name=route_remaining.REMAINING_GROUP)
    router.track("PD6", pcbnew.B_Cu, [(22.68, 21.32), (21.5, 22.9), (24.13, 24.13)], 0.15)  # a second way to the hole
    report = route_remaining.repair_nets(board, router, nets=["PD6"])
    assert report == [("PD6", "redundant", 1)]
    assert not net_items(router, "PD6")
    assert len(route_remaining.copper_clusters(board, "PD6")) == 1


# A net the escape stage leaves in two pieces, for the repair step's tests. PD4, the first case, joins in the escape
# stage's top-right bus since the Task 10 ruling; PB12, the second, is laid by the table since the in-line rails were
# widened [owner, 2026-12-10: "widen"]. The ideal-diode controller's gate net is left to Freerouting.
APART_AFTER_ESCAPE = "VIN_IDEAL_DIODE_GATE"


def test_repair_leaves_a_net_alone_that_needs_its_remaining_copper_and_is_within_the_via_budget():
    board = stage_boards.escaped_board()
    router = route_critical.Router(board, "", group_name=route_remaining.REMAINING_GROUP)
    assert route_remaining.repair_nets(board, router, nets=[APART_AFTER_ESCAPE])[0][:2] == (APART_AFTER_ESCAPE, "routed")
    laid = [item.m_Uuid.AsString() for item in net_items(router, APART_AFTER_ESCAPE)]
    assert laid
    assert route_remaining.repair_nets(board, router, nets=[APART_AFTER_ESCAPE]) == []
    assert [item.m_Uuid.AsString() for item in net_items(router, APART_AFTER_ESCAPE)] == laid
    assert len(route_remaining.copper_clusters(board, APART_AFTER_ESCAPE)) == 1


def test_repair_routes_a_net_freerouting_left_apart_within_the_via_budget():
    """Step 3: a net Freerouting did not join is routed by the maze router, escape and remaining vias together at most
    REMAINING_VIA_BUDGET, in stage:remaining."""
    board = stage_boards.escaped_board()
    router = route_critical.Router(board, "", group_name=route_remaining.REMAINING_GROUP)
    assert len(route_remaining.copper_clusters(board, APART_AFTER_ESCAPE)) == 2
    report = route_remaining.repair_nets(board, router, nets=[APART_AFTER_ESCAPE])
    assert len(report) == 1 and report[0][:2] == (APART_AFTER_ESCAPE, "routed")
    assert report[0][2] <= design_sources.VIA_BUDGET
    assert len(route_remaining.copper_clusters(board, APART_AFTER_ESCAPE)) == 1
    assert net_items(router, APART_AFTER_ESCAPE)


def test_repair_keeps_freeroutings_copper_for_a_net_no_route_brings_within_the_budget():
    board = stage_boards.escaped_board()
    router = route_critical.Router(board, "", group_name=route_remaining.REMAINING_GROUP)
    detour_pd6(router)
    report = route_remaining.repair_nets(board, router, nets=["PD6"], budget=0)
    assert report == [("PD6", "kept", 3)]
    assert len(net_items(router, "PD6")) == 5
    assert sum(item.GetClass() == "PCB_VIA" for item in board.GetTracks() if str(item.GetNetname()) == "PD6") == 3


# ---------------------------------------------------------------- the bend rule on the run's copper

def run_on_fixed_copper(fixed_tracks, run_tracks):
    """A bare board with net A: another stage's tracks, then the run's router with its tracks; all on B.Cu, 0.2 mm."""
    router = stage_boards.bare_router("A", group_name=route_remaining.REMAINING_GROUP)
    fixed = route_critical.Router(router.board, "stage:other")
    for points in fixed_tracks:
        fixed.track("A", router.pcbnew.B_Cu, points, 0.2)
    for points in run_tracks:
        router.track("A", router.pcbnew.B_Cu, points, 0.2)
    return router


def test_the_runs_sharp_corners_are_cut_and_its_45_degree_branches_squared():
    import track_bends
    router = run_on_fixed_copper([[(0.0, 0.0), (10.0, 0.0)]],
                                 [[(5.0, 0.0), (8.0, 3.0)], [(20.0, 0.0), (24.0, 0.0), (24.0, 3.0)]])
    assert len(track_bends.board_violations(router.board)) == 2
    assert route_remaining.keep_bend_rule(router) == (1, 1)
    assert not track_bends.board_violations(router.board)


def test_a_bend_the_run_makes_with_fixed_copper_stops_the_stage_naming_it():
    """The run's track leaves the end of another stage's track at a right angle: neither a corner of the run's own
    tracks nor a branch to square, so the stage stops."""
    router = run_on_fixed_copper([[(0.0, 0.0), (5.0, 0.0)]], [[(5.0, 0.0), (5.0, 3.0)]])
    with pytest.raises(SystemExit, match=r"1 .*bend of 90\.0 degrees on A at \(5\.000, 0\.000\)"):
        route_remaining.keep_bend_rule(router)


def test_a_bend_of_other_stages_copper_does_not_stop_this_stage():
    router = run_on_fixed_copper([[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0)]], [[(20.0, 0.0), (24.0, 0.0)]])
    assert route_remaining.keep_bend_rule(router) == (0, 0)
