"""Helpers that build KiCad 9 footprint s-expression trees (stdlib only), for build_kicad_library.py.

build_kicad_library.py is the provenance record of modules/mcu-stm32h725/v0.0.1/kicad/; the files there are the
source of truth. Do not re-run the build over hand edits to them.
"""

import math

from s_expression import Quoted

FOOTPRINT_FORMAT_VERSION = "20241229"
SILK_WIDTH = 0.12
FAB_WIDTH = 0.1
COURTYARD_WIDTH = 0.05


def number(value):
    """Round to 4 decimals so float noise never reaches the file."""
    rounded = round(float(value), 4)
    if rounded == int(rounded):
        return int(rounded)
    return rounded


def font(size, thickness):
    return ["effects", ["font", ["size", number(size), number(size)], ["thickness", number(thickness)]]]


def property_node(name, value, x, y, layer, hidden=False, size=1.0, thickness=0.15):
    node = ["property", Quoted(name), Quoted(value), ["at", number(x), number(y), 0], ["layer", Quoted(layer)]]
    if hidden:
        node.append(["hide", "yes"])
    node.append(font(size, thickness))
    return node


def stroke(width):
    return ["stroke", ["width", number(width)], ["type", "solid"]]


def line(x1, y1, x2, y2, layer, width):
    return ["fp_line", ["start", number(x1), number(y1)], ["end", number(x2), number(y2)], stroke(width),
            ["layer", Quoted(layer)]]


def rectangle(x1, y1, x2, y2, layer, width):
    return ["fp_rect", ["start", number(x1), number(y1)], ["end", number(x2), number(y2)], stroke(width),
            ["fill", "no"], ["layer", Quoted(layer)]]


def polygon(points, layer, width, filled=False):
    return ["fp_poly", ["pts"] + [["xy", number(x), number(y)] for x, y in points], stroke(width),
            ["fill", "yes" if filled else "no"], ["layer", Quoted(layer)]]


def circle(x, y, radius, layer, width, filled=False):
    return ["fp_circle", ["center", number(x), number(y)], ["end", number(x + radius), number(y)], stroke(width),
            ["fill", "yes" if filled else "no"], ["layer", Quoted(layer)]]


def text(value, x, y, layer, size=1.0, thickness=0.15):
    return ["fp_text", "user", Quoted(value), ["at", number(x), number(y), 0], ["layer", Quoted(layer)],
            font(size, thickness)]


def smd_pad(pad_number, x, y, width, height, shape="roundrect", corner_ratio=0.25,
            layers=("F.Cu", "F.Paste", "F.Mask")):
    node = ["pad", Quoted(pad_number), "smd", shape, ["at", number(x), number(y)],
            ["size", number(width), number(height)], ["layers"] + [Quoted(layer) for layer in layers]]
    if shape == "roundrect":
        node.append(["roundrect_rratio", number(corner_ratio)])
    return node


def custom_pad(pad_number, anchor_x, anchor_y, anchor_size, outline, layers=("F.Cu", "F.Paste", "F.Mask")):
    """A copper polygon pad. `outline` is in footprint coordinates; it is stored relative to the anchor."""
    relative = [["xy", number(x - anchor_x), number(y - anchor_y)] for x, y in outline]
    return ["pad", Quoted(pad_number), "smd", "custom", ["at", number(anchor_x), number(anchor_y)],
            ["size", number(anchor_size), number(anchor_size)],
            ["layers"] + [Quoted(layer) for layer in layers],
            ["options", ["clearance", "outline"], ["anchor", "rect"]],
            ["primitives", ["gr_poly", ["pts"] + relative, ["width", 0], ["fill", "yes"]]]]


def through_hole_pad(pad_number, x, y, width, height, shape, drill_width, drill_height=None, drill_offset=None,
                     layers=("*.Cu", "*.Mask"), extra=()):
    if drill_height is None:
        drill = ["drill", number(drill_width)]
    else:
        drill = ["drill", "oval", number(drill_width), number(drill_height)]
    if drill_offset is not None:
        drill.append(["offset", number(drill_offset[0]), number(drill_offset[1])])
    node = ["pad", Quoted(pad_number), "thru_hole", shape, ["at", number(x), number(y)],
            ["size", number(width), number(height)], drill]
    node.extend(extra)
    node.append(["layers"] + [Quoted(layer) for layer in layers])
    node.append(["remove_unused_layers", "no"])
    return node


def footprint(name, description, tags, attribute, value_y, reference_y, items, model=None):
    tree = ["footprint", Quoted(name),
            ["version", FOOTPRINT_FORMAT_VERSION],
            ["generator", Quoted("build_kicad_library")],
            ["layer", Quoted("F.Cu")],
            ["descr", Quoted(description)],
            ["tags", Quoted(tags)],
            property_node("Reference", "REF**", 0, reference_y, "F.SilkS"),
            property_node("Value", name, 0, value_y, "F.Fab"),
            property_node("Datasheet", "", 0, 0, "F.Fab", hidden=True),
            property_node("Description", description, 0, 0, "F.Fab", hidden=True),
            ["attr"] + list(attribute)]
    tree.extend(items)
    if model:
        tree.append(model)
    tree.append(["embedded_fonts", "no"])
    return tree


def courtyard_box(x_extent, y_extent, margin=0.25):
    """Courtyard rectangle around extents, rounded outward to a 0.01 mm grid."""
    x_value = math.ceil((x_extent + margin) * 100 - 1e-6) / 100
    y_value = math.ceil((y_extent + margin) * 100 - 1e-6) / 100
    return rectangle(-x_value, -y_value, x_value, y_value, "F.CrtYd", COURTYARD_WIDTH), x_value, y_value
