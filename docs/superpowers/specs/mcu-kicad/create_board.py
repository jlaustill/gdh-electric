#!/usr/bin/python3
"""Create the mcu-stm32h725 v0.0.1 board: layers, rules, net classes, outline, the module holes, and every footprint
linked to its symbol, with its pad nets. Parts are parked outside the outline; Task 8's place_components.py places them.

Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B create_board.py [--overwrite] [--output BOARD.kicad_pcb]

It refuses to replace a board that holds tracks unless --overwrite is given. Sources: the schematic (through a
kicad-cli netlist export), fabrication-rules.csv, parts.csv, fit-test.scad (board size). The project file beside the
board is rewritten with the board settings. Needs KiCad 9.0.9's pcbnew module (/usr/bin/python3) and kicad-cli.
"""
import argparse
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
CREATED_GROUP = "stage:created"
OUTLINE_LINE_WIDTH = 0.1
# fabrication-notes.md "Assembly" (Task 6): three board fiducials from KiCad's bundled library; Task 8 places them.
FIDUCIAL_LIBRARY = "Fiducial"
FIDUCIAL_NAME = "Fiducial_1mm_Mask2mm"
FIDUCIAL_COUNT = 3
FIDUCIAL_REFERENCE_PREFIX = "FID"
# Parking rows below the outline, left to right, wrapped at the row width.
PARKING_MARGIN = 10.0
PARKING_GAP = 2.0
PARKING_ROW_WIDTH = 160.0
GROUND_NET = "GND"
NO_VALUE_FLAGS = {"exclude_from_bom", "dnp"}
# fabrication-rules.csv rule name -> BOARD_DESIGN_SETTINGS member (check_board.py holds its own copy).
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
# The netlist fields a footprint does not take as fields of its own.
SKIPPED_FIELDS = {"Reference", "Value", "Footprint"}


def from_millimeters(value):
    import pcbnew
    return pcbnew.FromMM(value)


def point(x, y):
    import pcbnew
    return pcbnew.VECTOR2I(from_millimeters(x), from_millimeters(y))


def export_netlist(scratch):
    path = pathlib.Path(scratch) / "create-board.net"
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", str(path), str(SCHEMATIC_PATH)],
                   check=True, capture_output=True)
    return check_netlist.read_netlist(path)


def board_holds_tracks(path):
    import pcbnew
    return path.is_file() and len(pcbnew.LoadBoard(str(path)).GetTracks()) > 0


def load_footprint(identifier):
    import pcbnew
    library, name = design_sources.split_library_identifier(identifier)
    footprint = pcbnew.FootprintLoad(str(design_sources.footprint_path(identifier).parent), name)
    if footprint is None:
        raise SystemExit(f"footprint {identifier} not found")
    footprint.SetFPID(pcbnew.LIB_ID(library, name))
    return footprint


def apply_layers_and_rules(board, rules):
    import pcbnew
    settings = board.GetDesignSettings()
    board.SetCopperLayerCount(4)
    for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu):
        board.SetLayerType(layer, pcbnew.LT_POWER)  # the autorouter leaves power layers alone

    def design(rule):
        return rules[(design_sources.DESIGN_VALUE, rule)]

    settings.SetBoardThickness(from_millimeters(float(design("board thickness"))))
    for rule, member in MINIMUM_RULE_SETTINGS.items():
        setattr(settings, member, from_millimeters(float(design(rule))))
    net_settings = settings.m_NetSettings
    via_drill, via_diameter = float(design("default via drill")), float(design("default via diameter"))
    for name, values in design_sources.net_classes(rules).items():
        if name == design_sources.DEFAULT_NET_CLASS:
            netclass = net_settings.GetDefaultNetclass()  # KiCad's "Default" is fabrication-rules.csv's Signal
        else:
            netclass = pcbnew.NETCLASS(name)
        netclass.SetTrackWidth(from_millimeters(values["track width"]))
        netclass.SetClearance(from_millimeters(values["clearance"]))
        netclass.SetViaDrill(from_millimeters(via_drill))
        netclass.SetViaDiameter(from_millimeters(via_diameter))
        if name == "USB pair":
            netclass.SetDiffPairWidth(from_millimeters(values["track width"]))
            netclass.SetDiffPairGap(from_millimeters(float(design("USB pair gap"))))
        if name != design_sources.DEFAULT_NET_CLASS:
            net_settings.SetNetclass(name, netclass)
            for net in values["nets"]:
                net_settings.SetNetclassPatternAssignment(net, name)
    center = point(*design_sources.BOARD_CENTER_MILLIMETERS)
    settings.SetGridOrigin(center)
    settings.SetAuxOrigin(center)


def add_outline(board, variables, group):
    import pcbnew
    left, top = design_sources.kicad_position(-variables["board_width"] / 2, variables["board_length"] / 2)
    right, bottom = design_sources.kicad_position(variables["board_width"] / 2, -variables["board_length"] / 2)
    outline = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    outline.SetLayer(pcbnew.Edge_Cuts)
    outline.SetStart(point(left, top))
    outline.SetEnd(point(right, bottom))
    outline.SetWidth(from_millimeters(OUTLINE_LINE_WIDTH))
    board.Add(outline)
    group.AddItem(outline)
    return left, top, right, bottom


def add_nets(board, netlist):
    import pcbnew
    nets = {}
    for name in sorted(netlist["nets"]):
        net = pcbnew.NETINFO_ITEM(board, name)
        board.Add(net)
        nets[name] = net
    return nets


def add_footprints(board, netlist, nets):
    """One footprint per netlist component, linked to its symbol's first unit, with the netlist's pad nets."""
    import pcbnew
    pad_nets = {(node["reference"], node["pin"]): name for name, nodes in netlist["nets"].items() for node in nodes}
    footprints = []
    for reference in sorted(netlist["components"], key=lambda item: (item.rstrip("0123456789"),
                                                                     int(item[len(item.rstrip("0123456789")):] or 0))):
        component = netlist["components"][reference]
        footprint = load_footprint(component["footprint"])
        footprint.SetReference(reference)
        footprint.SetValue(component["value"])
        for name, value in component["fields"].items():
            if name not in SKIPPED_FIELDS:
                footprint.SetField(name, value)
                field = footprint.GetFieldByName(name)
                field.SetVisible(False)        # a new field is visible on F.Silkscreen at the origin: keep it off
                field.SetLayer(pcbnew.F_Fab)   # the print, as KiCad's own update from the schematic does
        footprint.SetPath(pcbnew.KIID_PATH(component["sheet path"].rstrip("/") + "/" + component["unit uuids"][0]))
        footprint.SetExcludedFromBOM("exclude_from_bom" in component["flags"])
        footprint.SetDNP("dnp" in component["flags"])
        for pad in footprint.Pads():
            net = pad_nets.get((reference, str(pad.GetNumber())))
            if net is not None:
                pad.SetNet(nets[net])
        board.Add(footprint)
        footprints.append(footprint)
    return footprints


def add_fiducials(board):
    fiducials = []
    for index in range(1, FIDUCIAL_COUNT + 1):
        footprint = load_footprint(f"{FIDUCIAL_LIBRARY}:{FIDUCIAL_NAME}")
        footprint.SetReference(f"{FIDUCIAL_REFERENCE_PREFIX}{index}")
        footprint.SetValue("Fiducial")
        footprint.SetBoardOnly(True)
        footprint.SetExcludedFromBOM(True)
        footprint.SetExcludedFromPosFiles(True)
        board.Add(footprint)
        fiducials.append(footprint)
    return fiducials


def place_module_holes(footprint):
    footprint.SetPosition(point(*design_sources.kicad_position(0, 0)))
    footprint.SetOrientationDegrees(0)
    footprint.SetLocked(True)
    footprint.SetExcludedFromBOM(True)       # this instance only: a carrier places the same footprint as a real part
    footprint.SetExcludedFromPosFiles(True)


def park(footprints, left, top):
    """Rows of parts from (left, top) downwards, so the outline stays empty until placement."""
    cursor_x, cursor_y, row_height = left, top, 0.0
    for footprint in footprints:
        footprint.SetPosition(point(0, 0))
        box = footprint.GetBoundingBox()
        width, height = box.GetWidth() / 1e6, box.GetHeight() / 1e6
        if cursor_x > left and cursor_x + width > left + PARKING_ROW_WIDTH:
            cursor_x, cursor_y, row_height = left, cursor_y + row_height + PARKING_GAP, 0.0
        footprint.SetPosition(point(cursor_x - box.GetLeft() / 1e6, cursor_y - box.GetTop() / 1e6))
        cursor_x += width + PARKING_GAP
        row_height = max(row_height, height)


def add_ground_plane(board, nets, corners, rules, group):
    import pcbnew
    left, top, right, bottom = corners
    zone = pcbnew.ZONE(board)
    zone.SetLayer(pcbnew.In1_Cu)
    zone.SetNet(nets[GROUND_NET])
    zone.SetLocalClearance(from_millimeters(float(rules[(design_sources.DESIGN_VALUE, "clearance")])))
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in ((left, top), (right, top), (right, bottom), (left, bottom)):
        outline.Append(from_millimeters(x), from_millimeters(y))
    board.Add(zone)
    group.AddItem(zone)


def create(path):
    import pcbnew
    rules = design_sources.read_fabrication_rules()
    variables, _ = generate_module_footprint.read_scad(generate_module_footprint.SCAD_PATH.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="gdh-create-board-") as scratch:
        netlist = export_netlist(scratch)
    path.parent.mkdir(parents=True, exist_ok=True)
    board = pcbnew.NewBoard(str(path))
    apply_layers_and_rules(board, rules)
    group = pcbnew.PCB_GROUP(board)
    group.SetName(CREATED_GROUP)
    board.Add(group)
    corners = add_outline(board, variables, group)
    nets = add_nets(board, netlist)
    footprints = add_footprints(board, netlist, nets)
    module = [footprint for footprint in footprints
              if str(footprint.GetReference()) == design_sources.MODULE_HOLES_REFERENCE]
    if len(module) != 1:
        raise SystemExit(f"expected one {design_sources.MODULE_HOLES_REFERENCE} in the netlist, found {len(module)}")
    place_module_holes(module[0])
    parked = [footprint for footprint in footprints if footprint is not module[0]] + add_fiducials(board)
    park(parked, corners[0], corners[3] + PARKING_MARGIN)
    add_ground_plane(board, nets, corners, rules, group)
    board.SynchronizeNetsAndNetClasses(True)
    if not pcbnew.SaveBoard(str(path), board):
        raise SystemExit(f"could not save {path}")
    local_settings = path.with_suffix(".kicad_prl")  # per-user view state, written by SaveBoard; not a design file
    if local_settings.exists():
        local_settings.unlink()
    print(f"wrote {path}: {len(footprints)} footprints ({len(parked) - FIDUCIAL_COUNT} parked), "
          f"{FIDUCIAL_COUNT} fiducials, {len(nets)} nets")


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Create the mcu-stm32h725 v0.0.1 board.")
    parser.add_argument("--overwrite", action="store_true", help="replace a board that already holds tracks")
    parser.add_argument("--output", type=pathlib.Path, default=BOARD_PATH, help="board file (default: %(default)s)")
    options = parser.parse_args(arguments)
    if board_holds_tracks(options.output) and not options.overwrite:
        raise SystemExit(f"{options.output} holds tracks; pass --overwrite to replace it")
    create(options.output.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
