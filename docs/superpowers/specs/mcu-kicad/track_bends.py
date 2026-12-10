#!/usr/bin/python3
"""Track bends of the mcu-stm32h725 v0.0.1 board: the rule, the check, and the corner cut the routing scripts use.

The rule [owner, 2026-12-10: "all routing should use 45 degree angles max"; tee junctions allowed; any track direction
allowed, only the bends are limited]:
  1. Bend. Where two track segments of one net meet on a layer, the track turns by BEND_LIMIT (45 degrees) at most.
  2. Junction. Where three or more meet, or a segment ends on the middle of another, no two of them lie less than
     JUNCTION_LIMIT (90 degrees) apart: a tee, or a fork with its arms spread.
  3. Corner cut. Bends that lie closer together along the track than CUT_SPAN track widths count as one bend, so a
     right angle with a 0.07 mm diagonal across it is still a right angle [owner, 2026-12-10: accepted at checkpoint 4].
A meeting point inside a pad or a via of the net is not judged: that copper covers the bend. Segments of one net that
lie along each other are one piece of copper, not a bend.

KiCad 9.0.9 has a constraint for this, `(constraint track_angle (min 135))`. It is not used, for three reasons
measured on a test board: it reports every junction (a branch always lies less than 135 degrees from one side of the
track it joins); it passes a right angle with a short diagonal across it; and it stops reporting at about 200 items of
one type. Like this check it skips a bend inside a pad; unlike this check it reports one at a via.

Usage:
    /usr/bin/python3 -I -B track_bends.py [--board PATH] [--list N]
prints the board's violations by KiCad group; the exit status is 0 only without one. check_board.py's finished stage
runs the same check. The board needs KiCad 9.0.9's pcbnew module (/usr/bin/python3); the geometry is stdlib only.
Dedicated to the public domain under CC0 1.0.
"""

import argparse
import collections
import itertools
import math
import pathlib
import sys

BEND_LIMIT = 45.0  # degrees a track may turn at one bend [owner, 2026-12-10]
JUNCTION_LIMIT = 90.0  # degrees between any two tracks at a junction [owner, 2026-12-10: tees allowed]
ANGLE_TOLERANCE = 0.05  # degrees: a diagonal laid on whole nanometres is 45 degrees to well within this
# track widths: bends closer together along the track than this count as one bend [owner, 2026-12-10: accepted at
# checkpoint 4]
CUT_SPAN = 1.0
POINT_TOLERANCE = 0.001  # mm: two points closer than this are one point
DEFAULT_CUT = 0.5  # mm a corner cut takes off each leg where the legs and the copper around it allow
CUT_WIDTHS = 1.5  # track widths a corner cut takes off each leg where that is more than DEFAULT_CUT
CUT_MARGIN = 1.02  # a cut's diagonal is at least this many CUT_SPANs long, so rounding never lands it on the limit
CUT_SHARES = (1.0, 0.8, 0.65, 0.5, 0.4, 0.3, 0.2, 0.1)  # the shares of the wanted cut tried, largest first
GRID = 0.5  # mm: the cell of the grid that finds the segments near a point
JOG_REACH = 2.0  # track widths: a jog is taken out only where its two legs' lines meet within this of both its ends

# One straight track segment: net name, layer (any hashable), two (x, y) ends in millimetres, width in millimetres and
# the name of the KiCad group it is in.
Segment = collections.namedtuple("Segment", "net layer start end width group")
# kind is "bend", "junction" or "corner cut"; degrees is the turn (bend, corner cut) or the least angle between two
# tracks (junction); groups names the KiCad groups of the segments that meet there.
Violation = collections.namedtuple("Violation", "kind net layer point degrees groups")


def heading(start, end):
    """Degrees of the direction from start to end, counter-clockwise from +x."""
    return math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))


def turn(first, second):
    """Signed degrees from heading first to heading second, above -180 up to 180."""
    return -((first - second + 180.0) % 360.0 - 180.0)


def apart(first, second):
    """Degrees between two headings, 0 to 180."""
    return abs(turn(first, second))


def distance_to_segment(point, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dx * dx + dy * dy
    if length == 0:
        return math.dist(point, start)
    share = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length))
    return math.dist(point, (start[0] + share * dx, start[1] + share * dy))


def segment_ends(segment, end):
    """(the end's point, the other end's point) of a segment's end 0 (start) or 1 (end)."""
    return (segment.start, segment.end) if end == 0 else (segment.end, segment.start)


def _lines(segments):
    """{(net, layer): [index into segments]} of the segments longer than POINT_TOLERANCE."""
    lines = collections.defaultdict(list)
    for index, segment in enumerate(segments):
        if math.dist(segment.start, segment.end) > POINT_TOLERANCE:
            lines[(segment.net, segment.layer)].append(index)
    return lines


def _cells(segment, reach, size):
    """The cells of a grid of `size` mm that hold every point within reach of the segment."""
    (left, low), (right, high) = sorted((segment.start, segment.end))
    cells = []
    for column in range(math.floor((left - reach) / size), math.floor((right + reach) / size) + 1):
        ends = (max(left, column * size - reach), min(right, (column + 1) * size + reach))  # the segment in the column
        if right - left > 1e-9:
            first, second = (low + (high - low) * (x - left) / (right - left) for x in ends)
        else:
            first, second = low, high
        cells += [(column, row) for row in range(math.floor((min(first, second) - reach) / size),
                                                 math.floor((max(first, second) + reach) / size) + 1)]
    return cells


def _plain_bends(members, covered, record=None):
    """The plain bends of one net's segments on one layer, as {(segment, end): (segment, end)} both ways: two ends on
    one point, with nothing else of the net there and no pad or via of the net over it (the turn may be nothing).
    record(kind, point, degrees, segments) is told of each bend and each junction over the limits."""
    widest = max(member.width for member in members)
    shared = collections.defaultdict(list)  # (segment, end) -> the (segment, end)s that end on the same point
    cells = collections.defaultdict(list)
    for index, segment in enumerate(members):
        for end in (0, 1):
            point = segment_ends(segment, end)[0]
            cells[(round(point[0] / 0.01), round(point[1] / 0.01))].append((index, end, point))
    for (column, row), entries in cells.items():
        around = [entry for x in (-1, 0, 1) for y in (-1, 0, 1) for entry in cells.get((column + x, row + y), ())]
        for index, end, point in entries:
            shared[(index, end)] = [(other, other_end) for other, other_end, other_point in around
                                    if other != index and math.dist(point, other_point) <= POINT_TOLERANCE]

    passing = collections.defaultdict(list)  # grid cell -> the segments that pass within their reach of it
    for index, segment in enumerate(members):
        for cell in _cells(segment, segment.width / 2 + POINT_TOLERANCE, GRID):
            passing[cell].append(index)

    def along_the_track(index, end):
        """The segments a walk from this end reaches within the widest track's width, through shared end points
        and along the segment itself: the track's own next pieces, which lie near the end without being a junction
        with it."""
        seen, queue = set(), [(partner, 0.0) for partner in shared[(index, end)]] + [((index, end), 0.0)]
        while queue:
            (current, entered), walked = queue.pop()
            if current in seen:
                continue
            seen.add(current)
            walked += math.dist(members[current].start, members[current].end)
            if walked < CUT_SPAN * widest:
                queue += [(following, walked) for following in shared[(current, 1 - entered)]]
        return seen

    plain = {}
    for index, segment in enumerate(members):
        for end in (0, 1):
            point, far = segment_ends(segment, end)
            if covered(segment.net, segment.layer, point):
                continue
            legs, meeting, others, near = [heading(point, far)], [segment], 0, None

            def add(leg, other):
                if all(apart(leg, known) > ANGLE_TOLERANCE for known in legs):
                    legs.append(leg)
                    if other not in meeting:
                        meeting.append(other)

            for other, other_end in shared[(index, end)]:
                add(heading(*segment_ends(members[other], other_end)), members[other])
            for other_index in passing.get((math.floor(point[0] / GRID), math.floor(point[1] / GRID)), ()):
                other = members[other_index]
                if other_index == index or any(other_index == partner for partner, _ in shared[(index, end)]):
                    continue
                reach = other.width / 2 + POINT_TOLERANCE
                if distance_to_segment(point, other.start, other.end) > reach:
                    continue
                near = along_the_track(index, end) if near is None else near
                if other_index in near:
                    continue  # the track's own next piece, met again through a short one
                others += 1
                to_ends = (math.dist(point, other.start), math.dist(point, other.end))
                if min(to_ends) <= reach:  # it ends inside the other's end
                    add(heading(*segment_ends(other, 0 if to_ends[0] <= to_ends[1] else 1)), other)
                else:  # it ends on the other's middle
                    along = heading(other.start, other.end)
                    if min(apart(legs[0], along), apart(legs[0], along + 180.0)) <= ANGLE_TOLERANCE:
                        add(legs[0] + 180.0, other)  # the two lie along each other, and the other runs on past this end
                        continue
                    add(along, other)
                    add(along + 180.0, other)
            if len(legs) == 2:
                degrees = 180.0 - apart(legs[0], legs[1])
                if record and degrees > BEND_LIMIT + ANGLE_TOLERANCE:
                    record("bend", point, degrees, meeting)
                if not others and len(shared[(index, end)]) == 1:
                    plain[(index, end)] = shared[(index, end)][0]
            elif len(legs) > 2:
                least = min(apart(first, second) for first, second in itertools.combinations(legs, 2))
                if record and least < JUNCTION_LIMIT - ANGLE_TOLERANCE:
                    record("junction", point, least, meeting)
    return plain


def find_violations(segments, covered=None):
    """Every place where segments break the rule of the module docstring, as Violations sorted by layer, net and
    point. covered(net, layer, point) says whether a pad or a via of the net covers the point on the layer; without
    it nothing is covered."""
    covered = covered or (lambda net, layer, point: False)
    found = {}
    for (net, layer), indexes in _lines(segments).items():
        members = [segments[index] for index in indexes]

        def record(kind, point, degrees, meeting):
            key = (kind, net, layer, round(point[0], 3), round(point[1], 3))
            found.setdefault(key, Violation(kind, net, layer, point, degrees,
                                            tuple(sorted({member.group for member in meeting}))))

        plain = _plain_bends(members, covered, record)
        cuts = []  # rule 3: walk on from each plain bend; (the bends' points, the turn between them, the segments)
        for (index, end), (other_index, other_end) in plain.items():
            point, far = segment_ends(members[index], end)
            total = turn(heading(far, point), heading(*segment_ends(members[other_index], other_end)))
            current, entered, walked, broadest = other_index, other_end, 0.0, 0.0
            passed, bends = [members[index]], [point]
            for _ in members:
                segment = members[current]
                passed.append(segment)
                walked += math.dist(segment.start, segment.end)
                broadest = max(broadest, segment.width)
                if walked >= CUT_SPAN * broadest or (current, 1 - entered) not in plain:
                    break
                following, following_end = plain[(current, 1 - entered)]
                here, back = segment_ends(segment, 1 - entered)
                total += turn(heading(back, here), heading(*segment_ends(members[following], following_end)))
                bends.append(here)
                if abs(total) > BEND_LIMIT + ANGLE_TOLERANCE:
                    cuts.append((set(bends), abs(total), passed + [members[following]]))
                current, entered = following, following_end
        while cuts:  # the walks that share a bend are one corner: report it once, with its largest turn
            bends, degrees, passed = cuts.pop()
            merged = True
            while merged:
                merged = False
                for other in [other for other in cuts if other[0] & bends]:
                    cuts.remove(other)
                    bends, degrees, passed, merged = bends | other[0], max(degrees, other[1]), passed + other[2], True
            middle = (sum(x for x, _ in bends) / len(bends), sum(y for _, y in bends) / len(bends))
            record("corner cut", middle, degrees, passed)
    return sorted(found.values(), key=lambda violation: (str(violation.layer), violation.net, violation.point, violation.kind))


def find_chains(segments, covered=None):
    """The segments as chains, each a list of (index into segments, the end the chain enters that segment by: 0 its
    start, 1 its end). A chain runs on through every plain bend (_plain_bends), so it ends at a free end, at a
    junction and at a point a pad or a via of the net covers; a closed loop starts at its first segment's start. Every
    segment longer than POINT_TOLERANCE is in exactly one chain."""
    covered = covered or (lambda net, layer, point: False)
    chains = []
    for indexes in _lines(segments).values():
        plain = _plain_bends([segments[index] for index in indexes], covered)
        seen = set()

        def walk(member, entered):
            chain = []
            while member not in seen:
                seen.add(member)
                chain.append((indexes[member], entered))
                if (member, 1 - entered) not in plain:
                    break
                member, entered = plain[(member, 1 - entered)]
            return chain

        starts = [(member, end) for member in range(len(indexes)) for end in (0, 1) if (member, end) not in plain]
        for member, end in starts + [(member, 0) for member in range(len(indexes))]:  # then the closed loops
            if member not in seen:
                chains.append(walk(member, end))
    return chains


def chain_line(segments, chain):
    """(the points, each leg's width) of a chain of find_chains."""
    points = [segment_ends(segments[chain[0][0]], chain[0][1])[0]]
    points += [segment_ends(segments[index], entered)[1] for index, entered in chain]
    return points, [segments[index].width for index, _ in chain]


def cut_chain(points, widths, cut=None, fits=None, fixed=(), largest_only=False):
    """A polyline with every corner sharper than BEND_LIMIT cut, as (the new points, the new legs' widths, the corner
    points taken away). widths holds one width for each leg.

    A corner that turns up to 90 degrees gets one diagonal and a sharper one more, each bend equal; a diagonal has the
    narrower width of the corner's two legs. The cut takes `cut` mm off each leg (the larger of DEFAULT_CUT and
    CUT_WIDTHS widths of the wider leg if not given), less where a leg is short or where fits(points of the cut, the
    diagonals' width) says the larger cut does not clear the copper around it, and never so little that its diagonals
    are shorter than CUT_SPAN of their width. Cuts keep CUT_SPAN of a leg's width between them and from a bend that
    stays. A corner on a point of `fixed` stays as it is (a junction, or a point a pad or a via covers). With
    largest_only a corner takes its largest cut or is left as it is, for a later call to cut.

    Raises ValueError where a corner cannot be cut within those limits, or where the result still breaks the rule."""
    points, widths = [tuple(point) for point in points], list(widths)

    def kept(index):
        return any(math.dist(points[index], point) <= POINT_TOLERANCE for point in fixed)

    turns = {index: turn(heading(points[index - 1], points[index]), heading(points[index], points[index + 1]))
             for index in range(1, len(points) - 1)}
    sharp = {index for index, degrees in turns.items() if abs(degrees) > BEND_LIMIT + ANGLE_TOLERANCE and not kept(index)}

    def room(index, neighbour):
        """The length of the leg from corner index to its neighbour that the corner's cut may take."""
        length = math.dist(points[index], points[neighbour])
        span = CUT_SPAN * widths[min(index, neighbour)] * CUT_MARGIN
        if neighbour in sharp:
            return (length - span) / 2  # two cuts share the leg and stay a span apart
        if neighbour in turns and abs(turns[neighbour]) > ANGLE_TOLERANCE:
            return length - span  # a bend that stays: the cut keeps a span from it
        return length

    result, result_widths, removed, left = [points[0]], [], [], []
    for index in range(1, len(points) - 1):
        corner, piece = points[index], None
        if index in sharp:
            degrees = turns[index]
            narrow, broad = sorted(widths[index - 1:index + 1])
            wanted = cut if cut is not None else max(DEFAULT_CUT, CUT_WIDTHS * broad)
            bends = math.ceil((abs(degrees) - ANGLE_TOLERANCE) / BEND_LIMIT)
            each = math.radians(degrees / bends)
            # the cut's diagonals are `ratio` times as long as what it takes off each leg
            ratio = (2 * math.cos(math.radians(abs(degrees)) / 2) * math.sin(abs(each) / 2)
                     / math.sin((bends - 1) * abs(each) / 2))
            least = CUT_SPAN * narrow * CUT_MARGIN / ratio
            most = min(wanted, room(index, index - 1), room(index, index + 1))
            if most < least and not largest_only:
                raise ValueError(f"the corner at ({corner[0]:.3f}, {corner[1]:.3f}) turns {abs(degrees):.1f} degrees and "
                                 f"its legs leave {max(most, 0):.3f} mm for a cut that needs {least:.3f} mm at width "
                                 f"{narrow:g}")
            incoming = math.radians(heading(points[index - 1], corner))
            takes = [most * share for share in CUT_SHARES if most * share > least] + [least]
            for take in [most] if largest_only else takes:
                if take < least:
                    break
                tried = [(corner[0] - take * math.cos(incoming), corner[1] - take * math.sin(incoming))]
                for step in range(1, bends):
                    tried.append((tried[-1][0] + take * ratio * math.cos(incoming + step * each),
                                  tried[-1][1] + take * ratio * math.sin(incoming + step * each)))
                tried = [(round(x, 6), round(y, 6)) for x, y in tried]
                if fits is None or fits(tried, narrow):
                    piece = tried
                    break
            if piece is None and not largest_only:
                raise ValueError(f"no cut of the corner at ({corner[0]:.3f}, {corner[1]:.3f}), from {most:.3f} mm down "
                                 f"to {least:.3f} mm a leg, clears the copper around it")
        if piece is None:  # a bend that stays, or a corner left for a later call
            if index in sharp:
                left.append(corner)
            result.append(corner)
            result_widths.append(widths[index - 1])
            continue
        if math.dist(piece[0], result[-1]) > POINT_TOLERANCE:  # otherwise the cut took the whole leg
            result.append(piece[0])
            result_widths.append(widths[index - 1])
        result += piece[1:]
        result_widths += [narrow] * (len(piece) - 1)
        removed.append(corner)
    if math.dist(points[-1], result[-1]) > POINT_TOLERANCE:
        result.append(points[-1])
        result_widths.append(widths[-1])
    still = [] if left else [violation for violation in find_violations(
        [Segment("", 0, start, end, width, "") for start, end, width in zip(result, result[1:], result_widths)])
        if not any(math.dist(violation.point, point) <= POINT_TOLERANCE for point in fixed)]
    if still:
        raise ValueError("after the cuts the line still breaks the bend rule: " + "; ".join(
            f"{violation.kind} of {violation.degrees:.1f} degrees at ({violation.point[0]:.3f}, {violation.point[1]:.3f})"
            for violation in still[:4]))
    return result, result_widths, removed


def meeting_point(first, second):
    """The point where the lines through two (start, end) legs meet, or None where they run parallel."""
    (ax, ay), (bx, by) = ((end[0] - start[0], end[1] - start[1]) for start, end in (first, second))
    cross = ax * by - ay * bx
    if abs(cross) <= math.sin(math.radians(ANGLE_TOLERANCE)) * math.hypot(ax, ay) * math.hypot(bx, by):
        return None
    share = ((second[0][0] - first[0][0]) * by - (second[0][1] - first[0][1]) * bx) / cross
    return (round(first[0][0] + share * ax, 6), round(first[0][1] + share * ay, 6))


def sidestep_link(before, after):
    """The link that joins two (start, end) legs which run the same way on two lines side by side: (its start on the
    first leg's line, its end on the second's). It lies BEND_LIMIT off both legs, midway along the step from the first
    leg's end to the second's start. None where the legs run opposite ways or along one line."""
    length = math.dist(*before)
    along = ((before[1][0] - before[0][0]) / length, (before[1][1] - before[0][1]) / length)
    if (after[1][0] - after[0][0]) * along[0] + (after[1][1] - after[0][1]) * along[1] <= 0:
        return None
    step = (after[0][0] - before[1][0], after[0][1] - before[1][1])
    ahead = step[0] * along[0] + step[1] * along[1]  # how far along the legs the step runs
    aside = abs(step[0] * along[1] - step[1] * along[0])  # how far apart the two lines lie
    if aside <= POINT_TOLERANCE:
        return None
    run = aside / math.tan(math.radians(BEND_LIMIT))
    start, end = (ahead - run) / 2, (run - ahead) / 2  # from the first leg's end, and from the second leg's start
    return ((round(before[1][0] + along[0] * start, 6), round(before[1][1] + along[1] * start, 6)),
            (round(after[0][0] + along[0] * end, 6), round(after[0][1] + along[1] * end, 6)))


def straighten_jogs(points, widths, fits=None):
    """A polyline with each jog that breaks the bend rule taken out, as (the new points, the new legs' widths, the
    number of jogs taken out). widths holds one width for each leg.

    A jog is a run of legs, each shorter than CUT_SPAN of its own width, with a longer leg before it and after it,
    whose bends the rule finds too sharp alone or counted together (an autorouter's 0.15 mm step into a pin). The run
    goes, and the two longer legs run on, or stop short, at the point where their lines meet; cut_chain then cuts that
    one corner if it is sharper than BEND_LIMIT. Where the two legs run the same way on lines that never meet (the
    autorouter's sidestep from one grid line to the next), one link joins them instead (sidestep_link), as wide as
    the narrower leg. A jog stays as it is where its legs change by more than JOG_REACH track widths, where one of
    the two legs would end up shorter than CUT_SPAN of its width, and where fits(the points of the new copper, its
    width) refuses a leg that grows or the link, at its own width and at the jog's narrowest (the new copper then
    takes the first width that fits)."""
    points, widths, taken = [tuple(point) for point in points], list(widths), 0
    short = [math.dist(start, end) < CUT_SPAN * width for start, end, width in zip(points, points[1:], widths)]
    runs, leg = [], 0  # (first, last) legs of each run of short legs that has a leg before it and after it
    while leg < len(widths):
        first = leg
        while leg < len(widths) and short[leg]:
            leg += 1
        if first < leg and first > 0 and leg < len(widths):
            runs.append((first, leg - 1))
        leg += 1

    def ahead(start, end, leg):
        """How far end lies ahead of start, measured the way the leg runs."""
        return ((end[0] - start[0]) * (leg[1][0] - leg[0][0])
                + (end[1] - start[1]) * (leg[1][1] - leg[0][1])) / math.dist(*leg)

    def stays(start, end, leg):
        """Whether start to end still runs the way the leg did, CUT_SPAN of its width long at least."""
        return (ahead(start, end, leg) > 0
                and math.dist(start, end) >= CUT_SPAN * widths[points.index(leg[0])] * CUT_MARGIN)

    for first, last in reversed(runs):  # from the line's end, so the legs before a run keep their numbers
        turns = [turn(heading(points[index - 1], points[index]), heading(points[index], points[index + 1]))
                 for index in range(first, last + 2)]
        if not any(abs(sum(turns[low:high])) > BEND_LIMIT + ANGLE_TOLERANCE
                   for low in range(len(turns)) for high in range(low + 1, len(turns) + 1)):
            continue  # the run keeps the rule
        before, after = (points[first - 1], points[first]), (points[last + 1], points[last + 2])
        meet = meeting_point(before, after)
        reach = JOG_REACH * max(widths[first - 1:last + 2])
        narrow = min(widths[first:last + 1])
        if meet is None:
            link = sidestep_link(before, after)
            if link is None or max(math.dist(link[0], before[1]), math.dist(link[1], after[0])) > reach:
                continue
            if not stays(before[0], link[0], before) or not stays(link[1], after[1], after):
                continue
            own = min(widths[first - 1], widths[last + 1])
            new_copper = [(piece, [leg_width]) for piece, leg_width, leg in (
                ([before[1], link[0]], widths[first - 1], before), ([link[1], after[0]], widths[last + 1], after))
                if ahead(piece[0], piece[1], leg) > POINT_TOLERANCE]  # a leg that grows, at its own width only
            new_copper.append((list(link), [own, narrow] if narrow < own else [own]))
            chosen = [next((width for width in choice if fits is None or fits(piece, width)), None)
                      for piece, choice in new_copper]
            if None in chosen:
                continue
            points[first:last + 2] = list(link)
            widths[first:last + 1] = [chosen[-1]]
            taken += 1
            continue
        if max(math.dist(meet, before[1]), math.dist(meet, after[0])) > reach:
            continue
        if not stays(before[0], meet, before) or not stays(meet, after[1], after):
            continue
        middle, middle_widths, refused = [meet], [], False
        for grown, piece, own, place in (
                (math.dist(before[0], meet) > math.dist(*before) + POINT_TOLERANCE, [before[1], meet], widths[first - 1], 0),
                (math.dist(meet, after[1]) > math.dist(*after) + POINT_TOLERANCE, [meet, after[0]], widths[last + 1], 1)):
            if not grown:
                continue
            width = next((width for width in ([own, narrow] if narrow < own else [own])
                          if fits is None or fits(piece, width)), None)
            if width is None:
                refused = True
                break
            if width != own:  # the leg keeps its end, and the new copper is a leg of its own width
                middle = [piece[0]] + middle if place == 0 else middle + [piece[1]]
                middle_widths.append(width)
        if refused:
            continue
        if (len(middle) == last - first + 2 and middle_widths == widths[first:last + 1]
                and all(math.dist(new, old) <= POINT_TOLERANCE for new, old in zip(middle, points[first:last + 2]))):
            continue  # taken out before: the run is the two legs run on at the width that fits, nothing else
        points[first:last + 2] = middle
        widths[first:last + 1] = middle_widths
        taken += 1
    return points, widths, taken


def square_branch(junction, ahead, far, width, trunk_width, room=None, fits=None):
    """The corner points of a branch laid again so that it leaves its track square (rule 2): [new junction, knee, far].
    The branch ran straight from `junction` to `far` at `width`, less than JUNCTION_LIMIT from the heading `ahead`
    (degrees) of the track it leaves; that track is `trunk_width` wide and runs on `room` mm in that heading (None: far
    enough). The new junction lies further along the track. A leg square to the track runs from it to the knee, which
    lies on the branch's old line, and the branch turns there by 90 degrees less its old angle to the track.
    The leg shows as far outside the track's copper as a corner cut is long (DEFAULT_CUT, or CUT_WIDTHS widths) where
    the branch's length, the room and fits(piece, width) allow (fits is asked about the new leg only), else less
    (CUT_SHARES), down to one CUT_SPAN of the branch's width; the branch keeps at least that much of its old line.
    Raises ValueError where no leg fits, and for a branch less than BEND_LIMIT from its track, which one knee cannot
    square."""
    length = math.dist(junction, far)
    along = (math.cos(math.radians(ahead)), math.sin(math.radians(ahead)))
    branch = ((far[0] - junction[0]) / length, (far[1] - junction[1]) / length)
    cosine = along[0] * branch[0] + along[1] * branch[1]
    angle = math.degrees(math.acos(max(-1.0, min(1.0, cosine))))
    place = f"the junction at ({junction[0]:.3f}, {junction[1]:.3f})"
    if angle < BEND_LIMIT - ANGLE_TOLERANCE:
        raise ValueError(f"the branch at {place} lies {angle:.1f} degrees from its track: one knee cannot square it")
    sine = math.sin(math.radians(angle))
    across = ((branch[0] - cosine * along[0]) / sine, (branch[1] - cosine * along[1]) / sine)
    least = CUT_SPAN * width * CUT_MARGIN
    minimum = trunk_width / 2 + least
    wanted = trunk_width / 2 + max(DEFAULT_CUT, CUT_WIDTHS * width)
    for leg in [share * wanted for share in CUT_SHARES if share * wanted > minimum] + [minimum]:
        step = leg * cosine / sine  # along the track, from the old junction to the new
        if leg / sine > length - least or (room is not None and step > room):
            continue
        tee = (round(junction[0] + step * along[0], 6), round(junction[1] + step * along[1], 6))
        knee = (round(tee[0] + leg * across[0], 6), round(tee[1] + leg * across[1], 6))
        if fits is None or fits([tee, knee], width):
            return [tee, knee, far]
    raise ValueError(f"{place} has a branch {angle:.1f} degrees from its track and no room for a square leg of at "
                     f"least {minimum:.3f} mm")


def cut_corners(points, width, cut=None, fits=None, fixed=(), largest_only=False):
    """cut_chain for a line of one width, as (the new points, the corner points taken away). fits is given the points
    of a cut only."""
    points = [tuple(point) for point in points]
    result, _, removed = cut_chain(points, [width] * (len(points) - 1), cut,
                                   fits and (lambda piece, _: fits(piece)), fixed, largest_only)
    return result, removed


def _design_sources():
    """The design_sources module, loaded when a board is first read: the geometry above is stdlib only."""
    directory = str(pathlib.Path(__file__).resolve().parent)
    if directory not in sys.path:
        sys.path.insert(0, directory)
    import design_sources
    return design_sources


def track_segment(track, group=None):
    """A pcbnew track as a Segment in document millimetres. Its group is the name of the track's KiCad group ("" for a
    track in none), or `group` where one is given."""
    design_sources = _design_sources()
    if group is None:
        parent = track.GetParentGroup()
        group = str(parent.GetName()) if parent else ""
    start, end = (design_sources.document_position(vector.x / 1e6, vector.y / 1e6)
                  for vector in (track.GetStart(), track.GetEnd()))
    return Segment(str(track.GetNetname()), track.GetLayer(), start, end, track.GetWidth() / 1e6, group)


def board_cover(board):
    """covered(net, layer, point) of a pcbnew board, for find_violations and find_chains: whether a pad or a via of
    the net covers the point (document millimetres) on the layer."""
    import pcbnew
    design_sources = _design_sources()
    vias, pads = collections.defaultdict(list), collections.defaultdict(list)

    def boxed(item):
        box = item.GetBoundingBox()
        return box.GetLeft(), box.GetRight(), box.GetTop(), box.GetBottom(), item

    for item in board.GetTracks():
        if item.GetClass() == "PCB_VIA":
            vias[str(item.GetNetname())].append(boxed(item))
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            pads[str(pad.GetNetname())].append(boxed(pad))

    def covered(net, layer, point):
        x, y = (int(round(value * 1e6)) for value in design_sources.kicad_position(*point))

        def over(entries):  # the items whose box holds the point: only those get pcbnew's exact test
            return [item for left, right, top, bottom, item in entries if left <= x <= right and top <= y <= bottom]

        vector = pcbnew.VECTOR2I(x, y)
        return any(via.IsOnLayer(layer) and via.HitTest(vector, 0) for via in over(vias[net])) or any(
            pad.IsOnLayer(layer) and pad.GetEffectiveShape(layer).Collide(vector) for pad in over(pads[net]))

    return covered


def read_board(board):
    """(segments, covered) of a pcbnew board, for find_violations: every straight track as a Segment in document
    millimetres, and board_cover's test of a point against the net's pads and vias on a layer."""
    return [track_segment(item) for item in board.GetTracks() if item.GetClass() == "PCB_TRACK"], board_cover(board)


def board_violations(board):
    """find_violations on a pcbnew board, the layers as KiCad's names."""
    segments, covered = read_board(board)
    return [violation._replace(layer=str(board.GetLayerName(violation.layer)))
            for violation in find_violations(segments, covered)]


def describe(violation):
    return (f"{violation.kind} of {violation.degrees:.1f} degrees on {violation.net} at "
            f"({violation.point[0]:.3f}, {violation.point[1]:.3f}) on {violation.layer}")


def main(arguments=None):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import design_sources
    parser = argparse.ArgumentParser(description="List the board's track bends that break the 45 degree rule.")
    parser.add_argument("--board", type=pathlib.Path,
                        default=design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pcb"))
    parser.add_argument("--list", type=int, default=6, help="how many violations to print for each group")
    options = parser.parse_args(arguments)
    import pcbnew
    violations = board_violations(pcbnew.LoadBoard(str(options.board)))
    by_group = collections.defaultdict(list)
    for violation in violations:
        by_group[" + ".join(violation.groups) or "(no group)"].append(violation)
    for group, members in sorted(by_group.items(), key=lambda entry: (-len(entry[1]), entry[0])):
        kinds = collections.Counter(violation.kind for violation in members)
        print(f"{len(members):4d}  {group}: {dict(kinds)}")
        for violation in members[:options.list]:
            print(f"        {describe(violation)}")
    print(f"{len(violations)} violations: {dict(collections.Counter(violation.kind for violation in violations))}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
