#!/usr/bin/python3
"""Readers for the files the mcu-stm32h725 v0.0.1 KiCad design is generated from, and the coordinate conversion.

Every script in this directory reads BOM.csv, kicad/parts.csv, the footprint doc's section 8 pin map and the other
design tables through this module, and nothing else parses them. Dedicated to the public domain under CC0 1.0.

Coordinates: the docs use millimetres with y up and the origin at the module centre ("document" coordinates).
KiCad uses y down. kicad_position() and document_position() are the only conversions.

Usage:
    /usr/bin/python3 -I -B design_sources.py --self-test
Stdlib only.
"""

import pathlib
import sys
import tempfile

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIRECTORY))
sys.path.insert(0, str(SCRIPT_DIRECTORY.parent / "mcu-footprint"))
sys.dont_write_bytecode = True  # leave no __pycache__ beside the committed scripts

REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
MODULE_VERSION_DIRECTORY = REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1"
KICAD_DIRECTORY = MODULE_VERSION_DIRECTORY / "kicad"
PROJECT_NAME = "mcu-stm32h725"
BOARD_CENTER_MILLIMETERS = (150.0, 100.0)


import csv
import functools
import re

import build_kicad_library
import check_pinmap
import s_expression

FOOTPRINT_DOCUMENT = REPOSITORY_ROOT / "docs" / "superpowers" / "specs" / "2026-12-05-mcu-footprint-design.md"
LIBRARY_NAME = "gdh-mcu-stm32h725"
PROJECT_SYMBOL_LIBRARY = KICAD_DIRECTORY / (LIBRARY_NAME + ".kicad_sym")
PROJECT_FOOTPRINT_LIBRARY = KICAD_DIRECTORY / (LIBRARY_NAME + ".pretty")
BUNDLED_SYMBOLS = pathlib.Path("/usr/share/kicad/symbols")
BUNDLED_FOOTPRINTS = pathlib.Path("/usr/share/kicad/footprints")
MODULE_HOLES_REFERENCE = "J2"
COORDINATE_DECIMALS = 6  # the docs give two decimals; rounding keeps the conversion exact both ways


def kicad_position(document_x, document_y):
    """KiCad board coordinates (y down) of a point given in document coordinates (y up, origin at the module centre)."""
    return (round(BOARD_CENTER_MILLIMETERS[0] + document_x, COORDINATE_DECIMALS),
            round(BOARD_CENTER_MILLIMETERS[1] - document_y, COORDINATE_DECIMALS))


def document_position(kicad_x, kicad_y):
    """The inverse of kicad_position()."""
    return (round(kicad_x - BOARD_CENTER_MILLIMETERS[0], COORDINATE_DECIMALS),
            round(BOARD_CENTER_MILLIMETERS[1] - kicad_y, COORDINATE_DECIMALS))


def refuse_extra_fields(row, columns, where):
    """Raises ValueError for a csv.DictReader row that has more fields than the header's columns. The reader keeps
    those fields under the key None, so a Source with an unquoted comma would be cut at the comma unnoticed. `where`
    names the file and the row for the message."""
    if None in row:
        raise ValueError(f"{where}: {len(columns) + len(row[None])} fields, expected {len(columns)}: quote a Source "
                         "that holds a comma")


PLANE_NETS = ("GND", "3V3")  # each of their vias is one pad's drop into its plane (L2, L3), not a routing via [Task 10 ruling]
VIA_BUDGET = 2  # vias per net in stage:escape and stage:remaining together, the plane nets aside (Task 10 Step 1) [Task 10 ruling]


def save_board(path, board):
    """Saves board at path, or stops the script. KiCad's SaveBoard also writes the per-user view state beside the board
    (.kicad_prl). It is not a design file, so it is deleted."""
    import pcbnew
    saved = False
    try:
        saved = pcbnew.SaveBoard(str(path), board)
    except OSError:
        pass
    if not saved:
        raise SystemExit(f"could not save {path}")
    local_settings = pathlib.Path(path).with_suffix(".kicad_prl")
    if local_settings.exists():
        local_settings.unlink()


def seed_uuids(stage):
    """Seeds KiCad's UUID generator for one pipeline stage, so that a rerun gives its new items the same UUIDs
    [Task 10 ruling]. KiCad saves a board's items in UUID order and exports the Specctra design in that order, and
    Freerouting's result follows the order: with random UUIDs two builds of the same sources route differently. Each
    stage has its own seed (its name's CRC-32), so no two stages mint the same UUID. Call it before the stage adds
    anything. KiCad also takes a UUID from the generator for each item that it reads, so a stage gives the same UUIDs
    only on the same board file: finish_board.py saves a finished board without its group before it starts
    [finding, 2026-12-11]."""
    import zlib
    import pcbnew
    pcbnew.KIID.SeedGenerator(zlib.crc32(stage.encode("utf-8")))


def read_tab_separated(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_bill_of_materials():
    """BOM.csv rows, keyed by the header names."""
    return read_tab_separated(MODULE_VERSION_DIRECTORY / "BOM.csv")


def read_parts_table():
    """kicad/parts.csv rows by ID (the BOM ID, or "module" for the module-holes symbol)."""
    return {row["ID"]: row for row in read_tab_separated(KICAD_DIRECTORY / "parts.csv")}


def read_designator_parts():
    """One entry per BOM designator: its BOM row plus Symbol and Footprint from the parts.csv row with the same ID."""
    parts_table = read_parts_table()
    parts = {}
    for row in read_bill_of_materials():
        library_row = parts_table[row["ID"]]
        for designator in row["Designator"].split(","):
            parts[designator.strip()] = dict(row, Symbol=library_row["Symbol"], Footprint=library_row["Footprint"])
    return parts


def read_pin_map():
    """The footprint doc section 8 rows, as check_pinmap.parse_pin_map gives them."""
    return check_pinmap.parse_pin_map(FOOTPRINT_DOCUMENT.read_text(encoding="utf-8"))


MODULE_HOLES_SYMBOL = read_parts_table()["module"]["Symbol"]


def split_library_identifier(identifier):
    library, separator, name = identifier.partition(":")
    if not separator:
        raise ValueError(f"{identifier!r} has no library prefix")
    return library, name


def symbol_library_path(library):
    return PROJECT_SYMBOL_LIBRARY if library == LIBRARY_NAME else BUNDLED_SYMBOLS / (library + ".kicad_sym")


def symbol_exists(identifier):
    library, name = split_library_identifier(identifier)
    path = symbol_library_path(library)
    pattern = re.compile(r'\(symbol "' + re.escape(name) + r'"\s')
    return path.is_file() and pattern.search(path.read_text(encoding="utf-8")) is not None


def footprint_path(identifier):
    library, name = split_library_identifier(identifier)
    directory = PROJECT_FOOTPRINT_LIBRARY if library == LIBRARY_NAME else BUNDLED_FOOTPRINTS / (library + ".pretty")
    return directory / (name + ".kicad_mod")


def footprint_exists(identifier):
    return footprint_path(identifier).is_file()


@functools.lru_cache(maxsize=None)
def project_symbol_table():
    """The project library's top-level symbols by name (parsed once)."""
    tree = s_expression.parse(PROJECT_SYMBOL_LIBRARY.read_text(encoding="utf-8"))
    return {node[1]: node for node in s_expression.children(tree, "symbol")}


@functools.lru_cache(maxsize=None)
def symbol_pin_items(identifier):
    """symbol_pins() as a sorted tuple, so it can be cached."""
    library, name = split_library_identifier(identifier)
    if library == LIBRARY_NAME:
        symbol = project_symbol_table()[name]
    else:
        symbol = build_kicad_library.flatten_bundled_symbol(library, name)
    pins = {}
    for pin in build_kicad_library.all_pins(symbol):
        number = str(s_expression.child(pin, "number")[1])
        pin_name = str(s_expression.child(pin, "name")[1])
        if pins.setdefault(number, pin_name) != pin_name:
            raise ValueError(f"{identifier}: pin {number} is named both {pins[number]!r} and {pin_name!r}")
    return tuple(sorted(pins.items()))


def symbol_pins(identifier):
    """Pin number -> pin name over all units of the symbol a parts.csv identifier (`library:name`) names.

    Works for the project library and for KiCad's bundled libraries (flattened, so `extends` is followed)."""
    return dict(symbol_pin_items(identifier))


# ---------------------------------------------------------------- pin-tie table (kicad/pin-ties.csv)

PIN_TIES_PATH = KICAD_DIRECTORY / "pin-ties.csv"
PIN_TIE_COLUMNS = ["Identifier", "Kind", "First", "Second", "Source", "Reason"]
PIN_TIE_KINDS = ("same_net", "different_net", "net_named", "no_connect", "part_between", "role")
RAIL_NET_NAMES = ("GND", "RAIL_GND", "VIN", "3V3")
NODE_PREFIX = "node:"
PART_BETWEEN_SEPARATOR = "|"
POLARITY_PIN_NAMES = frozenset({"K", "A"})  # a two-pin symbol with a K or an A pin (diode, one-way TVS) has a polarity
MCU_MANUFACTURER_PART = "STM32H725ZGT3"


def read_pin_tie_rows():
    """Every row of kicad/pin-ties.csv (UTF-8, comma-separated), role rows included."""
    with open(PIN_TIES_PATH, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != PIN_TIE_COLUMNS:
            raise ValueError(f"{PIN_TIES_PATH.name} header is {reader.fieldnames}, expected {PIN_TIE_COLUMNS}")
        return list(reader)


def read_pin_ties():
    """The pin-tie rows of every kind except `role`."""
    return [row for row in read_pin_tie_rows() if row["Kind"] != "role"]


def read_designator_roles():
    """Designator -> the sentence saying which position it takes (the `role` rows only)."""
    roles = {}
    for row in read_pin_tie_rows():
        if row["Kind"] != "role":
            continue
        if row["First"] in roles:
            raise ValueError(f"designator {row['First']} has two role rows")
        roles[row["First"]] = row["Second"]
    return roles


def split_pin_reference(reference):
    """`U1.27` -> ("U1", "27"). The designator is everything before the first dot."""
    designator, separator, pin_number = reference.partition(".")
    if not separator or not designator or not pin_number:
        raise ValueError(f"{reference!r} is not a <Designator>.<pin number> reference")
    return designator, pin_number


def part_between_ends(row):
    return row["Second"].split(PART_BETWEEN_SEPARATOR)


def pin_tie_net_names():
    """The names a `net_named` row or a `part_between` end may use: the rail names and the section 8 signals."""
    return set(RAIL_NET_NAMES) | {row["signal"] for row in read_pin_map()}


def designator_symbols():
    """Symbol identifier per designator: every BOM designator plus the module-holes reference."""
    symbols = {designator: part["Symbol"] for designator, part in read_designator_parts().items()}
    symbols[MODULE_HOLES_REFERENCE] = MODULE_HOLES_SYMBOL
    return symbols


def has_polarity(pins):
    """True for a two-pin symbol whose pins are named K and A (or either)."""
    return len(pins) == 2 and bool(POLARITY_PIN_NAMES & set(pins.values()))


def mcu_pins_in_pin_map():
    """LQFP144 pin numbers the footprint doc section 8 table breaks out to holes (as strings)."""
    return {row["lqfp144"] for row in read_pin_map() if row["lqfp144"].isdigit()}



# ---------------------------------------------------------------- connection table (kicad/connections.csv)

BLOCKS_DOCUMENT = REPOSITORY_ROOT / "docs" / "superpowers" / "specs" / "2026-12-05-mcu-circuit-blocks.md"
CONNECTIONS_PATH = KICAD_DIRECTORY / "connections.csv"
CONNECTION_COLUMNS = ["Designator", "Block", "Function", "Pin number", "Pin name", "Net", "Source"]
POWER_GROUP_BLOCKS = ("USB-C port", "VBUS protection", "Power path", "Regulator")
CONNECTION_BLOCKS = ("MCU decoupling", "MCU core supply", "Analog supply and reference", "Backup supply",
                     "USB transceiver supply", "Reset and boot", "HSE crystal", "LSE crystal") + POWER_GROUP_BLOCKS
NO_CONNECT = "no connect"
POWER_FLAG_PREFIX = "#FLG"
# Words a net name may use besides the section 8 signal names and the library pin names. HSE and LSE are ST's own names
# for the high- and low-speed external oscillators (RM0468, RCC chapter); ORED is "ORed", the output of the diode-OR.
# Add a word only after checking that it is spelled out or universally known.
ALLOWED_NET_WORDS = frozenset("""
    ANALOG BACKUP BEAD BUTTON CHARGE CONNECTOR CORE CRYSTAL CURRENT DIODE ENABLE FEEDBACK FILTER GATE GROUND HSE IDEAL
    INPUT LIMIT LSE MODE NODE ORED OUTPUT OVERVOLTAGE PROTECTED PUMP RAIL RAMP REGULATOR SENSE SET SOFT START SUPPLY
    SWITCH USB
""".split())


def read_connections(path=None):
    """kicad/connections.csv rows (Designator, Block, Function, Pin number, Pin name, Net, Source), or another file's."""
    with open(CONNECTIONS_PATH if path is None else path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def microcontroller_designator():
    """The BOM designator of the MCU; its section 8 pins take their nets from that table, not from connections.csv."""
    designators = [designator for designator, part in read_designator_parts().items()
                   if part["Manufacturer Part"] == MCU_MANUFACTURER_PART]
    if len(designators) != 1:
        raise ValueError(f"expected one {MCU_MANUFACTURER_PART} on the BOM, found {designators}")
    return designators[0]


def derived_pin_nets(pin_map=None):
    """(designator, pin number, net) for every pin whose net comes from the section 8 table: each module-holes pad, and
    each MCU pin the table lists. A pad takes its row's Signal; the rail pads, which have no row, take the symbol's pin
    name (VIN, RAIL_GND)."""
    pin_map = read_pin_map() if pin_map is None else pin_map
    signal_by_pad = {f"{row['side']}-{row['row']}-{row['position']}": row["signal"] for row in pin_map}
    derived = [(MODULE_HOLES_REFERENCE, number, signal_by_pad.get(number, name))
               for number, name in symbol_pins(MODULE_HOLES_SYMBOL).items()]
    microcontroller = microcontroller_designator()
    derived += [(microcontroller, row["lqfp144"], row["signal"]) for row in pin_map if row["lqfp144"].isdigit()]
    return derived


def vdd_pins_from_blocks_document():
    """The VDD pin numbers in the circuit blocks doc section 9 coverage table."""
    text = BLOCKS_DOCUMENT.read_text(encoding="utf-8")
    match = re.search(r"^\| VDD \(\d+\) \| ([\d, ]+) \| B1 \|$", text[text.index("## 9. Coverage check"):], re.MULTILINE)
    return sorted(int(number) for number in match.group(1).split(","))



# ---------------------------------------------------------------- check waivers (kicad/check-waivers.csv)

WAIVERS_PATH = KICAD_DIRECTORY / "check-waivers.csv"
WAIVER_COLUMNS = ["Check", "Rule", "Item", "Justification", "Approved by"]
WAIVER_CHECKS = ("erc", "drc")


def read_waivers(check):
    """The waiver rows for one check ("erc" or "drc"); none when the file does not exist yet."""
    if check not in WAIVER_CHECKS:
        raise ValueError(f"check must be one of {WAIVER_CHECKS}, not {check!r}")
    if not WAIVERS_PATH.exists():
        return []
    with open(WAIVERS_PATH, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != WAIVER_COLUMNS:
            raise ValueError(f"{WAIVERS_PATH.name} header is {reader.fieldnames}, expected {WAIVER_COLUMNS}")
        rows = list(reader)
    empty = [row for row in rows if not all(row[column].strip() for column in WAIVER_COLUMNS)]
    if empty:
        raise ValueError(f"{WAIVERS_PATH.name}: every column must be filled (rows {empty[:2]})")
    return [row for row in rows if row["Check"] == check]


# ---------------------------------------------------------------- fabrication rules (kicad/fabrication-rules.csv)

FABRICATION_RULES_PATH = KICAD_DIRECTORY / "fabrication-rules.csv"
FABRICATION_RULE_COLUMNS = ["Kind", "Rule", "Value", "Unit", "Source"]
FABRICATION_LIMIT = "fabrication limit"
DESIGN_VALUE = "design value"
# Board-wide rules (Task 6 Interfaces). Every one has a design value; the numeric ones also have the fab's limit.
BOARD_RULES = ("track width", "clearance", "via drill", "via diameter", "annular width", "hole to hole",
               "copper to board edge", "soldermask web", "silkscreen text height", "silkscreen line width",
               "board thickness", "outer copper weight", "inner copper weight", "surface finish")
LIMITED_RULES = ("track width", "clearance", "via drill", "via diameter", "annular width", "hole to hole",
                 "copper to board edge", "soldermask web", "silkscreen text height", "silkscreen line width",
                 "board thickness")
MAXIMUM_RULES = ("board thickness",)  # the fab's figure is a maximum; every other limit is a minimum
# Net classes (Task 6 Step 3): design-value rows "<class> track width", "<class> clearance" and, except for the default
# class, "<class> nets" (space-separated net names). The USB pair adds "USB pair gap".
NET_CLASS_NAMES = ("Signal", "Supply", "Core supply", "USB pair", "Crystal")
DEFAULT_NET_CLASS = "Signal"
NET_CLASS_PROPERTIES = ("track width", "clearance", "nets")
# Other design values later tasks read: every class's via and the copper the fab plates on its wall, the two 3V3
# coppers of footprint doc section 8, and the length over which a track may narrow to a pad smaller than its class width.
EXTRA_DESIGN_RULES = ("default via drill", "default via diameter", "via wall plating", "USB pair gap", "3V3 neck width",
                      "3V3 hole bus width", "pad escape length")


def read_fabrication_rules(path=None):
    """{(Kind, Rule): Value} from kicad/fabrication-rules.csv. Raises on a bad header, a repeated (Kind, Rule) or a row
    with more fields than the header's (a Source with a comma must be quoted)."""
    path = FABRICATION_RULES_PATH if path is None else path
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FABRICATION_RULE_COLUMNS:
            raise ValueError(f"{path.name} header is {reader.fieldnames}, expected {FABRICATION_RULE_COLUMNS}")
        rows = list(reader)
    rules = {}
    for row in rows:
        key = (row["Kind"], row["Rule"])
        refuse_extra_fields(row, FABRICATION_RULE_COLUMNS, f"{path.name}: {key}")
        if key in rules:
            raise ValueError(f"{path.name}: {key} appears twice")
        rules[key] = row["Value"]
    return rules


def net_classes(rules=None):
    """{class: {"track width": mm, "clearance": mm, "nets": [net names]}} from the design values; Signal has no nets
    (it is the default class)."""
    rules = read_fabrication_rules() if rules is None else rules
    classes = {}
    for name in NET_CLASS_NAMES:
        nets = rules.get((DESIGN_VALUE, f"{name} nets"), "")
        classes[name] = {"track width": float(rules[(DESIGN_VALUE, f"{name} track width")]),
                         "clearance": float(rules[(DESIGN_VALUE, f"{name} clearance")]),
                         "nets": nets.split()}
    return classes


def fabrication_rule_rows(path=None):
    """The rows themselves (for the self-test's Source and Unit checks)."""
    path = FABRICATION_RULES_PATH if path is None else path
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


# ---------------------------------------------------------------- placement (kicad/placement.csv)

PLACEMENT_PATH = KICAD_DIRECTORY / "placement.csv"
PLACEMENT_COLUMNS = ["Designator", "X", "Y", "Rotation", "Zone", "Source"]
PLACEMENT_ZONES = ("MCU", "SMPS", "Crystal", "Analog", "Buttons", "USB-C port", "Power")
# Board fiducials (fabrication-notes.md "Assembly", Task 6): board-only footprints with no BOM row and no doc zone.
FIDUCIAL_FOOTPRINT = "Fiducial:Fiducial_1mm_Mask2mm"
FIDUCIAL_REFERENCES = ("FID1", "FID2", "FID3")
FIDUCIAL_ZONE = "Fiducial"
# Task 8 rule areas: place_components.py adds them in group stage:placed, check_board.py checks them, the routing
# scripts keep to them. {} is the crystal's designator.
PLACED_GROUP = "stage:placed"
CRYSTAL_GUARD_AREA = "crystal guard {}"  # F.Cu: no track or via of another net (footprint doc §8: guard ring)
CRYSTAL_NO_VIA_AREA = "crystal no via {}"  # In1.Cu: no via under the crystal, so L2 has no cut-out there
COPPER_FREE_STRIP_AREA = "power to MCU copper-free strip"  # F.Cu and B.Cu: no copper fill (power-path doc §3.7 constraint 3)
# Task 10 ruling: the MCU's left pad row faces the column of decoupling parts (footprint doc §8 'Where the parts go'),
# 0.23 mm from the pad toes, so a left-row pin whose net joins only that pin and module holes can leave only inward, under
# the body. Each such pin keeps a straight lane, SIGNAL_LANE_LENGTH from the pad's inner end, with no via of another net
# within SIGNAL_LANE_KEEP_OUT of it and no L1 track of another net within its half width, the clearance and a Signal
# track's half width. A via straight inward of the neighbouring pin (0.5 mm off the lane) is allowed: the signal jogs the
# last 0.06 mm of the 0.56 mm a 0.2 mm track keeps from a 0.6 mm via, and past it by 1.06 mm (0.5 mm pad end to via
# centre plus 0.56 mm) the via no longer bends it, hence 1.2 mm. A via or stub pushed sideways into the lane is not
# allowed: it walls in the pins beside it.
SIGNAL_LANE_LENGTH = 1.2  # mm
SIGNAL_LANE_KEEP_OUT = 0.45  # mm
# The lanes' escapes fan out under the body between the lane ends and this distance west of the package centre, from
# 1 mm below the first lane (the top 1 mm is the VCORE top pair's join) down to 1 mm above the VFBSMPS pin (the feed):
# the VCORE star keeps its L1 copper out of that area. 2.8 mm puts the top spoke's turn 0.9 mm from the 3V3 via on the
# join's row
LEFT_FAN_EAST_EDGE_FROM_CENTRE = 2.8  # mm


def left_row_pad(point, centre):
    """True for a pad of the package's left row (document mm): farther from the centre in x than in y, to the left."""
    return point[0] < centre[0] and abs(point[0] - centre[0]) > abs(point[1] - centre[1])


def read_placement(path=None):
    """{Designator: row} from kicad/placement.csv; X and Y in document millimetres, Rotation in KiCad degrees.
    Raises on a bad header, a repeated designator, an unknown zone, a coordinate that is not a number, an empty
    Source or a row with more fields than the header's (a Source with a comma must be quoted)."""
    path = PLACEMENT_PATH if path is None else path
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != PLACEMENT_COLUMNS:
            raise ValueError(f"{path.name} header is {reader.fieldnames}, expected {PLACEMENT_COLUMNS}")
        rows = list(reader)
    placement = {}
    for row in rows:
        designator = row["Designator"]
        refuse_extra_fields(row, PLACEMENT_COLUMNS, f"{path.name}: {designator}")
        if designator in placement:
            raise ValueError(f"{path.name}: {designator} appears twice")
        if row["Zone"] not in PLACEMENT_ZONES + (FIDUCIAL_ZONE,):
            raise ValueError(f"{path.name}: {designator} has zone {row['Zone']!r}")
        for column in ("X", "Y", "Rotation"):
            try:
                float(row[column])
            except (TypeError, ValueError):
                raise ValueError(f"{path.name}: {designator} {column} is {row[column]!r}") from None
        if not (row["Source"] or "").strip():
            raise ValueError(f"{path.name}: {designator} has no Source")
        placement[designator] = row
    return placement


# ---------------------------------------------------------------- footprint doc §8 "Where the parts go" and blocks doc §4

WHERE_THE_PARTS_GO_START = "**Where the parts go"
# Blocks doc §4 rows that put their capacitors "at the pin" (B1 VDD; B3 VDDSMPS; B5 VCAP, "100 nF at each VCAP pin";
# B7 VDDA; B8 VREF+; B9 VBAT; B10 VDD50USB and VDD33USB; B12 NRST), by the MCU pin name their connections.csv function
# ends with ("... at MCU <name> pin <number>"). B5's two 10 uF sit "at VFBSMPS, at the inductor", in the SMPS row.
AT_PIN_NAMES = ("VDD", "VDDSMPS", "VCAP", "VDDA", "VREF+", "VBAT", "VDD50USB", "VDD33USB", "NRST")
AT_PIN_FUNCTION = re.compile(r"at MCU (\S+) pin (\d+)$")


def at_pin_capacitors(connections=None):
    """{designator: (MCU pin name, pin number)} of the capacitors blocks doc §4 places at an MCU pin."""
    found = {}
    for row in read_connections() if connections is None else connections:
        match = AT_PIN_FUNCTION.search(row["Function"])
        if row["Designator"].startswith("C") and match and match.group(1) in AT_PIN_NAMES:
            found[row["Designator"]] = (match.group(1), match.group(2))
    return found


def read_where_the_parts_go():
    """{row: (x range, y range, place text)} from the section 8 "Where the parts go" table; a single value is a range of
    one. Positions are relative to the MCU centre, except the buttons (module coordinates)."""
    lines = FOOTPRINT_DOCUMENT.read_text(encoding="utf-8").splitlines()
    start = next(index for index, line in enumerate(lines) if line.startswith(WHERE_THE_PARTS_GO_START))
    rows = {}
    for line in lines[start + 1:]:
        if not line.strip():
            if rows:
                break
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4 or cells[0] in ("Part", "---"):
            continue
        place = cells[2].replace("−", "-").replace("…", "..")
        ranges = []
        for axis in ("x", "y"):
            found = re.search(axis + r" ≈ ([-+]?\d+(?:\.\d+)?)(?:\.\.([-+]?\d+(?:\.\d+)?))?", place)
            ranges.append(None if found is None else
                          tuple(sorted(float(value) for value in found.groups() if value is not None)))
        rows[cells[0]] = (ranges[0], ranges[1], place, cells[3].replace("−", "-").replace("…", ".."))
    return rows


class CheckReport:
    """PASS / FAIL / INFO lines in the format check_pinmap.py prints; ALL CHECKS PASSED only without a FAIL."""

    def __init__(self):
        self.failures = 0

    def check(self, passed, text):
        print(("PASS  " if passed else "FAIL  ") + text)
        if not passed:
            self.failures += 1
        return passed

    def info(self, text):
        print("INFO  " + text)

    def run(self, name, function):
        """Run one check function; an exception becomes a FAIL line instead of a crash."""
        try:
            function()
        except Exception as error:  # a check that cannot run has failed
            self.check(False, f"{name}: {type(error).__name__}: {error}")

    def finish(self):
        if self.failures:
            print(f"{self.failures} check(s) FAILED")
            return 1
        print("ALL CHECKS PASSED")
        return 0


def corner_holes(pin_map):
    """The four holes farthest out: outer rows at positions 1 and 28."""
    outer = [row for row in pin_map if row["row"] == "outer"]
    return [row for row in outer if row["position"] in (1, max(r["position"] for r in outer))]


def self_test():
    report = CheckReport()

    def coordinates():
        pin_map = read_pin_map()
        corners = corner_holes(pin_map)
        report.check(len(corners) == 4, f"four corner holes in the section 8 table (found {len(corners)})")
        round_trip = [(row["x"], row["y"]) for row in corners
                      if document_position(*kicad_position(row["x"], row["y"])) != (row["x"], row["y"])]
        report.check(not round_trip, f"document_position(kicad_position(x, y)) == (x, y) at the corners (wrong: {round_trip})")
        upper = [row for row in corners if row["y"] > 0]
        flipped = [(row["x"], row["y"]) for row in upper
                   if not kicad_position(row["x"], row["y"])[1] < BOARD_CENTER_MILLIMETERS[1]]
        report.check(bool(upper) and not flipped,
                     f"a hole with positive document y lies above the board centre in KiCad (y smaller) (wrong: {flipped})")

    def designators():
        bill = read_bill_of_materials()
        parts = read_designator_parts()
        listed = [designator.strip() for row in bill for designator in row["Designator"].split(",")]
        quantity = sum(int(row["Quantity"]) for row in bill)
        report.check(sorted(parts) == sorted(listed) and len(listed) == len(set(listed)),
                     f"read_designator_parts() designators = BOM.csv designators ({len(parts)} vs {len(listed)})")
        report.check(len(parts) == quantity, f"designator count {len(parts)} = sum of Quantity {quantity}")
        report.check(MODULE_HOLES_REFERENCE not in parts,
                     f"BOM.csv does not use the module-holes reference {MODULE_HOLES_REFERENCE}")
        report.check(bool(MODULE_HOLES_SYMBOL), f"module-holes symbol from parts.csv: {MODULE_HOLES_SYMBOL}")

    def library_entries():
        parts = read_designator_parts()
        symbols = {part["Symbol"] for part in parts.values()} | {MODULE_HOLES_SYMBOL}
        footprints = {part["Footprint"] for part in parts.values()} | {read_parts_table()["module"]["Footprint"]}
        missing = sorted({name for name in symbols if not symbol_exists(name)}
                         | {name for name in footprints if not footprint_exists(name)})
        report.check(not missing, f"every Symbol and Footprint resolves to the project library or /usr/share/kicad "
                                  f"(missing: {missing or 'none'})")

    def symbol_pin_reader():
        resistor = symbol_pins("Device:R")
        report.check(resistor == {"1": "~", "2": "~"}, f"symbol_pins('Device:R') = {resistor} (bundled, flattened)")
        parts = read_designator_parts()
        receptacle = symbol_pins(parts["J1"]["Symbol"])
        report.check(len(receptacle) == 25 and receptacle.get("SHIELD") == "SHIELD",
                     f"symbol_pins(J1) has 25 pins, SHIELD among them ({len(receptacle)} pins)")
        mcu = symbol_pins(next(part["Symbol"] for part in parts.values()
                               if part["Manufacturer Part"] == MCU_MANUFACTURER_PART))
        report.check(len(mcu) == 144 and mcu.get("27") == "NRST" and mcu.get("15") == "VLXSMPS",
                     f"symbol_pins(MCU) has 144 pins, 27 = NRST, 15 = VLXSMPS ({len(mcu)} pins)")
        holes = symbol_pins(MODULE_HOLES_SYMBOL)
        rail = sorted({name for number, name in holes.items() if not number.startswith(("L-", "R-"))})
        report.check(len(holes) == 124 and rail == ["RAIL_GND", "VIN"],
                     f"symbol_pins(module holes): 124 pads over all units, rail pads named {rail} ({len(holes)} pads)")
        empty = sorted({part["Symbol"] for part in parts.values() if not symbol_pins(part["Symbol"])})
        report.check(not empty, f"symbol_pins() finds pins for every BOM symbol (none: {empty or 'none'})")

    def pin_tie_table():
        rows = read_pin_tie_rows()
        report.info(f"{PIN_TIES_PATH.name}: {len(rows)} rows")
        bill = read_bill_of_materials()
        symbols = designator_symbols()
        pins_by_designator = {designator: symbol_pins(symbol) for designator, symbol in symbols.items()}
        net_names = pin_tie_net_names()

        bad_kinds = sorted({row["Kind"] for row in rows} - set(PIN_TIE_KINDS))
        report.check(not bad_kinds, f"every Kind is one of {', '.join(PIN_TIE_KINDS)} (other: {bad_kinds or 'none'})")
        identifiers = [row["Identifier"] for row in rows]
        repeated = sorted({name for name in identifiers if identifiers.count(name) > 1})
        report.check(all(identifiers) and not repeated,
                     f"every Identifier is present and unique (repeated: {repeated or 'none'})")
        empty_text = [row["Identifier"] for row in rows if not row["Source"].strip() or not row["Reason"].strip()]
        report.check(not empty_text, f"no Source or Reason is empty (empty: {empty_text or 'none'})")

        # Every pin reference: designator in BOM.csv (or the module holes) and a pin number its symbol has.
        references = []  # (row identifier, reference, place)
        node_uses = {}
        bad_ends = []
        for row in rows:
            kind = row["Kind"]
            if kind in ("same_net", "different_net"):
                references += [(row["Identifier"], row["First"], "First"), (row["Identifier"], row["Second"], "Second")]
            elif kind in ("net_named", "no_connect"):
                references.append((row["Identifier"], row["First"], "First"))
            elif kind == "part_between":
                ends = part_between_ends(row)
                if len(ends) != 2:
                    bad_ends.append(f"{row['Identifier']}: {len(ends)} ends")
                for end in ends:
                    if end.startswith(NODE_PREFIX):
                        if not end[len(NODE_PREFIX):].strip():
                            bad_ends.append(f"{row['Identifier']}: empty node name")
                        node_uses[end] = node_uses.get(end, 0) + 1
                    elif end not in net_names:
                        references.append((row["Identifier"], end, "end"))
        unknown = []
        for identifier, reference, place in references:
            try:
                designator, pin_number = split_pin_reference(reference)
            except ValueError:
                unknown.append(f"{identifier}: {reference!r}")
                continue
            pins = pins_by_designator.get(designator)
            if pins is None or pin_number not in pins:
                unknown.append(f"{identifier}: {reference}")
            elif place == "end" and designator != MODULE_HOLES_REFERENCE and len(pins) < 3:
                bad_ends.append(f"{identifier}: {reference} is a pin of a two-pin part")
        report.check(not unknown, f"every pin reference ({len(references)}) names a BOM designator or "
                                  f"{MODULE_HOLES_REFERENCE} and a pin its symbol has (unknown: {unknown or 'none'})")
        single_nodes = sorted(name for name, count in node_uses.items() if count < 2)
        report.check(not bad_ends and not single_nodes,
                     f"part_between: two ends each, ends are a pin of a part with three or more pins, a module-holes "
                     f"pad, a fixed net name or a node used at least twice (wrong: {bad_ends or 'none'}; "
                     f"node used once: {single_nodes or 'none'})")
        bad_names = [row["Identifier"] for row in rows if row["Kind"] == "net_named" and row["Second"] not in net_names]
        report.check(not bad_names, f"net_named rows name {', '.join(RAIL_NET_NAMES)} or a section 8 signal "
                                    f"(other: {bad_names or 'none'})")
        bad_no_connect = [row["Identifier"] for row in rows if row["Kind"] == "no_connect" and row["Second"]]
        bad_pairs = [row["Identifier"] for row in rows
                     if row["Kind"] in ("same_net", "different_net") and row["First"] == row["Second"]]
        report.check(not bad_no_connect and not bad_pairs,
                     f"no_connect rows leave Second empty; same_net/different_net rows join two different pins "
                     f"(wrong: {bad_no_connect + bad_pairs or 'none'})")

        # part_between: one row per placement of every two-pin part without polarity.
        two_pin_parts = {}
        three_pin_rows = []
        parts_table = read_parts_table()
        for row in bill:
            pins = symbol_pins(parts_table[row["ID"]]["Symbol"])
            if len(pins) == 2 and not has_polarity(pins):
                two_pin_parts[row["Manufacturer Part"]] = int(row["Quantity"])
            elif len(pins) >= 3:
                three_pin_rows.append(row)
        between_counts = {}
        for row in rows:
            if row["Kind"] == "part_between":
                between_counts[row["First"]] = between_counts.get(row["First"], 0) + 1
        not_two_pin = sorted(set(between_counts) - set(two_pin_parts))
        report.check(not not_two_pin, f"part_between rows name the Manufacturer Part of a two-pin part without "
                                      f"polarity (other: {not_two_pin or 'none'})")
        wrong_counts = {part: (between_counts.get(part, 0), quantity) for part, quantity in two_pin_parts.items()
                        if between_counts.get(part, 0) != quantity}
        report.check(not wrong_counts, f"part_between rows per two-pin part without polarity = BOM Quantity, "
                                       f"{len(two_pin_parts)} parts (rows, Quantity wrong: {wrong_counts or 'none'})")

        # role: one row per designator of a part with three or more pins whose BOM row has several designators.
        needing_role = {designator.strip() for row in three_pin_rows if int(row["Quantity"]) > 1
                        for designator in row["Designator"].split(",")}
        role_rows = [row for row in rows if row["Kind"] == "role"]
        role_designators = [row["First"] for row in role_rows]
        report.check(sorted(role_designators) == sorted(needing_role) and all(row["Second"].strip() for row in role_rows),
                     f"one role row with a sentence for each designator of a multi-designator part with three or more "
                     f"pins (needed {sorted(needing_role)}, found {sorted(role_designators)})")
        report.check(read_designator_roles() == {row["First"]: row["Second"] for row in role_rows}
                     and len(read_pin_ties()) == len(rows) - len(role_rows),
                     "read_designator_roles() holds the role rows and read_pin_ties() every other row")

        # Coverage: every pin of every part with a polarity or three or more pins, MCU section 8 pins excepted.
        mentioned = {reference for _, reference, _ in references}
        exempt_mcu_pins = mcu_pins_in_pin_map()
        uncovered = []
        for designator, part in read_designator_parts().items():
            pins = pins_by_designator[designator]
            if len(pins) < 3 and not has_polarity(pins):
                continue
            for pin_number in pins:
                if part["Manufacturer Part"] == MCU_MANUFACTURER_PART and pin_number in exempt_mcu_pins:
                    continue
                if f"{designator}.{pin_number}" not in mentioned:
                    uncovered.append(f"{designator}.{pin_number}")
        report.check(not uncovered, f"every pin of every part with a polarity or three or more pins is in a row, "
                                    f"MCU pins in the section 8 table excepted (missing: {uncovered or 'none'})")

        # Consistency: same_net groups carry at most one name, different_net never inside one group,
        # and a no_connect pin is in no other row.
        parent = {}

        def root(item):
            parent.setdefault(item, item)
            while parent[item] != item:
                parent[item] = parent[parent[item]]
                item = parent[item]
            return item

        for row in rows:
            if row["Kind"] == "same_net":
                parent[root(row["First"])] = root(row["Second"])
            elif row["Kind"] == "net_named":
                parent[root(row["First"])] = root("net " + row["Second"])
        names_by_group = {}
        for item in list(parent):
            if item.startswith("net "):
                names_by_group.setdefault(root(item), set()).add(item[4:])
        clashing = sorted(sorted(names) for names in names_by_group.values() if len(names) > 1)
        joined = [row["Identifier"] for row in rows
                  if row["Kind"] == "different_net" and root(row["First"]) == root(row["Second"])]
        no_connect_pins = {row["First"] for row in rows if row["Kind"] == "no_connect"}
        kind_by_identifier = {row["Identifier"]: row["Kind"] for row in rows}
        reused = sorted(reference for identifier, reference, _ in references
                        if reference in no_connect_pins and kind_by_identifier[identifier] != "no_connect")
        report.check(not clashing and not joined and not reused,
                     f"rows agree: no net carries two names (clash: {clashing or 'none'}), no different_net pair is "
                     f"joined by same_net rows (joined: {joined or 'none'}), no no_connect pin is in another row "
                     f"(reused: {reused or 'none'})")


    def connection_table():
        rows = read_connections()
        with open(CONNECTIONS_PATH, encoding="utf-8", newline="") as handle:
            header = next(csv.reader(handle))
        report.check(header == CONNECTION_COLUMNS, f"connections.csv header is {','.join(CONNECTION_COLUMNS)} (found {header})")
        parts = read_designator_parts()
        microcontroller, derived_mcu_pins = microcontroller_designator(), mcu_pins_in_pin_map()
        by_designator = {}
        for row in rows:
            by_designator.setdefault(row["Designator"], []).append(row)
        pin_problems = []
        for designator, part in parts.items():
            expected = set(symbol_pins(part["Symbol"])) - (derived_mcu_pins if designator == microcontroller else set())
            given = [row["Pin number"] for row in by_designator.get(designator, [])]
            if sorted(given) != sorted(expected):
                repeated = sorted({number for number in given if given.count(number) > 1})
                pin_problems.append(f"{designator} missing {sorted(expected - set(given))} extra "
                                    f"{sorted(set(given) - expected)} repeated {repeated}")
        flags = {designator for designator in by_designator if designator.startswith(POWER_FLAG_PREFIX)}
        strangers = sorted(set(by_designator) - set(parts) - flags)
        report.check(not pin_problems and not strangers,
                     f"one row per symbol pin for each of the {len(parts)} BOM designators, minus the {len(derived_mcu_pins)} "
                     f"section 8 MCU pins; no other designator but {POWER_FLAG_PREFIX} rows "
                     f"(problems: {pin_problems[:4] or 'none'}; unknown designators: {strangers or 'none'})")
        inconsistent = sorted(designator for designator, group in by_designator.items()
                              if len({row["Function"] for row in group}) != 1 or len({row["Block"] for row in group}) != 1)
        unknown_blocks = sorted({row["Block"] for row in rows} - set(CONNECTION_BLOCKS))
        report.check(not inconsistent and not unknown_blocks,
                     f"Function and Block are constant per designator and every Block is a listed block "
                     f"(inconsistent: {inconsistent or 'none'}; unknown blocks: {unknown_blocks or 'none'})")
        wrong_names = sorted(f"{row['Designator']}.{row['Pin number']}" for row in rows
                             if row["Designator"] in parts
                             and row["Pin name"] != symbol_pins(parts[row["Designator"]]["Symbol"]).get(row["Pin number"]))
        flag_problems = sorted(designator for designator in flags for row in by_designator[designator]
                               if row["Pin number"] != "1" or not row["Function"] or not row["Net"] or not row["Source"])
        report.check(not wrong_names and not flag_problems,
                     f"Pin name matches the library symbol; each {POWER_FLAG_PREFIX} row has pin 1, a Function, a net and a "
                     f"Source (wrong pin names: {wrong_names[:6] or 'none'}; flag problems: {flag_problems or 'none'})")
        pin_map = read_pin_map()
        vocabulary = (ALLOWED_NET_WORDS | {row["signal"] for row in pin_map} | set(symbol_pins(MODULE_HOLES_SYMBOL).values())
                      | {name for part in parts.values() for name in symbol_pins(part["Symbol"]).values()})
        nets = {row["Net"] for row in rows if row["Net"] != NO_CONNECT}
        unknown_words = sorted({f"{net}: {word}" for net in nets if net not in vocabulary
                                for word in net.split("_") if word not in vocabulary})
        report.check(not unknown_words, f"every net name is made of words from ALLOWED_NET_WORDS, the section 8 signals and "
                                        f"the library pin names ({len(nets)} nets; unknown: {unknown_words or 'none'})")
        pin_count = {}
        for row in rows:
            if row["Net"] != NO_CONNECT and row["Designator"] not in flags:
                pin_count[row["Net"]] = pin_count.get(row["Net"], 0) + 1
        for _, _, net in derived_pin_nets(pin_map):
            pin_count[net] = pin_count.get(net, 0) + 1
        lonely = sorted(net for net, count in pin_count.items() if count < 2)
        stray_flags = sorted(row["Net"] for designator in flags for row in by_designator[designator]
                             if row["Net"] not in pin_count)
        report.check(not lonely and not stray_flags,
                     f"every net has at least two pins, counting the section 8 hole and MCU pins ({len(pin_count)} nets; "
                     f"single-pin nets: {lonely or 'none'}; flags on a net no part uses: {stray_flags or 'none'})")
        vdd_pins = vdd_pins_from_blocks_document()
        decoupled = [int(match.group(1)) for row in rows
                     if re.search(r"\brow B1\b", row["Source"]) and row["Pin number"] == "1"
                     for match in [re.search(r"\bat MCU VDD pin (\d+)$", row["Function"])] if match]
        report.check(len(vdd_pins) == 13 and sorted(decoupled) == vdd_pins,
                     f"blocks doc B1: one decoupling capacitor per VDD pin of blocks doc section 9 ({len(vdd_pins)} pins; "
                     f"capacitors at {sorted(decoupled)})")

    report.run("coordinates", coordinates)
    report.run("designators", designators)
    report.run("library entries", library_entries)
    report.run("symbol pins", symbol_pin_reader)
    report.run("pin ties", pin_tie_table)
    report.run("connection table", connection_table)

    def fabrication_rules():
        rules = read_fabrication_rules()
        rows = fabrication_rule_rows()
        kinds = sorted({row["Kind"] for row in rows} - {FABRICATION_LIMIT, DESIGN_VALUE})
        report.check(not kinds, f"fabrication-rules.csv: Kind is '{FABRICATION_LIMIT}' or '{DESIGN_VALUE}' "
                                f"({len(rows)} rows; other kinds: {kinds or 'none'})")
        class_rules = {f"{name} {item}" for name in NET_CLASS_NAMES for item in NET_CLASS_PROPERTIES} \
            - {f"{DEFAULT_NET_CLASS} nets"}
        expected_design = set(BOARD_RULES) | class_rules | set(EXTRA_DESIGN_RULES)
        design = {rule for kind, rule in rules if kind == DESIGN_VALUE}
        limits = {rule for kind, rule in rules if kind == FABRICATION_LIMIT}
        report.check(design == expected_design and limits == set(LIMITED_RULES),
                     f"design values: the {len(BOARD_RULES)} board rules, the net-class rows and "
                     f"{len(EXTRA_DESIGN_RULES)} others; fab limits for the {len(LIMITED_RULES)} numeric board rules "
                     f"(design missing {sorted(expected_design - design) or 'none'}, unexpected "
                     f"{sorted(design - expected_design) or 'none'}; limits missing "
                     f"{sorted(set(LIMITED_RULES) - limits) or 'none'}, unexpected "
                     f"{sorted(limits - set(LIMITED_RULES)) or 'none'})")
        unsourced = sorted(f"{row['Kind']}: {row['Rule']}" for row in rows if not row["Source"].strip()
                           or (row["Kind"] == FABRICATION_LIMIT
                               and not (re.search(r"https://\S+", row["Source"])
                                        and re.search(r"\b20\d\d-\d\d-\d\d\b", row["Source"]))))
        report.check(not unsourced, f"every row has a Source; every fab limit cites a page URL and the date it was read "
                                    f"(missing: {unsourced or 'none'})")
        violations = []
        for rule in LIMITED_RULES:
            limit = float(rules[(FABRICATION_LIMIT, rule)])
            value = float(rules[(DESIGN_VALUE, rule)])
            if (value > limit) if rule in MAXIMUM_RULES else (value < limit):
                violations.append(f"{rule}: design {value} against limit {limit}")
        report.check(not violations, f"every design value is at or above its fab minimum (at or below its maximum for "
                                     f"{', '.join(MAXIMUM_RULES)}) (violations: {violations or 'none'})")
        classes = net_classes(rules)
        minimum_track = float(rules[(DESIGN_VALUE, "track width")])
        minimum_clearance = float(rules[(DESIGN_VALUE, "clearance")])
        thin = sorted(name for name, values in classes.items() if values["track width"] < minimum_track
                      or values["clearance"] < minimum_clearance)
        report.check(not thin, f"every net class's track width and clearance are at or above the board minimums "
                               f"{minimum_track} / {minimum_clearance} mm (below: {thin or 'none'})")
        known_nets = {row["Net"] for row in read_connections()} | {net for _, _, net in derived_pin_nets()}
        assigned = [net for values in classes.values() for net in values["nets"]]
        unknown = sorted(set(assigned) - known_nets)
        repeated = sorted({net for net in assigned if assigned.count(net) > 1})
        empty = sorted(name for name, values in classes.items() if name != DEFAULT_NET_CLASS and not values["nets"])
        report.check(not unknown and not repeated and not empty,
                     f"net-class members are nets of the connection table or the section 8 derivation, each in at most "
                     f"one class, every non-default class has members (unknown: {unknown or 'none'}; in two classes: "
                     f"{repeated or 'none'}; empty: {empty or 'none'})")
        supply = set(classes["Supply"]["nets"])
        required_supply = {"VIN", "VBUS_CONNECTOR", "VBUS_PROTECTED", "ORED_SUPPLY", "3V3", "RAIL_GND",
                           "REGULATOR_SWITCH_NODE"}
        report.check(supply == required_supply, f"Supply class = VIN, VBUS, the ORed node, 3V3, rail GND and the "
                                                f"regulator's switch node (Task 6 Step 3) ({sorted(supply)})")

    report.run("fabrication rules", fabrication_rules)

    def placement_table():
        rows = read_placement()
        wanted = set(read_designator_parts()) | set(FIDUCIAL_REFERENCES)
        report.check(set(rows) == wanted, f"placement.csv has one row per BOM designator and per fiducial ({len(rows)} "
                                          f"rows; missing {sorted(wanted - set(rows)) or 'none'}, extra "
                                          f"{sorted(set(rows) - wanted) or 'none'})")
        wrong_zone = sorted(designator for designator, row in rows.items()
                            if (row["Zone"] == FIDUCIAL_ZONE) != (designator in FIDUCIAL_REFERENCES))
        report.check(not wrong_zone, f"Zone {FIDUCIAL_ZONE} exactly on the fiducial rows (wrong: {wrong_zone or 'none'})")
        header = ",".join(PLACEMENT_COLUMNS)
        good = "J1,0,33.5,0,USB-C port,doc"
        broken = {"a bad header": "Designator,X,Y\nJ1,0,0\n",
                  "a repeated designator": f"{header}\n{good}\n{good}\n",
                  "an unknown zone": f"{header}\nJ1,0,33.5,0,Elsewhere,doc\n",
                  "a coordinate that is not a number": f"{header}\nJ1,zero,33.5,0,USB-C port,doc\n",
                  "an empty source": f"{header}\nJ1,0,33.5,0,USB-C port,\n",
                  "a source with an unquoted comma": f"{header}\nJ1,0,33.5,0,USB-C port,doc, section 8\n"}
        accepted = []
        with tempfile.TemporaryDirectory(prefix="gdh-placement-test-") as scratch:
            for name, text in broken.items():
                path = pathlib.Path(scratch) / "placement.csv"
                path.write_text(text, encoding="utf-8")
                try:
                    read_placement(path)
                    accepted.append(name)
                except ValueError:
                    pass
        report.check(not accepted, f"read_placement() raises on {', '.join(broken)} (accepted: {accepted or 'none'})")

    report.run("placement table", placement_table)
    return report.finish()


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        raise SystemExit(__doc__)
    sys.exit(self_test())


UNIT_PREFIXES = {"p": 1e-12, "n": 1e-9, "µ": 1e-6, "u": 1e-6, "m": 1e-3}


def capacitance(value):
    """Farads from a BOM Name such as 100nF, 2.2µF or 220pF."""
    found = re.fullmatch(r"([\d.]+)([pnµum]?)F", value.strip())
    if found is None:
        raise ValueError(f"not a capacitance: {value!r}")
    return float(found.group(1)) * UNIT_PREFIXES.get(found.group(2), 1.0)
