#!/usr/bin/env python3
"""Capacitance on the 3V3 net, nominal and effective, counted from BOM.csv (final-review fix M9, 2026-12-06).

Run: python3 -I rail_3v3_capacitance.py   (standard library only)

Cited by `2026-12-05-mcu-passives.md` section 2.1, `2026-12-05-mcu-power-path-parts.md` section 3.2 (reason 3, inrush)
and `2026-12-05-mcu-footprint-design.md` section 7 (bulk capacitance). The one figure those docs quote is the total line.

Where each capacitor sits comes from the circuit-blocks doc section 4 (rows B1-B16) and the pick tables of the passives
doc (section 2 and section 6) and power-path doc (section 3.6). The script checks that the roles listed for each BOM code
add up to that code's BOM quantity, so a BOM change that is not reflected here stops the script.

Basis [analysis]:
- Nominal: the marked values.
- Effective, low end: the passives doc section 2 table at 125 C, which counts -10 % tolerance, the typical DC-bias curve
  at 3.3 V and the typical temperature curve (rulings R10 / R13). The X8L output capacitor C37 uses TI's own
  "+20 %/-50 %" (TPS62903-Q1 section 9.2.2.3.3.1, p. 26) at -50 %.
- Effective, high end: +10 % tolerance times the largest curve gains the passives doc quotes for these series
  (temperature +1.6 %, bias +2.1 %; section 2.1, B8 window), applied to every X8R part as a bound; C37 at TI's +20 %.
- Not counted: the user's own capacitance at the 3V3 hole, the NRST capacitor (B12, own net) and VCORE (B5).
"""
import csv
import pathlib

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
BOM = REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1" / "BOM.csv"

HIGH_END_FACTOR_X8R = 1.10 * 1.016 * 1.021

# Per BOM code: nominal microfarads, low-end factor at 125 C, high-end factor, and the roles that use the code.
# Role tuple: (count, where, description). where is "direct" (on 3V3 copper), "behind" (on 3V3 through a series part:
# the VDDA bead, the VREF+ 47 ohm, the VBAT diode and resistor) or "other" (not on 3V3).
PARTS = {
    "CGA6P1X8L1C226M250AC": (22.0, 0.50, 1.20, [(1, "direct", "regulator output capacitor C37 (B16)")]),
    "CGA6P3X8R1C106K250AB": (10.0, 9.08 / 10.0, HIGH_END_FACTOR_X8R, [
        (1, "direct", "B1 bulk"), (2, "direct", "B3 VDDSMPS"), (1, "direct", "B10 VDD50USB"),
        (2, "other", "B5 VFBSMPS (VCORE)")]),
    "CGA5L3X8R1E225K160AB": (2.2, 2.03 / 2.2, HIGH_END_FACTOR_X8R, [
        (1, "direct", "B10 VDD33USB"), (1, "behind", "B7 VDDA"), (1, "behind", "B9 VBAT")]),
    "CGA4J3X8R1C105K125AB": (1.0, 0.907, HIGH_END_FACTOR_X8R, [
        (1, "behind", "B8 VREF+"), (3, "other", "LM74700-Q1 U4 ANODE and both CATHODEs (C46-C48)")]),
    "GCJ188R91H104KA01D": (0.1, 0.848, HIGH_END_FACTOR_X8R, [
        (13, "direct", "B1 VDD pins"), (1, "direct", "B10 VDD33USB"),
        (1, "behind", "B7 VDDA"), (1, "behind", "B8 VREF+"), (1, "behind", "B9 VBAT"),
        (3, "other", "B5 VCAP (VCORE)"), (1, "other", "B12 NRST"), (1, "other", "SS/TR C40"),
        (4, "other", "LM74700-Q1 VCAP C41-C44"), (1, "other", "LM74700-Q1 U3 ANODE C45")]),
}


def bom_quantities():
    with open(BOM, encoding="utf-8") as handle:
        return {row["Manufacturer Part"]: int(row["Quantity"]) for row in csv.DictReader(handle, delimiter="\t")}


def main():
    quantities = bom_quantities()
    totals = {where: [0.0, 0.0, 0.0] for where in ("direct", "behind")}
    for code, (nominal, low, high, roles) in PARTS.items():
        counted = sum(count for count, _, _ in roles)
        if quantities.get(code) != counted:
            raise SystemExit(f"{code}: BOM quantity {quantities.get(code)} but the roles here add up to {counted}")
        for count, where, description in roles:
            print(f"  {count:2d} x {nominal:5.1f} uF {code:22s} {where:6s} {description}")
            if where in totals:
                totals[where][0] += count * nominal
                totals[where][1] += count * nominal * low
                totals[where][2] += count * nominal * high
    print()
    for where, label in (("direct", "On 3V3 copper"), ("behind", "Behind series parts (VDDA, VREF+, VBAT)")):
        nominal, low, high = totals[where]
        print(f"{label}: {nominal:.1f} uF nominal, {low:.1f}-{high:.1f} uF effective")
    nominal = sum(t[0] for t in totals.values())
    low = sum(t[1] for t in totals.values())
    high = sum(t[2] for t in totals.values())
    print(f"Total on the 3V3 net: {nominal:.1f} uF nominal, {low:.1f}-{high:.1f} uF effective")
    print(f"Against TPS62903-Q1's 10-100 uF effective output capacitance (p. 5): {100 - high:.1f} uF of headroom at the "
          f"high end for capacitance the user adds at the 3V3 hole")


if __name__ == "__main__":
    main()
