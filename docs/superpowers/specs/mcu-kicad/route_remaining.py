#!/usr/bin/python3
"""Route the mcu-stm32h725 v0.0.1 nets the critical stage left, with Freerouting (KiCad plan Task 10).

Deletes group stage:remaining; ties each open end of the critical stage's L1 GND guard traces to GND where a tie fits
(see tie_guard_ends); drops each open 3V3 pad over L3's 3V3 copper to it through a via (see drop_plane_pads); then
routes in two Freerouting runs, headless, on L1 and L4, each exporting the board as a Specctra design and adding the
session's wires and vias:
  1. the supply: the Supply and Core supply classes only (SUPPLY_CLASSES), with neck-down off, so no supply wire is
     narrowed below its class width (Freerouting's neck-down narrows a whole wire, not only its pad escape);
  2. the signals: every other class, with the supply run's wiring fixed.
Then deletes the tracks of the run that end in nothing (see prune_dangling_tracks), and repairs each net the runs left
apart or over the via budget (two vias a net, its stage:escape vias counted; see repair_nets): its run copper taken
away, then the net joined by the maze router within the budget, or the copper put back. All of it in group
stage:remaining, locked. Last, the run's copper is brought to the bend rule (track_bends.py; see keep_bend_rule): its
sharp corners cut, its branches that leave a track at 45 degrees squared; a bend that is left stops the stage before
the board is saved (run with --log, and --session lays the same routes again). The design given to Freerouting:
  - the copper-free strip's keep-out is dropped (the rule area forbids fill only; KiCad exports it as a track keep-out);
  - a via keep-out covers the 3V3 hole bus, so no via of another net thins it (check_board.py's bus cuts);
  - L2 (the GND plane) and L3 (the 3V3 pour, hole bus and ORed zones) are off for wires; GND and 3V3 pads reach their
    planes through vias;
  - rules Freerouting does not take from KiCad's export, added so its routes pass KiCad's DRC: each no-net pad with its
    own clearance (the fiducials) gets an L1 keep-out out to that clearance or its mask opening, whichever is wider;
    a keep-out strip inside each board edge holds copper the copper-to-edge design value off it (see edge_keepouts);
    each crystal guard area gets a via keep-out grown by a via's radius (its custom rule bars any other net's via that
    touches it); each pad's soldermask opening gets a via keep-out, on each outer side the pad is open on, sized so that
    a via's drill stays the soldermask web off the opening (check_board.py check_tented_vias; Freerouting 2.6.0 ignores
    (control (via_at_smd off)); see pad_via_keepouts); supply_settings and signal_settings give the hole-to-hole
    distance and the neck-down.
Every item of a stage:critical:* group is recorded before the run and compared after it; any difference fails the run.
Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B route_remaining.py [--passes N] [--optimize] [--timeout SECONDS] [--log PATH] [--board PATH]
    /usr/bin/python3 -I -B route_remaining.py --session PATH [--board PATH]
--log PATH keeps the signal run's output, design and session at PATH (.log, .dsn, .ses) and the supply run's beside it
as PATH-supply; --session PATH imports the two sessions such a run kept.

Needs KiCad 9.0.9's pcbnew module (/usr/bin/python3) and Freerouting 2.6.0 (route_critical.FREEROUTING_COMMAND).
"""
import argparse
import hashlib
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import route_critical  # noqa: E402
import track_bends  # noqa: E402

REMAINING_GROUP = "stage:remaining"
ESCAPE_GROUP = "stage:escape"
DEFAULT_PASSES = 30
VIA_COSTS = None  # Freerouting's via cost (its default 50) in the signal run when set: higher keeps a net on one layer
SUPPLY_VIA_COSTS = None  # the same for the supply run
SUPPLY_CLASSES = ("Supply", "Core supply")  # the net classes of fabrication-rules.csv routed first, at full width
PLANE_VIA_REACH = (0.6, 3.0)  # mm from an open 3V3 pad's centre that drop_plane_pads searches for its via


def design_classes(text):
    """The net class names of a Specctra design, in its order."""
    import re
    return [name.strip('"') for name in re.findall(r'\(class ("[^"]+"|[^\s()]+)', text)]


SUPPLY_FALLBACKS = ("direct-first", "fanout-retry", "short-escape", "open-escape", "no-fanout")  # Freerouting 2.6.0's
# default fallback strategies but continue-auto-neck, which necks every wire to 0.15 mm when the pass loop stalls; the
# supply run always stalls short of done, as Freerouting counts the ignored classes' connections as unrouted


def supply_settings(router, text):
    """Freerouting settings for the supply run: the board's hole-to-hole distance (Freerouting otherwise spaces vias by
    copper clearance only); neck-down off, in the pass loop and in the fallbacks (SUPPLY_FALLBACKS); every class but
    SUPPLY_CLASSES ignored."""
    others = [name for name in design_classes(text) if name not in SUPPLY_CLASSES]
    return (f"router.hole_to_hole_um={router.design('hole to hole') * 1000:.0f}",
            "router.automatic_neckdown=false",
            f"router.autorouter.fallback_strategies={','.join(SUPPLY_FALLBACKS)}",
            f"router.autorouter.ignore_net_classes={','.join(others)}")


def signal_settings(router):
    """Freerouting settings for the signal run: the hole-to-hole distance; neck-down to the board's minimum track width,
    not Freerouting's own 0.12 mm (switching neck-down off instead costs routability: 31 unrouted after 6 passes
    against 22); SUPPLY_CLASSES ignored (the supply run routed them)."""
    return (f"router.hole_to_hole_um={router.design('hole to hole') * 1000:.0f}",
            f"router.neck_width_um={router.design('track width') * 1000:.0f}",
            f"router.autorouter.ignore_net_classes={','.join(SUPPLY_CLASSES)}")
GUARD_TIE_STEP, GUARD_TIE_REACH = 0.1, 1.5  # mm: a guard end's via is searched for on rings this far apart, out to
KEEPOUT_CORE = 0.005  # mm: half the width left of a pad's via keep-out where the full shrink would erase it
KEEPOUT_SIDES = 16  # sides of the polygon drawn round a fiducial's keep-out circle (its corners on the circle's outside)


def critical_digest(board):
    """(sha256, item count) of every stage:critical:* group: each group's name and lock, and each item's kind, UUID,
    net, lock, layers and geometry (tracks: ends and width; vias: position, size and drill; zones: outline, priority,
    clearance)."""
    rows = []
    for group in board.Groups():
        name = str(group.GetName())
        if not name.startswith(route_critical.GROUP_PREFIX):
            continue
        rows.append((name, "group", group.IsLocked(), len(group.GetItems())))
        for item in group.GetItems():
            item = item.Cast()
            kind = item.GetClass()
            row = [name, kind, item.m_Uuid.AsString(), str(item.GetNetname()), item.IsLocked(),
                   tuple(item.GetLayerSet().Seq())]
            if kind == "PCB_VIA":
                row += [item.GetPosition().x, item.GetPosition().y, item.GetWidth(item.TopLayer()), item.GetDrill()]
            elif kind in ("PCB_TRACK", "PCB_ARC"):
                row += [item.GetStart().x, item.GetStart().y, item.GetEnd().x, item.GetEnd().y, item.GetWidth()]
            elif kind == "ZONE":
                outline = item.Outline()
                row += [item.GetAssignedPriority(), item.GetLocalClearance()] + [
                    (point.x, point.y) for index in range(outline.OutlineCount())
                    for point in (outline.COutline(index).CPoint(corner)
                                  for corner in range(outline.COutline(index).PointCount()))]
            rows.append(tuple(str(value) for value in row))
    return hashlib.sha256(repr(sorted(rows)).encode()).hexdigest(), len(rows)


def bus_via_keepout(board):
    """A Specctra via keep-out over the 3V3 hole bus's outline."""
    bus = next(zone for zone in board.Zones() if str(zone.GetZoneName()) == route_critical.BUS_NAME)
    corners = bus.Outline().COutline(0)
    points = " ".join(f"{corners.CPoint(index).x / 1000:.0f} {-corners.CPoint(index).y / 1000:.0f}"
                      for index in range(corners.PointCount()))
    return f'    (via_keepout "3V3 hole bus" (polygon In2.Cu 0 {points}))\n'


def specctra_points(points):
    """KiCad points (nm) as Specctra coordinates (um, y up)."""
    return " ".join(f"{x / 1000:.0f} {-y / 1000:.0f}" for x, y in points)


def fiducial_keepouts(board):
    """An L1 keep-out round each no-net pad with its own clearance (the fiducials): a polygon outside the circle of
    radius max(pad radius + its clearance, its mask opening's radius)."""
    import math
    import pcbnew
    entries = []
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            clearance = pad.GetLocalClearance()
            if str(pad.GetNetname()) or not clearance or not pad.IsOnLayer(pcbnew.F_Cu):
                continue
            radius = pad.GetSize(pcbnew.F_Cu).x / 2
            reach = max(radius + clearance, radius + pad.GetSolderMaskExpansion(pcbnew.F_Mask))
            outside = reach / math.cos(math.pi / KEEPOUT_SIDES)
            centre = pad.GetPosition()
            corners = [(centre.x + outside * math.cos(2 * math.pi * index / KEEPOUT_SIDES),
                        centre.y + outside * math.sin(2 * math.pi * index / KEEPOUT_SIDES))
                       for index in range(KEEPOUT_SIDES + 1)]
            entries.append(f'    (keepout "{footprint.GetReference()} clearance" '
                           f'(polygon F.Cu 0 {specctra_points(corners)}))\n')
    return "".join(entries)


EDGE_KEEPOUT_OUTSIDE = 1.0  # mm each board-edge keep-out reaches past the edge, so no sliver of the edge is left open


def edge_keepouts(board, router):
    """fabrication-rules.csv copper to board edge [Task 10 ruling]: Freerouting keeps copper only its clearance off the
    boundary (census24: a 3V3 via 0.38 mm from the edge). A keep-out strip inside each edge of the rectangular outline,
    as wide as that design value less the clearance (Freerouting keeps copper and the clearance off a keep-out), on
    every copper layer, from EDGE_KEEPOUT_OUTSIDE outside the edge."""
    import pcbnew
    outline = next(item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts)
    (left, right), (top, bottom) = (sorted((outline.GetStart().x, outline.GetEnd().x)),
                                    sorted((outline.GetStart().y, outline.GetEnd().y)))
    strip = route_critical.to_nm(router.design("copper to board edge") - router.design("clearance"))
    outside = route_critical.to_nm(EDGE_KEEPOUT_OUTSIDE)
    strips = [(left - outside, left + strip, top - outside, bottom + outside),
              (right - strip, right + outside, top - outside, bottom + outside),
              (left - outside, right + outside, top - outside, top + strip),
              (left - outside, right + outside, bottom - strip, bottom + outside)]
    return "".join(f'    (keepout "board edge" (polygon {layer} 0 '
                   f'{specctra_points([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])}))\n'
                   for layer in route_critical.ALL_COPPER for x0, x1, y0, y1 in strips)


def crystal_via_keepouts(board, router):
    """A via keep-out over each crystal guard area grown by a via's radius."""
    import pcbnew
    radius = route_critical.to_nm(router.design("default via diameter") / 2)
    entries = []
    for zone in board.Zones():
        name = str(zone.GetZoneName())
        if not (zone.GetIsRuleArea() and name.startswith(route_critical.design_sources.CRYSTAL_GUARD_AREA.format(""))):
            continue
        grown = zone.Outline().CloneDropTriangulation()
        grown.Inflate(radius, pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, 1000)
        for index in range(grown.OutlineCount()):
            corners = grown.COutline(index)
            points = [(corners.CPoint(corner).x, corners.CPoint(corner).y) for corner in range(corners.PointCount())]
            for layer in route_critical.ALL_COPPER:
                entries.append(f'    (via_keepout "{name}" (polygon {layer} 0 {specctra_points(points + points[:1])}))\n')
    return "".join(entries)


def pad_via_keepouts(board, router):
    """A via keep-out over each pad's soldermask opening (its copper grown by its mask expansion), on F.Cu and B.Cu
    where the pad is open, so that no via's drill comes within the soldermask web of an opening, the pad's own net's
    vias included. Freerouting keeps a via's copper and the clearance off a keep-out (its vias stood 0.76 mm from the
    openings of keep-outs grown by 0.3 mm), so each keep-out is the opening shrunk by the via's radius and the clearance
    less the drill's radius and the web; a pad too narrow for that keeps a core KEEPOUT_CORE either side of its
    middle."""
    import pcbnew
    shrink = route_critical.to_nm(router.design("default via diameter") / 2 + router.design("clearance")
                                  - router.design("default via drill") / 2 - router.design("soldermask web"))
    core, error = route_critical.to_nm(KEEPOUT_CORE), route_critical.to_nm(0.005)
    entries = []
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            for copper, mask, layer in ((pcbnew.F_Cu, pcbnew.F_Mask, "F.Cu"), (pcbnew.B_Cu, pcbnew.B_Mask, "B.Cu")):
                if not (pad.IsOnLayer(copper) and pad.IsOnLayer(mask)):
                    continue
                expansion = pad.GetSolderMaskExpansion(copper)
                outline = pcbnew.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(outline, copper, expansion, error, pcbnew.ERROR_OUTSIDE)
                size = pad.GetSize(copper)
                amount = min(shrink, min(size.x, size.y) // 2 + expansion - core)
                if amount > 0:
                    outline.Deflate(amount, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, error)
                elif amount < 0:
                    outline.Inflate(-amount, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, error)
                outline.Simplify()
                for index in range(outline.OutlineCount()):
                    corners = outline.COutline(index)
                    points = [(corners.CPoint(corner).x, corners.CPoint(corner).y)
                              for corner in range(corners.PointCount())]
                    entries.append(f'    (via_keepout "{footprint.GetReference()}.{pad.GetNumber()} opening" '
                                   f'(polygon {layer} 0 {specctra_points(points + points[:1])}))\n')
    return "".join(entries)


def remaining_design(board, via_costs=VIA_COSTS):
    """The Specctra design Freerouting routes (see the module docstring); via_costs as VIA_COSTS."""
    router = route_critical.Router(board, "")
    text = route_critical.exported_design(board)
    extra = (bus_via_keepout(board) + fiducial_keepouts(board) + edge_keepouts(board, router)
             + crystal_via_keepouts(board, router) + pad_via_keepouts(board, router))
    text = text.replace("    (boundary", extra + "    (boundary", 1)
    text = route_critical.with_layers_off(text, ["In1.Cu", "In2.Cu"])
    if via_costs is not None:
        text = text.replace("(autoroute_settings ", f"(autoroute_settings (via_costs {via_costs}) ", 1)
    return text


def tie_guard_ends(board, router):
    """Ties each end of an L1 GND track that joins no other GND copper (the critical stage's crystal and analog guards
    end where the guarded trace leaves them), nearest first: a straight stub, as wide as the guard, onto other L1 GND
    copper (a GND pad's centre or the nearest point of a GND track) within GUARD_TIE_REACH; else a GND via over the
    end itself, just off the guard (route_critical.tie_guard_end untrimmed: beside VREF+ at its hole only such a
    sliver fits); else a GND via down to the In1 plane, on such a stub where the end itself is too near the guarded
    trace, never in a crystal rule area (check_board.py's finished stage: no stage:remaining via there; the crystal's
    L1 GND fill covers such an end instead). A stub keeps the bend rule (track_bends.py) [owner, 2026-12-10]: it runs
    on from the guard's end within the bend limit of the guard's own direction, and meets the copper it ties to as
    the rule allows (a tee on a track, a pad's or a via's copper over the joint); an end that only a sharper stub
    could tie is left open. Each tie is locked at once, so the design exports it as fixed.
    Returns (ties as (end, "stub" or "via"), ends left open), in document mm."""
    import pcbnew
    tracks = [track for track in board.GetTracks() if str(track.GetNetname()) == "GND" and track.IsOnLayer(pcbnew.F_Cu)]
    pads = [pad for footprint in board.GetFootprints() for pad in footprint.Pads()
            if str(pad.GetNetname()) == "GND" and pad.IsOnLayer(pcbnew.F_Cu)]
    crystal_areas = tuple(str(zone.GetZoneName()) for zone in board.Zones() if zone.GetIsRuleArea() and (
        str(zone.GetZoneName()).startswith(route_critical.design_sources.CRYSTAL_GUARD_AREA.format(""))
        or str(zone.GetZoneName()).startswith(route_critical.design_sources.CRYSTAL_NO_VIA_AREA.format(""))))
    covered = track_bends.board_cover(board)
    tied, left_open = [], []
    for track, end in route_critical.open_ground_ends(board):
        start = route_critical.document_point(end)
        width = track.GetWidth() / 1e6
        other_end = route_critical.document_point(track.GetEnd() if end == track.GetStart() else track.GetStart())
        onward = track_bends.heading(other_end, start)  # the guard's own direction at this end

        def ruled(target, via=False):
            """A stub from the end to target keeps the bend rule; via: a via is laid on target with it."""
            return (track_bends.apart(onward, track_bends.heading(start, target))
                    <= track_bends.BEND_LIMIT + track_bends.ANGLE_TOLERANCE
                    and router.keeps_bend_rule("GND", pcbnew.F_Cu, [start, target], width, covered,
                                               via_at=target if via else None))

        targets = [route_critical.document_point(pad.GetPosition()) for pad in pads] + [
            route_critical.nearest_on_segment(start, route_critical.document_point(other.GetStart()),
                                              route_critical.document_point(other.GetEnd()))
            for other in tracks if other is not track]
        stubs = sorted((route_critical.distance(start, target), target) for target in targets
                       if 0 < route_critical.distance(start, target) <= GUARD_TIE_REACH)
        added = len(router.items)
        stub = next((target for _, target in stubs
                     if router.stub_fits(start, target, "GND", width) and ruled(target)), None)
        if stub is not None:
            router.track("GND", pcbnew.F_Cu, [start, stub], width)
            tied.append((tuple(round(value, 2) for value in start), "stub"))
        elif any(route_critical.tie_guard_end(router, [start, other_end], away, trim=False, avoid=crystal_areas)
                 for away in (+1, -1)):
            tied.append((tuple(round(value, 2) for value in start), "via"))
        else:
            via = next((candidate for candidate in route_critical.ring_points(start, GUARD_TIE_REACH, GUARD_TIE_STEP)
                        if router.via_fits(candidate, "GND", avoid=crystal_areas) and (
                            candidate == start or ruled(candidate, via=True)
                            and router.stub_fits(start, candidate, "GND", width))),
                       None)
            if via is None:
                left_open.append(tuple(round(value, 2) for value in start))
                continue
            if via != start:
                router.track("GND", pcbnew.F_Cu, [start, via], width)
            router.via("GND", via)
            tied.append((tuple(round(value, 2) for value in start), "via"))
        for item in router.items[added:]:
            item.SetLocked(True)
    return tied, left_open


def drop_plane_pads(board, router, net="3V3"):
    """Joins each pad of net that no copper joins to L3's copper of net (its pour, the hole bus and the L3 tracks) to
    that copper through a via within PLANE_VIA_REACH, on a straight stub of the Supply width or the pad's width if that
    is less (an MCU pin: check_board.py's supply check takes such a stub inside the MCU box, or as a pad escape), where
    one fits; the via's centre lies on that copper's fill. Without it, Freerouting joins such a pad to the nearest copper of net, which may
    be a sense trace (the regulator's VOS: check_board.py's regulator check). Each drop is locked at once.
    Returns (dropped pads, pads left to the supply run) as (designator, number)."""
    import pcbnew
    import check_board
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    copper = check_board.Copper(board, net)
    reached = copper.distances([("zone", index, zone.GetLayer()) for index, zone in enumerate(copper.zones)
                                if zone.GetLayer() == pcbnew.In2_Cu])
    plane = pcbnew.SHAPE_POLY_SET()
    for zone in copper.zones:
        if zone.GetLayer() == pcbnew.In2_Cu:
            plane.Append(zone.GetFilledPolysList(pcbnew.In2_Cu))
    for track in copper.tracks:
        if track.GetLayer() == pcbnew.In2_Cu:
            track.TransformShapeToPolygon(plane, pcbnew.In2_Cu, 0, route_critical.to_nm(0.005), pcbnew.ERROR_INSIDE)
    plane.Simplify()
    supply_width = router.design("Supply track width")
    dropped, left = [], []
    for designator, pad in copper.pads:
        name = (designator, str(pad.GetNumber()))
        if ("pad", *name) in reached or not pad.IsOnLayer(pcbnew.F_Cu):
            continue
        at = route_critical.document_point(pad.GetPosition())
        width = min(supply_width, pad.GetSize().x / 1e6, pad.GetSize().y / 1e6)
        spot = router.free_via(at, net, inside=plane, start=PLANE_VIA_REACH[0], stop=PLANE_VIA_REACH[1], stub_from=at,
                               stub_width=width)
        if spot is None:
            left.append(name)
            continue
        added = len(router.items)
        router.track(net, pcbnew.F_Cu, [at, spot], width)
        router.via(net, spot)
        for item in router.items[added:]:
            item.SetLocked(True)
        dropped.append(name)
    return dropped, left


def add_session(board, router, tree):
    """Adds a Freerouting session's wires and vias to router's group, each locked at once (so a later export marks them
    fixed), skipping a segment the board already has. Returns (nets routed, vias added, duplicate segments skipped)."""
    wires, vias = route_critical.session_items(tree)
    existing = {track_key(str(track.GetNetname()), track.GetLayer(), route_critical.document_point(track.GetStart()),
                          route_critical.document_point(track.GetEnd()))
                for track in board.GetTracks() if track.GetClass() == "PCB_TRACK"}
    added, duplicates = len(router.items), 0
    for net, layer, width, points in wires:
        for start, end in zip(points, points[1:]):
            if track_key(net, route_critical.layer_id(layer), start, end) in existing:
                duplicates += 1
                continue
            router.track(net, route_critical.layer_id(layer), [start, end], width)
    for net, point in vias:
        router.via(net, point)
    for item in router.items[added:]:
        item.SetLocked(True)
    return {net for net, *_ in wires} | {net for net, _ in vias}, len(vias), duplicates


REPAIR_REACH = 8.0  # mm round a net's copper that the repair's maze grid covers
REPAIR_STEP = 0.05  # mm, the repair's grid cell (maze_router's default)
REPAIR_VIA_COST = 2.0  # mm of track one via is worth to the repair's search


def copper_clusters(board, net):
    """net's copper (pads, tracks and vias, on any copper layer) in the pieces that touch, each a list of items; the
    pieces and their items in a fixed order (pads by reference and number, then tracks and vias by position)."""
    import pcbnew
    copper = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)

    def key(item):
        if item.GetClass() == "PAD":
            return (0, str(item.GetParentFootprint().GetReference()), str(item.GetNumber()), 0, 0)
        start, end = item.GetStart(), item.GetEnd()
        return (1, item.GetClass(), str(item.GetLayer()), (start.x, start.y), (end.x, end.y))

    items = [pad for footprint in board.GetFootprints() for pad in footprint.Pads() if str(pad.GetNetname()) == net]
    items += [item for item in board.GetTracks() if str(item.GetNetname()) == net]
    items.sort(key=key)
    shapes = [{layer: item.GetEffectiveShape(layer) for layer in copper if item.IsOnLayer(layer)} for item in items]
    parent = list(range(len(items)))

    def root(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for first in range(len(items)):
        for second in range(first + 1, len(items)):
            if root(first) != root(second) and any(
                    layer in shapes[second] and shape.Collide(shapes[second][layer])
                    for layer, shape in shapes[first].items()):
                parent[root(second)] = root(first)
    clusters = {}
    for index, item in enumerate(items):
        clusters.setdefault(root(index), []).append(item)
    return sorted(clusters.values(), key=lambda cluster: key(cluster[0]))


def budget_vias(board, router, net):
    """net's vias that count against the via budget: its stage:escape vias and the vias this run has laid."""
    escape = sum(1 for item in board.GetTracks() if item.GetClass() == "PCB_VIA" and str(item.GetNetname()) == net
                 and item.GetParentGroup() and str(item.GetParentGroup().GetName()) == ESCAPE_GROUP)
    return escape + sum(1 for item in router.items if item.GetClass() == "PCB_VIA" and str(item.GetNetname()) == net)


def cluster_box(pcbnew, cluster):
    """(left, right, bottom, top) of a cluster's outer-layer copper, document mm."""
    import maze_router
    points = []
    for item in cluster:
        for _, (kind, values) in maze_router.outer_pieces(pcbnew, item):
            if kind == "box":
                points += [(values[0], values[2]), (values[1], values[3])]
            elif kind == "disk":
                points += [(values[0] - values[2], values[1] - values[2]), (values[0] + values[2], values[1] + values[2])]
            else:
                points += [(values[0], values[1]), (values[2], values[3])]
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return min(xs), max(xs), min(ys), max(ys)


def join_clusters(board, router, net, allowance):
    """Joins net's pieces with the maze router, the first piece to the nearest other each time, at the net class's
    width, else the board's minimum, using at most allowance vias in all. Returns the items laid, or None (with none
    left laid) when a join cannot be made."""
    import pcbnew
    import maze_router
    first_item = len(router.items)
    edges = board.GetBoardEdgesBoundingBox()
    left, top = route_critical.document_point(edges.GetOrigin())
    right, bottom = route_critical.document_point(edges.GetEnd())
    while True:
        clusters = copper_clusters(board, net)
        if len(clusters) == 1:
            return router.items[first_item:]
        boxes = [cluster_box(pcbnew, cluster) for cluster in clusters]
        centres = [((box[0] + box[1]) / 2, (box[2] + box[3]) / 2) for box in boxes]
        nearest = min(range(1, len(clusters)), key=lambda index: math.dist(centres[0], centres[index]))
        grid_box = (max(left, min(boxes[0][0], boxes[nearest][0]) - REPAIR_REACH),
                    min(right, max(boxes[0][1], boxes[nearest][1]) + REPAIR_REACH),
                    max(bottom, min(boxes[0][2], boxes[nearest][2]) - REPAIR_REACH),
                    min(top, max(boxes[0][3], boxes[nearest][3]) + REPAIR_REACH))
        target = boxes[nearest]
        result = None
        for width in (router.design("Signal track width"), router.design("track width")):
            maze = maze_router.BoardRouter(router, grid_box, width, step=REPAIR_STEP)
            used = budget_vias(board, router, net)
            result = maze.route(net, [piece for item in clusters[0] for piece in maze_router.outer_pieces(pcbnew, item)],
                                [piece for item in clusters[nearest] for piece in maze_router.outer_pieces(pcbnew, item)],
                                centres[nearest], math.dist(target[0:4:2], target[1:4:2]) / 2,
                                via_cost=REPAIR_VIA_COST, max_vias=allowance - used)
            if result["status"] == "routed":
                break
        if result["status"] != "routed":
            for item in router.items[first_item:]:
                board.Remove(item)
            del router.items[first_item:]
            return None


def repair_nets(board, router, nets=None, budget=None):
    """Task 10 Step 3 [Task 10 ruling]: each net (of nets, else every net but the plane nets and the nets with a fill)
    that this run left apart, or over the via budget (its stage:escape vias and this run's together), or laid copper
    on: this run's copper of the net taken away; then, if the net is joined within the budget without it, done
    ("redundant": Freerouting lays a second wire to a pad that a fixed track joins for KiCad and not for it, one that
    runs through the pad or ends in it near its edge); else, if the net was joined within the budget with it, the
    copper goes back and nothing is reported; else the maze router joins its pieces with what the budget leaves
    ("routed"); else this run's copper goes back ("kept"). Returns [(net, outcome, vias)] for the nets it changed or
    could not bring within the rules, in name order."""
    budget = route_critical.design_sources.VIA_BUDGET if budget is None else budget
    if nets is None:
        filled = {str(zone.GetNetname()) for zone in board.Zones() if not zone.GetIsRuleArea()}
        nets = {str(pad.GetNetname()) for footprint in board.GetFootprints() for pad in footprint.Pads()}
        nets -= {""} | set(route_critical.design_sources.PLANE_NETS) | filled
    report = []
    for net in sorted(nets):
        own = [item for item in router.items if str(item.GetNetname()) == net]
        sound = len(copper_clusters(board, net)) == 1 and budget_vias(board, router, net) <= budget
        if sound and not own:
            continue
        for item in own:
            board.Remove(item)
            router.items.remove(item)
        vias = budget_vias(board, router, net)
        joined = len(copper_clusters(board, net)) == 1
        if joined and vias <= budget:
            report.append((net, "redundant", vias))
            continue
        if not sound and not joined and vias <= budget and join_clusters(board, router, net, budget) is not None:
            report.append((net, "routed", budget_vias(board, router, net)))
            continue
        for item in own:
            board.Add(item)
            router.items.append(item)
        if not sound:
            report.append((net, "kept", budget_vias(board, router, net)))
    return report


def prune_dangling_tracks(board, router):
    """Deletes the tracks router laid that end in nothing (KiCad DRC track_dangling: Freerouting leaves short tails where
    it meets fixed wiring, census24: 12), again until none is left, as a deleted tail can leave the segment it hung from
    dangling; a track whose deletion would leave more connections unrouted stays (one running through a pad and beyond
    it still joins that pad). Only router's own tracks go. Returns the deleted tracks as (net, start, end), document
    mm."""
    def unconnected():
        board.BuildConnectivity()
        connectivity = board.GetConnectivity()
        connectivity.RecalculateRatsnest()
        return connectivity, connectivity.GetUnconnectedCount(False)

    removed, kept = [], set()
    while True:
        connectivity, count = unconnected()
        dangling = [item for item in router.items if item.GetClass() == "PCB_TRACK" and id(item) not in kept
                    and connectivity.TestTrackEndpointDangling(item, False)]
        if not dangling:
            return removed
        for track in dangling:
            board.Remove(track)
            if unconnected()[1] > count:
                board.Add(track)
                kept.add(id(track))
                continue
            router.items.remove(track)
            removed.append((str(track.GetNetname()), route_critical.document_point(track.GetStart()),
                            route_critical.document_point(track.GetEnd())))


def keep_bend_rule(router):
    """track_bends.py's rule on this run's copper: its sharp corners are cut and its branches that leave a track at 45
    degrees squared (Router.cut_bends, Router.square_junctions). Returns (corners cut, junctions squared). Raises
    SystemExit, naming them, when a track of this run still breaks the rule: a bend or a junction it makes with other
    stages' copper that neither step takes up."""
    cut = router.cut_bends()
    squared = router.square_junctions()
    segments, mine = router.own_lines()
    segments = [segment._replace(group=router.name if item is not None else "") for segment, item in zip(segments, mine)]
    left = [violation._replace(layer=str(router.board.GetLayerName(violation.layer)))
            for violation in track_bends.find_violations(segments, track_bends.board_cover(router.board))
            if router.name in violation.groups]
    if left:
        raise SystemExit(f"{router.name}: {len(left)} places break the bend rule (track_bends.py): "
                         f"{[track_bends.describe(violation) for violation in left]}")
    return cut, squared


def kept_path(path, run, suffix):
    """Where a --log run keeps the given run's file: PATH itself for the signal run, PATH-supply for the supply run."""
    path = pathlib.Path(path)
    return path.with_name(f"{path.stem}{'' if run == 'signal' else '-' + run}{suffix}")


def track_key(net, layer, start, end):
    ends = sorted([(round(start[0], 3), round(start[1], 3)), (round(end[0], 3), round(end[1], 3))])
    return net, layer, tuple(ends)


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Route the remaining nets with Freerouting.")
    parser.add_argument("--passes", type=int, default=DEFAULT_PASSES)
    parser.add_argument("--board", type=pathlib.Path, default=route_critical.BOARD_PATH)
    parser.add_argument("--optimize", action="store_true", help="run Freerouting's optimizer after routing")
    parser.add_argument("--timeout", type=int, default=10800, help="seconds each Freerouting run may take (its "
                        "fallback strategies run after a stall, past the pass loop)")
    parser.add_argument("--log", type=pathlib.Path, help="file for the signal run's output, written as it runs; the "
                        "design and the session are kept beside it, the supply run's as PATH-supply")
    parser.add_argument("--session", type=pathlib.Path, help="import the two sessions a --log PATH run kept instead "
                        "of running Freerouting")
    options = parser.parse_args(arguments)
    route_critical.design_sources.seed_uuids("route_remaining")  # the same UUIDs every run [Task 10 ruling]
    import pcbnew
    board = pcbnew.LoadBoard(str(options.board))
    before = critical_digest(board)
    route_critical.delete_group(board, REMAINING_GROUP)
    router = route_critical.Router(board, "", group_name=REMAINING_GROUP)
    tied, left_open = tie_guard_ends(board, router)
    dropped, left = drop_plane_pads(board, router)
    runs = {}
    for run, settings, via_costs in (("supply", lambda design: supply_settings(router, design), SUPPLY_VIA_COSTS),
                                     ("signal", lambda design: signal_settings(router), VIA_COSTS)):
        if options.session:
            import s_expression
            tree, unrouted = s_expression.parse(kept_path(options.session, run, ".ses").read_text(encoding="utf-8")), None
        else:
            design = remaining_design(board, via_costs)
            tree, unrouted = route_critical.run_freerouting(
                design, options.passes, options.optimize, options.timeout,
                kept_path(options.log, run, ".log") if options.log else None, settings=settings(design))
        runs[run] = (*add_session(board, router, tree), unrouted)
    pruned = prune_dangling_tracks(board, router)
    repaired = repair_nets(board, router)
    cut, squared = keep_bend_rule(router)
    count = router.finish()
    after = critical_digest(board)
    if after != before:
        raise SystemExit(f"the critical stage changed during the run ({before[1]} items before, {after[1]} after); "
                         f"board not saved")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    if not pcbnew.SaveBoard(str(options.board), board):
        raise SystemExit(f"could not save {options.board}")
    local_settings = options.board.with_suffix(".kicad_prl")
    if local_settings.exists():
        local_settings.unlink()
    for run, (nets, vias, duplicates, unrouted) in runs.items():
        source = f"session {kept_path(options.session, run, '.ses')}" if options.session else \
            f"Freerouting, {options.passes} passes: {unrouted if unrouted is not None else 'unknown'} unrouted"
        print(f"{run} run: routed {len(nets)} nets ({vias} vias, {duplicates} duplicate segments skipped; {source})")
    print(f"{count} items in {REMAINING_GROUP}; critical stage unchanged ({before[1]} items)")
    print(f"3V3 pads dropped to L3: {dropped}; left to the supply run: {left}")
    print(f"guard ends tied: {tied}; left open: {left_open}")
    print(f"dangling tracks deleted: {len(pruned)} ({sorted({net for net, *_ in pruned})})")
    print(f"repaired (net, outcome, vias): {repaired}")
    print(f"bend rule: {cut} corners cut, {squared} junctions squared")
    return 0


if __name__ == "__main__":
    sys.exit(main())
