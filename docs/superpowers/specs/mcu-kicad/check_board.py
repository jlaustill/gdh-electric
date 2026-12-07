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
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402  (also puts ../mcu-footprint on sys.path)
import check_netlist  # noqa: E402
import generate_module_footprint  # noqa: E402

BOARD_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_pcb")
SCHEMATIC_PATH = design_sources.KICAD_DIRECTORY / (design_sources.PROJECT_NAME + ".kicad_sch")
STAGES = ("created", "placed", "critical", "finished")
TOLERANCE_MILLIMETERS = 0.0005
KICAD_DEFAULT_NET_CLASS = "Default"  # KiCad's fixed name for the default class; fabrication-rules.csv calls it Signal
# Owner decision recorded in fabrication-notes.md "Assembly" (Task 6): three board fiducials for PCBWay's assembly.
FIDUCIAL_FOOTPRINT = "Fiducial:Fiducial_1mm_Mask2mm"
FIDUCIAL_COUNT = 3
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


def millimeters(value):
    return round(value / 1e6, 6)


def close(first, second, tolerance=TOLERANCE_MILLIMETERS):
    return abs(first - second) <= tolerance


def export_netlist(scratch):
    path = pathlib.Path(scratch) / "board-check.net"
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", str(path), str(SCHEMATIC_PATH)],
                   check=True, capture_output=True)
    return check_netlist.read_netlist(path)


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

    # fiducials (fabrication-notes.md "Assembly")
    fiducials = [footprint for footprint in board.GetFootprints() if footprint.IsBoardOnly()]
    report.check(len(fiducials) == FIDUCIAL_COUNT
                 and all(footprint_identifier(footprint) == FIDUCIAL_FOOTPRINT and footprint.IsExcludedFromBOM()
                         and footprint.IsExcludedFromPosFiles() for footprint in fiducials),
                 f"{FIDUCIAL_COUNT} board-only {FIDUCIAL_FOOTPRINT} fiducials, excluded from the BOM and from position "
                 f"files ({[(str(f.GetReference()), footprint_identifier(f)) for f in fiducials]})")

    # the ground plane on the first inner layer
    zones = [zone for zone in board.Zones() if zone.GetLayer() == pcbnew.In1_Cu]
    plane_ok = False
    if len(zones) == 1 and str(zones[0].GetNetname()) == "GND":
        box = zones[0].GetBoundingBox()
        plane_ok = (close(millimeters(box.GetWidth()), variables["board_width"])
                    and close(millimeters(box.GetHeight()), variables["board_length"])
                    and close(millimeters(box.GetCenter().x), center_x) and close(millimeters(box.GetCenter().y), center_y))
    report.check(plane_ok, f"one GND zone on In1.Cu covering the whole outline ({len(zones)} zones on In1.Cu)")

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


def stage_not_written(name, task):
    def check(board, netlist, report):
        report.check(False, f"stage {name}: assertions not written yet (KiCad plan Task {task})")
    return check


STAGE_CHECKS = {"created": check_created, "placed": stage_not_written("placed", 8),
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
    with tempfile.TemporaryDirectory(prefix="gdh-board-check-") as scratch:
        netlist = export_netlist(scratch)
    for stage in STAGES[:STAGES.index(options.stage) + 1]:
        report.run(f"stage {stage}", lambda stage=stage: STAGE_CHECKS[stage](board, netlist, report))
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
