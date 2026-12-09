"""Tests for the via spacing route_critical.Router.via_fits and maze_router.BoardRouter judge (KiCad plan Task 10): the
board's hole-to-hole rule is a gap between drills. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest docs/superpowers/specs/mcu-kicad/test_route_critical.py (needs KiCad 9's pcbnew)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import maze_router  # noqa: E402
import route_critical  # noqa: E402

SPOT = (8.0, -14.0)  # under the microcontroller's body, clear of copper on the committed board


def router_with_via():
    import pcbnew
    board = pcbnew.LoadBoard(str(route_critical.BOARD_PATH))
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
    import pcbnew
    board = pcbnew.LoadBoard(str(route_critical.BOARD_PATH))
    route_critical.delete_group(board, route_critical.GROUP_PREFIX + "route_usb_pair")
    router = route_critical.Router(board, "test")
    assert not router.via_fits(CHANNEL_SPOT, "GND")
    monkeypatch.setattr(route_critical, "VIA_FREE_LANES", {})
    assert router.via_fits(CHANNEL_SPOT, "GND")  # the lane, nothing else, keeps the via out


def hole_and_reach():
    """The router, the module hole R-outer-1 (its centre and net) and the distance from that centre at which a default
    via's drill, grown by the soldermask web, meets the hole pad's opening."""
    import pcbnew
    board = pcbnew.LoadBoard(str(route_critical.BOARD_PATH))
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
    import pcbnew
    board = pcbnew.LoadBoard(str(route_critical.BOARD_PATH))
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
