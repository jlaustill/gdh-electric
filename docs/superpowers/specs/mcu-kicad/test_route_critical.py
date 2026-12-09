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
