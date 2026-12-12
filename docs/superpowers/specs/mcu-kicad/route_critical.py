#!/usr/bin/python3
"""Route the mcu-stm32h725 v0.0.1 board's critical nets and planes (KiCad plan Task 9).

One function per group. Each deletes its own KiCad group `stage:critical:<function>`, adds its tracks, vias and zones in
that group again and locks them, so the whole script reruns on a board fresh from create_board.py and
place_components.py. Every coordinate comes from the placed pads at run time (document millimetres, y up, origin at
the module centre). Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B route_critical.py [--only FUNCTION] [--board PATH]

Needs KiCad 9.0.9's pcbnew module (/usr/bin/python3).
"""
import argparse
import collections
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import track_bends  # noqa: E402

BOARD_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pcb")
GROUP_PREFIX = "stage:critical:"
# Lanes no via of this stage may take (document mm: left, right, bottom, top, the tracks' copper), because the track
# that takes the lane is routed after the vias are placed [Task 10 rulings]:
# - PA10 (pin 99, L1) runs east from its pad under PA11's stub and rises into the R inner 12/13 gap beside PAIR_TURN_UP;
#   C15's GND via first sat on it;
# - the USB pair's L4 runs up the 123/124 split (PAIR_CHANNEL x 4.2 and 4.65 at 0.25 mm, from the ring vias' level to
#   the ESD vias'); on a fresh board a decoupling GND via sat on them at (4.31, 2.25) and shorted both.
VIA_FREE_LANES = {"PA10": (13.94, 23.1, -6.01, -5.81), "USB pair channel": (4.075, 4.775, -5.875, 18.725)}


# ---------------------------------------------------------------- the kit

def to_nm(millimetres):
    return int(round(millimetres * 1e6))


def kicad_point(x, y):
    import pcbnew
    kicad_x, kicad_y = design_sources.kicad_position(x, y)
    return pcbnew.VECTOR2I(to_nm(kicad_x), to_nm(kicad_y))


def document_point(vector):
    return design_sources.document_position(vector.x / 1e6, vector.y / 1e6)


class Router:
    """Adds copper to one group of one board, in document coordinates, and remembers what it added."""

    def __init__(self, board, function_name, group_name=None):
        import pcbnew
        self.pcbnew = pcbnew
        self.board = board
        self.name = group_name or GROUP_PREFIX + function_name
        self.footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
        self.items = []
        self.rules = design_sources.read_fabrication_rules()
        self._signal_lanes = None

    # lookups
    def pad(self, designator, number):
        pads = [pad for pad in self.footprints[designator].Pads() if str(pad.GetNumber()) == str(number)]
        if len(pads) != 1:
            raise SystemExit(f"{designator}.{number}: {len(pads)} pads")
        return pads[0]

    def pads_on(self, designator, net):
        return [pad for pad in self.footprints[designator].Pads() if str(pad.GetNetname()) == net]

    def signal_lanes(self):
        """{net: [(start, end), ...]}: the straight lanes of the MCU's left-row pins whose nets join only MCU pins and
        module holes (design_sources.SIGNAL_LANE_LENGTH, a Task 10 ruling)."""
        if self._signal_lanes is None:
            microcontroller = design_sources.microcontroller_designator()
            hole_nets = {str(pad.GetNetname()) for pad in self.footprints[design_sources.MODULE_HOLES_REFERENCE].Pads()}
            elsewhere = {str(pad.GetNetname()) for designator, footprint in self.footprints.items()
                         if designator not in (microcontroller, design_sources.MODULE_HOLES_REFERENCE)
                         for pad in footprint.Pads()}
            centre = document_point(self.footprints[microcontroller].GetPosition())
            self._signal_lanes = {}
            for pad in self.footprints[microcontroller].Pads():
                net = str(pad.GetNetname())
                point = document_point(pad.GetPosition())
                if net in hole_nets and net not in elsewhere and net not in ("", "GND", "3V3") \
                        and design_sources.left_row_pad(point, centre):
                    start = (point[0] + pad_half_length(pad), point[1])
                    self._signal_lanes.setdefault(net, []).append(
                        (start, (start[0] + design_sources.SIGNAL_LANE_LENGTH, start[1])))
        return self._signal_lanes

    def at(self, pad):
        return document_point(pad.GetPosition())

    def net(self, name):
        found = self.board.GetNetInfo().GetNetItem(name)
        if found is None or str(found.GetNetname()) != name:
            raise SystemExit(f"no net {name}")
        return found

    def design(self, rule):
        return float(self.rules[(design_sources.DESIGN_VALUE, rule)])

    # copper
    def track(self, net, layer, points, width):
        """Straight segments through points (document mm) on one layer."""
        for start, end in zip(points, points[1:]):
            segment = self.pcbnew.PCB_TRACK(self.board)
            segment.SetStart(kicad_point(*start))
            segment.SetEnd(kicad_point(*end))
            segment.SetWidth(to_nm(width))
            segment.SetLayer(layer)
            segment.SetNet(self.net(net))
            self.board.Add(segment)
            self.items.append(segment)

    def via(self, net, point, drill=None, diameter=None):
        via = self.pcbnew.PCB_VIA(self.board)
        via.SetPosition(kicad_point(*point))
        via.SetDrill(to_nm(drill or self.design("default via drill")))
        via.SetWidth(to_nm(diameter or self.design("default via diameter")))
        via.SetNet(self.net(net))
        self.board.Add(via)
        self.items.append(via)
        return via

    def zone(self, net, layer, outline, priority=0, name="", clearance=None, thermal=True):
        """A filled copper zone over outline (a list of document points). Its clearance is the board's design clearance
        unless given: KiCad's default zone clearance (0.5 mm) would close the gaps between the module holes."""
        zone = self.pcbnew.ZONE(self.board)
        zone.SetLayer(layer)
        zone.SetNet(self.net(net))
        zone.SetAssignedPriority(priority)
        if name:
            zone.SetZoneName(name)
        zone.SetLocalClearance(to_nm(clearance if clearance is not None else self.design("clearance")))
        zone.SetPadConnection(self.pcbnew.ZONE_CONNECTION_THERMAL if thermal else self.pcbnew.ZONE_CONNECTION_FULL)
        polygon = zone.Outline()
        polygon.NewOutline()
        for point in outline:
            vector = kicad_point(*point)
            polygon.Append(vector.x, vector.y)
        self.board.Add(zone)
        self.items.append(zone)
        return zone

    def via_fits(self, point, net, diameter=None, inside=None, avoid=(), ignore_courtyards=()):
        """True when a via of net at point clears every pad, every other net's copper, every courtyard, the no-via rule
        areas and the 3V3 hole bus (another net's via would pierce it), and lies inside the outline `inside` if given.
        Its drill, grown by the soldermask web, stays off every pad's soldermask opening, its own net's included
        (check_board.py check_tented_vias)."""
        pcbnew = self.pcbnew
        diameter = diameter or self.design("default via diameter")
        clearance = to_nm(self.design("clearance"))
        probe = pcbnew.PCB_VIA(self.board)
        probe.SetPosition(kicad_point(*point))
        probe.SetWidth(to_nm(diameter))
        probe.SetDrill(to_nm(self.design("default via drill")))
        shape = probe.GetEffectiveShape(pcbnew.F_Cu)
        hole = pcbnew.SHAPE_CIRCLE(probe.GetPosition(), probe.GetDrillValue() // 2)
        web = to_nm(self.design("soldermask web"))
        reach = to_nm(diameter / 2 + 3.0)
        centre = probe.GetPosition()

        def near(item):
            box = item.GetBoundingBox()
            return (box.GetLeft() - reach < centre.x < box.GetRight() + reach
                    and box.GetTop() - reach < centre.y < box.GetBottom() + reach)

        if inside is not None and not inside.Contains(centre):
            return False
        reach_mm = diameter / 2 + self.design("clearance")
        for left, right, bottom, top in VIA_FREE_LANES.values():
            if left - reach_mm < point[0] < right + reach_mm and bottom - reach_mm < point[1] < top + reach_mm:
                return False
        for lane_net, lanes in self.signal_lanes().items():
            if lane_net != net and any(distance_to_segment(point, start, end) < design_sources.SIGNAL_LANE_KEEP_OUT
                                       for start, end in lanes):
                return False
        for footprint in self.board.GetFootprints():
            if not near(footprint):
                continue
            courtyard = footprint.GetCourtyard(pcbnew.F_CrtYd)
            if str(footprint.GetReference()) not in ignore_courtyards and courtyard.OutlineCount() \
                    and courtyard.Collide(shape):
                return False
            for pad in footprint.Pads():
                if near(pad) and str(pad.GetNetname()) != net and any(
                        pad.IsOnLayer(layer) and pad.GetEffectiveShape(layer).Collide(
                            shape, max(clearance, pad.GetOwnClearance(layer))) for layer in (pcbnew.F_Cu, pcbnew.B_Cu)):
                    return False
                if near(pad) and any(
                        pad.IsOnLayer(mask) and pad.IsOnLayer(copper)
                        and pad.GetEffectiveShape(copper).Collide(hole, web + pad.GetSolderMaskExpansion(copper))
                        for copper, mask in ((pcbnew.F_Cu, pcbnew.F_Mask), (pcbnew.B_Cu, pcbnew.B_Mask))):
                    return False  # inside the opening the via cannot be covered by soldermask
        for item in self.board.GetTracks():
            if not near(item):
                continue
            if str(item.GetNetname()) != net and any(
                    item.IsOnLayer(layer) and item.GetEffectiveShape(layer).Collide(
                        shape, max(clearance, item.GetOwnClearance(layer)))
                    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)):
                return False
            if item.GetClass() == "PCB_VIA" and item.GetEffectiveHoleShape().Collide(
                    probe.GetEffectiveHoleShape(), to_nm(self.design("hole to hole"))):
                return False  # the hole-to-hole rule is a gap between drills
        for zone in self.board.Zones():
            if zone.GetIsRuleArea() and zone.GetDoNotAllowVias() and zone.Outline().Collide(shape):
                return False
            if str(zone.GetZoneName()) in avoid and zone.Outline().Collide(shape):
                return False
            if zone.GetIsRuleArea() and str(zone.GetZoneName()).startswith(design_sources.CRYSTAL_GUARD_AREA.format("")) \
                    and net != "GND" and zone.Outline().Collide(shape):
                return False  # a crystal guard admits only its crystal's nets and GND (the custom rules)
            if not zone.GetIsRuleArea() and str(zone.GetZoneName()) == BUS_NAME and net != "3V3" \
                    and zone.Outline().Collide(shape):
                return False
        return True

    def stub_fits(self, start, end, net, width, clearance=None, layer=None):
        """True when a straight track of net from start to end on layer (F.Cu if not given) clears every other net's pads
        and copper on that layer by clearance (the board's design clearance if not given)."""
        pcbnew = self.pcbnew
        layer = pcbnew.F_Cu if layer is None else layer
        probe = pcbnew.PCB_TRACK(self.board)
        probe.SetStart(kicad_point(*start))
        probe.SetEnd(kicad_point(*end))
        probe.SetWidth(to_nm(width))
        probe.SetLayer(layer)
        shape = probe.GetEffectiveShape(layer)
        clearance = to_nm(clearance if clearance is not None else self.design("clearance"))
        for footprint in self.board.GetFootprints():
            for pad in footprint.Pads():
                if str(pad.GetNetname()) != net and pad.IsOnLayer(layer) and pad.GetEffectiveShape(
                        layer).Collide(shape, max(clearance, pad.GetOwnClearance(layer))):
                    return False
        for item in self.board.GetTracks():
            if str(item.GetNetname()) != net and item.IsOnLayer(layer) and item.GetEffectiveShape(
                    layer).Collide(shape, max(clearance, item.GetOwnClearance(layer))):
                return False
        if layer == pcbnew.F_Cu:  # the left row's signal lanes (design_sources.SIGNAL_LANE_LENGTH)
            reach = width / 2 + clearance / 1e6 + self.design("Signal track width") / 2
            for lane_net, lanes in self.signal_lanes().items():
                if lane_net != net and any(segment_gap(start, end, lane_start, lane_end) < reach - 1e-6
                                           for lane_start, lane_end in lanes):
                    return False
        return True

    def free_via(self, near_point, net, inside=None, start=0.8, stop=2.6, avoid=(), stub_from=None, stub_width=0.25,
                 ignore_courtyards=()):
        """The nearest spot to near_point, between start and stop mm away, where a via of net fits (and, given stub_from,
        a straight stub to it clears other nets); None if none."""
        for step in range(int((stop - start) / 0.1) + 1):
            radius = start + step * 0.1
            for index in range(24):
                angle = 2 * math.pi * index / 24
                point = (near_point[0] + radius * math.cos(angle), near_point[1] + radius * math.sin(angle))
                if self.via_fits(point, net, inside=inside, avoid=avoid, ignore_courtyards=ignore_courtyards) and (
                        stub_from is None or self.stub_fits(stub_from, point, net, stub_width)):
                    return point
        return None

    def cut_bends(self, shrink=True):
        """Cut the corners this router's tracks make sharper than the bend rule allows (track_bends.py), each by a
        diagonal that clears the other nets' copper, and return how many were cut. A jog that breaks the rule (an
        autorouter's short step into a pin) is taken out first and counts as one. Only a plain corner is cut: two of
        this router's tracks that end on one point, with no other track of the net there and no pad or via of the net
        over it. A corner takes its largest cut, and one whose largest cut does not fit waits until no other corner
        takes one, so a corner inside another gets the same cut whichever was laid first. Then, if shrink, each corner
        left takes the largest cut that fits; the stage stops at one that takes none. A cut fits where it clears the
        other nets' copper (stub_fits) and enters no rule area that the track itself keeps out of."""
        covered, total = track_bends.board_cover(self.board), 0  # the cuts move no pad and no via
        while True:
            cut = self._cut_bends_once(covered, largest_only=True)
            total += cut
            if not cut:
                break
        return total + (self._cut_bends_once(covered, largest_only=False) if shrink else 0)

    def own_lines(self):
        """(segments, mine): the board's tracks of the nets and layers this router has tracks on, as track_bends
        Segments, and for each of them this router's item (None for another's track)."""
        own = {item.m_Uuid.AsString(): item for item in self.items if item.GetClass() == "PCB_TRACK"}
        lines = {(str(item.GetNetname()), item.GetLayer()) for item in own.values()}
        segments, mine = [], []
        for item in self.board.GetTracks():
            if item.GetClass() == "PCB_TRACK" and (str(item.GetNetname()), item.GetLayer()) in lines:
                segments.append(track_bends.track_segment(item, group=""))
                mine.append(own.get(item.m_Uuid.AsString()))
        return segments, mine

    def keeps_bend_rule(self, net, layer, points, width, covered=None, via_at=None):
        """True when a track of net along points (document mm) on layer would break track_bends.py's rule nowhere:
        not at its own corners and not where it meets the net's tracks on the board. Nothing is laid. covered is
        track_bends.board_cover of the board (made here when not given: give it when asking often). via_at is where a
        via of the net is to be laid with the track: its copper covers a bend there, as a via on the board does."""
        covered = covered or track_bends.board_cover(self.board)
        reach = self.design("default via diameter") / 2

        def cover(cover_net, cover_layer, point):
            return covered(cover_net, cover_layer, point) or (
                via_at is not None and cover_net == net and math.dist(point, via_at) <= reach)

        asked = "the track asked about"
        segments = [track_bends.track_segment(item, group="") for item in self.board.GetTracks()
                    if item.GetClass() == "PCB_TRACK" and item.GetLayer() == layer and str(item.GetNetname()) == net]
        segments += [track_bends.Segment(net, layer, start, end, width, asked) for start, end in zip(points, points[1:])]
        return not any(asked in violation.groups for violation in track_bends.find_violations(segments, cover))

    def _fit_test(self, net, layer, line, widths):
        """fits(piece, width) for new copper that replaces the line `line` (corner points, a width for each leg): the
        piece clears the other nets' copper (stub_fits) and enters no rule area that the line keeps out of (a
        crystal's guard that it runs round stays closed to its new copper)."""
        entered = self.rule_areas_entered(layer, list(zip(line, line[1:], widths)))

        def fits(piece, width):
            pieces = [(start, end, width) for start, end in zip(piece, piece[1:])]
            return (all(self.stub_fits(start, end, net, width, layer=layer) for start, end, _ in pieces)
                    and self.rule_areas_entered(layer, pieces) <= entered)
        return fits

    def _replace(self, gone, net, layer, points, widths):
        """Take this router's items `gone` off the board and lay the line `points` in their place."""
        self.items = [item for item in self.items if not any(item is other for other in gone)]
        for item in gone:
            self.board.Delete(item)
        for start, end, width in zip(points, points[1:], widths):
            self.track(net, layer, [start, end], width)

    def square_junctions(self):
        """Lay again each of this router's tracks that ends on another track of its net nearer to it than the bend
        rule allows at a junction (track_bends.py rule 2: an autorouter's wire that joins a track at 45 degrees), and
        return how many. The track gets a leg square to the other track and a knee on its own old line
        (track_bends.square_branch); a last step of the wire that lies inside the other track's copper goes. The new
        leg clears the other nets' copper and enters no rule area that the old track kept out of. Only a junction
        with one track of this router's ending on it, too near one stretch of the other copper, is squared: any other
        is left for the stage's check to name. The stage stops at a branch with no room for a square leg."""
        covered, total = track_bends.board_cover(self.board), 0
        while True:
            squared = self._square_junctions_once(covered)
            total += squared
            if not squared:
                return total

    def _square_junctions_once(self, covered):
        """Square the first junction of square_junctions that can be squared; 1 if one was, else 0."""
        segments, mine = self.own_lines()
        reach = track_bends.POINT_TOLERANCE
        for violation in track_bends.find_violations(segments, covered):
            if violation.kind != "junction":
                continue
            members = [index for index, segment in enumerate(segments)
                       if (segment.net, segment.layer) == (violation.net, violation.layer)]
            at = [(index, end) for index in members for end in (0, 1)
                  if math.dist(track_bends.segment_ends(segments[index], end)[0], violation.point) <= reach]
            others = [index for index in members if all(index != ender for ender, _ in at)
                      and track_bends.distance_to_segment(violation.point, segments[index].start, segments[index].end)
                      <= segments[index].width / 2 + reach]
            own_ends = [(index, end) for index, end in at if mine[index] is not None]
            # a wire's last step on to the other track's centre-line, inside that track's copper, is not the branch
            steps = [(index, end) for index, end in own_ends if any(
                max(track_bends.distance_to_segment(point, segments[other].start, segments[other].end)
                    for point in (segments[index].start, segments[index].end)) <= segments[other].width / 2 + reach
                for other in others)]
            branches = [entry for entry in own_ends if entry not in steps]
            if len(branches) != 1:
                continue
            index, end = branches[0]
            branch = segments[index]
            point, far = track_bends.segment_ends(branch, end)
            near = []  # (the other track, the heading of its stretch the branch is too near, that stretch's far end)
            for other in others + [other for other, other_end in at if (other, other_end) not in own_ends]:
                trunk = segments[other]
                for trunk_end in (trunk.start, trunk.end):
                    if math.dist(point, trunk_end) <= trunk.width / 2 + reach:
                        continue  # the track ends here: it has no stretch on this side
                    along = track_bends.heading(trunk.start, trunk.end) + (0.0 if trunk_end == trunk.end else 180.0)
                    if track_bends.apart(track_bends.heading(point, far), along) \
                            < track_bends.JUNCTION_LIMIT - track_bends.ANGLE_TOLERANCE:
                        near.append((trunk, along, trunk_end))
            if len(near) != 1:
                continue
            trunk, along, trunk_end = near[0]
            junction = track_bends.meeting_point((far, point), (trunk.start, trunk.end))
            if junction is None or math.dist(junction, point) > trunk.width:
                continue
            gone = [mine[index]] + [mine[step] for step, _ in steps]
            fits = self._fit_test(branch.net, branch.layer, [point, far], [branch.width])
            try:
                points = track_bends.square_branch(junction, along, far, branch.width, trunk.width,
                                                   room=math.dist(junction, trunk_end) - trunk.width, fits=fits)
            except ValueError as error:
                raise SystemExit(f"{self.name}: {branch.net} on {self.board.GetLayerName(branch.layer)}: {error}")
            self._replace(gone, branch.net, branch.layer, points, [branch.width] * 2)
            return 1
        return 0

    def _cut_bends_once(self, covered, largest_only):
        """One pass of cut_bends over this router's tracks, as the number of corners cut."""
        segments, mine = self.own_lines()
        if not segments:
            return 0
        count = 0
        for chain in track_bends.find_chains(segments, covered):
            runs = [[]]  # the chain's stretches of this router's own tracks
            for index, entered in chain:
                if mine[index] is None:
                    runs.append([])
                else:
                    runs[-1].append((index, entered))
            for run in runs:
                if len(run) > 1:
                    count += self._cut_run(segments, mine, run, largest_only)
        return count

    def rule_areas_entered(self, layer, pieces):
        """Which of the board's rule areas on a layer the copper of pieces, [(start, end, width)] in document mm, lies
        in or touches, as their places in board.Zones()."""
        pcbnew = self.pcbnew
        entered = set()
        for index, zone in enumerate(self.board.Zones()):
            if not zone.GetIsRuleArea() or not zone.IsOnLayer(layer):
                continue
            for start, end, width in pieces:
                probe = pcbnew.PCB_TRACK(self.board)
                probe.SetStart(kicad_point(*start))
                probe.SetEnd(kicad_point(*end))
                probe.SetWidth(to_nm(width))
                probe.SetLayer(layer)
                if zone.Outline().Collide(probe.GetEffectiveShape(layer)):
                    entered.add(index)
                    break
        return entered

    def _cut_run(self, segments, mine, run, largest_only):
        """Take the jogs that break the bend rule out of one run of this router's tracks (a chain of
        track_bends.find_chains), cut its corners, and lay it again if either changed it; the number of jogs taken out
        and corners cut."""
        net, layer = segments[run[0][0]].net, segments[run[0][0]].layer
        line, line_widths = track_bends.chain_line(segments, run)
        fits = self._fit_test(net, layer, line, line_widths)
        try:
            points, widths, straightened = track_bends.straighten_jogs(line, line_widths, fits=fits)
            points, widths, removed = track_bends.cut_chain(points, widths, fits=fits, largest_only=largest_only)
        except ValueError as error:
            raise SystemExit(f"{self.name}: {net} on {self.board.GetLayerName(layer)}: {error}")
        if not removed and not straightened:
            return 0
        self._replace([mine[index] for index, _ in run], net, layer, points, widths)
        return len(removed) + straightened

    def finish(self):
        """Group and lock everything this router added."""
        group = self.pcbnew.PCB_GROUP(self.board)
        group.SetName(self.name)
        self.board.Add(group)
        for item in self.items:
            group.AddItem(item)
            item.SetLocked(True)
        group.SetLocked(True)
        return len(self.items)


def cut_bends(routers):
    """Cut the sharp corners of several routers' tracks (Router.cut_bends) and return how many were cut. A corner whose
    largest cut does not fit waits until no router's corner takes one, so a corner inside another router's corner
    gets the same cut whichever router ran first."""
    total = 0
    while True:
        cut = sum(router.cut_bends(shrink=False) for router in routers)
        total += cut
        if not cut:
            break
    return total + sum(router.cut_bends() for router in routers)


def delete_group(board, name):
    """Delete group `name` and everything in it (BOARD.Delete; see place_components.delete_group)."""
    for group in [group for group in board.Groups() if str(group.GetName()) == name]:
        group.SetLocked(False)
        for item in list(group.GetItems()):
            item.SetLocked(False)
            board.Delete(item)
        board.Delete(group)


def distance(first, second):
    return math.hypot(first[0] - second[0], first[1] - second[1])


def ring_points(centre, reach, step=0.5):
    """Candidate centres on rings round centre out to reach (mm), nearest first."""
    centres = [centre]
    for ring in range(1, int(reach / step) + 1):
        radius = ring * step
        count = max(8, int(2 * math.pi * radius / step))
        centres += [(centre[0] + radius * math.cos(2 * math.pi * index / count),
                     centre[1] + radius * math.sin(2 * math.pi * index / count)) for index in range(count)]
    return centres


def nearest_on_segment(point, start, end):
    """The point of segment start-end nearest point (document mm)."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    if dx == dy == 0:
        return start
    fraction = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy)))
    return (start[0] + fraction * dx, start[1] + fraction * dy)


def open_ground_ends(board):
    """(track, end) for each end of an L1 GND track that touches no other L1 GND copper (track, via or pad); zone fills
    are not counted."""
    import pcbnew
    tracks = [track for track in board.GetTracks() if str(track.GetNetname()) == "GND"]
    pads = [pad for footprint in board.GetFootprints() for pad in footprint.Pads()
            if str(pad.GetNetname()) == "GND" and pad.IsOnLayer(pcbnew.F_Cu)]

    def joined(point, track):
        return any(other is not track and other.IsOnLayer(pcbnew.F_Cu)
                   and other.GetEffectiveShape(pcbnew.F_Cu).Collide(point) for other in tracks) or \
            any(pad.GetEffectiveShape(pcbnew.F_Cu).Collide(point) for pad in pads)

    return [(track, end) for track in tracks if track.GetClass() == "PCB_TRACK" and track.GetLayer() == pcbnew.F_Cu
            for end in (track.GetStart(), track.GetEnd()) if not joined(pcbnew.VECTOR2I(end.x, end.y), track)]


FREEROUTING = pathlib.Path.home() / ".local/share/freerouting"
FREEROUTING_COMMAND = [str(FREEROUTING / "jdk-25.0.5.1+2-jre/bin/java"), "-jar", str(FREEROUTING / "freerouting-2.6.0.jar")]
ALL_COPPER = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")


def freeroute_joins(router, joins, layers=("F.Cu",), width=0.25, clearance=None, passes=15):
    """Route joins with Freerouting and add the result to the router's group.

    joins: [(net, [(designator, pad number), ...]), ...]; each becomes its own temporary net in a scratch DSN, every board
    net keeps its copper as fixed obstacles but loses its pins, and only `layers` are active. The wires come back on
    their real nets. Returns the joins Freerouting left unrouted. (Task 9 ruling: Freerouting for plain joins inside a
    group; the scripted waypoints stay for zones, buses, vias and guard rings.)"""
    import re
    clearance = clearance if clearance is not None else router.design("clearance")
    text = exported_design(router.board)
    start, end = text.index("  (network"), text.index("  (wiring")
    network = re.sub(r"\(pins [^)]*\)", "(pins)", text[start:end])
    names = []
    added = []
    for index, (net, pins) in enumerate(joins):
        name = f"JOIN_{index}"
        names.append(name)
        listed = " ".join(f'{designator}-"{number}"' if not str(number).isdigit() else f"{designator}-{number}"
                          for designator, number in pins)
        added.append(f"    (net {name}\n      (pins {listed})\n    )")
    added.append(f"    (class Joins {' '.join(names)}\n      (circuit\n        (use_via \"Via[0-3]_600:300_um\")\n"
                 f"      )\n      (rule\n        (width {width * 1000:g})\n        (clearance {clearance * 1000:g})\n"
                 f"      )\n    )")
    network = network.replace("    (class ", "\n".join(added) + "\n    (class ", 1)
    text = text[:start] + network + text[end:]
    text = with_layers_off(text, [layer for layer in ALL_COPPER if layer not in layers])
    wires, vias = session_items(run_freerouting(text, passes, timeout=900)[0])
    routed = set()
    for name, layer, line_width, points in wires:
        if name in names:
            router.track(joins[names.index(name)][0], layer_id(layer), points, line_width)
            routed.add(name)
    for name, point in vias:
        if name in names:
            router.via(joins[names.index(name)][0], point)
    return [joins[index] for index, name in enumerate(names) if name not in routed]


def layer_id(name):
    """pcbnew's layer id for a Specctra copper-layer name (F.Cu, In1.Cu, In2.Cu, B.Cu)."""
    import pcbnew
    return getattr(pcbnew, name.replace(".", "_"))


def exported_design(board):
    """The board as a Specctra design (KiCad's export), less the copper-free strip's keep-out: KiCad exports that rule
    area (it forbids fill only) as a track keep-out across the board's width on L1 and L4."""
    import re
    import tempfile
    import pcbnew
    with tempfile.TemporaryDirectory(prefix="gdh-dsn-") as scratch:
        dsn = pathlib.Path(scratch) / "board.dsn"
        pcbnew.ExportSpecctraDSN(board, str(dsn))
        text = dsn.read_text(encoding="utf-8")
    return re.sub(r"\n\s*\(keepout \"\" \(polygon (?:F|B)\.Cu 0 [^)]*\)\s*\)",
                  lambda found: "" if strip_keepout(found.group(0)) else found.group(0), text)


def with_layers_off(text, layers):
    """The Specctra design with Freerouting barred from routing on layers (vias still pass through them)."""
    off = " ".join(f"(layer_rule {layer} (active off))" for layer in layers)
    return text.replace("    (boundary", f"    (autoroute_settings {off})\n    (boundary", 1) if off else text


def freerouting_command(dsn, ses, passes, optimize, settings):
    """The command line for one Freerouting run: headless, on one thread, settings as "router.KEY=VALUE". The runs so far
    already used one thread (CPU time equal to wall time) and repeat exactly for one design; the flag pins that against
    another default [Task 10 ruling]."""
    return FREEROUTING_COMMAND + ["-de", str(dsn), "-do", str(ses), "-mp", str(passes), "--gui.enabled=false",
                                  f"--router.optimizer.enabled={'true' if optimize else 'false'}",
                                  "--router.autorouter.max_threads=1"] + [f"--{setting}" for setting in settings]


def run_freerouting(text, passes, optimize=False, timeout=1800, log=None, settings=()):
    """Freerouting 2.6.0, headless (no display variables, its GUI off), on a Specctra design. Its output goes to log (a
    path; a file in a temporary directory if None) as it runs; with a log path, the design and the session are kept
    beside it (.dsn, .ses). settings are more router settings, as "router.KEY=VALUE". Returns the parsed session and the unrouted count Freerouting last logged (None if it logged
    none)."""
    import os
    import re
    import subprocess
    import tempfile
    import s_expression
    with tempfile.TemporaryDirectory(prefix="gdh-freerouting-") as scratch:
        dsn = pathlib.Path(scratch) / "board.dsn"
        ses = pathlib.Path(scratch) / "board.ses"
        log = pathlib.Path(log) if log else pathlib.Path(scratch) / "freerouting.log"
        dsn.write_text(text, encoding="utf-8")
        environment = {key: value for key, value in os.environ.items() if key not in ("DISPLAY", "WAYLAND_DISPLAY")}
        with log.open("w", encoding="utf-8") as output:
            try:
                result = subprocess.run(freerouting_command(dsn, ses, passes, optimize, settings), stdout=output,
                                        stderr=subprocess.STDOUT, text=True, env=environment, timeout=timeout,
                                        check=False)
            except subprocess.TimeoutExpired:
                raise SystemExit(f"Freerouting ran past {timeout} s ({passes} passes); its output is in {log}")
        if not ses.exists():
            raise SystemExit(f"Freerouting wrote no session file (exit {result.returncode}); its output is in {log}")
        if log.parent != pathlib.Path(scratch):
            log.with_suffix(".dsn").write_text(text, encoding="utf-8")
            log.with_suffix(".ses").write_bytes(ses.read_bytes())
        counts = re.findall(r"\((\d+) unrouted", log.read_text(encoding="utf-8", errors="replace"))
        return s_expression.parse(ses.read_text(encoding="utf-8")), int(counts[-1]) if counts else None


def session_items(tree):
    """([(net, layer, width, points)], [(net, point)]): the wires and vias Freerouting added in a session, in document
    mm. The session repeats the design's fixed wiring, each wire and via marked (type protect); those are on the board
    already (a repeated via would be a second hole on the first), so they are left out."""
    resolution = 1.0
    wires, vias = [], []

    def millimetres(x, y):
        return design_sources.document_position(float(x) / resolution / 1000, -float(y) / resolution / 1000)

    def fixed(item):
        return any(isinstance(part, list) and part[:2] == ["type", "protect"] for part in item[1:])

    def walk(node):
        nonlocal resolution
        if not (isinstance(node, list) and node):
            return
        if node[0] == "resolution" and len(node) == 3:
            resolution = float(node[2])
        if node[0] == "net" and len(node) > 1:
            for item in node[2:]:
                if not (isinstance(item, list) and item) or fixed(item):
                    continue
                if item[0] == "wire":
                    path = next(part for part in item[1:] if isinstance(part, list) and part[0] == "path")
                    values = path[3:]
                    wires.append((str(node[1]), str(path[1]), float(path[2]) / resolution / 1000,
                                  [millimetres(values[index], values[index + 1]) for index in range(0, len(values) - 1, 2)]))
                if item[0] == "via":
                    vias.append((str(node[1]), millimetres(item[2], item[3])))
            return
        for child in node[1:]:
            walk(child)

    walk(tree)
    return wires, vias


def strip_keepout(entry):
    """True for an exported keep-out polygon as wide as the board: the copper-free strip. The polygon reads
    (polygon LAYER WIDTH x y x y ...)."""
    tokens = entry.split("polygon", 1)[1].replace(")", " ").split()
    numbers = [float(value) for value in tokens[2:]]
    xs = numbers[0::2]
    return bool(xs) and (max(xs) - min(xs)) / 1000 > 50


def designator(function_prefix):
    """The one designator whose connections.csv function starts with function_prefix."""
    found = {row["Designator"] for row in design_sources.read_connections()
             if row["Function"].startswith(function_prefix)}
    if len(found) != 1:
        raise SystemExit(f"function {function_prefix!r}: {sorted(found)}")
    return found.pop()


def rectangles_outline(rectangles):
    """The outline (document points) of the union of (left, right, bottom, top) rectangles; raises unless one piece."""
    import pcbnew
    shape = None
    for left, right, bottom, top in rectangles:
        piece = pcbnew.SHAPE_POLY_SET()
        piece.NewOutline()
        for x, y in ((left, top), (right, top), (right, bottom), (left, bottom)):
            vector = kicad_point(x, y)
            piece.Append(vector.x, vector.y)
        if shape is None:
            shape = piece
        else:
            shape.BooleanAdd(piece)
    if shape.OutlineCount() != 1:
        raise SystemExit("rectangles do not join into one outline")
    corners = shape.COutline(0)
    return [document_point(corners.CPoint(index)) for index in range(corners.PointCount())]


# ---------------------------------------------------------------- the groups (written in Task 9 Steps 2-5)

# mm from the MCU centre to the pour's left, right, bottom and top edges: "the package and its decoupling capacitors, out to
# about +-13 mm" (doc §8), stretched over the capacitor ring as placed; the top stays below the 3V3-hole bus
POUR_EXTENT = (14.5, 18.0, 14.5, 13.0)
BUS_DRAWN_WIDTH = 7.0  # mm: above the 5.5 mm design width, so a via passing through leaves the design width of copper
BUS_TOP = 26.9  # mm: the bus runs along the +y end below the rail group's pads (bottom edge 27.09)
BUS_RIGHT = 23.1  # mm: inboard of the R inner row's pads (x 23.28)
# mm from the output capacitor's 3V3 pad centre: below the pad, between it and the inductor's 3V3 pad (the regulator's
# output loop sits beside them, so the node cannot spread sideways); the nearer is 1.86 mm from the pad centre
REGULATOR_NODE_VIAS = ((-0.225, -1.85), (0.625, -1.85))
NODE_STUB_WIDTH = 0.6  # mm, each node via to the output capacitor's 3V3 pad
NODE_STUB_INSET = 0.15  # mm, how far inside the pad's edges a node stub ends
# the hole's fault current (5.5 A, doc §8) leaves the inductor straight into the bus: vias in a column left of the
# inductor's 3V3 pad, where L1 is empty, each with a stub into the pad. With the two vias at the output capacitor that is
# six 0.3 mm vias, about 0.9 A each; 1.1 mm apart, so the L2 GND plane keeps a web between their clearances
INDUCTOR_VIA_COUNT = 4
INDUCTOR_VIA_PITCH = 1.1  # mm
INDUCTOR_VIA_OFFSET = 0.6  # mm, via centre left of the inductor pad's edge
INDUCTOR_VIA_INSET = 0.6  # mm, the column's ends inside the pad's bottom and top edges
NODE_BLOCK_PIN_GAP = 0.9  # mm, the node's widening stops this short of the regulator's pins (the ORED zone and PG via)
POUR_NAME, BUS_NAME = "3V3 pour", "3V3 hole bus"
NECK_FROM_CENTRE = 10.5  # mm left of the MCU centre: inside the pour, right of the RESET branch's climb


def pour_box(router):
    """(left, right, bottom, top) of the 3V3 pour in document mm: POUR_EXTENT about the microcontroller's centre."""
    centre = document_point(router.footprints[design_sources.microcontroller_designator()].GetPosition())
    return (centre[0] - POUR_EXTENT[0], centre[0] + POUR_EXTENT[1],
            centre[1] - POUR_EXTENT[2], centre[1] + POUR_EXTENT[3])


def route_3v3_pour_neck_and_hole_bus(router):
    """Footprint doc §8 "3V3 pour": the pour on L3 over the MCU; the 3V3-hole bus on L3 from the regulator's output
    capacitor along the +y end and down the R side into R outer 17 through both neighbouring gaps; one neck from the
    regulator node into the pour's top edge."""
    pcbnew = router.pcbnew
    microcontroller = router.footprints[design_sources.microcontroller_designator()]
    centre = document_point(microcontroller.GetPosition())
    left, right, bottom, top = pour_box(router)
    router.zone("3V3", pcbnew.In2_Cu, [(left, top), (right, top), (right, bottom), (left, bottom)], priority=1,
                name=POUR_NAME)
    output_capacitor = designator("Regulator output capacitor")
    pad = router.pads_on(output_capacitor, "3V3")[0]
    x0, y0 = router.at(pad)
    pad_left, pad_right, pad_bottom, _ = pad_box(pad)
    vias = [(x0 + dx, y0 + dy) for dx, dy in REGULATOR_NODE_VIAS]
    for via in vias:
        router.via("3V3", via)
        landing = (min(max(via[0], pad_left + NODE_STUB_INSET), pad_right - NODE_STUB_INSET), pad_bottom + 2 * NODE_STUB_INSET)
        router.track("3V3", pcbnew.F_Cu, [via, landing], NODE_STUB_WIDTH)
    inductor_pad = router.pads_on(designator("Regulator inductor"), "3V3")[0]
    inductor_left, _, inductor_bottom, inductor_top = pad_box(inductor_pad)
    inductor_vias = [(inductor_left - INDUCTOR_VIA_OFFSET, inductor_bottom + INDUCTOR_VIA_INSET + index * INDUCTOR_VIA_PITCH)
                     for index in range(INDUCTOR_VIA_COUNT)]
    if inductor_vias[-1][1] > inductor_top - INDUCTOR_VIA_INSET + 0.01:
        raise SystemExit(f"the inductor's 3V3 pad is too short for {INDUCTOR_VIA_COUNT} vias {INDUCTOR_VIA_PITCH} mm apart")
    for via in inductor_vias:
        router.via("3V3", via)
        router.track("3V3", pcbnew.F_Cu, [via, (inductor_left + 2 * NODE_STUB_INSET, via[1])], NODE_STUB_WIDTH)
    regulator_pins = min(pad_box(regulator_pad)[0] for regulator_pad in router.footprints[designator("TPS62903-Q1 buck regulator")].Pads())
    hole = router.pad(design_sources.MODULE_HOLES_REFERENCE, "R-outer-17")
    hole_x, hole_y = router.at(hole)
    inner_low = router.at(router.pad(design_sources.MODULE_HOLES_REFERENCE, "R-inner-16"))[1]
    inner_high = router.at(router.pad(design_sources.MODULE_HOLES_REFERENCE, "R-inner-18"))[1]
    via_radius = router.design("default via diameter") / 2
    node_left = min(via[0] for via in vias + inductor_vias) - via_radius - 0.15
    band_bottom = BUS_TOP - BUS_DRAWN_WIDTH
    rectangles = [
        (node_left, max(via[0] for via in vias) + via_radius + 0.2, band_bottom,
         max(via[1] for via in vias) + via_radius + 0.1),                   # up to the regulator node's vias
        (node_left, regulator_pins - NODE_BLOCK_PIN_GAP, band_bottom,
         min(via[1] for via in vias) - 2 * via_radius - 0.1),                # widened below them, under the inductor
        (node_left, BUS_RIGHT, band_bottom, BUS_TOP),                       # along the +y end
        (BUS_RIGHT - BUS_DRAWN_WIDTH, BUS_RIGHT, inner_low - 0.4, BUS_TOP),  # down the R side
        (BUS_RIGHT - 0.01, hole_x + 0.9, inner_low, inner_high),            # into R outer 17 past R inner 16-18
    ]
    router.zone("3V3", pcbnew.In2_Cu, rectangles_outline(rectangles), priority=2, name=BUS_NAME, thermal=False)
    neck_width = router.design("3V3 neck width")
    # the neck leaves the bus band near its regulator end and drops straight into the pour's top edge, right of the RESET
    # branch's climb at the pour's left side (doc §8: "anywhere to the right of the RESET branch")
    neck_x = centre[0] - NECK_FROM_CENTRE
    router.track("3V3", pcbnew.In2_Cu, [(neck_x, band_bottom + 0.5), (neck_x, top - 0.6)], neck_width)


STUB_WIDTH = 0.25  # mm, pad to via (onto a 0.3 mm pad: the pad-escape allowance)
DECOUPLING_WIDTH = 0.3  # mm, pin to capacitor: the pin's pad width, clear of the neighbouring pins at 0.5 mm pitch
OWN_FUNCTION_CAPACITORS = ("VDDSMPS", "VDDA", "VREF+")  # routed with the SMPS and the analog groups


def inward(centre, pad_point, depth):
    """The point `depth` mm from pad_point toward the package centre, along the pad row's normal."""
    dx, dy = pad_point[0] - centre[0], pad_point[1] - centre[1]
    if abs(dx) > abs(dy):  # a negative depth points outward (math.copysign would drop its sign)
        return (pad_point[0] - depth * (1 if dx > 0 else -1), pad_point[1])
    return (pad_point[0], pad_point[1] - depth * (1 if dy > 0 else -1))


def outward(centre, pad_point, distance):
    return inward(centre, pad_point, -distance)


def distance_to_segment(point, start, end):
    """Distance (mm) from a point to the segment start-end."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dx * dx + dy * dy
    if length == 0:
        return math.dist(point, start)
    share = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length))
    return math.dist(point, (start[0] + share * dx, start[1] + share * dy))


def segment_gap(first_start, first_end, second_start, second_end):
    """Least distance (mm) between two segments."""
    dx, dy = first_end[0] - first_start[0], first_end[1] - first_start[1]
    ex, ey = second_end[0] - second_start[0], second_end[1] - second_start[1]
    denominator = dx * ey - dy * ex
    if denominator:
        along_first = ((second_start[0] - first_start[0]) * ey - (second_start[1] - first_start[1]) * ex) / denominator
        along_second = ((second_start[0] - first_start[0]) * dy - (second_start[1] - first_start[1]) * dx) / denominator
        if 0 <= along_first <= 1 and 0 <= along_second <= 1:
            return 0.0
    return min(distance_to_segment(first_start, second_start, second_end),
               distance_to_segment(first_end, second_start, second_end),
               distance_to_segment(second_start, first_start, first_end),
               distance_to_segment(second_end, first_start, first_end))


def pad_half_length(pad):
    return max(pad.GetSize().x, pad.GetSize().y) / 2e6


def inward_via(router, centre, microcontroller, pin_pad, inside=None, offsets=(0.0, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75,
                                                                        1.0, -1.0), deepest=3.0, at=None):
    """A via for the pin's own net under the package body, inward of the pin: the nearest spot (by depth, then by the
    sideways offsets in the order given) where the via fits (the MCU's courtyard ignored) and the stub from the pad's inner
    end to it clears other nets; given `at`, that point only. Draws the stub and the via; returns the via point or
    None."""
    net = str(pin_pad.GetNetname())
    start = router.at(pin_pad)
    half = pad_half_length(pin_pad)
    inner_end = inward(centre, start, half)
    if at is not None:
        if not (router.via_fits(at, net, inside=inside, ignore_courtyards=(microcontroller,))
                and router.stub_fits(inner_end, at, net, STUB_WIDTH)):
            return None
        router.track(net, router.pcbnew.F_Cu, [start, inner_end, at], STUB_WIDTH)
        router.via(net, at)
        return at
    along = (inner_end[0] - start[0], inner_end[1] - start[1])
    sideways = (-along[1] / half, along[0] / half)  # unit vector along the pad row
    radius = router.design("default via diameter") / 2
    first = half + router.design("clearance") + radius
    for step in range(int((deepest - first) / 0.05) + 1):
        for offset in offsets:
            point = inward(centre, start, first + step * 0.05)
            point = (point[0] + offset * sideways[0], point[1] + offset * sideways[1])
            if router.via_fits(point, net, inside=inside, ignore_courtyards=(microcontroller,)) \
                    and router.stub_fits(inner_end, point, net, STUB_WIDTH):
                router.track(net, router.pcbnew.F_Cu, [start, inner_end, point], STUB_WIDTH)
                router.via(net, point)
                return point
    return None


def via_under_body(router, centre, microcontroller, pin_pad, pour):
    """Fallback when a capacitor's supply pad has no via spot inside the pour (its column is full): the pin's own via,
    under the package body, inward of the pin, inside the pour. True if drawn."""
    return inward_via(router, centre, microcontroller, pin_pad, inside=pour.Outline()) is not None


def l1_tracks(router, net):
    pcbnew = router.pcbnew
    return [item for item in router.board.GetTracks() if str(item.GetNetname()) == net
            and item.GetClass() in ("PCB_TRACK", "PCB_ARC") and item.GetLayer() == pcbnew.F_Cu]


def touching_on_l1(router, start, through):
    """The items of `through` (L1 tracks, vias and pads) joined to the pad `start` by copper that touches on L1, each
    one reached being walked on from. Returns their UUIDs."""
    pcbnew = router.pcbnew
    reached, frontier = set(), [start.GetEffectiveShape(pcbnew.F_Cu)]
    while frontier:
        shape = frontier.pop()
        for item in through:
            key = item.m_Uuid.AsString()
            if key not in reached and item.GetEffectiveShape(pcbnew.F_Cu).Collide(shape):
                reached.add(key)
                frontier.append(item.GetEffectiveShape(pcbnew.F_Cu))
    return reached


def joined_on_l1(router, net, pins):
    """True when the pads (designator, number) are already joined by L1 tracks of their net (another group drew it)."""
    first, *others = [router.pad(designator, number) for designator, number in pins]
    reached = touching_on_l1(router, first, l1_tracks(router, net) + others)
    return all(pad.m_Uuid.AsString() in reached for pad in others)


def reaches_via_on_l1(router, pad):
    """True when the pad already joins a via of its net through L1 tracks and pads of that net (another group drew
    them): route_decoupling_and_ground_vias gives such a supply pad no via of its own."""
    pcbnew = router.pcbnew
    net = str(pad.GetNetname())
    vias = [item for item in router.board.GetTracks() if str(item.GetNetname()) == net and item.GetClass() == "PCB_VIA"
            and item.IsOnLayer(pcbnew.F_Cu)]
    pads = [other for footprint in router.board.GetFootprints() for other in footprint.Pads()
            if str(other.GetNetname()) == net and other.IsOnLayer(pcbnew.F_Cu)
            and other.m_Uuid.AsString() != pad.m_Uuid.AsString()]
    reached = touching_on_l1(router, pad, l1_tracks(router, net) + pads + vias)
    return any(via.m_Uuid.AsString() in reached for via in vias)


def merge_neighbouring_pins(by_pin):
    """One join per run of consecutive pin numbers on one net (pins 90-92 are all 3V3: kept apart, one pin's join had to
    go round the others' copper). by_pin: {(net, pin number): [pins]} -> [(net, pins)]."""
    joins = []
    for (net, number), pins in sorted(by_pin.items(), key=lambda item: int(item[0][1])):
        if joins and joins[-1][0] == net and int(number) - joins[-1][2] == 1:
            joins[-1][1].extend(pins)
            joins[-1][2] = int(number)
        else:
            joins.append([net, list(pins), int(number)])
    return [(net, pins) for net, pins, _ in joins]


def straight_join(router, centre, net, pins):
    """Join an MCU pin to one pad by two straight segments (out of the pin along its row's normal, then to the pad) when
    both clear every other net; True if drawn."""
    (package, number), (other, other_number) = pins
    pin_pad = router.pad(package, number)
    start = router.at(pin_pad)
    tip = outward(centre, start, pad_half_length(pin_pad) + 0.4)
    end = router.at(router.pad(other, other_number))
    if router.stub_fits(start, tip, net, DECOUPLING_WIDTH) and router.stub_fits(tip, end, net, DECOUPLING_WIDTH):
        router.track(net, router.pcbnew.F_Cu, [start, tip, end], DECOUPLING_WIDTH)
        return True
    return False


# VSS pins whose via goes in after the capacitors' vias: pin 33, so VDD pin 32 takes the spot under the body first. Its
# capacitor C6 has no via spot of its own (the VSSA track through its pad gap, C5's GND pad 0.6 mm above, the HSE guard's
# corner via to the west), and pin 33's via, drawn first, left pin 32's stub no room between it and the PC3_C lane
# [Task 10 ruling]
LATE_VSS_PINS = ("33",)
SHARED_GROUND_REACH = 2.0  # mm: how far a capacitor's GND pad with no via spot looks for a neighbour's GND pad


def shared_ground(router, ground_pad, served):
    """A capacitor's GND pad with no via spot of its own, joined on L1 by a straight stub to the nearest GND pad of a
    neighbouring capacitor that has its via (served: those pads' points), within SHARED_GROUND_REACH. Draws the stub;
    returns the neighbour's pad point or None."""
    start = router.at(ground_pad)
    for target in sorted(served, key=lambda point: distance(start, point)):
        if 0 < distance(start, target) <= SHARED_GROUND_REACH and router.stub_fits(start, target, "GND", STUB_WIDTH):
            router.track("GND", router.pcbnew.F_Cu, [start, target], STUB_WIDTH)
            return target
    return None


# Vias the escape stage's lanes need in one place (document mm) [Task 10 rulings]. With R5 off the top row, the nearest
# free spot for C20's GND via is (-2.19, 2.25), on PB8's escape via north of pin 136; at (-2.9, 3.32) BOOT0's L4 lane
# passes it. C19 stands on end at pins 129/128: its GND via goes west of its GND pad, between PB4's neck and PG14's
# stub, south of the L1 lanes west at y 4.7..5.9, 0.235 mm into C19's own courtyard. Pin 141's GND via stands 0.09 mm
# west and 0.06 mm up from the search's first spot, so pin 140's CORE stub runs straight down its own column and PE1's
# escape via fits west of the stub
CAPACITOR_VIA_POINTS = {("C20", "GND"): (-2.9, 3.32), ("C19", "GND"): (0.7, 3.78)}
VSS_VIA_POINTS = {"141": (-4.8, -0.63)}
# capacitors whose supply pad reaches the 3V3 pour through the pin's own via under the body, not a via beside the pad:
# beside C19 it would sit on the PB5/PB4 necks [Task 10 ruling]
SUPPLY_VIA_UNDER_BODY = ("C19",)
# GND vias under the bodies of the SMPS capacitors that have no free spot by search, as offsets (mm) from the part's
# centre [owner decision 1 (c), 2026-12-10]. The far input capacitor: PF9 and PF10 cross under it on L4 1.4 mm apart and
# the reset branch climbs on L3 beside its GND pad; its via stands between the two lanes, east of the climb. The upper
# output capacitor: at its centre, as before
# The GND vias of the switching supply's 1210 capacitors that stand one column out [owner decision 1 (c), 2026-12-10]:
# (the part the spot is measured from, the spot in mm from that part's centre, the parts whose GND pads take a stub to
# it). Each spot lies where the escape stage's L4 lanes pass clear of a via: C22's and C24's under their bodies, and
# C25's in the gap between the two output capacitors' rows, under C24's GND pad, east of the ADC lanes that run below
# C25's own GND pad
SMPS_GROUND_VIAS = (("C22", (-0.4, 0.325), ("C22",)),
                    ("C24", (0.0, 0.0), ("C24",)),
                    ("C25", (0.275, 1.64), ("C25", "C24")))
# Vias under the package body laid with the SMPS group (document mm) [owner decision 1 (c), 2026-12-10]: VDD pin 13's
# (its capacitor has no via spot beside it: the LSE lane above, the switch node below), VSSSMPS's and VFBSMPS's. The
# first layout joined pins 13 and 16 by a 3V3 bridge here and these three vias stood on it or beside it; the at-pin
# vias of the pins either side and the escape stage's lanes were laid around the three spots, which the vias keep
SMPS_RING_VIAS = {"13": (-6.225, -7.16), "14": (-6.825, -7.91), "17": (-6.425, -9.41)}


def capacitor_pad_via(router, capacitor, net, pad, **search):
    """The via spot for a capacitor's pad: CAPACITOR_VIA_POINTS's point where the table names the pad (None when it does
    not fit, with its stub from the pad; the capacitor's own courtyard may take it, a tented via beside its own pad),
    else the nearest free spot (router.free_via, with the search's keyword arguments). Lays nothing."""
    point = CAPACITOR_VIA_POINTS.get((capacitor, net))
    if point is None:
        return router.free_via(router.at(pad), net, stub_from=router.at(pad), **search)
    fits = router.via_fits(point, net, ignore_courtyards=(capacitor,)) \
        and router.stub_fits(router.at(pad), point, net, STUB_WIDTH)
    return point if fits else None


def route_decoupling_and_ground_vias(router):
    """Blocks doc §4 B1, B2, B5 (VCAP), B9, B10, B12: each VSS pin through its own via to L2, inside the pad ring; each
    capacitor at the pin joined to its pin on L1, its GND pad through a via to L2 (or, where no via fits, to a
    neighbouring capacitor's GND pad and its via; see shared_ground) and, on 3V3, its supply pad through a via to the L3
    pour."""
    pcbnew = router.pcbnew
    microcontroller = design_sources.microcontroller_designator()
    centre = document_point(router.footprints[microcontroller].GetPosition())
    missing = []
    vss_pins = [row["Pin number"] for row in design_sources.read_connections()
                if row["Designator"] == microcontroller and row["Pin name"] == "VSS"]

    def vss_via(number):
        if inward_via(router, centre, microcontroller, router.pad(microcontroller, number),
                      at=VSS_VIA_POINTS.get(number)) is None:
            missing.append(f"VSS pin {number}")

    for number in vss_pins:
        if number not in LATE_VSS_PINS:
            vss_via(number)
    pour = next(zone for zone in router.board.Zones() if str(zone.GetZoneName()) == POUR_NAME)
    capacitors = [(capacitor, number) for capacitor, (pin_name, number) in sorted(design_sources.at_pin_capacitors().items())
                  if pin_name not in OWN_FUNCTION_CAPACITORS]
    by_pin = {}
    for capacitor, number in capacitors:  # capacitors on one pin share one join (VBAT has two)
        net = str(router.pad(microcontroller, number).GetNetname())
        by_pin.setdefault((net, number), [(microcontroller, number)]).append(
            (capacitor, str(router.pads_on(capacitor, net)[0].GetNumber())))
    joins = [(net, pins) for net, pins in merge_neighbouring_pins(by_pin) if not joined_on_l1(router, net, pins)]
    # a supply pad that another group has already joined to a via of its net (pin 19's capacitor, on the SMPS input
    # capacitor's pad) gets no via here
    fed = {capacitor for capacitor, number in capacitors
           if reaches_via_on_l1(router, router.pads_on(capacitor, str(router.pad(microcontroller, number).GetNetname()))[0])}
    unrouted = freeroute_joins(router, joins, layers=("F.Cu",), width=DECOUPLING_WIDTH)
    passives = tuple(designator for designator in router.footprints
                     if designator != microcontroller and not designator.startswith("Y"))
    served, unserved = [], []
    for capacitor, number in capacitors:
        pin_pad = router.pad(microcontroller, number)
        net = str(pin_pad.GetNetname())
        supply_pad = router.pads_on(capacitor, net)[0]
        ground_pad = router.pads_on(capacitor, "GND")[0]
        ground = capacitor_pad_via(router, capacitor, "GND", ground_pad)
        pinned = (capacitor, "GND") in CAPACITOR_VIA_POINTS
        if ground is None and not pinned:  # the left column is full: a neighbouring passive's courtyard, never the
            # MCU's or a crystal's
            ground = capacitor_pad_via(router, capacitor, "GND", ground_pad, start=0.5, ignore_courtyards=passives)
        if ground is None and pinned:
            missing.append(f"{capacitor} GND at {CAPACITOR_VIA_POINTS[(capacitor, 'GND')]}")
        elif ground is None:
            unserved.append((capacitor, ground_pad))
        else:
            router.track("GND", pcbnew.F_Cu, [router.at(ground_pad), ground], STUB_WIDTH)
            router.via("GND", ground)
            served.append(router.at(ground_pad))
        if net == "3V3" and capacitor not in fed:
            supply = None if capacitor in SUPPLY_VIA_UNDER_BODY else \
                router.free_via(router.at(supply_pad), "3V3", inside=pour.Outline(), stop=4.5,
                                stub_from=router.at(supply_pad))
            if supply is not None:
                router.track("3V3", pcbnew.F_Cu, [router.at(supply_pad), supply], STUB_WIDTH)
                router.via("3V3", supply)
            elif not via_under_body(router, centre, microcontroller, pin_pad, pour):
                # no spot under the body clear of the left row's signal lanes: under a neighbouring passive's courtyard
                # beside the capacitor, as for GND above
                supply = router.free_via(router.at(supply_pad), "3V3", inside=pour.Outline(), start=0.5, stop=4.5,
                                         stub_from=router.at(supply_pad), ignore_courtyards=passives)
                if supply is None:
                    missing.append(f"{capacitor} 3V3")
                else:
                    router.track("3V3", pcbnew.F_Cu, [router.at(supply_pad), supply], STUB_WIDTH)
                    router.via("3V3", supply)
    for capacitor, ground_pad in unserved:
        if shared_ground(router, ground_pad, served) is None:
            missing.append(f"{capacitor} GND")
    for number in vss_pins:
        if number in LATE_VSS_PINS:
            vss_via(number)
    still = []
    for net, pins in unrouted:  # a pin and one capacitor: try the straight path out of the pin, then to the pad
        if len(pins) != 2 or not straight_join(router, centre, net, pins):
            still.append((net, pins))
    if missing or still:
        print(f"route_decoupling_and_ground_vias: no via spot for {missing}; unrouted joins {still}")


CORE_WIDTH = 0.3  # mm, the Core supply class width (fabrication-rules.csv)
CHANNEL_WIDTH = 0.25  # mm, a track in a 0.6 mm channel between two pads (0.175 mm clearance each side)
BRIDGE_WIDTH = 0.8  # mm, pad to pad across the 0.59 mm gap of two 1210 capacitors on one net
NARROW_BRIDGE_WIDTH = 0.5  # mm, pad to pad where the two pads overlap by 0.5 to 0.8 mm (the inductor's pads)
VIA_STUB_WIDTH = 0.4  # mm, a supply pad to the via beside it: the Supply class width
SWITCH_PIN = "15"
PAD_INSET = 0.3  # mm inside a pad's edge: where a track that joins the pad ends
SUPPLY_KNEE = 0.5  # mm, the 45 degree turn of pin 19's track inside the input capacitor's pad
VIA_PITCH = 0.8  # mm between two vias of one net: the 0.3 mm drill and the 0.5 mm hole-to-hole gap


def pad_box(pad):
    """(left, right, bottom, top) of a pad in document mm."""
    box = pad.GetBoundingBox()
    left, top = document_point(box.GetOrigin())
    right, bottom = document_point(box.GetEnd())
    return (min(left, right), max(left, right), min(top, bottom), max(top, bottom))


def shared_span(first, second):
    """(low, high) of the stretch two (low, high) ranges share; high below low when they share none."""
    return (max(first[0], second[0]), min(first[1], second[1]))


def pad_stub(box, point, inset):
    """The points of a track from inside a pad (its box: left, right, bottom, top) to a point outside it: from the pad's
    spot nearest the point, `inset` mm inside the pad's edges, straight to the point where the two lie in one row or
    column, and otherwise one 45 degree leg first and the rest straight. A point inside the inset box is its own stub."""
    start = (min(max(point[0], box[0] + inset), box[1] - inset), min(max(point[1], box[2] + inset), box[3] - inset))
    across, up = point[0] - start[0], point[1] - start[1]
    diagonal = min(abs(across), abs(up))
    knee = (start[0] + math.copysign(diagonal, across), start[1] + math.copysign(diagonal, up))
    points = [start]
    for spot in (knee, tuple(point)):
        if distance(spot, points[-1]) > 1e-9:
            points.append(spot)
    return points


def route_microcontroller_switching_supply(router):
    """Blocks doc §4 B3-B6 and footprint doc §8 SMPS row, as placed since owner decision 1 (c) of 2026-12-10: one input
    capacitor lies in the first column with its 3V3 pad in front of pins 16 to 19, and the inductor stands one column out.
    - VDDSMPS (pin 16) and VDD pin 19 each run straight into that 3V3 pad; pin 19's track runs on through the pad to its
      own 100 nF below. The pad takes 3V3 from the L3 pour, and its GND pad reaches L2, through vias under the
      capacitor's body. The second input capacitor stands one column out and one row down: an L1 track from the gap
      between the first one's 3V3 pad and the 100 nF feeds it, below the first one's GND pad;
    - the switch node: pin 15 straight out along its own row, between pin 13's capacitor and the input capacitor, into
      the inductor's inner pad; the 220 pF snubber's pad stands above that pad, bridged to it; all on L1, no via;
    - VCORE: the inductor's outer pad bridged straight to each output capacitor's pad. A via between the pads takes it to
      L4, which runs along pin 17's row to VFBSMPS's via under the package body;
    - VSSSMPS (pin 14): its own GND via under the body. Each capacitor's GND pad has a via of its own beside it, under
      its body or in the gap to the next row, where the reset branch's L3 climb and the escape stage's L4 lanes leave
      room (SMPS_GROUND_VIAS).
    Pin 13's capacitor shares the first column: it is joined here too, before the switch node passes below it, and pin 13
    takes its via to the L3 pour under the body (SMPS_RING_VIAS)."""
    pcbnew = router.pcbnew
    node = "CORE_SUPPLY_SWITCH_NODE"
    microcontroller = design_sources.microcontroller_designator()
    centre = document_point(router.footprints[microcontroller].GetPosition())
    pin = {number: router.pad(microcontroller, number) for number in ("13", "14", SWITCH_PIN, "16", "17", "19")}
    at = {number: router.at(pad) for number, pad in pin.items()}
    rows = {row["Designator"]: row for row in design_sources.read_connections()}
    inductor = next(designator for designator in router.footprints if designator.startswith("L")
                    and rows.get(designator, {}).get("Block") == "MCU core supply")
    switch_pad = router.pads_on(inductor, node)[0]
    output_pad = router.pads_on(inductor, "CORE_SUPPLY")[0]
    capacitors = design_sources.at_pin_capacitors()
    near_input, *far_inputs = sorted((designator for designator, (name, _) in capacitors.items() if name == "VDDSMPS"),
                                     key=lambda designator: distance(router.at(router.pads_on(designator, "3V3")[0]), at["16"]))
    pin13_capacitor = next(designator for designator, (_, number) in capacitors.items() if number == "13")
    pin19_capacitor = next(designator for designator, (_, number) in capacitors.items() if number == "19")
    output_capacitors = sorted(designator for designator, row in rows.items() if row["Block"] == "MCU core supply"
                               and designator.startswith("C") and designator not in capacitors
                               and router.pads_on(designator, "CORE_SUPPLY"))
    snubber = next(designator for designator, row in rows.items() if row["Block"] == "MCU core supply"
                   and designator.startswith("C") and router.pads_on(designator, node))
    clearance = router.design("clearance")
    radius = router.design("default via diameter") / 2
    off_pad = router.design("default via drill") / 2 + router.design("soldermask web")  # a via's centre off a pad's edge
    missing = []

    def lay(net, points, width, layer=pcbnew.F_Cu):
        if not all(router.stub_fits(start, end, net, width, layer=layer) for start, end in zip(points, points[1:])):
            missing.append(f"room for {net} through {points}")
        router.track(net, layer, points, width)

    def via(net, point, pads, **fit):
        """A via of net at point with a stub (pad_stub) from each of pads, if all of it fits; True if drawn."""
        stubs = [pad_stub(pad_box(pad), point, PAD_INSET) for pad in pads]
        if not router.via_fits(point, net, **fit) or not all(
                router.stub_fits(start, end, net, VIA_STUB_WIDTH) for stub in stubs for start, end in zip(stub, stub[1:])):
            return False
        for stub in stubs:
            router.track(net, pcbnew.F_Cu, stub, VIA_STUB_WIDTH)
        router.via(net, point)
        return True

    # 3V3: pins 16 and 19 into the near input capacitor's pad; pin 19 on to its own capacitor; pin 13 to its own
    near_supply, near_ground = router.pads_on(near_input, "3V3")[0], router.pads_on(near_input, "GND")[0]
    supply_box, ground_box = pad_box(near_supply), pad_box(near_ground)
    lay("3V3", [at["16"], (supply_box[1] - PAD_INSET, at["16"][1])], CORE_WIDTH)
    small_supply = router.pads_on(pin19_capacitor, "3V3")[0]
    small = router.at(small_supply)
    lay("3V3", [at["19"], (small[0] + SUPPLY_KNEE, at["19"][1]), (small[0], at["19"][1] - SUPPLY_KNEE), small], CORE_WIDTH)
    lay("3V3", [at["13"], router.at(router.pads_on(pin13_capacitor, "3V3")[0])], CORE_WIDTH)
    # the far input capacitor: a tee off pin 19's track in the gap between the two pads, straight into its 3V3 pad
    gap_y = (supply_box[2] + pad_box(small_supply)[3]) / 2
    for designator in far_inputs:
        lay("3V3", [(small[0], gap_y), (router.at(router.pads_on(designator, "3V3")[0])[0], gap_y)], CHANNEL_WIDTH)

    # the switch node: pin 15 along its own row into the inductor's inner pad; the snubber's pad bridged to that pad
    switch_box = pad_box(switch_pad)
    lay(node, [at[SWITCH_PIN], (router.at(switch_pad)[0], at[SWITCH_PIN][1])], CORE_WIDTH)
    snubber_pad, snubber_ground = router.pads_on(snubber, node)[0], router.pads_on(snubber, "GND")[0]
    span = shared_span(switch_box[:2], pad_box(snubber_pad)[:2])
    if span[1] - span[0] < NARROW_BRIDGE_WIDTH:
        missing.append(f"a {NARROW_BRIDGE_WIDTH} mm overlap of the inductor's switch pad and the snubber's")
    bridge_x = (span[0] + span[1]) / 2
    lay(node, [(bridge_x, at[SWITCH_PIN][1]), (bridge_x, router.at(snubber_pad)[1])], NARROW_BRIDGE_WIDTH)

    # pin 13, VSSSMPS and VFBSMPS: each its own via under the body (SMPS_RING_VIAS); VCORE on L4 along pin 17's row
    pour = next(zone for zone in router.board.Zones() if str(zone.GetZoneName()) == POUR_NAME)
    ring = {number: inward_via(router, centre, microcontroller, pin[number], at=point,
                               inside=pour.Outline() if number == "13" else None)
            for number, point in SMPS_RING_VIAS.items()}
    missing += [f"pin {number}'s via under the body at {SMPS_RING_VIAS[number]}" for number, point in ring.items()
                if point is None]
    feedback = ring["17"]
    output_box = pad_box(output_pad)
    output = router.at(output_pad)
    landing = None
    for designator in output_capacitors:
        box = pad_box(router.pads_on(designator, "CORE_SUPPLY")[0])
        span = shared_span(output_box[2:], box[2:])
        on_row = feedback is not None and span[0] <= feedback[1] <= span[1]  # pin 17's row lies in both pads
        bridge_y = feedback[1] if on_row else (span[0] + span[1]) / 2
        if span[1] - span[0] < NARROW_BRIDGE_WIDTH:
            missing.append(f"a {NARROW_BRIDGE_WIDTH} mm overlap of the inductor's output pad and {designator}'s")
        nearer_edge = box[1] if box[1] < output_box[0] else box[0]  # the capacitor pad's edge that faces the inductor
        inside = nearer_edge - PAD_INSET if box[1] < output_box[0] else nearer_edge + PAD_INSET
        lay("CORE_SUPPLY", [(output[0], bridge_y), (inside, bridge_y)], NARROW_BRIDGE_WIDTH)
        if on_row:  # the via to L4 stands on this bridge, between the two pads
            landing = ((output_box[0] + nearer_edge) / 2, bridge_y)
    if feedback is None or landing is None or not router.via_fits(landing, "CORE_SUPPLY") \
            or not router.stub_fits(feedback, landing, "CORE_SUPPLY", CORE_WIDTH, layer=pcbnew.B_Cu):
        missing.append("VFBSMPS's L4 run from its via to the output capacitors")
    else:
        router.via("CORE_SUPPLY", landing)
        router.track("CORE_SUPPLY", pcbnew.B_Cu, [feedback, landing], CORE_WIDTH)

    # the near input capacitor's vias, under its body: 3V3 to the L3 pour beside its 3V3 pad, GND to L2 beside its GND
    # pad, in rows from just below VCORE's L4 run downward
    supply_x, ground_x = supply_box[0] - off_pad - 0.05, ground_box[1] + off_pad + 0.05
    row_y, drawn = at["17"][1] - (radius + clearance + CORE_WIDTH / 2 + 0.05), 0
    while row_y > supply_box[2] + VIA_STUB_WIDTH / 2 and drawn < 2:
        fits = router.via_fits((supply_x, row_y), "3V3", inside=pour.Outline(), ignore_courtyards=(near_input,)) \
            and router.via_fits((ground_x, row_y), "GND", ignore_courtyards=(near_input,))
        if fits and via("3V3", (supply_x, row_y), [near_supply], inside=pour.Outline(), ignore_courtyards=(near_input,)) \
                and via("GND", (ground_x, row_y), [near_ground], ignore_courtyards=(near_input,)):
            drawn += 1
            row_y -= VIA_PITCH
        else:
            row_y -= 0.05
    if not drawn:
        missing.append(f"{near_input}'s 3V3 and GND vias under its body")

    # the other capacitors' GND pads: each its own via where SMPS_GROUND_VIAS names the spot, so that none returns
    # through a neighbour's pad; the snubber's via between its pad and the reset climb
    for designator, offset, joined in SMPS_GROUND_VIAS:
        body = document_point(router.footprints[designator].GetPosition())
        point = (body[0] + offset[0], body[1] + offset[1])
        if not via("GND", point, [router.pads_on(member, "GND")[0] for member in joined], ignore_courtyards=joined):
            missing.append(f"{designator} GND via at ({point[0]:.2f}, {point[1]:.2f})")
    lane = VIA_FREE_LANES["NRST reset climb"]
    snubber_box = pad_box(snubber_ground)
    point = ((lane[1] + radius + clearance + snubber_box[0] - off_pad) / 2, router.at(snubber_ground)[1])
    if not via("GND", point, [snubber_ground], ignore_courtyards=(snubber,)):
        missing.append(f"snubber GND via at ({point[0]:.2f}, {point[1]:.2f})")
    if missing:
        print(f"route_microcontroller_switching_supply: missing {missing}")


GUARD_WIDTH = 0.2  # mm, the crystal guard track
NARROW_GUARD_WIDTH = 0.15  # mm, the board minimum track: the LSE guard's bottom side, between OUT and the SMPS pads
FIT_MARGIN = 0.003  # mm added to every computed clearance, so rounding never lands a track exactly on the limit
GUARD_VIA_SPACING = 1.5  # mm between the guard's vias


def low_speed_out_riser(out_pad_box, pads_below, width, gap):
    """x of the LSE OUT trace's rise into the crystal's OUT pad (its box: left, right, bottom, top): just inside the pad's
    right edge, where IN's rise beside it still keeps its clearance from the pad; pushed right past any pad below the
    pad's column (pads_below: their right edges) that reaches farther."""
    return max([out_pad_box[1] - width / 2] + [edge + gap + width / 2 + FIT_MARGIN for edge in pads_below])


class Crystal:
    """A crystal block's parts and pads: the crystal, its two load capacitors, the MCU's two pins; for each crystal net
    (`input`, `output`) the crystal pad, the capacitor's pad and the pin, and the GND pads of the group."""

    def __init__(self, router, block):
        rows = design_sources.read_connections()
        self.members = sorted({row["Designator"] for row in rows if row["Block"] == block})
        self.crystal = next(designator for designator in self.members if designator.startswith("Y"))
        nets = sorted({str(pad.GetNetname()) for pad in router.footprints[self.crystal].Pads()} - {"GND", ""})
        self.input = next(net for net in nets if net.endswith("INPUT"))
        self.output = next(net for net in nets if net.endswith("OUTPUT"))
        microcontroller = design_sources.microcontroller_designator()
        self.pin = {net: next(iter(router.pads_on(microcontroller, net))) for net in nets}
        self.crystal_pad = {net: router.pads_on(self.crystal, net)[0] for net in nets}
        self.load_capacitor_pad = {net: next(router.pads_on(designator, net)[0] for designator in self.members
                                  if designator != self.crystal and router.pads_on(designator, net)) for net in nets}
        self.load_capacitor = {net: str(self.load_capacitor_pad[net].GetParentFootprint().GetReference()) for net in nets}
        self.grounds = [pad for designator in self.members for pad in router.pads_on(designator, "GND")]


def guard_ring(router, crystal, sides):
    """The GND guard: each side (width, [points]) drawn on L1; every GND pad of the group joined straight to the nearest
    side; GND vias to L2 along the ring where they fit (the group's courtyards ignored), at least 1.5 mm apart.
    Returns the vias placed."""
    pcbnew = router.pcbnew
    for width, points in sides:
        router.track("GND", pcbnew.F_Cu, points, width)
    segments = [(width, start, end) for width, points in sides for start, end in zip(points, points[1:])]

    def nearest_on(segment, point):
        _, (x1, y1), (x2, y2) = segment
        length = (x2 - x1) ** 2 + (y2 - y1) ** 2
        t = 0.0 if length == 0 else max(0.0, min(1.0, ((point[0] - x1) * (x2 - x1) + (point[1] - y1) * (y2 - y1)) / length))
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))

    for pad in crystal.grounds:
        point = router.at(pad)
        foot = min((nearest_on(segment, point) for segment in segments), key=lambda spot: distance(spot, point))
        router.track("GND", pcbnew.F_Cu, [point, foot], GUARD_WIDTH)
    vias = []
    for width, start, end in segments:
        steps = max(1, int(distance(start, end) / 0.25))
        for index in range(steps + 1):
            point = (start[0] + (end[0] - start[0]) * index / steps, start[1] + (end[1] - start[1]) * index / steps)
            if all(distance(point, other) >= GUARD_VIA_SPACING for other in vias) \
                    and router.via_fits(point, "GND", ignore_courtyards=tuple(crystal.members)):
                router.via("GND", point)
                vias.append(point)
    return vias


def route_high_speed_crystal(router):
    """Footprint doc §8 HSE row: the crystal nets on L1 with no via, a GND guard, no other L1 trace between the crystal
    and its pins. As placed [Task 9 ruling]: the crystal is turned so its IN pad faces the lane, the IN capacitor stands
    beside it toward the lane and the OUT capacitor beyond it. IN (the upper pin) drops into its capacitor and the crystal;
    OUT (the lower pin) runs down past the IN capacitor, between that capacitor's pads and the crystal's pad rows, to the
    crystal's OUT pad and its capacitor. The guard runs round the group, open only at the lane mouth."""
    pcbnew = router.pcbnew
    crystal = Crystal(router, "HSE crystal")
    width, gap = router.design("Crystal track width"), router.design("Crystal clearance")
    near = width / 2 + gap + GUARD_WIDTH / 2 + FIT_MARGIN  # centre of a crystal trace to centre of the guard
    pin_in, pin_out = router.at(crystal.pin[crystal.input]), router.at(crystal.pin[crystal.output])
    input_load_capacitor = router.at(crystal.load_capacitor_pad[crystal.input])
    input_load_capacitor_box = pad_box(crystal.load_capacitor_pad[crystal.input])
    crystal_in, crystal_out = router.at(crystal.crystal_pad[crystal.input]), router.at(crystal.crystal_pad[crystal.output])
    crystal_in_box, crystal_out_box = pad_box(crystal.crystal_pad[crystal.input]), pad_box(crystal.crystal_pad[crystal.output])
    output_load_capacitor, output_load_capacitor_box = router.at(crystal.load_capacitor_pad[crystal.output]), pad_box(crystal.load_capacitor_pad[crystal.output])
    knee = 1.0  # mm, the 45-degree drop from the pins' row toward the group

    router.track(crystal.input, pcbnew.F_Cu, [pin_in, (input_load_capacitor[0] + knee, pin_in[1]), (input_load_capacitor[0], pin_in[1] - knee),
                                              input_load_capacitor, crystal_in], width)
    riser = input_load_capacitor_box[1] + gap + width / 2 + FIT_MARGIN  # beside the IN capacitor, toward the pins
    channel = (crystal_in_box[2] + crystal_out_box[3]) / 2  # between the crystal's pad rows
    drop = 0.7  # mm, OUT's 45-degree drop: keeps it 0.4 mm and more from IN's
    router.track(crystal.output, pcbnew.F_Cu, [pin_out, (riser + drop, pin_out[1]), (riser, pin_out[1] - drop),
                                               (riser, channel), (crystal_out[0], channel), crystal_out], width)
    router.track(crystal.output, pcbnew.F_Cu, [crystal_out, output_load_capacitor], width)

    top = crystal_in_box[3] + gap + GUARD_WIDTH / 2 + FIT_MARGIN
    bottom = min(crystal_out_box[2], output_load_capacitor_box[2]) - gap - GUARD_WIDTH / 2 - FIT_MARGIN
    left = output_load_capacitor_box[0] - gap - GUARD_WIDTH / 2 - FIT_MARGIN
    right = riser + near
    top_end = input_load_capacitor[0] - near - 0.05  # short of IN's drop
    right_top = pin_out[1] - drop - 0.6  # below OUT's knee
    vias = guard_ring(router, crystal, [(GUARD_WIDTH, [(top_end, top), (left, top), (left, bottom), (right, bottom),
                                                       (right, right_top)])])
    if len(vias) < 2:
        print(f"route_high_speed_crystal: {len(vias)} guard vias")


def route_low_speed_crystal(router):
    """Footprint doc §8 LSE row: the crystal nets on L1 with no via, a GND guard ring, L2 solid under it. As placed
    [Task 9 ruling]: the lane meets the group under the crystal's OUT pad. OUT (the lower pin) rises into that pad and runs
    on under the crystal to its capacitor; IN (the upper pin) rises beside the crystal, between OUT and the VBAT and VDD
    capacitors, and runs over the crystal to its IN pad and its capacitor above. The guard runs round the group, open only
    at the lane mouth; its bottom side is a board-minimum track between OUT and the SMPS parts' pads below it."""
    pcbnew = router.pcbnew
    crystal = Crystal(router, "LSE crystal")
    width, gap = router.design("Crystal track width"), router.design("Crystal clearance")
    near = width / 2 + gap + GUARD_WIDTH / 2 + FIT_MARGIN
    near_narrow = width / 2 + gap + NARROW_GUARD_WIDTH / 2 + FIT_MARGIN
    pin_in, pin_out = router.at(crystal.pin[crystal.input]), router.at(crystal.pin[crystal.output])
    crystal_in, crystal_out = router.at(crystal.crystal_pad[crystal.input]), router.at(crystal.crystal_pad[crystal.output])
    crystal_in_box, crystal_out_box = pad_box(crystal.crystal_pad[crystal.input]), pad_box(crystal.crystal_pad[crystal.output])
    input_load_capacitor, input_load_capacitor_box = router.at(crystal.load_capacitor_pad[crystal.input]), pad_box(crystal.load_capacitor_pad[crystal.input])
    output_load_capacitor = router.at(crystal.load_capacitor_pad[crystal.output])
    others = [(str(footprint.GetReference()), pad) for footprint in router.board.GetFootprints()
              if str(footprint.GetReference()) not in crystal.members + [design_sources.microcontroller_designator()]
              for pad in footprint.Pads() if pad.IsOnLayer(pcbnew.F_Cu)]
    # below the OUT pad's column, any other pad (none since owner decision 1 (c); the SMPS input capacitor stood there);
    # to its right, the VBAT/VDD capacitors
    below = [pad_box(pad)[1] for _, pad in others if pad_box(pad)[3] < crystal_out_box[2] - 0.5
             and pad_box(pad)[3] > pin_out[1] - 1.0 and pad_box(pad)[0] < crystal_out_box[1] and pad_box(pad)[1] > crystal_out_box[0]]
    beside = [pad_box(pad) for _, pad in others if pad_box(pad)[0] > crystal_out_box[1]
              and pad_box(pad)[0] < crystal_out_box[1] + 1.5 and pad_box(pad)[2] < crystal_in_box[3] + 1.0
              and pad_box(pad)[3] > pin_in[1]]
    out_riser = low_speed_out_riser(crystal_out_box, below, width, gap)
    in_riser = out_riser + width + gap + FIT_MARGIN
    clear_x = {box: box[0] - gap - width / 2 - FIT_MARGIN for box in beside}
    if any(in_riser > limit for box, limit in clear_x.items() if box[2] < crystal_out_box[2]):
        raise SystemExit(f"route_low_speed_crystal: no room for IN between OUT and {beside}")
    over = crystal_in_box[3] + gap + width / 2 + FIT_MARGIN  # IN's run over the crystal
    under = crystal_in_box[2] - gap - width / 2 - FIT_MARGIN  # OUT's run under it
    # IN: up beside the crystal, stepping in where a capacitor beside it reaches farther left, then over the crystal
    path = [pin_in, (in_riser, pin_in[1])]
    x = in_riser
    for box in sorted(beside, key=lambda item: item[2]):
        limit = min(clear_x[box], x)
        if limit < x and box[2] > pin_in[1]:
            step_at = box[2] - gap - width / 2 - 0.1
            path += [(x, step_at), (limit, step_at + (x - limit))]
            x = limit
    if x - width / 2 - gap < crystal_out_box[1]:
        raise SystemExit("route_low_speed_crystal: IN would pass the OUT pad too closely")
    # each track runs on to the centre of the pad it joins: Freerouting takes a pad as joined only there, and lays a
    # second wire to a pad whose track stops where it enters the pad (the last corner lies under the pad's copper)
    path += [(x, over), (input_load_capacitor[0], over), input_load_capacitor]
    router.track(crystal.input, pcbnew.F_Cu, path, width)
    router.track(crystal.input, pcbnew.F_Cu, [(crystal_in[0], over), crystal_in], width)
    router.track(crystal.output, pcbnew.F_Cu, [pin_out, (out_riser, pin_out[1]), (out_riser, crystal_out[1]), crystal_out],
                 width)
    router.track(crystal.output, pcbnew.F_Cu, [(out_riser, under), (output_load_capacitor[0], under), output_load_capacitor], width)

    right = in_riser + near
    right_bottom = pin_in[1] + near
    top = over + near
    step_x = input_load_capacitor_box[1] + gap + GUARD_WIDTH / 2 + FIT_MARGIN
    upper = input_load_capacitor_box[3] + gap + GUARD_WIDTH / 2 + FIT_MARGIN
    left = min(pad_box(pad)[0] for pad in crystal.grounds) - 0.3
    bottom = under - near_narrow
    bottom_end = out_riser - near_narrow
    # the right side starts tied, in the GND pad it passes rather than just short of it [Task 10 ruling]
    right_side = tied_guard(router, [(right, right_bottom), (right, top), (step_x, top), (step_x, upper), (left, upper),
                                     (left, bottom)], -1)
    vias = guard_ring(router, crystal, [(GUARD_WIDTH, right_side),
                                        (NARROW_GUARD_WIDTH, [(left, bottom), (bottom_end, bottom)])])
    if len(vias) < 2:
        print(f"route_low_speed_crystal: {len(vias)} guard vias")


VREF_GUARD_PITCH = 0.45  # mm, the VREF+ trace's centre to each GND guard's centre (0.25 mm copper gap at 0.2/0.2)
ANALOG_WIDTH = 0.25  # mm, VDDA, the bead link and the 3V3 stub
VREF_WIDTH = 0.2  # mm, VREF+ and VSSA


def guard_vias(router, points, away, wanted_spacing=2.5):
    """GND vias along a guard polyline, each pushed 0.2 mm off the line on the side `away` (+1 left of the line's direction,
    -1 right), where they fit, at least wanted_spacing apart; each joined to the guard by a short stub. Returns the vias."""
    pcbnew = router.pcbnew
    vias = []
    for start, end in zip(points, points[1:]):
        length = distance(start, end)
        if length == 0:
            continue
        normal = (-(end[1] - start[1]) / length * away, (end[0] - start[0]) / length * away)
        for index in range(int(length / 0.25) + 1):
            on_line = (start[0] + (end[0] - start[0]) * index * 0.25 / length,
                       start[1] + (end[1] - start[1]) * index * 0.25 / length)
            point = (on_line[0] + 0.2 * normal[0], on_line[1] + 0.2 * normal[1])
            if all(distance(point, other) >= wanted_spacing for other in vias) and router.via_fits(point, "GND"):
                router.track("GND", pcbnew.F_Cu, [on_line, point], GUARD_WIDTH)
                router.via("GND", point)
                vias.append(point)
    return vias


GUARD_END_STEP = 0.05  # mm: a guard end with nothing to tie it moves back along the guard this far at a time
# mm off the guard, away from the guarded trace, for a via that ties a guard end: 0.11 is the least that clears a trace
# VREF_GUARD_PITCH away (0.3 via radius + 0.16 clearance + 0.1 half trace); to 0.2 the end stays inside the via's copper
GUARD_END_OFFSETS = (0.11, 0.2)


def tie_guard_end(router, points, away, trim=True, **search):
    """Ties the first end of a GND guard polyline (document mm) on L1, so that no guard ends in nothing (KiCad DRC
    track_dangling) [Task 10 ruling]: at the end, or as near it along the first segment as anything fits, every
    GUARD_END_STEP, either a GND pad (the end then lies in it) or a GND via GUARD_END_OFFSETS off the guard on the side
    away (+1 left of the guard's direction, -1 right), the end inside the via's copper. Lays the via; search goes to
    via_fits (ignore_courtyards, avoid). Returns the guard's points from the tied end on (the first segment shortened by
    as much as the end moved), or None when nothing ties along the first segment. trim=False keeps the end where it is
    (copper already laid): only a via whose copper holds the end and its round cap ties it, and points come back as they
    were."""
    start, end = points[0], points[1]
    length = distance(start, end)
    if length == 0:
        return None
    holds = router.design("default via diameter") / 2 - GUARD_WIDTH / 2
    direction = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
    normal = (-direction[1] * away, direction[0] * away)
    ground_pads = [pad for footprint in router.board.GetFootprints() for pad in footprint.Pads()
                   if str(pad.GetNetname()) == "GND" and pad.IsOnLayer(router.pcbnew.F_Cu)]
    for index in range(int(length / GUARD_END_STEP) + 1):
        moved = (start[0] + direction[0] * index * GUARD_END_STEP, start[1] + direction[1] * index * GUARD_END_STEP)
        tied = [moved] + points[1:] if trim else points
        if trim and any(pad.HitTest(kicad_point(*moved)) for pad in ground_pads):
            return tied
        for offset in GUARD_END_OFFSETS:
            via = (moved[0] + offset * normal[0], moved[1] + offset * normal[1])
            if (trim or distance(via, start) <= holds + 1e-9) and router.via_fits(via, "GND", **search):
                router.via("GND", via)
                return tied
        if not trim and index * GUARD_END_STEP > holds:
            break
    return None


def tied_guard(router, points, away, **search):
    """points with its first end tied by tie_guard_end, or unchanged (and said) when nothing ties it."""
    tied = tie_guard_end(router, points, away, **search)
    if tied is None:
        print(f"guard end {tuple(round(value, 2) for value in points[0])} left open")
        return points
    return tied


ReferenceHoleEntry = collections.namedtuple("ReferenceHoleEntry", "turn_y reference outer upper upper_tie")


def reference_hole_entry(target, hole_radius, column_x, pitch, climb_x, clearance, ground_above=False):
    """The VREF+ climb's last stretch into its module hole (document mm). The climb rises at climb_x, east of the hole
    column at column_x whose holes are pitch apart; its GND guards run VREF_GUARD_PITCH either side. Returns turn_y (where
    the climb turns in), reference (VREF+ from the turn to the hole's centre), outer (the west guard from its top corner
    on), upper (the east guard from its top corner on) and upper_tie (the points that carry the east guard on from its
    last point into a GND hole, or none).
    - A target in that column (an inner-row hole, M1): the climb turns in on the hole's own row, and both guards turn in
      one guard pitch either side of that tail and stop where their ends keep the clearance, plus 0.06 mm, from the
      target's pad. With ground_above (the column's next hole above the target is GND) the east guard does not stop
      there: it leaves the tail at 45 degrees, that far from the target's pad at its nearest, to the hole column and
      runs up the column to that hole's centre, so its end is tied without a via [owner, 2026-12-10: 45 degree bends;
      a stub from the plain end to anything turns more]. Where that leg would start east of the climb, the plain end.
    - A target one column further out (an outer-row hole): the climb turns in midway between the two column holes beside
      the target and runs straight into it; both guards turn in and stop that far from those two holes' pads (between
      the hole columns there is no room for a guard)."""
    reach = hole_radius + clearance + GUARD_WIDTH / 2 + 0.06
    if abs(target[0] - column_x) < 0.01:
        turn_y = target[1]
        end_x = column_x + math.sqrt(reach ** 2 - VREF_GUARD_PITCH ** 2)
        outer = [(climb_x - VREF_GUARD_PITCH, turn_y - VREF_GUARD_PITCH), (end_x, turn_y - VREF_GUARD_PITCH)]
        upper = [(climb_x + VREF_GUARD_PITCH, turn_y + VREF_GUARD_PITCH), (end_x, turn_y + VREF_GUARD_PITCH)]
        # the 45 degree leg passes the target's centre at `reach`: it meets the column reach * sqrt(2) above the centre
        rise = round(reach * math.sqrt(2) - VREF_GUARD_PITCH, 3)
        if ground_above and column_x + rise < climb_x and VREF_GUARD_PITCH + rise < pitch:
            upper[-1] = (column_x + rise, turn_y + VREF_GUARD_PITCH)
            upper_tie = [(column_x, turn_y + VREF_GUARD_PITCH + rise), (column_x, turn_y + pitch)]
        else:
            upper_tie = []
        return ReferenceHoleEntry(turn_y, [(climb_x, turn_y), target], outer, upper, upper_tie)
    turn_y = target[1] - pitch / 2
    end_x = column_x + math.sqrt(reach ** 2 - (pitch / 2 - VREF_GUARD_PITCH) ** 2)
    return ReferenceHoleEntry(turn_y, [(climb_x, turn_y), (column_x, turn_y), target],
                              [(climb_x - VREF_GUARD_PITCH, turn_y - VREF_GUARD_PITCH), (end_x, turn_y - VREF_GUARD_PITCH)],
                              [(climb_x + VREF_GUARD_PITCH, turn_y + VREF_GUARD_PITCH), (end_x, turn_y + VREF_GUARD_PITCH)],
                              [])


def route_analog_supply_and_reference(router):
    """Footprint doc §8 VDDA/VREF+ row, blocks doc §4 B7/B8: the VREF+ trace to its module hole (L inner 9 since M1,
    Task 10; L outer 15 before) with a GND guard on both sides
    over solid L2, its filter capacitors at the pin, VSSA joined to the plane at a VDDA capacitor.

    As placed [Task 9 ruling]: the pin 32 capacitor stands in front of pins 33-35, so VREF+ cannot leave pin 35 outward on
    L1 without cutting that capacitor from its pin. VREF+ leaves inward, under the body, and comes out at the package
    corner; VDDA drops off pin 36's underside; VSSA leaves pin 34 outward, down the strip beside the pad tips and through
    the pin 32 capacitor's pad gap to the GND pad of the VDDA capacitor beyond it. VREF+ then runs down past its two
    capacitors, left under the VDDA parts, up beside them and under the HSE guard, and up the left corridor between the
    inner hole row and the SMPS capacitors; the VDDA parts sit inside that loop, so no VDDA copper crosses it. The HSE
    guard's bottom side is VREF+'s upper guard below the crystal."""
    pcbnew = router.pcbnew
    microcontroller = design_sources.microcontroller_designator()
    rows = [row for row in design_sources.read_connections() if row["Designator"] == microcontroller]
    pin = {"VSSA": router.pad(microcontroller, next(row["Pin number"] for row in rows if row["Pin name"] == "VSSA")),
           "VREF+": router.pads_on(microcontroller, "VREF+")[0], "VDDA": router.pads_on(microcontroller, "VDDA")[0]}
    at_pin = design_sources.at_pin_capacitors()
    values = {designator: part["Name"] for designator, part in design_sources.read_designator_parts().items()}
    vdda_capacitors = sorted(designator for designator, (name, _) in at_pin.items() if name == "VDDA")
    vref_capacitors = sorted((designator for designator, (name, _) in at_pin.items() if name == "VREF+"),
                       key=lambda designator: design_sources.capacitance(values[designator]))  # 100 nF first
    link = designator("Link from VDDA")
    damper = designator("Damping resistor")
    bead = designator("Ferrite bead from 3V3")
    clearance = router.design("clearance")
    vssa_at, vref_at, vdda_at = (router.at(pin[name]) for name in ("VSSA", "VREF+", "VDDA"))
    tip = pad_box(pin["VSSA"])[0]
    # the capacitor in front of pins 33-35 (pin 32's): nearest other at-pin capacitor to the VSSA pad tip
    blocker = min((designator for designator in at_pin if designator not in vdda_capacitors + vref_capacitors),
                  key=lambda designator: min(distance(router.at(pad), (tip, vssa_at[1]))
                                             for pad in router.footprints[designator].Pads()))
    blocker_supply = pad_box(next(pad for pad in router.footprints[blocker].Pads() if str(pad.GetNetname()) != "GND"))
    blocker_ground = pad_box(router.pads_on(blocker, "GND")[0])
    vssa_capacitor = min(vdda_capacitors, key=lambda designator: distance(router.at(router.pads_on(designator, "GND")[0]), vssa_at))
    other_vdda_capacitor = next(designator for designator in vdda_capacitors if designator != vssa_capacitor)
    near_capacitor, far_capacitor = vref_capacitors  # VREF+ 100 nF at the corner, 1 uF below it

    # VSSA: outward, down the strip between the blocker's pads and the pad tips, through the blocker's pad gap
    strip_x = (blocker_supply[1] + tip) / 2
    gap_y = (blocker_supply[2] + blocker_ground[3]) / 2
    vssa_pad = router.pads_on(vssa_capacitor, "GND")[0]
    vssa_box = pad_box(vssa_pad)
    router.track("GND", pcbnew.F_Cu, [vssa_at, (strip_x, vssa_at[1]), (strip_x, gap_y), (vssa_box[1] - 0.2, gap_y)],
                 VREF_WIDTH)

    # VREF+: inward past pin 36's inner end, down, then diagonally out at the corner into the 100 nF capacitor's pad,
    # staying inside the 1.5 mm pad-exit circles of pin 35 and that pad
    near_pad = router.pads_on(near_capacitor, "VREF+")[0]
    near_box = pad_box(near_pad)
    under_x = pad_box(pin["VDDA"])[1] + clearance + VREF_WIDTH / 2 + 0.125
    corner_y = pad_box(pin["VDDA"])[2] - 0.04
    drop_x = (vref_at[0] + router.at(near_pad)[0]) / 2
    router.track("VREF+", pcbnew.F_Cu, [vref_at, (under_x, vref_at[1]), (under_x, corner_y),
                                        (drop_x, corner_y - (under_x - drop_x)), (drop_x, near_box[3]),
                                        router.at(near_pad)], VREF_WIDTH)
    far_pad = router.pads_on(far_capacitor, "VREF+")[0]
    far_box = pad_box(far_pad)
    column_x = (max(near_box[0], far_box[0]) + min(near_box[1], far_box[1])) / 2

    # VDDA: off pin 36's underside, down, then left under the blocker to both VDDA capacitors, the damper and the link
    vdda_x = (strip_x + drop_x) / 2
    near_ground = pad_box(router.pads_on(near_capacitor, "GND")[0])
    run_y = (blocker_ground[2] + near_ground[3]) / 2
    vssa_supply = router.pads_on(vssa_capacitor, "VDDA")[0]
    other_supply = pad_box(router.pads_on(other_vdda_capacitor, "VDDA")[0])
    router.track("VDDA", pcbnew.F_Cu, [vdda_at, (vdda_x, vdda_at[1]), (vdda_x, run_y), (router.at(vssa_supply)[0], run_y),
                                       router.at(vssa_supply)], ANALOG_WIDTH)
    router.track("VDDA", pcbnew.F_Cu, [router.at(vssa_supply), (other_supply[1] - 0.15, run_y)], ANALOG_WIDTH)
    damper_supply = router.pads_on(damper, "VDDA")[0]
    riser_x = (max(other_supply[0], pad_box(damper_supply)[0]) + min(other_supply[1], pad_box(damper_supply)[1])) / 2
    router.track("VDDA", pcbnew.F_Cu, [(riser_x, other_supply[2] + 0.1), (riser_x, pad_box(damper_supply)[3] - 0.1)],
                 ANALOG_WIDTH)
    link_supply = router.pads_on(link, "VDDA")[0]
    router.track("VDDA", pcbnew.F_Cu, [router.at(damper_supply), (router.at(link_supply)[0], router.at(damper_supply)[1])
                                       if pad_box(link_supply)[2] <= router.at(damper_supply)[1] <= pad_box(link_supply)[3]
                                       else router.at(link_supply)], ANALOG_WIDTH)
    # the bead: its output to the damper, its 3V3 pad to a via into the L3 pour
    bead_out = next(pad for pad in router.footprints[bead].Pads() if str(pad.GetNetname()) not in ("3V3", ""))
    damper_in = router.pads_on(damper, str(bead_out.GetNetname()))[0]
    router.track(str(bead_out.GetNetname()), pcbnew.F_Cu, [router.at(damper_in), router.at(bead_out)], ANALOG_WIDTH)

    # GND vias: the two VREF+ capacitors share one between their GND pads; the other VDDA capacitor has its own
    far_ground = pad_box(router.pads_on(far_capacitor, "GND")[0])
    shared = (router.at(router.pads_on(near_capacitor, "GND")[0])[0], (near_ground[2] + far_ground[3]) / 2)
    router.track("GND", pcbnew.F_Cu, [router.at(router.pads_on(near_capacitor, "GND")[0]),
                                      router.at(router.pads_on(far_capacitor, "GND")[0])], ANALOG_WIDTH)
    router.via("GND", shared)
    other_ground_pad = router.pads_on(other_vdda_capacitor, "GND")[0]
    other_ground = pad_box(other_ground_pad)
    other_via = (other_ground[0] - 0.36, router.at(other_ground_pad)[1])
    router.track("GND", pcbnew.F_Cu, [router.at(other_ground_pad), other_via], ANALOG_WIDTH)
    router.via("GND", other_via)

    # the loop: down the column past both capacitors, left under the VDDA parts, up beside them, under the HSE guard
    inside = [pad for designator in (vssa_capacitor, other_vdda_capacitor, near_capacitor, far_capacitor, damper, bead)
              for pad in router.footprints[designator].Pads()]
    inner_y = min(pad_box(pad)[2] for pad in inside) - clearance - GUARD_WIDTH / 2 - 0.1
    low_y = inner_y - VREF_GUARD_PITCH
    far_ground_via = (router.at(router.pads_on(far_capacitor, "GND")[0])[0], inner_y + 0.15)
    router.track("GND", pcbnew.F_Cu, [router.at(router.pads_on(far_capacitor, "GND")[0]), far_ground_via], ANALOG_WIDTH)
    router.via("GND", far_ground_via)
    inner_x = other_via[0] - 0.3 + 0.05  # the riser's inner guard runs through the other VDDA capacitor's GND via
    riser_vref_x = inner_x - VREF_GUARD_PITCH
    hse_area = next(zone for zone in router.board.Zones()
                    if str(zone.GetZoneName()) == design_sources.CRYSTAL_GUARD_AREA.format(Crystal(router, "HSE crystal").crystal))
    area_box = hse_area.Outline().BBox()
    area_bottom = 100 - area_box.GetBottom() / 1e6
    hse_leg_y = area_bottom - VREF_WIDTH / 2 - 0.11
    ring = max((track for track in router.board.GetTracks()
                if track.GetClass() == "PCB_TRACK" and str(track.GetNetname()) == "GND" and track.GetLayer() == pcbnew.F_Cu
                and abs(track.GetStart().y - track.GetEnd().y) < 1000
                and area_bottom < document_point(track.GetStart())[1] < area_bottom + 0.6
                and min(document_point(track.GetStart())[0], document_point(track.GetEnd())[0]) < inner_x
                < max(document_point(track.GetStart())[0], document_point(track.GetEnd())[0])),
               key=lambda track: track.GetLength())
    ring_y = document_point(ring.GetStart())[1]
    ring_left = min(document_point(ring.GetStart())[0], document_point(ring.GetEnd())[0])
    # the corridor: between the inner hole row's pads and the nearest pads on its right, from the HSE leg up to the hole
    holes = [pad for pad in router.footprints[design_sources.MODULE_HOLES_REFERENCE].Pads()]
    target = next(pad for pad in holes if str(pad.GetNetname()) == "VREF+")
    target_at = router.at(target)
    hole_column_x = max(router.at(pad)[0] for pad in holes if router.at(pad)[0] < target_at[0] + 4.0)  # L inner
    inner_row = [pad for pad in holes if abs(router.at(pad)[0] - hole_column_x) < 0.01 and pad is not target]
    corridor_left = max(pad_box(pad)[1] for pad in inner_row)
    corridor_right = min(pad_box(pad)[0] for footprint in router.board.GetFootprints()
                         if str(footprint.GetReference()) != design_sources.MODULE_HOLES_REFERENCE
                         for pad in footprint.Pads() if pad_box(pad)[0] > corridor_left
                         and pad_box(pad)[2] < target_at[1] and pad_box(pad)[3] > hse_leg_y)
    # the climb hugs the corridor's east side, just outside the HSE guard area, leaving the strip beside the inner holes to
    # PA0-PA4 (check_bottom_left_strip) [Task 10 ruling]
    area_left = area_box.GetLeft() / 1e6 - 150
    climb_x = min(corridor_right - clearance - GUARD_WIDTH / 2 - VREF_GUARD_PITCH, area_left - VREF_WIDTH / 2 - 0.11)
    if corridor_right - corridor_left < 2 * VREF_GUARD_PITCH + GUARD_WIDTH + 2 * clearance:
        raise SystemExit(f"route_analog_supply_and_reference: corridor {corridor_left:.2f}..{corridor_right:.2f} too narrow")
    pitch = target_at[1] - max(router.at(pad)[1] for pad in inner_row if router.at(pad)[1] < target_at[1])
    hole_radius = max(pad_box(target)[1] - target_at[0], 0.0)
    above = [pad for pad in inner_row if abs(router.at(pad)[1] - (target_at[1] + pitch)) < 0.01]
    entry = reference_hole_entry(target_at, hole_radius, hole_column_x, pitch, climb_x, clearance,
                                 ground_above=bool(above) and str(above[0].GetNetname()) == "GND")
    turn_y = entry.turn_y

    link_vref = router.pads_on(link, "VREF+")[0]
    router.track("VREF+", pcbnew.F_Cu, [router.at(near_pad), (column_x, router.at(near_pad)[1]), (column_x, low_y),
                                        (riser_vref_x, low_y), (riser_vref_x, hse_leg_y), (climb_x, hse_leg_y)]
                 + entry.reference, VREF_WIDTH)
    router.track("VREF+", pcbnew.F_Cu, [(router.at(link_vref)[0], low_y), router.at(link_vref)], VREF_WIDTH)
    router.track("VREF+", pcbnew.F_Cu, [(column_x, router.at(far_pad)[1]), router.at(far_pad)], VREF_WIDTH)

    # guards: the inner side broken where the link's stub crosses it; the outer side one line out to the corridor
    gap = VREF_WIDTH / 2 + clearance + GUARD_WIDTH / 2 + 0.05
    link_x = router.at(link_vref)[0]
    inner_right = [(column_x - VREF_WIDTH / 2 - clearance - GUARD_WIDTH / 2 - 0.05, inner_y), (link_x + gap, inner_y)]
    inner_left = [(link_x - gap, inner_y), (inner_x, inner_y), (inner_x, ring_y)]
    upper = [(ring_left, ring_y), (climb_x + VREF_GUARD_PITCH, ring_y)] + entry.upper
    outer = [(column_x + VREF_GUARD_PITCH, low_y + 0.6), (column_x + VREF_GUARD_PITCH, low_y - VREF_GUARD_PITCH),
             (riser_vref_x - VREF_GUARD_PITCH, low_y - VREF_GUARD_PITCH),
             (riser_vref_x - VREF_GUARD_PITCH, hse_leg_y - VREF_GUARD_PITCH),
             (climb_x - VREF_GUARD_PITCH, hse_leg_y - VREF_GUARD_PITCH)] + entry.outer
    # the inner side's ends, which join nothing, are tied [Task 10 ruling]: beside the link stub and in the corner below
    # the 1 uF capacitor (whose courtyard alone keeps a via from that tip). At the hole the east guard runs on into the
    # GND hole above the target (entry.upper_tie; it is not stitched there). The west guard's end at the hole, and the
    # east guard's where the hole above is not GND, wait for the remaining stage: their vias would stand in the strip
    # kept for PA0-PA4 and on the I11 climb's gate via.
    inner_right = tied_guard(router, inner_right, -1, ignore_courtyards=(far_capacitor,))
    inner_right = tied_guard(router, inner_right[::-1], +1)[::-1]
    inner_left = tied_guard(router, inner_left, -1)
    for points in (inner_right, inner_left, upper + entry.upper_tie, outer):
        router.track("GND", pcbnew.F_Cu, points, GUARD_WIDTH)
    # the outer guard to each GND hole of the inner row it passes
    for pad in inner_row:
        if str(pad.GetNetname()) == "GND" and hse_leg_y < router.at(pad)[1] < turn_y:
            router.track("GND", pcbnew.F_Cu, [(climb_x - VREF_GUARD_PITCH, router.at(pad)[1]), router.at(pad)], GUARD_WIDTH)
    # the west guard is stitched only south of the climb: its vias would stand in the strip beside the inner holes
    stitched = guard_vias(router, outer[:-len(entry.outer)], away=+1) + guard_vias(router, upper, away=-1)
    # last, inside the loop: the bead's 3V3 via into the L3 pour, and the VSSA capacitor's plane via
    bead_supply = router.pads_on(bead, "3V3")[0]
    pour = next(zone for zone in router.board.Zones() if str(zone.GetZoneName()) == POUR_NAME)
    loop_parts = (vssa_capacitor, other_vdda_capacitor, near_capacitor, far_capacitor, damper, bead, blocker)
    for pad, net, inside_outline in ((bead_supply, "3V3", pour.Outline()), (vssa_pad, "GND", None)):
        spot = router.free_via(router.at(pad), net, inside=inside_outline, start=0.6, stop=2.0, stub_from=router.at(pad),
                               stub_width=ANALOG_WIDTH, ignore_courtyards=loop_parts)
        if spot is None:
            raise SystemExit(f"route_analog_supply_and_reference: no {net} via spot for {pad.GetParentFootprint().GetReference()}")
        router.track(net, pcbnew.F_Cu, [router.at(pad), spot], ANALOG_WIDTH)
        router.via(net, spot)
    if len(stitched) < 4:
        print(f"route_analog_supply_and_reference: {len(stitched)} guard vias")


# ---------------------------------------------------------------- Step 4: the supply groups

# Where the parts stood when the supply copper below was laid out by hand (document mm, KiCad angle). The waypoints are
# coordinates on this placement; if a part moves, the route stops instead of laying copper across pads.
SUPPLY_PLACEMENT = {
    "U2": (-12.1, 29.4, 0), "L2": (-16.6, 27.65, 180), "C38": (-8.525, 27.705, 270), "C37": (-16.95, 32.45, 0),
    "R10": (-11.875, 31.995, 0), "R9": (-11.875, 34.0, 180), "C40": (-8.575, 34.275, 0), "R11": (-5.275, 34.455, 0),
    "J1": (13.97, 31.59, 180), "C39": (8.8, 24.62, 270), "R8": (12.45, 25.25, 270), "R7": (15.35, 25.213, 270),
    "U6": (12.25, 20.88, 90),
    "D3": (16.45, 19.74, 90), "R16": (15.725, 15.029, 0), "U5": (11.151, 15.297, 0), "C46": (8.074, 13.137, 90),
    "SW1": (-16.5, 20.0, 90), "D5": (-16.6, 13.2, 90), "R19": (8.128, 16.647, 90), "C43": (9.415, 7.6, 0),
    "C44": (9.415, 9.181, 0), "R18": (12.3, 11.6, 180), "C49": (14.321, 9.685, 0), "R17": (15.775, 13.021, 0),
    "C50": (15.677, 11.244, 0),
    "D2": (4.836, 19.05, 90), "U4": (5.725, 8.101, 0), "Q1": (-3.0, 11.5, 0), "Q2": (0.825, 11.699, 90),
    "Q3": (0.532, 15.526, 0), "Q4": (4.55, 13.601, 0), "D1": (-1.2, 19.6, 0), "C47": (-3.2, 14.4, 0),
    "C48": (0.604, 8.686, 0), "U3": (-7.3, 9.903, 0), "R5": (-8.1, 7.0, 0), "R15": (0.782, 22.902, 0),
    "C16": (15.705, -3.76, 0),  # route_swdio passes under it
}
SUPPLY_WIDTH = 0.4  # mm, the Supply class width (fabrication-rules.csv)
SIGNAL_WIDTH = 0.2  # mm, the Signal class width
VBUS_OVER_CONTACTS = 30.8  # mm: y of the VBUS track above J1's B row, 0.2 mm clear of the CC2 and D- vias below it
# mm: x of the VBUS track from there down to the capacitor, between J1's left rear shield leg and the protection
# signals' via column. Its edge lies 0.5 mm from the leg's pad (check_board.SHELL_LEG_SPACING asks 0.4 mm) and 0.3 mm
# from the vias [layout agent, 2026-12-12; at 8.7 it lay 0.2 mm from the pad]
VBUS_DOWN_X = 8.4


def expect_placement(router, designators):
    """Stop unless each footprint stands where SUPPLY_PLACEMENT says (0.01 mm, 0.1 degree)."""
    moved = []
    for name in designators:
        x, y, angle = SUPPLY_PLACEMENT[name]
        footprint = router.footprints[name]
        at = document_point(footprint.GetPosition())
        if distance(at, (x, y)) > 0.01 or abs((footprint.GetOrientationDegrees() - angle + 180) % 360 - 180) > 0.1:
            moved.append(f"{name} at ({at[0]:.3f}, {at[1]:.3f}) {footprint.GetOrientationDegrees():g} deg")
    if moved:
        raise SystemExit(f"{router.name}: the hand-laid supply copper assumes SUPPLY_PLACEMENT; moved: {moved}")


PG_VIA = (-13.85, 30.65)  # the regulator's PG led out to L3, left of the ORed node's upper L3 area


def route_regulator_loops(router):
    """Power-path doc §3.7 constraint 2 and TPS62903-Q1 §9.6.1 (p. 43): the input capacitor beside VIN and GND, a via on
    each at the pin; the switch node on L1 alone, no via, pin to inductor; the output from the inductor into the output
    capacitor; VOS and the feedback divider's top sensed at the output capacitor (Kelvin, on L4 to a star via beside it);
    FB, SS and MODE to their parts; EN and PG led out to vias for Task 10 and route_protection_signals."""
    pcbnew = router.pcbnew
    expect_placement(router, ("U2", "L2", "C38", "C37", "R10", "R9", "C40", "R11"))
    top, inner = pcbnew.F_Cu, pcbnew.B_Cu
    # switch node: the 0.25 mm pad escape (1.0 mm, ends on the 0.25 mm pin), then pad-wide copper into the inductor
    router.track("REGULATOR_SWITCH_NODE", top, [(-12.85, 29.15), (-13.85, 29.15)], 0.25)
    router.track("REGULATOR_SWITCH_NODE", top, [(-13.85, 29.15), (-14.8, 29.15)], 0.6)
    # VIN: pin 6 to its via in the corner between MODE and the input capacitor (the pad escape, under 1.0 mm), on into
    # the capacitor; the capacitor's far side to two ORED vias into the L3 ORed-node zone
    router.track("ORED_SUPPLY", top, [(-11.0, 29.65), (-10.25, 29.85)], 0.3)
    router.via("ORED_SUPPLY", (-10.25, 29.85))
    router.track("ORED_SUPPLY", top, [(-10.25, 29.85), (-9.55, 29.5)], 0.6)
    router.track("ORED_SUPPLY", top, [(-7.5, 29.25), (-6.3, 29.25), (-5.45, 29.25)], 0.6)
    for via in ((-6.3, 29.25), (-5.45, 29.25)):
        router.via("ORED_SUPPLY", via)
    # GND: pin 4 down to a via and on into the input capacitor's GND pad; two more GND vias under the capacitor's body
    router.track("GND", top, [(-11.6, 28.35), (-11.6, 27.45), (-11.6, 26.23), (-9.5, 26.23)], 0.6)
    router.via("GND", (-11.6, 27.45))
    for x in (-9.15, -7.95):
        router.via("GND", (x, 27.45))
        router.track("GND", top, [(x, 27.45), (x, 26.5)], 0.5)
    # EN out between the GND pin and the input capacitor, down to y 28.07, where L1 reaches it from the east above the
    # GND via row (the remaining stage joins it to the enable divider; a via here was left with one layer used when
    # Freerouting joined on L1 [Task 10 ruling]); PG out to a via beside the feedback pin (route_protection_signals
    # takes it on along L3)
    router.track("REGULATOR_ENABLE", top, [(-11.1, 29.15), (-10.6, 29.15), (-10.6, 28.07)], SIGNAL_WIDTH)
    router.track("3V3_POWER_GOOD", top, [(-13.1, 29.65), (-13.45, 29.65), PG_VIA], SIGNAL_WIDTH)
    router.via("3V3_POWER_GOOD", PG_VIA)
    # output: inductor to the output capacitor, pad-wide; the capacitor's GND to two vias
    router.track("3V3", top, [(-18.3, 29.6), (-18.3, 31.4)], 1.0)
    router.track("GND", top, [(-15.65, 30.6), (-15.25, 30.6), (-14.8, 30.6)], 0.5)
    router.track("GND", top, [(-15.25, 30.6), (-15.25, 31.35)], 0.6)
    for via in ((-15.65, 30.6), (-14.8, 30.6)):
        router.via("GND", via)
    # VOS and the divider's top: each its own L4 line to one star via beside the output capacitor, one stub into its pad
    star = (-16.8, 30.55)
    router.track("3V3", top, [(-12.6, 28.3), (-12.6, 27.4)], 0.25)
    router.via("3V3", (-12.6, 27.4))
    router.track("3V3", inner, [(-12.6, 27.4), (-16.8, 27.4), star], SUPPLY_WIDTH)
    router.track("3V3", top, [(-10.75, 33.55), (-10.0, 33.05)], SUPPLY_WIDTH)
    router.via("3V3", (-10.0, 33.05))
    router.track("3V3", inner, [(-10.0, 33.05), (-16.8, 33.05), star], SUPPLY_WIDTH)
    router.via("3V3", star)
    router.track("3V3", top, [star, (-18.1, 31.45)], SUPPLY_WIDTH)
    # FB through the divider's bottom resistor to its top; SS to its capacitor; MODE to its resistor
    router.track("REGULATOR_FEEDBACK", top, [(-12.6, 30.5), (-12.6, 32.0), (-12.6, 33.6)], 0.25)
    router.track("REGULATOR_SOFT_START", top, [(-12.1, 30.55), (-12.1, 30.99), (-9.35, 30.99), (-9.35, 34.1)], SIGNAL_WIDTH)
    router.track("REGULATOR_MODE", top, [(-11.6, 30.45), (-6.2, 30.45), (-6.2, 34.1)], SIGNAL_WIDTH)
    # the small parts' GND pads to the plane
    for via, pad_point in (((-10.05, 32.0), (-10.75, 32.0)), ((-7.8, 33.1), (-7.8, 34.0)), ((-4.36, 33.1), (-4.36, 34.1))):
        router.via("GND", via)
        router.track("GND", top, [via, pad_point], SUPPLY_WIDTH)


# mm, the ORed-node zones on L3: below the bus band (clear of the neck's left side and of USB_POWER_GOOD's L3 route at
# x >= 9) and above it (clear of PG's climb at x -13.85 and of the L3 routes along the +y edge)
ORED_LOWER = (-7.2, 7.4, 4.0, 19.3)
ORED_UPPER = (-13.3, 7.4, 27.4, 34.0)


def route_supply_path(router):
    """Power-path doc §2.2 "Series stacks" and USB-C doc §5.4 "Stack": VIN holes -> VIN TVS -> VIN ideal diode; J1's four
    VBUS contacts -> VBUS capacitor and TVS -> over-voltage switch IN; switch OUT -> TVS and capacitor -> USB ideal diode;
    both ideal-diode drains, their controllers' cathodes and output capacitors on the ORed node: an L3 zone each side of
    the 3V3 bus band, joined under it on L4 (constraint 6 asks about 645 mm^2; check_supply_path prints what is built)."""
    pcbnew = router.pcbnew
    expect_placement(router, ("J1", "C39", "R8", "R7", "D3", "R16", "U5", "C46", "D2", "U4", "Q1", "Q2", "D1", "C47",
                              "C48", "U3", "C38"))
    top, inner, layer3 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu
    # VIN: the three half-pitch holes, then down to the TVS, then round SW2 to the ideal diode's source (touching the
    # controller's pin 6 on the way)
    router.track("VIN", top, [(-1.27, 33.02), (-1.27, 30.48), (-1.27, 27.94), (-2.6, 26.6), (-2.6, 20.3)], 1.0)
    router.track("VIN", top, [(-3.6, 18.7), (-5.3, 17.2), (-5.3, 10.7), (-4.2, 10.7)], 0.6)
    # VBUS_CONNECTOR at J1: each orientation's pair (A9/B4, A4/B9) joined across the contact rows by two 0.3 mm pad
    # escapes that meet halfway. B4 goes up past the B row to a track over the contacts (under J1's body) that runs left
    # between the shield legs and down to the capacitor, and right to B9's via; from that via along L4 down the right side
    # to the TVS. Nothing leaves the A row downward, which leaves the A row's underside to the USB pair and the CC
    # resistors [Task 9 ruling]
    for upper, lower, middle in (((12.72, 29.0), (12.47, 27.94), (12.595, 28.47)),
                                 ((15.22, 29.0), (15.47, 27.94), (15.345, 28.47))):
        router.track("VBUS_CONNECTOR", top, [upper, middle], 0.3)
        router.track("VBUS_CONNECTOR", top, [middle, lower], 0.3)
    over = VBUS_OVER_CONTACTS
    router.track("VBUS_CONNECTOR", top, [(12.67, 29.6), (12.67, 30.6)], SIGNAL_WIDTH)  # pad escape, 1.0 mm
    router.track("VBUS_CONNECTOR", top, [(12.67, 30.6), (12.67, over)], SUPPLY_WIDTH)
    router.track("VBUS_CONNECTOR", top, [(VBUS_DOWN_X, 26.2), (VBUS_DOWN_X, over), (12.67, over), (15.22, over),
                                         (15.22, 30.25)],
                 SUPPLY_WIDTH)
    router.track("GND", top, [(8.8, 22.9), (8.8, 22.0)], SUPPLY_WIDTH)  # the capacitor's ground pad to its via
    router.via("GND", (8.8, 22.0))
    router.track("VBUS_CONNECTOR", top, [(15.22, 29.5), (15.22, 30.25)], 0.3)
    router.via("VBUS_CONNECTOR", (15.22, 30.25))
    router.track("VBUS_CONNECTOR", inner, [(15.22, 30.25), (16.8, 28.67), (16.8, 18.85), (18.1, 17.55)], SUPPLY_WIDTH)
    router.via("VBUS_CONNECTOR", (18.1, 17.55))
    router.track("VBUS_CONNECTOR", top, [(18.1, 17.55), (17.0, 17.55)], SUPPLY_WIDTH)
    # TVS -> the over-voltage divider's top pad -> the switch's IN pins (a bar along pins 11-14, pins 9-10 under it), all
    # at the class width: the bars run along the 0.6 mm pin length, clear of the exposed pad
    router.track("VBUS_CONNECTOR", top, [(15.7, 16.7), (14.8, 15.8), (14.8, 15.0)], 0.6)
    router.track("VBUS_CONNECTOR", top, [(14.6, 14.8), (12.55, 14.8)], SUPPLY_WIDTH)
    router.track("VBUS_CONNECTOR", top, [(12.55, 15.55), (12.55, 15.05), (12.55, 14.55), (12.55, 14.05)], SUPPLY_WIDTH)
    router.track("VBUS_CONNECTOR", top, [(11.45, 13.25), (11.9, 13.25), (12.55, 13.25), (12.55, 14.05)], SUPPLY_WIDTH)
    # VBUS_PROTECTED: a bar along OUT pins 3-6, pins 7-8 under it; to the output capacitor, the TVS, the ideal diode's
    # source and the controller's ANODE and EN pins
    router.track("VBUS_PROTECTED", top, [(9.75, 15.55), (9.75, 15.05), (9.75, 14.55), (9.75, 14.05)], SUPPLY_WIDTH)
    router.track("VBUS_PROTECTED", top, [(9.75, 14.05), (10.4, 13.45)], SUPPLY_WIDTH)
    router.track("VBUS_PROTECTED", top, [(10.4, 13.25), (10.85, 13.25)], SUPPLY_WIDTH)  # 0.2 mm short of pins 9-10's link
    # to the output capacitor from pins 7-8, below pin 6, so USB_POWER_GOOD can pass down from pin 2 to its via
    router.track("VBUS_PROTECTED", top, [(10.4, 13.25), (9.75, 12.6), (8.4, 12.6)], SUPPLY_WIDTH)
    # the leg past Q4 at x 6.97, as close to C46's GND pad as the clearance allows: the rail-ground gate's lane from R14 to
    # Q4's gate runs between it and Q4's drain pad (escape table) [Task 10 ruling]
    router.track("VBUS_PROTECTED", top, [(7.6, 12.2), (6.97, 12.83), (6.97, 14.93), (5.6, 16.3)], SUPPLY_WIDTH)
    router.track("VBUS_PROTECTED", top, [(7.5, 11.9), (7.0, 11.4), (7.0, 9.75), (7.0, 9.1)], SUPPLY_WIDTH)
    # the output capacitor's ground pad to its via between its pads, under its body: the switch's OUT bar, R19 and the
    # VBUS_PROTECTED tracks leave no spot beside it, and a via in the pad cannot be covered (check_tented_vias)
    router.track("GND", top, [(8.074, 14.087), (7.9, 13.17)], SUPPLY_WIDTH)
    router.via("GND", (7.9, 13.17))
    router.track("VBUS_PROTECTED", top, [(7.0, 9.75), (3.3, 9.75), (2.6, 9.75), (1.9, 10.45)], SUPPLY_WIDTH)
    router.track("VBUS_PROTECTED", top, [(3.3, 9.75), (3.3, 7.15), (4.2, 7.15)], SUPPLY_WIDTH)
    # the ORed node: L1 pads to vias, an L3 zone below the bus band and one above, joined on L4 under the band
    router.track("ORED_SUPPLY", top, [(-1.6, 11.5), (-0.75, 12.55), (0.82, 12.55)], 0.6)
    router.via("ORED_SUPPLY", (-0.75, 12.55))
    for via, pad_point in (((-4.15, 15.85), (-4.15, 15.0)), ((-0.35, 7.3), (-0.35, 8.2)), ((-5.0, 8.95), (-5.6, 8.95)),
                           ((6.86, 6.3), (6.86, 7.15))):
        router.via("ORED_SUPPLY", via)
        router.track("ORED_SUPPLY", top, [pad_point, via], SUPPLY_WIDTH)
    hop = [(2.95, 17.85), (2.95, 18.7), (2.95, 28.0), (3.85, 28.0)]
    for via in hop:
        router.via("ORED_SUPPLY", via)
    router.track("ORED_SUPPLY", inner, hop, 1.0)
    for name, (left, right, bottom, top_edge) in (("ORed node lower", ORED_LOWER), ("ORed node upper", ORED_UPPER)):
        router.zone("ORED_SUPPLY", layer3, [(left, top_edge), (right, top_edge), (right, bottom), (left, bottom)],
                    priority=1, name=name, thermal=False)


def route_rail_ground_leg(router):
    """Review Focus 1 (footprint doc §6 D2; power-path doc §2.5): the three half-pitch rail-GND holes to the VIN TVS's
    rail side, on to both ground-leg MOSFETs' drains (separate tracks, no shared pour); each MOSFET's source to the GND
    plane by its own via."""
    pcbnew = router.pcbnew
    expect_placement(router, ("D1", "Q3", "Q4", "R15"))
    top = pcbnew.F_Cu
    router.track("RAIL_GND", top, [(1.27, 33.02), (1.27, 30.48), (1.27, 27.94), (2.9, 26.3), (2.9, 21.2), (1.9, 20.2)],
                 0.8)
    router.track("RAIL_GND", top, [(1.5, 18.6), (1.5, 15.5)], 0.8)
    # the second MOSFET's drain: between the first one's gate and the second one's pins 1 and 2, at the class width
    router.track("RAIL_GND", top, [(1.5, 15.5), (2.45, 15.5), (2.45, 13.6), (5.4, 13.6)], SUPPLY_WIDTH)
    for via, pad_point in (((-0.4, 13.7), (-0.4, 14.5)), ((2.2, 12.3), (3.2, 12.65))):
        router.via("GND", via)
        router.track("GND", top, [via, pad_point], SUPPLY_WIDTH)


# the USB pair's vias (document mm). D+ joins its two contacts in J1's contact strip; D- cannot, because the contact rows put
# D+ between A7 and B7, so B7 goes up to a via above the B row, along L4 and up again into A7's track, on the connector
# side of the ESD array: in either plug orientation the pair runs through the array's pads [Task 9 ruling]
D_MINUS_CONTACT_VIA = (14.22, 30.0)  # above contact B7, under J1's body
D_MINUS_JOIN_VIA = (11.3, 23.5)  # on A7's track where it turns down to the ESD array
ESD_VIAS = {"PA11": (11.3, 18.6), "PA12": (13.2, 18.6)}  # below the ESD array's data pads: the pair flows through them
RING_VIAS = {"PA11": (11.75, -5.75), "PA12": (11.6, -4.85)}  # inside the pad ring at pins 100 and 101, 0.9 mm apart
PAIR_CHANNEL = {"PA11": 4.2, "PA12": 4.65}  # x of the L4 run up the 123/124 split, between the top-edge fan-outs
# x where each pin's L1 stub turns up to its hole: far enough west that PA10, below the pair, rises between PA11's turn
# and R inner 12's pad with room to spare (at 22.6/22.15 it had 0.155 mm beyond its track and clearances) [Task 10 ruling]
PAIR_TURN_UP = {"PA11": 22.3, "PA12": 21.85}
# above contact B5; between C39's pads, under its body: every via in the 3V3 bus band (D- join, ESD ground, C39's ground,
# CC2) takes its own column across the band, so no cut across the bus crosses two voids [Task 9 ruling]
CC2_VIAS = ((13.3, 30.1), (10.05, 24.8))
ESD_GROUND_VIA = (12.45, 22.9)  # above the ESD array's ground pad, 1.15 mm right of the D- join via's column


def route_usb_pair(router):
    """Footprint doc §8 "Routes under the package body" and USB-C doc §4 (f): from J1 the pair runs down on L1 between the
    CC resistors and through the ESD array's data pads to a via under each; on L4 west, down the channel between the
    top-edge fan-outs and under the package body to a via inside the pad ring at each pin; on L1 from each pin to its hole
    through the R inner gap below the hole. CC1 and CC2 leave J1 here too: their contacts sit between the pair's."""
    pcbnew = router.pcbnew
    expect_placement(router, ("J1", "U6", "R7", "R8"))
    top, inner = pcbnew.F_Cu, pcbnew.B_Cu
    width = router.design("USB pair track width")
    # at J1: D+ from B6 straight down, then a diagonal into A6 clear of B7 and A7
    router.track("PA12", top, [(13.75, 29.1), (13.75, 28.5), (14.47, 27.9)], width)
    router.track("PA11", top, [(14.22, 29.55), D_MINUS_CONTACT_VIA], width)
    router.via("PA11", D_MINUS_CONTACT_VIA)
    upper, lower = CC2_VIAS
    router.track("CC2", top, [(13.22, 29.55), upper], SIGNAL_WIDTH)
    router.via("CC2", upper)
    router.track("CC2", inner, [upper, (13.3, 27.25), lower], SIGNAL_WIDTH)
    router.via("CC2", lower)
    router.track("CC2", top, [lower, (11.25, 26.0), (12.0, 26.0)], SIGNAL_WIDTH)
    router.track("CC1", top, [(14.97, 27.35), (14.97, 26.4)], SIGNAL_WIDTH)
    # the pair down from the A row between R8 and R7 (D+ steps in beside D- at the pair's gap), D- west below R8, both
    # into the ESD array's pads from the connector side; each pad's far end leads to the pair's via
    router.track("PA11", top, [(13.47, 27.35), (13.47, 23.5), D_MINUS_JOIN_VIA, (11.3, 20.4)], width)
    router.track("PA12", top, [(14.47, 27.35), (14.47, 27.1), (13.92, 26.55), (13.92, 23.2), (13.2, 22.48), (13.2, 20.4)],
                 width)
    for net, via in ESD_VIAS.items():
        router.track(net, top, [(via[0], 19.5), via], width)
        router.via(net, via)
    # the ESD array's ground pad, boxed in by the pair: a via into the plane. R8's ground pad joins C39's on L1 (C39's via
    # takes it to the plane), so it adds no void to the 3V3 bus band
    router.track("GND", top, [(ESD_GROUND_VIA[0], 22.3), ESD_GROUND_VIA], 0.3)
    router.via("GND", ESD_GROUND_VIA)
    router.track("GND", top, [(11.9, 24.15), (10.75, 24.15), (10.1, 23.5)], 0.3)
    # L4: B7's via down to its join with A7's track; from the ESD array's vias both runs west, down the channel and
    # under the body
    minus, plus = PAIR_CHANNEL["PA11"], PAIR_CHANNEL["PA12"]
    router.track("PA11", inner, [D_MINUS_CONTACT_VIA, (14.22, 24.2), (13.52, 23.5), D_MINUS_JOIN_VIA], width)
    router.via("PA11", D_MINUS_JOIN_VIA)
    router.track("PA11", inner, [ESD_VIAS["PA11"], (minus, 18.6), (minus, -5.75), RING_VIAS["PA11"]], width)
    router.track("PA12", inner, [ESD_VIAS["PA12"], (13.2, 18.0), (plus, 18.0), (plus, -4.85), RING_VIAS["PA12"]], width)
    # L1 at the MCU: each ring via to its pin; the pin's stub to its hole through the R inner gap below the hole
    for net, via in RING_VIAS.items():
        router.via(net, via)
    router.track("PA11", top, [RING_VIAS["PA11"], (12.6, -5.41)], width)
    router.track("PA12", top, [RING_VIAS["PA12"], (12.6, -4.91)], width)
    turn_minus, turn_plus = PAIR_TURN_UP["PA11"], PAIR_TURN_UP["PA12"]
    router.track("PA11", top, [(13.8, -5.41), (turn_minus, -5.41), (turn_minus, -2.54), (25.4, -2.54), (26.3, -1.7)],
                 width)
    router.track("PA12", top, [(13.8, -4.91), (turn_plus, -4.91), (turn_plus, 0.0), (25.4, 0.0), (26.3, 0.85)], width)


# NRST and SWO under the package body (document mm). Each drops through a via inside the pad ring at its pin, crosses on
# L4 and leaves under the right edge between pins 96 and 99, NRST below SWO; a short climb under the pad row (pins 96-108
# fan out on L1 and leave L4 free there), east on a shelf between the at-pin capacitors' vias, and up at x 16-17 to the
# holes' level. Keeping low and inboard leaves x 17-23 for the L4 traces into R inner 15-18 (from the pins below) and
# the area above the package for the top edge's L4 fan-out to rise through to R inner 20-27 above both [Task 9 ruling]
NRST_RING_VIA = (-6.6, -14.41)  # inboard of pin 27, between the at-pin vias at y -10.66 and -16.16
SWO_RING_VIA = (0.04, -1.15)  # inboard of pin 132: pin 130's stub bends left under pin 131, leaving pin 129's 3V3 via
# room on its own side (route_under_body_signals runs before route_decoupling_and_ground_vias, which places that via)
UNDER_BODY_EXIT = {"NRST": -7.0, "PB3": -6.5}  # y where each leaves under the right edge (pins 96-99 span -7.41..-5.91)
UNDER_BODY_CLIMB = {"NRST": 13.05, "PB3": 12.6}  # x of each short climb, under the right pad row
UNDER_BODY_SHELF = {"NRST": -5.3, "PB3": -4.85}  # y of each run east, between the vias at y -6.11 and -3.96
UNDER_BODY_RISE = {"NRST": 16.65, "PB3": 16.2}  # x of each climb to the holes, between the vias at x 15.21 and 17.48
SWO_WEDGE_VIA = (21.0, 13.4)  # SWO up to L1 where the L1 fan-out leaves the gap between PA14's and PA15's traces


def route_under_body_signals(router):
    """Footprint doc §8 "Routes under the package body": NRST (pin 27) and SWO (PB3, pin 130) on L4 inside the pad ring,
    out under the right edge between pins 96 and 99; NRST through the R inner gap 19/20 to R outer 20. Two traces at
    0.2/0.16 mm do not fit that gap, nor the strip between the rows, and PD2's L4 trace lands on R inner 20 from inboard,
    so SWO rises through one via into the L1 fan-out's free gap and passes the R inner gap 20/21 on L1 to R outer 21
    [Task 9 ruling]."""
    pcbnew = router.pcbnew
    top, inner = pcbnew.F_Cu, pcbnew.B_Cu
    nrst_exit, swo_exit = UNDER_BODY_EXIT["NRST"], UNDER_BODY_EXIT["PB3"]
    nrst_climb, swo_climb = UNDER_BODY_CLIMB["NRST"], UNDER_BODY_CLIMB["PB3"]
    nrst_shelf, swo_shelf = UNDER_BODY_SHELF["NRST"], UNDER_BODY_SHELF["PB3"]
    nrst_rise, swo_rise = UNDER_BODY_RISE["NRST"], UNDER_BODY_RISE["PB3"]
    # NRST: pin 27 to its ring via; on L4 east, diagonally up to the exit, out, along the shelf and up, east through the
    # gap below R inner 20 and into R outer 20 from below
    router.track("NRST", top, [(-7.6, -14.41), NRST_RING_VIA], SIGNAL_WIDTH)
    router.via("NRST", NRST_RING_VIA)
    turn = nrst_exit - NRST_RING_VIA[1]  # the 45 degree climb's run
    router.track("NRST", inner, [NRST_RING_VIA, (10.41 - turn, NRST_RING_VIA[1]), (10.41, nrst_exit), (nrst_climb, nrst_exit),
                                 (nrst_climb, nrst_shelf), (nrst_rise, nrst_shelf), (nrst_rise, 12.7), (25.4, 12.7),
                                 (26.1, 13.4)], SIGNAL_WIDTH)
    # SWO: pin 130 to its ring via; on L4 south, under the USB pair's corner, out above NRST and up inside it to the
    # wedge via; on L1 through the gap above R inner 20 into R outer 21 from below
    router.track("PB3", top, [(0.79, -0.1), (0.79, -0.4), SWO_RING_VIA], SIGNAL_WIDTH)
    router.via("PB3", SWO_RING_VIA)
    router.track("PB3", inner, [SWO_RING_VIA, (SWO_RING_VIA[0], swo_exit), (swo_climb, swo_exit), (swo_climb, swo_shelf),
                                (swo_rise, swo_shelf), (swo_rise, SWO_WEDGE_VIA[1]), SWO_WEDGE_VIA], SIGNAL_WIDTH)
    router.via("PB3", SWO_WEDGE_VIA)
    router.track("PB3", top, [SWO_WEDGE_VIA, (22.84, 15.24), (25.4, 15.24), (26.2, 16.04)], SIGNAL_WIDTH)


# The VIN ideal-diode controller's charge pump (power-path doc §3.6), document mm [Task 10 ruling]. C41 and C42 stand
# beside U3, VCAP pads level with VCAP pin 1 and VIN pads level with EN pin 3 (also VIN), so the VCAP joins are laid
# before any VIN branch can wall pin 1 in. GND pin 2 leaves down between U3's pad rows into the GND pad of R5 (BOOT0's
# pull-down, below U3) and on to a via east of R5, clear of the L3 3V3 trunk and of BOOT0's L4 lane past R5 [Task 10
# ruling]. The remaining route joins the VIN pads to the rest of VIN (round C42 and C45, over U3 to ANODE pin 6)
VIN_CONTROLLER_TRACKS = [("VIN_CHARGE_PUMP", [(-11.81, 10.678), (-10.2, 10.678), (-8.438, 10.853)], SIGNAL_WIDTH),
                         ("VIN", [(-11.81, 9.128), (-10.2, 9.128), (-8.438, 8.953)], SUPPLY_WIDTH),
                         ("GND", [(-8.438, 9.903), (-7.3, 9.903), (-7.3, 7.4)], SIGNAL_WIDTH),
                         ("GND", [(-7.19, 7.0), (-6.0, 7.45)], STUB_WIDTH)]
VIN_CONTROLLER_VIAS = [("GND", (-6.0, 7.45))]


def route_vin_controller(router):
    """Joins U3's VCAP pin to C41 and C42, their VIN pads to EN pin 3, and GND pin 2 to a via (VIN_CONTROLLER_*). Stops
    if a piece does not fit."""
    pcbnew = router.pcbnew
    expect_placement(router, ("U3", "R5"))
    blocked = [(net, start, end) for net, points, width in VIN_CONTROLLER_TRACKS
               for start, end in zip(points, points[1:]) if not router.stub_fits(start, end, net, width)]
    blocked += [(net, point) for net, point in VIN_CONTROLLER_VIAS if not router.via_fits(point, net)]
    if blocked:
        raise SystemExit(f"{router.name}: VIN controller copper blocked at {blocked}")
    for net, points, width in VIN_CONTROLLER_TRACKS:
        router.track(net, pcbnew.F_Cu, points, width)
    for net, point in VIN_CONTROLLER_VIAS:
        router.via(net, point)


# VDD pins with no capacitor of their own, each joined to a neighbouring 3V3 branch on L1 (document mm) [Task 10
# ruling]. Pin 142 sits between pin 141's GND via inside the pad ring and C20's VCAP pad outside: it goes out over pin
# 143's toe, 0.16 mm from it and from C20, and ends in pin 144's pad (pin 144's own join to C21 is freerouted, so its
# path varies). A branch inside the MCU box (check_board's supply rule)
LONE_SUPPLY_PIN_BRANCHES = {"142": [(-5.21, 0.5), (-5.21, 1.5125), (-6.21, 1.5125), (-6.21, 0.5)]}


def route_lone_supply_pins(router):
    """Blocks doc §4 B1: each LONE_SUPPLY_PIN_BRANCHES pin joins 3V3 copper on L1, after the decoupling joins it lands
    on. Stops if a segment does not fit."""
    pcbnew = router.pcbnew
    for number, points in LONE_SUPPLY_PIN_BRANCHES.items():
        blocked = [(start, end) for start, end in zip(points, points[1:])
                   if not router.stub_fits(start, end, "3V3", SIGNAL_WIDTH)]
        if blocked:
            raise SystemExit(f"{router.name}: pin {number} branch blocked at {blocked}")
        router.track("3V3", pcbnew.F_Cu, points, SIGNAL_WIDTH)


# The backup diode's 3V3 feed [layout agent, 2026-12-10]. The 3V3 pour ends 4.6 mm right of the diode's 3V3 pad, so no
# L3 copper lies under the pad and the plane drop finds no spot for it (route_remaining.drop_plane_pads). Left to the
# supply run, the autorouter fed the pad from the SMPS input capacitor: 15 mm, two vias, and 2.9 mm of it on L1 between
# the SMPS inductor's pads (the board of commit d87ed32). A via between the diode's two lower pads takes the pad to L3
# instead. L3 is empty from there to the pour: the reset branch climbs left of the via, 1.2 mm from it.
BACKUP_FEED_VIA_DROP = 0.27  # mm from the two pads' row, away from the body. There the via clears the diode's courtyard
# (0.01 mm) and PF7's L4 escape route (0.17 mm, where the rule asks 0.16 mm). It stands 0.35 mm from each pad
BACKUP_FEED_INTO_POUR = 0.6  # mm, the L3 track's end inside the pour's edge, as the neck's end is


def route_backup_diode_supply(router):
    """Blocks doc §4 B9: the backup diode's 3V3 pad to the L3 pour. One via between the diode's 3V3 pad and its unused
    pad, BACKUP_FEED_VIA_DROP beyond their row on the side away from the body. An L1 stub from the pad to the via. One
    straight L3 track from the via into the pour's left edge. No copper on L4. Stops if the diode does not stand beside
    the pour's left edge, or if a piece does not fit."""
    pcbnew = router.pcbnew
    width = router.design("Supply track width")
    diode = designator("Backup diode")
    pads = {row["Pin name"]: router.pad(diode, row["Pin number"]) for row in design_sources.read_connections()
            if row["Designator"] == diode}
    anode, spare, cathode = (router.at(pads[name]) for name in ("A", "NC", "K"))
    middle = ((anode[0] + spare[0]) / 2, (anode[1] + spare[1]) / 2)
    reach = distance(cathode, middle)
    via = (middle[0] + (middle[0] - cathode[0]) / reach * BACKUP_FEED_VIA_DROP,
           middle[1] + (middle[1] - cathode[1]) / reach * BACKUP_FEED_VIA_DROP)
    left, _, bottom, top = pour_box(router)
    if not (via[0] < left and bottom < via[1] < top):
        raise SystemExit(f"{router.name}: {diode} does not stand beside the pour's left edge. Its via spot is "
                         f"({via[0]:.3f}, {via[1]:.3f}). The edge is x {left:.2f}, y {bottom:.2f} to {top:.2f}.")
    stub = pad_stub(pad_box(pads["A"]), via, NODE_STUB_INSET)
    end = (left + BACKUP_FEED_INTO_POUR, via[1])
    blocked = [(start, finish) for start, finish in zip(stub, stub[1:])
               if not router.stub_fits(start, finish, "3V3", width)]
    if not router.stub_fits(via, end, "3V3", width, layer=pcbnew.In2_Cu):
        blocked.append((via, end))
    if not router.via_fits(via, "3V3"):
        blocked.append(via)
    if blocked:
        raise SystemExit(f"{router.name}: the feed is blocked at {blocked}")
    router.track("3V3", pcbnew.F_Cu, stub, width)
    router.via("3V3", via)
    router.track("3V3", pcbnew.In2_Cu, [via, end], width)


# SWDIO (PA13, pin 102) on L1 (document mm) [Task 10 ruling]. Boxed in by the VCORE spoke to pin 103 under the body,
# PA12's stub below and pin 103's capacitor C16 at the pad toe, it runs east under C16 (raised 0.2 mm for it), up inside
# the USB pair's turn, and between R inner 17 and 18 into R outer 18
SWDIO_ROUTE = [(13.8, -4.41), (14.05, -4.41), (14.15, -4.51), (21.4, -4.51), (21.4, 7.62), (25.4, 7.62),
               (26.67, 8.89)]


def route_swdio(router):
    """Footprint doc §8 debug cluster: SWDIO from pin 102 to R outer 18 on L1 (SWDIO_ROUTE), before the at-pin vias, which
    must leave its path. Stops if a segment does not fit."""
    pcbnew = router.pcbnew
    expect_placement(router, ("C16",))
    blocked = [(start, end) for start, end in zip(SWDIO_ROUTE, SWDIO_ROUTE[1:])
               if not router.stub_fits(start, end, "PA13", SIGNAL_WIDTH)]
    if blocked:
        raise SystemExit(f"{router.name}: SWDIO_ROUTE blocked at {blocked}")
    router.track("PA13", pcbnew.F_Cu, SWDIO_ROUTE, SIGNAL_WIDTH)


# NRST's RESET branch on L3 (document mm). The doc's climb at x -14..-16 runs into the SMPS block's ground vias (x -14.94
# and -15.89); x -17.15 passes between the via columns at x -16.39 and -17.92 [Task 9 ruling]
RESET_CLIMB_X = -17.15
RESET_BUTTON_VIA = (-18.5, 14.9)  # below the button's lower NRST pad, beside the ESD diode's NRST pin, inboard of x -19
RESET_CLIMB_TOP = RESET_BUTTON_VIA[1] - (RESET_CLIMB_X - RESET_BUTTON_VIA[0])  # where the 45 degree jog onto the via starts
# the climb is laid after the SMPS group's vias, which stand either side of it [owner decision 1 (c), 2026-12-10]
VIA_FREE_LANES["NRST reset climb"] = (RESET_CLIMB_X - SIGNAL_WIDTH / 2, RESET_CLIMB_X + SIGNAL_WIDTH / 2,
                                      NRST_RING_VIA[1], RESET_CLIMB_TOP)


def route_reset_branch(router):
    """Footprint doc §8 "NRST's RESET branch": from NRST's via inside the pad ring, a stub on L3 west out of the 3V3 pour
    (a dead-end notch), a climb outside the pour, under L2, clear of the neck, to a via at the RESET button; on L1 to the
    button's NRST pad and to the ESD diode's NRST pin beside it."""
    pcbnew = router.pcbnew
    expect_placement(router, ("SW1", "D5"))
    top, layer3 = pcbnew.F_Cu, pcbnew.In2_Cu
    router.track("NRST", layer3, [NRST_RING_VIA, (RESET_CLIMB_X, NRST_RING_VIA[1]),
                                  (RESET_CLIMB_X, RESET_CLIMB_TOP), RESET_BUTTON_VIA], SIGNAL_WIDTH)
    router.via("NRST", RESET_BUTTON_VIA)
    router.track("NRST", top, [RESET_BUTTON_VIA, (RESET_BUTTON_VIA[0], 15.9)], SIGNAL_WIDTH)  # the lower pad's bottom end
    router.track("NRST", top, [RESET_BUTTON_VIA, (-17.55, 13.95), (-17.55, 12.6)], SIGNAL_WIDTH)  # the diode's pin 1


# The in-line rail holes' joins to their half-pitch holes (footprint doc §2: the two rail groups are wired together),
# document mm, in order, each piece a track (net, layer, points, width) or a via (net, point) [Task 10 rulings]. Left
# to the remaining route, the supply run took RAIL_GND round the right side through the fan. Each hole column is joined
# on L1; on L4 both rails run east to the bottom pad row's seam (pins 60 and 61, where the left fan turns west and the
# right fan east), VIN west of RAIL_GND, and north under the package. Each hops NRST on L1 inside the trunk's east
# sector, runs north-west on L4 under the trunk's north-east spoke, hops PB3 on L1 inside its north sector, and crosses
# the top pad row on L4 just west of the USB pair's split (VIN under pin 126, RAIL_GND between 125 and 124). North of
# the package each runs on L4 to its half-pitch hole: fed from the in-line end, a surge meets the VIN TVS before the
# ideal diode and the ground leg (power-path doc §2.2, §2.5). Placed before the at-pin vias, which must leave its path,
# and after the under-body signals it hops.
#
# Widths [owner, 2026-12-10: "widen"; the legs were 0.4 mm for most of their length, 87 and 84 mOhm]: each leg is as
# wide as its surroundings leave, and check_board.py's in-line rail check holds its resistance to a limit. The narrow
# places, south to north: VIN's 0.6 mm neck between PE10's lane and the first RAIL_GND hole; 0.6 mm each through the
# seam, VIN held on its west by PE10's lane and via and RAIL_GND kept inside pin 63 (the check's crossing rule), which
# leaves L4 east of it to the pins the remaining route still has to bring out; 0.7 mm each on the second hop and up
# through the top pad row, between pin 128's ground via and the USB pair. Elsewhere 1.0 to 1.5 mm. RAIL_GND steps 0.4 mm
# east on either side of the seam so that both can be 1.0 mm there, and VIN narrows before RAIL_GND steps in.
#
# Each change of layer is two vias 0.8 mm apart along the track, with the track on both layers between them: either
# via carries the rail alone, and together they halve the barrel's share. Both diagonals under the package run at 45
# degrees, 1.2 mm apart, and every bend of every piece is 45 degrees (track_bends.py); a turn sharper than that lies
# under a via.
INLINE_RAIL_PIECES = [
    # VIN: the hole column, then the neck north of the first RAIL_GND hole and east to the seam
    ("VIN", "F.Cu", [(-1.27, -34.29), (-1.27, -31.75), (-1.27, -29.21)], 1.5),
    ("VIN", "B.Cu", [(-1.27, -29.21), (0.045, -27.895), (5.34, -27.895), (5.84, -27.395)], 0.6),
    ("VIN", "B.Cu", [(5.84, -27.395), (5.84, -24.75)], 1.0),
    ("VIN", "B.Cu", [(5.84, -24.75), (5.84, -17.55)], 0.6),  # the seam
    ("VIN", "B.Cu", [(5.84, -17.55), (5.84, -13.25)], 1.0),
    # the first hop, over NRST: up between the trunk's south-east spoke (L1) and NRST (L4)
    ("VIN", (5.84, -13.25)), ("VIN", (5.84, -12.45)),
    ("VIN", "B.Cu", [(5.84, -13.25), (5.84, -12.45)], 0.6), ("VIN", "F.Cu", [(5.84, -13.25), (5.84, -12.45)], 0.6),
    ("VIN", "F.Cu", [(5.84, -12.45), (5.84, -10.64)], 1.0),
    ("VIN", (5.84, -10.64)), ("VIN", (5.274, -10.074)),
    ("VIN", "F.Cu", [(5.84, -10.64), (5.274, -10.074)], 0.6), ("VIN", "B.Cu", [(5.84, -10.64), (5.274, -10.074)], 0.6),
    # north-west under the trunk's north-east spoke, then the second hop, over PB3
    ("VIN", "B.Cu", [(5.274, -10.074), (3.206, -8.006)], 1.0),
    ("VIN", (3.206, -8.006)), ("VIN", (2.64, -7.44)),
    ("VIN", "B.Cu", [(3.206, -8.006), (2.64, -7.44)], 0.6), ("VIN", "F.Cu", [(3.206, -8.006), (2.64, -7.44)], 0.6),
    ("VIN", "F.Cu", [(2.64, -7.44), (2.64, -5.85)], 0.7),
    ("VIN", (2.64, -5.85)), ("VIN", (2.64, -5.05)),
    ("VIN", "F.Cu", [(2.64, -5.85), (2.64, -5.05)], 0.6), ("VIN", "B.Cu", [(2.64, -5.85), (2.64, -5.05)], 0.6),
    # through the top pad row, then west of RAIL_GND to the half-pitch hole
    ("VIN", "B.Cu", [(2.64, -5.05), (2.64, 0.7), (1.9, 1.44)], 0.7),
    ("VIN", "B.Cu", [(1.9, 1.44), (1.9, 9.3), (0.9, 10.3)], 1.3),  # each diagonal is longer than its track is wide
    ("VIN", "B.Cu", [(0.9, 10.3), (-0.75, 10.3), (-2.25, 11.8), (-2.25, 26.96)], 2.0),
    ("VIN", "B.Cu", [(-2.25, 26.96), (-1.27, 27.94)], 1.0),
    # RAIL_GND: the hole column, east below VIN's neck, then north outside VIN
    ("RAIL_GND", "F.Cu", [(1.27, -34.29), (1.27, -31.75), (1.27, -29.21)], 1.5),
    ("RAIL_GND", "B.Cu", [(1.27, -29.21), (6.29, -29.21)], 1.5),
    ("RAIL_GND", "B.Cu", [(6.29, -29.21), (7.04, -28.46), (7.04, -24.4)], 1.0),
    ("RAIL_GND", "B.Cu", [(7.04, -24.4), (6.64, -24.0), (6.64, -18.3), (7.04, -17.9)], 0.6),  # the seam
    ("RAIL_GND", "B.Cu", [(7.04, -17.9), (7.04, -12.85)], 1.0),
    ("RAIL_GND", (7.04, -12.85)), ("RAIL_GND", (7.04, -12.05)),
    ("RAIL_GND", "B.Cu", [(7.04, -12.85), (7.04, -12.05)], 0.6),
    ("RAIL_GND", "F.Cu", [(7.04, -12.85), (7.04, -12.05)], 0.6),
    ("RAIL_GND", "F.Cu", [(7.04, -12.05), (7.04, -10.143), (6.658, -9.761)], 1.0),
    ("RAIL_GND", (6.658, -9.761)), ("RAIL_GND", (6.092, -9.195)),
    ("RAIL_GND", "F.Cu", [(6.658, -9.761), (6.092, -9.195)], 0.6),
    ("RAIL_GND", "B.Cu", [(6.658, -9.761), (6.092, -9.195)], 0.6),
    ("RAIL_GND", "B.Cu", [(6.092, -9.195), (4.626, -7.729)], 1.0),
    ("RAIL_GND", (4.626, -7.729)), ("RAIL_GND", (4.06, -7.163)),
    ("RAIL_GND", "B.Cu", [(4.626, -7.729), (4.06, -7.163)], 0.6),
    ("RAIL_GND", "F.Cu", [(4.626, -7.729), (4.06, -7.163)], 0.6),
    ("RAIL_GND", "F.Cu", [(4.06, -7.163), (3.54, -6.643), (3.54, -5.85)], 0.7),
    ("RAIL_GND", (3.54, -5.85)), ("RAIL_GND", (3.54, -5.05)),
    ("RAIL_GND", "F.Cu", [(3.54, -5.85), (3.54, -5.05)], 0.6), ("RAIL_GND", "B.Cu", [(3.54, -5.85), (3.54, -5.05)], 0.6),
    ("RAIL_GND", "B.Cu", [(3.54, -5.05), (3.54, 2.0), (3.3, 2.24)], 0.7),
    ("RAIL_GND", "B.Cu", [(3.3, 2.24), (3.3, 12.75), (1.27, 14.78)], 1.1),
    ("RAIL_GND", "B.Cu", [(1.27, 14.78), (1.27, 27.94)], 1.9),
]



def layer_ids(pcbnew):
    """The copper layers a piece table may name, by KiCad layer name."""
    return {"F.Cu": pcbnew.F_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}

def route_inline_rails(router):
    """Joins each in-line rail hole to the rest of its net along INLINE_RAIL_PIECES, each piece checked against the
    copper already there (the earlier pieces included). Stops if a piece does not fit."""
    pcbnew = router.pcbnew
    layers = layer_ids(pcbnew)
    microcontroller = design_sources.microcontroller_designator()
    blocked = []
    for piece in INLINE_RAIL_PIECES:
        if len(piece) == 2:
            net, point = piece
            if not router.via_fits(point, net, ignore_courtyards=(microcontroller,)):
                blocked.append((net, point))
            router.via(net, point)
            continue
        net, layer, points, width = piece
        blocked += [(net, layer, start, end) for start, end in zip(points, points[1:])
                    if not router.stub_fits(start, end, net, width, layer=layers[layer])]
        router.track(net, layers[layer], points, width)
    if blocked:
        raise SystemExit(f"{router.name}: in-line rail copper blocked at {blocked}")


# The protection chips' five signals (document mm) [Task 9 ruling]. The TPS25940A-Q1 sits below the L3 3V3-hole bus band
# (y 19.9-26.9) while IMON's, FLT's and DEVSLP's holes lie above it, so those three hop the band: on L1 from their pins to a
# via just above the USB pair's L4 run, north on L4 inside the pair's hook (no fan-out runs there), west below J1's left
# shield legs and up through a via in the column left of them (PROTECTION_COLUMN_X). West-to-east order is
# DEVSLP, FLT, IMON at the
# pins and on L4; in the column FLT is lowest and DEVSLP highest, so nothing crosses. On L3: FLT east just above the band
# and below J1's lower legs, into the strip between the hole rows through R inner gap 25/26 (the first above the band) and
# down it into R inner 19 from outboard; IMON east under J1 between its vias and its upper legs, up the corridor into
# R inner 28; DEVSLP north and west along the +y edge into L inner 28. PGOOD drops to L3 below U5, leaves the pocket the
# bus, its neck and the pour close round U5 through the slot between the pour's top and the bus's bottom, and runs down
# beside the pour into R inner 10. PG crosses over the bus's left end and down the left corridor, outboard of the RESET
# branch, into L inner 19.
PROTECTION_DOWN_VIAS = {"USB_LOW_CURRENT_MODE": (9.1, 19.6), "USB_FAULT": (9.8, 19.2), "USB_CURRENT_MONITOR": (10.5, 19.6)}
# mm: x of the column of up vias. The VBUS track (VBUS_DOWN_X) runs between the column and J1's left rear shield leg,
# so the column stands 0.8 mm left of it [layout agent, 2026-12-12; it was 7.9, when the VBUS track ran at 8.7]
PROTECTION_COLUMN_X = 7.6
PROTECTION_UP_VIAS = {"USB_FAULT": (PROTECTION_COLUMN_X, 27.5), "USB_CURRENT_MONITOR": (PROTECTION_COLUMN_X, 28.3),
                      "USB_LOW_CURRENT_MODE": (PROTECTION_COLUMN_X, 29.1)}
PGOOD_VIA = (9.3, 13.35)  # between OUT pin 6 and the output capacitor's link, in U5's courtyard margin: pin 2 reaches
# no spot outside it on L1 (DEVSLP's link to its pull-down above, the OUT link below)
FLT_RUN_Y = 27.1  # just above the bus band (26.9), 0.18 mm below J1's lower shield legs (27.38)
IMON_RUN_Y = 31.0  # between J1's vias (tops at 30.55) and its upper shield legs (31.49)
DEVSLP_RUN_Y = 34.6  # above the ORed node's upper L3 area (34.0) and the rail holes, 0.86 mm inside the edge
PGOOD_RUN_Y = 3.125  # the slot between the 3V3 pour's top (2.84) and the bus's bottom (3.41)
# The USB ideal-diode controller's charge pump (power-path doc §3.6), document mm [Task 10 ruling]. C43 stands below
# C44, pad for pad. VCAP pin 1 is walled in on L1 by VBUS_PROTECTED (over the package to the USB MOSFET's source and
# down its west side to EN pin 3), so it leaves by a via between U4's pad columns, clear of pin 1's soldermask opening,
# runs east on L4 and comes up between the two VCAP pads' ends. The capacitors' VBUS_PROTECTED pads are joined to each
# other; the remaining route joins them to the rest of the net. A track piece is (net, layer, points, width); a via
# piece is (net, point, courtyards it may enter)
USB_CONTROLLER_TRACKS = [("USB_CHARGE_PUMP", "F.Cu", [(4.585, 9.05), (5.6, 9.05)], SIGNAL_WIDTH),
                         ("USB_CHARGE_PUMP", "B.Cu", [(5.6, 9.05), (7.4, 9.05), (8.05, 8.4)], SIGNAL_WIDTH),
                         ("USB_CHARGE_PUMP", "F.Cu", [(8.64, 9.181), (8.05, 8.4), (8.64, 7.6)], SIGNAL_WIDTH),
                         ("VBUS_PROTECTED", "F.Cu", [(10.19, 7.6), (10.19, 9.181)], SUPPLY_WIDTH)]
USB_CONTROLLER_VIAS = [("USB_CHARGE_PUMP", (5.6, 9.05), ("U4",)),
                       ("USB_CHARGE_PUMP", (8.05, 8.4), ("U4", "C43", "C44"))]


def lay_pieces(router, what, tracks, vias):
    """Lays the track pieces (net, layer name, points, width) and via pieces (net, point, courtyards it may enter), or
    stops, laying nothing, if any piece does not fit."""
    pcbnew = router.pcbnew
    layers = layer_ids(pcbnew)
    blocked = [(net, layer, start, end) for net, layer, points, width in tracks
               for start, end in zip(points, points[1:])
               if not router.stub_fits(start, end, net, width, layer=layers[layer])]
    blocked += [(net, point) for net, point, courtyards in vias
                if not router.via_fits(point, net, ignore_courtyards=courtyards)]
    if blocked:
        raise SystemExit(f"{router.name}: {what} copper blocked at {blocked}")
    for net, layer, points, width in tracks:
        router.track(net, layers[layer], points, width)
    for net, point, _ in vias:
        router.via(net, point)


def route_usb_controller(router):
    """Joins U4's VCAP pin to C43 and C44, and their VBUS_PROTECTED pads to each other (USB_CONTROLLER_*). Stops if a
    piece does not fit."""
    expect_placement(router, ("U4", "C43", "C44"))
    lay_pieces(router, "USB controller", USB_CONTROLLER_TRACKS, USB_CONTROLLER_VIAS)


# The USB switch's settings (TPS25940A-Q1 datasheet §12.1, p. 40: the parts close to their pins, the ILIM trace as short
# as possible), document mm [Task 10 ruling]. ILIM pin 17 and dVdT pin 18 face U6 and the USB pair, OVP pin 15 faces the
# TVS, and no part fits beside them, so each net hops once past the switch's east side. R18 stands turned below the
# switch's south-east corner, ILIM pad up, so ILIM drops straight down on L4. dVdT and OVP hop on L3, outside the 3V3
# pour, which leaves the L4 corridor east of ILIM's hop (x 13.45 to PB3's climb at 16.1) to the top-right inner bus
# (footprint doc §8: pins 114-123 to R inner 20-27 on L4); while they hopped on L4 the corridor held four of its eight
# lanes [Task 10 ruling, re-laying 31474c7's]. dVdT runs east above the pins, down on L3 and in to a via beside C49; OVP
# drops on L3 inside dVdT to a via beside R18, and on L1 joins R17, C50 and R16's OVP pad.
USB_SWITCH_SETTING_TRACKS = [
    ("USB_CURRENT_LIMIT_SET", "F.Cu", [(11.901, 17.197), (13.1, 17.2)], SIGNAL_WIDTH),
    ("USB_CURRENT_LIMIT_SET", "B.Cu", [(13.1, 17.2), (13.15, 17.15), (13.15, 12.9)], SIGNAL_WIDTH),
    ("USB_CURRENT_LIMIT_SET", "F.Cu", [(13.15, 12.9), (13.2125, 11.6)], SIGNAL_WIDTH),
    ("USB_SWITCH_RAMP", "F.Cu", [(11.401, 17.197), (11.401, 17.485), (11.69, 17.774), (13.8, 17.774)], SIGNAL_WIDTH),
    ("USB_SWITCH_RAMP", "In2.Cu", [(13.8, 17.774), (14.75, 16.824), (14.75, 10.2), (13.45, 10.2), (12.75, 9.5)],
     SIGNAL_WIDTH),
    ("USB_SWITCH_RAMP", "F.Cu", [(12.75, 9.5), (13.546, 9.685)], SIGNAL_WIDTH),
    ("USB_OVERVOLTAGE_SENSE", "F.Cu", [(12.551, 16.047), (13.75, 16.3), (13.8, 16.69)], SIGNAL_WIDTH),
    ("USB_OVERVOLTAGE_SENSE", "In2.Cu", [(13.8, 16.69), (13.8, 12.2), (12.5, 10.9), (12.5, 10.35)], SIGNAL_WIDTH),
    ("USB_OVERVOLTAGE_SENSE", "F.Cu", [(12.5, 10.35), (12.75, 10.6), (14.26, 10.6), (14.902, 11.244)], SIGNAL_WIDTH),
    ("USB_OVERVOLTAGE_SENSE", "F.Cu", [(14.8625, 13.021), (14.902, 11.244)], SIGNAL_WIDTH),
    ("USB_OVERVOLTAGE_SENSE", "F.Cu", [(14.8625, 13.254), (16.6375, 15.029)], SIGNAL_WIDTH)]
USB_SWITCH_SETTING_VIAS = [("USB_CURRENT_LIMIT_SET", (13.1, 17.2), ("U5",)),
                           ("USB_CURRENT_LIMIT_SET", (13.15, 12.9), ("U5",)),
                           ("USB_SWITCH_RAMP", (13.8, 17.774), ()), ("USB_SWITCH_RAMP", (12.75, 9.5), ("C49",)),
                           ("USB_OVERVOLTAGE_SENSE", (13.8, 16.69), ()), ("USB_OVERVOLTAGE_SENSE", (12.5, 10.35), ())]


def route_usb_switch_settings(router):
    """Joins U5's ILIM, dVdT and OVP pins to R18, C49 and the OVP resistors and capacitor (USB_SWITCH_SETTING_*). Stops
    if a piece does not fit."""
    expect_placement(router, ("U5", "R18", "C49", "R16", "R17", "C50"))
    lay_pieces(router, "USB switch settings", USB_SWITCH_SETTING_TRACKS, USB_SWITCH_SETTING_VIAS)


PGOOD_DOWN_X = 21.9  # between the pour's right edge (20.54) and the R inner pads (23.28)
PG_RUN_Y, PG_DOWN_X = 31.5, -20.5  # above the bus's left end (31.0); outboard of its left edge (-19.89)


def route_protection_signals(router):
    """Footprint doc §8 "Protection-chip signal routes, all on L3 outside the pour", as far as the placement allows: L3
    from |x| 19 outward and wherever they meet the fan-out; IMON, FLT and DEVSLP hop the 3V3-hole bus on L4 inside the USB
    pair's hook [Task 9 ruling]."""
    pcbnew = router.pcbnew
    expect_placement(router, ("U5", "R19", "J1", "C39", "C43", "C46", "U6"))
    top, layer3, inner = pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
    width = SIGNAL_WIDTH

    def hole(name):
        return router.at(router.pad(design_sources.MODULE_HOLES_REFERENCE, name))

    def pin(designator, number):
        return router.at(router.pad(designator, number))

    down, up = PROTECTION_DOWN_VIAS, PROTECTION_UP_VIAS
    strip_x = (hole("R-inner-19")[0] + hole("R-outer-19")[0]) / 2
    gap_y = (hole("R-inner-25")[1] + hole("R-inner-26")[1]) / 2
    # DEVSLP: the pull-down and the pin, then north beside the pull-down's GND pad to its via
    devslp, devslp_pin, pull_down = "USB_LOW_CURRENT_MODE", pin("U5", 1), pin("R19", 1)
    router.track(devslp, top, [pull_down, (pull_down[0], devslp_pin[1]), devslp_pin], width)
    router.track(devslp, top, [(down[devslp][0], devslp_pin[1]), down[devslp]], width)
    # FLT and IMON: up and to the left from the top pins, IMON outside FLT
    flt, flt_pin = "USB_FAULT", pin("U5", 20)
    router.track(flt, top, [flt_pin, (flt_pin[0], 17.55), (down[flt][0], 17.55 + flt_pin[0] - down[flt][0]), down[flt]],
                 width)
    imon, imon_pin = "USB_CURRENT_MONITOR", pin("U5", 19)
    router.track(imon, top, [imon_pin, (imon_pin[0], 17.6), (down[imon][0], 17.6 + imon_pin[0] - down[imon][0]),
                             down[imon]], width)
    for net in (devslp, flt, imon):
        router.via(net, down[net])
    # L4: north inside the pair's hook, west below J1's left legs and C39's ground via, up to the column
    devslp_x = PROTECTION_COLUMN_X - 0.6  # DEVSLP's L4 lane, left of FLT's, which runs down from the column
    router.track(devslp, inner, [down[devslp], (down[devslp][0], 20.6), (devslp_x, 20.6), (devslp_x, up[devslp][1]),
                                 up[devslp]], width)
    router.track(flt, inner, [down[flt], (down[flt][0], 21.2), (up[flt][0], 21.2), up[flt]], width)
    # IMON's L4 lane, right of the column: 0.6 mm from the left rear shield leg's pad, which is soldered on this side
    # [layout agent, 2026-12-12; at 8.6 it lay 0.41 mm from the pad]
    imon_x = PROTECTION_COLUMN_X + 0.8
    router.track(imon, inner, [down[imon], (down[imon][0], 22.7), (imon_x, 22.7), (imon_x, up[imon][1]), up[imon]],
                 width)
    for net in (devslp, flt, imon):
        router.via(net, up[net])
    # L3 above the band
    turn = up[flt][1] - FLT_RUN_Y
    router.track(flt, layer3, [up[flt], (up[flt][0] + turn, FLT_RUN_Y), (hole("R-inner-25")[0] - 0.85 - (gap_y - FLT_RUN_Y),
                                                                           FLT_RUN_Y),
                               (hole("R-inner-25")[0] - 0.85, gap_y), (strip_x, gap_y),
                               (strip_x, hole("R-inner-19")[1] + 0.7), (strip_x - 0.7, hole("R-inner-19")[1])], width)
    right_inner_28 = hole("R-inner-28")
    router.track(imon, layer3, [up[imon], (8.6, up[imon][1]), (8.6, IMON_RUN_Y), (19.6, IMON_RUN_Y),
                                (19.6, right_inner_28[1] - 0.6), (20.2, right_inner_28[1]), right_inner_28], width)
    left_inner_28 = hole("L-inner-28")
    router.track(devslp, layer3, [up[devslp], (up[devslp][0], DEVSLP_RUN_Y),
                                  (left_inner_28[0] + DEVSLP_RUN_Y - left_inner_28[1], DEVSLP_RUN_Y), left_inner_28], width)
    # PGOOD: west off the pin, down beside the left pins to its via; on L3 out of the pocket and down to R inner 10
    pgood, pgood_pin = "USB_POWER_GOOD", pin("U5", 2)
    router.track(pgood, top, [pgood_pin, (9.15, pgood_pin[1]), (9.15, PGOOD_VIA[1] + 0.15), PGOOD_VIA], width)
    router.via(pgood, PGOOD_VIA)
    right_inner_10 = hole("R-inner-10")
    router.track(pgood, layer3, [PGOOD_VIA, (PGOOD_VIA[0], PGOOD_RUN_Y + 0.275), (PGOOD_VIA[0] + 0.275, PGOOD_RUN_Y),
                                 (PGOOD_DOWN_X, PGOOD_RUN_Y), (PGOOD_DOWN_X, right_inner_10[1]), right_inner_10], width)
    # PG: over the bus's left end, down the left corridor and into L inner 19 from inboard
    left_inner_19 = hole("L-inner-19")
    router.track("3V3_POWER_GOOD", layer3, [PG_VIA, (PG_VIA[0] - (PG_RUN_Y - PG_VIA[1]), PG_RUN_Y), (PG_DOWN_X, PG_RUN_Y),
                                            (PG_DOWN_X, left_inner_19[1]), left_inner_19], width)


# VCORE trunk (document mm along each pair's VSS pin: depth inward from its pad centre, sideways from its line)
CORE_PAIRS = (("68", "70"), ("103", "105"), ("140", "143"))  # each VCAP pin with its VDDLDO pin (blocks doc §4 B5)
CORE_JOIN_DEPTH = 2.5  # the pair's join: past the VSS pin's GND via (1.2 in) and its clearance
CORE_STUB_SIDEWAYS = 0.7  # a pin's stub runs this far off the VSS line: clear of the GND via and of the next pad's corner
CORE_STUB_TURN = 0.1  # past the pad's inner end, the stub turns sideways (45 degrees) to CORE_STUB_SIDEWAYS
# pins whose stub keeps nearer the VSS line (mm): pin 140's runs straight down its own column, 0.5 mm off pin 141's,
# past pin 141's GND via (VSS_VIA_POINTS), leaving the strip west of it to PE1's escape via [Task 10 ruling]
CORE_STUB_SIDEWAYS_AT = {"140": 0.0}


def core_stub_sideways(number, offset):
    """How far off the VSS line (mm, signed like offset, the pin's own offset) pin number's CORE stub runs: at least
    CORE_STUB_SIDEWAYS, or CORE_STUB_SIDEWAYS_AT's distance for a pin it names."""
    return math.copysign(max(abs(offset), CORE_STUB_SIDEWAYS_AT.get(number, CORE_STUB_SIDEWAYS)), offset)
# pin 17's spoke starts on L4: from its via, east to a via this far left of the package centre, then L1. Between the
# left pads' inner ends and that via, L1 stays open for the left row's stubs north past pin 17 [Task 10 ruling]
CORE_STAR_VIA_FROM_CENTRE = 4.5


# mm: where a pair's spoke runs along the join's row, the far pin's stub turns on to that row this far out. At 0.5 the
# turn lies 0.12 mm from PE3's escape lane on L1, which runs parallel to it; at 0.6 it clears it by 0.19
CORE_ROW_KNEE = 0.6
# mm past the fan-out area's east edge the row runs on before its spoke turns for the centre: the stage cuts that
# corner (track_bends.py), and from the edge itself the cut's diagonal lay 0.02 mm inside the area's corner
CORE_ROW_PAST = 0.1
STAR_KNEE = 0.8  # mm from the star's centre to each spoke's knee


def star_knees(centre, ends, reach):
    """Where each spoke of a star turns in to the centre, in the order of ends (the points the spokes come from). The
    knees lie `reach` from the centre on directions a quarter turn apart, so the spokes meet as a cross: the bend rule
    wants the tracks of a junction 90 degrees apart at least (track_bends.py). Each spoke takes the direction nearest
    its own, and the cross is turned so that the spokes bend least. Raises ValueError when two spokes want one
    direction or a spoke would turn more than the bend limit at its knee."""
    headings = [track_bends.heading(centre, end) for end in ends]
    best = None
    for tenths in range(900):
        base = tenths / 10.0
        quarters = [round((heading - base) / 90.0) for heading in headings]
        if len({quarter % 4 for quarter in quarters}) < len(ends):
            continue
        worst = max(abs(heading - base - 90.0 * quarter) for heading, quarter in zip(headings, quarters))
        if best is None or worst < best[0] - 1e-9:
            best = (worst, base, quarters)
    if best is None:
        raise ValueError(f"the star at {centre}: two of its spokes from {ends} want the same quarter")
    _, base, quarters = best
    knees = [(centre[0] + reach * math.cos(math.radians(base + 90.0 * quarter)),
              centre[1] + reach * math.sin(math.radians(base + 90.0 * quarter))) for quarter in quarters]
    for end, knee in zip(ends, knees):
        bend = track_bends.apart(track_bends.heading(end, knee), track_bends.heading(knee, centre))
        if bend > track_bends.BEND_LIMIT:
            raise ValueError(f"the star at {centre}: the spoke from {end} would turn {bend:.1f} degrees at its knee")
    return knees


def left_fan_area(router):
    """(left, right, bottom, top) in document mm: where the left row's lanes fan out under the body north of the VFBSMPS
    feed (design_sources.LEFT_FAN_EAST_EDGE_FROM_CENTRE)."""
    microcontroller = design_sources.microcontroller_designator()
    centre = document_point(router.footprints[microcontroller].GetPosition())
    lanes = [lane for net_lanes in router.signal_lanes().values() for lane in net_lanes]
    feed = router.at(router.pad(microcontroller, "17"))
    return (min(end[0] for _, end in lanes), centre[0] - design_sources.LEFT_FAN_EAST_EDGE_FROM_CENTRE,
            feed[1] + 1.0, max(start[1] for start, _ in lanes) - 1.0)


def route_core_supply_trunk(router):
    """Blocks doc §3 and §4 B5: VFBSMPS (17), VCAP 68/103/140 and VDDLDO 70/105/143 are one node, the SMPS output. Pin
    17 reaches the output capacitors through its via and the L4 feed (route_microcontroller_switching_supply); the other
    six pins join it here, on L1 inside the pad ring, where nothing else runs [Task 10 ruling]: on L4 the USB pair walls off
    pins 103/105, and the left row's L4 escape needs the rest. Each pair's two stubs leave the pads on either side of the
    VSS pin's GND via and meet past it; a CORE_WIDTH spoke from each join meets one from pin 17 at the package centre.
    Pin 17's spoke starts on L4, east from its via to a second via (CORE_STAR_VIA_FROM_CENTRE), so L1 between the left
    pads and that via stays open.

    Every junction keeps its tracks 90 degrees apart or more (track_bends.py): a pair's two stubs come in to the join at
    45 degrees to its VSS line, a quarter turn apart, and the spoke leaves between them; where the spoke runs along the
    join's row instead (the left row's fan-out area lies below it), the pin on the spoke's side runs straight down to
    the row and the other pin's stub turns on to the row and meets it there, as a tee; the spokes meet at the centre as a
    cross (star_knees)."""
    pcbnew = router.pcbnew
    microcontroller = design_sources.microcontroller_designator()
    centre = document_point(router.footprints[microcontroller].GetPosition())
    missing = []

    def track_checked(points, width, what):
        points = [point for index, point in enumerate(points) if index == 0 or math.dist(point, points[index - 1]) > 1e-3]
        for start, end in zip(points, points[1:]):
            if not router.stub_fits(start, end, "CORE_SUPPLY", width):
                missing.append(what)
                return
        router.track("CORE_SUPPLY", pcbnew.F_Cu, points, width)

    left, right, bottom, top = left_fan_area(router)
    spokes = []  # each spoke's points from its pair's join (or pin 17's second via) to where it turns for the centre
    for first, second in CORE_PAIRS:
        pads = {number: router.pad(microcontroller, number) for number in (first, second)}
        ground = next(pad for pad in router.footprints[microcontroller].Pads()
                      if str(pad.GetNetname()) == "GND" and int(first) < int(str(pad.GetNumber())) < int(second))
        line = router.at(ground)
        depth_unit = (inward(centre, line, 1.0)[0] - line[0], inward(centre, line, 1.0)[1] - line[1])
        side_unit = (-depth_unit[1], depth_unit[0])

        def point(depth, sideways):
            return (line[0] + depth * depth_unit[0] + sideways * side_unit[0],
                    line[1] + depth * depth_unit[1] + sideways * side_unit[1])

        join = point(CORE_JOIN_DEPTH, 0.0)
        stubs = {}  # pin number -> (how far off the VSS line its stub runs, the stub's points from the pad)
        for number, pad in pads.items():
            at = router.at(pad)
            offset = (at[0] - line[0]) * side_unit[0] + (at[1] - line[1]) * side_unit[1]
            sideways = core_stub_sideways(number, offset)
            turn = pad_half_length(pad) + CORE_STUB_TURN
            stubs[number] = (sideways, [at, point(turn, offset), point(turn + abs(sideways - offset), sideways)])
        if join[0] < right and bottom < join[1]:
            # a spoke from here would cross the left row's fan-out area: it runs along the join's row to the area's
            # east edge first, and the pair meets it as a tee on the line of the pin on that side
            row_end = (right + CORE_WIDTH / 2 + CORE_ROW_PAST, join[1])
            towards = math.copysign(1.0, (row_end[0] - join[0]) * side_unit[0] + (row_end[1] - join[1]) * side_unit[1])
            near = max(stubs, key=lambda number: stubs[number][0] * towards)
            tee = point(CORE_JOIN_DEPTH, stubs[near][0])
            for number, (sideways, points) in stubs.items():
                if number != near:
                    points = points + [point(CORE_JOIN_DEPTH - CORE_ROW_KNEE, sideways),
                                       point(CORE_JOIN_DEPTH, sideways + towards * CORE_ROW_KNEE)]
                track_checked(points + [tee], STUB_WIDTH, f"pin {number} stub")
            spokes.append([tee, row_end])
        else:
            for number, (sideways, points) in stubs.items():
                track_checked(points + [point(CORE_JOIN_DEPTH - abs(sideways), sideways), join], STUB_WIDTH,
                              f"pin {number} stub")
            spokes.append([join])

    feedback = document_point(min((item for item in router.board.GetTracks() if item.GetClass() == "PCB_VIA"
                                   and str(item.GetNetname()) == "CORE_SUPPLY"),
                                  key=lambda via: math.dist(document_point(via.GetPosition()),
                                                            router.at(router.pad(microcontroller, "17"))))
                                  .GetPosition())
    star_via = (centre[0] - CORE_STAR_VIA_FROM_CENTRE, feedback[1])
    if router.via_fits(star_via, "CORE_SUPPLY", ignore_courtyards=(microcontroller,)) and router.stub_fits(
            feedback, star_via, "CORE_SUPPLY", CORE_WIDTH, layer=pcbnew.B_Cu):
        router.track("CORE_SUPPLY", pcbnew.B_Cu, [feedback, star_via], CORE_WIDTH)
        router.via("CORE_SUPPLY", star_via)
        spokes.append([star_via])
    else:
        missing.append(f"star via at ({star_via[0]:.2f}, {star_via[1]:.2f})")
    try:
        knees = star_knees(centre, [points[-1] for points in spokes], STAR_KNEE)
    except ValueError as error:
        raise SystemExit(f"{router.name}: {error}")
    for points, knee in zip(spokes, knees):
        track_checked(points + [knee, centre], CORE_WIDTH, f"spoke from ({points[0][0]:.2f}, {points[0][1]:.2f})")
    if missing:
        print(f"route_core_supply_trunk: missing {missing}")


FUNCTIONS = {"route_3v3_pour_neck_and_hole_bus": route_3v3_pour_neck_and_hole_bus,
             "route_microcontroller_switching_supply": route_microcontroller_switching_supply,
             "route_high_speed_crystal": route_high_speed_crystal,
             "route_low_speed_crystal": route_low_speed_crystal,
             "route_analog_supply_and_reference": route_analog_supply_and_reference,
             "route_under_body_signals": route_under_body_signals,  # before the at-pin vias: they must leave its path
             "route_swdio": route_swdio,  # the same
             "route_reset_branch": route_reset_branch,
             "route_inline_rails": route_inline_rails,  # after the signals it hops, before the vias that must leave it
             "route_decoupling_and_ground_vias": route_decoupling_and_ground_vias,
             "route_lone_supply_pins": route_lone_supply_pins,
             "route_backup_diode_supply": route_backup_diode_supply,  # after the at-pin vias, which choose their spots
             "route_core_supply_trunk": route_core_supply_trunk,  # after the at-pin vias: it passes between them
             "route_regulator_loops": route_regulator_loops,
             "route_supply_path": route_supply_path,
             "route_vin_controller": route_vin_controller,
             "route_usb_controller": route_usb_controller,
             "route_usb_switch_settings": route_usb_switch_settings,
             "route_rail_ground_leg": route_rail_ground_leg,
             "route_usb_pair": route_usb_pair,
             "route_protection_signals": route_protection_signals}  # last: it threads between all the others


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Route the critical nets and planes.")
    parser.add_argument("--only", choices=sorted(FUNCTIONS) or None, help="run one routing function")
    parser.add_argument("--board", type=pathlib.Path, default=BOARD_PATH)
    options = parser.parse_args(arguments)
    design_sources.seed_uuids("route_critical")  # the same UUIDs every run [Task 10 ruling]
    import pcbnew
    board = pcbnew.LoadBoard(str(options.board))
    names = [options.only] if options.only else list(FUNCTIONS)
    routers = []
    for name in names:
        delete_group(board, GROUP_PREFIX + name)
        routers.append(Router(board, name))
        FUNCTIONS[name](routers[-1])
    # The corners are cut when every function has run: each function then meets the others' copper as it laid it,
    # and a corner inside another function's corner gets the same cut (track_bends.py holds the bend rule).
    print(f"{cut_bends(routers)} corners cut to the bend rule")
    for name, router in zip(names, routers):
        print(f"{name}: {router.finish()} items in {router.name}")
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    design_sources.save_board(options.board, board)
    return 0


if __name__ == "__main__":
    sys.exit(main())
