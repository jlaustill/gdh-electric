#!/usr/bin/python3
"""Assertions on the mcu-stm32h725 v0.0.1 board, stage by stage.

Each stage runs its own assertions and those of every earlier stage. Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B check_board.py --stage created|placed|critical|finished [--only NAME] [--board PATH]

    --only NAME   limits the critical stage to the assertions of one route_critical.py function
    --board PATH  checks another board (default: modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb)

Needs KiCad 9.0.9's pcbnew module (/usr/bin/python3) and kicad-cli (to export the netlist).
"""
import argparse
import collections
import json
import math
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402  (also puts ../mcu-footprint on sys.path)
import check_netlist  # noqa: E402
import generate_module_footprint  # noqa: E402
import track_bends  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "mcu-calculations"))
import track_temperature_rise  # noqa: E402

BOARD_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pcb")
SCHEMATIC_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_sch")
STAGES = ("created", "placed", "critical", "finished")
TOLERANCE_MILLIMETERS = 0.0005
KICAD_DEFAULT_NET_CLASS = "Default"  # KiCad's fixed name for the default class; fabrication-rules.csv calls it Signal
# Board fiducials: design_sources.FIDUCIAL_FOOTPRINT and FIDUCIAL_REFERENCES (fabrication-notes.md "Assembly").
FIDUCIAL_FOOTPRINT = design_sources.FIDUCIAL_FOOTPRINT
FIDUCIAL_COUNT = len(design_sources.FIDUCIAL_REFERENCES)
CREATED_GROUP = "stage:created"
SHOWN_FIELDS = ("Reference", "Value")  # the two fields a footprint shows (Reference on silkscreen, Value on F.Fab)
# The board-wide minimums, by fabrication-rules.csv rule name -> BOARD_DESIGN_SETTINGS member. Written here
# independently of create_board.py, so a wrong member there shows up as a wrong value here.
MINIMUM_RULE_SETTINGS = {
    "track width": "m_TrackMinWidth",
    "clearance": "m_MinClearance",
    "via drill": "m_MinThroughDrill",
    "via diameter": "m_ViasMinSize",
    "annular width": "m_ViasMinAnnularWidth",
    "hole to hole": "m_HoleToHoleMin",
    "copper to board edge": "m_CopperEdgeClearance",
    "soldermask web": "m_SolderMaskMinWidth",
    "silkscreen text height": "m_MinSilkTextHeight",
    "silkscreen line width": "m_MinSilkTextThickness",
}


def from_millimeters(value):
    return int(round(value * 1e6))


def millimeters(value):
    return round(value / 1e6, 6)


def close(first, second, tolerance=TOLERANCE_MILLIMETERS):
    return abs(first - second) <= tolerance


def expected_hole_positions():
    """{pad number: (x, y)} in document coordinates: signal pads from the section 8 table, rail pads from the
    fit-test.scad rail functions (VIN on the -x side, rail GND on the +x side, as its labels print them)."""
    expected = {f"{row['side']}-{row['row']}-{row['position']}": (row["x"], row["y"])
                for row in design_sources.read_pin_map()}
    scad_text = generate_module_footprint.SCAD_PATH.read_text(encoding="utf-8")
    variables, functions = generate_module_footprint.read_scad(scad_text)
    half_pitch = variables["pitch"] / 2
    for group, function_name in generate_module_footprint.RAIL_GROUPS:
        ys = sorted(generate_module_footprint.evaluate_scad_expression(f"{function_name}({index})", variables,
                                                                       functions)
                    for index in range(int(variables["rail_pins_per_net"])))
        for pad_part, side in (("VIN", -1), ("rail-GND", 1)):
            for index, y in enumerate(ys):
                expected[f"{group}-{pad_part}-{index + 1}"] = (side * half_pitch, y)
    return expected, variables


def footprint_identifier(footprint):
    identifier = footprint.GetFPID()
    return f"{identifier.GetLibNickname()}:{identifier.GetLibItemName()}"


def check_created(board, netlist, report):
    import pcbnew
    settings = board.GetDesignSettings()
    rules = design_sources.read_fabrication_rules()

    def design(rule):
        return rules[(design_sources.DESIGN_VALUE, rule)]

    # layers
    inner_types = [board.GetLayerType(layer) for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu)]
    report.check(board.GetCopperLayerCount() == 4 and inner_types == [pcbnew.LT_POWER, pcbnew.LT_POWER],
                 f"four copper layers ({board.GetCopperLayerCount()}); both inner layers typed power, so the "
                 f"autorouter leaves them alone (types {inner_types}, power = {pcbnew.LT_POWER})")

    # thickness and minimum rules
    wrong = []
    if not close(millimeters(settings.GetBoardThickness()), float(design("board thickness"))):
        wrong.append(f"board thickness {millimeters(settings.GetBoardThickness())}")
    for rule, member in MINIMUM_RULE_SETTINGS.items():
        if not close(millimeters(getattr(settings, member)), float(design(rule))):
            wrong.append(f"{rule} ({member}) {millimeters(getattr(settings, member))} against {design(rule)}")
    report.check(not wrong, f"board thickness and the {len(MINIMUM_RULE_SETTINGS)} minimum rules equal "
                            f"fabrication-rules.csv (wrong: {wrong or 'none'})")

    # net classes: values, then membership of every net on the board
    net_settings = settings.m_NetSettings
    classes = design_sources.net_classes(rules)
    via_drill, via_diameter = float(design("default via drill")), float(design("default via diameter"))
    wrong = []
    for name, values in classes.items():
        kicad_name = KICAD_DEFAULT_NET_CLASS if name == design_sources.DEFAULT_NET_CLASS else name
        netclass = net_settings.GetDefaultNetclass() if kicad_name == KICAD_DEFAULT_NET_CLASS \
            else net_settings.GetNetClassByName(kicad_name)
        if netclass is None or str(netclass.GetName()) != kicad_name:
            wrong.append(f"{name}: missing")
            continue
        found = {"track width": millimeters(netclass.GetTrackWidth()), "clearance": millimeters(netclass.GetClearance()),
                 "via drill": millimeters(netclass.GetViaDrill()), "via diameter": millimeters(netclass.GetViaDiameter())}
        wanted = {"track width": values["track width"], "clearance": values["clearance"], "via drill": via_drill,
                  "via diameter": via_diameter}
        if name == "USB pair":
            found["pair width"] = millimeters(netclass.GetDiffPairWidth())
            found["pair gap"] = millimeters(netclass.GetDiffPairGap())
            wanted["pair width"] = values["track width"]
            wanted["pair gap"] = float(design("USB pair gap"))
        wrong.extend(f"{name} {key} {found[key]} against {wanted[key]}" for key in wanted
                     if not close(found[key], wanted[key]))
    expected_class = {net: name for name, values in classes.items() for net in values["nets"]}
    board_nets = [str(name) for name in board.GetNetInfo().NetsByName().keys() if str(name)]
    misassigned = []
    for net in board_nets:
        wanted = expected_class.get(net, KICAD_DEFAULT_NET_CLASS)
        found = str(net_settings.GetEffectiveNetClass(net).GetName())
        if found != wanted:
            misassigned.append(f"{net}: {found} (want {wanted})")
    missing_nets = sorted(set(expected_class) - set(board_nets))
    report.check(not wrong and not misassigned and not missing_nets,
                 f"net classes equal fabrication-rules.csv (Signal is KiCad's Default): widths, clearances, vias, the "
                 f"USB pair's width and gap; every one of the {len(board_nets)} board nets in its class (wrong: "
                 f"{wrong or 'none'}; misassigned: {misassigned[:5] or 'none'}; class nets not on the board: "
                 f"{missing_nets or 'none'})")

    # outline
    expected_holes, variables = expected_hole_positions()
    edges = [item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts]
    rectangles = [item for item in edges if item.GetShape() == pcbnew.SHAPE_T_RECT]
    center_x, center_y = design_sources.BOARD_CENTER_MILLIMETERS
    outline_ok = False
    if len(edges) == 1 and len(rectangles) == 1:
        start, end = rectangles[0].GetStart(), rectangles[0].GetEnd()
        left, right = sorted((millimeters(start.x), millimeters(end.x)))
        top, bottom = sorted((millimeters(start.y), millimeters(end.y)))
        outline_ok = (close(right - left, variables["board_width"]) and close(bottom - top, variables["board_length"])
                      and close((left + right) / 2, center_x) and close((top + bottom) / 2, center_y))
    report.check(outline_ok, f"Edge.Cuts is one rectangle, {variables['board_width']} x {variables['board_length']} mm "
                             f"(fit-test.scad), centred on {design_sources.BOARD_CENTER_MILLIMETERS} "
                             f"({len(edges)} Edge.Cuts items, {len(rectangles)} rectangles)")

    # the module-holes footprint
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()
                  if not footprint.IsBoardOnly()}
    module = footprints.get(design_sources.MODULE_HOLES_REFERENCE)
    if module is None:
        report.check(False, f"module-holes footprint {design_sources.MODULE_HOLES_REFERENCE} is on the board")
    else:
        position = module.GetPosition()
        report.check(close(millimeters(position.x), center_x) and close(millimeters(position.y), center_y)
                     and module.GetOrientationDegrees() == 0 and module.IsLocked()
                     and module.GetLayer() == pcbnew.F_Cu and module.IsExcludedFromBOM()
                     and module.IsExcludedFromPosFiles(),
                     f"{design_sources.MODULE_HOLES_REFERENCE} at the board centre ({millimeters(position.x)}, "
                     f"{millimeters(position.y)}), unrotated ({module.GetOrientationDegrees()}), locked "
                     f"({module.IsLocked()}), on the front ({module.GetLayer() == pcbnew.F_Cu}), excluded from the BOM "
                     f"({module.IsExcludedFromBOM()}) and from position files ({module.IsExcludedFromPosFiles()})")
        found = {}
        for pad in module.Pads():
            center = pad.GetPosition()
            found[str(pad.GetNumber())] = design_sources.document_position(millimeters(center.x), millimeters(center.y))
        wrong_holes = sorted(number for number, (x, y) in expected_holes.items()
                             if number not in found or not (close(found[number][0], x) and close(found[number][1], y)))
        extra = sorted(set(found) - set(expected_holes))
        report.check(not wrong_holes and not extra,
                     f"hole positions: every {design_sources.MODULE_HOLES_REFERENCE} pad, through document_position(), "
                     f"equals its section 8 row (signal holes) or the fit-test.scad rail functions (rail holes) "
                     f"({len(found)} pads; wrong or missing: {wrong_holes[:6] or 'none'}"
                     f"{' ...' if len(wrong_holes) > 6 else ''}; extra: {extra or 'none'})")

    # every netlist component: one footprint, the parts.csv footprint, the symbol's path, the pad nets
    parts = design_sources.read_designator_parts()
    module_part = design_sources.read_parts_table()["module"]
    footprint_counts = {}
    for footprint in board.GetFootprints():
        if not footprint.IsBoardOnly():
            reference = str(footprint.GetReference())
            footprint_counts[reference] = footprint_counts.get(reference, 0) + 1
    problems = []
    for reference, component in netlist["components"].items():
        wanted_footprint = module_part["Footprint"] if reference == design_sources.MODULE_HOLES_REFERENCE \
            else parts[reference]["Footprint"]
        footprint = footprints.get(reference)
        if footprint is None or footprint_counts[reference] != 1:
            problems.append(f"{reference}: {footprint_counts.get(reference, 0)} footprints")
            continue
        if footprint_identifier(footprint) != wanted_footprint or component["footprint"] != wanted_footprint:
            problems.append(f"{reference}: footprint {footprint_identifier(footprint)} (parts.csv {wanted_footprint})")
        # The schematic may stamp the same component more than once (fit-test and
        # breadboard diagrams stamp the module symbol five times); kicad-cli's
        # tstamp order for the list is not fixed, so the board's footprint path
        # must match one of the component's stamped copies, not its first one.
        prefix = component["sheet path"].rstrip("/")
        wanted_paths = {prefix + "/" + uuid for uuid in component["unit uuids"]}
        if footprint.GetPath().AsString() not in wanted_paths:
            problems.append(f"{reference}: path {footprint.GetPath().AsString()} "
                            f"(not one of the symbol's {sorted(wanted_paths)[:3]}{' ...' if len(wanted_paths) > 3 else ''})")
    strangers = sorted(set(footprint_counts) - set(netlist["components"]))
    report.check(not problems and not strangers,
                 f"every one of the {len(netlist['components'])} netlist components has one footprint, with the "
                 f"parts.csv footprint and a path of one of its symbol's stamped copies; no other footprint but board-only ones "
                 f"(problems: {problems[:5] or 'none'}; footprints with no symbol: {strangers or 'none'})")
    wanted_nets = {(node["reference"], node["pin"]): name for name, nodes in netlist["nets"].items() for node in nodes}
    wrong_nets = []
    for reference, footprint in footprints.items():
        numbers = set()
        for pad in footprint.Pads():
            number = str(pad.GetNumber())
            numbers.add(number)
            wanted = wanted_nets.get((reference, number), "")
            if str(pad.GetNetname()) != wanted:
                wrong_nets.append(f"{reference}.{number or '(unnumbered)'}: {pad.GetNetname() or 'no net'} "
                                  f"(netlist {wanted or 'no net'})")
        wrong_nets.extend(f"{reference}.{pin}: no pad" for owner, pin in wanted_nets
                          if owner == reference and pin not in numbers)
    report.check(not wrong_nets, f"every pad's net equals the netlist ({len(wanted_nets)} netlist pins; wrong: "
                                 f"{sorted(set(wrong_nets))[:5] or 'none'})")
    # fields copied from the schematic stay off the board's print, as KiCad's own schematic update leaves them
    printed = [f"{reference}.{field.GetName()} on {field.GetLayerName()}"
               for reference, footprint in footprints.items() for field in footprint.GetFields()
               if str(field.GetName()) not in SHOWN_FIELDS
               and (field.IsVisible() or field.GetLayer() not in (pcbnew.F_Fab, pcbnew.B_Fab))]
    report.check(not printed, f"every footprint field but {'/'.join(SHOWN_FIELDS)} is hidden on a fabrication layer "
                              f"({len(printed)} not: {printed[:4] or 'none'})")

    # fiducials (fabrication-notes.md "Assembly"); other board-only footprints, such as a logo, may come later
    fiducials = [footprint for footprint in board.GetFootprints() if footprint_identifier(footprint) == FIDUCIAL_FOOTPRINT]
    report.check(len(fiducials) == FIDUCIAL_COUNT
                 and all(footprint.IsBoardOnly() and footprint.IsExcludedFromBOM()
                         and footprint.IsExcludedFromPosFiles() for footprint in fiducials),
                 f"{FIDUCIAL_COUNT} board-only {FIDUCIAL_FOOTPRINT} fiducials, excluded from the BOM and from position "
                 f"files ({[(str(f.GetReference()), footprint_identifier(f)) for f in fiducials]})")

    # the ground plane on the first inner layer (copper zones only: Task 8's rule areas are zones too)
    zones = [zone for zone in board.Zones() if not zone.GetIsRuleArea() and zone.GetLayer() == pcbnew.In1_Cu]
    plane_ok = False
    if len(zones) == 1 and str(zones[0].GetNetname()) == "GND":
        box = zones[0].GetBoundingBox()
        plane_ok = (close(millimeters(box.GetWidth()), variables["board_width"])
                    and close(millimeters(box.GetHeight()), variables["board_length"])
                    and close(millimeters(box.GetCenter().x), center_x) and close(millimeters(box.GetCenter().y), center_y))
    report.check(plane_ok, f"one GND zone on In1.Cu covering the whole outline ({len(zones)} copper zones on In1.Cu)")

    # stage group: the items create_board.py adds besides footprints (Task 7 ruling: footprints stay ungrouped, so the
    # editor moves one part at a time and place_components.py owns their positions)
    created = [group for group in board.Groups() if str(group.GetName()) == CREATED_GROUP]
    members = {item.m_Uuid.AsString() for item in created[0].GetItems()} if len(created) == 1 else set()
    wanted = edges + zones
    grouped_footprints = [str(footprint.GetReference()) for footprint in board.GetFootprints()
                          if footprint.GetParentGroup() is not None]
    report.check(len(created) == 1 and all(item.m_Uuid.AsString() in members for item in wanted)
                 and len(members) == len(wanted) and not grouped_footprints,
                 f"group {CREATED_GROUP} holds exactly the outline and the In1.Cu zone ({len(created)} groups, "
                 f"{len(members)} members); no footprint in a group ({grouped_footprints or 'none'})")

    # origins
    grid, auxiliary = settings.GetGridOrigin(), settings.GetAuxOrigin()
    report.check(all(close(millimeters(point.x), center_x) and close(millimeters(point.y), center_y)
                     for point in (grid, auxiliary)),
                 f"grid origin ({millimeters(grid.x)}, {millimeters(grid.y)}) and drill/place origin "
                 f"({millimeters(auxiliary.x)}, {millimeters(auxiliary.y)}) at the board centre")


# ---------------------------------------------------------------- stage placed (KiCad plan Task 8)

# mm: a part's courtyard comes within this distance of its section 8 table position or range. The plan said 2 mm; the
# table was written before the parts had sizes, and the at-the-pin capacitors fill the first column beside the pins, so
# each group sits one column out: about a 1210's length (4.7 mm) on top of the plan's 2 mm [Task 8 ruling, owner grant].
TABLE_REACH = 6.0
AT_PIN_REACH = 4.0  # mm, pad centre to pad centre, below 1 uF [plan decision: the docs give no distance]
# mm, the same for capacitors of 1 uF and more: bulk charge, not the high-frequency loop [Task 8 ruling, owner grant]
BULK_AT_PIN_REACH = 6.0
BULK_CAPACITANCE = 1e-6  # farads: from here up a capacitor is bulk charge
# mm [owner, 2026-12-10: accepted at checkpoint 4, a consequence of decision 1 (c)]. VDDSMPS has two 10 uF and no
# 100 nF, so one of the two closes its high-frequency loop: that one stands at the pin, within AT_PIN_REACH, and the
# other one part-column behind it. A 1210 is 4.7 mm long: its near pad is 6.5 mm from the pin in the same row and
# 7.2 mm one row down, where it stands
SECOND_BULK_AT_PIN_REACH = 7.5


capacitance = design_sources.capacitance


def at_pin_reaches(capacitors):
    """{designator: placement reach in mm} for the capacitors at one pin, given as {designator: (farads, distance in
    mm)}. Below BULK_CAPACITANCE: AT_PIN_REACH; from there up: BULK_AT_PIN_REACH. A pin that has two or more bulk
    capacitors and no small one has nothing else to close its high-frequency loop: the nearest takes that part, within
    AT_PIN_REACH, and the others stand behind it, within SECOND_BULK_AT_PIN_REACH."""
    bulk = sorted((designator for designator, (farads, _) in capacitors.items() if farads >= BULK_CAPACITANCE),
                  key=lambda designator: capacitors[designator][1])
    bulk_only = len(bulk) == len(capacitors) and len(bulk) >= 2
    reaches = {}
    for designator, (farads, _) in capacitors.items():
        if farads < BULK_CAPACITANCE or (bulk_only and designator == bulk[0]):
            reaches[designator] = AT_PIN_REACH
        else:
            reaches[designator] = SECOND_BULK_AT_PIN_REACH if bulk_only else BULK_AT_PIN_REACH
    return reaches
# Footprint doc §8 "Where the parts go": table row (the start of its Part cell) -> connections.csv Block of its parts
SECTION_8_GROUPS = {"LSE crystal": "LSE crystal", "SMPS": "MCU core supply", "HSE crystal": "HSE crystal",
                    "VDDA bead": "Analog supply and reference", "VBAT diode": "Backup supply"}
# The owner put the buttons inside the power area [user, 2026-12-07, Task 8]; this block may lie in its bounding box
BUTTON_BLOCK = "Reset and boot"


def scad_variables():
    return generate_module_footprint.read_scad(generate_module_footprint.SCAD_PATH.read_text(encoding="utf-8"))[0]


def scad_button_positions():
    """[(x, y), ...] of the buttons in fit-test.scad's top_markings, in its loop order."""
    text = generate_module_footprint.SCAD_PATH.read_text(encoding="utf-8")
    found = re.search(r"for \(x = \[([^\]]+)\]\)\s*translate\(\[x, ([^\]]+)\]\)\s*outline_rectangle\(button_size", text)
    y = float(found.group(2))
    return [(float(x), y) for x in found.group(1).split(",")]


def document_box(box):
    """(left, right, bottom, top) in document millimetres of a KiCad BOX2I."""
    left, top = design_sources.document_position(millimeters(box.GetLeft()), millimeters(box.GetTop()))
    right, bottom = design_sources.document_position(millimeters(box.GetRight()), millimeters(box.GetBottom()))
    return left, right, bottom, top


def union_box(boxes):
    boxes = list(boxes)
    return (min(box[0] for box in boxes), max(box[1] for box in boxes), min(box[2] for box in boxes),
            max(box[3] for box in boxes))


def box_gap(first, second):
    """Distance between two (left, right, bottom, top) boxes; 0 when they touch or overlap."""
    dx = max(0.0, second[0] - first[1], first[0] - second[1])
    dy = max(0.0, second[2] - first[3], first[2] - second[3])
    return math.hypot(dx, dy)


def boxes_overlap(first, second):
    """True when two boxes share an area (touching edges do not count)."""
    return (first[0] < second[1] - TOLERANCE_MILLIMETERS and second[0] < first[1] - TOLERANCE_MILLIMETERS
            and first[2] < second[3] - TOLERANCE_MILLIMETERS and second[2] < first[3] - TOLERANCE_MILLIMETERS)


def pad_center(pad):
    position = pad.GetPosition()
    return design_sources.document_position(millimeters(position.x), millimeters(position.y))


def footprint_center(footprint):
    position = footprint.GetPosition()
    return design_sources.document_position(millimeters(position.x), millimeters(position.y))


def courtyard_box(footprint):
    """The box of the footprint's courtyard on its own side (B.CrtYd once flipped), or None if it has none."""
    import pcbnew
    courtyard = footprint.GetCourtyard(pcbnew.B_CrtYd if footprint.IsFlipped() else pcbnew.F_CrtYd)
    return document_box(courtyard.BBox()) if courtyard.OutlineCount() else None


def nearest_pad_distance(first_pads, second_pads):
    return min(math.dist(pad_center(first), pad_center(second)) for first in first_pads for second in second_pads)


def body_box(footprint):
    """The union box of the footprint's F.Fab drawings (not texts): the package body."""
    import pcbnew
    shapes = [item for item in footprint.GraphicalItems()
              if item.GetLayer() == pcbnew.F_Fab and item.GetClass() == "PCB_SHAPE"]
    return union_box(document_box(item.GetBoundingBox()) for item in shapes)


def expected_zone(designator, block, function):
    """The placement.csv Zone a part's doc row names. Power zones: passives doc §5 ("USB-C end" for the CC, OVP, ILIM and
    DEVSLP resistors; "regulator zone" for the regulator's resistors) and power-path doc §3.7 constraint 1. The others are
    footprint doc §8 "Where the parts go" rows; passives doc §5 calls all of them "MCU" (its thermal class, §2: "MCU/SMPS
    zone")."""
    if block in ("USB-C port", "VBUS protection"):
        return "USB-C port"
    if block in ("Power path", "Regulator"):
        return "Power"
    if block in ("HSE crystal", "LSE crystal"):
        return "Crystal"
    if block == "Analog supply and reference":
        return "Analog"
    if block == "MCU core supply":
        found = design_sources.AT_PIN_FUNCTION.search(function)
        return "MCU" if found and found.group(1) == "VCAP" else "SMPS"
    if block == BUTTON_BLOCK and (function.split(" ")[1:2] == ["button"] or re.search(r"at the \w+ button", function)):
        return "Buttons"
    return "MCU"


def check_placed(board, netlist, report):
    import pcbnew
    placement = design_sources.read_placement()
    bill = set(design_sources.read_designator_parts())
    connections = {}
    for row in design_sources.read_connections():
        if not row["Designator"].startswith(design_sources.POWER_FLAG_PREFIX):  # power flags have no footprint
            connections.setdefault(row["Designator"], row)
    variables = scad_variables()
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    board_top = variables["board_length"] / 2
    half_width, half_length = variables["board_width"] / 2, variables["board_length"] / 2
    outline = (-half_width, half_width, -half_length, half_length)
    edge_limit = float(design_sources.read_fabrication_rules()[(design_sources.FABRICATION_LIMIT,
                                                                  "copper to board edge")])
    microcontroller = design_sources.microcontroller_designator()
    mcu_center = (variables["mcu_center_x"], variables["mcu_center_y"])

    # every BOM designator: a row, on the board where its row says, on the front, inside the outline
    missing = sorted(bill - set(placement))
    misplaced, back, outside = [], [], []
    for designator, row in placement.items():
        footprint = footprints.get(designator)
        if footprint is None:
            misplaced.append(f"{designator}: not on the board")
            continue
        x, y = footprint_center(footprint)
        rotation = (footprint.GetOrientationDegrees() - float(row["Rotation"])) % 360
        if not (close(x, float(row["X"])) and close(y, float(row["Y"])) and min(rotation, 360 - rotation) < 1e-6):
            misplaced.append(f"{designator}: ({x}, {y}, {footprint.GetOrientationDegrees()}) against the row "
                             f"({row['X']}, {row['Y']}, {row['Rotation']})")
        if footprint.GetLayer() != pcbnew.F_Cu or footprint.IsFlipped():
            back.append(designator)
        for pad in footprint.Pads():
            box = document_box(pad.GetBoundingBox())
            room = min(box[0] - outline[0], outline[1] - box[1], box[2] - outline[2], outline[3] - box[3])
            if room < edge_limit - TOLERANCE_MILLIMETERS:
                outside.append(f"{designator}.{pad.GetNumber()} {room:.2f}")
    report.check(not missing and not misplaced and not back and not outside,
                 f"every BOM designator has a placement.csv row ({len(placement)} rows; missing {missing or 'none'}); "
                 f"each footprint sits at its row ({misplaced[:4] or 'all'}); all on the front ({back or 'all'}); every "
                 f"pad at least the fab limit {edge_limit} mm inside the outline (short: {outside[:4] or 'none'})")
    overhang = [(designator, box_gap(box, outline)) for designator in bill if designator in footprints
                for box in [courtyard_box(footprints[designator])] if box and not (
                    box[0] >= outline[0] - TOLERANCE_MILLIMETERS and box[1] <= outline[1] + TOLERANCE_MILLIMETERS
                    and box[2] >= outline[2] - TOLERANCE_MILLIMETERS and box[3] <= outline[3] + TOLERANCE_MILLIMETERS)]
    usb_connector = next(designator for designator, row in connections.items()
                         if row["Block"] == "USB-C port" and row["Function"].startswith("USB-C receptacle"))
    report.check(all(designator == usb_connector for designator, _ in overhang),
                 f"every courtyard inside the outline but the USB-C receptacle's, which overhangs at the owner's Molex "
                 f"edge position (USB-C doc §0) (outside: {[designator for designator, _ in overhang] or 'none'})")

    # the MCU: centre from fit-test.scad, pin 1 and each package edge as footprint doc §8 "MCU orientation" names
    mcu = footprints[microcontroller]
    center = footprint_center(mcu)
    offsets = {}
    for pad in mcu.Pads():
        x, y = pad_center(pad)
        offsets[str(pad.GetNumber())] = (x - center[0], y - center[1])
    edges = (range(1, 37), range(37, 73), range(73, 109), range(109, 145))
    facing = ((-1, 0), (0, -1), (1, 0), (0, 1))  # left edge faces -x, bottom -y, right +x, top +y (the USB-C end)
    wrong_edge = [number for pins, (sign_x, sign_y) in zip(edges, facing) for number in pins
                  if not (sign_x * offsets[str(number)][0] > abs(offsets[str(number)][1])
                          if sign_x else sign_y * offsets[str(number)][1] > abs(offsets[str(number)][0]))]
    pin_one = offsets["1"]
    report.check(close(center[0], mcu_center[0]) and close(center[1], mcu_center[1]),
                 f"{microcontroller} centre ({center[0]}, {center[1]}) at fit-test.scad's (mcu_center_x, mcu_center_y) = {mcu_center}")
    report.check(pin_one[0] < 0 < pin_one[1] and not wrong_edge,
                 f"{microcontroller} pin 1 toward the (-x, +y) corner (offset {pin_one}); pins 1-36 face -x, 37-72 -y, "
                 f"73-108 +x, 109-144 +y (footprint doc §8 \"MCU orientation\") (on the wrong edge: "
                 f"{wrong_edge[:6] or 'none'})")

    # the USB-C receptacle: centred at usb_c_center_x, its F.Fab board-edge line on the +y Edge.Cuts line
    connector = footprints[usb_connector]
    x, _ = footprint_center(connector)
    lines = [item for item in connector.GraphicalItems() if item.GetLayer() == pcbnew.F_Fab
             and item.GetClass() == "PCB_SHAPE" and item.GetShape() == pcbnew.SHAPE_T_SEGMENT]
    ends = [design_sources.document_position(millimeters(point.x), millimeters(point.y))
            for line in lines for point in (line.GetStart(), line.GetEnd())]
    report.check(close(x, variables["usb_c_center_x"]) and len(lines) == 1
                 and all(close(end[1], board_top) for end in ends),
                 f"{usb_connector} centred at usb_c_center_x {variables['usb_c_center_x']} (x {x}); its one F.Fab board-"
                 f"edge line lies on the +y Edge.Cuts line y {board_top} ({len(lines)} lines, ends {ends}) (USB-C doc "
                 f"§0 and §2.4: Molex's recommended position)")

    # buttons: fit-test.scad positions, RESET first as in the section 8 row; pads longer along y (button doc §2)
    table = design_sources.read_where_the_parts_go()
    button_row = next(value for key, value in table.items() if key.startswith("RESET and BOOT0"))
    row_positions = [(float(x), float(y)) for x, y in re.findall(r"\(([-\d.]+), ([-\d.]+)\)", button_row[2])]
    scad_positions = scad_button_positions()
    buttons = {}
    for designator, row in connections.items():
        for index, name in enumerate(("RESET button", "BOOT0 button")):
            if row["Function"].startswith(name):
                buttons[designator] = row_positions[index]
    wrong = []
    for designator, wanted in sorted(buttons.items()):
        found = footprint_center(footprints[designator])
        pads = union_box(document_box(pad.GetBoundingBox()) for pad in footprints[designator].Pads())
        if not (close(found[0], wanted[0]) and close(found[1], wanted[1])) or pads[3] - pads[2] <= pads[1] - pads[0]:
            wrong.append(f"{designator} at {found}, pad extent x {pads[1] - pads[0]:.2f} y {pads[3] - pads[2]:.2f}")
    report.check(len(buttons) == 2 and sorted(row_positions) == sorted(scad_positions) and not wrong,
                 f"RESET and BOOT0 at the fit-test.scad positions {scad_positions}, in the section 8 row's order "
                 f"{row_positions} ({sorted(buttons)}); each pad extent longer along y than x (button doc §2) "
                 f"(wrong: {wrong or 'none'})")

    # section 8 table groups: each part's courtyard within TABLE_REACH of the row's position or range
    far = []
    for row_start, block in SECTION_8_GROUPS.items():
        x_range, y_range, _, _ = next(value for key, value in table.items() if key.startswith(row_start))
        target = (mcu_center[0] + x_range[0], mcu_center[0] + x_range[-1], mcu_center[1] + y_range[0],
                  mcu_center[1] + y_range[-1])
        for designator, row in connections.items():
            pin_name = design_sources.AT_PIN_FUNCTION.search(row["Function"])
            if row["Block"] != block or (row_start == "SMPS" and pin_name and pin_name.group(1) == "VCAP"):
                continue  # the VCAP capacitors are in the "VDD 100 nF x13, VCAP 100 nF x3" row, at their pins
            gap = box_gap(courtyard_box(footprints[designator]), target)
            report.info(f"section 8 \"{row_start}\": {designator} courtyard {gap:.2f} mm from x {x_range} y {y_range} "
                        f"(relative to the MCU centre)")
            if gap > TABLE_REACH + TOLERANCE_MILLIMETERS:
                far.append(f"{designator} {gap:.2f}")
    report.check(not far, f"the crystals with their load capacitors, the SMPS parts, the VDDA/VREF+ parts and the VBAT "
                          f"parts each within {TABLE_REACH} mm of their footprint doc §8 table position or range "
                          f"(farther: {far or 'none'})")

    # capacitors "at the pin": a pad within its reach (at_pin_reaches) of the pin's pad, centre to centre
    at_pin, far = {}, []
    names = design_sources.read_designator_parts()
    by_pin = {}
    for designator, (pin_name, pin_number) in design_sources.at_pin_capacitors().items():
        pin_pad = next(pad for pad in mcu.Pads() if str(pad.GetNumber()) == pin_number)
        distance = nearest_pad_distance(footprints[designator].Pads(), [pin_pad])
        by_pin.setdefault((pin_number, pin_name), {})[designator] = (capacitance(names[designator]["Name"]), distance)
    for (pin_number, pin_name), capacitors in by_pin.items():
        for designator, reach in at_pin_reaches(capacitors).items():
            distance = at_pin[designator] = capacitors[designator][1]
            report.info(f"at the pin: {designator} ({names[designator]['Name']}) to {microcontroller} pin {pin_number} "
                        f"({pin_name}) {distance:.2f} mm (reach {reach})")
            if distance > reach + TOLERANCE_MILLIMETERS:
                far.append(f"{designator} {distance:.2f}")
    report.check(at_pin and not far, f"each of the {len(at_pin)} capacitors blocks doc §4 places at the pin has a pad "
                                     f"within {AT_PIN_REACH} mm of its pin's pad, {BULK_AT_PIN_REACH} mm from 1 uF up; "
                                     f"on a pin with such capacitors only, the nearest within {AT_PIN_REACH} mm and "
                                     f"the others {SECOND_BULK_AT_PIN_REACH} mm (farther: {far or 'none'})")

    # zones
    wrong_zone = [f"{designator} {row['Zone']} (want {expected_zone(designator, connections[designator]['Block'], connections[designator]['Function'])})"
                  for designator, row in placement.items() if designator in connections
                  and row["Zone"] != expected_zone(designator, connections[designator]["Block"],
                                                   connections[designator]["Function"])]
    report.check(not wrong_zone, f"each Zone equals the zone its doc row names; Power or USB-C port exactly on the "
                                 f"{'/'.join(design_sources.POWER_GROUP_BLOCKS)} blocks (wrong: {wrong_zone or 'none'})")

    # the power group (power-path doc §3.7 constraints 1 and 3)
    power = [designator for designator, row in connections.items() if row["Block"] in design_sources.POWER_GROUP_BLOCKS]
    top_row = max(document_box(pad.GetBoundingBox())[3] for pad in mcu.Pads() if 109 <= int(pad.GetNumber()) <= 144)
    low = [designator for designator in power if courtyard_box(footprints[designator])[2] < top_row - TOLERANCE_MILLIMETERS]
    power_box = union_box(courtyard_box(footprints[designator]) for designator in power)
    intruders = [designator for designator, row in connections.items()
                 if designator not in power and row["Block"] != BUTTON_BLOCK and courtyard_box(footprints[designator])
                 and boxes_overlap(courtyard_box(footprints[designator]), power_box)]
    decoupling = [microcontroller] + sorted(at_pin)
    mcu_box = union_box(courtyard_box(footprints[designator]) for designator in decoupling)
    inside_mcu = [designator for designator in power if boxes_overlap(courtyard_box(footprints[designator]), mcu_box)]
    report.check(not low, f"every power-group courtyard above the MCU's +y pad row, y {top_row:.2f} (below: {low or 'none'})")
    report.check(not intruders, f"no other part in the power group's box x {power_box[0]:.2f}..{power_box[1]:.2f}, y "
                                f"{power_box[2]:.2f}..{power_box[3]:.2f}; the {BUTTON_BLOCK} parts may (owner, 2026-12-07) "
                                f"(inside: {intruders or 'none'})")
    report.check(not inside_mcu, f"no power-group part in the box of the MCU and its at-the-pin capacitors, x "
                                 f"{mcu_box[0]:.2f}..{mcu_box[1]:.2f}, y {mcu_box[2]:.2f}..{mcu_box[3]:.2f} (inside: "
                                 f"{inside_mcu or 'none'})")

    # USB-C: ESD array nearer J1 than the MCU (USB-C doc §4 (f)); Rd nearest its CC contact (§6); connector-side TVS and
    # capacitor nearest the VBUS contacts among the VBUS parts (§5.3 item 3)
    pair_nets = {"PA11", "PA12"}
    esd = next(designator for designator, row in connections.items() if "ESD array" in row["Function"]
               and row["Block"] == "USB-C port")
    to_connector = nearest_pad_distance(footprints[esd].Pads(), [pad for pad in connector.Pads()
                                                                  if str(pad.GetNetname()) in pair_nets])
    to_mcu = nearest_pad_distance(footprints[esd].Pads(), [pad for pad in mcu.Pads() if str(pad.GetNetname()) in pair_nets])
    report.check(to_connector < to_mcu, f"ESD array {esd} nearer to {usb_connector} ({to_connector:.2f} mm) than to "
                                        f"{microcontroller} ({to_mcu:.2f} mm)")
    others = [designator for designator in footprints if designator not in (usb_connector, design_sources.MODULE_HOLES_REFERENCE)
              and not footprints[designator].IsBoardOnly()]
    wrong = []
    for designator, row in connections.items():
        contact = re.search(r"at USB-C contact (\w+)$", row["Function"])
        if contact:
            contact_pads = [pad for pad in connector.Pads() if str(pad.GetNumber()) == contact.group(1)]
            distances = {other: nearest_pad_distance(footprints[other].Pads(), contact_pads) for other in others}
            nearest = min(distances, key=distances.get)
            report.info(f"CC contact {contact.group(1)}: {designator} {distances[designator]:.2f} mm, nearest {nearest}")
            if nearest != designator:
                wrong.append(f"{contact.group(1)}: {nearest} before {designator}")
    vbus_net = next(net for net, nodes in netlist["nets"].items()
                    if any(node["reference"] == usb_connector and node["pin"] == "A4" for node in nodes))
    vbus_contacts = [pad for pad in connector.Pads() if str(pad.GetNetname()) == vbus_net]
    vbus_parts = sorted({node["reference"] for node in netlist["nets"][vbus_net]} & set(others))
    distances = {part: nearest_pad_distance(footprints[part].Pads(), vbus_contacts) for part in vbus_parts}
    first = [designator for designator, row in connections.items() if row["Function"].endswith("at the USB-C connector")
             or "at the USB-C connector VBUS" in row["Function"]]
    rest = [part for part in vbus_parts if part not in first]
    report.info(f"VBUS contacts: {', '.join(f'{part} {distances[part]:.2f} mm' for part in sorted(distances, key=distances.get))}")
    report.check(not wrong and len(first) == 2 and all(distances[part] < min(distances[other] for other in rest)
                                                       for part in first),
                 f"each CC resistor is the nearest part to its CC contact; the connector-side TVS and capacitor {first} "
                 f"are nearer the {vbus_net} contacts than the net's other parts {rest} (wrong: {wrong or 'none'})")

    # the two rail-ground MOSFETs: separate copper [user, 2026-12-06, question 5], so apart by a body width
    ground_leg = [designator for designator, row in connections.items() if row["Function"].startswith("Rail-ground MOSFET")]
    bodies = [body_box(footprints[designator]) for designator in ground_leg]
    width = min(min(box[1] - box[0], box[3] - box[2]) for box in bodies)
    gap = box_gap(bodies[0], bodies[1]) if len(bodies) == 2 else 0.0
    report.check(len(bodies) == 2 and gap >= width - TOLERANCE_MILLIMETERS,
                 f"rail-ground MOSFETs {ground_leg} bodies {gap:.2f} mm apart, at least one body width {width:.2f} mm")

    # the top-edge fan-out corridors, judged on pad copper (Task 8 ruling); J1's shield legs are fixed by owner decisions
    regulator_row = next(value for key, value in table.items() if key.startswith("Regulator and power path"))
    corridor = [float(value) for value in re.search(r"x ±([\d.]+)\.\.±([\d.]+)", regulator_row[3]).groups()]
    in_corridor, connector_note = [], "none"
    for designator, footprint in footprints.items():
        if designator == design_sources.MODULE_HOLES_REFERENCE:
            continue
        for pad in footprint.Pads():
            box = document_box(pad.GetBoundingBox())
            for sign in (-1, 1):
                low_x, high_x = sorted((sign * corridor[0], sign * corridor[1]))
                if box[3] > top_row and boxes_overlap(box, (low_x, high_x, top_row, board_top)):
                    depth = min(box[1] - low_x, high_x - box[0])
                    if designator == usb_connector:
                        connector_note = f"{designator}.{pad.GetNumber()} {depth:.2f} mm in (accepted)"
                    else:
                        in_corridor.append(f"{designator}.{pad.GetNumber()}")
    report.check(not in_corridor, f"no pad copper in the corridors x ±{corridor[0]}..±{corridor[1]} from y {top_row:.2f} to "
                                  f"the +y edge (footprint doc §8) (inside: {in_corridor[:6] or 'none'}; "
                                  f"{usb_connector}: {connector_note})")

    # courtyards and module labels
    boxes = {designator: courtyard_box(footprint) for designator, footprint in footprints.items()}
    overlaps = []
    names = sorted(designator for designator, box in boxes.items() if box)
    for index, first_name in enumerate(names):
        for second_name in names[index + 1:]:
            if boxes_overlap(boxes[first_name], boxes[second_name]):
                shared = pcbnew.SHAPE_POLY_SET(footprints[first_name].GetCourtyard(pcbnew.F_CrtYd))
                shared.BooleanIntersection(footprints[second_name].GetCourtyard(pcbnew.F_CrtYd))
                if shared.Area() / 1e12 > 1e-6:
                    overlaps.append(f"{first_name}/{second_name}")
    report.check(not overlaps, f"no courtyard overlaps another ({len(names)} courtyards; overlapping: {overlaps[:6] or 'none'})")
    module = footprints[design_sources.MODULE_HOLES_REFERENCE]
    labels = [(str(item.GetText()).replace("\n", "/"), document_box(item.GetBoundingBox())) for item in module.GraphicalItems()
              if item.GetLayer() == pcbnew.F_SilkS and item.GetClass() == "PCB_TEXT"]
    covered = [f"{designator} on {text}" for text, label in labels for designator in names
               if designator != design_sources.MODULE_HOLES_REFERENCE and boxes_overlap(boxes[designator], label)]
    fixed_parts = [usb_connector] + sorted(buttons)  # positions fixed by fit-test.scad and the owner's J1 decisions
    report.check(all(item.split(" ")[0] in fixed_parts for item in covered),
                 f"no courtyard covers a module label ({', '.join(text for text, _ in labels)}) but those of the parts "
                 f"fit-test.scad and the owner fix in place, {fixed_parts} (Task 8 finding for the owner) "
                 f"(covering: {covered or 'none'})")

    # module labels off every other footprint's pads by the generator's silkscreen margin, on KiCad's drawn strokes
    # (the fab clips silkscreen on pads) [user, 2026-12-07: move the +y labels clear of the USB-C receptacle]
    margin = from_millimeters(generate_module_footprint.SILKSCREEN_TO_PAD_MILLIMETERS)
    on_pads = sorted({f"{str(item.GetText()).replace(chr(10), '/')} / {designator}.{pad.GetNumber()}"
                      for item in module.GraphicalItems() if item.GetLayer() == pcbnew.F_SilkS
                      and item.GetClass() == "PCB_TEXT"
                      for designator, footprint in footprints.items() if footprint is not module
                      for pad in footprint.Pads() if pad.IsOnLayer(pcbnew.F_Cu)
                      and item.GetEffectiveShape(pcbnew.F_SilkS).Collide(pad.GetEffectiveShape(pcbnew.F_Cu), margin)})
    report.check(not on_pads, f"every module label stays {generate_module_footprint.SILKSCREEN_TO_PAD_MILLIMETERS} mm "
                              f"off every other footprint's pads, on KiCad's drawn strokes (too close: "
                              f"{on_pads[:6] or 'none'})")

    # fiducials: an asymmetric L on the front, clear for twice their radius (fabrication-notes.md "Assembly")
    fiducials = [footprint for footprint in footprints.values() if footprint_identifier(footprint) == FIDUCIAL_FOOTPRINT]
    points = [footprint_center(footprint) for footprint in fiducials]
    corner = None
    for index, point in enumerate(points):
        legs = [(other[0] - point[0], other[1] - point[1]) for other in points if other is not point]
        if len(legs) == 2:
            cosine = (legs[0][0] * legs[1][0] + legs[0][1] * legs[1][1]) / (math.hypot(*legs[0]) * math.hypot(*legs[1]))
            if abs(cosine) < 0.02:
                corner = index
    asymmetric = corner is not None and math.hypot(
        *[sum(point[axis] for index, point in enumerate(points) if index != corner) for axis in (0, 1)]) >= 1.0
    clear = []
    for footprint, point in zip(fiducials, points):
        radius = max(millimeters(pad.GetSize().x) for pad in footprint.Pads())  # twice the copper radius
        for other in footprints.values():
            if other is footprint:
                continue
            items = list(other.Pads()) + [item for item in list(other.GraphicalItems()) + list(other.GetFields())
                                          if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.F_Cu)
                                          and (item.GetClass() != "PCB_FIELD" or item.IsVisible())]
            for item in items:
                if box_gap(document_box(item.GetBoundingBox()), (point[0], point[0], point[1], point[1])) < radius:
                    clear.append(f"{footprint.GetReference()}: {other.GetReference()}")
    report.check(len(fiducials) == FIDUCIAL_COUNT and all(footprint.GetLayer() == pcbnew.F_Cu for footprint in fiducials)
                 and asymmetric and not clear,
                 f"{FIDUCIAL_COUNT} fiducials on the front in an L (corner {corner}), the other two not symmetric about "
                 f"the board centre, no copper or silkscreen within twice their radius ({points}; too close: "
                 f"{sorted(set(clear)) or 'none'})")

    check_rule_areas(board, footprints, connections, power_box, mcu_box, outline, report)


def copper_layers(zone):
    import pcbnew
    return [layer for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if zone.IsOnLayer(layer)]


def check_rule_areas(board, footprints, connections, power_box, mcu_box, outline, report):
    """The Task 8 Step 2 rule areas, in group stage:placed, and the custom rules that make the guards net-aware."""
    import pcbnew
    areas = {str(zone.GetZoneName()): zone for zone in board.Zones() if zone.GetIsRuleArea()}
    rules_path = pathlib.Path(board.GetFileName()).with_suffix(".kicad_dru")  # place_components.py writes it
    rules = rules_path.read_text(encoding="utf-8") if rules_path.is_file() else ""
    crystals = {designator: row["Block"] for designator, row in connections.items()
                if row["Block"] in ("HSE crystal", "LSE crystal") and designator.startswith("Y")}
    wanted, problems = [], []
    for crystal, block in sorted(crystals.items()):
        group = [designator for designator, row in connections.items() if row["Block"] == block]
        group_box = union_box(courtyard_box(footprints[designator]) for designator in group)
        nets = sorted({str(pad.GetNetname()) for designator in group for pad in footprints[designator].Pads()} - {""})
        guard = areas.get(design_sources.CRYSTAL_GUARD_AREA.format(crystal))
        no_via = areas.get(design_sources.CRYSTAL_NO_VIA_AREA.format(crystal))
        wanted += [guard, no_via]
        if guard is None or no_via is None:
            problems.append(f"{crystal}: area missing")
            continue
        guard_box, no_via_box = document_box(guard.GetBoundingBox()), document_box(no_via.GetBoundingBox())
        crystal_box = courtyard_box(footprints[crystal])
        if not (copper_layers(guard) == [pcbnew.F_Cu] and guard_box[0] <= group_box[0]
                and guard_box[1] >= group_box[1] and guard_box[2] <= group_box[2] and guard_box[3] >= group_box[3]):
            problems.append(f"{crystal}: the F.Cu guard does not enclose {group}")
        if not (copper_layers(no_via) == [pcbnew.In1_Cu] and no_via.GetDoNotAllowVias()
                and no_via_box[0] <= crystal_box[0] and no_via_box[1] >= crystal_box[1]
                and no_via_box[2] <= crystal_box[2] and no_via_box[3] >= crystal_box[3]):
            problems.append(f"{crystal}: the In1.Cu no-via area does not cover it")
        name = design_sources.CRYSTAL_GUARD_AREA.format(crystal)
        rule = re.search(r'\(rule "' + re.escape(name) + r'"(.*?)\n\)', rules, re.S)
        allowed = sorted(re.findall(r"A\.NetName != '([^']+)'", rule.group(1))) if rule else []
        if not rule or "(layer F.Cu)" not in rule.group(1) or "(constraint disallow track via)" not in rule.group(1) \
                or f"A.intersectsArea('{name}')" not in rule.group(1) or allowed != nets:
            problems.append(f"{crystal}: no custom rule forbidding F.Cu tracks and vias of nets other than {nets}")
    strip = areas.get(design_sources.COPPER_FREE_STRIP_AREA)
    wanted.append(strip)
    if strip is None:
        problems.append("copper-free strip missing")
    else:
        box = document_box(strip.GetBoundingBox())
        layers = copper_layers(strip)
        if not (layers == [pcbnew.F_Cu, pcbnew.B_Cu] and strip.GetDoNotAllowCopperPour()
                and not strip.GetDoNotAllowTracks() and close(box[0], outline[0]) and close(box[1], outline[1])
                and close(box[2], mcu_box[3]) and close(box[3], power_box[2]) and box[3] - box[2] >= 1.0):
            problems.append(f"copper-free strip y {box[2]:.2f}..{box[3]:.2f} on {layers} (want F.Cu and B.Cu, no fill, "
                            f"full width, from the MCU box top {mcu_box[3]:.2f} to the power box bottom {power_box[2]:.2f}, "
                            f"at least 1 mm)")
    placed = [group for group in board.Groups() if str(group.GetName()) == design_sources.PLACED_GROUP]
    members = {item.m_Uuid.AsString() for item in placed[0].GetItems()} if len(placed) == 1 else set()
    report.check(not problems and len(placed) == 1 and all(area is not None and area.m_Uuid.AsString() in members
                                                          for area in wanted) and len(members) == len(wanted),
                 f"rule areas in group {design_sources.PLACED_GROUP}: per crystal a net-aware F.Cu guard around it and "
                 f"its load capacitors and an In1.Cu no-via area under it; the copper-free strip on both outer layers "
                 f"between the power and MCU boxes ({len(members)} members; problems: {problems or 'none'})")


# ---------------------------------------------------------------- stage critical (KiCad plan Task 9)

POINT_TOLERANCE = 0.001  # mm: two copper points closer than this are one point


class Copper:
    """One net's copper as a graph. Nodes: pads ("pad", designator, number), vias ("via", index), track ends
    ("end", layer, x, y) and filled zones ("zone", index, layer). Edges join what touches, weighted by track length, so a
    shortest path from a pad orders the pads by copper distance. Coordinates are document millimetres."""

    def __init__(self, board, net):
        import pcbnew
        self.pcbnew = pcbnew
        self.net = net
        self.tracks = [item for item in board.GetTracks() if str(item.GetNetname()) == net
                       and item.GetClass() in ("PCB_TRACK", "PCB_ARC")]
        self.vias = [item for item in board.GetTracks() if str(item.GetNetname()) == net and item.GetClass() == "PCB_VIA"]
        self.pads = [(str(footprint.GetReference()), pad) for footprint in board.GetFootprints() for pad in footprint.Pads()
                     if str(pad.GetNetname()) == net]
        self.zones = [zone for zone in board.Zones() if not zone.GetIsRuleArea() and str(zone.GetNetname()) == net]
        self.edges = {}
        self._build()

    def _link(self, first, second, weight=0.0):
        self.edges.setdefault(first, {})
        self.edges.setdefault(second, {})
        if weight < self.edges[first].get(second, math.inf):
            self.edges[first][second] = self.edges[second][first] = weight

    def _point_nodes(self, layer, point):
        """Nodes a point on a layer touches: vias, pads and zones under it."""
        x, y = point
        vector = self.pcbnew.VECTOR2I(int(round(design_sources.kicad_position(x, y)[0] * 1e6)),
                                      int(round(design_sources.kicad_position(x, y)[1] * 1e6)))
        found = []
        for index, via in enumerate(self.vias):
            if via.HitTest(vector, 0) and via.IsOnLayer(layer):
                found.append(("via", index))
        for designator, pad in self.pads:
            if pad.IsOnLayer(layer) and pad.HitTest(vector, 0):
                found.append(("pad", designator, str(pad.GetNumber())))
        for index, zone in enumerate(self.zones):
            if zone.IsOnLayer(layer) and zone.GetFilledPolysList(layer).Contains(vector):
                found.append(("zone", index, layer))
        return found

    def _build(self):
        ends = {}
        for track in self.tracks:
            layer = track.GetLayer()
            start, end = (tuple(round(value, 3) for value in document_point_of(track.GetStart())),
                          tuple(round(value, 3) for value in document_point_of(track.GetEnd())))
            first, second = ("end", layer, *start), ("end", layer, *end)
            self._link(first, second, math.dist(start, end))
            for node, point in ((first, start), (second, end)):
                ends.setdefault(layer, []).append((node, point))
                for other in self._point_nodes(layer, point):
                    self._link(node, other)
        for layer, points in ends.items():  # an end that lands on another track's end, or on its middle
            for node, point in points:
                for track in self.tracks:
                    if track.GetLayer() != layer:
                        continue
                    start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
                    if distance_to_segment(point, start, end) <= millimeters(track.GetWidth()) / 2:
                        self._link(node, ("end", layer, *(round(value, 3) for value in start)), math.dist(point, start))
                        self._link(node, ("end", layer, *(round(value, 3) for value in end)), math.dist(point, end))
        for index, via in enumerate(self.vias):  # a via joins every layer's items at its spot
            self.edges.setdefault(("via", index), {})
            centre = document_point_of(via.GetPosition())
            for layer in (self.pcbnew.F_Cu, self.pcbnew.In1_Cu, self.pcbnew.In2_Cu, self.pcbnew.B_Cu):
                for other in self._point_nodes(layer, centre):
                    if other != ("via", index):
                        self._link(("via", index), other)
            for track in self.tracks:  # and a track it sits on the middle of, as KiCad's connectivity does
                start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
                if via.IsOnLayer(track.GetLayer()) and distance_to_segment(centre, start, end) <= millimeters(
                        track.GetWidth()) / 2:
                    layer = track.GetLayer()
                    self._link(("via", index), ("end", layer, *(round(value, 3) for value in start)),
                               math.dist(centre, start))
                    self._link(("via", index), ("end", layer, *(round(value, 3) for value in end)),
                               math.dist(centre, end))
        for designator, pad in self.pads:  # a through-hole pad joins zones on every layer it fills into
            node = ("pad", designator, str(pad.GetNumber()))
            self.edges.setdefault(node, {})
            for index, zone in enumerate(self.zones):  # zones here are single-layer
                layer = zone.GetLayer()
                if pad.IsOnLayer(layer) and zone.GetFilledPolysList(layer).Collide(pad.GetEffectiveShape(layer)):
                    self._link(node, ("zone", index, layer))

    def distances(self, sources, skip_kinds=()):
        """Copper distance from the nearest source node to every node it reaches (Dijkstra); nodes whose kind ("via",
        "zone") is in skip_kinds are never entered, so ("via", "zone") keeps the walk on the tracks and pads alone."""
        import heapq
        best = {source: 0.0 for source in sources if source in self.edges}
        queue = [(0.0, index, source) for index, source in enumerate(best)]
        heapq.heapify(queue)
        counter = len(queue)
        while queue:
            reached, _, node = heapq.heappop(queue)
            if reached > best.get(node, math.inf):
                continue
            for other, weight in self.edges.get(node, {}).items():
                if other[0] in skip_kinds:
                    continue
                if reached + weight < best.get(other, math.inf):
                    best[other] = reached + weight
                    counter += 1
                    heapq.heappush(queue, (best[other], counter, other))
        return best

    def pad_node(self, designator, number):
        return ("pad", designator, str(number))

    def reaches(self, first, second):
        return second in self.distances([first])

    def layers(self):
        return sorted({track.GetLayer() for track in self.tracks})


def document_point_of(vector):
    return design_sources.document_position(millimeters(vector.x), millimeters(vector.y))


def distance_to_segment(point, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dx * dx + dy * dy
    if length == 0:
        return math.dist(point, start)
    share = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length))
    return math.dist(point, (start[0] + share * dx, start[1] + share * dy))


CRYSTALS = {"route_high_speed_crystal": "HSE crystal", "route_low_speed_crystal": "LSE crystal"}
GUARD_RAY_STEP_DEGREES = 10  # the crystal guard is probed by rays this far apart
GUARD_LANE_MARGIN = 0.2  # mm beyond the crystal pins' pads: place_components.PIN_STRIP_MARGIN, the lane's half-margin
GUARD_PROBE = 0.8  # mm each side of the VREF+ trace in which a GND guard track must run
PAD_EXIT_ALLOWANCE = 1.5  # mm from a pad where a trace may leave its guard to reach the pad
CONSTRAINT_6_AREA = 645.0  # mm^2, power-path doc §3.7 constraint 6 (about 1 in^2 on the ORed node)


def net_tracks(board, net, layer=None):
    return [item for item in board.GetTracks() if str(item.GetNetname()) == net and item.GetClass() in ("PCB_TRACK", "PCB_ARC")
            and (layer is None or item.GetLayer() == layer)]


def net_vias(board, net):
    return [item for item in board.GetTracks() if str(item.GetNetname()) == net and item.GetClass() == "PCB_VIA"]


def track_length(tracks):
    return sum(math.dist(document_point_of(track.GetStart()), document_point_of(track.GetEnd())) for track in tracks)


def pads_by(board):
    return {(str(footprint.GetReference()), str(pad.GetNumber())): pad
            for footprint in board.GetFootprints() for pad in footprint.Pads()}


def walk_to_vias(board, pad, layer):
    """The vias a pad reaches over tracks of its own net on one layer, without passing another pad."""
    net = str(pad.GetNetname())
    tracks = net_tracks(board, net, layer)
    vias = net_vias(board, net)
    shape = pad.GetEffectiveShape(layer)
    frontier = [track for track in tracks if track.GetEffectiveShape(layer).Collide(shape)]
    seen, reached = set(), set()
    own = pad.m_Uuid.AsString()  # not `other is not pad`: pcbnew hands out a new Python object for a pad each time
    others = [other for footprint in board.GetFootprints() for other in footprint.Pads()
              if str(other.GetNetname()) == net and other.m_Uuid.AsString() != own and other.IsOnLayer(layer)]
    while frontier:
        track = frontier.pop()
        if track.m_Uuid.AsString() in seen:
            continue
        seen.add(track.m_Uuid.AsString())
        track_shape = track.GetEffectiveShape(layer)
        for via in vias:
            if via.GetEffectiveShape(layer).Collide(track_shape):
                reached.add(via.m_Uuid.AsString())
        if any(other.GetEffectiveShape(layer).Collide(track_shape) for other in others):
            continue
        frontier.extend(other for other in tracks if other.m_Uuid.AsString() not in seen
                        and other.GetEffectiveShape(layer).Collide(track_shape))
    return reached


def group_items(board, name):
    groups = [group for group in board.Groups() if str(group.GetName()) == name]
    return list(groups[0].GetItems()) if groups else []


def check_ground_return(board, netlist, report):
    """Blocks doc §4 B2: each VSS pin straight to the solid ground plane through its own via."""
    import pcbnew
    microcontroller = design_sources.microcontroller_designator()
    l2_tracks = [item for item in board.GetTracks() if item.GetClass() in ("PCB_TRACK", "PCB_ARC")
                 and item.GetLayer() == pcbnew.In1_Cu]
    planes = [zone for zone in board.Zones() if not zone.GetIsRuleArea() and zone.GetLayer() == pcbnew.In1_Cu]
    pieces = [zone.GetFilledPolysList(pcbnew.In1_Cu).OutlineCount() for zone in planes]
    report.check(not l2_tracks and pieces == [1], f"L2 holds no track ({len(l2_tracks)}); its GND zone fills as one piece "
                                                  f"(pieces {pieces}) (footprint doc §8 stack-up)")
    pads = pads_by(board)
    vss = [row["Pin number"] for row in design_sources.read_connections()
           if row["Designator"] == microcontroller and row["Pin name"] == "VSS"]
    own, shared, missing = {}, [], []
    for number in vss:
        reached = walk_to_vias(board, pads[(microcontroller, number)], pcbnew.F_Cu)
        if not reached:
            missing.append(number)
        for via in reached:
            if via in own:
                shared.append(f"{own[via]}/{number}")
            own[via] = number
    report.check(vss and not missing and not shared, f"each of the {len(vss)} VSS pins reaches its own GND via on L1 "
                                                     f"(blocks doc §4 B2) (no via: {missing or 'none'}; shared: "
                                                     f"{shared or 'none'})")
    crystals = [footprint for footprint in board.GetFootprints() if str(footprint.GetReference()).startswith("Y")]
    under = [str(crystal.GetReference()) for crystal in crystals for via in board.GetTracks() if via.GetClass() == "PCB_VIA"
             and crystal.GetCourtyard(pcbnew.F_CrtYd).Collide(via.GetEffectiveShape(pcbnew.F_Cu))]
    report.check(not under, f"no via under a crystal (under: {under or 'none'})")


# The left row's signal lanes: design_sources.SIGNAL_LANE_LENGTH (Task 10 ruling)


def signal_lanes(board):
    """{(pin number, net): (start, end)} for each pad of the MCU's left row whose net joins only MCU pins and module
    holes: from the pad's inner end, design_sources.SIGNAL_LANE_LENGTH inward."""
    microcontroller = design_sources.microcontroller_designator()
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    hole_nets = {str(pad.GetNetname()) for pad in footprints[design_sources.MODULE_HOLES_REFERENCE].Pads()}
    elsewhere = {str(pad.GetNetname()) for designator, footprint in footprints.items()
                 if designator not in (microcontroller, design_sources.MODULE_HOLES_REFERENCE) for pad in footprint.Pads()}
    centre = document_point_of(footprints[microcontroller].GetPosition())
    lanes = {}
    for pad in footprints[microcontroller].Pads():
        net = str(pad.GetNetname())
        if net not in hole_nets or net in elsewhere or net in ("", "GND", "3V3"):
            continue
        x, y = pad_center(pad)
        if not design_sources.left_row_pad((x, y), centre):
            continue
        size = pad.GetSize(pad.GetPrincipalLayer())
        start = (x + millimeters(max(size.x, size.y)) / 2, y)
        lanes[(str(pad.GetNumber()), net)] = (start, (start[0] + design_sources.SIGNAL_LANE_LENGTH, y))
    return lanes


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


def check_signal_lanes(board, netlist, report):
    """No via of another net within design_sources.SIGNAL_LANE_KEEP_OUT of a left-row lane, and no L1 track of another
    net closer to it than its half width, the clearance and the half width of a Signal-class track in the lane."""
    import pcbnew
    lanes = signal_lanes(board)
    vias = [(str(via.GetNetname()), document_point_of(via.GetPosition())) for via in board.GetTracks()
            if via.GetClass() == "PCB_VIA"]
    blocked = sorted({f"pin {number} ({net}) by {other} via ({point[0]:.2f}, {point[1]:.2f})"
                      for (number, net), (start, end) in lanes.items() for other, point in vias
                      if other != net and distance_to_segment(point, start, end) < design_sources.SIGNAL_LANE_KEEP_OUT})
    rules = design_sources.read_fabrication_rules()
    reach = float(rules[(design_sources.DESIGN_VALUE, "clearance")]) \
        + float(rules[(design_sources.DESIGN_VALUE, "Signal track width")]) / 2
    tracks = [(str(track.GetNetname()), document_point_of(track.GetStart()), document_point_of(track.GetEnd()),
               millimeters(track.GetWidth())) for track in board.GetTracks()
              if track.GetClass() == "PCB_TRACK" and track.GetLayer() == pcbnew.F_Cu]
    blocked += sorted({f"pin {number} ({net}) by {other} track ({first[0]:.2f}, {first[1]:.2f})-({second[0]:.2f}, "
                       f"{second[1]:.2f})"
                       for (number, net), (start, end) in lanes.items() for other, first, second, width in tracks
                       if other != net and segment_gap(start, end, first, second) < width / 2 + reach - 1e-6})
    report.check(lanes and not blocked, f"each of the {len(lanes)} left-row MCU pins on a module hole keeps its straight "
                                        f"lane ({design_sources.SIGNAL_LANE_LENGTH} mm inward of the pad) clear of other "
                                        f"nets' vias by {design_sources.SIGNAL_LANE_KEEP_OUT} mm and of their L1 tracks "
                                        f"(blocked: {blocked or 'none'})")


# Routed copper from an at-the-pin capacitor's pad to its pin, on L1 tracks alone: at most this many times its placement
# reach (AT_PIN_REACH, BULK_AT_PIN_REACH) [Task 9 ruling: the docs give no length; 1.5x lets a join leave the pad row
# and turn once, and stops one that detours around the package]
JOIN_REACH_FACTOR = 1.5
OWN_GROUP_PINS = ("VDDSMPS", "VDDA", "VREF+")  # their capacitors are routed and checked with the SMPS and analog groups


def decoupling_join_check(pin_names=None):
    def check(board, netlist, report):
        """Blocks doc §4: each capacitor at the pin joined to its pin on L1 by a short trace."""
        microcontroller = design_sources.microcontroller_designator()
        values = {designator: part["Name"] for designator, part in design_sources.read_designator_parts().items()}
        long, unjoined, lengths = [], [], []
        copper_by_net = {}
        for capacitor, (pin_name, number) in sorted(design_sources.at_pin_capacitors().items()):
            if (pin_names is None and pin_name in OWN_GROUP_PINS) or (pin_names is not None and pin_name not in pin_names):
                continue
            pin = pads_by(board)[(microcontroller, number)]
            net = str(pin.GetNetname())
            copper = copper_by_net.setdefault(net, Copper(board, net))
            supply = next(str(pad.GetNumber()) for designator, pad in copper.pads if designator == capacitor)
            reached = copper.distances([("pad", capacitor, supply)], skip_kinds=("via", "zone"))
            length = reached.get(("pad", microcontroller, number))
            reach = BULK_AT_PIN_REACH if capacitance(values[capacitor]) >= BULK_CAPACITANCE else AT_PIN_REACH
            if length is None:
                unjoined.append(capacitor)
            elif length > JOIN_REACH_FACTOR * reach:
                long.append(f"{capacitor} {length:.1f} mm")
            else:
                lengths.append(length)
        report.check(lengths and not long and not unjoined,
                     f"each capacitor at the pin joins its pin on L1 within {JOIN_REACH_FACTOR}x its placement reach "
                     f"(blocks doc §4) ({len(lengths)} joined, longest {max(lengths, default=0):.1f} mm; too long: "
                     f"{long or 'none'}; not joined on L1: {unjoined or 'none'})")
    check.__name__ = "check_decoupling_joins"
    return check


VSSSMPS_PIN, VDDSMPS_PIN, VFBSMPS_PIN = "14", "16", "17"  # blocks doc §4 B6, B3, B5
# mm of L1 track from VDDSMPS to its nearest input capacitor [owner, 2026-12-10: accepted at checkpoint 4, a
# consequence of decision 1 (c); issue #1 left the limit to be set once the capacitors stood at the pin]. A 0.3 mm
# track over the L2 plane adds about 0.4 nH for each mm and a 1210 capacitor has about 1 nH of its own: within 2.5 mm
# the track adds no more than the capacitor does
INPUT_LOOP_LIMIT = 2.5


def check_switching_supply(board, netlist, report):
    """Blocks doc §4 B3-B6, footprint doc §8: the MCU's SMPS loop small, its switch node on L1 with no via."""
    import pcbnew
    microcontroller = design_sources.microcontroller_designator()
    node = "CORE_SUPPLY_SWITCH_NODE"
    copper = Copper(board, node)
    tracks = net_tracks(board, node)
    joined = copper.distances([("pad", microcontroller, "15")])
    pads = [("pad", designator, str(pad.GetNumber())) for designator, pad in copper.pads]
    unjoined = [pad for pad in pads if pad not in joined]
    report.check(tracks and not net_vias(board, node) and copper.layers() == [pcbnew.F_Cu] and not unjoined,
                 f"switch node {node}: on L1 only, no via, every pad joined ({len(tracks)} tracks, "
                 f"{track_length(tracks):.2f} mm; unjoined: {unjoined or 'none'})")
    pads = pads_by(board)
    own = walk_to_vias(board, pads[(microcontroller, VSSSMPS_PIN)], pcbnew.F_Cu)
    report.check(bool(own), f"VSSSMPS (pin {VSSSMPS_PIN}) reaches its own GND via on L1 (blocks doc §4 B6) "
                            f"({len(own)} vias)")
    input_capacitors = sorted(designator for designator, (name, _) in design_sources.at_pin_capacitors().items()
                        if name == "VDDSMPS")
    supply = Copper(board, "3V3")
    reached = supply.distances([("pad", microcontroller, VDDSMPS_PIN)], skip_kinds=("via", "zone"))
    lengths = {capacitor: next((value for node, value in reached.items() if node[:2] == ("pad", capacitor)), None)
               for capacitor in input_capacitors}
    report.check(input_capacitors and all(value is not None for value in lengths.values()),
                 f"VDDSMPS (pin {VDDSMPS_PIN}) joins its input capacitors on L1 tracks, no via or plane (blocks doc §4 B3) "
                 f"({', '.join(f'{key} ' + (f'{value:.1f} mm' if value is not None else 'not joined') for key, value in lengths.items())})")
    joined = {capacitor: value for capacitor, value in lengths.items() if value is not None}
    nearest = min(joined, key=joined.get, default=None)
    ground_vias = set()
    if nearest is not None:
        ground_pad = next(pad for pad in pads_by_designator(board, nearest) if str(pad.GetNetname()) == "GND")
        ground_vias = walk_to_vias(board, ground_pad, pcbnew.F_Cu)
    report.check(nearest is not None and joined[nearest] <= INPUT_LOOP_LIMIT and bool(ground_vias),
                 f"VDDSMPS input loop: " + (f"{nearest} {joined[nearest]:.1f}" if nearest else "no capacitor within any")
                 + f" mm of L1 track from pin {VDDSMPS_PIN} (limit {INPUT_LOOP_LIMIT} mm); its GND pad reaches "
                   f"{len(ground_vias)} GND vias on L1 without passing another pad (blocks doc §4 B3, B6)")
    core = Copper(board, "CORE_SUPPLY")
    output_capacitors = sorted(designator for designator, row in connections_by_designator().items()
                         if row["Block"] == "MCU core supply" and designator.startswith("C")
                         and any(str(pad.GetNetname()) == "CORE_SUPPLY" for pad in pads_by_designator(board, designator))
                         and designator not in design_sources.at_pin_capacitors())
    inductor_output = [("pad", designator, str(pad.GetNumber())) for designator, pad in core.pads
                       if designator.startswith("L")]
    reached = core.distances([("pad", microcontroller, VFBSMPS_PIN)])
    missing = [node[1] for node in inductor_output if node not in reached] + \
              [capacitor for capacitor in output_capacitors if not any(node[:2] == ("pad", capacitor) for node in reached)]
    report.check(output_capacitors and inductor_output and not missing,
                 f"VFBSMPS (pin {VFBSMPS_PIN}) joins the inductor's output and the output capacitors {output_capacitors} "
                 f"(blocks doc §4 B5) (not joined: {missing or 'none'})")
    # B6's shortest loop through the B5 capacitors: each returns to the plane beside its own pad, not through the pad
    # (and the via) of a neighbour whose current it would then share
    own_vias = {capacitor: len(walk_to_vias(board, next(pad for pad in pads_by_designator(board, capacitor)
                                                         if str(pad.GetNetname()) == "GND"), pcbnew.F_Cu))
                for capacitor in output_capacitors}
    report.check(output_capacitors and all(own_vias.values()),
                 f"the output capacitors' GND pads each reach a GND via on L1 without passing another pad "
                 f"({', '.join(f'{capacitor} {count}' for capacitor, count in own_vias.items())}) (blocks doc §4 B6)")
    loop = [designator for designator, row in connections_by_designator().items() if row["Block"] == "MCU core supply"
            and expected_zone(designator, row["Block"], row["Function"]) == "SMPS"]
    box = union_box(courtyard_box(footprint) for footprint in board.GetFootprints()
                    if str(footprint.GetReference()) in loop)
    report.info(f"SMPS loop parts {sorted(loop)}: box x {box[0]:.2f}..{box[1]:.2f}, y {box[2]:.2f}..{box[3]:.2f} "
                f"({box[1] - box[0]:.2f} x {box[3] - box[2]:.2f} mm)")


CORE_NODE_PINS = ("68", "70", "103", "105", "140", "143")  # VCAP 68/103/140 and VDDLDO 70/105/143: blocks doc §4 B5


def left_fan_area(board):
    """(left, right, bottom, top) in document mm: where the left row's lanes fan out under the body north of the VFBSMPS
    feed (design_sources.LEFT_FAN_EAST_EDGE_FROM_CENTRE)."""
    microcontroller = design_sources.microcontroller_designator()
    footprint = next(item for item in board.GetFootprints() if str(item.GetReference()) == microcontroller)
    centre = document_point_of(footprint.GetPosition())
    lanes = signal_lanes(board)
    feed = pad_center(next(pad for pad in footprint.Pads() if str(pad.GetNumber()) == VFBSMPS_PIN))
    return (min(end[0] for _, end in lanes.values()), centre[0] - design_sources.LEFT_FAN_EAST_EDGE_FROM_CENTRE,
            feed[1] + 1.0, max(start[1] for start, _ in lanes.values()) - 1.0)


def check_core_trunk(board, netlist, report):
    """Blocks doc §3 and §4 B5: VFBSMPS, the three VCAP pins and the three VDDLDO pins are one node (VCORE). The supply
    run does not route it, so the critical stage joins all seven pins in copper, planes aside."""
    microcontroller = design_sources.microcontroller_designator()
    reached = Copper(board, "CORE_SUPPLY").distances([("pad", microcontroller, VFBSMPS_PIN)], skip_kinds=("zone",))
    missing = [number for number in CORE_NODE_PINS if ("pad", microcontroller, number) not in reached]
    import pcbnew
    left, right, bottom, top = left_fan_area(board)
    corners = [(left, bottom), (right, bottom), (right, top), (left, top)]
    inside = [f"({start[0]:.2f}, {start[1]:.2f})-({end[0]:.2f}, {end[1]:.2f})"
              for start, end, half in ((document_point_of(track.GetStart()), document_point_of(track.GetEnd()),
                                        millimeters(track.GetWidth()) / 2)
                                       for track in net_tracks(board, "CORE_SUPPLY", pcbnew.F_Cu))
              if any(left < point[0] < right and bottom < point[1] < top for point in (start, end))
              or any(segment_gap(start, end, first, second) < half for first, second in zip(corners, corners[1:] + corners[:1]))]
    report.check(not inside, f"VCORE: no L1 star copper in the left row's fan-out area x {left:.2f}..{right:.2f}, "
                             f"y {bottom:.2f}..{top:.2f} (in it: {inside or 'none'})")
    report.check(not missing, f"VCORE: VFBSMPS (pin {VFBSMPS_PIN}) joins every VCAP and VDDLDO pin "
                              f"{', '.join(CORE_NODE_PINS)} in copper (blocks doc §4 B5) (not joined: {missing or 'none'})")


def connections_by_designator():
    found = {}
    for row in design_sources.read_connections():
        if not row["Designator"].startswith(design_sources.POWER_FLAG_PREFIX):
            found.setdefault(row["Designator"], row)
    return found


def usb_receptacle_designator():
    """The designator of the USB-C receptacle (connections.csv's Function column)."""
    return next(designator for designator, row in connections_by_designator().items()
                if row["Function"].startswith("USB-C receptacle"))


def crystal_check(block):
    def check(board, netlist, report):
        """Footprint doc §8: each crystal net on L1 only with no via, enclosed by a GND guard track with at least two vias
        to L2; nothing else crosses the guard area. The net's copper is all its critical-stage function's: a later
        stage adds none (Freerouting lays a second wire to a pad it does not take as joined)."""
        import pcbnew
        rows = connections_by_designator()
        group = [designator for designator, row in rows.items() if row["Block"] == block]
        crystal = next(designator for designator in group if designator.startswith("Y"))
        footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
        nets = sorted({str(pad.GetNetname()) for pad in footprints[crystal].Pads()} - {"GND", ""})
        problems = []
        for net in nets:
            copper = Copper(board, net)
            joined = copper.distances([copper.pad_node(*copper.pads[0][:1], str(copper.pads[0][1].GetNumber()))])
            unjoined = [f"{designator}.{pad.GetNumber()}" for designator, pad in copper.pads
                        if ("pad", designator, str(pad.GetNumber())) not in joined]
            if not net_tracks(board, net) or net_vias(board, net) or copper.layers() != [pcbnew.F_Cu] or unjoined:
                problems.append(f"{net}: layers {copper.layers()}, {len(net_vias(board, net))} vias, unjoined {unjoined}")
            groups = collections.Counter(str(item.GetParentGroup().GetName()) if item.GetParentGroup() else "no group"
                                         for item in board.GetTracks() if str(item.GetNetname()) == net)
            problems += [f"{net}: {count} items of {name}" for name, count in sorted(groups.items())
                         if not name.startswith("stage:critical:")]
        area = next((zone for zone in board.Zones() if zone.GetIsRuleArea()
                     and str(zone.GetZoneName()) == design_sources.CRYSTAL_GUARD_AREA.format(crystal)), None)
        if area is None:
            report.check(False, f"{crystal}: guard area missing")
            return
        outline = area.Outline()
        guard = [track for track in net_tracks(board, "GND", pcbnew.F_Cu)
                 if outline.Collide(track.GetEffectiveShape(pcbnew.F_Cu))]
        guard_vias = [via for via in net_vias(board, "GND")
                      if any(via.GetEffectiveShape(pcbnew.F_Cu).Collide(track.GetEffectiveShape(pcbnew.F_Cu))
                             for track in guard)]
        center = footprint_center(footprints[crystal])
        open_rays = []
        segments = [(document_point_of(track.GetStart()), document_point_of(track.GetEnd())) for track in guard]
        box = document_box(area.GetBoundingBox())
        reach = math.hypot(box[1] - box[0], box[3] - box[2])
        microcontroller = footprints[design_sources.microcontroller_designator()]
        pins = [pad for pad in microcontroller.Pads() if str(pad.GetNetname()) in nets]
        pin_box = union_box(document_box(pad.GetBoundingBox()) for pad in pins)
        # the guard's one opening is the lane mouth: the arm of the guard area from the group's edge facing the pins to
        # the pins (place_components.add_rule_areas), which holds no other net [Task 9 ruling]
        group_box = union_box(courtyard_box(footprints[designator]) for designator in group)
        across = (group_box[1], pin_box[0]) if group_box[1] <= pin_box[0] else (pin_box[1], group_box[0])
        lane = (across[0], across[1], pin_box[2] - GUARD_LANE_MARGIN, pin_box[3] + GUARD_LANE_MARGIN)
        for step in range(0, 360, GUARD_RAY_STEP_DEGREES):
            angle = math.radians(step)
            end = (center[0] + reach * math.cos(angle), center[1] + reach * math.sin(angle))
            hits = [first_hit(center, end, start, stop) for start, stop in segments]
            hits = [hit for hit in hits if hit is not None]
            towards_pins = segment_hits_box(center, end, lane)
            if not hits and not towards_pins:
                open_rays.append(step)
        others = [f"{item.GetNetname()}" for item in board.GetTracks()
                  if str(item.GetNetname()) not in nets + ["GND"]
                  and (item.GetClass() == "PCB_VIA" or item.GetLayer() == pcbnew.F_Cu)
                  and outline.Collide(item.GetEffectiveShape(pcbnew.F_Cu))]
        report.check(not problems and guard and len(guard_vias) >= 2 and not open_rays and not others,
                     f"{crystal}: nets {nets} on L1 only with no via, all pads joined, all copper the critical stage's "
                     f"(problems: {problems or 'none'}); "
                     f"GND guard of {len(guard)} tracks with {len(guard_vias)} vias encloses it (open toward "
                     f"{open_rays or 'nothing'} degrees, the pins excepted); nothing else crosses the guard area "
                     f"({sorted(set(others)) or 'nothing'})")
    return check


def first_hit(start, end, segment_start, segment_end):
    """Fraction along start-end where it crosses the segment, or None."""
    (x1, y1), (x2, y2), (x3, y3), (x4, y4) = start, end, segment_start, segment_end
    denominator = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denominator) < 1e-12:
        return None
    along = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denominator
    across = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denominator
    return along if 0 <= along <= 1 and 0 <= across <= 1 else None


def segment_hits_box(start, end, box):
    corners = [(box[0], box[2]), (box[1], box[2]), (box[1], box[3]), (box[0], box[3])]
    if box[0] <= end[0] <= box[1] and box[2] <= end[1] <= box[3]:
        return True
    return any(first_hit(start, end, corners[index], corners[(index + 1) % 4]) is not None for index in range(4))


BOTTOM_LEFT_STRIP = 2.5  # mm east of the inner hole column's pads kept free of critical copper, rows 7 to 9 [Task 10 ruling]


def check_bottom_left_strip(board, netlist, report):
    """The VREF+ climb and its guards keep a strip BOTTOM_LEFT_STRIP wide free of critical-stage copper, east of the L
    inner pads from L inner 7's centre to L inner 9's pad. PA0-PA4 run north through it to the hole gaps beside L inner 8,
    and two of them drop to L4 there: with the climb in the corridor's middle, its west guard and a stitching via left
    1.74 mm, which takes four tracks and no via [Task 10 ruling]."""
    import pcbnew
    holes = {str(pad.GetNumber()): pad for pad in board.FindFootprintByReference(design_sources.MODULE_HOLES_REFERENCE).Pads()}
    row7, row9 = holes["L-inner-7"], holes["L-inner-9"]
    radius = millimeters(row9.GetSize(pcbnew.F_Cu).x) / 2
    left = document_point_of(row9.GetPosition())[0] + radius
    bottom = document_point_of(row7.GetPosition())[1]
    top = document_point_of(row9.GetPosition())[1] - radius
    box = pcbnew.BOX2I(pcbnew.VECTOR2I(pcbnew.FromMM(150 + left), pcbnew.FromMM(100 - top)),
                       pcbnew.VECTOR2L(pcbnew.FromMM(BOTTOM_LEFT_STRIP), pcbnew.FromMM(top - bottom)))
    outline = pcbnew.SHAPE_RECT(box)
    inside = []
    for item in board.GetTracks():
        group = item.GetParentGroup()
        if not group or not str(group.GetName()).startswith("stage:critical:"):
            continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if item.IsOnLayer(layer) and item.GetEffectiveShape(layer).Collide(outline, 0):
                inside.append(f"{item.GetClass()} {item.GetNetname()} at {document_point_of(item.GetPosition())}")
                break
    report.check(not inside, f"no critical copper within {BOTTOM_LEFT_STRIP:g} mm east of the L inner pads from row 7 to "
                             f"row 9 (x {left:.2f} to {left + BOTTOM_LEFT_STRIP:.2f}, y {bottom:.2f} to {top:.2f}; inside: "
                             f"{inside[:6] or 'none'}{' ...' if len(inside) > 6 else ''})")


def check_analog(board, netlist, report):
    """Footprint doc §8 VDDA/VREF+ row: the VREF+ trace has GND on both sides; blocks doc §4 B7: VSSA joins the plane at the
    VDDA capacitors."""
    import pcbnew
    microcontroller = design_sources.microcontroller_designator()
    tracks = net_tracks(board, "VREF+", pcbnew.F_Cu)
    ground = [(document_point_of(track.GetStart()), document_point_of(track.GetEnd()), millimeters(track.GetWidth()))
              for track in net_tracks(board, "GND", pcbnew.F_Cu)]
    pad_centres = [pad_center(pad) for footprint in board.GetFootprints() for pad in footprint.Pads()
                   if str(pad.GetNetname()) == "VREF+"]
    unguarded = 0
    samples = 0
    for track in tracks:
        start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
        length = math.dist(start, end)
        if length == 0:
            continue
        normal = (-(end[1] - start[1]) / length, (end[0] - start[0]) / length)
        for index in range(int(length / 0.5) + 1):
            point = (start[0] + (end[0] - start[0]) * index * 0.5 / length, start[1] + (end[1] - start[1]) * index * 0.5 / length)
            if min(math.dist(point, centre) for centre in pad_centres) < PAD_EXIT_ALLOWANCE or near_hole(board, point):
                continue
            samples += 1
            sides = [any(distance_to_segment((point[0] + sign * GUARD_PROBE * normal[0], point[1] + sign * GUARD_PROBE * normal[1]),
                                             gstart, gend) <= GUARD_PROBE / 2 + width / 2
                         for gstart, gend, width in ground) for sign in (-1, 1)]
            if not all(sides):
                unguarded += 1
    report.check(tracks and samples and not unguarded,
                 f"VREF+ on L1 with a GND track on both sides ({samples} points sampled every 0.5 mm away from pads and "
                 f"holes; unguarded: {unguarded})")
    vssa = pads_by(board)[(microcontroller, "34")]
    vdda_capacitors = [designator for designator, (name, _) in design_sources.at_pin_capacitors().items() if name == "VDDA"]
    ground_pads = [pad for designator in vdda_capacitors for pad in pads_by_designator(board, designator) if str(pad.GetNetname()) == "GND"]
    copper = Copper(board, "GND")
    reached = copper.distances([("pad", microcontroller, "34")])
    joined_ground_pads = [pad for pad in ground_pads if ("pad", str(pad.GetParentFootprint().GetReference()), str(pad.GetNumber())) in reached]
    own_via = walk_to_vias(board, vssa, pcbnew.F_Cu) - set().union(*[walk_to_vias(board, pad, pcbnew.F_Cu) for pad in ground_pads]) \
        if ground_pads else set()
    report.check(joined_ground_pads and not own_via, f"VSSA (pin 34) joins the GND pad of a VDDA capacitor {vdda_capacitors} on L1 and has no via "
                                          f"of its own (joined: {[str(pad.GetParentFootprint().GetReference()) for pad in joined_ground_pads]}; "
                                          f"own vias: {len(own_via)})")


def pads_by_designator(board, designator):
    return [pad for footprint in board.GetFootprints() if str(footprint.GetReference()) == designator
            for pad in footprint.Pads()]


def near_hole(board, point, margin=1.4):
    module = next(footprint for footprint in board.GetFootprints()
                  if str(footprint.GetReference()) == design_sources.MODULE_HOLES_REFERENCE)
    return any(math.dist(point, pad_center(pad)) < margin for pad in module.Pads())


def nearest_pads(copper, sources):
    """{(designator, number): copper distance} for the pads a net's copper reaches from the source pads."""
    reached = copper.distances([("pad", designator, str(number)) for designator, number in sources])
    return {(node[1], node[2]): value for node, value in reached.items() if node[0] == "pad"}


def check_regulator(board, netlist, report):
    """Power-path doc §3.7 constraint 2 and TPS62903-Q1 §9.6.1 (p. 43): input capacitor, IC and inductor join on L1, no via
    in the switch node; VIN and GND copper at the IC carry vias; FB and VOS start at the output capacitor."""
    import pcbnew
    rows = connections_by_designator()
    regulator = next(designator for designator, row in rows.items() if row["Function"].startswith("TPS62903-Q1"))
    inductor = next(designator for designator, row in rows.items() if row["Function"].startswith("Regulator inductor"))
    input_capacitor = next(designator for designator, row in rows.items()
                           if row["Function"].startswith("Regulator input capacitor"))
    output_capacitor = next(designator for designator, row in rows.items()
                            if row["Function"].startswith("Regulator output capacitor"))
    node = "REGULATOR_SWITCH_NODE"
    switch = Copper(board, node)
    joined = nearest_pads(switch, [(regulator, "2")])
    report.check(net_tracks(board, node) and not net_vias(board, node) and switch.layers() == [pcbnew.F_Cu]
                 and (inductor, "1") in joined,
                 f"regulator switch node on L1 only, no via, {regulator} SW joined to {inductor} "
                 f"({track_length(net_tracks(board, node)):.2f} mm)")
    pads = pads_by(board)
    supply_pins = {"ORED_SUPPLY": "6", "GND": "4"}
    problems = []
    for net, pin in supply_pins.items():
        copper = Copper(board, net)
        reached = nearest_pads(copper, [(regulator, pin)])
        capacitor_pads = [(input_capacitor, str(pad.GetNumber())) for pad in pads_by_designator(board, input_capacitor)
                          if str(pad.GetNetname()) == net]
        if not any(pad in reached for pad in capacitor_pads):
            problems.append(f"{net}: {regulator}.{pin} not joined to {input_capacitor}")
        if not walk_to_vias(board, pads[(regulator, pin)], pcbnew.F_Cu):
            problems.append(f"{net}: no via at {regulator}.{pin}")
    output = Copper(board, "3V3")
    starts = {}
    for designator, row in rows.items():
        if designator == regulator:
            starts["VOS"] = (regulator, "3")
        elif row["Function"].startswith("Feedback divider top"):
            starts["FB top"] = (designator, next(str(pad.GetNumber()) for pad in pads_by_designator(board, designator)
                                                 if str(pad.GetNetname()) == "3V3"))
    for name, start in starts.items():
        reached = sorted((value, pad) for pad, value in nearest_pads(output, [start]).items()
                         if pad != start and pad[0] != start[0])
        if not reached or reached[0][1][0] != output_capacitor:
            problems.append(f"{name} {start}: first 3V3 pad reached {reached[0][1] if reached else 'none'}, not {output_capacitor}")
    report.check(not problems, f"{input_capacitor} joins {regulator} VIN and GND on L1, each with a via; VOS and the FB "
                               f"divider start at {output_capacitor} (problems: {problems or 'none'})")


def microcontroller_box(board):
    """(left, right, bottom, top) of the MCU's and its at-pin capacitors' courtyards (check_placed's MCU box)."""
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    members = [design_sources.microcontroller_designator()] + sorted(design_sources.at_pin_capacitors())
    return union_box(courtyard_box(footprints[designator]) for designator in members)


def inside_box(point, box):
    return box[0] <= point[0] <= box[1] and box[2] <= point[1] <= box[3]


def narrow_pad_under(board, track, point, width, step=0.005):
    """True when point (a track end) lies on a pad of the track's net whose copper across the track is narrower than
    width: the pad-escape case of fabrication-rules.csv 'pad escape length'."""
    start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
    length = math.dist(start, end)
    if length == 0:
        return False
    across = ((start[1] - end[1]) / length, (end[0] - start[0]) / length)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if str(pad.GetNetname()) != str(track.GetNetname()) or not pad.IsOnLayer(track.GetLayer()) \
                    or not pad.HitTest(kicad_vector(*point), 0):
                continue
            chord = 0.0
            for sign in (1, -1):
                reach = step
                while reach < 3.0 and pad.HitTest(kicad_vector(point[0] + sign * reach * across[0],
                                                               point[1] + sign * reach * across[1]), 0):
                    reach += step
                chord += reach - step
            if chord < width - TOLERANCE_MILLIMETERS:
                return True
    return False


# the supply stacks' capacitors whose ground pad reaches its own GND via on L1 in the critical stage (USB-C doc §5.4)
SUPPLY_STACK_CAPACITORS = ("VBUS capacitor at the USB-C connector", "Output capacitor at TPS25940A-Q1 OUT")


def check_supply_capacitor_grounds(board, netlist, report):
    """USB-C doc §5.4 "Stack": each capacitor of SUPPLY_STACK_CAPACITORS reaches a GND via from its ground pad over L1
    tracks by the end of the critical stage. Left to the remaining route, the output capacitor's ground pad had no via
    spot once vias kept off the pads' openings (check_tented_vias), and it stayed apart from the plane [Task 10
    ruling]."""
    import pcbnew
    rows = connections_by_designator()
    without = []
    for prefix in SUPPLY_STACK_CAPACITORS:
        designator = next(designator for designator, row in rows.items() if row["Function"].startswith(prefix))
        ground = next(pad for pad in pads_by_designator(board, designator) if str(pad.GetNetname()) == "GND")
        if not walk_to_vias(board, ground, pcbnew.F_Cu):
            without.append(designator)
    report.check(not without, f"each supply-stack capacitor's ground pad reaches its own GND via on L1 "
                              f"({len(SUPPLY_STACK_CAPACITORS)}; without: {without or 'none'})")


def check_supply_path(board, netlist, report):
    """Power-path doc §2.2 "Series stacks" and USB-C doc §5.4 "Stack": pads in the doc's order from each source; Supply
    tracks at least their class width; the ORed-node copper area printed beside constraint 6."""
    import pcbnew
    rows = connections_by_designator()

    def find(prefix):
        return next(designator for designator, row in rows.items() if row["Function"].startswith(prefix))

    module = design_sources.MODULE_HOLES_REFERENCE
    vin_holes = [(module, f"half-pitch-VIN-{index}") for index in (1, 2, 3)]
    vbus_contacts = [(find("USB-C receptacle"), pin) for pin in ("A4", "A9", "B4", "B9")]
    tvs_vin, tvs_connector, connector_capacitor = find("Bidirectional TVS across the VIN"), find("TVS at the USB-C connector"), \
        find("VBUS capacitor at the USB-C connector")
    switch, tvs_out, switch_output_capacitor = find("TPS25940A-Q1 over-voltage"), find("TVS at TPS25940A-Q1 OUT"), \
        find("Output capacitor at TPS25940A-Q1 OUT")
    vin_fet, usb_fet = find("VIN ideal-diode MOSFET"), find("USB ideal-diode MOSFET")
    order = []

    def ordered(net, sources, first, then):
        reached = nearest_pads(Copper(board, net), sources)
        first_distance = [value for (designator, _), value in reached.items() if designator in first]
        then_distance = [value for (designator, _), value in reached.items() if designator in then]
        passed = bool(first_distance) and bool(then_distance) and max(first_distance) < min(then_distance)
        order.append(f"{net}: {first} before {then} {'yes' if passed else 'NO'}")
        return passed

    results = [ordered("VIN", vin_holes, [tvs_vin], [vin_fet]),
               ordered("VBUS_CONNECTOR", vbus_contacts, [tvs_connector, connector_capacitor], [switch]),
               ordered("VBUS_PROTECTED", [(switch, "3")], [tvs_out, switch_output_capacitor], [usb_fet])]
    rules = design_sources.read_fabrication_rules()
    supply_width = float(rules[(design_sources.DESIGN_VALUE, "Supply track width")])
    escape = float(rules[(design_sources.DESIGN_VALUE, "pad escape length")])
    supply_nets = rules[(design_sources.DESIGN_VALUE, "Supply nets")].split()
    box = microcontroller_box(board)
    narrow, at_pin, widths = [], 0, {}
    for net in supply_nets:
        for track in net_tracks(board, net):
            width = millimeters(track.GetWidth())
            start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
            length = math.dist(start, end)
            if width >= supply_width - TOLERANCE_MILLIMETERS:
                widths[net] = min(widths.get(net, math.inf), width)
            elif net == "3V3" and all(inside_box(point, box) for point in (start, end)):
                at_pin += 1  # one VDD pin's branch from its L3 pour via, not the regulator's output path
            elif not (length <= escape + TOLERANCE_MILLIMETERS
                      and any(narrow_pad_under(board, track, point, supply_width) for point in (start, end))):
                narrow.append(f"{net} {width} mm x {length:.2f} at ({start[0]:.2f}, {start[1]:.2f})")
    report.check(all(results) and not narrow, f"supply stacks in the docs' order ({'; '.join(order)}); every Supply track "
                                              f"at least {supply_width} mm but pad escapes (at most {escape} mm, ending on "
                                              f"a pad narrower than {supply_width} mm across the track) and {at_pin} 3V3 "
                                              f"at-pin segments inside the MCU box (narrow: {narrow[:4] or 'none'})")
    report.info("narrowest Supply track outside the pad escapes, per net (fabrication-notes.md 'Fault currents'): "
                + ", ".join(f"{net} {value:.2f} mm" for net, value in sorted(widths.items())))
    area = 0.0
    for zone in board.Zones():
        if not zone.GetIsRuleArea() and str(zone.GetNetname()) == "ORED_SUPPLY":
            area += zone.GetFilledPolysList(zone.GetLayer()).Area() / 1e12
    area += sum(millimeters(track.GetWidth()) * math.dist(document_point_of(track.GetStart()), document_point_of(track.GetEnd()))
                for track in net_tracks(board, "ORED_SUPPLY") if track.GetLayer() in (pcbnew.F_Cu, pcbnew.In2_Cu))
    report.info(f"ORed node copper on L1 and L3: {area:.0f} mm^2 with {len(net_vias(board, 'ORED_SUPPLY'))} vias, against "
                f"power-path doc §3.7 constraint 6's {CONSTRAINT_6_AREA:.0f} mm^2")


def check_rail_ground(board, netlist, report):
    """Review Focus 1 (footprint doc §6 D2; power-path doc §2.5): rail GND copper touches only rail-GND pads; the VIN TVS
    across VIN and rail GND, before the ideal diode; the two ground-leg MOSFETs share no pour; the half-pitch end's leg
    joined (the far end's holes join in route_inline_rails, check_inline_rails; the controller's pins are joined by
    Task 10 and asserted at the finished stage)."""
    import pcbnew
    net = "RAIL_GND"
    rail_pads = [pad for footprint in board.GetFootprints() for pad in footprint.Pads() if str(pad.GetNetname()) == net]
    copper_items = [item for item in board.GetTracks() if str(item.GetNetname()) == net] + \
        [zone for zone in board.Zones() if not zone.GetIsRuleArea() and str(zone.GetNetname()) == net]
    layers = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
    strangers = []
    for pad in rail_pads:  # nothing of another net on a rail-GND pad
        for item in board.GetTracks():
            if str(item.GetNetname()) != net and any(
                    item.IsOnLayer(layer) and pad.IsOnLayer(layer)
                    and item.GetEffectiveShape(layer).Collide(pad.GetEffectiveShape(layer)) for layer in layers):
                strangers.append(f"{item.GetNetname()} on {pad.GetParentFootprint().GetReference()}.{pad.GetNumber()}")
    for item in copper_items:  # rail-GND copper on no other net's pad
        for footprint in board.GetFootprints():
            for pad in footprint.Pads():
                if str(pad.GetNetname()) != net and any(
                        item.IsOnLayer(layer) and pad.IsOnLayer(layer)
                        and (item.GetFilledPolysList(layer).Collide(pad.GetEffectiveShape(layer)) if item.GetClass() == "ZONE"
                             else item.GetEffectiveShape(layer).Collide(pad.GetEffectiveShape(layer)))
                        for layer in layers):
                    strangers.append(f"{net} on {footprint.GetReference()}.{pad.GetNumber()} ({pad.GetNetname()})")
    # rail-GND copper in no other net's plane or pour: a via dropped on a rail-GND pad toward L2 becomes RAIL_GND when the
    # board is saved (KiCad re-nets a via on a pad), so the fault shows as the GND plane's fill overlapping it [Task 9 ruling]
    rail_copper = [(item, item.GetEffectiveShape) for item in copper_items if item.GetClass() != "ZONE"] + \
        [(pad, pad.GetEffectiveShape) for pad in rail_pads]
    for zone in board.Zones():
        if zone.GetIsRuleArea() or str(zone.GetNetname()) == net:
            continue
        for item, shape in rail_copper:
            for layer in layers:
                if item.IsOnLayer(layer) and zone.IsOnLayer(layer) and zone.GetFilledPolysList(layer).Collide(shape(layer)):
                    where = (f"{item.GetParentFootprint().GetReference()}.{item.GetNumber()}" if item.GetClass() == "PAD"
                             else item.GetClass())
                    strangers.append(f"{net} {where} in {zone.GetNetname()}'s fill on {board.GetLayerName(layer)}")
    rows = connections_by_designator()
    ground_leg = [designator for designator, row in rows.items() if row["Function"].startswith("Rail-ground MOSFET")]
    shared = [str(zone.GetZoneName()) or str(zone.GetNetname()) for zone in board.Zones() if not zone.GetIsRuleArea()
              and all(any(zone.GetFilledPolysList(zone.GetLayer()).Collide(pad.GetEffectiveShape(zone.GetLayer()))
                          for pad in pads_by_designator(board, designator) if pad.IsOnLayer(zone.GetLayer()))
                      for designator in ground_leg)]
    # the leg this group routes: the half-pitch holes, the VIN TVS, the ground-leg MOSFETs' drains and the VIN ideal diode's
    # source. The VIN controller's supply and gate-resistor pins are plain joins for Task 10, asserted at the finished
    # stage (Task 9 rulings); the in-line holes at the far end join in route_inline_rails (check_inline_rails, a Task 10
    # ruling)
    module = design_sources.MODULE_HOLES_REFERENCE
    tvs = next(designator for designator, row in rows.items() if row["Function"].startswith("Bidirectional TVS across the VIN"))
    vin_fet = next(designator for designator, row in rows.items() if row["Function"].startswith("VIN ideal-diode MOSFET"))
    apart = {}
    for leg_net, parts in (("RAIL_GND", [tvs] + ground_leg), ("VIN", [tvs, vin_fet])):
        leg = [(str(footprint.GetReference()), str(pad.GetNumber())) for footprint in board.GetFootprints()
               for pad in footprint.Pads() if str(pad.GetNetname()) == leg_net
               and (str(footprint.GetReference()) in parts
                    or str(footprint.GetReference()) == module and str(pad.GetNumber()).startswith("half-pitch-"))]
        reached = nearest_pads(Copper(board, leg_net), leg[:1])
        apart[leg_net] = [f"{designator}.{number}" for designator, number in leg if (designator, number) not in reached]
    report.check(not strangers and rail_pads and not any(apart.values()) and not shared,
                 f"rail GND copper touches only rail-GND pads, and no other net touches them (strangers: "
                 f"{strangers[:4] or 'none'}); the ground leg joined: the half-pitch RAIL_GND holes, {tvs} and the drains of "
                 f"{ground_leg}; the half-pitch VIN holes, {tvs} and {vin_fet} (apart: {apart}); ground-leg MOSFETs share "
                 f"no pour ({shared or 'none'})")


USB_CONTACT_JOIN_LIMIT = 17.0  # mm of copper between a net's two contacts: footprint doc §8 "USB (R outer 14-15)" takes the
# hole stub, about 17 mm, as short for full-speed edges; the unused contact's branch is no longer than that [Task 9 ruling]


def without_node(copper, node):
    """copper with one node and its edges taken out of the graph (copper itself is changed)."""
    for neighbour in copper.edges.pop(node, {}):
        copper.edges[neighbour].pop(node, None)
    return copper


def check_usb_pair(board, netlist, report):
    """Footprint doc §8 "Routes under the package body": hole stubs on L1, the run to J1 on L4 under the body and back to
    L1 at the connector; lengths within 2 mm [plan decision]. USB-C doc §4 (f): from either contact the path to the MCU
    runs through the ESD array's pad (the contacts join on the connector side of it). Vias: two a net, and two more on
    the one net whose contacts cannot join on L1 (the rows put the other net's link between them) [Task 9 ruling]."""
    import pcbnew
    rows = connections_by_designator()
    connector = usb_receptacle_designator()
    esd = next(designator for designator, row in rows.items() if "ESD array" in row["Function"])
    microcontroller = design_sources.microcontroller_designator()
    module = design_sources.MODULE_HOLES_REFERENCE
    lengths, joins, jumpers, problems = {}, {}, [], []
    for net in ("PA11", "PA12"):
        copper = Copper(board, net)
        pads = {(designator, str(pad.GetNumber())): pad for designator, pad in copper.pads}
        contacts = sorted(number for designator, number in pads if designator == connector)
        mcu_pin = next(number for designator, number in pads if designator == microcontroller)
        hole = next(number for designator, number in pads if designator == module)
        esd_pads = [number for designator, number in pads if designator == esd]
        from_contact = nearest_pads(copper, [(connector, contacts[0])])
        if (microcontroller, mcu_pin) not in from_contact:
            problems.append(f"{net}: {connector} not joined to {microcontroller}.{mcu_pin}")
            continue
        lengths[net] = from_contact[(microcontroller, mcu_pin)]
        joins[net] = min(from_contact.get((connector, number), math.inf) for number in contacts[1:])
        if joins[net] > USB_CONTACT_JOIN_LIMIT:
            problems.append(f"{net}: contacts {contacts} {joins[net]:.1f} mm apart in copper")
        blocked = Copper(board, net)
        for number in esd_pads:
            without_node(blocked, ("pad", esd, number))
        bypass = [number for number in contacts
                  if (microcontroller, mcu_pin) in nearest_pads(blocked, [(connector, number)])]
        if len(contacts) != 2 or not esd_pads or bypass:
            problems.append(f"{net}: contacts {bypass or contacts} reach {microcontroller}.{mcu_pin} without {esd}'s pad")
        top_only = Copper(board, net)
        top_only.tracks = [track for track in top_only.tracks if track.GetLayer() == pcbnew.F_Cu]
        top_only.vias = []
        top_only.edges = {}
        top_only._build()
        jumper = (connector, contacts[-1]) not in nearest_pads(top_only, [(connector, contacts[0])])
        if jumper:
            jumpers.append(net)
        vias = net_vias(board, net)
        if len(vias) != 2 + (2 if jumper else 0):
            problems.append(f"{net}: {len(vias)} vias (want {2 + (2 if jumper else 0)})")
        layers = copper.layers()
        if layers != sorted([pcbnew.F_Cu, pcbnew.B_Cu]):
            problems.append(f"{net}: layers {layers}")
        if (module, hole) not in nearest_pads(top_only, [(microcontroller, mcu_pin)]):
            problems.append(f"{net}: stub to {module}.{hole} not on L1 alone")
    if len(jumpers) > 1:
        problems.append(f"both nets jump between their contacts: {jumpers}")
    difference = abs(lengths.get("PA11", 0) - lengths.get("PA12", 99))
    report.check(not problems and difference <= 2.0,
                 f"USB pair: stubs on L1, run on L4 and back to L1 at {connector}; from either contact through {esd}'s pad "
                 f"to the MCU pin; contacts joined within {USB_CONTACT_JOIN_LIMIT:g} mm of copper "
                 f"({({net: round(value, 1) for net, value in joins.items()})}); two vias a net and a two-via jumper on "
                 f"{jumpers or 'neither'}; lengths {({net: round(value, 2) for net, value in lengths.items()})} differ by "
                 f"{difference:.2f} mm (at most 2.0) (problems: {problems or 'none'})")


def mcu_frame(board):
    """(centre, pad-ring half size) of the MCU in document millimetres."""
    microcontroller = next(footprint for footprint in board.GetFootprints()
                           if str(footprint.GetReference()) == design_sources.microcontroller_designator())
    centre = footprint_center(microcontroller)
    return centre, microcontroller


UNDER_BODY_ROUTES = (  # net, MCU pin, hole, the R inner gap it passes, the layer it passes on [Task 9 ruling]
    ("NRST", "27", "R-outer-20", (19, 20), "B_Cu"),
    ("PB3", "130", "R-outer-21", (20, 21), "F_Cu"),
)


def check_under_body(board, netlist, report):
    """Footprint doc §8 "Routes under the package body": NRST and SWO (PB3) on L4 inside the pad ring, out under the right
    edge between pins 96 and 99 (NRST below SWO), to R outer 20 and 21. NRST passes the R inner row on L4 between positions
    19 and 20. Two traces at the board's 0.2/0.16 mm do not fit that 0.84 mm gap, nor the strip between the rows, and the
    gap above R inner 20 cannot be reached on L4 (PD2's trace lands on R inner 20 from inboard), so SWO rises through one
    via outboard of the pad row and passes the R inner row on L1 between positions 20 and 21, a gap the L1 fan-out leaves
    free [Task 9 ruling]."""
    import pcbnew
    module = design_sources.MODULE_HOLES_REFERENCE
    centre, microcontroller = mcu_frame(board)
    mcu = str(microcontroller.GetReference())
    pads = pads_by(board)
    edge_low, edge_high = pad_center(pads[(mcu, "96")])[1], pad_center(pads[(mcu, "99")])[1]
    row_pad = pads[(mcu, "73")]
    ring = document_point_of(pcbnew.VECTOR2I(row_pad.GetBoundingBox().GetLeft(), 0))[0]  # the right pad row's inner end
    inner_x = pad_center(pads[(module, "R-inner-19")])[0]
    half = pad_center(row_pad)[0] - centre[0] - 1.0  # inside the pad ring, a millimetre in from the pad row
    problems, exits = [], {}
    for net, pin, hole, (gap_from, gap_to), layer_name in UNDER_BODY_ROUTES:
        layer = getattr(pcbnew, layer_name)
        bottom = net_tracks(board, net, pcbnew.B_Cu)
        if not bottom:
            problems.append(f"{net}: no L4 track")
            continue
        ends = [document_point_of(track.GetStart()) for track in bottom] + [document_point_of(track.GetEnd()) for track in bottom]
        if not any(abs(point[0] - centre[0]) < half and abs(point[1] - centre[1]) < half for point in ends):
            problems.append(f"{net}: no L4 copper inside the pad ring")
        out_right = [track for track in bottom if crosses_x(track, ring)]
        if not out_right or not all(edge_low <= crossing_y(track, ring) <= edge_high for track in out_right):
            problems.append(f"{net}: does not leave under the right edge between pins 96 and 99")
        else:
            exits[net] = crossing_y(out_right[0], ring)
        gap_low, gap_high = pad_center(pads[(module, f"R-inner-{gap_from}")])[1], pad_center(pads[(module, f"R-inner-{gap_to}")])[1]
        through = [track for track in net_tracks(board, net) if crosses_x(track, inner_x)]
        if not through or not all(track.GetLayer() == layer and gap_low < crossing_y(track, inner_x) < gap_high
                                  for track in through):
            problems.append(f"{net}: does not pass the R inner row between positions {gap_from} and {gap_to} on "
                            f"{'L4' if layer == pcbnew.B_Cu else 'L1'}")
        outboard = [via for via in net_vias(board, net) if document_point_of(via.GetPosition())[0] > ring]
        if layer == pcbnew.F_Cu and len(outboard) != 1:
            problems.append(f"{net}: {len(outboard)} vias outboard of the pad row (want 1, up to L1)")
        if (module, hole) not in nearest_pads(Copper(board, net), [(mcu, pin)]):
            problems.append(f"{net}: not joined to {module}.{hole}")
    if len(exits) == 2 and not exits["NRST"] < exits["PB3"]:
        problems.append("NRST does not leave below SWO")
    report.check(not problems, f"NRST and SWO under the body on L4, out between pins 96 and 99 (NRST below), NRST through R "
                               f"inner gap 19/20 on L4 to R outer 20, SWO up a via and through R inner gap 20/21 on L1 to R "
                               f"outer 21 (problems: {problems or 'none'})")


def crosses_x(track, x):
    start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
    return min(start[0], end[0]) < x < max(start[0], end[0])


def crossing_y(track, x):
    start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
    return start[1] + (end[1] - start[1]) * (x - start[0]) / (end[0] - start[0])


def three_v3_pour(board):
    import pcbnew
    return next((zone for zone in board.Zones() if not zone.GetIsRuleArea() and zone.GetLayer() == pcbnew.In2_Cu
                 and str(zone.GetZoneName()) == THREE_V3_POUR), None)


THREE_V3_POUR = "3V3 pour"
THREE_V3_BUS = "3V3 hole bus"
THREE_V3_HOLE = "R-outer-17"
THREE_V3_GAPS = (("R-inner-16", "R-inner-17"), ("R-inner-17", "R-inner-18"))
HOLE_FAULT_CURRENT = 5.5  # A: footprint doc §8 "3V3 hole": the regulator's 4-5.5 A current limit, "sized for 5.5 A continuous"
COPPER_RESISTIVITY = 1.72e-8  # ohm metre at 20 °C (annealed copper), the footprint doc's passage estimate
COPPER_TEMPERATURE_COEFFICIENT = 0.00393  # per kelvin
HOT_COPPER = 125.0  # °C, the footprint doc's hot figure for the passage
MICROMETERS_PER_OUNCE = 35.0


def line_stretches(polygon, point, horizontal, reach=60.0):
    """[(start, end)]: the stretches of polygon's copper on the horizontal or vertical line through point (document mm),
    as coordinates along that line."""
    import pcbnew
    half = 0.001
    x, y = point
    corners = ([(x - reach, y + half), (x + reach, y + half), (x + reach, y - half), (x - reach, y - half)] if horizontal
               else [(x - half, y + reach), (x + half, y + reach), (x + half, y - reach), (x - half, y - reach)])
    strip = pcbnew.SHAPE_POLY_SET()
    strip.NewOutline()
    for corner in corners:
        strip.Append(kicad_vector(*corner))
    strip.BooleanIntersection(polygon)
    stretches = []
    for index in range(strip.OutlineCount()):
        left, right, bottom, top = document_box(strip.Outline(index).BBox())
        stretches.append((left, right) if horizontal else (bottom, top))
    return stretches


def fill_chord(fill, point, horizontal):
    """Length in mm of the one stretch of fill's copper through point along the line: a void ends it."""
    along = point[0] if horizontal else point[1]
    return next((end - start for start, end in line_stretches(fill, point, horizontal)
                 if start - 0.002 <= along <= end + 0.002), 0.0)


def outlines_only(polygon):
    """polygon with its holes filled in (polygon unfractured: a fractured fill's voids are part of its outline)."""
    import pcbnew
    solid = pcbnew.SHAPE_POLY_SET()
    for index in range(polygon.OutlineCount()):
        solid.AddOutline(polygon.COutline(index))
    return solid


def cut_copper(fill, solid, point, horizontal):
    """Copper on the cut through point: the outline's stretch through the point, less the voids (other nets' vias and
    pads) on it."""
    along = point[0] if horizontal else point[1]
    span = next(((start, end) for start, end in line_stretches(solid, point, horizontal)
                 if start - 0.002 <= along <= end + 0.002), None)
    if span is None:
        return 0.0
    return sum(min(end, span[1]) - max(start, span[0]) for start, end in line_stretches(fill, point, horizontal)
               if end > span[0] and start < span[1])


def bus_cross_sections(fill, design_width, spacing=0.5):
    """[(width, point)]: the bus's copper cross-sections. Cuts pass through the points of its core (the outline, holes
    filled in, shrunk by half the design width: the bus without its two ends) on a spacing-mm grid and through every
    corner of the core, so a narrowing shorter than the grid is still cut. At each point the smaller of the horizontal
    and vertical cuts is the cross-section: the bus runs along the axes."""
    import pcbnew
    solid = outlines_only(fill)
    core = pcbnew.SHAPE_POLY_SET(solid)
    core.Deflate(from_millimeters(design_width / 2 - 0.01), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, from_millimeters(0.05))
    points = [document_point_of(core.COutline(index).CPoint(corner)) for index in range(core.OutlineCount())
              for corner in range(core.COutline(index).PointCount())]
    if core.OutlineCount():
        left, right, bottom, top = document_box(core.BBox())
        points += [(left + column * spacing, bottom + row * spacing) for column in range(int((right - left) / spacing) + 1)
                   for row in range(int((top - bottom) / spacing) + 1)
                   if core.Contains(kicad_vector(left + column * spacing, bottom + row * spacing))]
    return [(min(cut_copper(fill, solid, point, True), cut_copper(fill, solid, point, False)), point) for point in points]


def copper_resistivity(temperature):
    """Ohm metre of copper at a temperature in °C."""
    return COPPER_RESISTIVITY * (1 + COPPER_TEMPERATURE_COEFFICIENT * (temperature - 20.0))


def resistance_milliohms(length_millimeters, width_millimeters, ounces, temperature):
    """Copper strip resistance, mOhm."""
    thickness = ounces * MICROMETERS_PER_OUNCE * 1e-6
    return copper_resistivity(temperature) * length_millimeters * 1e-3 / (width_millimeters * 1e-3 * thickness) * 1e3


def via_milliohms(rules, temperature):
    """The barrel of a default via from one outer layer to the other, mOhm: as long as the board is thick, a ring of
    the fab's wall plating round the finished hole (fabrication-rules.csv)."""
    wall = float(rules[(design_sources.DESIGN_VALUE, "via wall plating")]) * 1e-3
    hole = float(rules[(design_sources.DESIGN_VALUE, "default via drill")]) * 1e-3
    length = float(rules[(design_sources.DESIGN_VALUE, "board thickness")]) * 1e-3
    return copper_resistivity(temperature) * length / (math.pi * wall * (hole + wall)) * 1e3


def network_resistance(edges, first, second):
    """The resistance between two nodes of a network of resistors, in the unit of edges, [(node, node, resistance)];
    a node is any hashable. 1 A is driven in at first and out at second and the node voltages solved for (nodal
    analysis), so paths side by side share the current as copper does. An edge of no resistance makes its two nodes
    one. None where no path joins the two."""
    parent = {}

    def root(node):
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for one, other, resistance in edges:
        if resistance <= 0:
            parent[root(one)] = root(other)
    siemens = {}  # node -> {node: the conductance between them}
    for one, other, resistance in edges:
        one, other = root(one), root(other)
        siemens.setdefault(one, {})
        siemens.setdefault(other, {})
        if one != other:
            siemens[one][other] = siemens[other][one] = siemens[one].get(other, 0.0) + 1.0 / resistance
    first, second = root(first), root(second)
    if first not in siemens or second not in siemens:
        return None
    if first == second:
        return 0.0
    nodes = [first]  # what first reaches, in the order found; second is the reference at 0 V and gets no row
    for node in nodes:
        nodes += [other for other in siemens[node] if other not in nodes and other != second]
    if not any(second in siemens[node] for node in nodes):
        return None
    index = {node: row for row, node in enumerate(nodes)}
    size = len(nodes)
    rows = [[0.0] * (size + 1) for _ in nodes]  # the node equations: the currents leaving a node add up to what is driven in
    for node in nodes:
        for other, value in siemens[node].items():
            rows[index[node]][index[node]] += value
            if other != second:
                rows[index[node]][index[other]] -= value
    rows[0][size] = 1.0
    for column in range(size):  # Gauss elimination with partial pivoting
        pivot = max(range(column, size), key=lambda row: abs(rows[row][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for row in range(column + 1, size):
            factor = rows[row][column] / rows[column][column]
            if factor:
                rows[row] = [value - factor * above for value, above in zip(rows[row], rows[column])]
    volts = [0.0] * size
    for row in range(size - 1, -1, -1):
        volts[row] = (rows[row][size] - sum(rows[row][column] * volts[column] for column in range(row + 1, size))) \
            / rows[row][row]
    return volts[0]  # the columns keep their order: column 0 is first's voltage above second


LINK_POINT = 0.002  # mm: a point this near a link track's centre-line, or another point of the link, is on it


def link_network(tracks, vias, holes, strip, barrel, layers=()):
    """One net's link copper as a network of resistors, [(node, node, resistance)], for network_resistance. A node is
    (layer, x, y) in millimetres rounded to a micrometre; a hole's nodes are at its own point on the two layers that
    `layers` names, the outer ones. tracks is [(layer, start, end, width)]; vias and holes are [point].

    A track is cut at every hole, via and end of another track that lies on its centre-line, and each piece has
    strip(length, width, layer) of resistance. A via joins its two outer-layer nodes by `barrel`; a hole, plated and
    with a pin soldered in, joins them by nothing. Copper that only overlaps is not joined: a link is laid end to end,
    and a leg that is not comes out as no path."""
    points = {}  # layer -> the points of the network on it

    def node(layer, point):
        known = points.setdefault(layer, [])
        for other in known:
            if math.dist(other, point) <= LINK_POINT:
                return (layer, *other)
        known.append((round(point[0], 3), round(point[1], 3)))
        return (layer, *known[-1])

    edges = []
    for point, resistance in [(hole, 0.0) for hole in holes] + [(via, barrel) for via in vias]:  # the holes first:
        edges.append((node(layers[0], point), node(layers[-1], point), resistance))  # their nodes keep their own points
    for layer, start, end, _ in tracks:
        node(layer, start), node(layer, end)
    for layer, start, end, width in tracks:
        length = math.dist(start, end)
        on = sorted((math.dist(start, point), point) for point in points[layer]
                    if distance_to_segment(point, start, end) <= LINK_POINT)
        for (near, first), (far, second) in zip(on, on[1:]):
            edges.append(((layer, *first), (layer, *second), strip(min(far, length) - near, width, layer)))
    return edges


def check_supply_pins_joined(board, netlist, report):
    """Blocks doc §4 B1: every 3V3 pin of the microcontroller joins the others in copper (pin to capacitor or branch,
    via, L3 pour) by the end of the critical stage, so no supply pin is left to the remaining route [Task 10 ruling]."""
    microcontroller = design_sources.microcontroller_designator()
    pins = sorted((str(pad.GetNumber()) for pad in board.FindFootprintByReference(microcontroller).Pads()
                   if str(pad.GetNetname()) == "3V3"), key=int)
    reached = nearest_pads(Copper(board, "3V3"), [(microcontroller, pins[0])])
    apart = [number for number in pins if (microcontroller, number) not in reached]
    report.check(pins and not apart, f"every 3V3 pin of {microcontroller} ({len(pins)}) joins the others in copper "
                                     f"(apart: {apart or 'none'})")


def pads_apart(board, net, anchor):
    """Every pad of net as (designator, number), and those of them, as "designator.number", that copper does not join
    to anchor, a (designator, number) pad of the net."""
    pads = sorted((str(footprint.GetReference()), str(pad.GetNumber())) for footprint in board.GetFootprints()
                  for pad in footprint.Pads() if str(pad.GetNetname()) == net)
    reached = nearest_pads(Copper(board, net), [anchor])
    return pads, [f"{designator}.{number}" for designator, number in pads if (designator, number) not in reached]


def charge_pump_check(supply):
    """Power-path doc §3.6: the ideal-diode controller of supply's input ("VIN" or "USB") has its VCAP pin joined to
    both charge-pump capacitors in copper by the end of the critical stage. Left to the remaining route, the VIN supply
    run's branches walled the VIN controller's pin in, and Freerouting reached the USB controller's pin only by a via in
    its pad [Task 10 rulings]."""
    def check_charge_pump(board, netlist, report):
        rows = connections_by_designator()
        controller = next(designator for designator, row in rows.items()
                          if row["Function"].startswith(f"LM74700-Q1 ideal-diode controller for the {supply} input"))
        vcap = next(pad for pad in board.FindFootprintByReference(controller).Pads() if str(pad.GetNumber()) == "1")
        net = str(vcap.GetNetname())
        pads, apart = pads_apart(board, net, (controller, "1"))
        report.check(len(pads) > 1 and not apart, f"{net}: {controller} pin 1 joins {len(pads) - 1} capacitor pads in "
                                                  f"copper (apart: {apart or 'none'})")

    check_charge_pump.__name__ = f"check_{supply.lower()}_charge_pump"
    return check_charge_pump


USB_SWITCH_SETTING_PINS = ("15", "17", "18")  # the USB switch's OVP, ILIM and dVdT pins
ILIM_COPPER_LIMIT = 7.0  # mm of track from ILIM pin 17 to its resistor [Task 10 ruling]


def check_usb_switch_settings(board, netlist, report):
    """TPS25940A-Q1 datasheet §12.1 (p. 40): R(ILIM), C(dVdT) and the OVP resistors close to their pins, and the ILIM
    trace as short as possible. By the end of the critical stage the switch's OVP, ILIM and dVdT pins each join every
    pad of their nets in copper, and the ILIM net has at most ILIM_COPPER_LIMIT mm of track. Left to the remaining route,
    Freerouting left ILIM and dVdT open, or took ILIM 12 mm round the switch and OVP 15 mm round the TVS [Task 10
    ruling]."""
    rows = connections_by_designator()
    switch = next(designator for designator, row in rows.items()
                  if row["Function"].startswith("TPS25940A-Q1 over-voltage switch"))
    nets = {str(pad.GetNumber()): str(pad.GetNetname()) for pad in board.FindFootprintByReference(switch).Pads()}
    problems = []
    for number in USB_SWITCH_SETTING_PINS:
        pads, apart = pads_apart(board, nets[number], (switch, number))
        if len(pads) < 2 or apart:
            problems.append(f"{nets[number]} apart: {apart}")
    limit_copper = track_length(net_tracks(board, nets["17"]))
    report.check(not problems and limit_copper <= ILIM_COPPER_LIMIT,
                 f"{switch} pins {', '.join(USB_SWITCH_SETTING_PINS)} join their parts in copper (problems: "
                 f"{problems or 'none'}); {nets['17']} has {limit_copper:.2f} mm of track (at most "
                 f"{ILIM_COPPER_LIMIT:g})")


INLINE_RAIL_GROUP = "stage:critical:route_inline_rails"
# the MCU pins each rail passes between where it crosses a pad row: the bottom row's seam, where the left fan turns west
# and the right fan east, and the top row just west of the USB pair's split, where only pins 124-126 of the left-going
# pins lie east of VIN [Task 10 ruling]
INLINE_RAIL_CROSSINGS = {"bottom": ("60", "63"), "top": ("127", "123")}
# mOhm per leg at 20 °C, vias counted: the most the link between the two rail ends may add, as footprint doc §2
# publishes it [owner, 2026-12-10: accepted at checkpoint 4. The owner asked for the wider run ("widen"); the as-built
# legs are about 40 mOhm, the figure the final review named for a 1 mm run, and the limit leaves them a little room]
INLINE_RAIL_LINK_LIMIT = 45
INLINE_HOLE_PREFIX = "in-line-"  # the module's rail holes at the in-line end; its other rail holes are the half-pitch end


def link_resistances(items, holes, rules):
    """{net: (mOhm at 20 °C, mOhm at HOT_COPPER)} of a link's tracks and vias (pcbnew items) between the two ends of
    each net of holes, {net: {"in-line": [point], "half-pitch": [point]}} in document mm: from the in-line hole that
    lies farthest by resistance to the half-pitch holes, taken as one node (other copper joins them). None for a net
    whose link copper does not join each of its in-line holes to them. Tracks count at the design copper weight of
    their layer, a via as via_milliohms, and paths side by side share the current (link_network, network_resistance)."""
    import pcbnew
    outer = (pcbnew.F_Cu, pcbnew.B_Cu)
    weights = {True: float(rules[(design_sources.DESIGN_VALUE, "outer copper weight")]),
               False: float(rules[(design_sources.DESIGN_VALUE, "inner copper weight")])}
    found = {}
    for net, ends in holes.items():
        mine = [item for item in items if str(item.GetNetname()) == net]
        tracks = [(item.GetLayer(), document_point_of(item.GetStart()), document_point_of(item.GetEnd()),
                   millimeters(item.GetWidth())) for item in mine if item.GetClass() == "PCB_TRACK"]
        vias = [document_point_of(item.GetPosition()) for item in mine if item.GetClass() == "PCB_VIA"]
        legs = []
        for temperature in (20.0, HOT_COPPER):
            edges = link_network(
                tracks, vias, ends["in-line"] + ends["half-pitch"],
                lambda length, width, layer: resistance_milliohms(length, width, weights[layer in outer], temperature),
                via_milliohms(rules, temperature), layers=outer)
            edges += [("half-pitch end", (outer[0], round(x, 3), round(y, 3)), 0.0) for x, y in ends["half-pitch"]]
            legs.append([network_resistance(edges, (outer[0], round(x, 3), round(y, 3)), "half-pitch end")
                         for x, y in ends["in-line"]])
        found[net] = None if not legs[0] or None in legs[0] + legs[1] else (max(legs[0]), max(legs[1]))
    return found


def check_inline_rails(board, netlist, report):
    """Footprint doc §2 "the two groups are wired together": each in-line rail hole (VIN and RAIL_GND, the end opposite
    the USB-C) joins its half-pitch holes in copper by the end of the critical stage. Left to the remaining route, the
    supply run took RAIL_GND round the right side through the fan [Task 10 ruling]. Each rail crosses the MCU's bottom
    and top pad rows only between the pins INLINE_RAIL_CROSSINGS names. Fed from the in-line holes alone (the only end
    with pins on an in-line breadboard), each net meets the VIN TVS before its MOSFETs: VIN the ideal diode, RAIL_GND
    the ground leg (power-path doc §2.2 and §2.5). The link each rail adds between the two ends, its vias counted,
    stays within INLINE_RAIL_LINK_LIMIT [Final review I2; owner, 2026-12-10: "widen"]."""
    module_reference = design_sources.MODULE_HOLES_REFERENCE
    module = board.FindFootprintByReference(module_reference)
    rows = connections_by_designator()
    tvs = next(designator for designator, row in rows.items()
               if row["Function"].startswith("Bidirectional TVS across the VIN"))
    mosfets = {net: [designator for designator, row in rows.items() if row["Function"].startswith(prefix)]
               for net, prefix in (("VIN", "VIN ideal-diode MOSFET"), ("RAIL_GND", "Rail-ground MOSFET"))}
    apart, order = {}, {}
    for net in ("VIN", "RAIL_GND"):
        holes = [str(pad.GetNumber()) for pad in module.Pads() if str(pad.GetNetname()) == net]
        copper = Copper(board, net)
        reached = nearest_pads(copper, [(module_reference, holes[0])])
        apart[net] = [number for number in holes if (module_reference, number) not in reached]
        inline_holes = [(module_reference, number) for number in holes if number.startswith("in-line-")]
        from_inline = nearest_pads(copper, inline_holes)
        first = [value for (designator, _), value in from_inline.items() if designator == tvs]
        then = [value for (designator, _), value in from_inline.items() if designator in mosfets[net]]
        order[net] = bool(first) and bool(then) and max(first) < min(then)
    microcontroller = design_sources.microcontroller_designator()
    pads = {str(pad.GetNumber()): pad_center(pad) for pad in pads_by_designator(board, microcontroller)}
    outside = []
    tracks = [item for item in group_items(board, INLINE_RAIL_GROUP) if item.GetClass() == "PCB_TRACK"]
    for row, (first, second) in INLINE_RAIL_CROSSINGS.items():
        row_y = pads[first][1]
        low, high = sorted((pads[first][0], pads[second][0]))
        for track in tracks:
            start, end = document_point_of(track.GetStart()), document_point_of(track.GetEnd())
            if (start[1] - row_y) * (end[1] - row_y) <= 0 and start[1] != end[1]:
                x = start[0] + (row_y - start[1]) * (end[0] - start[0]) / (end[1] - start[1])
                if not low < x < high:
                    outside.append(f"{track.GetNetname()} {row} row at x {x:.2f}")
    report.check(tracks and not any(apart.values()) and not outside and all(order.values()),
                 f"in-line rail holes joined to their half-pitch holes in copper (apart: {apart}); from the in-line "
                 f"holes {tvs} before the MOSFETs {mosfets} ({order}); the rails cross the bottom pad row between pins "
                 f"{INLINE_RAIL_CROSSINGS['bottom']} and the top between pins {INLINE_RAIL_CROSSINGS['top']} (outside: "
                 f"{outside or 'none'}; {len(tracks)} tracks in {INLINE_RAIL_GROUP})")
    holes = {net: {"in-line": [], "half-pitch": []} for net in ("VIN", "RAIL_GND")}
    for pad in module.Pads():
        if str(pad.GetNetname()) in holes:
            end = "in-line" if str(pad.GetNumber()).startswith(INLINE_HOLE_PREFIX) else "half-pitch"
            holes[str(pad.GetNetname())][end].append(pad_center(pad))
    links = link_resistances(group_items(board, INLINE_RAIL_GROUP), holes, design_sources.read_fabrication_rules())
    over = sorted(net for net, link in links.items() if link is None or link[0] > INLINE_RAIL_LINK_LIMIT)
    legs = ", ".join(f"{net} {link[0]:.0f} mOhm at 20 °C ({link[1]:.0f} at {HOT_COPPER:g} °C)" if link
                     else f"{net} not joined end to end" for net, link in sorted(links.items()))
    report.check(not over, f"in-line rail link, vias counted: {legs}; at most {INLINE_RAIL_LINK_LIMIT} mOhm a leg at "
                           f"20 °C, footprint doc §2 (over: {over or 'none'})")


SWDIO_NET, SWDIO_PIN, SWDIO_HOLE = "PA13", "102", "R-outer-18"  # footprint doc §8 debug cluster


def check_swdio(board, netlist, report):
    """Footprint doc §8 debug cluster: SWDIO (PA13, pin 102) joins R outer 18 on L1 alone, no via, at the signal width or
    wider. The USB pair, the VCORE spoke to pin 103 and pin 103's capacitor leave it no other way out, so the critical
    stage lays it before any via can take its lane [Task 10 ruling]."""
    import pcbnew
    group = group_items(board, "stage:critical:route_swdio")
    copper = Copper(board, SWDIO_NET)
    reached = nearest_pads(copper, [(design_sources.microcontroller_designator(), SWDIO_PIN)])
    tracks = [item for item in group if item.GetClass() == "PCB_TRACK"]
    vias = [item for item in group if item.GetClass() == "PCB_VIA"]
    off_top = [item for item in tracks if item.GetLayer() != pcbnew.F_Cu]
    signal_width = float(design_sources.read_fabrication_rules()[(design_sources.DESIGN_VALUE, "Signal track width")])
    narrow = [item for item in tracks if millimeters(item.GetWidth()) < signal_width - 1e-6]
    report.check(tracks and ("J2", SWDIO_HOLE) in reached and not vias and not off_top and not narrow,
                 f"SWDIO: pin {SWDIO_PIN} joins {SWDIO_HOLE} in stage:critical:route_swdio ({len(tracks)} tracks; "
                 f"reached: {('J2', SWDIO_HOLE) in reached}; vias {len(vias)}, off L1 {len(off_top)}, narrower than the "
                 f"signal width {len(narrow)})")


def check_reset_branch(board, netlist, report):
    """Footprint doc §8: the RESET button's branch of NRST runs on L3 outside the 3V3 pour, and joins the button and the
    ESD diode beside it to pin 27 [Task 9 ruling: the diode too]."""
    import pcbnew
    rows = connections_by_designator()
    at_button = sorted(designator for designator, row in rows.items()
                       if row["Function"].startswith("RESET button") or "at the RESET button" in row["Function"])
    copper = Copper(board, "NRST")
    branch = net_tracks(board, "NRST", pcbnew.In2_Cu)
    pour = three_v3_pour(board)
    inside = [track for track in branch if pour is not None
              and pour.GetFilledPolysList(pcbnew.In2_Cu).Collide(track.GetEffectiveShape(pcbnew.In2_Cu))]
    reached = nearest_pads(copper, [(design_sources.microcontroller_designator(), "27")])
    not_joined = [designator for designator in at_button
                  if not any((designator, str(pad.GetNumber())) in reached for pad in pads_by_designator(board, designator)
                             if str(pad.GetNetname()) == "NRST")]
    report.check(branch and not inside and len(at_button) == 2 and not not_joined,
                 f"RESET branch: {len(branch)} L3 tracks, none in the 3V3 pour's copper ({len(inside)} touch it), "
                 f"{' and '.join(at_button)} joined to pin 27 (not joined: {', '.join(not_joined) or 'none'})")


def check_3v3(board, netlist, report):
    """Footprint doc §8 "3V3 pour": the pour covers the MCU area on L3; one neck from the regulator; the hole bus leaves from
    the output capacitor, is not joined to the pour on L3, is at least its design width and enters the hole through both
    neighbouring gaps. The backup diode's feed leaves the pour on L3 and is no neck (check_backup_diode_supply judges
    it). Every other L3 track that reaches the pour counts as a neck."""
    import pcbnew
    rules = design_sources.read_fabrication_rules()
    bus_width = float(rules[(design_sources.DESIGN_VALUE, "3V3 hole bus width")])
    neck_width = float(rules[(design_sources.DESIGN_VALUE, "3V3 neck width")])
    rows = connections_by_designator()
    output_capacitor = next(designator for designator, row in rows.items()
                            if row["Function"].startswith("Regulator output capacitor"))
    pour = three_v3_pour(board)
    bus = next((zone for zone in board.Zones() if not zone.GetIsRuleArea() and str(zone.GetZoneName()) == THREE_V3_BUS), None)
    problems = []
    if pour is None or bus is None:
        report.check(False, f"3V3 pour and hole bus on L3 (pour {'found' if pour else 'missing'}, bus "
                            f"{'found' if bus else 'missing'})")
        return
    microcontroller = next(footprint for footprint in board.GetFootprints()
                           if str(footprint.GetReference()) == design_sources.microcontroller_designator())
    pour_fill = pour.GetFilledPolysList(pcbnew.In2_Cu)
    if not pour_fill.Contains(microcontroller.GetPosition()):
        problems.append("the pour does not cover the MCU")
    # unfractured: KiCad hands fills back fractured, each void joined to the outer edge by a zero-width slit, so the
    # fill reports no holes and the slits split the bus's shrunk core (the cross-section cuts) at every via [Task 9 ruling]
    bus_fill = pcbnew.SHAPE_POLY_SET(bus.GetFilledPolysList(pcbnew.In2_Cu))
    bus_fill.Unfracture()
    if pour_fill.Collide(bus_fill):
        problems.append("the bus touches the pour on L3")
    feed = {track.m_Uuid.AsString() for track in backup_diode_feed(board)[2]}
    necks = [track for track in net_tracks(board, "3V3", pcbnew.In2_Cu)
             if track.m_Uuid.AsString() not in feed and pour_fill.Collide(track.GetEffectiveShape(pcbnew.In2_Cu))]
    if len({round(millimeters(track.GetWidth()), 3) for track in necks}) != 1 or not necks \
            or min(millimeters(track.GetWidth()) for track in necks) < neck_width - TOLERANCE_MILLIMETERS:
        problems.append(f"{len(necks)} L3 tracks reach the pour (want one neck at least {neck_width} mm)")
    # the designed width: the bus outline shrunk by half the design width still runs as one piece (other nets' vias may
    # pass through the copper; their holes are printed)
    eroded = pcbnew.SHAPE_POLY_SET(bus.Outline())
    eroded.Deflate(from_millimeters(bus_width / 2 - 0.01), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, from_millimeters(0.05))
    if eroded.OutlineCount() != 1:
        problems.append(f"the bus outline is narrower than {bus_width} mm somewhere ({eroded.OutlineCount()} pieces left "
                        f"after shrinking by half its width)")
    holes = sum(bus_fill.HoleCount(index) for index in range(bus_fill.OutlineCount()))
    report.info(f"3V3 hole bus: {bus_fill.OutlineCount()} filled piece(s), {holes} holes (other nets' vias and pads), "
                f"{bus_fill.Area() / 1e12:.0f} mm^2")
    capacitor_pad = next(pad for pad in pads_by_designator(board, output_capacitor) if str(pad.GetNetname()) == "3V3")
    if not any(bus_fill.Collide(via.GetEffectiveShape(pcbnew.In2_Cu)) and
               via.GetEffectiveShape(pcbnew.F_Cu).Collide(capacitor_pad.GetEffectiveShape(pcbnew.F_Cu))
               or bus_fill.Collide(via.GetEffectiveShape(pcbnew.In2_Cu)) and math.dist(document_point_of(via.GetPosition()),
                                                                                    pad_center(capacitor_pad)) < 2.0
               for via in net_vias(board, "3V3")):
        problems.append(f"the bus does not leave from {output_capacitor}")
    pads = pads_by(board)
    module = design_sources.MODULE_HOLES_REFERENCE
    hole = pads[(module, THREE_V3_HOLE)]
    gaps, gap_widths = [], []
    for low, high in THREE_V3_GAPS:
        first, second = pad_center(pads[(module, low)]), pad_center(pads[(module, high)])
        middle = ((first[0] + second[0]) / 2, (first[1] + second[1]) / 2)
        gaps.append(bus_fill.Contains(kicad_vector(*middle)))
        gap_widths.append(fill_chord(bus_fill, middle, abs(second[0] - first[0]) > abs(second[1] - first[1])) if gaps[-1] else 0.0)
    if not all(gaps) or not bus_fill.Collide(hole.GetEffectiveShape(pcbnew.In2_Cu)):
        problems.append(f"the bus does not reach {THREE_V3_HOLE} through both gaps (gaps {gaps})")
    # as-built figures for fabrication-notes.md "As-built figures": the bus's narrowest cross-section and its IPC-2221
    # rise at the hole's fault current; the passage through the two gaps, from the real pads and fill
    ounces = float(rules[(design_sources.DESIGN_VALUE, "inner copper weight")])
    sections = bus_cross_sections(bus_fill, bus_width)
    if not sections:
        problems.append(f"no part of the bus is {bus_width} mm wide")
    else:
        def rise(width):
            return track_temperature_rise.temperature_rise_kelvin(HOLE_FAULT_CURRENT, width, ounces, internal_layer=True)
        narrowest, where = min(sections, key=lambda section: section[0])
        if narrowest < bus_width - TOLERANCE_MILLIMETERS:  # the voids of other nets' vias count against a cut: the 7 mm
            # drawn width leaves the design width past one via, not past a row of them [Task 9 ruling]
            problems.append(f"the bus's copper is {narrowest:.2f} mm across at ({where[0]:.1f}, {where[1]:.1f}), under "
                            f"{bus_width} mm (other nets' vias in line across it)")
        typical = statistics.median(width for width, _ in sections)
        feeds = sum(1 for via in net_vias(board, "3V3") if bus_fill.Contains(via.GetPosition()))
        report.info(f"3V3 hole bus as built, {ounces:g} oz L3 copper, IPC-2221 internal-layer rise at {HOLE_FAULT_CURRENT} A: "
                    f"narrowest cross-section {narrowest:.2f} mm at ({where[0]:.1f}, {where[1]:.1f}), {rise(narrowest):.1f} K; "
                    f"median of {len(sections)} cuts {typical:.2f} mm, {rise(typical):.1f} K; {feeds} vias join it to L1")
    inner = pads[(module, THREE_V3_GAPS[0][1])]
    length = millimeters(min(inner.GetSize().x, inner.GetSize().y))  # the gap is narrowest across the pads' diameter
    if all(gap_widths):
        cold, hot = (1 / sum(1 / resistance_milliohms(length, width, ounces, temperature) for width in gap_widths)
                     for temperature in (20.0, HOT_COPPER))
        report.info(f"3V3 hole passage as built: {' and '.join(f'{width:.2f}' for width in gap_widths)} mm of copper in "
                    f"the gaps beside {THREE_V3_GAPS[0][1]} ({millimeters(inner.GetSize().x):.2f} mm pads, "
                    f"{millimeters(inner.GetDrillSize().x):.2f} mm drill), over {length:.2f} mm: {cold:.2f} mOhm at 20 °C "
                    f"and {hot:.2f} mOhm at {HOT_COPPER:.0f} °C in parallel, {HOLE_FAULT_CURRENT ** 2 * hot:.0f} mW at "
                    f"{HOLE_FAULT_CURRENT} A")
    report.check(not problems, f"3V3 on L3: pour over the MCU, one neck, the hole bus from {output_capacitor} apart from the "
                               f"pour, at least {bus_width} mm, into {THREE_V3_HOLE} through both gaps (problems: "
                               f"{problems or 'none'})")


def kicad_vector(x, y):
    import pcbnew
    kicad_x, kicad_y = design_sources.kicad_position(x, y)
    return pcbnew.VECTOR2I(from_millimeters(kicad_x), from_millimeters(kicad_y))


def check_heat(board, netlist, report):
    """Power-path doc §3.7 constraint 3: no L1 copper wider than a Supply track joins the power area to the MCU area."""
    import pcbnew
    strip = next((zone for zone in board.Zones() if zone.GetIsRuleArea()
                  and str(zone.GetZoneName()) == design_sources.COPPER_FREE_STRIP_AREA), None)
    supply_width = float(design_sources.read_fabrication_rules()[(design_sources.DESIGN_VALUE, "Supply track width")])
    wide = []
    if strip is not None:
        outline = strip.Outline()
        wide = [f"{item.GetNetname()} {millimeters(item.GetWidth())}" for item in board.GetTracks()
                if item.GetClass() in ("PCB_TRACK", "PCB_ARC") and item.GetLayer() == pcbnew.F_Cu
                and outline.Collide(item.GetEffectiveShape(pcbnew.F_Cu))
                and millimeters(item.GetWidth()) > supply_width + TOLERANCE_MILLIMETERS]
        wide += [str(zone.GetNetname()) for zone in board.Zones() if not zone.GetIsRuleArea() and zone.GetLayer() == pcbnew.F_Cu
                 and zone.GetFilledPolysList(pcbnew.F_Cu).Collide(outline)]
    report.check(strip is not None and not wide, f"nothing wider than a Supply track ({supply_width} mm) crosses the "
                                                 f"copper-free strip on L1 (wider: {wide or 'none'})")


def backup_diode_feed(board):
    """(designator, vias, L3 tracks) of the backup diode's 3V3 feed: the vias its 3V3 pad reaches over L1 tracks without
    passing another pad, and the L3 3V3 tracks that lead on from those vias."""
    import pcbnew
    diode = next(designator for designator, row in connections_by_designator().items()
                 if row["Function"].startswith("Backup diode"))
    pad = next(pad for pad in pads_by_designator(board, diode) if str(pad.GetNetname()) == "3V3")
    reached = walk_to_vias(board, pad, pcbnew.F_Cu)
    vias = [via for via in net_vias(board, "3V3") if via.m_Uuid.AsString() in reached]
    tracks, taken = [], set()
    frontier = [via.GetEffectiveShape(pcbnew.In2_Cu) for via in vias]
    while frontier:
        shape = frontier.pop()
        for track in net_tracks(board, "3V3", pcbnew.In2_Cu):
            if track.m_Uuid.AsString() not in taken and track.GetEffectiveShape(pcbnew.In2_Cu).Collide(shape):
                taken.add(track.m_Uuid.AsString())
                tracks.append(track)
                frontier.append(track.GetEffectiveShape(pcbnew.In2_Cu))
    return diode, vias, tracks


def check_backup_diode_supply(board, netlist, report):
    """Blocks doc §4 B9 and route_critical.py "The backup diode's 3V3 feed" [layout agent, 2026-12-10]: the diode's 3V3
    pad joins the L3 pour through one via at the pad and an L3 track from that via. The pad then needs nothing from the
    remaining route, which fed it between the SMPS inductor's pads (the board of commit d87ed32)."""
    import pcbnew
    diode, vias, tracks = backup_diode_feed(board)
    pour = three_v3_pour(board)
    problems = []
    if len(vias) != 1:
        problems.append(f"the pad reaches {len(vias)} vias on L1 (want 1)")
    elif pour is None or not any(pour.GetFilledPolysList(pcbnew.In2_Cu).Collide(track.GetEffectiveShape(pcbnew.In2_Cu))
                                 for track in tracks):
        problems.append("no L3 track leads from its via into the pour")
    report.check(not problems, f"{diode}'s 3V3 pad joins the L3 pour through one via at the pad and "
                               f"{track_length(tracks):.2f} mm of L3 track (problems: {problems or 'none'})")


# L3 carries only what footprint doc §8 puts there: the 3V3 pour, neck and hole bus; NRST's RESET branch; the five
# protection-chip signals; the ORed-node area; and the USB switch's dVdT and OVP hops, outside the pour (§8's one L3
# prohibition is a signal crossing the pour; on L4 they took half the corridor the top-right inner bus needs) [Task 10
# ruling]. The backup diode's feed is 3V3 too: it joins the pour's left edge [layout agent, 2026-12-10].
L3_NETS = ("3V3", "NRST", "USB_CURRENT_MONITOR", "USB_FAULT", "USB_POWER_GOOD", "USB_LOW_CURRENT_MODE", "3V3_POWER_GOOD",
           "ORED_SUPPLY", "USB_SWITCH_RAMP", "USB_OVERVOLTAGE_SENSE")


def check_l3_nets(board, netlist, report):
    import pcbnew
    found = sorted({str(item.GetNetname()) for item in board.GetTracks() if item.GetClass() in ("PCB_TRACK", "PCB_ARC")
                    and item.GetLayer() == pcbnew.In2_Cu}
                   | {str(zone.GetNetname()) for zone in board.Zones() if not zone.GetIsRuleArea()
                      and zone.GetLayer() == pcbnew.In2_Cu})
    report.check(found and set(found) <= set(L3_NETS), f"L3 holds only footprint doc §8's nets {list(L3_NETS)} "
                                                       f"(found: {found or 'nothing'})")


# Footprint doc §8 "Protection-chip signal routes, all on L3 outside the pour": the routes stay off the fan-out layers where
# the fan-out runs, so every piece of them from |x| 19 outward (the corridors, the strip between the hole rows, the hole
# entries) is L3, with no via there. The TPS25940A-Q1 sits below the L3 3V3-hole bus while three of its holes lie above it,
# so those three hop the bus on L4 through two vias; the other two take one via from L1 to L3 [Task 9 ruling].
PROTECTION_VIA_BUDGET = {"USB_CURRENT_MONITOR": 2, "USB_FAULT": 2, "USB_LOW_CURRENT_MODE": 2, "USB_POWER_GOOD": 1,
                         "3V3_POWER_GOOD": 1}
PROTECTION_L3_ONLY_X = 19.0


def check_protection_signals(board, netlist, report):
    """Footprint doc §8 "Protection-chip signal routes, all on L3 outside the pour": each joins its chip pin to its hole;
    from |x| 19 outward only L3 copper and no via; at most PROTECTION_VIA_BUDGET vias."""
    import pcbnew
    problems = []
    module = design_sources.MODULE_HOLES_REFERENCE
    pour = three_v3_pour(board)
    for net in L3_NETS[2:7]:
        copper = Copper(board, net)
        if not copper.pads:
            problems.append(f"{net}: no pads")
            continue
        reached = nearest_pads(copper, [(copper.pads[0][0], str(copper.pads[0][1].GetNumber()))])
        apart = [f"{designator}.{pad.GetNumber()}" for designator, pad in copper.pads
                 if (designator, str(pad.GetNumber())) not in reached]
        layer3 = net_tracks(board, net, pcbnew.In2_Cu)
        if apart or not layer3:
            problems.append(f"{net}: apart {apart}, {len(layer3)} L3 tracks")
        if pour is not None and any(pour.GetFilledPolysList(pcbnew.In2_Cu).Collide(track.GetEffectiveShape(pcbnew.In2_Cu))
                                    for track in layer3):
            problems.append(f"{net}: in the pour")
        if not any(designator == module for designator, _ in copper.pads):
            problems.append(f"{net}: no hole")
        outboard = [track for track in net_tracks(board, net) if track.GetLayer() != pcbnew.In2_Cu
                    and max(abs(document_point_of(track.GetStart())[0]),
                            abs(document_point_of(track.GetEnd())[0])) >= PROTECTION_L3_ONLY_X]
        vias = net_vias(board, net)
        outboard_vias = [via for via in vias if abs(document_point_of(via.GetPosition())[0]) >= PROTECTION_L3_ONLY_X]
        if outboard or outboard_vias:
            problems.append(f"{net}: {len(outboard)} tracks off L3 and {len(outboard_vias)} vias from |x| "
                            f"{PROTECTION_L3_ONLY_X:g} out")
        if len(vias) > PROTECTION_VIA_BUDGET[net]:
            problems.append(f"{net}: {len(vias)} vias (budget {PROTECTION_VIA_BUDGET[net]})")
    report.check(not problems, f"the five protection-chip signals joined to their holes, on L3 from |x| "
                               f"{PROTECTION_L3_ONLY_X:g} out with no via there, within their via budgets, outside the "
                               f"pour (problems: {problems or 'none'})")


CRITICAL_CHECKS = {
    "route_3v3_pour_neck_and_hole_bus": [check_3v3],
    "route_decoupling_and_ground_vias": [check_ground_return, decoupling_join_check(), check_signal_lanes],
    "route_lone_supply_pins": [check_supply_pins_joined],
    "route_backup_diode_supply": [check_backup_diode_supply],
    "route_core_supply_trunk": [check_core_trunk],
    "route_microcontroller_switching_supply": [check_switching_supply],
    "route_high_speed_crystal": [crystal_check("HSE crystal")],
    "route_low_speed_crystal": [crystal_check("LSE crystal")],
    "route_analog_supply_and_reference": [check_analog, decoupling_join_check(("VDDA", "VREF+")),
                                          check_bottom_left_strip],
    "route_regulator_loops": [check_regulator],
    "route_supply_path": [check_supply_path, check_supply_capacitor_grounds],
    "route_vin_controller": [charge_pump_check("VIN")],
    "route_usb_controller": [charge_pump_check("USB")],
    "route_usb_switch_settings": [check_usb_switch_settings],
    "route_rail_ground_leg": [check_rail_ground],
    "route_usb_pair": [check_usb_pair],
    "route_swdio": [check_swdio],
    "route_under_body_signals": [check_under_body],
    "route_reset_branch": [check_reset_branch],
    "route_inline_rails": [check_inline_rails],
    "route_protection_signals": [check_protection_signals],
}
# KiCad DRC violation types where one net's copper or drill meets another's (KiCad 9 names)
COPPER_CONFLICT_TYPES = ("shorting_items", "clearance", "hole_clearance", "hole_to_hole", "tracks_crossing",
                         "holes_co_located")


def check_copper_conflicts(board, netlist, report):
    """No net's copper or drill conflicts with another's: KiCad's DRC, run on a copy of the saved board with its zones
    refilled (stale fills report false via-to-zone items), finds none of COPPER_CONFLICT_TYPES. A scripted track or a via
    placed before a later function's copper exists shows here first [Task 10 ruling]."""
    import pcbnew
    source = pathlib.Path(board.GetFileName())
    with tempfile.TemporaryDirectory() as folder:
        copy = pathlib.Path(folder) / "board.kicad_pcb"
        for suffix in (".kicad_pro", ".kicad_dru"):
            if source.with_suffix(suffix).exists():
                shutil.copy(source.with_suffix(suffix), copy.with_suffix(suffix))
        filled = pcbnew.LoadBoard(str(source))
        pcbnew.ZONE_FILLER(filled).Fill(filled.Zones())
        pcbnew.SaveBoard(str(copy), filled)
        drc = pathlib.Path(folder) / "drc.json"
        subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--output", str(drc), str(copy)],
                       check=True, capture_output=True)
        violations = [violation for violation in json.loads(drc.read_text())["violations"]
                      if violation["type"] in COPPER_CONFLICT_TYPES]
    details = ["{}: {}".format(violation["type"], " / ".join(
        "{} at ({:.2f}, {:.2f})".format(item["description"][:40], *design_sources.document_position(
            item["pos"]["x"], item["pos"]["y"])) for item in violation["items"])) for violation in violations]
    report.check(not violations, f"no copper conflict between nets in KiCad's DRC ({len(violations)}: {details[:4] or 'none'})")


def untented_vias(board):
    """Each via whose drill, grown by the design soldermask web, reaches a pad's soldermask opening (the pad's copper
    grown by its mask expansion), as (group name, net, designator.pad, document point)."""
    import pcbnew
    rules = design_sources.read_fabrication_rules()
    web = from_millimeters(float(rules[(design_sources.DESIGN_VALUE, "soldermask web")]))
    pads = [pad for footprint in board.GetFootprints() for pad in footprint.Pads()]
    found = []
    for via in board.GetTracks():
        if via.GetClass() != "PCB_VIA":
            continue
        hole = pcbnew.SHAPE_CIRCLE(via.GetPosition(), via.GetDrillValue() // 2)
        for pad in pads:
            if any(pad.IsOnLayer(mask) and pad.IsOnLayer(copper) and pad.GetEffectiveShape(copper).Collide(
                    hole, web + pad.GetSolderMaskExpansion(copper))
                   for copper, mask in ((pcbnew.F_Cu, pcbnew.F_Mask), (pcbnew.B_Cu, pcbnew.B_Mask))):
                group = via.GetParentGroup()
                found.append((str(group.GetName()) if group else "", str(via.GetNetname()),
                              f"{pad.GetParentFootprint().GetReference()}.{pad.GetNumber()}",
                              tuple(round(value, 2) for value in document_point_of(via.GetPosition()))))
    return found


def check_tented_vias(board, netlist, report):
    """fabrication-notes.md "Vias: covered by soldermask on both sides": no via's drill, grown by the design soldermask
    web (fabrication-rules.csv), reaches a pad's soldermask opening. Inside the opening the via cannot be covered, and
    the pad's solder runs down it; for the 0.6/0.3 via the rule is "its copper does not overlap a pad" [Task 10
    ruling]."""
    found = untented_vias(board)
    report.check(not found, f"every via covered by soldermask, clear of the pads' openings ({len(found)} not: "
                            f"{found[:8] or 'none'})")


def check_track_bends(board, netlist, report):
    """fabrication-notes.md "Track bends" [owner, 2026-12-10]: no bend of a track turns more than 45 degrees, no two
    tracks at a junction lie less than 90 degrees apart, and bends closer together than one track width count as one
    (track_bends.py holds the rule and why KiCad's track_angle constraint is not used for it)."""
    found = track_bends.board_violations(board)
    kinds = {kind: sum(violation.kind == kind for violation in found) for kind in ("bend", "junction", "corner cut")}
    report.check(not found, f"no track bend sharper than {track_bends.BEND_LIMIT:.0f} degrees, no junction narrower "
                            f"than {track_bends.JUNCTION_LIMIT:.0f} degrees, no corner cut shorter than "
                            f"{track_bends.CUT_SPAN:g} track width ({len(found)} found: {kinds}; "
                            f"{[track_bends.describe(violation) for violation in found[:4]] or 'none'})")


def check_inductor_gaps(board, netlist, report):
    """[layout agent, 2026-12-10] On an inductor's layer, no track and no via of another net lies between the
    inductor's pads (the box of its pads). The autorouter ran the backup diode's 3V3 feed through the SMPS inductor's
    gap, 0.55 mm from the switch node's pad (the board of commit d87ed32). Zone fills are not judged: the critical
    stage draws the power area's L1 GND fill under the regulator's inductor. The layers below are not judged: the L2
    ground plane lies between."""
    import pcbnew
    inductors = sorted(designator for designator, row in connections_by_designator().items()
                       if re.match(r"\w+ inductor\b", row["Function"]))
    found = set()
    for designator in inductors:
        footprint = board.FindFootprintByReference(designator)
        layer = pcbnew.B_Cu if footprint.IsFlipped() else pcbnew.F_Cu
        pads = list(footprint.Pads())
        box = pads[0].GetBoundingBox()
        for pad in pads[1:]:
            box.Merge(pad.GetBoundingBox())
        gap = pcbnew.SHAPE_RECT(box.GetLeft(), box.GetTop(), box.GetWidth(), box.GetHeight())
        own = {str(pad.GetNetname()) for pad in pads}
        for item in board.GetTracks():
            if str(item.GetNetname()) not in own and item.IsOnLayer(layer) \
                    and item.GetEffectiveShape(layer).Collide(gap, 0):
                found.add(f"{designator}: {'via' if item.GetClass() == 'PCB_VIA' else 'track'} of {item.GetNetname()}")
    report.check(bool(inductors) and not found, f"no track or via of another net between the pads of the inductors "
                                                f"{', '.join(inductors)} (found: {sorted(found) or 'none'})")


# The least distance (mm) on an outer layer from a pad of a shell leg of the USB-C receptacle to copper of another net
# than GND [layout agent, 2026-12-12]. A leg is a through-hole joint on GND, open in both masks, and a hand makes or
# repairs it. Provisional: the sum of three parts, rounded up, and no part is a firm figure (the board keeps 0.49 mm):
#   0.076 mm  the fab may open the mask this much wider than the pad, on each side [the layout agent's reading of the
#             PCBWay capabilities page, read 2026-12-12: Advanced PCB table item 23, green solder mask opening, "the
#             maximum is 3mil"; the page does not say that the figure is the growth over the pad];
#   0.25 mm   the spacing for a bare lead termination at 16 to 30 V (IPC-2221 table 6-1, column A6) [recalled, not read
#             for this change]: the copper beside the opening counts as bare, and VBUS can stand at 20 V in a fault;
#   0.07 mm   the mask's registration [estimate: PCBWay's page gives no figure].
SHELL_LEG_SPACING = 0.4


def check_shell_leg_spacing(board, netlist, report):
    """[layout agent, 2026-12-12] On L1 and L4, no track, via or pad of another net than GND lies within
    SHELL_LEG_SPACING of a shell leg's pad of the USB-C receptacle. The VBUS run to the input capacitor passed 0.20 mm
    from a leg's pad (the board of commit 786f68e): the clearance rule allows that, and only the soldermask kept the
    joint's solder off the run. Zone fills are not judged: check_outer_fills allows GND fills only on the outer layers.
    The inner layers are not judged: no solder reaches them, and the clearance rule holds there."""
    import pcbnew
    receptacle = usb_receptacle_designator()
    footprint = board.FindFootprintByReference(receptacle)
    legs = [pad for pad in footprint.Pads() if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    others = [(item, "via" if item.GetClass() == "PCB_VIA" else "track") for item in board.GetTracks()]
    others += [(pad, f"pad {other.GetReference()}.{pad.GetNumber()}") for other in board.GetFootprints()
               for pad in other.Pads() if pad not in legs]
    found = set()
    for layer, name in ((pcbnew.F_Cu, "L1"), (pcbnew.B_Cu, "L4")):
        for item, kind in others:
            if str(item.GetNetname()) == "GND" or not item.IsOnLayer(layer):
                continue
            shape = item.GetEffectiveShape(layer)
            gap = min(millimeters(leg.GetEffectiveShape(layer).GetClearance(shape)) for leg in legs)
            if gap < SHELL_LEG_SPACING - TOLERANCE_MILLIMETERS:
                found.add(f"{name} {kind} of {item.GetNetname()} at {gap:.2f} mm")
    report.check(bool(legs) and not found,
                 f"no copper of another net than GND within {SHELL_LEG_SPACING} mm of the {len(legs)} shell legs of "
                 f"{receptacle} on L1 and L4 (found: {sorted(found) or 'none'})")


# The least distance (mm), on one layer, from the regulator's enable net to the copper of its switch node
# [layout agent, 2026-12-12]. The enable pin reads a 300 kOhm / 100 kOhm divider (75 kOhm seen from the pin) and stops
# the regulator at 0.82 to 0.88 V. On USB power at 4.4 V the pin stands at 1.1 V, so about 0.2 V of margin is left
# for what the switch node's edges couple into the net. At the regulator's own pins the two nets lie 1.23 mm apart,
# and the package sets that. The limit asks that no other place is closer than about that.
ENABLE_SPACING = 1.0


def check_enable_spacing(board, netlist, report):
    """[layout agent, 2026-12-12] No track or via of the regulator's enable net lies within ENABLE_SPACING of a
    track or a pad of the regulator's switch node on the same layer. The autorouter ran the enable net 0.35 mm from
    the inductor's switch-node pad for the pad's whole width (a board rebuilt on 2026-12-12; the route is now a row
    of escape-routes.csv). The other layers are not judged: the L2 ground plane lies between L1 and what is below."""
    import pcbnew
    enable, node = "REGULATOR_ENABLE", "REGULATOR_SWITCH_NODE"
    loud = [(item, "its track") for item in board.GetTracks() if str(item.GetNetname()) == node]
    loud += [(pad, f"pad {footprint.GetReference()}.{pad.GetNumber()}") for footprint in board.GetFootprints()
             for pad in footprint.Pads() if str(pad.GetNetname()) == node]
    quiet = [item for item in board.GetTracks() if str(item.GetNetname()) == enable]
    found = set()
    for item in quiet:
        kind = "via" if item.GetClass() == "PCB_VIA" else "track"
        for layer, name in ((pcbnew.F_Cu, "L1"), (pcbnew.In1_Cu, "L2"), (pcbnew.In2_Cu, "L3"), (pcbnew.B_Cu, "L4")):
            if not item.IsOnLayer(layer):
                continue
            shape = item.GetEffectiveShape(layer)
            gaps = [(millimeters(shape.GetClearance(other.GetEffectiveShape(layer))), what) for other, what in loud
                    if other.IsOnLayer(layer)]
            if gaps and min(gaps)[0] < ENABLE_SPACING - TOLERANCE_MILLIMETERS:
                gap, what = min(gaps)
                found.add(f"{name} {kind} at {gap:.2f} mm from {what}")
    report.check(bool(loud) and bool(quiet) and not found,
                 f"{enable} keeps {ENABLE_SPACING} mm from {node}'s copper on its layer "
                 f"({len(quiet)} tracks and vias; found: {sorted(found) or 'none'})")


# the bends, the inductors' gaps and the shell legs' spacing are checked here as well as on the finished board: the
# stages after this one build on its copper
WHOLE_BOARD_CRITICAL_CHECKS = [check_heat, check_l3_nets, check_copper_conflicts, check_tented_vias, check_track_bends,
                               check_inductor_gaps, check_shell_leg_spacing]
ONLY = None  # set by main from --only


def check_critical(board, netlist, report):
    names = [ONLY] if ONLY else list(CRITICAL_CHECKS)
    for name in names:
        for check in CRITICAL_CHECKS[name]:
            report.run(f"{name}: {check.__name__}", lambda check=check: check(board, netlist, report))
    if not ONLY:
        for check in WHOLE_BOARD_CRITICAL_CHECKS:
            report.run(check.__name__, lambda check=check: check(board, netlist, report))


# ---------------------------------------------------------------- the finished stage (KiCad plan Task 10)

REMAINING_GROUP = "stage:remaining"
ESCAPE_GROUP = "stage:escape"
FINISHED_GROUP = "stage:finished"
PLANE_NETS = design_sources.PLANE_NETS
REMAINING_VIA_BUDGET = design_sources.VIA_BUDGET
NAME_ROW_REACH = 0.6  # mm: a hole name's text centre lies this close to its hole's y
PIN_ONE_REACH = 1.5  # mm from the MCU's pin 1 pad centre to its silkscreen mark
BUTTON_LABEL_REACH = 3.0  # mm from a button's courtyard to its name
NOTE_REACH = 8.0  # mm from the VREF+ resistor's centre to its note
USB_ONLY_TEXT = "USB-only: use the GND holes"  # footprint doc §9 D2
OUTPUT_ONLY_NOTE = "3V3 is an output:\ndo not connect another supply"  # power-path doc §3.4 [user, 2026-12-11]
ORDER_NOTES_HEADING = "## Notes for the order"


def normalised(value):
    return " ".join(str(value).split())


def silk_items(board):
    """[(owner, item)]: every silkscreen shape and text on either side: the board's own, the footprints' graphics and
    their visible fields (owner: "board" or the footprint's designator)."""
    import pcbnew
    layers = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    items = [("board", drawing) for drawing in board.GetDrawings() if drawing.GetLayer() in layers]
    for footprint in board.GetFootprints():
        designator = str(footprint.GetReference())
        items += [(designator, item) for item in footprint.GraphicalItems() if item.GetLayer() in layers]
        items += [(designator, field) for field in footprint.GetFields()
                  if field.IsVisible() and field.GetLayer() in layers]
    return items


def silk_texts(board, layer=None):
    """[(owner, normalised text, document box)] of the silkscreen texts, on one side if layer is given."""
    return [(owner, normalised(item.GetText()), document_box(item.GetBoundingBox())) for owner, item in silk_items(board)
            if item.GetClass() in ("PCB_TEXT", "PCB_FIELD") and (layer is None or item.GetLayer() == layer)]


def check_finished_routing(board, netlist, report):
    """Task 10 Step 1: no unconnected item; no track on L2; per net at most two vias in stage:escape and stage:remaining
    together (GND and 3V3 aside) [Task 10 ruling] and none of stage:remaining's in a crystal rule area; every stage:critical:* group and item still locked (route_remaining.py
    compares their digest across the run); the 3V3 pour one piece."""
    import pcbnew
    connectivity = board.GetConnectivity()
    connectivity.RecalculateRatsnest()
    unconnected = connectivity.GetUnconnectedCount(False)
    apart = []
    if unconnected:
        for net in sorted({str(pad.GetNetname()) for footprint in board.GetFootprints() for pad in footprint.Pads()} - {""}):
            copper = Copper(board, net)
            if len(copper.pads) > 1 and len(nearest_pads(copper, [(copper.pads[0][0], copper.pads[0][1].GetNumber())])) \
                    < len(copper.pads):
                apart.append(net)
    report.check(unconnected == 0, f"no unconnected item ({unconnected}; nets apart: {apart[:10] or 'none'})")
    second_layer = [str(track.GetNetname()) for track in board.GetTracks() if track.GetClass() != "PCB_VIA"
                    and track.GetLayer() == pcbnew.In1_Cu]
    report.check(not second_layer, f"no track on L2, the GND plane ({len(second_layer)}: {sorted(set(second_layer))[:6]})")
    remaining = group_items(board, REMAINING_GROUP)
    vias = [item for item in remaining if item.GetClass() == "PCB_VIA"]
    per_net = {}
    for via in vias + [item for item in group_items(board, ESCAPE_GROUP) if item.GetClass() == "PCB_VIA"]:
        per_net[str(via.GetNetname())] = per_net.get(str(via.GetNetname()), 0) + 1
    over = {net: count for net, count in per_net.items() if net not in PLANE_NETS and count > REMAINING_VIA_BUDGET}
    areas = [zone for zone in board.Zones() if zone.GetIsRuleArea() and (
        str(zone.GetZoneName()).startswith(design_sources.CRYSTAL_GUARD_AREA.format(""))
        or str(zone.GetZoneName()).startswith(design_sources.CRYSTAL_NO_VIA_AREA.format("")))]
    in_crystal = [f"{via.GetNetname()} at ({document_point_of(via.GetPosition())[0]:.1f}, "
                  f"{document_point_of(via.GetPosition())[1]:.1f})" for via in vias
                  if any(area.Outline().Collide(via.GetEffectiveShape(pcbnew.F_Cu)) for area in areas)]
    report.check(bool(remaining) and not over and not in_crystal,
                 f"stage:remaining: {len(remaining)} items, {len(vias)} vias; with stage:escape's, at most "
                 f"{REMAINING_VIA_BUDGET} a net but {', '.join(PLANE_NETS)} (over: {over or 'none'}); none in a crystal "
                 f"rule area ({in_crystal[:4] or 'none'}); plane vias: "
                 f"{ {net: per_net.get(net, 0) for net in PLANE_NETS} }")
    unlocked = [str(group.GetName()) for group in board.Groups() if str(group.GetName()).startswith(
        "stage:critical:") and (not group.IsLocked() or not all(item.IsLocked() for item in group.GetItems()))]
    report.check(not unlocked, f"every stage:critical:* group and item still locked (unlocked: {unlocked or 'none'})")
    pour = three_v3_pour(board)
    pieces = pour.GetFilledPolysList(pcbnew.In2_Cu).OutlineCount() if pour is not None else 0
    report.check(pieces == 1, f"the 3V3 pour on L3 is one piece after filling ({pieces}; footprint doc §8 'no trace "
                              f"slots it')")


def check_flat_bottom(board, netlist, report):
    """Task 10 Step 1, Review Focus 4: no footprint on the back; nothing on B.Paste; every B.Mask opening is a plated
    hole of the module holes or of the USB-C receptacle's shell legs; every via covered on the back."""
    import pcbnew
    usb_connector = usb_receptacle_designator()
    flipped = sorted(str(footprint.GetReference()) for footprint in board.GetFootprints() if footprint.IsFlipped())
    paste = sorted({str(footprint.GetReference()) for footprint in board.GetFootprints() for pad in footprint.Pads()
                    if pad.IsOnLayer(pcbnew.B_Paste)})
    paste += [item.GetClass() for item in board.GetDrawings() if item.GetLayer() == pcbnew.B_Paste]
    openings = sorted({f"{footprint.GetReference()}.{pad.GetNumber()}" for footprint in board.GetFootprints()
                       for pad in footprint.Pads() if pad.IsOnLayer(pcbnew.B_Mask) and not (
                           pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and str(footprint.GetReference()) in (
                               design_sources.MODULE_HOLES_REFERENCE, usb_connector))})
    openings += [item.GetClass() for item in board.GetDrawings() if item.GetLayer() == pcbnew.B_Mask]
    openings += [f"zone {zone.GetZoneName()}" for zone in board.Zones() if zone.IsOnLayer(pcbnew.B_Mask)]
    bare = [document_point_of(via.GetPosition()) for via in board.GetTracks()
            if via.GetClass() == "PCB_VIA" and not via.IsTented(pcbnew.B_Mask)]
    report.check(not flipped, f"flat bottom: no footprint on the back (on the back: {flipped or 'none'})")
    report.check(not paste, f"flat bottom: nothing on B.Paste ({paste[:6] or 'none'})")
    report.check(not openings, f"flat bottom: every B.Mask opening is a plated hole of "
                               f"{design_sources.MODULE_HOLES_REFERENCE} or {usb_connector} (others: {openings[:6] or 'none'})")
    report.check(not bare, f"flat bottom: every via covered on the back ({len(bare)} open: "
                           f"{[f'({x:.1f}, {y:.1f})' for x, y in bare[:4]] or 'none'})")


def strip_area(board):
    return next(zone for zone in board.Zones() if zone.GetIsRuleArea()
                and str(zone.GetZoneName()) == design_sources.COPPER_FREE_STRIP_AREA)


def check_outer_fills(board, netlist, report):
    """Task 10 Step 1: L1 holds local GND fills only, at the crystal guards and in the power area (above the copper-free
    strip); L4 holds a GND fill on both sides of the strip and none in it [plan decision, power-path doc §3.7
    constraint 3]."""
    import pcbnew
    strip = strip_area(board)
    strip_box = document_box(strip.Outline().BBox())
    guards = [zone for zone in board.Zones() if zone.GetIsRuleArea()
              and str(zone.GetZoneName()).startswith(design_sources.CRYSTAL_GUARD_AREA.format(""))]
    front = [zone for zone in board.Zones() if not zone.GetIsRuleArea() and zone.IsOnLayer(pcbnew.F_Cu)]
    problems = []
    at_guards, in_power = 0, 0
    for zone in front:
        box = document_box(zone.Outline().BBox())
        if str(zone.GetNetname()) != "GND":
            problems.append(f"L1 zone {zone.GetZoneName() or ''} on {zone.GetNetname()}")
        elif any(guard.Outline().Collide(zone.Outline()) for guard in guards) and box[3] <= strip_box[2]:
            at_guards += 1
        elif box[2] >= strip_box[3]:
            in_power += 1
        else:
            problems.append(f"L1 GND zone {zone.GetZoneName() or ''} neither at a crystal guard nor above the strip")
    if not at_guards or not in_power:
        problems.append(f"L1 GND fills: {at_guards} at the crystal guards, {in_power} in the power area (want both)")
    back = [zone for zone in board.Zones() if not zone.GetIsRuleArea() and zone.IsOnLayer(pcbnew.B_Cu)]
    back_fill = pcbnew.SHAPE_POLY_SET()
    for zone in back:
        if str(zone.GetNetname()) != "GND":
            problems.append(f"L4 zone {zone.GetZoneName() or ''} on {zone.GetNetname()}")
        else:
            back_fill.Append(zone.GetFilledPolysList(pcbnew.B_Cu))
    sides = {"below": False, "above": False}
    for index in range(back_fill.OutlineCount()):
        box = document_box(back_fill.COutline(index).BBox())
        sides["below"] |= box[2] < strip_box[2]
        sides["above"] |= box[3] > strip_box[3]
    if not all(sides.values()):
        problems.append(f"L4 GND fill on both sides of the strip ({sides})")
    if back_fill.OutlineCount() and back_fill.Collide(strip.Outline()):
        inside = pcbnew.SHAPE_POLY_SET(back_fill)
        inside.BooleanIntersection(strip.Outline())
        if inside.Area() / 1e12 > 0.01:
            problems.append(f"L4 GND fill inside the copper-free strip ({inside.Area() / 1e12:.2f} mm^2)")
    report.check(not problems, f"outer fills: L1 GND only at the crystal guards and in the power area; L4 GND both sides "
                               f"of the copper-free strip, none in it (problems: {problems or 'none'})")


def hole_names(board):
    """[(pad, signal, side, row, document point)] for the side holes of the module footprint (rail holes aside)."""
    module = next(footprint for footprint in board.GetFootprints()
                  if str(footprint.GetReference()) == design_sources.MODULE_HOLES_REFERENCE)
    names = []
    for pad in module.Pads():
        number = str(pad.GetNumber())
        if number[:2] in ("L-", "R-") and str(pad.GetNetname()):
            names.append((number, str(pad.GetNetname()), number[0], number.split("-")[1], pad_center(pad)))
    return names


def name_text_for(texts, signal, point):
    """The silkscreen text naming signal beside a hole at point (on one line or split over two): same side of the board,
    within reach of its row, inboard of the inner holes."""
    for _, value, box in texts:
        centre_y = (box[2] + box[3]) / 2
        if value.replace(" ", "") == signal and abs(centre_y - point[1]) <= NAME_ROW_REACH and (box[0] + box[1]) * point[0] > 0 \
                and max(abs(box[0]), abs(box[1])) < abs(point[0]):
            return box
    return None


def check_silkscreen(board, netlist, report):
    """Task 10 Step 1: the module name and version; the rail-end names; RAIL GND; the USB-only note; the 3V3 output note
    on the bottom [user, 2026-12-11]; the VREF+ resistor's note; RESET and BOOT0 at the buttons; every hole's name on
    the bottom beside it (the owner's question 7 answer: the name nearer the holes is the inner row's), and on the top
    where it fits (reported); the MCU's pin-1 mark; no silkscreen on a pad or a hole; all silkscreen inside the board
    outline (a text past the edge prints on the panel or is cut) [Task 11 ruling]; every text within the fab's height
    and line limits; every reference designator on F.Fab."""
    import pcbnew
    rules = design_sources.read_fabrication_rules()
    minimum_height = float(rules[(design_sources.FABRICATION_LIMIT, "silkscreen text height")])
    minimum_line = float(rules[(design_sources.FABRICATION_LIMIT, "silkscreen line width")])
    texts = silk_texts(board)
    values = [value for _, value, _ in texts]
    version = design_sources.KICAD_DIRECTORY.parent.name
    rows = connections_by_designator()

    def designator_for(prefix):
        return next(designator for designator, row in rows.items() if row["Function"].startswith(prefix))

    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    missing = []
    if not any(design_sources.PROJECT_NAME in value and version in value for value in values):
        missing.append(f"{design_sources.PROJECT_NAME} {version}")
    for wanted in ("in line", "half pitch", "RAIL GND", USB_ONLY_TEXT):
        if wanted not in values:
            missing.append(wanted)
    output_note = normalised(OUTPUT_ONLY_NOTE)
    if output_note not in [value for _, value, _ in silk_texts(board, pcbnew.B_SilkS)]:
        missing.append(f"'{output_note}' on the bottom")
    reference_resistor = designator_for("Link from VDDA to MCU VREF+")
    resistor_centre = footprint_center(footprints[reference_resistor])
    if not any(reference_resistor in value and "VREF+" in value and "remove" in value.lower()
               and math.dist(resistor_centre, ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)) <= NOTE_REACH
               for _, value, box in texts):
        missing.append(f"the {reference_resistor} (VREF+ link) note within {NOTE_REACH} mm")
    for name, prefix in (("RESET", "RESET button"), ("BOOT0", "BOOT0 button")):
        button = courtyard_box(footprints[designator_for(prefix)])
        if not any(value == name and box_gap(box, button) <= BUTTON_LABEL_REACH for _, value, box in texts):
            missing.append(f"{name} within {BUTTON_LABEL_REACH} mm of its button")
    microcontroller = footprints[design_sources.microcontroller_designator()]
    pin_one = pad_center(next(pad for pad in microcontroller.Pads() if str(pad.GetNumber()) == "1"))
    if not any(item.GetLayer() == pcbnew.F_SilkS and item.GetClass() == "PCB_SHAPE"
               and math.dist(pin_one, document_point_of(item.GetBoundingBox().GetCenter())) <= PIN_ONE_REACH
               for _, item in silk_items(board)):
        missing.append(f"a pin-1 mark within {PIN_ONE_REACH} mm of the MCU's pin 1")
    # hole names: all on the bottom, the nearer name the inner row's; the top where it fits
    holes = hole_names(board)
    bottom = silk_texts(board, pcbnew.B_SilkS)
    top = silk_texts(board, pcbnew.F_SilkS)
    unnamed, misordered, found = [], [], {}
    for number, signal, side, row, point in holes:
        box = name_text_for(bottom, signal, point)
        if box is None:
            unnamed.append(number)
        found[number] = box
    for number, signal, side, row, point in holes:
        if row == "inner":
            outer = number.replace("-inner-", "-outer-")
            if found.get(number) and found.get(outer) and \
                    min(abs(abs(found[number][0]) - abs(point[0])), abs(abs(found[number][1]) - abs(point[0]))) > \
                    min(abs(abs(found[outer][0]) - abs(point[0])), abs(abs(found[outer][1]) - abs(point[0]))):
                misordered.append(number)
    if unnamed or misordered:
        missing.append(f"bottom hole names: {len(unnamed)} unnamed {unnamed[:6]}, outer name nearer the holes at "
                       f"{misordered[:6]}")
    on_top = sum(1 for number, signal, side, row, point in holes if name_text_for(top, signal, point) is not None)
    report.info(f"hole names on the top silkscreen, where they fit (owner's question 7): {on_top} of {len(holes)}")
    report.check(not missing, f"silkscreen holds the module name and version, the rail-end names, RAIL GND, "
                              f"'{USB_ONLY_TEXT}', '{output_note}' on the bottom, the {reference_resistor} note, RESET "
                              f"and BOOT0, all {len(holes)} hole names on the bottom, the pin-1 mark "
                              f"(missing: {missing or 'none'})")
    # nothing on a pad or a hole; text sizes
    pads = [(str(footprint.GetReference()), pad) for footprint in board.GetFootprints() for pad in footprint.Pads()]
    pad_boxes = [(owner, pad, document_box(pad.GetBoundingBox())) for owner, pad in pads]
    on_pads, small = [], []
    for owner, item in silk_items(board):
        copper = pcbnew.F_Cu if item.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Cu
        mask = pcbnew.F_Mask if copper == pcbnew.F_Cu else pcbnew.B_Mask
        box = document_box(item.GetBoundingBox())
        shape = None
        for pad_owner, pad, pad_box in pad_boxes:
            if not (pad.IsOnLayer(copper) and pad.IsOnLayer(mask)) or not boxes_overlap(box, pad_box):
                continue
            shape = shape or item.GetEffectiveShape(item.GetLayer())
            if pad.GetEffectiveShape(copper).Collide(shape):
                on_pads.append(f"{owner} {item.GetClass()} '{normalised(item.GetText()) if hasattr(item, 'GetText') else ''}'"
                               f" on {pad_owner}.{pad.GetNumber()}")
                break
        if item.GetClass() in ("PCB_TEXT", "PCB_FIELD") and (
                millimeters(item.GetTextHeight()) < minimum_height - TOLERANCE_MILLIMETERS
                or millimeters(item.GetTextThickness()) < minimum_line - TOLERANCE_MILLIMETERS):
            small.append(f"{owner} '{normalised(item.GetText())}'")
    report.check(not on_pads, f"no silkscreen on a pad or a hole ({len(on_pads)}: {on_pads[:5] or 'none'})")
    edge = document_box(board.GetBoardEdgesBoundingBox())
    off_board = []
    for owner, item in silk_items(board):
        box = document_box(item.GetBoundingBox())
        if box[0] < edge[0] or box[1] > edge[1] or box[2] < edge[2] or box[3] > edge[3]:
            off_board.append(f"{owner} '{normalised(item.GetText()) if hasattr(item, 'GetText') else item.GetClass()}'")
    report.check(not off_board, f"all silkscreen inside the board outline ({len(off_board)} outside: "
                                f"{off_board[:5] or 'none'})")
    report.check(not small, f"every silkscreen text at least {minimum_height} mm tall with {minimum_line} mm lines "
                            f"({len(small)} under: {small[:5] or 'none'})")
    no_fabrication = [designator for designator, footprint in footprints.items() if not any(
        item.GetClass() in ("PCB_TEXT", "PCB_FIELD") and item.GetLayer() == pcbnew.F_Fab
        and str(item.GetText()) in ("${REFERENCE}", designator)
        for item in list(footprint.GraphicalItems()) + list(footprint.GetFields()))]
    report.check(not no_fabrication, f"every reference designator on F.Fab (missing: {no_fabrication[:8] or 'none'})")


def order_notes():
    """The body of fabrication-notes.md's order-notes section, normalised (empty if the section is missing)."""
    text = (design_sources.KICAD_DIRECTORY / "fabrication-notes.md").read_text(encoding="utf-8")
    if ORDER_NOTES_HEADING not in text:
        return ""
    section = text.split(ORDER_NOTES_HEADING, 1)[1]
    return normalised(section.split("\n## ", 1)[0])


def check_order_notes(board, netlist, report):
    """Task 10 Step 6: fabrication-notes.md's order notes, also as text on User.Comments."""
    import pcbnew
    notes = order_notes()
    comments = [normalised(item.GetText()) for item in board.GetDrawings()
                if item.GetLayer() == pcbnew.Cmts_User and item.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX")]
    report.check(bool(notes) and any(notes in comment for comment in comments),
                 f"fabrication-notes.md has '{ORDER_NOTES_HEADING}' ({bool(notes)}) and User.Comments carries its text "
                 f"({len(comments)} comment texts)")


FINISHED_CHECKS = [check_finished_routing, check_flat_bottom, check_outer_fills, check_silkscreen, check_order_notes,
                   check_tented_vias, check_track_bends, check_inductor_gaps, check_shell_leg_spacing,
                   check_enable_spacing]


def check_finished(board, netlist, report):
    for check in FINISHED_CHECKS:
        report.run(check.__name__, lambda check=check: check(board, netlist, report))


STAGE_CHECKS = {"created": check_created, "placed": check_placed,
                "critical": check_critical, "finished": check_finished}


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Board assertions per stage.")
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--only", choices=sorted(CRITICAL_CHECKS),
                        help="limit the critical stage to one route_critical.py function")
    parser.add_argument("--board", type=pathlib.Path, default=BOARD_PATH)
    options = parser.parse_args(arguments)
    global ONLY
    ONLY = options.only
    report = design_sources.CheckReport()
    if not options.board.is_file():
        report.check(False, f"board not found: {options.board}")
        return report.finish()
    import pcbnew
    board = pcbnew.LoadBoard(str(options.board))
    netlist = check_netlist.export_netlist(SCHEMATIC_PATH)
    for stage in STAGES[:STAGES.index(options.stage) + 1]:
        report.run(f"stage {stage}", lambda stage=stage: STAGE_CHECKS[stage](board, netlist, report))
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
