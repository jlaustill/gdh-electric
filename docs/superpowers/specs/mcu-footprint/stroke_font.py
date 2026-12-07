"""Advance widths of KiCad's stroke font, for scripts that must keep text off other items without running KiCad.

Used by docs/superpowers/specs/mcu-kicad/generate_schematic.py (schematic text) and generate_module_footprint.py
(footprint silkscreen); the schematic and the board editors draw text with the same stroke font. Stdlib only.
Dedicated to the public domain under CC0 1.0.
"""

MEASURED_SIZE = 1.27
# Advance width of each character at 1.27 mm, measured on a kicad-cli 9.0.9 SVG export (20 copies of each character
# between two X, at 2.54 mm, rasterised at 10 px/mm) and rounded up by 0.03 mm. It covers printable ASCII and every
# other character the schematic uses (BOM values, connections.csv, the library, block titles). The sum of advances is
# more than the drawn ink, so text_width() is an upper bound. A character not listed takes the widest width.
CHARACTER_WIDTH_CLASSES = (
    (0.51, "`"),
    (0.63, "!',.:;Iij"),
    (0.69, "l"),
    (0.75, "^ft"),
    (0.82, "r"),
    (0.87, "()[]{}"),
    (0.94, "~"),
    (1.00, " *JT_vy"),
    (1.06, "Lksxz"),
    (1.12, "?AFVYce§"),
    (1.18, "Eabdghnopqu"),
    (1.24, "$0123456789SXZ|"),
    (1.30, "#BCDGKPR"),
    (1.36, "/HNOQUwµ"),
    (1.48, "%MWΩ"),
    (1.60, "&+-<=>"),
    (1.66, "@"),
    (1.72, "m"),
)
CHARACTER_WIDTHS = {character: width for width, characters in CHARACTER_WIDTH_CLASSES for character in characters}
WIDEST_CHARACTER_WIDTH = max(CHARACTER_WIDTHS.values())


def text_width(text, size):
    """An upper bound on the drawn width of one line of text of the given size (mm), stroke thickness not included."""
    total = sum(CHARACTER_WIDTHS.get(character, WIDEST_CHARACTER_WIDTH) for character in text)
    return total * size / MEASURED_SIZE
