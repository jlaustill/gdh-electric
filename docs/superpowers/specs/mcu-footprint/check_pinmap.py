#!/usr/bin/env python3
"""Check the mcu-stm32h725 pin map against DS13311 (STM32H725 datasheet, Rev 5).

Usage:
    python3 -I check_pinmap.py [footprint-doc.md] [datasheet.pdf | datasheet.txt]

Defaults: ../2026-12-05-mcu-footprint-design.md, relative to this script, and
modules/mcu-stm32h725/v0.0.1/datasheets/STM32H725ZGT3.pdf, relative to the repository root. A PDF is converted with `pdftotext -layout` (poppler-utils).

The script reads the datasheet on its own and trusts nothing the doc says about it:
- LQFP144 pin numbers and I/O structures come from Table 8;
- an alternate function given with "(AFn)" must sit in cell AFn of that pin's own Table 9 row;
- a function given without an AF number must be absent from that pin's Table 9 row and present
  in that pin's own Table 8 entry (an additional function such as an ADC input);
- side, package order and row crossings are computed from the package geometry.
Exit status 0 means every check passed.
"""

import pathlib
import re
import subprocess
import sys

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
DEFAULT_DOCUMENT = SCRIPT_DIRECTORY.parent / "2026-12-05-mcu-footprint-design.md"
REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
DEFAULT_DATASHEET = (REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1" / "datasheets"
                     / "STM32H725ZGT3.pdf")

PITCH_MILLIMETERS = 2.54
POSITIONS_PER_ROW = 28
ROW_X_MILLIMETERS = {("L", "outer"): -26.67, ("L", "inner"): -24.13,
                     ("R", "inner"): 24.13, ("R", "outer"): 26.67}

POWER_AND_CONTROL_NAMES = {
    "VSS", "VDD", "VBAT", "NRST", "BOOT0", "VCAP", "VDDLDO", "VREF+", "VDDA", "VSSA",
    "VSSSMPS", "VLXSMPS", "VDDSMPS", "VFBSMPS", "VDD50USB", "VDD33USB", "PDR_ON",
}
GPIO_NAME_PATTERN = re.compile(r"P[A-K]\d{1,2}(?:_C)?(?![0-9])")
CRYSTAL_PINS = {"PH0", "PH1", "PC14", "PC15"}
ANALOG_ONLY_PINS = {"PC2_C", "PC3_C"}
NON_GPIO_SIGNALS = {"NRST", "BOOT0", "VBAT", "VREF+", "3V3"}
NO_PACKAGE_PIN = {"GND", "3V3"}  # ground plane and regulator output

# Protection-chip signals broken out to inner-row holes (owner decision, item 9, 2026-12-06). They are not MCU
# pins: the LQFP144-pin cell names the chip and its pin, the I/O-structure cell the pin type. Each must sit at its
# hole with exactly these cells and no functions. They replaced inner-row GND holes.
PROTECTION_CHIP_SIGNALS = {
    "USB_CURRENT_MONITOR": (("R", "inner", 28), "U5 TPS25940A-Q1 pin 19 (IMON)", "analog current output"),
    "USB_FAULT": (("R", "inner", 19), "U5 TPS25940A-Q1 pin 20 (FLT)", "open drain, active low"),
    "USB_POWER_GOOD": (("R", "inner", 10), "U5 TPS25940A-Q1 pin 2 (PGOOD)", "open drain, active high"),
    "USB_LOW_CURRENT_MODE": (("L", "inner", 28), "U5 TPS25940A-Q1 pin 1 (DEVSLP)",
                             "input, active high; 10 kΩ pull-down R19"),
    "3V3_POWER_GOOD": (("L", "inner", 19), "U2 TPS62903-Q1 pin 1 (PG)", "open drain, active high"),
}

# Non-FT pins whose Note may give a 5 V range: BOOT0 (structure B) is rated 9 V (DS13311 Table 10); the module's
# ESD diode limits the hole to 0-5 V (circuit-blocks B13, decision D7).
FIVE_VOLT_NOTE_ALLOWED = {"BOOT0"}

# Interfaces that must sit on the outer (breadboard-reachable) rows, each pin with the function
# DS13311 must list for it. The script checks that no pin is in two of them.
OUTER_ROW_INTERFACES = {
    "FDCAN1 (ROM bootloader CAN)": {"PD0": "FDCAN1_RX", "PD1": "FDCAN1_TX"},
    "FDCAN2": {"PB12": "FDCAN2_RX", "PB13": "FDCAN2_TX"},
    "FDCAN3": {"PF7": "FDCAN3_TX", "PF6": "FDCAN3_RX"},
    "USART1 (ROM bootloader)": {"PA9": "USART1_TX", "PA10": "USART1_RX"},
    "USART2 (ROM bootloader)": {"PA2": "USART2_TX", "PA3": "USART2_RX"},
    "USART3 (ROM bootloader)": {"PB10": "USART3_TX", "PB11": "USART3_RX"},
    "SWD + SWO": {"PA13": "SWDIO", "PA14": "SWCLK", "PB3": "TRACESWO"},
    "SPI1 (ROM bootloader)": {"PA4": "SPI1_NSS", "PA5": "SPI1_SCK", "PA6": "SPI1_MISO",
                              "PA7": "SPI1_MOSI"},
    "SPI3 (ROM bootloader)": {"PA15": "SPI3_NSS", "PC10": "SPI3_SCK", "PC11": "SPI3_MISO",
                              "PC12": "SPI3_MOSI"},
    "SPI4 (ROM bootloader)": {"PE11": "SPI4_NSS", "PE12": "SPI4_SCK", "PE13": "SPI4_MISO",
                              "PE14": "SPI4_MOSI"},
    "I2C1 (ROM bootloader)": {"PB6": "I2C1_SCL", "PB9": "I2C1_SDA"},
    "I2C3 (ROM bootloader)": {"PA8": "I2C3_SCL", "PC9": "I2C3_SDA"},
    "USB (ROM bootloader DFU)": {"PA11": "OTG_HS_DM", "PA12": "OTG_HS_DP"},
}
OUTER_ROW_SINGLE_SIGNALS = ["NRST", "BOOT0", "3V3"]

# The debug probe set: these six holes must be consecutive in one outer row, in any order.
DEBUG_CLUSTER = {"GND", "3V3", "PA13", "PA14", "PB3", "NRST"}

# Pairs that must sit side by side in one row.
ADJACENT_PAIRS = [("PD0", "PD1"), ("PB12", "PB13"), ("PF7", "PF6"), ("PA9", "PA10"),
                  ("PA11", "PA12"), ("PC9", "PA8")]

# ROM-bootloader interfaces: every LQFP144 pin that DS13311 Table 8 marks "(boot)", grouped by
# interface (AN2606 Rev 71 Table 143 agrees). USART3 has two pin options. The script checks that the
# union of these pins equals the set of "(boot)" pins it finds in Table 8, and that each interface
# has one option wholly on the outer rows. Table 8 also marks I2C2 (PF0/PF1) and FDCAN1 (PH13/PH14),
# which LQFP144 does not have.
BOOTLOADER_INTERFACES = {
    "USART1": [["PA9", "PA10"]],
    "USART2": [["PA2", "PA3"]],
    "USART3": [["PB10", "PB11"], ["PD8", "PD9"]],
    "FDCAN1": [["PD0", "PD1"]],
    "USB DFU": [["PA11", "PA12"]],
    "I2C1": [["PB6", "PB9"]],
    "I2C3": [["PA8", "PC9"]],
    "SPI1": [["PA4", "PA5", "PA6", "PA7"]],
    "SPI3": [["PC10", "PC11", "PC12", "PA15"]],
    "SPI4": [["PE11", "PE12", "PE13", "PE14"]],
}

# Signals allowed out of package order in their row, or on the side away from their package
# edge. Each is routed under the package body on L4 (placement sketch in the doc).
ROUTING_EXCEPTIONS = {"NRST", "PB3"}

# GND holes per row. The outer rows (the breadboard pins) keep three each, at most 9 signals apart. The inner rows
# gave five of their six to the protection-chip signals (item 9); L inner 10 stays, beside VREF+ and the left edge's
# ADC pins (M1, Task 10).
EXPECTED_GROUND_POSITIONS = {("L", "outer"): [5, 14, 20], ("L", "inner"): [10], ("R", "inner"): [],
                             ("R", "outer"): [9, 16, 26]}
MAXIMUM_SIGNALS_BETWEEN_GROUNDS = 9  # outer rows only
EXPECTED_SIGNAL_COUNT = 105  # 100 MCU signals + the 5 protection-chip signals
EXPECTED_GROUND_COUNT = 7
FUNCTION_ITEM_PATTERN = re.compile(r"^([A-Z][A-Z0-9_]*)(?: \(AF(\d{1,2})\))?$")


# ---------------------------------------------------------------- datasheet: shared

def load_datasheet_lines(path):
    path = pathlib.Path(path)
    if path.suffix.lower() == ".pdf":
        text = subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True,
                              capture_output=True, text=True).stdout
    else:
        text = path.read_text()
    return text.split("\n")


def find_heading(lines, title, start=0):
    """First line holding the table title that is not the table-of-contents entry."""
    for index in range(start, len(lines)):
        if title in lines[index] and ". . ." not in lines[index]:
            return index
    raise SystemExit(f"datasheet: heading not found: {title}")


def is_empty_line(line):
    """pdftotext separates table rows with truly empty lines; lines of spaces sit inside rows."""
    return line.replace("\f", "") == ""


def is_page_furniture(line):
    return ("DS13311" in line or "Pinouts, pin descriptions" in line
            or "STM32H725xE/G" in line)


def name_listed(function, text):
    """True if the function appears in the text as a whole name.

    The text may have pdftotext's line wraps removed, so a name may run straight into the
    next one; it must still not continue into a longer name (ADC1_INP1 inside ADC1_INP16,
    TIM1_CH1 inside TIM1_CH1N, TIM1_BKIN inside TIM1_BKIN_COMP12) or be the tail of one
    (UART1_TX inside LPUART1_TX).
    """
    pattern = r"(?<![A-Z0-9_])" + re.escape(function) + r"(?![0-9A-Z_])"
    return re.search(pattern, text) is not None


# ---------------------------------------------------------------- datasheet: Table 8

TABLE8_ROW_PATTERN = re.compile(
    r"^\s*" + r"\s+".join([r"(\S+)"] * 8)
    + r"(?:\s+(\S+))?\s+(I/O|S|I|O|ANA)\s+(\S+)")


def column_value_above(lines, row_index, column_span):
    """The token on the nearest non-blank line above that overlaps the given span."""
    for index in range(row_index - 1, max(row_index - 4, 0), -1):
        for match in re.finditer(r"\S+", lines[index]):
            if match.start() < column_span[1] and match.end() > column_span[0]:
                return match.group(0)
    return None


def parse_table8(lines):
    """Map LQFP144 pin number -> dict(name, type, structure, text).

    `text` is the pin's own Table 8 entry: alternate and additional functions. Table 8
    separates pin entries with empty lines, but some entries run together (PA11 into PA12).
    Each alternate-function list ends with EVENTOUT, so a run-together block is cut after
    each EVENTOUT line, and each piece goes to the pin row inside it.
    """
    start = find_heading(lines, "Table 8. STM32H725 pin and ball descriptions")
    end = find_heading(lines, "Table 9. STM32H725 pin alternate functions", start)
    pins = {}
    block = []
    for index in range(start, end + 1):
        line = lines[index] if index < end else ""
        if not is_empty_line(line):
            if not (is_page_furniture(line) or "Table 8." in line):
                block.append(index)
            continue
        parse_table8_block(lines, block, pins)
        block = []
    return pins


def parse_table8_block(lines, block, pins):
    rows = {}
    for index in block:
        match = TABLE8_ROW_PATTERN.match(lines[index])
        if match:
            rows[index] = match
    if not rows:
        return
    pieces = [[]]
    for index in block:
        pieces[-1].append(index)
        if "EVENTOUT" in lines[index]:
            pieces.append([])
    if not pieces[-1]:
        pieces.pop()
    # A piece with no pin row (lines after the last EVENTOUT) joins the piece before it.
    merged = []
    for piece in pieces:
        if merged and not any(index in rows for index in piece):
            merged[-1].extend(piece)
        else:
            merged.append(piece)
    for piece in merged:
        piece_rows = [index for index in piece if index in rows]
        signal_rows = [index for index in piece_rows if rows[index].group(10) != "S"]
        owner = signal_rows[0] if len(signal_rows) == 1 else None
        for row_index in piece_rows:
            match = rows[row_index]
            lqfp144_text = match.group(4)
            if not lqfp144_text.isdigit():
                lqfp144_text = column_value_above(lines, row_index, match.span(4)) or ""
            if not lqfp144_text.isdigit():
                continue  # pin absent from LQFP144
            pin_number = int(lqfp144_text)
            if pin_number in pins:
                raise SystemExit(f"datasheet: LQFP144 pin {pin_number} parsed twice")
            text = ""
            if owner == row_index or (owner is None and len(piece_rows) == 1):
                text = " ".join(lines[index][match.end():] if index == row_index
                                else lines[index] for index in piece)
            pins[pin_number] = {
                "name": resolve_pin_name(lines, row_index, match.group(9) or "", match),
                "type": match.group(10), "structure": match.group(11), "text": text,
            }


def resolve_pin_name(lines, index, raw_name, match):
    """Table 8 splits some names over several lines (PC14-/OSC32_IN, PA13 (JTMS/SWDIO))."""
    gpio = GPIO_NAME_PATTERN.match(raw_name)
    if gpio:
        return gpio.group(0)
    if raw_name in POWER_AND_CONTROL_NAMES:
        return raw_name
    # Fragment or missing: take the nearest GPIO name in the name column, nearest line first.
    name_column_start = match.end(8)
    name_column_end = match.start(10)
    for distance in range(0, 4):
        for line_index in (index - distance, index + distance):
            window = lines[line_index][name_column_start - 4:name_column_end]
            found = GPIO_NAME_PATTERN.search(window)
            if found:
                return found.group(0)
    raise SystemExit(f"datasheet: cannot name the Table 8 row at line {index + 1}: {raw_name!r}")


# ---------------------------------------------------------------- datasheet: Table 9

def cluster_fragments(fragments, minimum_overlap):
    """Group (start, end, line, text) fragments into cells, left to right.

    A fragment joins the current cell if it lies inside the cell's span or overlaps it by at
    least `minimum_overlap` characters.
    """
    clusters = []  # (start, end, members)
    for fragment in sorted(fragments):
        if clusters:
            cluster_start, cluster_end, members = clusters[-1]
            overlap = min(cluster_end, fragment[1]) - fragment[0]
            inside = fragment[0] >= cluster_start and fragment[1] <= cluster_end
            if inside or overlap >= minimum_overlap:
                clusters[-1] = (cluster_start, max(cluster_end, fragment[1]), members + [fragment])
                continue
        clusters.append((fragment[0], fragment[1], [fragment]))
    return [(end, members) for _, end, members in clusters]


def parse_table9(lines):
    """Map pin name -> {AF number: cell text}, from the Table 9 alternate-function matrix.

    Cells wrap into fragments of about 7 characters over several lines, and the cells do not
    sit exactly under their AF0...AF15 header labels. Fragments of one cell overlap in x, so
    each row's fragments are grouped into overlapping clusters; a row must give exactly 16
    clusters, which are AF0...AF15 left to right ("-" marks an empty cell). A row that does
    not give 16 is left out, so a claim on that pin fails instead of passing by accident.

    Rows are separated by empty lines. A page artefact can cut a row in two; the piece with no
    pin name joins the next row if it holds the head of that row's EVENTOUT ("EVENTO"),
    otherwise the row before it.
    """
    start = find_heading(lines, "Table 9. STM32H725 pin alternate functions")
    end = find_heading(lines, "Table 10. Voltage characteristics", start)
    headers = [index for index in range(start, end) if "AF0" in lines[index] and "AF15" in lines[index]]
    cells = {}
    unparsed = set()
    for header_index, next_header in zip(headers, headers[1:] + [end]):
        labels = [(match.start(), match.end()) for match in re.finditer(r"AF\d+", lines[header_index])]
        first_column = labels[0][0] - 3
        pin_pattern = re.compile(r"\b(P[A-K]\d{1,2})\b")

        def pin_rows(block):
            return [(index, match.group(1)) for index in block
                    for match in pin_pattern.finditer(lines[index]) if match.start() < first_column]

        blocks, block = [], []
        for index in range(header_index + 1, next_header):
            line = lines[index]
            if is_empty_line(line):
                if block:
                    blocks.append(block)
                block = []
            elif not (is_page_furniture(line) or "Table 9." in line):
                block.append(index)
        if block:
            blocks.append(block)
        first_pin_block = next((number for number, candidate in enumerate(blocks)
                                if pin_rows(candidate)), None)
        if first_pin_block is None:
            continue
        blocks = blocks[first_pin_block:]  # drop the column-heading text under the header

        # Merge pieces with no pin name into a neighbouring row.
        merged = []
        carried = []
        for candidate in blocks:
            if pin_rows(candidate):
                merged.append(carried + candidate)
                carried = []
            elif any(fragment in ("EVENTO", "EVENT") for index in candidate
                     for fragment in lines[index].split()):
                carried.extend(candidate)
            elif merged:
                merged[-1].extend(candidate)
        if carried and merged:
            merged[-1].extend(carried)

        for candidate in merged:
            rows = pin_rows(candidate)
            fragments_by_row = {}
            for index in candidate:
                distances = [abs(row_index - index) for row_index, _ in rows]
                nearest = min(distances)
                tied = [row for row, distance in zip(rows, distances) if distance == nearest]
                starts_next = any(fragment in ("EVENTO", "EVENT") for fragment in lines[index].split())
                owner = (tied[-1] if starts_next else tied[0])[1]
                for fragment in re.finditer(r"\S+", lines[index]):
                    if fragment.start() >= first_column:
                        fragments_by_row.setdefault(owner, []).append(
                            (fragment.start(), fragment.end(), index, fragment.group(0)))
            for owner, fragments in fragments_by_row.items():
                # Fragments of one cell overlap in x; neighbouring cells do not, though
                # pdftotext may let two cells touch by one character. Try the strict rule
                # first, then plain overlap; a row that does not give 16 cells is dropped.
                clusters = None
                for minimum_overlap in (2, 1):
                    candidate_clusters = cluster_fragments(fragments, minimum_overlap)
                    if len(candidate_clusters) == 16:
                        clusters = candidate_clusters
                        break
                if clusters is None:
                    unparsed.add(owner)
                    continue
                cells[owner] = {number: "".join(text for _, _, _, text in
                                                sorted(members, key=lambda item: (item[2], item[0])))
                                for number, (_, members) in enumerate(clusters)}
    for owner in unparsed:
        cells.pop(owner, None)
    return cells


# ---------------------------------------------------------------- datasheet: figure

FIGURE_LINE_PATTERN = re.compile(r"^\s*(\S+)\s+(\d+)\s+(?:LQFP144\s+)?(\d+)\s+(\S+)\s*$")


def parse_lqfp144_figure(lines):
    """Pins 1-36 and 73-108 from the LQFP144 pinout figure, as an independent cross-check."""
    centre = next(index for index, line in enumerate(lines)
                  if re.search(r"\s19\s+LQFP144\s+90\s", line))
    pins = {}
    for line in lines[centre - 20:centre + 20]:
        match = FIGURE_LINE_PATTERN.match(line)
        if match:
            left_name, left_number, right_number, right_name = match.groups()
            pins[int(left_number)] = left_name
            pins[int(right_number)] = right_name
    return pins


def normalise_figure_name(name):
    gpio = GPIO_NAME_PATTERN.match(name)
    return gpio.group(0) if gpio else name


# ---------------------------------------------------------------- package geometry

def package_edge(pin_number):
    """Edge of the LQFP144 with pin 1 at the (-x, +y) corner (doc §8 conventions)."""
    if pin_number <= 36:
        return "left"
    if pin_number <= 72:
        return "bottom"
    if pin_number <= 108:
        return "right"
    return "top"


def perimeter_key(side, pin_number):
    """Order in which a side's rows meet the package, walking from position 1 (-y) upward.

    L rows: bottom edge from the centre to the corner (pins 72 -> 37), up the left edge
    (36 -> 1), then the top edge from the corner to the centre (144 -> 109).
    R rows: bottom edge from the centre to the corner (37 -> 72), up the right edge (73 -> 108),
    then the top edge from the corner to the centre (109 -> 144).
    """
    if side == "L":
        return 72 - pin_number if pin_number <= 72 else 72 + (144 - pin_number)
    return pin_number


def longest_decreasing_run(values):
    """Length of the longest strictly decreasing subsequence (patience sorting)."""
    tails = []
    for value in values:
        negated = -value
        low, high = 0, len(tails)
        while low < high:
            middle = (low + high) // 2
            if tails[middle] < negated:
                low = middle + 1
            else:
                high = middle
        if low == len(tails):
            tails.append(negated)
        else:
            tails[low] = negated
    return len(tails)


# ---------------------------------------------------------------- document

def parse_pin_map(document_text):
    """Rows of the 112-row table, found by its header line."""
    lines = document_text.split("\n")
    header_index = next((index for index, line in enumerate(lines)
                         if line.startswith("| Side | Row | Position |")), None)
    if header_index is None:
        raise SystemExit("document: pin map table header not found")
    rows = []
    for line in lines[header_index + 2:]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        (side, row, position, x_text, y_text, signal, lqfp_text, structure, functions,
         note) = cells
        rows.append({
            "side": side, "row": row, "position": int(position),
            "x": float(x_text.replace("−", "-")), "y": float(y_text.replace("−", "-")),
            "signal": signal.strip("*"), "lqfp144": lqfp_text, "structure": structure,
            "functions": functions, "note": note,
        })
    return rows


BOARD_VIEW_HEADER = "| Position | y (mm) | L outer |"
BOARD_VIEW_COLUMNS = [("L", "outer"), ("L", "inner"), ("R", "inner"), ("R", "outer")]


def parse_board_view(document_text, header=BOARD_VIEW_HEADER, first_signal_column=2):
    """The 28-row board view: | Position | y | L outer | L inner | R inner | R outer |, as {hole: (name, has the (TT)
    mark)}. None when no line starts with `header`. A table without the y column (the module README's) has its first
    signal in column 1."""
    lines = document_text.split("\n")
    header_index = next((index for index, line in enumerate(lines) if line.startswith(header)), None)
    if header_index is None:
        return None
    view = {}
    for line in lines[header_index + 2:]:
        if not line.startswith("|"):
            break
        cells = [cell.strip().strip("*") for cell in line.strip().strip("|").split("|")]
        position = int(cells[0])
        for (side, row), cell in zip(BOARD_VIEW_COLUMNS, cells[first_signal_column:first_signal_column + 4]):
            parts = cell.split(" ")
            view[(side, row, position)] = (parts[0].strip("*"), "(TT)" in parts[1:])
    return view


def board_view_differences(view, rows, holes):
    """(mismatches, wrong marks) of a board view against the pin map rows, over `holes`: the holes whose name in the
    view is not the pin map's signal, and the holes of the view whose (TT) mark is not the pin map's TT structure."""
    table_signals = {(row["side"], row["row"], row["position"]): row["signal"] for row in rows}
    structures = {(row["side"], row["row"], row["position"]): row["structure"] for row in rows}
    mismatches = [hole for hole in holes if (view.get(hole) or (None,))[0] != table_signals.get(hole)]
    wrong_marks = [f"{view[hole][0]} {hole[0]} {hole[1]} {hole[2]}" for hole in holes
                   if hole in view and view[hole][1] != structures.get(hole, "").startswith("TT")]
    return mismatches, wrong_marks


# ---------------------------------------------------------------- checks

class Report:
    def __init__(self):
        self.failures = 0

    def check(self, passed, message):
        print(("PASS  " if passed else "FAIL  ") + message)
        if not passed:
            self.failures += 1


def verify_function(function, alternate_function_number, pin_name, table8_text, table9_cells):
    """None if DS13311 supports the claim, else a short reason."""
    if alternate_function_number is not None:
        cell = table9_cells.get(alternate_function_number, "")
        if name_listed(function, cell):
            return None
        found = [number for number, text in table9_cells.items() if name_listed(function, text)]
        return f"not in AF{alternate_function_number}" + (f" (found in AF{found})" if found else "")
    found = [number for number, text in table9_cells.items() if name_listed(function, text)]
    if found:
        return f"is an alternate function (AF{found}); give its AF number"
    joined = re.sub(r"\s+", "", table8_text)
    if name_listed(function, table8_text) or name_listed(function, joined):
        return None
    return "not in this pin's own Table 8 entry"


def main():
    document_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DOCUMENT
    datasheet_path = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_DATASHEET
    report = Report()

    datasheet_lines = load_datasheet_lines(datasheet_path)
    table8 = parse_table8(datasheet_lines)
    table9 = parse_table9(datasheet_lines)
    figure = parse_lqfp144_figure(datasheet_lines)

    # Datasheet parse sanity.
    report.check(sorted(table8) == list(range(1, 145)),
                 f"DS13311 Table 8: all 144 LQFP144 pins parsed ({len(table8)} found)")
    disagreements = [number for number, name in figure.items()
                     if number in table8 and normalise_figure_name(name) != table8[number]["name"]]
    report.check(len(figure) == 72 and not disagreements,
                 f"LQFP144 figure (pins 1-36, 73-108) agrees with Table 8 "
                 f"({len(figure)} pins compared, disagreements: {disagreements or 'none'})")
    name_to_pin = {entry["name"]: number for number, entry in table8.items()}
    gpio_names = {entry["name"] for entry in table8.values()
                  if entry["type"] == "I/O" and GPIO_NAME_PATTERN.fullmatch(entry["name"])
                  and entry["name"] not in ANALOG_ONLY_PINS}
    report.check(len(gpio_names) == 97, f"LQFP144 GPIO count from Table 8 = {len(gpio_names)} "
                                        f"(expected 97)")
    analog_present = all(table8[name_to_pin[name]]["type"] == "ANA"
                         for name in ANALOG_ONLY_PINS if name in name_to_pin)
    report.check(ANALOG_ONLY_PINS <= set(name_to_pin) and analog_present,
                 "PC2_C and PC3_C present on LQFP144 as analog-only (ANA) pins")
    without_table9 = sorted(gpio_names - set(table9))
    report.check(not without_table9, f"every LQFP144 GPIO has a Table 9 row "
                                     f"(missing: {without_table9 or 'none'})")
    expected_signals = ((gpio_names - CRYSTAL_PINS) | ANALOG_ONLY_PINS | NON_GPIO_SIGNALS
                        | set(PROTECTION_CHIP_SIGNALS))

    # Document table.
    document_text = document_path.read_text()
    rows = parse_pin_map(document_text)
    report.check(len(rows) == 112, f"pin map has {len(rows)} rows (expected 112)")
    holes = {(row["side"], row["row"], row["position"]) for row in rows}
    all_holes = {(side, row, position) for side, row in ROW_X_MILLIMETERS
                 for position in range(1, POSITIONS_PER_ROW + 1)}
    report.check(holes == all_holes and len(holes) == len(rows),
                 "every hole (L/R x outer/inner x positions 1-28) appears exactly once")

    bad_coordinates = []
    for row in rows:
        expected_x = ROW_X_MILLIMETERS.get((row["side"], row["row"]))
        expected_y = round((row["position"] - 14.5) * PITCH_MILLIMETERS, 2)
        if expected_x is None or abs(row["x"] - expected_x) > 0.005 \
                or abs(row["y"] - expected_y) > 0.005:
            bad_coordinates.append((row["side"], row["row"], row["position"]))
    report.check(not bad_coordinates, "x/y match side, row and y = (position - 14.5) x 2.54 mm"
                 + (f"; wrong: {bad_coordinates}" if bad_coordinates else ""))

    signals = [row["signal"] for row in rows if row["signal"] != "GND"]
    grounds = [row for row in rows if row["signal"] == "GND"]
    duplicates = sorted({signal for signal in signals if signals.count(signal) > 1})
    missing = sorted(expected_signals - set(signals))
    unexpected = sorted(set(signals) - expected_signals)
    report.check(len(signals) == EXPECTED_SIGNAL_COUNT and not duplicates,
                 f"signal holes = {len(signals)} (expected {EXPECTED_SIGNAL_COUNT}), duplicates: "
                 f"{duplicates or 'none'}")
    report.check(not missing and not unexpected,
                 f"signals equal the {EXPECTED_SIGNAL_COUNT}-signal list (93 GPIO + PC2_C, PC3_C + NRST, BOOT0, "
                 f"VBAT, VREF+, 3V3 + {len(PROTECTION_CHIP_SIGNALS)} protection-chip signals); missing: "
                 f"{missing or 'none'}, unexpected: {unexpected or 'none'}")
    report.check(len(grounds) == EXPECTED_GROUND_COUNT,
                 f"GND holes = {len(grounds)} (expected {EXPECTED_GROUND_COUNT})")
    report.check(not (set(signals) & CRYSTAL_PINS), "crystal pins PH0/PH1/PC14/PC15 not broken out")

    # Pin numbers, I/O structures and functions, looked up in the datasheet.
    wrong_pin_numbers, wrong_structures, unverified_functions = [], [], []
    function_count = 0
    chip_problems = []
    for row in rows:
        signal = row["signal"]
        if signal in PROTECTION_CHIP_SIGNALS:
            hole, chip_pin, pin_type = PROTECTION_CHIP_SIGNALS[signal]
            found = ((row["side"], row["row"], row["position"]), row["lqfp144"], row["structure"],
                     row["functions"])
            if found != (hole, chip_pin, pin_type, "—"):
                chip_problems.append(f"{signal}: doc {found}, expected {(hole, chip_pin, pin_type, '—')}")
            continue
        if signal in NO_PACKAGE_PIN:
            if row["lqfp144"] != "—":
                wrong_pin_numbers.append(signal)
            if row["structure"] != "—":
                wrong_structures.append(signal)
            continue
        if not row["lqfp144"].isdigit() or name_to_pin.get(signal) != int(row["lqfp144"]):
            wrong_pin_numbers.append(f"{signal} (doc {row['lqfp144']}, "
                                     f"Table 8 {name_to_pin.get(signal)})")
            continue
        entry = table8[int(row["lqfp144"])]
        expected_structure = "—" if entry["structure"] == "-" else entry["structure"]
        if row["structure"] != expected_structure:
            wrong_structures.append(f"{signal} (doc {row['structure']}, Table 8 "
                                    f"{expected_structure})")
        if row["functions"] in ("—", ""):
            continue
        for item in row["functions"].split(", "):
            function_count += 1
            match = FUNCTION_ITEM_PATTERN.match(item)
            if not match:
                unverified_functions.append(f"{signal}: unreadable item {item!r}")
                continue
            number = int(match.group(2)) if match.group(2) else None
            reason = verify_function(match.group(1), number, signal, entry["text"],
                                     table9.get(signal, {}))
            if reason:
                unverified_functions.append(f"{signal}: {item} {reason}")
    report.check(not chip_problems, f"the {len(PROTECTION_CHIP_SIGNALS)} protection-chip signals sit at their "
                 f"inner-row holes, each naming its chip pin and pin type, no functions"
                 + (f"; wrong: {chip_problems}" if chip_problems else ""))
    report.check(not wrong_pin_numbers, "every LQFP144 pin number matches Table 8"
                 + (f"; wrong: {wrong_pin_numbers}" if wrong_pin_numbers else ""))
    report.check(not wrong_structures, "every I/O structure matches Table 8"
                 + (f"; wrong: {wrong_structures}" if wrong_structures else ""))
    report.check(not unverified_functions,
                 f"every function in the map ({function_count}) is in the pin's own Table 9 cell "
                 f"(AF given) or own Table 8 entry (no AF)"
                 + (f"; failed: {unverified_functions}" if unverified_functions else ""))
    false_five_volt = [row["signal"] for row in rows if "5 V" in row["note"]
                       and not row["structure"].startswith("FT") and row["signal"] not in FIVE_VOLT_NOTE_ALLOWED]
    report.check(not false_five_volt, "no Note claims 5 V on a pin that is not FT (BOOT0's rated 0-5 V hole range "
                                      "excepted)"
                 + (f"; wrong: {false_five_volt}" if false_five_volt else ""))
    tolerant_pins = [row for row in rows if row["structure"].startswith("TT")]
    print(f"INFO  TT holes (4.0 V max, Table 10): "
          + ", ".join(f"{row['signal']} {row['side']} {row['row']} {row['position']}"
                      for row in tolerant_pins))

    # Outer-row interfaces.
    by_signal = {row["signal"]: row for row in rows if row["signal"] != "GND"}
    for interface, pin_functions in OUTER_ROW_INTERFACES.items():
        problems = []
        for pin, function in pin_functions.items():
            row = by_signal.get(pin)
            if row is None:
                problems.append(f"{pin} missing")
                continue
            if row["row"] != "outer":
                problems.append(f"{pin} on inner row")
            cells = table9.get(pin, {})
            in_table9 = any(name_listed(function, text) for text in cells.values())
            in_table8 = name_listed(function, re.sub(r"\s+", "", table8[name_to_pin[pin]]["text"]))
            if not (in_table9 or in_table8):
                problems.append(f"{pin} has no {function} in its Table 8/9 rows")
        placement = ", ".join(f"{pin}={function} {by_signal[pin]['side']}"
                              f"{by_signal[pin]['position']}"
                              for pin, function in pin_functions.items() if pin in by_signal)
        report.check(not problems, f"outer row: {interface}: {placement}"
                     + (f"; problems: {problems}" if problems else ""))
    interface_pins = [pin for pin_functions in OUTER_ROW_INTERFACES.values()
                      for pin in pin_functions]
    shared_pins = sorted({pin for pin in interface_pins if interface_pins.count(pin) > 1})
    report.check(not shared_pins, f"the {len(OUTER_ROW_INTERFACES)} outer-row interfaces share no "
                                  f"pin ({len(interface_pins)} pins, shared: "
                                  f"{shared_pins or 'none'})")
    for signal in OUTER_ROW_SINGLE_SIGNALS:
        row = by_signal.get(signal)
        report.check(row is not None and row["row"] == "outer",
                     f"outer row: {signal}" + (f" at {row['side']}{row['position']}" if row else ""))

    # Debug cluster.
    cluster_ok = False
    for side, row_name in ROW_X_MILLIMETERS:
        if row_name != "outer":
            continue
        ordered = sorted((row for row in rows if row["side"] == side and row["row"] == row_name),
                         key=lambda row: row["position"])
        names = [row["signal"] for row in ordered]
        for start in range(len(names) - len(DEBUG_CLUSTER) + 1):
            window = names[start:start + len(DEBUG_CLUSTER)]
            if set(window) == DEBUG_CLUSTER:
                cluster_ok = True
                print(f"INFO  debug cluster at {side} outer {start + 1}-{start + len(window)}: "
                      + ", ".join(window))
    report.check(cluster_ok, "GND, 3V3, SWDIO, SWCLK, SWO and NRST are six consecutive holes in "
                             "one outer row")

    # Adjacency.
    def neighbours(row):
        return [other for other in rows if other["side"] == row["side"]
                and other["row"] == row["row"]
                and abs(other["position"] - row["position"]) == 1]

    for first, second in ADJACENT_PAIRS:
        first_row, second_row = by_signal.get(first), by_signal.get(second)
        adjacent = (first_row is not None and second_row is not None
                    and second_row in neighbours(first_row))
        report.check(adjacent, f"{first}/{second} side by side in one row")
    for signal, label in (("PA12", "the USB D-/D+ pair"), ("VREF+", "VREF+"), ("3V3", "3V3")):
        group = [by_signal.get(signal)] + ([by_signal.get("PA11")] if signal == "PA12" else [])
        has_ground = any(other["signal"] == "GND" for row in group if row
                         for other in neighbours(row))
        report.check(has_ground, f"a GND hole sits next to {label}")

    # Ground spread.
    for side, row_name in ROW_X_MILLIMETERS:
        ordered = sorted((row for row in rows if row["side"] == side and row["row"] == row_name),
                         key=lambda row: row["position"])
        ground_positions = [row["position"] for row in ordered if row["signal"] == "GND"]
        longest_run = run = 0
        for row in ordered:
            run = 0 if row["signal"] == "GND" else run + 1
            longest_run = max(longest_run, run)
        expected_positions = EXPECTED_GROUND_POSITIONS[(side, row_name)]
        if row_name == "outer":
            report.check(ground_positions == expected_positions
                         and longest_run <= MAXIMUM_SIGNALS_BETWEEN_GROUNDS,
                         f"{side} {row_name}: GND at {ground_positions} (expected {expected_positions}), longest "
                         f"run of signals without GND = {longest_run} (limit {MAXIMUM_SIGNALS_BETWEEN_GROUNDS})")
        else:
            report.check(ground_positions == expected_positions,
                         f"{side} {row_name}: GND at {ground_positions} (expected {expected_positions}; the inner "
                         f"rows carry the protection-chip signals, no run limit), longest run = {longest_run}")

    # Side against package edge, package order within each row, crossings between rows.
    traced = [row for row in rows if row["lqfp144"].isdigit()]
    wrong_side = []
    for row in traced:
        if row["signal"] in ROUTING_EXCEPTIONS:
            continue
        edge = package_edge(int(row["lqfp144"]))
        if (edge == "left" and row["side"] != "L") or (edge == "right" and row["side"] != "R"):
            wrong_side.append(f"{row['signal']} ({edge} edge, side {row['side']})")
    for edge in ("bottom", "top"):
        on_edge = [row for row in traced if package_edge(int(row["lqfp144"])) == edge
                   and row["signal"] not in ROUTING_EXCEPTIONS]
        left_pins = [int(row["lqfp144"]) for row in on_edge if row["side"] == "L"]
        right_pins = [int(row["lqfp144"]) for row in on_edge if row["side"] == "R"]
        # Bottom edge numbers rise toward +x, top edge numbers rise toward -x.
        if left_pins and right_pins:
            split_ok = (max(left_pins) < min(right_pins) if edge == "bottom"
                        else min(left_pins) > max(right_pins))
            if not split_ok:
                wrong_side.append(f"{edge} edge split is not clean")
    report.check(not wrong_side, "every signal is on the side its package edge faces (bottom and "
                                 "top edges split once); exceptions: "
                                 + ", ".join(sorted(ROUTING_EXCEPTIONS))
                 + (f"; wrong: {wrong_side}" if wrong_side else ""))
    for side in ("L", "R"):
        side_rows = [row for row in traced if row["side"] == side
                     and row["signal"] not in ROUTING_EXCEPTIONS]
        within_row = 0
        for row_name in ("outer", "inner"):
            ordered = sorted((row for row in side_rows if row["row"] == row_name),
                             key=lambda row: row["position"])
            keys = [perimeter_key(side, int(row["lqfp144"])) for row in ordered]
            within_row += sum(1 for first in range(len(keys)) for second in range(first + 1, len(keys))
                              if keys[first] > keys[second])
        by_key = sorted(side_rows, key=lambda row: perimeter_key(side, int(row["lqfp144"])))
        positions = [row["position"] for row in by_key]
        between_rows = sum(1 for first in range(len(positions))
                           for second in range(first + 1, len(positions))
                           if positions[first] > positions[second])
        layers = longest_decreasing_run(positions)
        report.check(within_row == 0,
                     f"side {side}: each row in package order (inversions within rows = "
                     f"{within_row}, exceptions excluded)")
        report.check(layers <= 2,
                     f"side {side}: crossings between the two rows = {between_rows}; longest "
                     f"mutually crossing set = {layers} traces, so two signal layers suffice "
                     f"(outer row on one, inner row on the other)")

    # Bootloader interfaces. The constant must cover exactly the pins Table 8 marks "(boot)";
    # pins are compared, not function names, because the OTG_HS column bleeds into the PA9-PA12
    # names in the text layout.
    boot_pins = {table8[number]["name"] for number in table8
                 if "(boot)" in re.sub(r"\s+", "", table8[number]["text"])}
    listed_boot_pins = {pin for options in BOOTLOADER_INTERFACES.values()
                        for option in options for pin in option}
    report.check(boot_pins == listed_boot_pins,
                 f"BOOTLOADER_INTERFACES covers exactly the {len(boot_pins)} LQFP144 pins Table 8 "
                 f"marks (boot)"
                 + (f"; missing from the constant: {sorted(boot_pins - listed_boot_pins)}"
                    if boot_pins - listed_boot_pins else "")
                 + (f"; not marked in Table 8: {sorted(listed_boot_pins - boot_pins)}"
                    if listed_boot_pins - boot_pins else ""))
    for interface, options in BOOTLOADER_INTERFACES.items():
        present = [option for option in options if all(pin in by_signal for pin in option)]
        outer = [option for option in present
                 if all(by_signal[pin]["row"] == "outer" for pin in option)]
        report.check(bool(outer), f"bootloader {interface}: present "
                                  f"{'/'.join('+'.join(option) for option in present) or 'no'}; "
                                  f"on outer rows: "
                                  f"{'/'.join('+'.join(option) for option in outer) or 'no'}")

    edges = ("left", "bottom", "right", "top")
    for side in ("L", "R"):
        counts = [f"{edge} {sum(1 for row in traced if row['side'] == side and package_edge(int(row['lqfp144'])) == edge)}"
                  for edge in edges]
        print(f"INFO  side {side} signals by package edge: " + ", ".join(counts))

    # Board view agrees with the table.
    view = parse_board_view(document_text)
    if view is not None:
        mismatches, wrong_marks = board_view_differences(view, rows, all_holes)
        report.check(not mismatches, "board view agrees with the 112-row table"
                     + (f"; mismatches: {sorted(mismatches)}" if mismatches else ""))
        report.check(not wrong_marks, "board view marks (TT) on exactly the TT holes of the table"
                     + (f"; wrong: {wrong_marks}" if wrong_marks else ""))

    print(f"\n{'ALL CHECKS PASSED' if report.failures == 0 else f'{report.failures} CHECK(S) FAILED'}")
    return 0 if report.failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
