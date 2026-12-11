"""Tests for the via spacing route_critical.Router.via_fits and maze_router.BoardRouter judge (KiCad plan Task 10): the
board's hole-to-hole rule is a gap between drills. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest docs/superpowers/specs/mcu-kicad/test_route_critical.py (needs KiCad 9's pcbnew)
"""
import pathlib
import sys
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import maze_router  # noqa: E402
import route_critical  # noqa: E402
import stage_boards  # noqa: E402
import track_bends  # noqa: E402

SPOT = (8.0, -14.0)  # under the microcontroller's body, clear of copper on the committed board


def router_with_via():
    board = stage_boards.critical_board()
    router = route_critical.Router(board, "test")
    router.via("GND", SPOT)
    return router


def drill_gap_centres(router):
    """The centre distance at which two default vias' drills stand exactly the hole-to-hole gap apart."""
    return router.design("default via drill") + router.design("hole to hole")


def test_via_fits_spaces_a_via_by_the_gap_between_drills():
    router = router_with_via()
    microcontroller = design_sources.microcontroller_designator()
    reach = drill_gap_centres(router)
    assert router.via_fits((SPOT[0] + reach + 0.01, SPOT[1]), "GND", ignore_courtyards=(microcontroller,))
    assert not router.via_fits((SPOT[0] + reach - 0.01, SPOT[1]), "GND", ignore_courtyards=(microcontroller,))


def test_board_router_frees_a_via_the_drill_gap_away():
    router = router_with_via()
    microcontroller = design_sources.microcontroller_designator()
    maze = maze_router.BoardRouter(router, (SPOT[0] - 2.0, SPOT[0] + 2.0, SPOT[1] - 2.0, SPOT[1] + 2.0), 0.2, step=0.025,
                                   margin=0.02, ignore_courtyards=(microcontroller,))
    _, vias = maze.free("GND")
    reach = drill_gap_centres(router)
    assert vias[maze.grid.cell((SPOT[0] + reach + 0.05, SPOT[1]))]
    assert not vias[maze.grid.cell((SPOT[0] + reach - 0.05, SPOT[1]))]


# ---------------------------------------------------------------- the VREF+ climb's entry into its hole

HOLE_RADIUS, PITCH, CLEARANCE, CLIMB_X = 0.85, 2.54, 0.16, -22.48
INNER_COLUMN_X, OUTER_COLUMN_X = -24.13, -26.67


def guard_end_gap(end, target):
    """Copper gap from a guard's end cap to the target hole's pad."""
    import math
    return math.dist(end, target) - HOLE_RADIUS - route_critical.GUARD_WIDTH / 2


def test_reference_entry_into_an_inner_hole_turns_in_on_its_row():
    target = (INNER_COLUMN_X, -13.97)
    pitch = route_critical.VREF_GUARD_PITCH
    for climb_x in (CLIMB_X, -20.99):  # a corridor as narrow as beside the SMPS capacitors, and a wide one below them
        entry = route_critical.reference_hole_entry(target, HOLE_RADIUS, INNER_COLUMN_X, PITCH, climb_x, CLEARANCE)
        assert entry.turn_y == target[1]
        assert entry.reference == [(climb_x, target[1]), target]
        for guard, side in ((entry.outer, -1), (entry.upper, +1)):  # both turn in a guard pitch off the tail
            assert guard[0] == (climb_x + side * pitch, target[1] + side * pitch)
            assert [y for _, y in guard] == [target[1] + side * pitch] * len(guard)
            assert guard_end_gap(guard[-1], target) >= CLEARANCE
        assert entry.outer[-1][0] == entry.upper[-1][0] < climb_x - pitch  # under and over the whole tail


def test_reference_entry_carries_the_upper_guard_into_a_ground_hole_above_the_target():
    """Where the hole above the target is GND, the upper guard does not stop short of the target's pad (an end that
    only a stub sharper than the bend rule allows could tie to anything): it leaves the tail at 45 degrees, clear of
    the target's pad, and runs up the hole column to that hole's centre. The west guard stays as it was."""
    target = (INNER_COLUMN_X, -13.97)
    pitch = route_critical.VREF_GUARD_PITCH
    plain = route_critical.reference_hole_entry(target, HOLE_RADIUS, INNER_COLUMN_X, PITCH, CLIMB_X, CLEARANCE)
    entry = route_critical.reference_hole_entry(target, HOLE_RADIUS, INNER_COLUMN_X, PITCH, CLIMB_X, CLEARANCE,
                                                ground_above=True)
    assert plain.upper_tie == []
    assert (entry.turn_y, entry.reference, entry.outer) == (plain.turn_y, plain.reference, plain.outer)
    assert entry.upper[0] == plain.upper[0] and len(entry.upper) == 2
    assert entry.upper[-1][1] == target[1] + pitch and entry.upper[-1][0] < CLIMB_X  # beside the tail first
    guard = entry.upper + entry.upper_tie
    assert guard[-1] == (INNER_COLUMN_X, target[1] + PITCH)
    assert [track_bends.heading(start, end) for start, end in zip(guard, guard[1:])] == pytest.approx([180.0, 135.0, 90.0])
    for start, end in zip(guard, guard[1:]):
        gap = track_bends.distance_to_segment(target, start, end) - HOLE_RADIUS - route_critical.GUARD_WIDTH / 2
        assert gap >= CLEARANCE


def test_reference_entry_keeps_the_upper_guards_plain_end_where_the_45_degree_leg_would_start_east_of_the_climb():
    """The climb 1.1 mm from the hole column: the leg that clears the target's pad starts 1.2 mm from it. No tie."""
    target = (INNER_COLUMN_X, -13.97)
    entry = route_critical.reference_hole_entry(target, HOLE_RADIUS, INNER_COLUMN_X, PITCH, INNER_COLUMN_X + 1.1,
                                                CLEARANCE, ground_above=True)
    plain = route_critical.reference_hole_entry(target, HOLE_RADIUS, INNER_COLUMN_X, PITCH, INNER_COLUMN_X + 1.1, CLEARANCE)
    assert entry == plain


def test_reference_entry_into_an_outer_hole_turns_between_the_inner_holes():
    target = (OUTER_COLUMN_X, 1.27)
    pitch = route_critical.VREF_GUARD_PITCH
    entry = route_critical.reference_hole_entry(target, HOLE_RADIUS, INNER_COLUMN_X, PITCH, CLIMB_X, CLEARANCE)
    assert entry.turn_y == 0.0
    assert entry.reference == [(CLIMB_X, 0.0), (INNER_COLUMN_X, 0.0), target]
    for guard, side in ((entry.outer, -1), (entry.upper, +1)):
        assert guard[0] == (CLIMB_X + side * pitch, side * pitch)
        neighbour = (INNER_COLUMN_X, side * PITCH / 2)  # the inner hole beside the turn on that side
        assert guard[-1][1] == side * pitch and guard_end_gap(guard[-1], neighbour) >= CLEARANCE


# ---------------------------------------------------------------- the USB pair's channel, before the pair exists

CHANNEL_SPOT = (4.425, 5.0)  # between the pair's L4 runs above the package, clear of other copper without the pair


def test_via_fits_keeps_off_the_usb_pair_channel_before_the_pair_is_routed(monkeypatch):
    """route_decoupling_and_ground_vias runs before route_usb_pair: on a fresh board a GND via sat on the pair's L4
    channel at (4.31, 2.25) and shorted it (Task 10, check_copper_conflicts)."""
    board = stage_boards.critical_board()
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + "route_usb_pair")
    router = route_critical.Router(board, "test")
    assert not router.via_fits(CHANNEL_SPOT, "GND")
    monkeypatch.setattr(route_critical, "VIA_FREE_LANES", {})
    assert router.via_fits(CHANNEL_SPOT, "GND")  # the lane, nothing else, keeps the via out


CLIMB_SPOT = (route_critical.RESET_CLIMB_X, 4.5)  # on the reset branch's L3 climb left of the package, clear of other copper


def test_via_fits_keeps_off_the_reset_climb_before_the_reset_branch_is_routed(monkeypatch):
    """route_microcontroller_switching_supply runs before route_reset_branch, whose L3 climb passes between the SMPS
    parts: a via of theirs on its line would stand on it (owner decision 1 (c), 2026-12-10: the parts moved, and their
    vias with them)."""
    board = stage_boards.critical_board()
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + "route_reset_branch")
    router = route_critical.Router(board, "test")
    assert not router.via_fits(CLIMB_SPOT, "GND")
    monkeypatch.setattr(route_critical, "VIA_FREE_LANES", {})
    assert router.via_fits(CLIMB_SPOT, "GND")  # the lane, nothing else, keeps the via out


def test_each_low_speed_crystal_track_that_joins_a_pad_ends_on_the_pads_centre():
    """Freerouting takes a pad as joined only by a wire that ends on the pad's centre. A crystal track that stops where
    it enters the pad leaves the pad open for Freerouting, which then lays a second wire from the pad's centre to the
    net: on the scratch build of 2026-12-10, one to the crystal's OUT pad and one to the IN capacitor's."""
    board = stage_boards.critical_board()
    name = "route_low_speed_crystal"
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + name)
    router = route_critical.Router(board, name)
    route_critical.route_low_speed_crystal(router)
    ends = {}
    for item in router.items:
        if item.GetClass() == "PCB_TRACK" and str(item.GetNetname()) != "GND":
            ends.setdefault(str(item.GetNetname()), []).extend(
                route_critical.document_point(point) for point in (item.GetStart(), item.GetEnd()))
    assert len(ends) == 2  # the crystal's two nets
    pads = [(str(footprint.GetReference()), str(pad.GetNumber()), str(pad.GetNetname()), router.at(pad))
            for footprint in board.GetFootprints() for pad in footprint.Pads() if str(pad.GetNetname()) in ends]
    assert len(pads) == 6  # per net the pin, the crystal's pad and the load capacitor's
    off_centre = [(designator, number) for designator, number, net, centre in pads
                  if min(route_critical.distance(centre, end) for end in ends[net]) > 0.001]
    assert off_centre == []


def test_the_low_speed_out_riser_enters_its_pad_at_the_right_edge_unless_a_pad_below_reaches_farther():
    """The LSE lane meets the group under the crystal's OUT pad (x -13.547..-12.547). With nothing below the pad's column
    OUT rises just inside the pad's right edge, which leaves IN its clearance from the pad; a pad below that reaches
    farther right (the SMPS input capacitor stood there until owner decision 1 (c)) pushes the riser past it."""
    out_pad = (-13.547, -12.547, -5.068, -3.268)
    assert route_critical.low_speed_out_riser(out_pad, [], 0.2, 0.2) == pytest.approx(-12.647)
    assert route_critical.low_speed_out_riser(out_pad, [-12.885], 0.2, 0.2) == pytest.approx(-12.582)
    assert route_critical.low_speed_out_riser(out_pad, [-13.7, -13.3], 0.2, 0.2) == pytest.approx(-12.647)


def test_a_pad_stub_runs_straight_to_a_point_in_line_with_the_pad_and_takes_one_45_degree_leg_otherwise():
    box = (-2.0, -1.0, -3.0, 0.0)  # a pad: left, right, bottom, top
    assert route_critical.pad_stub(box, (0.5, -1.5), 0.3) == [(-1.3, -1.5), (0.5, -1.5)]  # beside the pad, in its rows
    assert route_critical.pad_stub(box, (-1.5, 0.8), 0.3) == [(-1.5, -0.3), (-1.5, 0.8)]  # above it, in its columns
    stub = route_critical.pad_stub(box, (0.7, 0.4), 0.3)  # past its corner: 0.7 mm up over 2.0 mm across
    assert [pytest.approx(point) for point in stub] == [(-1.3, -0.3), (-0.6, 0.4), (0.7, 0.4)]
    assert route_critical.pad_stub(box, (-1.5, -1.5), 0.3) == [(-1.5, -1.5)]  # a point inside the pad needs no stub


def test_a_pad_reaches_a_via_of_its_net_on_l1_through_tracks_and_other_pads():
    """A supply pad that another group has joined to a via of its net needs none from
    route_decoupling_and_ground_vias: pin 19's capacitor reaches the SMPS input capacitor's vias through that
    capacitor's pad (owner decision 1 (c), 2026-12-10). Shown here on two GND pads with that group's copper taken off."""
    import pcbnew
    board = stage_boards.critical_board()
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + "route_decoupling_and_ground_vias")
    router = route_critical.Router(board, "test")
    first, second = router.pad("C3", "2"), router.pad("C4", "2")
    beside = (router.at(second)[0] - 1.5, router.at(second)[1])
    assert not route_critical.reaches_via_on_l1(router, first)
    router.track("GND", pcbnew.F_Cu, [router.at(first), router.at(second)], 0.25)
    router.track("GND", pcbnew.F_Cu, [(router.at(second)[0] - 0.3, router.at(second)[1]), beside], 0.25)
    assert not route_critical.reaches_via_on_l1(router, first)  # tracks and a pad, no via yet
    router.via("GND", beside)
    assert route_critical.reaches_via_on_l1(router, first)  # over the first track, the second pad and the second track


def hole_and_reach():
    """The router, the module hole R-outer-1 (its centre and net) and the distance from that centre at which a default
    via's drill, grown by the soldermask web, meets the hole pad's opening."""
    import pcbnew
    board = stage_boards.critical_board()
    router = route_critical.Router(board, "test")
    pad = router.pad(design_sources.MODULE_HOLES_REFERENCE, "R-outer-1")
    reach = pad.GetSize(pcbnew.F_Cu).x / 2e6 + router.design("default via drill") / 2 + router.design("soldermask web")
    return router, router.at(pad), str(pad.GetNetname()), reach


def toward_the_board(centre, distance):
    """A point distance from centre, up and to the left (diagonally between the neighbouring holes)."""
    return (centre[0] - distance / 2 ** 0.5, centre[1] + distance / 2 ** 0.5)


def test_via_fits_keeps_its_drill_and_the_soldermask_web_off_a_pad_of_its_own_net():
    """fabrication-notes.md: vias are covered by soldermask on both sides. A via whose drill, grown by the soldermask
    web, reaches a pad's opening cannot be covered, the pad's own net included (Task 10, check_tented_vias)."""
    router, centre, net, reach = hole_and_reach()
    ignore = (design_sources.MODULE_HOLES_REFERENCE,)
    assert router.via_fits(toward_the_board(centre, reach + 0.01), net, ignore_courtyards=ignore)
    assert not router.via_fits(toward_the_board(centre, reach - 0.01), net, ignore_courtyards=ignore)


def test_board_router_keeps_a_via_of_the_pads_own_net_off_its_opening():
    """The maze plans vias where via_fits will pass them: off every pad's opening by drill and web, its own net's too."""
    router, centre, net, reach = hole_and_reach()
    maze = maze_router.BoardRouter(router, (centre[0] - 3.0, centre[0], centre[1], centre[1] + 3.0), 0.2, step=0.025,
                                   margin=0.02, ignore_courtyards=(design_sources.MODULE_HOLES_REFERENCE,))
    _, vias = maze.free(net)
    assert vias[maze.grid.cell(toward_the_board(centre, reach + 0.05))]
    assert not vias[maze.grid.cell(toward_the_board(centre, reach - 0.05))]


def test_shared_ground_joins_a_capacitor_ground_pad_to_the_nearest_served_neighbour_in_reach():
    """C2 (VBAT) has no GND via spot once vias keep off the pads' openings: its GND pad joins C1's, which has its via;
    C3's, farther than SHARED_GROUND_REACH, is not taken (Task 10)."""
    board = stage_boards.critical_board()
    router = route_critical.Router(board, "test")
    near, far = router.at(router.pad("C1", "2")), router.at(router.pad("C3", "2"))
    assert route_critical.shared_ground(router, router.pad("C2", "2"), [far]) is None
    assert route_critical.shared_ground(router, router.pad("C2", "2"), [far, near]) == near


def test_freerouting_runs_on_one_thread_so_a_design_routes_the_same_every_time():
    # one design routes the same every time (two runs wrote the same session byte for byte); the runs used one thread,
    # and the flag pins it
    command = route_critical.freerouting_command(pathlib.Path("in.dsn"), pathlib.Path("out.ses"), 5, False,
                                                 ("router.neck_width_um=150",))
    assert "--router.autorouter.max_threads=1" in command
    assert command[-1] == "--router.neck_width_um=150"
    assert command[command.index("-mp") + 1] == "5"


SESSION_WITH_FIXED_WIRING = """(session board
  (routes
    (resolution um 10)
    (network_out
      (net PA0
        (wire
          (path B.Cu 2000
            1362000 -1196000
            1437700 -1196000
          )
        )
        (wire
          (path F.Cu 2000
            1437900 -1203900
            1437900 -1208225
          )
          (type protect)
        )
        (via "Via[0-3]_600:300_um" 1286000 -1151500
          (type protect)
        )
        (via "Via[0-3]_600:300_um" 1362000 -1196000
        )
      )
    )
  )
)"""


def test_session_items_leaves_out_the_fixed_wiring_a_session_repeats():
    """A Freerouting session repeats the design's fixed wires and vias, marked (type protect). They are on the board
    already: a repeated via is a second hole on the first (DRC holes_co_located), so only what Freerouting added comes
    back (Task 10)."""
    import s_expression
    wires, vias = route_critical.session_items(s_expression.parse(SESSION_WITH_FIXED_WIRING))
    assert [(net, layer) for net, layer, _, _ in wires] == [("PA0", "B.Cu")]
    assert len(vias) == 1
    net, (x, y) = vias[0]
    assert net == "PA0" and (round(x, 2), round(y, 2)) == (-13.8, -19.6)


# ---------------------------------------------------------------- vias the escape stage's lanes need in one place

def board_without_decoupling_vias():
    """The committed board with the decoupling stage's tracks and vias taken away, so its spots are free again."""
    board = stage_boards.critical_board()
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + "route_decoupling_and_ground_vias")
    return route_critical.Router(board, "test")


def test_a_pinned_capacitor_via_takes_its_table_point_not_the_nearest_free_spot(monkeypatch):
    """CAPACITOR_VIA_POINTS (Task 10 rulings): a capacitor pad the table names gets its via at the table's point, where
    the escape lanes leave room, even when a free spot lies nearer the pad."""
    router = board_without_decoupling_vias()
    pad = router.pad("C20", "2")
    nearest = router.free_via(router.at(pad), "GND", stub_from=router.at(pad))
    farther = router.free_via(router.at(pad), "GND", start=1.6, stub_from=router.at(pad))
    assert nearest is not None and farther is not None and route_critical.distance(nearest, farther) > 0.5
    monkeypatch.setattr(route_critical, "CAPACITOR_VIA_POINTS", {("C20", "GND"): farther})
    assert route_critical.capacitor_pad_via(router, "C20", "GND", pad) == farther
    monkeypatch.setattr(route_critical, "CAPACITOR_VIA_POINTS", {})
    assert route_critical.capacitor_pad_via(router, "C20", "GND", pad) == nearest


def test_a_pinned_capacitor_via_that_does_not_fit_is_none(monkeypatch):
    """A table point that does not fit gives no via (the stage reports it missing); it never falls back to a search."""
    router = board_without_decoupling_vias()
    pad = router.pad("C20", "2")
    monkeypatch.setattr(route_critical, "CAPACITOR_VIA_POINTS", {("C20", "GND"): router.at(pad)})
    assert route_critical.capacitor_pad_via(router, "C20", "GND", pad) is None


def test_inward_via_at_a_given_point_lays_it_there_or_nothing():
    """VSS_VIA_POINTS (Task 10 ruling): pin 141's GND via stands where the escape stage needs it; a point that does not
    fit lays nothing."""
    router = board_without_decoupling_vias()
    microcontroller = design_sources.microcontroller_designator()
    centre = route_critical.document_point(router.footprints[microcontroller].GetPosition())
    pin = router.pad(microcontroller, "141")
    assert route_critical.inward_via(router, centre, microcontroller, pin, at=router.at(pin)) is None
    assert route_critical.inward_via(router, centre, microcontroller, pin, at=(-4.80, -0.63)) == (-4.80, -0.63)


def test_a_core_stub_runs_at_least_its_default_distance_off_the_ground_pin_unless_its_pin_is_named():
    """CORE_STUB_SIDEWAYS_AT (Task 10 ruling): pin 140's stub runs straight down its own column, 0.5 mm off pin 141's
    line, leaving the strip west of it to the escape vias; other pins keep CORE_STUB_SIDEWAYS or their own offset."""
    assert route_critical.core_stub_sideways("140", 0.5) == 0.5
    assert route_critical.core_stub_sideways("68", -0.5) == -route_critical.CORE_STUB_SIDEWAYS
    assert route_critical.core_stub_sideways("143", -1.0) == -1.0



def test_a_pinned_capacitor_via_may_stand_in_its_own_capacitors_courtyard_but_no_other(monkeypatch):
    """C19's pinned GND via clears its pads but reaches 0.235 mm into C19's courtyard (Task 10 ruling): a tented via
    beside its own pad. The table's point is taken there; a neighbour's courtyard still keeps a via out."""
    router = board_without_decoupling_vias()
    pad = router.pad("C20", "2")
    box = router.footprints["C20"].GetCourtyard(router.pcbnew.F_CrtYd).BBox()
    top = route_critical.document_point(box.GetOrigin())[1]
    beside = (router.at(pad)[0], top + 0.07)  # north of the GND pad: its copper in the courtyard, clear of the pad
    assert not router.via_fits(beside, "GND")
    assert router.via_fits(beside, "GND", ignore_courtyards=("C20",))
    assert not router.via_fits(beside, "GND", ignore_courtyards=("C21",))
    monkeypatch.setattr(route_critical, "CAPACITOR_VIA_POINTS", {("C20", "GND"): beside})
    assert route_critical.capacitor_pad_via(router, "C20", "GND", pad) == beside


# ---------------------------------------------------------------- guard ends tied in the critical stage

def committed_router():
    return route_critical.Router(stage_boards.critical_board(), "test")


def test_a_guard_end_with_room_for_a_via_ends_at_the_first_spot_where_one_fits_beside_it():
    """VREF+'s inner guard east of the link stub (Task 10 ruling): its west end, beside the stub, has no via room, so
    the guard starts at the first spot inward where a GND via fits just north of it (away from VREF+), the end inside
    the via's copper. The end is then tied, so DRC finds no dangling track there."""
    router = committed_router()
    before = len(router.items)
    points = route_critical.tie_guard_end(router, [(-15.34, -24.45), (-7.6, -24.45)], away=+1)
    assert points is not None and points[-1] == (-7.6, -24.45)
    start = points[0]
    assert start[1] == -24.45 and -15.34 < start[0] < -13.5
    vias = [item for item in router.items[before:] if item.GetClass() == "PCB_VIA"]
    assert len(vias) == 1
    via = route_critical.document_point(vias[0].GetPosition())
    assert via[1] > start[1] and route_critical.distance(via, start) <= max(route_critical.GUARD_END_OFFSETS) + 1e-6


def test_a_guard_end_just_past_a_ground_pad_ends_inside_the_pad_without_a_via():
    """The LSE guard's right side starts 0.31 mm below C2's GND pad, which it runs through (Task 10 ruling): it starts
    inside the pad instead, so the pad ties it."""
    router = committed_router()
    before = len(router.items)
    points = route_critical.tie_guard_end(router, [(-11.78, -5.51), (-11.78, -2.56)], away=-1)
    left, right, bottom, top = route_critical.pad_box(router.pad("C2", "2"))
    assert points is not None and left < points[0][0] < right and bottom < points[0][1] < top
    assert all(item.GetClass() != "PCB_VIA" for item in router.items[before:])


def untied_router(end):
    """committed_router() with the critical stage's GND vias within 0.4 mm of a guard end deleted (the stage ties its
    guard ends itself). Returns (the deleted vias' points, the router)."""
    router = committed_router()
    tied = []
    for item in list(router.board.GetTracks()):
        point = route_critical.document_point(item.GetPosition())
        if item.GetClass() == "PCB_VIA" and str(item.GetNetname()) == "GND" and route_critical.distance(point, end) < 0.4:
            tied.append(point)
            item.SetLocked(False)
            router.board.Delete(item)
    return tied, router


def test_a_guard_end_ties_beside_a_capacitor_whose_courtyard_its_caller_names():
    """VREF+'s inner guard, east tip, inside the corner below VREF+'s 1 uF capacitor, which the column passes (Task 10
    ruling): only that capacitor's courtyard keeps a via from the tip, so with it named the via stands within 0.3 mm of
    the tip; unnamed, the guard would lose more than a millimetre beside VREF+."""
    tip = [(-7.6, -24.45), (-15.34, -24.45)]
    tied, named_router = untied_router(tip[0])
    assert len(tied) == 1 and -7.9 <= tied[0][0] < -7.6  # the critical stage ties it this way
    named = route_critical.tie_guard_end(named_router, tip, away=-1, ignore_courtyards=("C31",))
    unnamed = route_critical.tie_guard_end(untied_router(tip[0])[1], tip, away=-1)
    assert named is not None and -7.9 <= named[0][0] < -7.6 and named[1:] == tip[1:]
    assert unnamed is None or unnamed[0][0] < -8.6


def test_an_untrimmed_guard_end_is_tied_only_by_a_via_over_the_end_itself():
    """trim=False (the remaining stage, which may not shorten critical copper): the end stays where it is, so only a via
    whose copper holds the end and its round cap ties it. The north guard's west tip has none (R1 stands over it),
    though trimming finds one 0.85 mm along."""
    router = committed_router()
    points = [(-15.34, -24.45), (-7.6, -24.45)]
    assert route_critical.tie_guard_end(router, points, away=+1, trim=False) is None
    assert route_critical.tie_guard_end(router, points, away=+1) is not None
    hole_end = [(-23.05, -14.42), (-20.16, -14.42)]
    before = len(router.items)
    assert route_critical.tie_guard_end(router, hole_end, away=-1, trim=False) == hole_end
    via = route_critical.document_point(router.items[before].GetPosition())
    assert route_critical.distance(via, hole_end[0]) <= router.design("default via diameter") / 2 \
        - route_critical.GUARD_WIDTH / 2 + 1e-6


def test_the_regulator_enable_stub_ends_on_l1_where_the_remaining_route_reaches_it_without_a_via():
    """U2's EN (pin 5) leaves between the GND pin and the input capacitor and stops at y 28.07, where L1 reaches it
    from the east above the GND via row (the GND track at y 26.23 walls it in below). Freerouting joined it on L1 there
    in pipe3, leaving a via the stub ended in with one layer used (DRC via_dangling) and the stub's tail past the join
    open [Task 10 ruling]."""
    import pcbnew
    router = committed_router()
    items = [item for item in router.board.GetTracks() if str(item.GetNetname()) == "REGULATOR_ENABLE"
             and item.GetParentGroup() and str(item.GetParentGroup().GetName()).startswith("stage:critical:")]
    assert items and not [item for item in items if item.GetClass() == "PCB_VIA"]
    ends = sorted(tuple(round(value, 2) for value in route_critical.document_point(point))
                  for item in items for point in (item.GetStart(), item.GetEnd()))
    assert (-10.6, 28.07) in ends and min(y for _, y in ends) == pytest.approx(28.07)
    assert all(item.GetLayer() == pcbnew.F_Cu for item in items)


SETTING_NETS = ("USB_CURRENT_LIMIT_SET", "USB_SWITCH_RAMP", "USB_OVERVOLTAGE_SENSE")
# the L4 corridor the top-right inner bus climbs (document mm): east of ILIM's hop, west of PB3's climb (copper edge
# 16.1), up to where the bus's top lane turns east (16.154) and its clearance
BUS_CORRIDOR = (13.46, 16.1, -1.0, 16.39)


def test_the_usb_switch_settings_leave_the_l4_corridor_to_the_top_right_bus():
    """Footprint doc §8: the inner-row traces of pins 114-123 run on L4 to R inner 20-27. Past NRST's and PB3's climb
    their only way is the L4 corridor beside U5, which held four lanes while dVdT and OVP hopped there on L4; Freerouting
    then took PD5, PD7 and PG9 round J1 with 3 to 5 vias each. dVdT and OVP hop on L3 (outside the 3V3 pour), so no
    setting-net via or L4 copper stands in the corridor; ILIM keeps its L4 hop west of it [Task 10 ruling]."""
    import pcbnew
    board = stage_boards.critical_board()
    left, right, bottom, top = BUS_CORRIDOR
    inside, inner_layer = [], set()
    for item in board.GetTracks():
        net = str(item.GetNetname())
        if net not in SETTING_NETS:
            continue
        if item.GetClass() == "PCB_VIA":
            x, y = route_critical.document_point(item.GetPosition())
            reach = item.GetWidth(pcbnew.F_Cu) / 2e6
            if x + reach > left and x - reach < right and y + reach > bottom and y - reach < top:
                inside.append((net, "via", round(x, 2), round(y, 2)))
        elif item.GetLayer() == pcbnew.B_Cu:
            reach = item.GetWidth() / 2e6
            for x, y in (route_critical.document_point(item.GetStart()), route_critical.document_point(item.GetEnd())):
                if x + reach > left and x - reach < right and y + reach > bottom and y - reach < top:
                    inside.append((net, "L4", round(x, 2), round(y, 2)))
        elif item.GetLayer() == pcbnew.In2_Cu:
            inner_layer.add(net)
    assert inside == []
    assert inner_layer == {"USB_SWITCH_RAMP", "USB_OVERVOLTAGE_SENSE"}



# ---------------------------------------------------------------- the bend rule: Router.cut_bends

bare_router = stage_boards.bare_router


def laid(router):
    """[(one end, the other end, width)] of the router's tracks, in document mm rounded to a micrometre, each track's
    ends in sorted order (which end a track starts at says nothing about its copper)."""
    def spot(vector):
        return tuple(round(value, 3) for value in route_critical.document_point(vector))
    return [(*sorted((spot(item.GetStart()), spot(item.GetEnd()))), round(item.GetWidth() / 1e6, 3))
            for item in router.items if item.GetClass() == "PCB_TRACK"]


def bends(router):
    return track_bends.find_violations(*track_bends.read_board(router.board))


def test_cut_bends_cuts_a_right_angle_and_keeps_the_tracks_ends():
    router = bare_router("A")
    router.track("A", router.pcbnew.B_Cu, [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], 0.2)
    assert len(bends(router)) == 1
    assert router.cut_bends() == 1
    assert not bends(router)
    assert sorted(laid(router)) == [((0.0, 0.0), (3.5, 0.0), 0.2), ((3.5, 0.0), (4.0, 0.5), 0.2), ((4.0, 0.5), (4.0, 3.0), 0.2)]


def test_cut_bends_leaves_a_tee_and_a_corner_under_a_via_of_its_net():
    router = bare_router("A")
    layer = router.pcbnew.B_Cu
    router.track("A", layer, [(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)], 0.2)
    router.track("A", layer, [(2.0, 0.0), (2.0, 2.0)], 0.2)  # a tee
    router.track("A", layer, [(10.0, 0.0), (12.0, 0.0), (12.0, 2.0)], 0.2)
    router.via("A", (12.0, 0.0))  # over the corner
    before = sorted(laid(router))
    assert router.cut_bends() == 0 and sorted(laid(router)) == before


def test_cut_bends_cuts_a_corner_that_two_track_calls_make():
    router = bare_router("A")
    layer = router.pcbnew.B_Cu
    router.track("A", layer, [(0.0, 0.0), (4.0, 0.0)], 0.2)
    router.track("A", layer, [(4.0, 3.0), (4.0, 0.0)], 0.2)
    assert router.cut_bends() == 1 and not bends(router)


def test_cut_bends_gives_a_corner_inside_another_the_same_cut_whichever_was_laid_first():
    import math
    router = bare_router("A", "B")
    layer = router.pcbnew.B_Cu
    router.track("B", layer, [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0)], 0.2)  # the outer corner, laid first
    router.track("A", layer, [(0.0, 0.45), (3.55, 0.45), (3.55, 4.0)], 0.2)  # the inner one, 0.45 mm inside it
    assert router.cut_bends() == 2
    diagonals = [math.dist(start, end) for start, end, _ in laid(router) if start[0] != end[0] and start[1] != end[1]]
    assert diagonals == [pytest.approx(0.5 * math.sqrt(2), abs=0.002)] * 2


def rule_area(router, layer, corners):
    """Add a rule area (a keep-out) with these corners, document mm, to the router's board."""
    pcbnew = router.pcbnew
    zone = pcbnew.ZONE(router.board)
    zone.SetIsRuleArea(True)
    zone.SetLayer(layer)
    zone.Outline().NewOutline()
    for corner in corners:
        zone.Outline().Append(route_critical.kicad_point(*corner))
    router.board.Add(zone)
    return zone


def test_cut_bends_keeps_a_cut_out_of_a_rule_area_its_track_stays_out_of():
    """A crystal guard beside a corner: the track runs round the area, and the diagonal across its corner must not
    cross the area's own corner. The cut shrinks until it stays out."""
    import math
    router = bare_router("A")
    layer = router.pcbnew.B_Cu
    router.track("A", layer, [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], 0.2)
    rule_area(router, layer, [(3.3, 0.15), (3.85, 0.15), (3.85, 0.7), (3.3, 0.7)])  # inside the corner, 0.05 mm off the copper
    assert router.rule_areas_entered(layer, laid(router)) == set()
    assert router.cut_bends() == 1 and not bends(router)
    assert router.rule_areas_entered(layer, laid(router)) == set()
    (diagonal,) = [math.dist(start, end) for start, end, _ in laid(router) if start[0] != end[0] and start[1] != end[1]]
    assert diagonal < 0.3  # the full cut's diagonal is 0.71 mm long


def test_cut_bends_cuts_a_corner_inside_a_rule_area_its_track_is_already_in():
    router = bare_router("A")
    layer = router.pcbnew.B_Cu
    router.track("A", layer, [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], 0.2)
    rule_area(router, layer, [(2.0, -1.0), (5.0, -1.0), (5.0, 2.0), (2.0, 2.0)])  # the corner lies in it
    assert router.cut_bends() == 1
    assert sorted(laid(router)) == [((0.0, 0.0), (3.5, 0.0), 0.2), ((3.5, 0.0), (4.0, 0.5), 0.2), ((4.0, 0.5), (4.0, 3.0), 0.2)]


def test_cut_bends_takes_out_a_jog_that_breaks_the_rule():
    """The autorouter's way into a pin (track_bends.straighten_jogs): four tracks of two widths become two."""
    router = bare_router("A")
    layer = router.pcbnew.B_Cu  # a bare board has no pin-header lanes for the fit test to look up on L1
    router.track("A", layer, [(0.0, 0.0), (1.0, -1.0)], 0.3)
    router.track("A", layer, [(1.0, -1.0), (1.0, -1.15), (1.012, -1.162)], 0.23)
    router.track("A", layer, [(1.012, -1.162), (3.0, -1.162)], 0.3)
    assert [violation.kind for violation in bends(router)] == ["corner cut"]
    assert router.cut_bends() == 1
    assert not bends(router)
    assert sorted(laid(router)) == [((0.0, 0.0), (1.162, -1.162), 0.3), ((1.162, -1.162), (3.0, -1.162), 0.3)]


def test_cut_bends_of_several_routers_gives_a_corner_inside_another_routers_corner_the_same_cut():
    import math
    first = bare_router("A", "B")
    second = route_critical.Router(first.board, "second")
    layer = first.pcbnew.B_Cu
    first.track("B", layer, [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0)], 0.2)  # the outer corner, in the router cut first
    second.track("A", layer, [(0.0, 0.45), (3.55, 0.45), (3.55, 4.0)], 0.2)
    assert route_critical.cut_bends([first, second]) == 2
    diagonals = [math.dist(start, end) for router in (first, second) for start, end, _ in laid(router)
                 if start[0] != end[0] and start[1] != end[1]]
    assert diagonals == [pytest.approx(0.5 * math.sqrt(2), abs=0.002)] * 2


def test_cut_bends_leaves_a_corner_it_shares_with_another_routers_track():
    first = bare_router("A")
    second = route_critical.Router(first.board, "second")
    layer = first.pcbnew.B_Cu
    first.track("A", layer, [(0.0, 0.0), (4.0, 0.0)], 0.2)
    second.track("A", layer, [(4.0, 0.0), (4.0, 3.0)], 0.2)
    assert route_critical.cut_bends([first, second]) == 0 and len(bends(first)) == 1


def test_cut_bends_takes_the_narrower_width_for_the_diagonal_between_two_widths():
    router = bare_router("A")
    layer = router.pcbnew.B_Cu
    router.track("A", layer, [(0.0, 0.0), (4.0, 0.0)], 0.4)
    router.track("A", layer, [(4.0, 0.0), (4.0, 3.0)], 0.2)
    assert router.cut_bends() == 1 and not bends(router)
    widths = {(start, end): width for start, end, width in laid(router)}
    diagonal = next(width for (start, end), width in widths.items() if start[0] != end[0] and start[1] != end[1])
    assert diagonal == 0.2 and sorted(widths.values()) == [0.2, 0.2, 0.4]


def test_cut_bends_stops_at_a_corner_whose_leg_is_too_short_to_cut():
    router = bare_router("A")
    router.track("A", router.pcbnew.B_Cu, [(0.0, 0.0), (4.0, 0.0), (4.0, 0.1)], 0.2)
    with pytest.raises(SystemExit, match=r"\(4\.000, 0\.000\)"):
        router.cut_bends()


# ---------------------------------------------------------------- the bend rule: a branch squared

def branch_on_a_fixed_track(trunk, branch, width=0.2, trunk_width=0.2):
    """(own, fixed): a router whose track `branch` ends on the track `trunk` of another router, both of net A on
    B.Cu."""
    own = bare_router("A")
    fixed = route_critical.Router(own.board, "fixed")
    fixed.track("A", own.pcbnew.B_Cu, trunk, trunk_width)
    own.track("A", own.pcbnew.B_Cu, branch, width)
    return own, fixed


def test_square_junctions_squares_a_branch_that_ends_on_the_middle_of_another_routers_track():
    own, fixed = branch_on_a_fixed_track([(0.0, 0.0), (10.0, 0.0)], [(5.0, 0.0), (8.0, 3.0)])
    assert [violation.kind for violation in bends(own)] == ["junction"]
    assert own.square_junctions() == 1
    assert not bends(own)
    assert sorted(laid(own)) == [((5.6, 0.0), (5.6, 0.6), 0.2), ((5.6, 0.6), (8.0, 3.0), 0.2)]
    assert laid(fixed) == [((0.0, 0.0), (10.0, 0.0), 0.2)]


def test_square_junctions_squares_a_branch_on_a_point_where_two_tracks_of_the_other_router_end():
    own, fixed = branch_on_a_fixed_track([(0.0, 0.0), (5.0, 0.0), (10.0, 0.0)], [(8.0, 3.0), (5.0, 0.0)])
    assert own.square_junctions() == 1
    assert not bends(own)
    assert sorted(laid(own)) == [((5.6, 0.0), (5.6, 0.6), 0.2), ((5.6, 0.6), (8.0, 3.0), 0.2)]


def test_square_junctions_squares_a_branch_that_ends_just_off_the_other_tracks_centre_line():
    """An autorouter's wire that comes in at 45 degrees and takes a last step of 0.02 mm on to the track: the step
    goes, and the leg stands on the centre-line where the wire's own line crosses it."""
    own, fixed = branch_on_a_fixed_track([(0.0, 0.0), (10.0, 0.0)], [(8.0, 3.02), (5.0, 0.02), (5.0, 0.0)])
    assert own.square_junctions() == 1
    assert not bends(own)
    assert sorted(laid(own)) == [((5.58, 0.0), (5.58, 0.6), 0.2), ((5.58, 0.6), (8.0, 3.02), 0.2)]


def test_square_junctions_leaves_a_tee_and_a_junction_whose_branch_is_another_routers():
    own, fixed = branch_on_a_fixed_track([(0.0, 0.0), (10.0, 0.0)], [(5.0, 0.0), (5.0, 3.0)])  # a tee
    assert own.square_junctions() == 0
    assert fixed.square_junctions() == 0
    # the other router's track is the branch, on the middle of this router's track
    own, fixed = branch_on_a_fixed_track([(5.0, 0.0), (8.0, 3.0)], [(0.0, 0.0), (10.0, 0.0)])
    before = sorted(laid(own))
    assert own.square_junctions() == 0 and sorted(laid(own)) == before
    assert len(bends(own)) == 1  # still there for the stage's check to name


def test_square_junctions_gives_the_leg_only_the_room_the_other_track_has_before_its_end():
    """The fixed track ends 0.7 mm past the junction: the new junction keeps the track's width from that end."""
    own, fixed = branch_on_a_fixed_track([(0.0, 0.0), (5.7, 0.0)], [(5.0, 0.0), (8.0, 3.0)])
    assert own.square_junctions() == 1
    assert not bends(own)
    assert sorted(laid(own)) == [((5.48, 0.0), (5.48, 0.48), 0.2), ((5.48, 0.48), (8.0, 3.0), 0.2)]


def test_square_junctions_keeps_the_new_leg_out_of_a_rule_area_the_branch_stays_out_of():
    own, fixed = branch_on_a_fixed_track([(0.0, 0.0), (10.0, 0.0)], [(5.0, 0.0), (8.0, 3.0)])
    rule_area(own, own.pcbnew.B_Cu, [(5.62, 0.2), (5.8, 0.2), (5.8, 0.4), (5.62, 0.4)])  # where the full leg would stand
    assert own.square_junctions() == 1
    assert not bends(own)
    assert sorted(laid(own)) == [((5.48, 0.0), (5.48, 0.48), 0.2), ((5.48, 0.48), (8.0, 3.0), 0.2)]


def test_square_junctions_stops_at_a_branch_with_no_room_for_a_square_leg():
    own, fixed = branch_on_a_fixed_track([(0.0, 0.0), (10.0, 0.0)], [(5.0, 0.0), (5.3, 0.3)])
    with pytest.raises(SystemExit, match=r"junction at \(5\.000, 0\.000\)"):
        own.square_junctions()


# ---------------------------------------------------------------- the bend rule: a track asked about before it is laid

def test_keeps_bend_rule_judges_a_new_track_where_it_meets_the_nets_copper_and_at_its_own_corners():
    router = bare_router("A")
    layer = router.pcbnew.B_Cu
    router.track("A", layer, [(0.0, 0.0), (10.0, 0.0)], 0.2)
    assert router.keeps_bend_rule("A", layer, [(10.0, 0.0), (12.0, 0.0)], 0.2)  # straight on from the track's end
    assert router.keeps_bend_rule("A", layer, [(10.0, 0.0), (12.0, 2.0)], 0.2)  # 45 degrees off it
    assert not router.keeps_bend_rule("A", layer, [(10.0, 0.0), (10.0, 2.0)], 0.2)  # a right angle at the end
    assert router.keeps_bend_rule("A", layer, [(5.0, 0.0), (5.0, 2.0)], 0.2)  # a tee on the middle
    assert not router.keeps_bend_rule("A", layer, [(5.0, 0.0), (7.0, 2.0)], 0.2)  # a 45 degree branch off the middle
    assert not router.keeps_bend_rule("A", layer, [(20.0, 0.0), (22.0, 0.0), (22.0, 2.0)], 0.2)  # its own corner
    assert laid(router) == [((0.0, 0.0), (10.0, 0.0), 0.2)]  # asking lays nothing


def test_keeps_bend_rule_does_not_judge_an_end_under_a_via_that_is_to_be_laid_with_the_track():
    router = bare_router("A")
    layer = router.pcbnew.B_Cu
    router.track("A", layer, [(0.0, 0.0), (10.0, 0.0)], 0.2)
    assert not router.keeps_bend_rule("A", layer, [(10.0, 0.0), (10.0, 2.0)], 0.2, via_at=(10.0, 2.0))
    assert router.keeps_bend_rule("A", layer, [(10.0, 0.0), (10.0, 2.0)], 0.2, via_at=(10.0, 0.0))


# ---------------------------------------------------------------- the bend rule: a star's spokes

STAR_CENTRE = (2.54, -10.16)
STAR_ENDS = [(10.703, -3.41), (-0.11, -1.998), (-1.96, -9.41), (9.79, -18.323)]  # the core supply's four spokes


def knee_headings(centre, knees):
    import math
    return sorted(math.degrees(math.atan2(knee[1] - centre[1], knee[0] - centre[0])) % 360.0 for knee in knees)


def test_star_knees_bring_four_spokes_into_the_centre_a_quarter_turn_apart():
    import math
    knees = route_critical.star_knees(STAR_CENTRE, STAR_ENDS, 0.8)
    headings = knee_headings(STAR_CENTRE, knees)
    assert [(second - first) % 360.0 for first, second in zip(headings, headings[1:] + headings[:1])] == [
        pytest.approx(90.0)] * 4
    assert [math.dist(knee, STAR_CENTRE) for knee in knees] == [pytest.approx(0.8)] * 4
    spokes = [segment for end, knee in zip(STAR_ENDS, knees)
              for segment in track_bends.cut_corners([end, knee, STAR_CENTRE], 0.3)[1]]
    assert spokes == []  # no knee turns more than the bend rule allows: none was cut


def test_star_knees_keep_each_knee_with_its_own_spoke():
    import math
    knees = route_critical.star_knees(STAR_CENTRE, STAR_ENDS, 0.8)
    for end, knee in zip(STAR_ENDS, knees):
        towards_end = math.degrees(math.atan2(end[1] - STAR_CENTRE[1], end[0] - STAR_CENTRE[0]))
        towards_knee = math.degrees(math.atan2(knee[1] - STAR_CENTRE[1], knee[0] - STAR_CENTRE[0]))
        assert abs((towards_end - towards_knee + 180.0) % 360.0 - 180.0) < 45.0


def test_star_knees_leave_a_quarter_free_where_three_spokes_meet():
    knees = route_critical.star_knees((0.0, 0.0), [(5.0, -0.4), (0.3, 5.0), (-5.0, 0.2)], 0.8)
    headings = knee_headings((0.0, 0.0), knees)
    gaps = sorted((second - first) % 360.0 for first, second in zip(headings, headings[1:] + headings[:1]))
    assert gaps == [pytest.approx(90.0), pytest.approx(90.0), pytest.approx(180.0)]


def test_star_knees_refuse_spokes_that_cannot_be_spread_within_the_bend_rule():
    with pytest.raises(ValueError, match="spoke"):
        route_critical.star_knees((0.0, 0.0), [(5.0, 0.0), (5.0, 0.5), (-5.0, 0.0)], 0.8)


def test_the_stage_cuts_the_bends_of_what_its_functions_lay(tmp_path, monkeypatch):
    import shutil
    import pcbnew
    board_path = tmp_path / "board.kicad_pcb"
    shutil.copy(route_critical.BOARD_PATH, board_path)

    def route_corner(router):  # beyond the board's edge, clear of all copper
        router.track("GND", router.pcbnew.B_Cu, [(40.0, 0.0), (44.0, 0.0), (44.0, 3.0)], 0.2)

    monkeypatch.setattr(route_critical, "FUNCTIONS", {"route_corner": route_corner})
    assert route_critical.main(["--board", str(board_path)]) == 0
    board = pcbnew.LoadBoard(str(board_path))
    group = next(group for group in board.Groups() if str(group.GetName()) == route_critical.GROUP_PREFIX + "route_corner")
    assert len(list(group.GetItems())) == 3  # two legs and the diagonal between them


# ---------------------------------------------------------------- the backup diode's 3V3 feed

BACKUP_FEED = "route_backup_diode_supply"


def backup_feed_router():
    """A router for the backup diode's feed on the committed board as the critical stage leaves it, without the feed."""
    board = stage_boards.critical_board()
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + BACKUP_FEED)
    return route_critical.Router(board, BACKUP_FEED)


def backup_feed_pads(router):
    """The backup diode's pads by pin name: A (3V3), NC (unused) and K (towards VBAT)."""
    diode = route_critical.designator("Backup diode")
    return {row["Pin name"]: router.pad(diode, row["Pin number"]) for row in design_sources.read_connections()
            if row["Designator"] == diode}


def backup_feed_via_spot(router):
    """Midway between the diode's 3V3 pad and its unused pad, BACKUP_FEED_VIA_DROP beyond their row, away from the
    body."""
    pads = backup_feed_pads(router)
    (anode_x, anode_y), (spare_x, _), (_, cathode_y) = (router.at(pads[name]) for name in ("A", "NC", "K"))
    away = -1.0 if cathode_y > anode_y else 1.0
    return ((anode_x + spare_x) / 2, anode_y + away * route_critical.BACKUP_FEED_VIA_DROP)


def test_the_pour_box_is_the_outline_of_the_pour_on_the_board():
    router = committed_router()
    pour = next(zone for zone in router.board.Zones() if str(zone.GetZoneName()) == route_critical.POUR_NAME)
    box = pour.Outline().BBox()
    left, top = route_critical.document_point(box.GetOrigin())
    right, bottom = route_critical.document_point(box.GetEnd())
    assert route_critical.pour_box(router) == pytest.approx((left, right, bottom, top), abs=1e-3)


def test_the_backup_diodes_feed_takes_one_via_between_its_lower_pads_and_runs_on_l3_into_the_pour():
    """The autorouter fed the diode from the SMPS input capacitor: 15 mm, two vias, 2.9 mm of it between the SMPS
    inductor's pads (the board of commit d87ed32). The feed laid here has one via and no copper on L4."""
    router = backup_feed_router()
    pcbnew = router.pcbnew
    anode = backup_feed_pads(router)["A"]
    spot = backup_feed_via_spot(router)
    route_critical.route_backup_diode_supply(router)
    assert {str(item.GetNetname()) for item in router.items} == {"3V3"}
    vias = [item for item in router.items if item.GetClass() == "PCB_VIA"]
    tracks = [item for item in router.items if item.GetClass() == "PCB_TRACK"]
    assert len(vias) == 1 and len(vias) + len(tracks) == len(router.items)
    assert route_critical.document_point(vias[0].GetPosition()) == pytest.approx(spot, abs=1e-6)
    assert {item.GetLayer() for item in tracks} == {pcbnew.F_Cu, pcbnew.In2_Cu}
    for layer in (pcbnew.F_Cu, pcbnew.In2_Cu):  # each layer's copper starts on the via
        ends = [end for item in tracks if item.GetLayer() == layer for end in (item.GetStart(), item.GetEnd())]
        assert any(end == vias[0].GetPosition() for end in ends), layer
    top_ends = [end for item in tracks if item.GetLayer() == pcbnew.F_Cu for end in (item.GetStart(), item.GetEnd())]
    assert any(anode.HitTest(end, 0) for end in top_ends)
    (inner,) = [item for item in tracks if item.GetLayer() == pcbnew.In2_Cu]
    far = max((inner.GetStart(), inner.GetEnd()), key=lambda end: end.x)
    left, right, bottom, top = route_critical.pour_box(router)
    far_x, far_y = route_critical.document_point(far)
    assert far_y == pytest.approx(spot[1], abs=1e-6)  # level: one straight piece from the via
    assert left + inner.GetWidth() / 2e6 <= far_x < right and bottom < far_y < top  # its round end inside the pour


def test_the_backup_diodes_feed_stops_where_another_nets_via_stands_on_its_spot():
    router = backup_feed_router()
    route_critical.Router(router.board, "test").via("GND", backup_feed_via_spot(router))
    with pytest.raises(SystemExit, match="blocked"):
        route_critical.route_backup_diode_supply(router)
    assert not router.items


def test_the_backup_diodes_feed_stops_where_another_nets_l3_track_crosses_its_way():
    router = backup_feed_router()
    spot = backup_feed_via_spot(router)
    across = spot[0] + 2.0  # between the via and the pour
    route_critical.Router(router.board, "test").track("NRST", router.pcbnew.In2_Cu,
                                                      [(across, spot[1] - 1.0), (across, spot[1] + 1.0)], 0.2)
    with pytest.raises(SystemExit, match="blocked"):
        route_critical.route_backup_diode_supply(router)
    assert not router.items


def test_the_backup_diodes_feed_stops_when_the_diode_no_longer_stands_beside_the_pour():
    router = backup_feed_router()
    diode = router.footprints[route_critical.designator("Backup diode")]
    diode.SetPosition(route_critical.kicad_point(-15.587, 12.0))  # above the pour's top edge
    with pytest.raises(SystemExit, match="beside the pour"):
        route_critical.route_backup_diode_supply(router)
    assert not router.items


def test_the_backup_diodes_feed_is_laid_before_the_protection_signals_thread_between_the_others():
    order = list(route_critical.FUNCTIONS)
    assert order.index(BACKUP_FEED) < order.index("route_protection_signals")
    assert order.index(BACKUP_FEED) > order.index("route_3v3_pour_neck_and_hole_bus")  # it ends in the pour
