#!/usr/bin/python3
"""Finish the mcu-stm32h725 v0.0.1 board: outer ground fills, silkscreen and the order notes (KiCad plan Task 10).

Deletes group stage:finished, then adds again, in that group and locked:
  - the outer GND fills: on L1 at each crystal guard and over the power area (the +y side of the copper-free strip); on
    L4 over the whole board, which the strip's rule area splits (power-path doc §3.7 constraint 3);
  - the silkscreen: every hole's signal name on the bottom beside it (the name nearer the holes is the inner row's) and
    on the top where it fits (the owner's question 7 answer); the module name and version; the USB-only note; the 3V3
    output note on the bottom [user, 2026-12-11]; the VREF+ link resistor's note; RESET and BOOT0 at the buttons;
  - fabrication-notes.md's order notes as text on User.Comments.
It also places each part's reference designator on the silkscreen where it fits without touching a pad, a hole or other
silkscreen, and hides it where it does not (it stays on F.Fab). Then it fills every zone and saves. Every placement is
searched from fixed candidates, and a board that still holds the group is first saved without it and finished by a new
process, so a rerun gives the same file. Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B finish_board.py [--board PATH]

Needs KiCad 9.0.9's pcbnew module (/usr/bin/python3).
"""
import argparse
import math
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_board  # noqa: E402
import design_sources  # noqa: E402
import place_components  # noqa: E402
import route_critical  # noqa: E402

FINISHED_GROUP = check_board.FINISHED_GROUP
NAME_SIZE = (0.7, 1.0)  # mm, character width and height of the hole names: 1.0 mm tall (fabrication-rules.csv design
# value), 0.7 mm wide so row 28's R names fit between J1's shell leg and the half-pitch rail holes [Task 10 ruling]
LABEL_SIZE = (1.0, 1.0)  # mm, the notes and button names
TITLE_SIZE = (1.2, 1.2)  # mm, the module name and version
LINE = 0.15  # mm, stroke of every silkscreen text (fabrication-rules.csv design value)
HOLE_GAP = 0.3  # mm from the inner holes' pads to the nearer name
NAME_GAP = 0.6  # mm between the inner and the outer name
ROW_SLIDES = (0.0, -0.2, 0.2, -0.4, 0.4)  # mm a row's two names may slide along y to clear a pad (inside the check's
# NAME_ROW_REACH)
TWO_LINE_SPACING = 0.8  # KiCad line-spacing factor of a name split over two lines (row 28 R: between J1's shell legs)
NAME_STEP = 0.2  # mm: a name steps inboard this far at a time past a pad in its way, up to:
BOTTOM_NAME_REACH = 8.0  # mm on the bottom, where every name must go (row 28 R steps past J1's shell leg)
TOP_NAME_REACH = 1.0  # mm on the top: a name further from its hole, beside other parts, would mislead [Task 10 ruling]
SILK_MARGIN = 0.15  # mm kept between a placed text and any pad, hole, courtyard or other silkscreen
EDGE_MARGIN = 0.4  # mm from the board edge (the copper-to-edge design value; KiCad's silk-to-edge check)
REFERENCE_GAP = 0.15  # mm from a part's courtyard to its reference designator
LEGEND = ("Names beside the holes:", "inner row nearest,", "outer row beyond")
BLOCK_TOP = 12.0  # mm: y where the bottom's middle block (name, version, legend, the two notes) starts downward
BLOCK_GAP = 0.5  # mm between two texts of the block
BLOCK_STEP, BLOCK_STEPS = 0.25, 80  # mm a text of the block moves down at a time past what is in its way; how often
REFERENCE_NOTE = "{designator} links VREF+\nto VDDA: remove it\nbefore driving an\nexternal reference"


class Space:
    """The free room on one side of the board: boxes (document mm: left, right, bottom, top) a new text may not touch."""

    def __init__(self, board_box):
        left, right, bottom, top = board_box
        self.inside = (left + EDGE_MARGIN, right - EDGE_MARGIN, bottom + EDGE_MARGIN, top - EDGE_MARGIN)
        self.boxes = []

    def fits(self, box, margin=SILK_MARGIN):
        left, right, bottom, top = self.inside
        if box[0] < left or box[1] > right or box[2] < bottom or box[3] > top:
            return False
        return not any(self.touch(box, other, margin) for other in self.boxes)

    def take(self, box):
        self.boxes.append(box)

    @staticmethod
    def touch(box, other, margin=SILK_MARGIN):
        return box[0] < other[1] + margin and other[0] < box[1] + margin and box[2] < other[3] + margin \
            and other[2] < box[3] + margin


def box_of(item):
    """An item's box in document mm: a text's drawn strokes (KiCad's text box adds a margin), anything else's
    bounding box."""
    if item.GetClass() in ("PCB_TEXT", "PCB_FIELD"):
        return check_board.document_box(item.GetEffectiveShape(item.GetLayer()).BBox())
    return check_board.document_box(item.GetBoundingBox())


def shift_to(item, centre):
    """Move item so its bounding box is centred on centre (document mm)."""
    box = box_of(item)
    position = route_critical.document_point(item.GetPosition())
    target = (position[0] + centre[0] - (box[0] + box[1]) / 2, position[1] + centre[1] - (box[2] + box[3]) / 2)
    item.SetPosition(route_critical.kicad_point(*target))


def two_lines(name):
    """name split at the underscore that best balances its two lines, the underscore opening the second line; None
    for a name with no underscore."""
    cuts = [index for index, character in enumerate(name) if character == "_" and 0 < index < len(name) - 1]
    if not cuts:
        return None
    cut = min(cuts, key=lambda index: max(index, len(name) - index))
    return name[:cut] + "\n" + name[cut:]


def new_text(board, value, layer, size, angle=0.0):
    import pcbnew
    text = pcbnew.PCB_TEXT(board)
    text.SetText(value)
    text.SetLayer(layer)
    text.SetTextSize(pcbnew.VECTOR2I(route_critical.to_nm(size[0]), route_critical.to_nm(size[1])))
    text.SetTextThickness(route_critical.to_nm(LINE))
    text.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    text.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    text.SetTextAngleDegrees(angle)
    text.SetMirrored(layer == pcbnew.B_SilkS)
    return text


def place_first(board, router, space, value, layer, size, centres, angle=0.0):
    """Add value's text at the first candidate centre where it fits; returns its box, or None (nothing added)."""
    text = new_text(board, value, layer, size, angle)
    for centre in centres:
        shift_to(text, centre)
        box = box_of(text)
        if space.fits(box):
            board.Add(text)
            router.items.append(text)
            space.take(box)
            return box
    return None


def place_in_block(board, router, space, value, size, y):
    """Add value on the bottom, centred on the board's middle line, with its top at y (document mm) or as far below y
    as it must go to fit. The top of one line is counted from the text's nominal height, the top of several lines from
    their drawn height. Returns the y for the next text of the block."""
    import pcbnew
    height = size[1]
    if "\n" in value:
        box = box_of(new_text(board, value, pcbnew.B_SilkS, size))
        height = box[3] - box[2]
    box = place_first(board, router, space, value, pcbnew.B_SilkS, size,
                      [(0.0, y - height / 2 - step * BLOCK_STEP) for step in range(BLOCK_STEPS)])
    if box is None:
        raise SystemExit(f"'{value}' does not fit on the bottom")
    return box[2] - BLOCK_GAP


def around(box, width, height, gap, steps=(0.0, -0.25, 0.25, -0.5, 0.5)):
    """Candidate centres for a width x height text beside box: above, below, right, left, slid along each side."""
    left, right, bottom, top = box
    middle_x, middle_y = (left + right) / 2, (bottom + top) / 2
    centres = []
    for step in steps:
        centres += [(middle_x + step * (right - left), top + gap + height / 2),
                    (middle_x + step * (right - left), bottom - gap - height / 2),
                    (right + gap + width / 2, middle_y + step * (top - bottom)),
                    (left - gap - width / 2, middle_y + step * (top - bottom))]
    return centres


# ---------------------------------------------------------------- silkscreen

def obstacle_spaces(board, board_box):
    """(top, bottom) Spaces holding every pad and hole of that side, every silkscreen graphic there and on the top every
    part's body (its F.Fab outline; its courtyard where it has none): silkscreen under a body is hidden once the part is
    fitted, while a courtyard's margin round the body is open board."""
    import pcbnew
    top, bottom = Space(board_box), Space(board_box)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():  # a pad's copper grown by its mask opening; a drilled hole blocks both sides
            drilled = pad.GetDrillSizeX() > 0
            for space, copper, mask in ((top, pcbnew.F_Cu, pcbnew.F_Mask), (bottom, pcbnew.B_Cu, pcbnew.B_Mask)):
                if drilled or pad.IsOnLayer(copper) or pad.IsOnLayer(mask):
                    grow = max(0.0, pad.GetSolderMaskExpansion(mask) / 1e6) if pad.IsOnLayer(mask) else 0.0
                    box = box_of(pad)
                    space.take((box[0] - grow, box[1] + grow, box[2] - grow, box[3] + grow))
        for item in footprint.GraphicalItems():
            if item.GetLayer() == pcbnew.F_SilkS:
                top.take(box_of(item))
            if item.GetLayer() == pcbnew.B_SilkS:
                bottom.take(box_of(item))
        body = check_board.body_box(footprint) or check_board.courtyard_box(footprint)
        if body and str(footprint.GetReference()) != design_sources.MODULE_HOLES_REFERENCE:
            top.take(body)
    for item in board.GetDrawings():
        if item.GetLayer() == pcbnew.F_SilkS:
            top.take(box_of(item))
        if item.GetLayer() == pcbnew.B_SilkS:
            bottom.take(box_of(item))
    return top, bottom


def hole_name_rows(board):
    """{(side, position): {"inner": (signal, point, pad half-width), "outer": ...}} for the module's side holes."""
    module = next(footprint for footprint in board.GetFootprints()
                  if str(footprint.GetReference()) == design_sources.MODULE_HOLES_REFERENCE)
    half_widths = {str(pad.GetNumber()): pad.GetSize().x / 2e6 for pad in module.Pads()}
    rows = {}
    for number, signal, side, row, point in check_board.hole_names(board):
        rows.setdefault((side, int(number.split("-")[2])), {})[row] = (signal, point, half_widths[number])
    return rows


def place_hole_names(board, router, space, layer, required, reach):
    """Each row's two names on one side of the board, inboard of the inner holes: the inner row's name nearer the holes,
    the outer row's beyond it; each name steps up to reach (mm) inboard past a pad in its way. With required, a name that
    does not fit fails the run; otherwise a row is skipped unless both names fit. Returns the number of names placed."""
    placed = 0
    for (side, position), names in sorted(hole_name_rows(board).items()):
        sign = 1 if side == "R" else -1
        inner_signal, inner_point, inner_half_width = names["inner"]
        forms = {}
        for row in ("inner", "outer"):  # each name on one line, or split over two where one line does not fit
            forms[row] = [new_text(board, names[row][0], layer, NAME_SIZE)]
            split = two_lines(names[row][0])
            if split:
                forms[row].append(new_text(board, split, layer, NAME_SIZE))
                forms[row][-1].SetLineSpacing(TWO_LINE_SPACING)
        fitted = None
        for slide in ROW_SLIDES:
            y = inner_point[1] + slide
            near = abs(inner_point[0]) - inner_half_width - HOLE_GAP
            chosen = []
            for row in ("inner", "outer"):  # the inner name, then the outer beyond it; each steps inboard past a pad
                found = None
                for text in forms[row]:
                    shift_to(text, (0.0, y))
                    width = box_of(text)[1] - box_of(text)[0]
                    for step in range(int(reach / NAME_STEP) + 1):
                        shift_to(text, (sign * (near - step * NAME_STEP - width / 2), y))
                        box = box_of(text)
                        if space.fits(box) and not any(Space.touch(box, other) for _, other in chosen):
                            found = (text, box)
                            break
                    if found:
                        break
                if not found:
                    break
                chosen.append(found)
                near = min(abs(found[1][0]), abs(found[1][1])) - NAME_GAP
            if len(chosen) == 2:
                fitted = chosen
                break
        if fitted:
            for text, box in fitted:
                board.Add(text)
                router.items.append(text)
                space.take(box)
            placed += 2
        elif required:
            raise SystemExit(f"hole names {[names[row][0] for row in ('inner', 'outer')]} of row {position} {side} do "
                             f"not fit on the bottom")
    return placed


def place_references(board, top):
    """Each part's reference designator beside its courtyard, else beside its body, where it fits; hidden where it does
    not (it stays on F.Fab). The module holes' designator is hidden too, outside both lists. Returns (shown, hidden)."""
    import pcbnew
    shown, hidden = [], []
    footprints = sorted(board.GetFootprints(), key=lambda footprint: str(footprint.GetReference()))
    for footprint in footprints:
        field = footprint.Reference()
        designator = str(footprint.GetReference())
        if designator == design_sources.MODULE_HOLES_REFERENCE:
            # the hole rows are not an assembled part, and the footprint puts its designator past the -y edge, where it
            # would print on the panel or be cut [Task 11 ruling]
            field.SetVisible(False)
            continue
        if field.GetLayer() != pcbnew.F_SilkS:
            continue
        outlines = [box for box in (check_board.courtyard_box(footprint), check_board.body_box(footprint)) if box]
        field.SetVisible(True)
        fitted = None
        for angle in (0.0, 90.0):
            field.SetTextAngleDegrees(angle)
            field.SetKeepUpright(True)
            box = box_of(field)
            width, height = box[1] - box[0], box[3] - box[2]
            centres = [centre for outline in outlines
                       for centre in around(outline, width, height, REFERENCE_GAP + SILK_MARGIN)]
            for centre in centres:
                shift_to(field, centre)
                if top.fits(box_of(field)):
                    fitted = box_of(field)
                    break
            if fitted:
                break
        if fitted:
            top.take(fitted)
            shown.append(designator)
        else:
            field.SetVisible(False)
            hidden.append(designator)
    return shown, hidden


THERMAL_GAP, THERMAL_SPOKE = 0.25, 0.3  # mm, the outer fills' thermal reliefs: KiCad's 0.5 mm gap and spoke left seven
# crowded GND pads with one spoke (DRC starved_thermal); 0.3 mm is wider than a signal track [Task 10 ruling]
STRIP_GAP = 0.2  # mm between the copper-free strip and the L1 power-area fill's outline (the fill may not touch it)
GROUND_LEG_MARGIN = 0.5  # mm round a ground-leg MOSFET's own GND copper kept clear of the L1 fill
BUTTON_GAPS = (0.3, 0.6, 0.9, 1.2, 1.5)  # mm from a button's courtyard or body to its name


def place_button_name(board, router, top, bottom, name, button, other_buttons):
    """name beside its button on the top (level or turned 90°, at the label width, then the hole names' narrower
    width; beside the courtyard, else beside the body), nearer this button's centre than any other button's; where
    none fits, on the bottom under the button itself. Returns "top", "bottom" or None."""
    import pcbnew
    courtyard = check_board.courtyard_box(button)
    outlines = [box for box in (courtyard, check_board.body_box(button)) if box]
    own = check_board.footprint_center(button)
    others = [check_board.footprint_center(other) for other in other_buttons]
    for size in (LABEL_SIZE, NAME_SIZE):
        for angle in (0.0, 90.0):
            box = box_of(new_text(board, name, pcbnew.F_SilkS, size, angle))
            centres = [centre for gap in BUTTON_GAPS for outline in outlines
                       for centre in around(outline, box[1] - box[0], box[3] - box[2], gap)
                       if all(math.dist(centre, own) < math.dist(centre, other) - 1.0 for other in others)]
            if place_first(board, router, top, name, pcbnew.F_SilkS, size, centres, angle):
                return "top"
    middle = ((courtyard[0] + courtyard[1]) / 2, (courtyard[2] + courtyard[3]) / 2)
    reach_x, reach_y = (courtyard[1] - courtyard[0]) / 4, (courtyard[3] - courtyard[2]) / 4
    under = sorted(((middle[0] + step_x * reach_x / 4, middle[1] + step_y * reach_y / 4)
                    for step_x in range(-4, 5) for step_y in range(-4, 5)), key=lambda point: math.dist(point, middle))
    return place_first(board, router, bottom, name, pcbnew.B_SilkS, LABEL_SIZE, under) and "bottom" or None


def designator_for(prefix):
    rows = check_board.connections_by_designator()
    return next(designator for designator, row in rows.items() if row["Function"].startswith(prefix))


def add_silkscreen(board, router, board_box):
    import pcbnew
    top, bottom = obstacle_spaces(board, board_box)
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    # the bottom: every hole name, then the module's name and notes in the middle
    names = place_hole_names(board, router, bottom, pcbnew.B_SilkS, required=True, reach=BOTTOM_NAME_REACH)
    version = design_sources.KICAD_DIRECTORY.parent.name
    blocks = [("GDH Electric", TITLE_SIZE), (f"{design_sources.PROJECT_NAME} {version}", TITLE_SIZE)] + \
        [(line, LABEL_SIZE) for line in LEGEND] + [(check_board.USB_ONLY_TEXT, LABEL_SIZE)]
    block_end = BLOCK_TOP
    for value, size in blocks:
        block_end = place_in_block(board, router, bottom, value, size, block_end)
    # the VREF+ link resistor's note, the button names: the top where they fit, else the bottom under the part
    resistor = designator_for("Link from VDDA to MCU VREF+")
    note = REFERENCE_NOTE.format(designator=resistor)
    centre = check_board.footprint_center(footprints[resistor])
    reach = check_board.NOTE_REACH - 1.0
    placed = {}
    placed["note"] = place_first(board, router, top, note, pcbnew.F_SilkS, LABEL_SIZE, route_critical.ring_points(centre, reach)) and "top" \
        or place_first(board, router, bottom, note, pcbnew.B_SilkS, LABEL_SIZE, route_critical.ring_points(centre, reach)) and "bottom"
    buttons = {name: footprints[designator_for(prefix)] for name, prefix in (("RESET", "RESET button"),
                                                                             ("BOOT0", "BOOT0 button"))}
    for name, button in buttons.items():
        placed[name] = place_button_name(board, router, top, bottom, name, button,
                                         [other for other_name, other in buttons.items() if other_name != name])
    missing = [key for key, side in placed.items() if not side]
    if missing:
        raise SystemExit(f"no room for {missing}")
    # then the top's hole names where they fit, then the references in what room is left
    top_names = place_hole_names(board, router, top, pcbnew.F_SilkS, required=False, reach=TOP_NAME_REACH)
    shown, hidden = place_references(board, top)
    # the 3V3 output note ends the bottom's middle block. It is made after every other silkscreen text, so that those
    # texts keep the UUIDs that they had before the note existed [user, 2026-12-11]
    place_in_block(board, router, bottom, check_board.OUTPUT_ONLY_NOTE, LABEL_SIZE, block_end)
    return {"bottom names": names, "top names": top_names, "placed": placed, "references shown": len(shown),
            "references hidden": len(hidden)}


# ---------------------------------------------------------------- fills and notes

def outline_points(zone):
    corners = zone.Outline().COutline(0)
    return [route_critical.document_point(corners.CPoint(index)) for index in range(corners.PointCount())]


def own_ground_copper(board, footprint):
    """The box (document mm) of footprint's GND pads and the L1 GND tracks and vias joined to them on L1."""
    import pcbnew
    shapes = [pad.GetEffectiveShape(pcbnew.F_Cu) for pad in footprint.Pads()
              if str(pad.GetNetname()) == "GND" and pad.IsOnLayer(pcbnew.F_Cu)]
    boxes = [check_board.document_box(pad.GetBoundingBox()) for pad in footprint.Pads()
             if str(pad.GetNetname()) == "GND" and pad.IsOnLayer(pcbnew.F_Cu)]
    remaining = [item for item in board.GetTracks() if str(item.GetNetname()) == "GND" and item.IsOnLayer(pcbnew.F_Cu)]
    grown = True
    while grown:
        grown = False
        for item in list(remaining):
            shape = item.GetEffectiveShape(pcbnew.F_Cu)
            if any(shape.Collide(other) for other in shapes):
                shapes.append(shape)
                boxes.append(check_board.document_box(item.GetBoundingBox()))
                remaining.remove(item)
                grown = True
    return (min(box[0] for box in boxes), max(box[1] for box in boxes), min(box[2] for box in boxes),
            max(box[3] for box in boxes))


def outer_fill(router, layer, outline, name):
    """A GND fill on an outer layer, with the outer fills' thermal reliefs and the board's minimum track width as its
    minimum width (KiCad's 0.25 mm default drops fill from 0.15-0.25 mm lanes, such as the LSE guard's lane mouth)."""
    zone = router.zone("GND", layer, outline, name=name)
    zone.SetMinThickness(route_critical.to_nm(router.design("track width")))
    zone.SetThermalReliefGap(route_critical.to_nm(THERMAL_GAP))
    zone.SetThermalReliefSpokeWidth(route_critical.to_nm(THERMAL_SPOKE))
    return zone


def add_fills(board, router, board_box):
    """L1 GND at each crystal guard and over the power area, clear of the strip and of each ground-leg MOSFET's own GND
    copper (the owner's question 5 answer: separate copper); L4 GND over the board (the strip's rule area splits it)."""
    import pcbnew
    left, right, bottom, top = board_box
    strip = check_board.document_box(check_board.strip_area(board).Outline().BBox())
    for zone in board.Zones():
        name = str(zone.GetZoneName())
        if zone.GetIsRuleArea() and name.startswith(design_sources.CRYSTAL_GUARD_AREA.format("")):
            outer_fill(router, pcbnew.F_Cu, outline_points(zone), f"L1 GND, {name}")
    power = [(left, strip[3] + STRIP_GAP), (right, strip[3] + STRIP_GAP), (right, top), (left, top)]
    outer_fill(router, pcbnew.F_Cu, power, "L1 GND, power area")
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    for designator, row in sorted(check_board.connections_by_designator().items()):
        if row["Function"].startswith("Rail-ground MOSFET"):
            area = place_components.rule_area(board, f"L1 fill keep-out, {designator} ground copper", [pcbnew.F_Cu],
                                              own_ground_copper(board, footprints[designator]),
                                              margin=GROUND_LEG_MARGIN, no_fill=True)
            router.items.append(area)
    outer_fill(router, pcbnew.B_Cu, [(left, bottom), (right, bottom), (right, top), (left, top)], "L4 GND")


def filled_at(board, point, layer, net):
    """True when a zone fill of net on layer covers point (document mm)."""
    import pcbnew
    vector = route_critical.kicad_point(*point)
    return any(not zone.GetIsRuleArea() and str(zone.GetNetname()) == net and zone.IsOnLayer(layer)
               and zone.GetFilledPolysList(layer).Collide(pcbnew.VECTOR2I(vector.x, vector.y)) for zone in board.Zones())


def open_guard_ends(board):
    """The ends (document mm) of L1 GND tracks that touch no other GND copper and no GND fill: what KiCad's DRC reports
    as dangling. route_remaining.py ties every end it can before routing."""
    import pcbnew
    return [tuple(round(value, 2) for value in route_critical.document_point(end))
            for _, end in route_critical.open_ground_ends(board)
            if not filled_at(board, route_critical.document_point(end), pcbnew.F_Cu, "GND")]


def add_order_notes(board, router, board_box):
    """fabrication-notes.md's order-notes section as text on User.Comments, beside the board."""
    import pcbnew
    text = (design_sources.KICAD_DIRECTORY / "fabrication-notes.md").read_text(encoding="utf-8")
    if check_board.ORDER_NOTES_HEADING not in text:
        raise SystemExit(f"fabrication-notes.md has no '{check_board.ORDER_NOTES_HEADING}' section")
    section = text.split(check_board.ORDER_NOTES_HEADING, 1)[1].split("\n## ", 1)[0].strip()
    note = pcbnew.PCB_TEXT(board)
    note.SetText(section)
    note.SetLayer(pcbnew.Cmts_User)
    note.SetTextSize(pcbnew.VECTOR2I(route_critical.to_nm(1.0), route_critical.to_nm(1.0)))
    note.SetTextThickness(route_critical.to_nm(LINE))
    note.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    note.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_TOP)
    note.SetPosition(route_critical.kicad_point(board_box[1] + 5.0, board_box[3]))
    board.Add(note)
    router.items.append(note)


def holds_finished_group(path):
    """True when the board file at path holds group stage:finished. The file is read as text: pcbnew mints UUIDs when
    it reads a board."""
    return f'(group "{FINISHED_GROUP}"' in pathlib.Path(path).read_text(encoding="utf-8")


def save_unfinished(path):
    """Save the board at path without group stage:finished. A group that is still in the file stops the run: main()
    would start a new process for it without end."""
    import pcbnew
    board = pcbnew.LoadBoard(str(path))
    route_critical.delete_group(board, FINISHED_GROUP)
    if not pcbnew.SaveBoard(str(path), board):
        raise SystemExit(f"could not save {path}")
    if holds_finished_group(path):
        raise SystemExit(f"group {FINISHED_GROUP} is still in {path}")


def board_box(board):
    import pcbnew
    outline = [item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts][0]
    start, end = route_critical.document_point(outline.GetStart()), route_critical.document_point(outline.GetEnd())
    return (min(start[0], end[0]), max(start[0], end[0]), min(start[1], end[1]), max(start[1], end[1]))


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Add the outer fills, silkscreen and order notes.")
    parser.add_argument("--board", type=pathlib.Path, default=route_critical.BOARD_PATH)
    options = parser.parse_args(arguments)
    if holds_finished_group(options.board):
        # KiCad mints a UUID for every item it reads, and the seed below is set before the read, as in every stage. The
        # old group's items would shift each UUID that this run gives. So the board is saved without the group and a
        # new process finishes it: the result is the file that the stage gives on a board the earlier stages just
        # laid [finding, 2026-12-11]
        save_unfinished(options.board)
        return subprocess.call([sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()),
                                "--board", str(options.board)])
    design_sources.seed_uuids("finish_board")  # the same UUIDs every run [Task 10 ruling]
    import pcbnew
    board = pcbnew.LoadBoard(str(options.board))
    route_critical.delete_group(board, FINISHED_GROUP)  # the step above left none: no board is finished twice
    router = route_critical.Router(board, "", group_name=FINISHED_GROUP)
    outline = board_box(board)
    add_fills(board, router, outline)
    summary = add_silkscreen(board, router, outline)
    add_order_notes(board, router, outline)
    count = router.finish()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    summary["guard ends left open"] = open_guard_ends(board)
    if not pcbnew.SaveBoard(str(options.board), board):
        raise SystemExit(f"could not save {options.board}")
    local_settings = options.board.with_suffix(".kicad_prl")
    if local_settings.exists():
        local_settings.unlink()
    print(f"finished: {count} items in {FINISHED_GROUP}; {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
