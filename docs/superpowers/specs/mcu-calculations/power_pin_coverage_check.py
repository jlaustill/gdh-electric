#!/usr/bin/env python3
"""Power, strap and oscillator pin coverage check for the circuit-blocks doc (plan Task 1, Step 3).

Usage:
    python3 -I power_pin_coverage_check.py [datasheet.pdf | datasheet.txt] [circuit-blocks.md]

Defaults, relative to the repository root:
    modules/mcu-stm32h725/v0.0.1/datasheets/STM32H725ZGT3.pdf (DS13311 Rev 5)
    docs/superpowers/specs/2026-12-05-mcu-circuit-blocks.md

A PDF is converted with `pdftotext -layout` (poppler-utils, not the Python standard library).
Everything else is the standard library.

Steps:
1. Parse DS13311 Table 8 for the LQFP144 column (the 4th pin-number column).
2. Cross-check pins 1-36 and 73-108 against Figure 8 (LQFP144 pinout), left and right sides.
3. Select every power, strap and oscillator pin.
4. Parse the circuit-blocks doc's section 4 table, third column ("LQFP144 pins"), and assert that each
   selected pin is there.

The first run (2026-12-05) used a scratch copy of this script on a text file made with the same
`pdftotext -layout` command; that text is byte-identical to what the committed PDF gives today.
Moved into the repository in the final-review fix wave (2026-12-06); the logic is unchanged except
that the table headings are found by title instead of by a fixed line number.
"""
import pathlib
import re
import subprocess
import sys

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
DEFAULT_DATASHEET = REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1" / "datasheets" / "STM32H725ZGT3.pdf"
DEFAULT_BLOCKS_DOCUMENT = SCRIPT_DIRECTORY.parent / "2026-12-05-mcu-circuit-blocks.md"


def load_lines(path):
    path = pathlib.Path(path)
    if path.suffix.lower() == ".pdf":
        text = subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True,
                              capture_output=True, text=True).stdout
    else:
        text = path.read_text(encoding="utf-8")
    return text.split("\n")


def find_heading(lines, title, start=0):
    """First line holding the title that is not the table-of-contents entry (same rule as check_pinmap.py)."""
    for index in range(start, len(lines)):
        if title in lines[index] and ". . ." not in lines[index]:
            return index
    raise SystemExit(f"datasheet: heading not found: {title}")


def main():
    datasheet_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DATASHEET
    document_path = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_BLOCKS_DOCUMENT
    ds = load_lines(datasheet_path)
    doc = pathlib.Path(document_path).read_text(encoding="utf-8").split("\n")

    # --- 1. Table 8 ---
    start = find_heading(ds, "Table 8. STM32H725 pin and ball descriptions")
    end = next(i for i, line in enumerate(ds) if i > start and re.search(r"Table 9\.", line))
    pin_id = re.compile(r"^(-|\d{1,3}|[A-Z]{1,2}\d{1,2}(\(\d\))?|\(\d\))$")
    table8 = {}
    for i in range(start, end):
        tokens = ds[i].split()
        if len(tokens) >= 9 and all(pin_id.match(t) for t in tokens[:8]) and tokens[3].isdigit():
            table8.setdefault(int(tokens[3]), tokens[8])
    # Rows whose name pdftotext wraps over three lines (checked by eye in the text), and PC2_C/PC3_C,
    # whose pin number sits on the line above a row with "(2)" in the LQFP144 column.
    wrapped = {10: "PC14-OSC32_IN", 11: "PC15-OSC32_OUT", 25: "PH0-OSC_IN", 26: "PH1-OSC_OUT",
               30: "PC2_C", 31: "PC3_C", 102: "PA13(JTMS/SWDIO)", 107: "PA14(JTCK/SWCLK)",
               108: "PA15(JTDI)", 130: "PB3(JTDO/TRACESWO)", 131: "PB4(NJTRST)"}
    for number, name in wrapped.items():
        table8[number] = name
    missing = [n for n in range(1, 145) if n not in table8]
    print("Table 8 LQFP144 rows parsed:", len(table8), "missing:", missing)

    # --- 2. Figure 8 cross-check (left side pins 1-36, right side 73-108) ---
    figure_start = find_heading(ds, "Figure 8. LQFP144 pinout")
    side = {}
    for line in ds[figure_start:figure_start + 200]:
        match = re.match(r"^\s*(\S+)\s+(\d{1,3})\s+(\d{1,3})\s+(\S+)\s*$", line)
        if match:
            side[int(match.group(2))] = match.group(1)
            side[int(match.group(3))] = match.group(4)
    mismatch = []
    for number, name in sorted(side.items()):
        base = table8[number].split("(")[0].split("-")[0]
        if base != name.split("-")[0]:
            mismatch.append((number, table8[number], name))
    print("Figure 8 side pins compared:", len(side), sorted(side), "mismatches:", mismatch)

    # --- 3. power, strap and oscillator pins ---
    power = re.compile(r"^(VDD|VSS|VCAP|VDDLDO|VSSSMPS|VLXSMPS|VDDSMPS|VFBSMPS|VDD33USB|VDD50USB|VDDA|VSSA"
                       r"|VREF\+|VREF-|VBAT|PDR_ON|NRST|BOOT0)$")
    oscillator = re.compile(r"^(PH0|PH1|PC14|PC15)-OSC")
    required = {n: name for n, name in table8.items() if power.match(name) or oscillator.match(name)}
    groups = {}
    for number, name in required.items():
        groups.setdefault(name.split("-")[0], []).append(number)
    for group in sorted(groups):
        print(f"  {group:9s} x{len(groups[group]):2d}: {sorted(groups[group])}")
    print("required pins:", len(required), "| other pins:", 144 - len(required))

    # --- 4. doc section 4 table ---
    in_section, covered = False, {}
    for line in doc:
        if line.startswith("## 4."):
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section and re.match(r"^\| B\d+ ", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            row = cells[0]
            pins_cell = re.sub(r"\(\d+ pins\)", "", cells[2])  # drop "(13 pins)" counts
            for number in re.findall(r"\b(\d{1,3})\b", pins_cell):
                covered.setdefault(int(number), []).append(row)
    uncovered = sorted(n for n in required if n not in covered)
    extra = sorted(n for n in covered if n not in required)
    print("doc rows with pins:", len({r for rows in covered.values() for r in rows}))
    print("required pins without a row:", [(n, required[n]) for n in uncovered])
    print("pin numbers in the doc that are not power/strap/oscillator pins:", [(n, table8.get(n)) for n in extra])
    passed = not uncovered and not missing and not mismatch
    print("RESULT:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
