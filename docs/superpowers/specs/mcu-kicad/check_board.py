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
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402  (also puts ../mcu-footprint on sys.path)
import check_netlist  # noqa: E402
import generate_module_footprint  # noqa: E402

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
        wanted_path = component["sheet path"].rstrip("/") + "/" + component["unit uuids"][0]
        if footprint.GetPath().AsString() != wanted_path:
            problems.append(f"{reference}: path {footprint.GetPath().AsString()} (symbol {wanted_path})")
    strangers = sorted(set(footprint_counts) - set(netlist["components"]))
    report.check(not problems and not strangers,
                 f"every one of the {len(netlist['components'])} netlist components has one footprint, with the "
                 f"parts.csv footprint and the path of its symbol's first unit; no other footprint but board-only ones "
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
UNIT_PREFIXES = {"p": 1e-12, "n": 1e-9, "µ": 1e-6, "u": 1e-6, "m": 1e-3}


def capacitance(value):
    """Farads from a BOM Name such as 100nF, 2.2µF or 220pF."""
    found = re.fullmatch(r"([\d.]+)([pnµum]?)F", value.strip())
    if found is None:
        raise ValueError(f"not a capacitance: {value!r}")
    return float(found.group(1)) * UNIT_PREFIXES.get(found.group(2), 1.0)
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
    import pcbnew
    courtyard = footprint.GetCourtyard(pcbnew.F_CrtYd)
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

    # capacitors "at the pin": a pad within AT_PIN_REACH of the pin's pad, centre to centre
    at_pin, far = {}, []
    names = design_sources.read_designator_parts()
    for designator, (pin_name, pin_number) in design_sources.at_pin_capacitors().items():
        pin_pad = next(pad for pad in mcu.Pads() if str(pad.GetNumber()) == pin_number)
        distance = nearest_pad_distance(footprints[designator].Pads(), [pin_pad])
        reach = BULK_AT_PIN_REACH if capacitance(names[designator]["Name"]) >= 1e-6 else AT_PIN_REACH
        at_pin[designator] = distance
        report.info(f"at the pin: {designator} ({names[designator]['Name']}) to {microcontroller} pin {pin_number} "
                    f"({pin_name}) {distance:.2f} mm (reach {reach})")
        if distance > reach + TOLERANCE_MILLIMETERS:
            far.append(f"{designator} {distance:.2f}")
    report.check(at_pin and not far, f"each of the {len(at_pin)} capacitors blocks doc §4 places at the pin has a pad "
                                     f"within {AT_PIN_REACH} mm of its pin's pad, {BULK_AT_PIN_REACH} mm from 1 uF up "
                                     f"(farther: {far or 'none'})")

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


def stage_not_written(name, task):
    def check(board, netlist, report):
        report.check(False, f"stage {name}: assertions not written yet (KiCad plan Task {task})")
    return check


STAGE_CHECKS = {"created": check_created, "placed": check_placed,
                "critical": stage_not_written("critical", 9), "finished": stage_not_written("finished", 10)}


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Board assertions per stage.")
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--only", help="limit the critical stage to one route_critical.py function")
    parser.add_argument("--board", type=pathlib.Path, default=BOARD_PATH)
    options = parser.parse_args(arguments)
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
