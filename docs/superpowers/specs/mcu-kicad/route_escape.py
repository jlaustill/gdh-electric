#!/usr/bin/python3
"""Lay the mcu-stm32h725 v0.0.1 escape routing from kicad/escape-routes.csv (KiCad plan Task 10).

The stage between route_critical.py and route_remaining.py. Freerouting alone does not route the pins the M1 hole
assignment moved, nor the left row's pins out of their crowded corner [Task 10 rulings]: they were laid by hand and by
maze searches in scratch steps, and the whole board routed with them (the census). This stage lays that copper again as
data, row by row: the left row's fanout to the M1 holes, VBAT's L1 run to L outer 18, the bottom-left and top-left
escapes and PD6 (each row's Source names its step). Since the in-line rails were widened [owner, 2026-12-10: "widen"]
it also lays the right row's fan-out from pin 73 to pin 99 and the bottom row's right half (pins 61 to 72), as the
remaining stage had laid them on the board of commit c7d5ff8 [owner, 2026-12-10: accepted at checkpoint 4]: with
less room under the package, Freerouting no longer brought every one of those pins out within the via budget, and the
old routes still fit, a few moved by a fraction of a millimetre (their rows' Sources say which). Since 2026-12-12 it
lays the regulator's enable net too, as the remaining stage had laid it on the board of commit 786f68e: on a later
run Freerouting ran that net 0.35 mm from the regulator's switch node (check_board.py check_enable_spacing)
[layout agent, 2026-12-12]. Freerouting is left the reset net and the other nets of the power section. Deletes
group stage:escape, then lays every row in it, each item and the group locked, so route_remaining.py exports it
as fixed wiring and keeps it (it deletes only stage:remaining).

Each piece is checked against the board as it is laid: a track segment clears every other net's pads and copper and
the left row's signal lanes (route_critical's Router.stub_fits); a via does too, on every layer, and keeps the
hole-to-hole, soldermask-web, rule-area and hole-bus rules (Router.via_fits; courtyards aside: the pieces run beside and
under parts by design). Each track piece's ends must meet its net at a shared end point or inside a pad or via
(loose_ends): Freerouting does not join copper that only overlaps, and routes such a net again. A piece that does not
fit, or a loose end, stops the stage before anything is saved, naming it: the table's coordinates hold only for the
placement and the critical copper they were laid on.

The table holds each lane's corner points. A corner sharper than the bend rule allows (track_bends.py: 45 degrees) is
cut as the stage is laid, by a diagonal that clears the other nets' copper (route_critical's Router.cut_bends); a
corner with no room for a cut stops the stage like a piece that does not fit.
Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B route_escape.py [--board PATH]

Needs KiCad 9.0.9's pcbnew module (/usr/bin/python3).
"""
import argparse
import collections
import csv
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import route_critical  # noqa: E402

ESCAPE_GROUP = "stage:escape"
ESCAPE_ROUTES_PATH = design_sources.KICAD_DIRECTORY / "escape-routes.csv"
ESCAPE_COLUMNS = ["Net", "Layer", "Width", "Points", "Source"]
VIA = "via"
LAYERS = ("F.Cu", "B.Cu")

# one row of escape-routes.csv: a track (layer F.Cu or B.Cu, width in mm, two or more points) or a via (layer "via",
# width its diameter, one point); points in document millimetres
EscapePiece = collections.namedtuple("EscapePiece", "net layer width points source")


def read_escape_routes(path=None):
    """The rows of kicad/escape-routes.csv as EscapePieces, in file order. Points are "x y" pairs joined by ";".
    Raises ValueError on a bad header, an unknown layer, a width that is not a positive number, a track with fewer than
    two points, a via with other than one, a coordinate that is not a number, an empty Source or more fields than the
    header's (a Source with a comma must be quoted)."""
    path = ESCAPE_ROUTES_PATH if path is None else pathlib.Path(path)
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ESCAPE_COLUMNS:
            raise ValueError(f"{path.name} header is {reader.fieldnames}, expected {ESCAPE_COLUMNS}")
        rows = list(reader)
    pieces = []
    for line, row in enumerate(rows, start=2):
        where = f"{path.name} line {line}"
        design_sources.refuse_extra_fields(row, ESCAPE_COLUMNS, where)
        if row["Layer"] not in LAYERS + (VIA,):
            raise ValueError(f"{where}: layer {row['Layer']!r} is not one of {LAYERS + (VIA,)}")
        try:
            width = float(row["Width"])
            points = [tuple(float(value) for value in pair.split()) for pair in row["Points"].split(";")]
        except ValueError as error:
            raise ValueError(f"{where}: {error}") from None
        if width <= 0:
            raise ValueError(f"{where}: width {width} is not positive")
        if any(len(point) != 2 for point in points):
            raise ValueError(f"{where}: a point is not an x y pair")
        if (row["Layer"] == VIA) != (len(points) == 1) or not points:
            raise ValueError(f"{where}: a via takes one point, a track two or more ({len(points)} given)")
        if not row["Source"].strip():
            raise ValueError(f"{where}: no Source")
        pieces.append(EscapePiece(row["Net"], row["Layer"], width, points, row["Source"]))
    return pieces


END_TOLERANCE = 1e-4  # mm: two ends this close are one point (the table keeps 6 decimals, the board whole nanometres)


def loose_ends(board, pieces):
    """The track pieces' ends (net, layer, point) that meet nothing Freerouting counts as a join: not another track
    end of the net on that layer (a piece's or the board's), not inside one of the net's vias, not inside one of its pads
    on that layer. Freerouting joins wires only so; copper that merely overlaps looks joined to KiCad, and Freerouting
    routes the net again (pipe1: PA0 around the whole board) [Task 10 ruling]."""
    import pcbnew
    layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
    ends, vias = collections.defaultdict(list), collections.defaultdict(list)
    for piece in pieces:
        if piece.layer == VIA:
            vias[piece.net].append((piece.points[0], piece.width / 2))
        else:
            ends[(piece.net, piece.layer)] += [piece.points[0], piece.points[-1]]
    for item in board.GetTracks():
        net = str(item.GetNetname())
        if item.GetClass() == "PCB_VIA":
            vias[net].append((route_critical.document_point(item.GetPosition()), item.GetWidth(pcbnew.F_Cu) / 2e6))
        else:
            ends[(net, board.GetLayerName(item.GetLayer()))] += [route_critical.document_point(item.GetStart()),
                                                                 route_critical.document_point(item.GetEnd())]
    pads = collections.defaultdict(list)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            pads[str(pad.GetNetname())].append(pad)
    loose = []
    for piece in pieces:
        if piece.layer == VIA:
            continue
        for end in (piece.points[0], piece.points[-1]):
            if sum(math.dist(end, other) < END_TOLERANCE for other in ends[(piece.net, piece.layer)]) >= 2:
                continue  # the end itself and another
            if any(math.dist(end, centre) <= radius for centre, radius in vias[piece.net]):
                continue
            point = route_critical.kicad_point(*end)
            if any(pad.IsOnLayer(layers[piece.layer]) and pad.GetEffectiveShape(layers[piece.layer]).Collide(
                    pcbnew.VECTOR2I(point.x, point.y)) for pad in pads[piece.net]):
                continue
            loose.append((piece.net, piece.layer, end))
    return loose


def lay_escape(board, pieces):
    """Deletes group stage:escape, then lays each piece in it, checked as it is laid, and cuts the corners sharper than
    the bend rule (see the module docstring); every item and the group locked. Returns the number of items laid.
    Raises SystemExit, with the board's escape copper taken away again, when any piece does not fit, has a loose end
    (loose_ends) or has a corner that cannot be cut."""
    import pcbnew
    route_critical.delete_group(board, ESCAPE_GROUP)
    loose = loose_ends(board, pieces)
    if loose:
        raise SystemExit(f"route_escape: {len(loose)} loose ends: each piece must meet its net's copper at a shared end "
                         f"or end inside a pad or via (Freerouting does not join by overlap): {loose[:8]}")
    router = route_critical.Router(board, "", group_name=ESCAPE_GROUP)
    every_courtyard = tuple(router.footprints)
    layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
    blocked = []
    for piece in pieces:
        if piece.layer == VIA:
            fits = router.via_fits(piece.points[0], piece.net, diameter=piece.width, ignore_courtyards=every_courtyard)
        else:
            fits = all(router.stub_fits(start, end, piece.net, piece.width, layer=layers[piece.layer])
                       for start, end in zip(piece.points, piece.points[1:]))
        if not fits:
            blocked.append(f"{piece.net} {piece.layer} from {piece.points[0]} ({piece.source})")
            continue
        if piece.layer == VIA:
            router.via(piece.net, piece.points[0], diameter=piece.width)
        else:
            router.track(piece.net, layers[piece.layer], piece.points, piece.width)
    if blocked:
        for item in router.items:
            board.Remove(item)
        raise SystemExit(f"route_escape: {len(blocked)} pieces do not fit: {blocked[:8]}")
    try:
        router.cut_bends()
    except SystemExit:
        for item in router.items:
            board.Remove(item)
        raise
    return router.finish()


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Lay the escape routing from kicad/escape-routes.csv.")
    parser.add_argument("--board", type=pathlib.Path, default=route_critical.BOARD_PATH)
    options = parser.parse_args(arguments)
    design_sources.seed_uuids("route_escape")  # the same UUIDs every run [Task 10 ruling]
    import pcbnew
    board = pcbnew.LoadBoard(str(options.board))
    pieces = read_escape_routes()
    count = lay_escape(board, pieces)
    design_sources.save_board(options.board, board)
    by_source = collections.Counter(piece.source for piece in pieces)
    print(f"{count} items in {ESCAPE_GROUP} from {len(pieces)} rows: {dict(by_source)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
