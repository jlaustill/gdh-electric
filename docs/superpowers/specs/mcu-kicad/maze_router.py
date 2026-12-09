"""Ordered grid maze routing on the outer copper layers, for nets the autorouter cannot put in order (KiCad plan Task 10
Step 3: "route the remaining nets in route_remaining.py with explicit functions").

Grid: shapes are painted onto a square grid (document millimetres, y up), each grown by what a new track's or via's centre
must keep from it, so a centre may sit on any cell left unpainted. search: A* over (layer, cell), eight moves on a layer and
a via as the change of layer. pull_tight: one layer's run of a route, straightened wherever the straight line stays on free
cells. BoardRouter: paints a pcbnew board, routes nets one at a time in the order given (each routed net is copper for the
next) and checks every segment and via against the board itself (Router.stub_fits, Router.via_fits) before drawing it.
Dedicated to the public domain under CC0 1.0."""
import heapq
import math

import numpy

LAYERS = 2  # 0: F.Cu (L1), 1: B.Cu (L4)
EPSILON = 1e-9


def segment_distance_squared(xs, ys, x1, y1, x2, y2):
    """Squared distance from each point (xs, ys) to the segment (x1, y1)-(x2, y2)."""
    dx, dy = x2 - x1, y2 - y1
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return (xs - x1) ** 2 + (ys - y1) ** 2
    along = numpy.clip(((xs - x1) * dx + (ys - y1) * dy) / length_squared, 0.0, 1.0)
    return (xs - x1 - along * dx) ** 2 + (ys - y1 - along * dy) ** 2


class Grid:
    """A square grid over box = (left, right, bottom, top) in document mm; cell (row, column) is the point
    (left + column * step, bottom + row * step)."""

    def __init__(self, box, step):
        self.left, self.right, self.bottom, self.top = box
        self.step = step
        self.columns = int(round((self.right - self.left) / step)) + 1
        self.rows = int(round((self.top - self.bottom) / step)) + 1

    def blank(self):
        return numpy.zeros((self.rows, self.columns), dtype=numpy.int16)

    def cell(self, point):
        return (int(round((point[1] - self.bottom) / self.step)), int(round((point[0] - self.left) / self.step)))

    def point(self, row, column):
        return (self.left + column * self.step, self.bottom + row * self.step)

    def inside(self, row, column):
        return 0 <= row < self.rows and 0 <= column < self.columns

    def window(self, left, right, bottom, top):
        """The slices of the cells inside the box (clipped to the grid) and those cells' x and y; None if none."""
        first_column = max(0, int(math.floor((left - self.left) / self.step)))
        last_column = min(self.columns - 1, int(math.ceil((right - self.left) / self.step)))
        first_row = max(0, int(math.floor((bottom - self.bottom) / self.step)))
        last_row = min(self.rows - 1, int(math.ceil((top - self.bottom) / self.step)))
        if first_column > last_column or first_row > last_row:
            return None
        xs = self.left + self.step * numpy.arange(first_column, last_column + 1)
        ys = self.bottom + self.step * numpy.arange(first_row, last_row + 1)
        return (slice(first_row, last_row + 1), slice(first_column, last_column + 1)), numpy.meshgrid(xs, ys)

    def mask(self, shape, grow):
        """The window and a boolean mask of its cells within grow of the shape: ("disk", (x, y, radius)), ("capsule",
        (x1, y1, x2, y2, half_width)), ("box", (left, right, bottom, top)) or ("polygon", [(x, y), ...]); None if the
        shape lies off the grid."""
        kind, data = shape
        if kind == "disk":
            x, y, radius = data
            reach = radius + grow
            found = self.window(x - reach, x + reach, y - reach, y + reach)
            if found is None:
                return None
            where, (xs, ys) = found
            return where, (xs - x) ** 2 + (ys - y) ** 2 <= reach ** 2 + EPSILON
        if kind == "capsule":
            x1, y1, x2, y2, half = data
            reach = half + grow
            found = self.window(min(x1, x2) - reach, max(x1, x2) + reach, min(y1, y2) - reach, max(y1, y2) + reach)
            if found is None:
                return None
            where, (xs, ys) = found
            return where, segment_distance_squared(xs, ys, x1, y1, x2, y2) <= reach ** 2 + EPSILON
        if kind == "box":
            left, right, bottom, top = data
            found = self.window(left - grow, right + grow, bottom - grow, top + grow)
            if found is None:
                return None
            where, (xs, ys) = found
            dx = numpy.maximum(numpy.maximum(left - xs, xs - right), 0.0)
            dy = numpy.maximum(numpy.maximum(bottom - ys, ys - top), 0.0)
            return where, dx * dx + dy * dy <= grow * grow + EPSILON
        if kind == "polygon":
            points = list(data)
            found = self.window(min(x for x, _ in points) - grow, max(x for x, _ in points) + grow,
                                min(y for _, y in points) - grow, max(y for _, y in points) + grow)
            if found is None:
                return None
            where, (xs, ys) = found
            inside = numpy.zeros(xs.shape, dtype=bool)
            near = numpy.zeros(xs.shape, dtype=bool)
            for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
                if ay != by:  # even-odd crossings of a ray to +x
                    crossing_x = ax + (bx - ax) * (ys - ay) / (by - ay)
                    inside ^= ((ay > ys) != (by > ys)) & (xs < crossing_x)
                if grow > 0:
                    near |= segment_distance_squared(xs, ys, ax, ay, bx, by) <= grow * grow + EPSILON
            return where, inside | near
        raise ValueError(f"unknown shape {kind}")

    def paint(self, counts, shape, grow, value=1):
        """Add value to every cell within grow of the shape (see mask)."""
        found = self.mask(shape, grow)
        if found is not None:
            where, mask = found
            counts[where] += mask.astype(numpy.int16) * numpy.int16(value)


def search(grid, free, via_free, sources, targets, via_cost, goal, goal_radius=0.0):
    """A* from any source (layer, row, column) to a cell set in targets[layer]: free[layer] says where a track centre
    may go, via_free where a via may go (a via also needs both layers free there); a step costs its length in mm and a
    via costs via_cost. Returns the cells from a source to a target, or None."""
    rows, columns = grid.rows, grid.columns
    size = rows * columns
    best = numpy.full(LAYERS * size, numpy.inf)
    parent = numpy.full(LAYERS * size, -1, dtype=numpy.int64)
    free_flat = [layer.ravel() for layer in free]
    target_flat = [layer.ravel() for layer in targets]
    via_flat = via_free.ravel()
    step = grid.step
    moves = [(row, column, step * math.hypot(row, column)) for row in (-1, 0, 1) for column in (-1, 0, 1)
             if row or column]

    def estimate(row, column):
        x, y = grid.point(row, column)
        return max(0.0, math.hypot(x - goal[0], y - goal[1]) - goal_radius)

    heap = []
    for layer, row, column in sources:
        if grid.inside(row, column):
            index = layer * size + row * columns + column
            if best[index] > 0:
                best[index] = 0.0
                heapq.heappush(heap, (estimate(row, column), 0.0, index))
    while heap:
        _, cost, index = heapq.heappop(heap)
        if cost > best[index]:
            continue
        layer, flat = divmod(index, size)
        row, column = divmod(flat, columns)
        if target_flat[layer][flat]:
            path = []
            while index >= 0:
                layer, flat = divmod(int(index), size)
                path.append((layer, *divmod(flat, columns)))
                index = parent[index]
            return path[::-1]
        for row_step, column_step, length in moves:
            next_row, next_column = row + row_step, column + column_step
            if 0 <= next_row < rows and 0 <= next_column < columns:
                next_flat = next_row * columns + next_column
                if free_flat[layer][next_flat]:
                    next_index = layer * size + next_flat
                    next_cost = cost + length
                    if next_cost < best[next_index]:
                        best[next_index] = next_cost
                        parent[next_index] = index
                        heapq.heappush(heap, (next_cost + estimate(next_row, next_column), next_cost, next_index))
        other = 1 - layer
        if via_flat[flat] and free_flat[other][flat]:
            next_index = other * size + flat
            next_cost = cost + via_cost
            if next_cost < best[next_index]:
                best[next_index] = next_cost
                parent[next_index] = index
                heapq.heappush(heap, (next_cost + estimate(row, column), next_cost, next_index))
    return None


def check_margin(step, margin):
    """A segment is judged by the cell nearest each of its points, which lies within half a cell diagonal of it: the
    margin painted round every obstacle must cover that distance."""
    if margin < step / math.sqrt(2):
        raise ValueError(f"margin {margin} mm is less than half the diagonal of a {step} mm cell")


def line_clear(grid, free, start, end):
    """True when the cell nearest each point of the segment is free (sampled at a quarter cell)."""
    samples = max(2, int(math.ceil(math.dist(start, end) / (grid.step / 4))) + 1)
    columns = numpy.rint((numpy.linspace(start[0], end[0], samples) - grid.left) / grid.step).astype(numpy.int64)
    rows = numpy.rint((numpy.linspace(start[1], end[1], samples) - grid.bottom) / grid.step).astype(numpy.int64)
    if rows.min() < 0 or columns.min() < 0 or rows.max() >= grid.rows or columns.max() >= grid.columns:
        return False
    return bool(free[rows, columns].all())


def pull_tight(grid, free, cells):
    """The points of one layer's run of cells (layer, row, column), with each stretch replaced by a straight line
    wherever that line stays on free cells; the first and last points are kept."""
    points = [grid.point(row, column) for _, row, column in cells]
    if len(points) < 3:
        return points
    tight = [points[0]]
    anchor = 0
    while anchor < len(points) - 1:
        reach = anchor + 1
        probe = anchor + 2
        while probe < len(points) and line_clear(grid, free, points[anchor], points[probe]):
            reach = probe
            probe += 1
        tight.append(points[reach])
        anchor = reach
    return tight


def outline_points(chain):
    """A SHAPE_LINE_CHAIN's corners in document mm."""
    from route_critical import document_point
    return [document_point(chain.CPoint(index)) for index in range(chain.PointCount())]


def pad_shape(pcbnew, pad, layer):
    """A pad's copper on layer as a grid shape: a disk for a round pad, else its bounding box (document mm)."""
    from route_critical import document_point
    if pad.GetShape(layer) == pcbnew.PAD_SHAPE_CIRCLE:
        x, y = document_point(pad.GetPosition())
        return ("disk", (x, y, pad.GetSize(layer).x / 2e6))
    box = pad.GetBoundingBox()
    left, top = document_point(box.GetOrigin())
    right, bottom = document_point(box.GetEnd())
    return ("box", (min(left, right), max(left, right), min(top, bottom), max(top, bottom)))


def outer_pieces(pcbnew, item):
    """A pad's, via's or track's copper on the outer layers as [(layer 0 F.Cu or 1 B.Cu, grid shape)]; a track on an
    inner layer has none."""
    from route_critical import document_point
    layers = (pcbnew.F_Cu, pcbnew.B_Cu)
    if item.GetClass() == "PAD":
        return [(index, pad_shape(pcbnew, item, layer)) for index, layer in enumerate(layers) if item.IsOnLayer(layer)]
    if item.GetClass() == "PCB_VIA":
        return [(index, ("disk", (*document_point(item.GetPosition()), item.GetWidth(pcbnew.F_Cu) / 2e6)))
                for index in (0, 1)]
    if item.GetLayer() not in layers:
        return []
    start, end = document_point(item.GetStart()), document_point(item.GetEnd())
    return [(layers.index(item.GetLayer()), ("capsule", (*start, *end, item.GetWidth() / 2e6)))]


class BoardRouter:
    """A pcbnew board painted for new tracks of one width and the default via, drawing through a route_critical.Router
    (whose group receives the copper). Painted as Router.stub_fits and Router.via_fits judge: every other net's pads,
    tracks, vias and fills; every via's drill grown by the hole-to-hole distance (its own net's too); every pad's
    soldermask opening grown by the via drill's radius and the soldermask web (its own net's too: check_board.py
    check_tented_vias); courtyards (but those of ignore_courtyards), the no-via rule areas, the crystal guard areas, the
    3V3 hole bus and VIA_FREE_LANES for vias; the board edge. margin covers the grid: a centre on a free cell, or on a
    straight line between free cells, keeps its clearance."""

    def __init__(self, router, box, width, step=0.05, margin=0.04, ignore_courtyards=()):
        import route_critical
        import design_sources
        self.route_critical = route_critical
        self.router = router
        self.pcbnew = router.pcbnew
        self.board = router.board
        check_margin(step, margin)
        self.grid = Grid(box, step)
        self.width = width
        self.margin = margin
        self.ignore_courtyards = tuple(ignore_courtyards)
        self.clearance = router.design("clearance")
        self.via_radius = router.design("default via diameter") / 2
        self.hole_to_hole = router.design("hole to hole")
        self.drill_radius = router.design("default via drill") / 2
        self.web = router.design("soldermask web")
        self.guard_prefix = design_sources.CRYSTAL_GUARD_AREA.format("")
        self.tracks = [self.grid.blank(), self.grid.blank()]
        self.vias = self.grid.blank()
        self.fixed_tracks = [self.grid.blank(), self.grid.blank()]
        self.fixed_vias = self.grid.blank()
        self.own = {}
        self._paint_board()

    # painting
    def _add(self, net, target, shape, clearance):
        """Paint other-net copper: target 0 or 1 (a track layer) or "via"; clearance is the pair's copper clearance."""
        grow = clearance + (self.width / 2 if target != "via" else self.via_radius) + self.margin
        counts = self.vias if target == "via" else self.tracks[target]
        self.grid.paint(counts, shape, grow)
        self.own.setdefault(net, []).append((target, shape, grow))

    def _add_grown(self, net, target, shape, grow):
        """Paint a keep-out of net grown by grow (the margin added): target 0, 1 or "via"."""
        grow += self.margin
        self.grid.paint(self.vias if target == "via" else self.tracks[target], shape, grow)
        self.own.setdefault(net, []).append((target, shape, grow))

    def _fixed(self, target, shape, grow):
        self.grid.paint(self.fixed_vias if target == "via" else self.fixed_tracks[target], shape, grow + self.margin)

    def _pair(self, item, layer):
        return max(self.clearance, item.GetOwnClearance(layer) / 1e6)

    def _pad_shape(self, pad, layer):
        return pad_shape(self.pcbnew, pad, layer)

    def _paint_board(self):
        from route_critical import document_point, VIA_FREE_LANES, BUS_NAME
        pcbnew = self.pcbnew
        outer = (pcbnew.F_Cu, pcbnew.B_Cu)
        copper = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
        for footprint in self.board.GetFootprints():
            if str(footprint.GetReference()) not in self.ignore_courtyards:
                courtyard = footprint.GetCourtyard(pcbnew.F_CrtYd)
                for index in range(courtyard.OutlineCount()):
                    self._fixed("via", ("polygon", outline_points(courtyard.COutline(index))), self.via_radius)
            for pad in footprint.Pads():
                net = str(pad.GetNetname())
                for index, layer in enumerate(outer):
                    if pad.IsOnLayer(layer):
                        shape = self._pad_shape(pad, layer)
                        self._add(net, index, shape, self._pair(pad, layer))
                        self._add(net, "via", shape, self._pair(pad, layer))
                    if pad.IsOnLayer(layer) and pad.IsOnLayer((pcbnew.F_Mask, pcbnew.B_Mask)[index]):
                        self._fixed("via", self._pad_shape(pad, layer),
                                    self.drill_radius + self.web + pad.GetSolderMaskExpansion(layer) / 1e6)
        for item in self.board.GetTracks():
            net = str(item.GetNetname())
            if item.GetClass() == "PCB_VIA":
                x, y = document_point(item.GetPosition())
                shape = ("disk", (x, y, item.GetWidth(pcbnew.F_Cu) / 2e6))
                for index, layer in enumerate(outer):
                    self._add(net, index, shape, self._pair(item, layer))
                self._add(net, "via", shape, self._pair(item, pcbnew.F_Cu))
                self._fixed("via", ("disk", (x, y, item.GetDrillValue() / 2e6)), self.hole_to_hole + self.drill_radius)
                continue
            layer = item.GetLayer()
            if layer not in copper:
                continue
            start, end = document_point(item.GetStart()), document_point(item.GetEnd())
            shape = ("capsule", (*start, *end, item.GetWidth() / 2e6))
            if layer in outer:
                self._add(net, outer.index(layer), shape, self._pair(item, layer))
            self._add(net, "via", shape, self._pair(item, layer))
        for zone in self.board.Zones():
            name = str(zone.GetZoneName())
            outline = zone.Outline()
            polygons = [("polygon", outline_points(outline.COutline(index))) for index in range(outline.OutlineCount())]
            if zone.GetIsRuleArea():
                guard = name.startswith(self.guard_prefix)
                for index, layer in enumerate(outer):
                    if zone.IsOnLayer(layer) and (guard or zone.GetDoNotAllowTracks()):
                        for polygon in polygons:
                            self._fixed(index, polygon, self.width / 2)
                if guard or zone.GetDoNotAllowVias():
                    for polygon in polygons:
                        self._fixed("via", polygon, self.via_radius)
                continue
            if name == BUS_NAME:
                for polygon in polygons:
                    self._fixed("via", polygon, self.via_radius)
            net = str(zone.GetNetname())
            for index, layer in enumerate(outer):
                if zone.IsOnLayer(layer):
                    filled = zone.GetFilledPolysList(layer)
                    for part in range(filled.OutlineCount()):
                        shape = ("polygon", outline_points(filled.COutline(part)))
                        self._add(net, index, shape, self._pair(zone, layer))
                        self._add(net, "via", shape, self._pair(zone, layer))
        for left, right, bottom, top in VIA_FREE_LANES.values():
            self._fixed("via", ("box", (left, right, bottom, top)), self.via_radius + self.clearance)
        import design_sources
        signal_half = self.router.design("Signal track width") / 2
        for lane_net, lanes in self.router.signal_lanes().items():  # the left row's lanes, as stub_fits and via_fits keep
            for start, end in lanes:
                shape = ("capsule", (*start, *end, 0.0))
                self._add_grown(lane_net, 0, shape, signal_half + self.clearance + self.width / 2)
                self._add_grown(lane_net, "via", shape, design_sources.SIGNAL_LANE_KEEP_OUT)
        edges = self.board.GetBoardEdgesBoundingBox()
        left, top = document_point(edges.GetOrigin())
        right, bottom = document_point(edges.GetEnd())
        edge = self.router.design("copper to board edge")
        xs, ys = numpy.meshgrid(self.grid.left + self.grid.step * numpy.arange(self.grid.columns),
                                self.grid.bottom + self.grid.step * numpy.arange(self.grid.rows))
        for target, reach in ((0, self.width / 2), (1, self.width / 2), ("via", self.via_radius)):
            keep = edge + reach + self.margin
            outside = (xs < min(left, right) + keep) | (xs > max(left, right) - keep) | \
                      (ys < min(top, bottom) + keep) | (ys > max(top, bottom) - keep)
            counts = self.fixed_vias if target == "via" else self.fixed_tracks[target]
            counts += outside.astype(numpy.int16)

    def free(self, net):
        """Where a track centre of net may go on each outer layer, and where a via of net may go."""
        own_tracks = [self.grid.blank(), self.grid.blank()]
        own_vias = self.grid.blank()
        for target, shape, grow in self.own.get(net, []):
            self.grid.paint(own_vias if target == "via" else own_tracks[target], shape, grow)
        tracks = [((self.tracks[index] - own_tracks[index]) == 0) & (self.fixed_tracks[index] == 0) for index in (0, 1)]
        vias = ((self.vias - own_vias) == 0) & (self.fixed_vias == 0) & tracks[0] & tracks[1]
        return tracks, vias

    def cells(self, pieces, tracks):
        """The free cells covered by pieces [(layer, shape), ...] of a net's own copper, as a mask per layer."""
        masks = [self.grid.blank() != 0, self.grid.blank() != 0]
        for layer, shape in pieces:
            found = self.grid.mask(shape, 0.0)
            if found is not None:
                where, mask = found
                masks[layer][where] |= mask & tracks[layer][where]
        return masks

    # routing
    def route(self, net, sources, targets, goal, goal_radius=0.0, via_cost=2.0, max_vias=2, allowed=None):
        """Route net from its copper pieces `sources` to `targets` (each [(layer, shape), ...]); allowed, if given, is a
        mask per layer ANDed into the free cells. Draws the route and paints it when every segment and via passes the
        board's own checks. Returns a dict: status ("routed", "unrouted", "too many vias", "check failed"), vias,
        length, and the planned runs [(layer, points)] and via points."""
        pcbnew = self.pcbnew
        tracks, vias = self.free(net)
        if allowed is not None:
            tracks = [tracks[index] & allowed[index] for index in (0, 1)]
            vias = vias & tracks[0] & tracks[1]
        source_masks = self.cells(sources, tracks)
        target_masks = self.cells(targets, tracks)
        starts = [(layer, int(row), int(column)) for layer in (0, 1) for row, column in zip(*numpy.nonzero(
            source_masks[layer]))]
        path = search(self.grid, tracks, vias, starts, target_masks, via_cost, goal, goal_radius)
        if path is None:
            return {"status": "unrouted", "vias": 0, "length": 0.0, "runs": [], "via_points": []}
        runs, via_points, run = [], [], [path[0]]
        for previous, cell in zip(path, path[1:]):
            if cell[0] != previous[0]:
                runs.append(run)
                via_points.append(self.grid.point(*cell[1:]))
                run = [cell]
            else:
                run.append(cell)
        runs.append(run)
        planned = [(run[0][0], pull_tight(self.grid, tracks[run[0][0]], run)) for run in runs]
        length = sum(math.dist(first, second) for _, points in planned for first, second in zip(points, points[1:]))
        result = {"vias": len(via_points), "length": length, "runs": planned, "via_points": via_points}
        if len(via_points) > max_vias:
            return dict(result, status="too many vias")
        layers = (pcbnew.F_Cu, pcbnew.B_Cu)
        failures = [f"segment {first}-{second} on {'F.Cu' if layer == 0 else 'B.Cu'}"
                    for layer, points in planned for first, second in zip(points, points[1:])
                    if not self.router.stub_fits(first, second, net, self.width, layer=layers[layer])]
        failures += [f"via {point}" for point in via_points
                     if not self.router.via_fits(point, net, ignore_courtyards=self.ignore_courtyards)]
        if failures:
            return dict(result, status="check failed", failures=failures)
        for layer, points in planned:
            if len(points) >= 2:
                self.add_track(net, layer, points, self.width)
        for point in via_points:
            self.add_via(net, point)
        return dict(result, status="routed")

    def add_track(self, net, layer, points, width):
        """Draw a track of net through points on layer 0 (F.Cu) or 1 (B.Cu) and paint it."""
        self.router.track(net, (self.pcbnew.F_Cu, self.pcbnew.B_Cu)[layer], points, width)
        for first, second in zip(points, points[1:]):
            shape = ("capsule", (*first, *second, width / 2))
            self._add(net, layer, shape, self.clearance)
            self._add(net, "via", shape, self.clearance)

    def add_via(self, net, point):
        """Draw a default via of net at point and paint it."""
        self.router.via(net, point)
        shape = ("disk", (*point, self.via_radius))
        self._add(net, 0, shape, self.clearance)
        self._add(net, 1, shape, self.clearance)
        self._add(net, "via", shape, self.clearance)
        self._fixed("via", ("disk", (*point, self.drill_radius)), self.hole_to_hole + self.drill_radius)
