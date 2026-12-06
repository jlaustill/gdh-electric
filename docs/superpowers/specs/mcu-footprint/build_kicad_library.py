#!/usr/bin/env python3
"""Provenance record: how the mcu-stm32h725 v0.0.1 KiCad libraries were built (Task 7b, 2026-12-06).

The files in modules/mcu-stm32h725/v0.0.1/kicad/ are the source of truth from now on. Edit them in KiCad. This
script documents where every part came from and reproduces the first version byte for byte. Do not re-run it
over hand edits: by default it writes into a new temporary directory, and it refuses to write over existing
outputs unless --overwrite is given.

What it makes, from BOM.csv and the KiCad 9.0.9 bundled libraries:
- gdh-mcu-stm32h725.kicad_sym: KiCad symbols copied (flattened, renamed, fields set from BOM.csv) and symbols
  drawn from datasheet pin tables, then normalized by `kicad-cli sym upgrade`;
- gdh-mcu-stm32h725.pretty/: KiCad footprints copied byte for byte, and footprints built from the manufacturers'
  land patterns (written directly, without UUIDs, so the output is reproducible);
- parts.csv, sym-lib-table, fp-lib-table.
generate_module_footprint.py (beside this script) adds the module-holes footprint and symbol. NOTICE.md is
written by hand. check_kicad_library.py checks the result.

Usage:
    python3 -I build_kicad_library.py [--output-directory DIR] [--staging-directory DIR] [--overwrite]

Needs kicad-cli and the KiCad 9.0.9 libraries (KICAD9_SYMBOL_DIR / KICAD9_FOOTPRINT_DIR, default
/usr/share/kicad/symbols and /usr/share/kicad/footprints). Stdlib only.
"""

import argparse
import copy
import csv
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True  # leave no __pycache__ beside the committed scripts
SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIRECTORY))  # `python3 -I` leaves the script's own directory off sys.path

import s_expression  # noqa: E402
from s_expression import Quoted  # noqa: E402
import kicad_footprint_tools as tools  # noqa: E402

REPOSITORY = SCRIPT_DIRECTORY.parents[3]
MODULE_VERSION = REPOSITORY / "modules" / "mcu-stm32h725" / "v0.0.1"
KICAD_DIRECTORY = MODULE_VERSION / "kicad"
LIBRARY_NAME = "gdh-mcu-stm32h725"
BUNDLED_SYMBOLS = pathlib.Path(os.environ.get("KICAD9_SYMBOL_DIR", "/usr/share/kicad/symbols"))
BUNDLED_FOOTPRINTS = pathlib.Path(os.environ.get("KICAD9_FOOTPRINT_DIR", "/usr/share/kicad/footprints"))
GENERATOR = SCRIPT_DIRECTORY / "generate_module_footprint.py"
SYMBOL_FORMAT_VERSION = "20241209"
MODULE_SYMBOL_NAME = "GDH_MCU_STM32H725_Module"
MOLEX_DRAWING_URL = "https://docs.rs-online.com/a707/A700000014532055.pdf"
# The module's KiCad project is the kicad/ folder, so ${KIPRJMOD}/.. is modules/mcu-stm32h725/v0.0.1/, the folder
# BOM.csv's Datasheet column is relative to.
PROJECT_DATASHEET_PREFIX = "${KIPRJMOD}/../"
OUTPUT_NAMES = [LIBRARY_NAME + ".kicad_sym", LIBRARY_NAME + ".pretty", "parts.csv", "sym-lib-table", "fp-lib-table"]


# ---------------------------------------------------------------- BOM

def read_bill_of_materials():
    rows = {}
    with open(MODULE_VERSION / "BOM.csv", encoding="utf-8") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            rows[row["ID"]] = row
    return rows


# ---------------------------------------------------------------- symbol helpers

_library_cache = {}


def bundled_symbol_table(library):
    if library not in _library_cache:
        tree = s_expression.parse((BUNDLED_SYMBOLS / (library + ".kicad_sym")).read_text())
        _library_cache[library] = {node[1]: node for node in s_expression.children(tree, "symbol")}
    return _library_cache[library]


def flatten_bundled_symbol(library, name):
    """A standalone copy of a bundled symbol, with any `extends` parent merged in."""
    table = bundled_symbol_table(library)
    symbol = copy.deepcopy(table[name])
    parent_reference = s_expression.child(symbol, "extends")
    if parent_reference is None:
        return symbol
    parent = flatten_bundled_symbol(library, parent_reference[1])
    parent = rename_symbol(parent, name)
    derived_properties = {node[1]: node for node in s_expression.children(symbol, "property")}
    merged = []
    for item in parent:
        if isinstance(item, list) and item and item[0] == "property" and item[1] in derived_properties:
            merged.append(derived_properties.pop(item[1]))
        else:
            merged.append(item)
    # derived-only properties go after the last property
    last_property_index = max(index for index, item in enumerate(merged)
                              if isinstance(item, list) and item and item[0] == "property")
    for offset, node in enumerate(derived_properties.values()):
        merged.insert(last_property_index + 1 + offset, node)
    return merged


def rename_symbol(symbol, new_name):
    old_name = symbol[1]
    symbol = copy.deepcopy(symbol)
    symbol[1] = Quoted(new_name)
    for unit in s_expression.children(symbol, "symbol"):
        suffix = unit[1][len(old_name):]
        if not unit[1].startswith(old_name):
            raise SystemExit(f"unit {unit[1]} does not start with {old_name}")
        unit[1] = Quoted(new_name + suffix)
    return symbol


def symbol_property_node(name, value, x=0, y=0, hidden=True, justify=None):
    effects = ["effects", ["font", ["size", 1.27, 1.27]]]
    if justify:
        effects.append(["justify", justify])
    if hidden:
        effects.append(["hide", "yes"])
    return ["property", Quoted(name), Quoted(value), ["at", tools.number(x), tools.number(y), 0], effects]


def set_symbol_property(symbol, name, value, hidden=True):
    for node in s_expression.children(symbol, "property"):
        if node[1] == name:
            node[2] = Quoted(value)
            return
    last_property_index = max(index for index, item in enumerate(symbol)
                              if isinstance(item, list) and item and item[0] == "property")
    symbol.insert(last_property_index + 1, symbol_property_node(name, value, hidden=hidden))


def remove_symbol_property(symbol, name):
    symbol[:] = [item for item in symbol
                 if not (isinstance(item, list) and item and item[0] == "property" and item[1] == name)]


def all_pins(symbol):
    found = []

    def walk(node):
        for item in node:
            if isinstance(item, list) and item:
                if item[0] == "pin":
                    found.append(item)
                else:
                    walk(item)
    walk(symbol)
    return found


def set_pin(symbol, pin_number, name=None, electrical_type=None, new_number=None):
    matched = False
    for pin in all_pins(symbol):
        if s_expression.child(pin, "number")[1] == pin_number:
            if name is not None:
                s_expression.child(pin, "name")[1] = Quoted(name)
            if electrical_type is not None:
                pin[1] = electrical_type
            if new_number is not None:
                s_expression.child(pin, "number")[1] = Quoted(new_number)
            matched = True
    if not matched:
        raise SystemExit(f"{symbol[1]}: no pin {pin_number}")


def project_datasheet_link(bom_datasheet):
    """BOM.csv's datasheets/<file>.pdf as a link KiCad resolves from the kicad/ project folder."""
    return PROJECT_DATASHEET_PREFIX + bom_datasheet


def apply_part_fields(symbol, part):
    """Value, Footprint, Datasheet, Manufacturer, Manufacturer Part, LCSC and a Description."""
    set_symbol_property(symbol, "Value", part["value"], hidden=False)
    set_symbol_property(symbol, "Footprint", f"{LIBRARY_NAME}:{part['footprint']}")
    set_symbol_property(symbol, "Datasheet", part["datasheet"])
    set_symbol_property(symbol, "Description", part["description"])
    set_symbol_property(symbol, "Manufacturer", part["manufacturer"])
    set_symbol_property(symbol, "Manufacturer Part", part["manufacturer_part"])
    set_symbol_property(symbol, "LCSC", part["lcsc"])


def text_effects(size=1.27):
    return ["effects", ["font", ["size", size, size]]]


def pin_node(electrical_type, x, y, angle, pin_name, pin_number, length=2.54, hidden=False):
    node = ["pin", electrical_type, "line", ["at", tools.number(x), tools.number(y), angle],
            ["length", tools.number(length)]]
    if hidden:
        node.append(["hide", "yes"])
    node.append(["name", Quoted(pin_name), text_effects()])
    node.append(["number", Quoted(pin_number), text_effects()])
    return node


def box_symbol(name, reference, left_pins, right_pins, bottom_pins=(), top_pins=(), width=20.32):
    """A rectangle symbol. Each pin list holds (number, name, electrical type); a None entry leaves a gap."""
    rows = max(len(left_pins), len(right_pins), 1)
    height = (rows + 1) * 2.54
    top = height / 2
    top = round(top / 1.27) * 1.27
    half_width = width / 2
    graphics = [["rectangle", ["start", tools.number(-half_width), tools.number(top)],
                 ["end", tools.number(half_width), tools.number(-top)],
                 ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]]
    pins = []
    for index, entry in enumerate(left_pins):
        if entry:
            pins.append(pin_node(entry[2], -half_width - 2.54, top - 2.54 * (index + 1), 0, entry[1], entry[0]))
    for index, entry in enumerate(right_pins):
        if entry:
            pins.append(pin_node(entry[2], half_width + 2.54, top - 2.54 * (index + 1), 180, entry[1], entry[0]))
    for index, entry in enumerate(bottom_pins):
        if entry:
            x = (index - (len(bottom_pins) - 1) / 2) * 2.54
            pins.append(pin_node(entry[2], x, -top - 2.54, 90, entry[1], entry[0]))
    for index, entry in enumerate(top_pins):
        if entry:
            x = (index - (len(top_pins) - 1) / 2) * 2.54
            pins.append(pin_node(entry[2], x, top + 2.54, 270, entry[1], entry[0]))
    symbol = ["symbol", Quoted(name),
              ["pin_names", ["offset", 1.016]],
              ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
              symbol_property_node("Reference", reference, -half_width, top + 3.81, hidden=False, justify="left"),
              symbol_property_node("Value", name, -half_width, top + 1.27, hidden=False, justify="left"),
              ["symbol", Quoted(name + "_0_1")] + graphics,
              ["symbol", Quoted(name + "_1_1")] + pins,
              ["embedded_fonts", "no"]]
    return symbol


def graphic_symbol(name, library, source_name, reference=None):
    """Copy a bundled symbol's graphics under a new name (fields are replaced later)."""
    symbol = rename_symbol(flatten_bundled_symbol(library, source_name), name)
    if reference:
        set_symbol_property(symbol, "Reference", reference, hidden=False)
    for property_name in ("ki_fp_filters",):
        remove_symbol_property(symbol, property_name)
    return symbol


# ---------------------------------------------------------------- footprints built from datasheets

def tps62903_footprint():
    """TI RYT0009A, from TPS62903-Q1 datasheet SLVSG65A p. 50 (land pattern) and p. 51 (stencil = pads)."""
    name = "Texas_RYT0009A_VQFN-HR-9_2x2.2mm_P0.5mm"
    items = []
    # straight pads: 6X (0.875) x 13X (0.25); columns at x = +-0.7625 (1.525 centre to centre); rows 0.5 pitch
    for pad_number, x, y in (("1", -0.7625, -0.25), ("2", -0.7625, 0.25),
                             ("6", 0.7625, -0.25), ("5", 0.7625, 0.25)):
        items.append(tools.smd_pad(pad_number, x, y, 0.875, 0.25, corner_ratio=0.2))
    # pad 8: 0.25 x (0.65), centred, top edge at the 2.55 span limit
    items.append(tools.smd_pad("8", 0, -0.95, 0.25, 0.65, corner_ratio=0.2))
    # L-shaped pads 9 and 7 (bar 2X (0.825), leg 4X (0.4) above the bar, leg centres at +-0.5 = 2X (1))
    pad_9 = [(-1.2, -0.875), (-0.625, -0.875), (-0.625, -1.275), (-0.375, -1.275), (-0.375, -0.625),
             (-1.2, -0.625)]
    items.append(tools.custom_pad("9", -0.5, -0.75, 0.25, pad_9))
    items.append(tools.custom_pad("7", 0.5, -0.75, 0.25, [(-x, y) for x, y in pad_9]))
    # L-shaped pads 3 and 4 (bar 0.875 long, which runs 0.05 past the leg; leg below the bar)
    pad_3 = [(-1.2, 0.625), (-0.325, 0.625), (-0.325, 0.875), (-0.375, 0.875), (-0.375, 1.275),
             (-0.625, 1.275), (-0.625, 0.875), (-1.2, 0.875)]
    items.append(tools.custom_pad("3", -0.5, 0.75, 0.25, pad_3))
    items.append(tools.custom_pad("4", 0.5, 0.75, 0.25, [(-x, y) for x, y in pad_3]))
    # body 2.0 (x) by 2.2 (y), datasheet p. 49 (1.9-2.1 by 2.1-2.3)
    items.append(tools.rectangle(-1.0, -1.1, 1.0, 1.1, "F.Fab", tools.FAB_WIDTH))
    items.append(tools.circle(-0.7, -0.25, 0.1, "F.Fab", tools.FAB_WIDTH, filled=True))
    items.append(tools.circle(-1.5, -0.25, 0.1, "F.SilkS", tools.SILK_WIDTH, filled=True))
    courtyard, _, y_extent = tools.courtyard_box(1.2, 1.275)
    items.append(courtyard)
    items.append(tools.text("${REFERENCE}", 0, 0, "F.Fab", 0.4, 0.06))
    description = ("TI RYT0009A VQFN-HR 9 pin, 2.0 x 2.2 mm body, built from the TPS62903-Q1 datasheet "
                   "SLVSG65A land pattern (p. 50) and stencil (p. 51); pin 1 at the left column, second row")
    return tools.footprint(name, description, "VQFN-HR RYT0009A TPS62903", ["smd"], y_extent + 0.8,
                           -(y_extent + 0.8), items)


def tps25940_footprint():
    """TI RVC0020A, from TPS25940-Q1 datasheet SLVSDJ0E p. 49 (land pattern) and p. 50 (stencil)."""
    name = "Texas_RVC0020A_WQFN-20-1EP_3x4mm_P0.5mm_EP1.6x2.6mm_ThermalVias"
    items = []
    for index in range(6):  # pins 1-6 on the left, top to bottom
        items.append(tools.smd_pad(str(1 + index), -1.4, -1.25 + 0.5 * index, 0.6, 0.2))
    for index in range(4):  # pins 7-10 along the bottom, left to right
        items.append(tools.smd_pad(str(7 + index), -0.75 + 0.5 * index, 1.9, 0.2, 0.6))
    for index in range(6):  # pins 11-16 on the right, bottom to top
        items.append(tools.smd_pad(str(11 + index), 1.4, 1.25 - 0.5 * index, 0.6, 0.2))
    for index in range(4):  # pins 17-20 along the top, right to left
        items.append(tools.smd_pad(str(17 + index), 0.75 - 0.5 * index, -1.9, 0.2, 0.6))
    # exposed pad 21: copper and mask 1.6 x 2.6, paste as two 1.47 x 1.15 windows at y = +-0.675 (p. 50)
    items.append(tools.smd_pad("21", 0, 0, 1.6, 2.6, shape="rect", layers=("F.Cu", "F.Mask")))
    for y in (-0.675, 0.675):
        items.append(tools.smd_pad("", 0, y, 1.47, 1.15, shape="rect", layers=("F.Paste",)))
    # six vias, drill 0.2 (p. 49), on a 1 mm grid; tented (no mask layer) so the bottom stays covered
    for x in (-0.5, 0.5):
        for y in (-1.0, 0.0, 1.0):
            items.append(tools.through_hole_pad("21", x, y, 0.5, 0.5, "circle", 0.2,
                                                layers=("*.Cu",), extra=(["property", "pad_prop_heatsink"],)))
    # body 3 x 4, pin-1 chamfer top-left
    items.append(tools.polygon([(-0.75, -2.0), (1.5, -2.0), (1.5, 2.0), (-1.5, 2.0), (-1.5, -1.25)],
                               "F.Fab", tools.FAB_WIDTH))
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            corner_x, corner_y = sign_x * 1.61, sign_y * 2.11
            items.append(tools.line(corner_x, corner_y, sign_x * 1.05, corner_y, "F.SilkS", tools.SILK_WIDTH))
            if not (sign_x < 0 and sign_y < 0):
                items.append(tools.line(corner_x, corner_y, corner_x, sign_y * 1.55, "F.SilkS", tools.SILK_WIDTH))
    items.append(tools.circle(-1.95, -1.25, 0.1, "F.SilkS", tools.SILK_WIDTH, filled=True))
    courtyard, _, y_extent = tools.courtyard_box(1.7, 2.2)
    items.append(courtyard)
    items.append(tools.text("${REFERENCE}", 0, 0, "F.Fab", 0.6, 0.09))
    description = ("TI RVC0020A WQFN 20 pin + exposed pad, 3 x 4 mm, built from the TPS25940-Q1 datasheet "
                   "SLVSDJ0E land pattern (p. 49: 0.6 x 0.2 pads, 2.8/3.8 mm row spacing, EP 1.6 x 2.6, six 0.2 mm "
                   "vias) and stencil (p. 50: two 1.47 x 1.15 EP windows)")
    return tools.footprint(name, description, "WQFN RVC0020A TPS25940", ["smd"], y_extent + 0.8,
                           -(y_extent + 0.8), items)


def usb_c_footprint():
    """Molex 201267-0005 from Molex drawing 2012670005 PSD 000 revision C2 (2025-03-08), sheet 2 layout.

    Origin: centre of the 9.39 x 8.30 product profile. Mating face toward +y. Rear shell slot centres at
    y = -3.16; front slot centres 5.36 further; PCB edge 7.13 from the rear slots (front face overhangs 0.18).
    """
    name = "USB_C_Receptacle_Molex_201267-0005"
    rear_slot_y = -4.15 + 0.99
    front_slot_y = rear_slot_y + 5.36
    board_edge_y = rear_slot_y + 7.13
    row_a_y = rear_slot_y - 0.46 - 0.35
    row_b_y = rear_slot_y + 0.54 + 0.35  # B row top edge 1.00 below the A row's bottom edge
    items = []
    row_a_x = [-3.0, -2.5, -2.0, -1.5, -1.0, -0.5, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
    for index, x in enumerate(row_a_x):
        items.append(tools.smd_pad("A" + str(index + 1), x, row_a_y, 0.30, 0.70, shape="rect"))
    # row B, viewed from the top: B12 at the left, B1 at the right; B1 and B12 are 0.90 wide
    row_b = [("B12", -3.05, 0.90)] + [("B" + str(11 - index), -2.25 + 0.5 * index, 0.30) for index in range(10)]
    row_b.append(("B1", 3.05, 0.90))
    for pad_number, x, width in row_b:
        items.append(tools.smd_pad(pad_number, x, row_b_y, width, 0.70, shape="rect"))
    # shell: 4 plated slots, all one pad number (the shell / ground)
    for sign in (-1, 1):
        items.append(tools.through_hole_pad("SHIELD", sign * 4.32, rear_slot_y, 1.10, 2.10, "oval", 0.60, 1.60))
        # front slot: copper 3.60 long runs 1.25 behind and 0.25 ahead of the 2.10 slot. In KiCad the pad
        # position is the hole and the drill offset moves the copper, so the copper sits 0.50 behind the hole
        items.append(tools.through_hole_pad("SHIELD", sign * 4.62, front_slot_y, 1.10, 3.60, "oval",
                                            0.60, 2.10, drill_offset=(0, -0.50)))
    items.append(tools.rectangle(-4.695, -4.15, 4.695, 4.15, "F.Fab", tools.FAB_WIDTH))
    items.append(tools.line(-5.6, board_edge_y, 5.6, board_edge_y, "F.Fab", tools.FAB_WIDTH))
    items.append(tools.text("PCB edge", 0, board_edge_y - 0.6, "F.Fab", 0.5, 0.08))
    for sign in (-1, 1):
        items.append(tools.line(sign * 4.82, -1.85, sign * 4.82, -0.36, "F.SilkS", tools.SILK_WIDTH))
    items.append(tools.rectangle(-5.42, -4.57, 5.42, 4.40, "F.CrtYd", tools.COURTYARD_WIDTH))
    items.append(tools.text("${REFERENCE}", 0, 0.8, "F.Fab", 1.0, 0.15))
    description = ("Molex 201267-0005 USB Type-C receptacle, top mount, 24 SMD contacts and 4 plated shell slots "
                   "for a 1.60 mm board; built from Molex drawing 2012670005 PSD 000 revision C2 sheet 2 "
                   f"(recommended PCB layout; {MOLEX_DRAWING_URL}). Shell legs reach 2.30 below the seating plane "
                   "(sheet 1): 0.70 below a 1.60 mm board, trim flush. Mating face overhangs the PCB edge by 0.18")
    return tools.footprint(name, description, "USB C Type-C receptacle Molex 201267", ["smd"], 5.2, -5.2, items)


def two_pad_footprint(name, description, tags, pad_width, pad_height, pad_x, body_x, body_y, pad_numbers=("1", "2"),
                      silk=True):
    items = [tools.smd_pad(pad_numbers[0], -pad_x, 0, pad_width, pad_height),
             tools.smd_pad(pad_numbers[1], pad_x, 0, pad_width, pad_height),
             tools.rectangle(-body_x, -body_y, body_x, body_y, "F.Fab", tools.FAB_WIDTH)]
    inner_edge = pad_x - pad_width / 2
    if silk:
        silk_y = max(body_y, pad_height / 2) + 0.12
        for sign in (-1, 1):
            items.append(tools.line(-(inner_edge - 0.2), sign * silk_y, inner_edge - 0.2, sign * silk_y,
                                    "F.SilkS", tools.SILK_WIDTH))
    courtyard, _, y_extent = tools.courtyard_box(max(pad_x + pad_width / 2, body_x), max(pad_height / 2, body_y))
    items.append(courtyard)
    items.append(tools.text("${REFERENCE}", 0, 0, "F.Fab", 0.5, 0.08))
    return tools.footprint(name, description, tags, ["smd"], y_extent + 0.7, -(y_extent + 0.7), items)


def tdk_inductor_footprint():
    # TDK TFM252012ALMA datasheet p. 3 "RECOMMENDED LAND PATTERN": 0.7 | 1.5 | 0.7 by 2.0; body 2.5 x 2.0
    return two_pad_footprint(
        "L_TDK_TFM252012ALMA_2.5x2.0mm",
        "TDK TFM252012ALMA power inductor (EIA 1008, 2.5 x 2.0 x 1.2 mm), land pattern from the TDK datasheet "
        "(pads 0.7 x 2.0, gap 1.5)", "inductor TDK TFM252012", 0.7, 2.0, 1.1, 1.25, 1.0)


def abracon_crystal_footprint():
    # Abracon ABS07AIG datasheet p. 3 "Recommended Land Pattern": 1.0 | 1.55 | 1.0 by 1.8; body 3.2 x 1.5
    return two_pad_footprint(
        "Crystal_SMD_Abracon_ABS07AIG-2Pin_3.2x1.5mm",
        "Abracon ABS07AIG 32.768 kHz crystal, 3.2 x 1.5 mm, land pattern from the Abracon datasheet "
        "(pads 1.0 x 1.8, gap 1.55)", "crystal 32.768kHz Abracon ABS07", 1.0, 1.8, 1.275, 1.6, 0.75)


def ecs_crystal_footprint():
    """ECS ECX-33B2Q: datasheet p. 1 Figure 2 suggested land pattern 1.3 | 1.0 | 1.3 by 1.1 | 0.7 | 1.1."""
    name = "Crystal_SMD_ECS_ECX-33B2Q-4Pin_3.2x2.5mm"
    items = []
    # top view: pad 1 bottom-left, 2 bottom-right, 3 top-right, 4 top-left (datasheet Figure 1)
    for pad_number, x, y in (("1", -1.15, 0.9), ("2", 1.15, 0.9), ("3", 1.15, -0.9), ("4", -1.15, -0.9)):
        items.append(tools.smd_pad(pad_number, x, y, 1.3, 1.1))
    items.append(tools.polygon([(-1.6, -1.25), (1.6, -1.25), (1.6, 1.25), (-1.1, 1.25), (-1.6, 0.75)],
                               "F.Fab", tools.FAB_WIDTH))
    items.append(tools.line(-2.0, 1.65, 2.0, 1.65, "F.SilkS", tools.SILK_WIDTH))
    items.append(tools.line(-2.0, 1.65, -2.0, 0.25, "F.SilkS", tools.SILK_WIDTH))
    items.append(tools.rectangle(-2.13, -1.70, 2.13, 1.78, "F.CrtYd", tools.COURTYARD_WIDTH))
    items.append(tools.text("${REFERENCE}", 0, 0, "F.Fab", 0.6, 0.09))
    description = ("ECS ECX-33B2Q crystal, 3.2 x 2.5 mm, 4 pads (1 and 3 crystal, 2 and 4 ground), land pattern "
                   "from the ECS datasheet Figure 2 (pads 1.3 x 1.1 on 2.3 x 1.8 centres)")
    return tools.footprint(name, description, "crystal ECS ECX-33B2Q 3225", ["smd"], 2.5, -2.5, items)


# ---------------------------------------------------------------- parts

def build_parts(bill):
    """Return (symbols, footprint_sources, parts_rows)."""
    symbols = []
    built_footprints = {}
    copied_footprints = {}
    rows = []

    def part_fields(bom_id, footprint, description, value=None):
        row = bill[bom_id]
        return {"value": value or row["Manufacturer Part"], "footprint": footprint,
                "datasheet": project_datasheet_link(row["Datasheet"]),
                "description": description, "manufacturer": row["Manufacturer"],
                "manufacturer_part": row["Manufacturer Part"],
                "lcsc": row["Supplier Part"] if row["Supplier"] == "LCSC" else ""}

    def add(bom_ids, symbol, fields, footprint_name, source):
        apply_part_fields(symbol, fields)
        symbols.append(symbol)
        for bom_id in bom_ids:
            rows.append([bom_id, bill[bom_id]["Manufacturer Part"], f"{LIBRARY_NAME}:{symbol[1]}",
                         f"{LIBRARY_NAME}:{footprint_name}", source])

    def copy_footprint(library, name):
        copied_footprints[name] = BUNDLED_FOOTPRINTS / (library + ".pretty") / (name + ".kicad_mod")

    # 1 U1 MCU
    symbol = flatten_bundled_symbol("MCU_ST_STM32H7", "STM32H725ZGTx")
    copy_footprint("Package_QFP", "LQFP-144_20x20mm_P0.5mm")
    add(["1"], symbol, part_fields("1", "LQFP-144_20x20mm_P0.5mm",
                                   "STM32H725ZGT3 Arm Cortex-M7 MCU, 1 MB flash, LQFP-144"),
        "LQFP-144_20x20mm_P0.5mm",
        "symbol: KiCad 9.0.9 MCU_ST_STM32H7:STM32H725ZGTx (copied, fields set); footprint: KiCad 9.0.9 "
        "Package_QFP:LQFP-144_20x20mm_P0.5mm (copied unchanged)")

    # 2 U2 TPS62903
    symbol = box_symbol("TPS62903QRYTRQ1", "U",
                        left_pins=[("6", "VIN", "power_in"), ("5", "EN", "input"), None,
                                   ("7", "MODE/S-CONF", "input"), ("8", "SS/TR", "passive"), None],
                        right_pins=[("2", "SW", "power_out"), ("3", "VOS", "input"), None,
                                    ("9", "FB/VSET", "input"), ("1", "PG", "open_collector"), None],
                        bottom_pins=[("4", "GND", "power_in")], width=25.4)
    footprint = tps62903_footprint()
    built_footprints[footprint[1]] = footprint
    add(["2"], symbol, part_fields("2", footprint[1], "TPS62903-Q1 3 A synchronous buck converter, VQFN-HR 9 (RYT)"),
        footprint[1],
        "symbol: authored from TPS62903-Q1 datasheet Table 6-1 (p. 4); footprint: authored from TI RYT0009A land "
        "pattern (p. 50) and stencil (p. 51)")

    # 3 U3,U4 LM74700
    symbol = flatten_bundled_symbol("Power_Management", "LM74700")
    copy_footprint("Package_TO_SOT_SMD", "SOT-23-6")
    add(["3"], symbol, part_fields("3", "SOT-23-6", "LM74700-Q1 ideal diode controller, SOT-23-6 (DBV)"),
        "SOT-23-6",
        "symbol: KiCad 9.0.9 Power_Management:LM74700 (copied, fields set); footprint: KiCad 9.0.9 "
        "Package_TO_SOT_SMD:SOT-23-6 (copied unchanged)")

    # 4 U5 TPS25940A
    symbol = box_symbol("TPS25940AQRVCTQ1", "U",
                        left_pins=[("9", "IN", "power_in"), ("10", "IN", "passive"), ("11", "IN", "passive"),
                                   ("12", "IN", "passive"), ("13", "IN", "passive"), None,
                                   ("14", "EN/UVLO", "input"), ("15", "OVP", "input"), ("1", "DEVSLP", "input"),
                                   None, ("17", "ILIM", "passive"), ("18", "dVdT", "passive")],
                        right_pins=[("4", "OUT", "power_out"), ("5", "OUT", "passive"), ("6", "OUT", "passive"),
                                    ("7", "OUT", "passive"), ("8", "OUT", "passive"), None,
                                    ("2", "PGOOD", "open_collector"), ("3", "PGTH", "input"),
                                    ("20", "~{FLT}", "open_collector"), None, ("19", "IMON", "output")],
                        bottom_pins=[("16", "GND", "power_in"), ("21", "PowerPAD", "passive")], width=20.32)
    footprint = tps25940_footprint()
    built_footprints[footprint[1]] = footprint
    add(["4"], symbol, part_fields("4", footprint[1],
                                   "TPS25940A-Q1 eFuse / overvoltage switch, WQFN-20 3 x 4 mm with exposed pad (RVC)"),
        footprint[1],
        "symbol: authored from TPS25940-Q1 datasheet Table 6-1 (p. 4), exposed pad as pin 21; footprint: authored "
        "from TI RVC0020A land pattern (p. 49) and stencil (p. 50)")

    # 5 U6 TPD2E2U06 (DBZ)
    symbol = graphic_symbol("TPD2E2U06QDBZRQ1", "Power_Protection", "TPD2E2U06DCK")
    set_pin(symbol, "1", name="IO1")
    set_pin(symbol, "2", name="IO2")
    set_pin(symbol, "3", name="GND")
    copy_footprint("Package_TO_SOT_SMD", "SOT-23")
    add(["5"], symbol, part_fields("5", "SOT-23", "TPD2E2U06-Q1 two-channel ESD protection, SOT-23 (DBZ)"), "SOT-23",
        "symbol: KiCad 9.0.9 Power_Protection:TPD2E2U06DCK graphics, renamed, pin names IO1/IO2/GND from the DBZ "
        "pin table (p. 3); footprint: KiCad 9.0.9 Package_TO_SOT_SMD:SOT-23 (copied unchanged)")

    # 6 Q1-Q4 DMN3404L
    symbol = flatten_bundled_symbol("Transistor_FET", "DMN3404L")
    add(["6"], symbol, part_fields("6", "SOT-23", "DMN3404LQ-7 30 V N-channel MOSFET, SOT-23"), "SOT-23",
        "symbol: KiCad 9.0.9 Transistor_FET:DMN3404L (flattened from Q_NMOS_GSD, fields set); footprint: KiCad "
        "9.0.9 Package_TO_SOT_SMD:SOT-23 (copied unchanged)")

    # 7 D1 SM6T6V8CAY bidirectional
    symbol = graphic_symbol("SM6T6V8CAY", "Device", "D_TVS", reference="D")
    copy_footprint("Diode_SMD", "D_SMB")
    add(["7"], symbol, part_fields("7", "D_SMB", "SM6T6V8CAY 600 W bidirectional TVS, 5.8 V stand-off, SMB"),
        "D_SMB",
        "symbol: KiCad 9.0.9 Device:D_TVS graphics (bidirectional), renamed; footprint: KiCad 9.0.9 "
        "Diode_SMD:D_SMB (copied unchanged)")

    # 8, 9 D2 SM6T6V8AY, D3 SM6T22AY unidirectional
    for bom_id, name, description in (("8", "SM6T6V8AY", "SM6T6V8AY 600 W unidirectional TVS, 5.8 V stand-off, SMB"),
                                      ("9", "SM6T22AY", "SM6T22AY 600 W unidirectional TVS, 18.8 V stand-off, SMB")):
        symbol = graphic_symbol(name, "Diode", "SM6T6V8A")
        set_pin(symbol, "1", name="K")
        set_pin(symbol, "2", name="A")
        add([bom_id], symbol, part_fields(bom_id, "D_SMB", description), "D_SMB",
            "symbol: KiCad 9.0.9 Diode:SM6T6V8A graphics (unidirectional, cathode pin 1), renamed, pin names K/A; "
            "footprint: KiCad 9.0.9 Diode_SMD:D_SMB (copied unchanged)")

    # 10 D4 BAS116
    symbol = graphic_symbol("BAS116", "Diode", "BAS16W")
    add(["10"], symbol, part_fields("10", "SOT-23", "BAS116 low-leakage diode, SOT-23 (1 anode, 2 n.c., 3 cathode)"),
        "SOT-23",
        "symbol: KiCad 9.0.9 Diode:BAS16W graphics (3 K, 1 A, 2 NC), renamed; footprint: KiCad 9.0.9 "
        "Package_TO_SOT_SMD:SOT-23 (copied unchanged)")

    # 11, 12 D5 ESDA6V1LY, D6 ESDA14V2LY
    for bom_id, name in (("11", "ESDA6V1LY"), ("12", "ESDA14V2LY")):
        symbol = graphic_symbol(name, "Power_Protection", "SP0502BAHT", reference="D")
        add([bom_id], symbol, part_fields(bom_id, "SOT-23",
                                          f"{name} automotive dual Transil array, common anode pin 3, SOT23-3L"),
            "SOT-23",
            "symbol: KiCad 9.0.9 Power_Protection:SP0502BAHT graphics (as used by ESDA5V3L: 1 K, 2 K, 3 A), renamed; "
            "footprint: KiCad 9.0.9 Package_TO_SOT_SMD:SOT-23 (copied unchanged)")

    # 13 L1 TFM252012ALMA2R2MTAA
    symbol = graphic_symbol("TFM252012ALMA2R2MTAA", "Device", "L")
    footprint = tdk_inductor_footprint()
    built_footprints[footprint[1]] = footprint
    add(["13"], symbol, part_fields("13", footprint[1], "TDK TFM252012ALMA 2.2 uH power inductor, 2.5 x 2.0 mm",
                                    value="2.2µH"), footprint[1],
        "symbol: KiCad 9.0.9 Device:L graphics, renamed; footprint: authored from the TDK datasheet recommended land "
        "pattern (p. 3)")

    # 15 Y1 ECS 40 MHz
    symbol = graphic_symbol("ECS-400-8-33B2Q-JVY-TR3", "Device", "Crystal_GND24")
    footprint = ecs_crystal_footprint()
    built_footprints[footprint[1]] = footprint
    add(["15"], symbol, part_fields("15", footprint[1], "ECS ECX-33B2Q 40 MHz crystal, 8 pF, 3.2 x 2.5 mm, AEC-Q200",
                                    value="40MHz"), footprint[1],
        "symbol: KiCad 9.0.9 Device:Crystal_GND24 graphics, renamed; footprint: authored from the ECS datasheet "
        "Figure 2 suggested land pattern (p. 1)")

    # 16 Y2 Abracon 32.768 kHz
    symbol = graphic_symbol("ABS07AIG-32.768kHz-7-T", "Device", "Crystal")
    footprint = abracon_crystal_footprint()
    built_footprints[footprint[1]] = footprint
    add(["16"], symbol, part_fields("16", footprint[1], "Abracon ABS07AIG 32.768 kHz crystal, 7 pF, 3.2 x 1.5 mm",
                                    value="32.768kHz"), footprint[1],
        "symbol: KiCad 9.0.9 Device:Crystal graphics, renamed; footprint: authored from the Abracon datasheet "
        "recommended land pattern (p. 3)")

    # 17 J1 Molex USB-C
    symbol = graphic_symbol("Molex_2012670005", "Connector", "USB_C_Receptacle")
    set_pin(symbol, "S1", new_number="SHIELD")
    footprint = usb_c_footprint()
    built_footprints[footprint[1]] = footprint
    add(["17"], symbol, part_fields("17", footprint[1], "Molex 201267-0005 USB Type-C receptacle, 24 contacts, top "
                                    "mount, 1.60 mm board", value="2012670005"), footprint[1],
        "symbol: KiCad 9.0.9 Connector:USB_C_Receptacle graphics, renamed, shield pin number S1 renamed SHIELD; "
        "footprint: authored from Molex drawing 2012670005 PSD 000 revision C2 sheet 2 "
        f"({MOLEX_DRAWING_URL})")

    # 18 SW1,SW2 KSC623J LFG
    symbol = graphic_symbol("KSC623J_LFG", "Switch", "SW_Push", reference="SW")
    copy_footprint("Button_Switch_SMD", "SW_Push_1P1T_NO_CK_KSC6xxJ")
    add(["18"], symbol, part_fields("18", "SW_Push_1P1T_NO_CK_KSC6xxJ",
                                    "C&K KSC623J LFG sealed tactile switch, J leads, 6.2 x 6.2 mm, gold contacts"),
        "SW_Push_1P1T_NO_CK_KSC6xxJ",
        "symbol: KiCad 9.0.9 Switch:SW_Push graphics, renamed; footprint: KiCad 9.0.9 Button_Switch_SMD:"
        "SW_Push_1P1T_NO_CK_KSC6xxJ (copied unchanged)")

    # 37 L2 XAL5030-222MEC
    symbol = graphic_symbol("XAL5030-222MEC", "Device", "L")
    copy_footprint("Inductor_SMD", "L_Coilcraft_XAL5030-XXX")
    add(["37"], symbol, part_fields("37", "L_Coilcraft_XAL5030-XXX",
                                    "Coilcraft XAL5030-222MEC 2.2 uH shielded power inductor, AEC-Q200",
                                    value="2.2µH"), "L_Coilcraft_XAL5030-XXX",
        "symbol: KiCad 9.0.9 Device:L graphics, renamed; footprint: KiCad 9.0.9 Inductor_SMD:L_Coilcraft_XAL5030-XXX "
        "(copied unchanged)")

    # generic two-terminal passives: referenced from the bundled libraries, not copied
    generic = {
        "14": ("Device:FerriteBead_Small", "Inductor_SMD:L_0603_1608Metric"),
        "19": ("Device:C", "Capacitor_SMD:C_0603_1608Metric"),
        "20": ("Device:C", "Capacitor_SMD:C_1210_3225Metric"),
        "21": ("Device:C", "Capacitor_SMD:C_1206_3216Metric"),
        "22": ("Device:C", "Capacitor_SMD:C_0805_2012Metric"),
        "23": ("Device:C", "Capacitor_SMD:C_0603_1608Metric"),
        "24": ("Device:C", "Capacitor_SMD:C_0603_1608Metric"),
        "25": ("Device:C", "Capacitor_SMD:C_0603_1608Metric"),
        "26": ("Device:C", "Capacitor_SMD:C_1210_3225Metric"),
        "38": ("Device:C", "Capacitor_SMD:C_1210_3225Metric"),
        "39": ("Device:C", "Capacitor_SMD:C_0603_1608Metric"),
        "43": ("Device:C", "Capacitor_SMD:C_1210_3225Metric"),
        "44": ("Device:C", "Capacitor_SMD:C_0603_1608Metric"),
    }
    for bom_id in ("27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "40", "41", "42"):
        generic[bom_id] = ("Device:R", "Resistor_SMD:R_0805_2012Metric")
    for bom_id, (symbol_name, footprint_name) in generic.items():
        rows.append([bom_id, bill[bom_id]["Manufacturer Part"], symbol_name, footprint_name,
                     "KiCad 9.0.9 bundled library, referenced (not copied)"])

    rows.append(["module", "mcu-stm32h725 v0.0.1 holes", f"{LIBRARY_NAME}:{MODULE_SYMBOL_NAME}",
                 f"{LIBRARY_NAME}:{MODULE_SYMBOL_NAME}",
                 "symbol and footprint: generated by docs/superpowers/specs/mcu-footprint/generate_module_footprint.py "
                 "from the footprint doc section 8 table and fit-test.scad"])
    rows.sort(key=lambda row: (0, int(row[0])) if row[0].isdigit() else (1, 0))
    return symbols, built_footprints, copied_footprints, rows


# ---------------------------------------------------------------- write

def write_symbol_library(symbols, path):
    library = ["kicad_symbol_lib", ["version", SYMBOL_FORMAT_VERSION], ["generator", Quoted("build_kicad_library")],
               ["generator_version", Quoted("9.0")]]
    library.extend(symbols)
    path.write_text(s_expression.dump(library) + "\n")


def run_module_generator(kicad_directory):
    """generate_module_footprint.py inserts or replaces its symbol block and writes its footprint."""
    result = subprocess.run([sys.executable, "-I", str(GENERATOR), "--kicad-directory", str(kicad_directory)],
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout + result.stderr)
        raise SystemExit(f"generate_module_footprint.py failed for {kicad_directory}")
    return result.stdout.strip().splitlines()[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--output-directory", type=pathlib.Path,
                        help="where to write the libraries (default: a new temporary directory)")
    parser.add_argument("--staging-directory", type=pathlib.Path,
                        help="new or empty scratch directory for the kicad-cli input (default: a temporary "
                             "directory, removed afterwards)")
    parser.add_argument("--overwrite", action="store_true",
                        help="allow replacing existing outputs, e.g. in modules/mcu-stm32h725/v0.0.1/kicad/")
    arguments = parser.parse_args()
    staging = arguments.staging_directory
    if staging is not None and staging.exists() and any(staging.iterdir()):
        raise SystemExit(f"{staging} is not empty; give a new or empty staging directory")
    output = arguments.output_directory or pathlib.Path(tempfile.mkdtemp(prefix="gdh-kicad-build-"))
    existing = [name for name in OUTPUT_NAMES if (output / name).exists()]
    if existing and not arguments.overwrite:
        raise SystemExit(f"{output} already holds {', '.join(existing)}; the files in kicad/ are the source of "
                         f"truth. Pass --overwrite only if replacing them is intended.")
    with tempfile.TemporaryDirectory(prefix="gdh-kicad-staging-") as temporary_staging:
        build(output, staging or pathlib.Path(temporary_staging))


def build(output, staging):
    bill = read_bill_of_materials()
    symbols, built_footprints, copied_footprints, rows = build_parts(bill)

    # 1. staged symbol library, plus the module block, so that kicad-cli sorts the block into its place
    staging.mkdir(parents=True, exist_ok=True)
    staged_symbol_path = staging / (LIBRARY_NAME + ".kicad_sym")
    write_symbol_library(symbols, staged_symbol_path)
    run_module_generator(staging)

    # 2. kicad-cli normalizes the symbol library (it refuses to overwrite an existing output file)
    output.mkdir(parents=True, exist_ok=True)
    symbol_path = output / (LIBRARY_NAME + ".kicad_sym")
    symbol_path.unlink(missing_ok=True)
    subprocess.run(["kicad-cli", "sym", "upgrade", "--force", "-o", str(symbol_path), str(staged_symbol_path)],
                   check=True, capture_output=True)

    # 3. footprints: KiCad copies byte for byte, built ones written directly. kicad-cli fp upgrade would add
    #    random UUIDs, so it serves only as a parse check (check_kicad_library.py)
    output_pretty = output / (LIBRARY_NAME + ".pretty")
    if output_pretty.exists():
        shutil.rmtree(output_pretty)
    output_pretty.mkdir()
    for name, tree in built_footprints.items():
        (output_pretty / (name + ".kicad_mod")).write_text(s_expression.dump(tree) + "\n")
    for name, source in copied_footprints.items():
        shutil.copyfile(source, output_pretty / (name + ".kicad_mod"))

    # 4. the module block in the generator's own format, and the module footprint
    generator_summary = run_module_generator(output)

    with open(output / "parts.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["ID", "Manufacturer Part", "Symbol", "Footprint", "Source"])
        writer.writerows(rows)

    (output / "sym-lib-table").write_text(
        "(sym_lib_table\n\t(version 7)\n"
        f"\t(lib (name \"{LIBRARY_NAME}\")(type \"KiCad\")(uri \"${{KIPRJMOD}}/{LIBRARY_NAME}.kicad_sym\")"
        "(options \"\")(descr \"GDH Electric mcu-stm32h725 v0.0.1 parts and module holes\"))\n)\n")
    (output / "fp-lib-table").write_text(
        "(fp_lib_table\n\t(version 7)\n"
        f"\t(lib (name \"{LIBRARY_NAME}\")(type \"KiCad\")(uri \"${{KIPRJMOD}}/{LIBRARY_NAME}.pretty\")"
        "(options \"\")(descr \"GDH Electric mcu-stm32h725 v0.0.1 parts and module holes\"))\n)\n")
    print(f"wrote {output}: {len(symbols)} part symbols + the module symbol; footprints built {len(built_footprints)}, "
          f"copied {len(copied_footprints)}, + the module footprint; parts.csv rows {len(rows)}")
    print(f"module generator: {generator_summary}")


if __name__ == "__main__":
    main()
