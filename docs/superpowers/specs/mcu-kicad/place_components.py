#!/usr/bin/python3
"""Place the mcu-stm32h725 v0.0.1 parts from placement.csv and add the placement rule areas.

Moves every footprint named in placement.csv to its row (document coordinates, y up, origin at the module centre;
Rotation is KiCad's footprint angle), then deletes the items of group stage:placed and adds the rule areas again, in that
group, and writes the custom design rules (the .kicad_dru beside the board) that make the crystal guards net-aware and
join SOLID_GROUND_PADS' GND pads to the outer fills solid. It changes nothing else. Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B place_components.py [--board PATH] [--placement PATH]

Needs KiCad 9.0.9's pcbnew module (/usr/bin/python3).
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402

BOARD_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pcb")
PLACED_GROUP = design_sources.PLACED_GROUP


def from_millimeters(value):
    import pcbnew
    return pcbnew.FromMM(value)


def move_footprints(board, placement):
    """Every footprint named in placement.csv to its row; returns the designators placement.csv names that the board
    lacks."""
    import pcbnew
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    missing = []
    for designator, row in placement.items():
        footprint = footprints.get(designator)
        if footprint is None:
            missing.append(designator)
            continue
        if footprint.IsLocked():
            raise SystemExit(f"{designator} is locked; placement.csv may not move it")
        x, y = design_sources.kicad_position(float(row["X"]), float(row["Y"]))
        footprint.SetPosition(pcbnew.VECTOR2I(from_millimeters(x), from_millimeters(y)))
        footprint.SetOrientationDegrees(float(row["Rotation"]))
    return missing


# parts whose GND pad joins the outer GND fills solid, not by thermal relief: their pad has room for one spoke only
# (KiCad's DRC wants two), boxed in by their neighbours and the fill's edge [Task 10 ruling]
SOLID_GROUND_PADS = {
    "C32": "220 pF from the SMPS switch node to GND, its GND pad on the Y1 fill's edge; its other pad is on the wide "
           "switch-node copper, so the two pads stay thermally even",
    "U4": "the LM74700-Q1's GND pin, between its neighbours in the SOT-23-6 row",
    "U5": "the TPS25940A-Q1's GND pin 16, between OVP pin 15 and ILIM pin 17: ILIM's L1 run to its hop and OVP's run up "
          "to its via box the pin's east side in, leaving one spoke toward the exposed pad; the exposed pad (pin 21) "
          "joins solid with it",
}
GUARD_MARGIN = 0.5  # mm around the crystal group's courtyards: room for the GND guard track inside the area
PIN_STRIP_MARGIN = 0.2  # mm beyond the crystal pins' pads, short of the neighbouring pins' pads (0.2 mm apart)


def pad_box(pads):
    """(left, right, bottom, top) in document millimetres of the pads' copper."""
    boxes = []
    for pad in pads:
        box = pad.GetBoundingBox()
        left, top = design_sources.document_position(box.GetLeft() / 1e6, box.GetTop() / 1e6)
        right, bottom = design_sources.document_position(box.GetRight() / 1e6, box.GetBottom() / 1e6)
        boxes.append((left, right, bottom, top))
    return (min(box[0] for box in boxes), max(box[1] for box in boxes), min(box[2] for box in boxes),
            max(box[3] for box in boxes))


def document_box(footprints):
    """(left, right, bottom, top) in document millimetres of the footprints' front courtyards."""
    import pcbnew
    boxes = []
    for footprint in footprints:
        footprint.BuildCourtyardCaches()
        box = footprint.GetCourtyard(pcbnew.F_CrtYd).BBox()
        left, top = design_sources.document_position(box.GetLeft() / 1e6, box.GetTop() / 1e6)
        right, bottom = design_sources.document_position(box.GetRight() / 1e6, box.GetBottom() / 1e6)
        boxes.append((left, right, bottom, top))
    return (min(box[0] for box in boxes), max(box[1] for box in boxes), min(box[2] for box in boxes),
            max(box[3] for box in boxes))


def rule_area(board, name, layers, box, margin=0.0, no_tracks=False, no_vias=False, no_fill=False, extra_boxes=()):
    """A rule area over box (document coordinates) grown by margin, joined with extra_boxes (taken as they are); every
    keep-out not asked for is off."""
    import pcbnew
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetZoneName(name)
    layer_set = pcbnew.LSET()
    for layer in layers:
        layer_set.AddLayer(layer)
    zone.SetLayerSet(layer_set)
    zone.SetDoNotAllowTracks(no_tracks)
    zone.SetDoNotAllowVias(no_vias)
    zone.SetDoNotAllowCopperPour(no_fill)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    left, right, bottom, top = box
    shape = None
    for left, right, bottom, top in [(left - margin, right + margin, bottom - margin, top + margin)] + list(extra_boxes):
        rectangle = pcbnew.SHAPE_POLY_SET()
        rectangle.NewOutline()
        for x, y in ((left, top), (right, top), (right, bottom), (left, bottom)):
            kicad_x, kicad_y = design_sources.kicad_position(x, y)
            rectangle.Append(from_millimeters(kicad_x), from_millimeters(kicad_y))
        if shape is None:
            shape = rectangle
        else:
            shape.BooleanAdd(rectangle)
    if shape.OutlineCount() != 1:
        raise SystemExit(f"rule area {name}: its boxes do not join into one outline")
    outline = zone.Outline()
    outline.NewOutline()
    corners = shape.COutline(0)
    for index in range(corners.PointCount()):
        outline.Append(corners.CPoint(index).x, corners.CPoint(index).y)
    board.Add(zone)
    return zone


def crystal_groups(connections):
    """{crystal designator: [the crystal and its load capacitors]} from the HSE and LSE crystal blocks."""
    groups = {}
    for block in ("HSE crystal", "LSE crystal"):
        members = sorted({row["Designator"] for row in connections if row["Block"] == block})
        crystal = [designator for designator in members if designator.startswith("Y")]
        if len(crystal) != 1:
            raise SystemExit(f"block {block}: expected one crystal, found {crystal}")
        groups[crystal[0]] = members
    return groups


def add_rule_areas(board):
    """Task 8 Step 2: per crystal an F.Cu guard over it and its load capacitors (made net-aware by the custom rules) and
    an In1.Cu no-via area under it; the copper-free strip on both outer layers between the MCU box (the MCU and its
    capacitors at the pin) and the power group's box. Returns (areas, custom rules text)."""
    import pcbnew
    connections = [row for row in design_sources.read_connections()  # power flags have no footprint
                   if not row["Designator"].startswith(design_sources.POWER_FLAG_PREFIX)]
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    areas, rules = [], ["(version 1)",
                        "# Written by place_components.py (KiCad plan Task 8). Dedicated to the public domain under CC0 1.0.",
                        "# Each crystal guard forbids F.Cu tracks and vias of every net but the crystal group's own "
                        "(footprint doc section 8: guard ring, no L1 trace between the crystal and its pins)."]
    microcontroller = footprints[design_sources.microcontroller_designator()]
    for crystal, members in crystal_groups(connections).items():
        name = design_sources.CRYSTAL_GUARD_AREA.format(crystal)
        group = document_box(footprints[member] for member in members)
        # the guard runs on to the MCU's crystal pins, so the traces beside the pins are guarded too
        signal_nets = {str(pad.GetNetname()) for pad in footprints[crystal].Pads()} - {"GND", ""}
        pins = pad_box([pad for pad in microcontroller.Pads() if str(pad.GetNetname()) in signal_nets])
        # from the group's edge facing the pins to the pads' outer ends (crystal left or right of its pins)
        across = (group[1], pins[0]) if group[1] <= pins[0] else (pins[1], group[0])
        strip = (across[0], across[1], pins[2] - PIN_STRIP_MARGIN, pins[3] + PIN_STRIP_MARGIN)
        areas.append(rule_area(board, name, [pcbnew.F_Cu], group, margin=GUARD_MARGIN, extra_boxes=[strip]))
        areas.append(rule_area(board, design_sources.CRYSTAL_NO_VIA_AREA.format(crystal), [pcbnew.In1_Cu],
                               document_box([footprints[crystal]]), no_vias=True))
        nets = sorted({str(pad.GetNetname()) for member in members for pad in footprints[member].Pads()} - {""})
        allowed = " && ".join(f"A.NetName != '{net}'" for net in nets)
        rules += ["", f'(rule "{name}"', "\t(layer F.Cu)", "\t(constraint disallow track via)",
                  f"\t(condition \"A.intersectsArea('{name}') && {allowed}\")", ")"]
    power = [row["Designator"] for row in connections if row["Block"] in design_sources.POWER_GROUP_BLOCKS]
    mcu = [design_sources.microcontroller_designator()] + sorted(design_sources.at_pin_capacitors(connections))
    power_box = document_box(footprints[designator] for designator in sorted(set(power)))
    mcu_box = document_box(footprints[designator] for designator in mcu)
    outline = [item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts][0]  # the outline rectangle
    half_width = abs(outline.GetEnd().x - outline.GetStart().x) / 2e6  # the line, not its drawn width
    areas.append(rule_area(board, design_sources.COPPER_FREE_STRIP_AREA, [pcbnew.F_Cu, pcbnew.B_Cu],
                           (-half_width, half_width, mcu_box[3], power_box[2]), no_fill=True))
    members = " || ".join(f"A.memberOfFootprint('{designator}')" for designator in sorted(SOLID_GROUND_PADS))
    rules += ["", "# A GND pad with room for one thermal spoke only joins the outer fills solid (SOLID_GROUND_PADS).",
              '(rule "solid ground pads"', "\t(constraint zone_connection solid)",
              f"\t(condition \"A.Type == 'Pad' && A.NetName == 'GND' && ({members})\")", ")"]
    return areas, "\n".join(rules) + "\n"


def delete_group(board, name):
    """Delete group `name` and every item in it, so the stage can run again. BOARD.Delete, not RemoveItem plus Remove:
    after footprints have moved, that pair leaves KiCad 9's footprint list unreadable from Python (a rerun crashed)."""
    for group in [group for group in board.Groups() if str(group.GetName()) == name]:
        for item in list(group.GetItems()):
            board.Delete(item)
        board.Delete(group)


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Place the parts from placement.csv and add the rule areas.")
    parser.add_argument("--board", type=pathlib.Path, default=BOARD_PATH)
    parser.add_argument("--placement", type=pathlib.Path, default=design_sources.PLACEMENT_PATH)
    options = parser.parse_args(arguments)
    design_sources.seed_uuids("place_components")  # the same UUIDs every run [Task 10 ruling]
    import pcbnew
    board = pcbnew.LoadBoard(str(options.board))
    placement = design_sources.read_placement(options.placement)
    missing = move_footprints(board, placement)
    if missing:
        raise SystemExit(f"placement.csv names parts the board lacks: {missing}")
    delete_group(board, PLACED_GROUP)
    group = pcbnew.PCB_GROUP(board)
    group.SetName(PLACED_GROUP)
    board.Add(group)
    areas, rules = add_rule_areas(board)
    for area in areas:
        group.AddItem(area)
    if not pcbnew.SaveBoard(str(options.board), board):
        raise SystemExit(f"could not save {options.board}")
    options.board.with_suffix(".kicad_dru").write_text(rules, encoding="utf-8")
    local_settings = options.board.with_suffix(".kicad_prl")
    if local_settings.exists():
        local_settings.unlink()
    print(f"placed {len(placement)} parts on {options.board}; {len(areas)} rule areas in group {PLACED_GROUP}; "
          f"custom rules in {options.board.with_suffix('.kicad_dru').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
