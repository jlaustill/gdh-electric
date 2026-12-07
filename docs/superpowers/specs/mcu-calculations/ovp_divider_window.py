#!/usr/bin/env python3
"""TPS25940A-Q1 OVP divider: trip and re-enable window, the re-enable lockout band, and the OUT-side TVS.

Usage:
    python3 -I ovp_divider_window.py

Needs `pdftotext` (poppler-utils, not the Python standard library) to read the ST SM6TY datasheet's Table 2.
Everything else is the standard library.

Cited by `2026-12-05-mcu-usb-c-parts.md` section 5.3 item 4 (trip and re-enable table, margins, the ESR10 against
ERA-6AEB table, the lockout measures and the owner decision on the lockout band) and section 5.4 (hand-off figures).

Inputs read from repository files:
- the divider values and the OUT-side TVS: BOM.csv rows R16 (IN to OVP), R17 (OVP to GND) and D2,
  modules/mcu-stm32h725/v0.0.1/BOM.csv;
- the TVS rows SM6T6V8AY/CAY and SM6T7V5AY/CAY: ST DS6905 Table 2, p. 3,
  modules/mcu-stm32h725/v0.0.1/datasheets/SM6T7V5AY_C1975643.pdf (the ST family sheet).
Inputs taken from datasheets by reading (cited, not parsed):
- V(OVPR) 0.97 / 0.99 / 1.01 V, V(OVPF) 0.90 / 0.92 / 0.94 V, I(OVP) +-100 nA: TPS25940-Q1 SLVSDJ0E Table 7.5, p. 6
  (datasheets/TPS25940AQRVCTQ1_C2155733.pdf);
- ROHM ESR10 EZPD: +-0.5 %, +-100 ppm/C (+25/-55 C and +25/+125 C), Table 1, p. 1 (datasheets/ESR10EZPF1002_C510098.pdf);
  ROHM guarantees the resistance change after life tests only within 1-2 % (sections 6.5-6.9, p. 4);
- Panasonic ERA-6AEB: +-0.1 %, +-25 ppm/C, 47 ohm to 1 Mohm, E24 and E96 (datasheets/ERA-6AEB1022V_C4131009.pdf, p. 2).

Method [analysis]: the reference, the OVP pin current and the two resistors are all put at the corner that moves the
threshold furthest, the resistors in opposite directions. Temperature corners are 25 C, -40 C (65 K from 25 C) and
125 C (100 K). The TVS breakdown follows ST's note 1: VBR(Tj) = VBR(25 C) x (1 + alpha_T x (Tj - 25)).

Written in the final-review fix wave (2026-12-06), from the Task 7a-2 method. Task 7c (2026-12-06) applies the owner's
decision [user, 2026-12-06]: lockout option 2 with the ERA-6AEB divider (R16 ERA-6AEB5362V 53.6 k, R17 ERA-6AEB1022V
10.2 k) and D2 SM6T7V5AY. Section 1 gives the decided window, section 3 the margins against the BOM's D2, and
section 4 how the pair was found (kept as the record of the owner's option 2).
"""
import csv
import pathlib
import re
import subprocess

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
MODULE = REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1"
TVS_DATASHEET = MODULE / "datasheets" / "SM6T7V5AY_C1975643.pdf"

RISING_REFERENCE = (0.97, 0.99, 1.01)    # V(OVPR) minimum, typical, maximum
FALLING_REFERENCE = (0.90, 0.92, 0.94)   # V(OVPF)
PIN_CURRENT = 100e-9                     # I(OVP), either sign
TEMPERATURE_OFFSETS = (("25 C", 0), ("-40 C", 65), ("125 C", 100))
SAFE_FIVE_VOLT_MAXIMUM = 5.5             # Type-C vSafe5V and the USB 2.0 VBUS Max Limit ECN
DOWNSTREAM_HAND_OFF = 6.5                # USB-C doc section 5.4: downstream parts tolerate >= 6.5 V DC

SERIES = {
    "Panasonic ERA-6AEB (on the BOM)": dict(tolerance=0.001, temperature_coefficient=25e-6),
    "ROHM ESR10 EZPD (comparison only)": dict(tolerance=0.005, temperature_coefficient=100e-6),
}

E96 = [1.00, 1.02, 1.05, 1.07, 1.10, 1.13, 1.15, 1.18, 1.21, 1.24, 1.27, 1.30, 1.33, 1.37, 1.40, 1.43, 1.47, 1.50,
       1.54, 1.58, 1.62, 1.65, 1.69, 1.74, 1.78, 1.82, 1.87, 1.91, 1.96, 2.00, 2.05, 2.10, 2.15, 2.21, 2.26, 2.32,
       2.37, 2.43, 2.49, 2.55, 2.61, 2.67, 2.74, 2.80, 2.87, 2.94, 3.01, 3.09, 3.16, 3.24, 3.32, 3.40, 3.48, 3.57,
       3.65, 3.74, 3.83, 3.92, 4.02, 4.12, 4.22, 4.32, 4.42, 4.53, 4.64, 4.75, 4.87, 4.99, 5.11, 5.23, 5.36, 5.49,
       5.62, 5.76, 5.90, 6.04, 6.19, 6.34, 6.49, 6.65, 6.81, 6.98, 7.15, 7.32, 7.50, 7.68, 7.87, 8.06, 8.25, 8.45,
       8.66, 8.87, 9.09, 9.31, 9.53, 9.76]
E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5,
       8.2, 9.1]
STANDARD_MANTISSAS = sorted(set(E96) | set(E24))


def ohms(text):
    """'49.9kΩ' -> 49900.0"""
    match = re.fullmatch(r"([0-9.]+)\s*([kM]?)Ω", text.strip())
    if not match:
        raise SystemExit(f"BOM value not understood: {text!r}")
    return float(match.group(1)) * {"": 1, "k": 1e3, "M": 1e6}[match.group(2)]


def bom_rows():
    with open(MODULE / "BOM.csv", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def bom_divider():
    values = {}
    for row in bom_rows():
        for designator in row["Designator"].split(","):
            if designator in ("R16", "R17"):
                values[designator] = (ohms(row["Name"]), row["Manufacturer Part"])
    return values["R16"], values["R17"]


def bom_out_side_tvs():
    """D2's Manufacturer Part, as the Table 2 row name (SM6T7V5AY -> SM6T7V5AY)."""
    for row in bom_rows():
        if "D2" in row["Designator"].split(","):
            return row["Manufacturer Part"]
    raise SystemExit("BOM.csv has no D2 row")


def tvs_rows():
    text = subprocess.run(["pdftotext", "-layout", str(TVS_DATASHEET), "-"], check=True,
                          capture_output=True, text=True).stdout
    rows = {}
    for line in text.split("\n"):
        tokens = line.split()
        if tokens and tokens[0] in ("SM6T6V8AY/CAY", "SM6T7V5AY/CAY") and len(tokens) == 15:
            numbers = [float(t) for t in tokens[1:]]
            # IRM 25 C, IRM 85 C, VRM, VBR min, typ, max, IBR mA, VCL, IPP, RD (10/1000), VCL, IPP, RD (8/20), alpha_T
            rows[tokens[0].split("/")[0]] = dict(
                stand_off=numbers[2], breakdown_minimum=numbers[3], breakdown_maximum=numbers[5],
                test_current_milliamperes=numbers[6], clamp_long=numbers[7], current_long=numbers[8],
                clamp_short=numbers[10], current_short=numbers[11], alpha=numbers[13] * 1e-4)
    if len(rows) != 2 or rows.get("SM6T6V8AY", {}).get("breakdown_minimum") != 6.45:
        raise SystemExit(f"SM6TY Table 2 rows not found in {TVS_DATASHEET.name}: {sorted(rows)}")
    return rows


def at_temperature(value, alpha, junction_temperature):
    return value * (1 + alpha * (junction_temperature - 25))


def threshold(top, bottom, reference, pin_current_sign, error):
    resistor_top, resistor_bottom = top * (1 + error), bottom * (1 - error)
    parallel = resistor_top * resistor_bottom / (resistor_top + resistor_bottom)
    return (reference + pin_current_sign * PIN_CURRENT * parallel) * (resistor_top + resistor_bottom) / resistor_bottom


def corners(top, bottom, tolerance, temperature_coefficient, drift=0.0):
    """Per temperature corner: (label, trip low, trip high, re-enable low, re-enable high)."""
    result = []
    for label, offset in TEMPERATURE_OFFSETS:
        error = tolerance + temperature_coefficient * offset + drift
        result.append((label,
                       threshold(top, bottom, RISING_REFERENCE[0], -1, -error),
                       threshold(top, bottom, RISING_REFERENCE[2], +1, +error),
                       threshold(top, bottom, FALLING_REFERENCE[0], -1, -error),
                       threshold(top, bottom, FALLING_REFERENCE[2], +1, +error)))
    return result


def summary(window):
    by_label = {row[0]: row for row in window}
    return dict(trip_minimum=min(r[1] for r in window), trip_maximum_cold=by_label["-40 C"][2],
                trip_maximum_hot=by_label["125 C"][2], trip_maximum=max(r[2] for r in window),
                re_enable_floor=min(r[3] for r in window))


def print_window(title, top, bottom, tolerance, temperature_coefficient, drift=0.0):
    print(f"{title}: {top/1e3:g} k / {bottom/1e3:g} k, ratio {(top+bottom)/bottom:.3f}, nominal trip "
          f"{RISING_REFERENCE[1]*(top+bottom)/bottom:.3f} V")
    window = corners(top, bottom, tolerance, temperature_coefficient, drift)
    for label, trip_low, trip_high, re_low, re_high in window:
        print(f"  {label:6s} trip {trip_low:.3f}-{trip_high:.3f} V   re-enable below {re_low:.3f}-{re_high:.3f} V")
    return summary(window)


def continuous_closing_ratio(tolerance, temperature_coefficient, drift=0.0):
    """Smallest top (bottom 10 k, 10 ohm steps) whose re-enable floor is >= 5.5 V: the Task 7a-2 ceiling method."""
    bottom, top = 10e3, 40e3
    while summary(corners(top, bottom, tolerance, temperature_coefficient, drift))["re_enable_floor"] < SAFE_FIVE_VOLT_MAXIMUM:
        top += 10
    return top, bottom


def standard_tops(bottom):
    """R16 candidates (E24 + E96, 20-150 k) with R17 kept at the BOM value. Changing only R16 keeps the Thevenin
    resistance at the OVP pin within 2 % of the BOM pair's, so the OVP-pin filter capacitor's time constant (and
    `ovp_hot_plug_filter_simulation.py`'s result) carries over."""
    for top_mantissa in STANDARD_MANTISSAS:
        for top_decade in (1e4, 1e5):
            top = round(top_mantissa * top_decade, 6)
            if 20e3 <= top <= 150e3:
                yield top, bottom


def best_closing_pair(bottom, tolerance, temperature_coefficient, drift=0.0):
    """R16 value, R17 unchanged, with re-enable floor >= 5.5 V and the lowest trip maximum."""
    best = None
    for top, bottom in standard_tops(bottom):
        result = summary(corners(top, bottom, tolerance, temperature_coefficient, drift))
        if result["re_enable_floor"] >= SAFE_FIVE_VOLT_MAXIMUM:
            key = (result["trip_maximum"], -bottom)
            if best is None or key < best[0]:
                best = (key, top, bottom, result)
    return best[1], best[2], best[3]


def main():
    (top, top_part), (bottom, bottom_part) = bom_divider()
    print(f"BOM divider: R16 {top_part} {top/1e3:g} k (IN to OVP), R17 {bottom_part} {bottom/1e3:g} k (OVP to GND)")
    print(f"Thevenin resistance at the OVP pin: {top*bottom/(top+bottom)/1e3:.2f} k; divider current at 5 V "
          f"{5/(top+bottom)*1e6:.0f} uA; OVP pin at 18 V in: {18*bottom/(top+bottom):.2f} V")

    print("\n=== 1. Trip and re-enable window of the BOM divider values, per series")
    results = {}
    for name, series in SERIES.items():
        results[name] = print_window(name, top, bottom, **series)
        drifted = summary(corners(top, bottom, drift=0.01, **series))
        print(f"  with an added 1 % resistor drift: trip {drifted['trip_minimum']:.3f} V minimum, "
              f"{drifted['trip_maximum_cold']:.3f} V maximum at -40 C; re-enable floor {drifted['re_enable_floor']:.3f} V")
        results[name + " drift"] = drifted

    tvs = tvs_rows()
    print("\n=== 2. OUT-side TVS candidates (ST DS6905 Table 2, p. 3, note 1)")
    for name, row in tvs.items():
        cold = at_temperature(row["breakdown_minimum"], row["alpha"], -40)
        cold_55 = at_temperature(row["breakdown_minimum"], row["alpha"], -55)
        hot_breakdown_minimum = at_temperature(row["breakdown_minimum"], row["alpha"], 125)
        hot_breakdown_maximum = at_temperature(row["breakdown_maximum"], row["alpha"], 125)
        hot_clamp = at_temperature(row["clamp_long"], row["alpha"], 125)
        hot_clamp_short = at_temperature(row["clamp_short"], row["alpha"], 125)
        row.update(cold=cold)
        print(f"{name}: VRM {row['stand_off']:.2f} V; VBR {row['breakdown_minimum']:.2f}-{row['breakdown_maximum']:.2f} V at "
              f"{row['test_current_milliamperes']:g} mA, alpha_T {row['alpha']*1e4:.1f}e-4/C")
        print(f"  minimum breakdown at -40 C {cold:.3f} V (at -55 C {cold_55:.3f} V; at 125 C {hot_breakdown_minimum:.3f} V)")
        print(f"  at 125 C: maximum breakdown {hot_breakdown_maximum:.2f} V; clamp {hot_clamp:.2f} V at {row['current_long']:g} A "
              f"(10/1000 us), {hot_clamp_short:.2f} V at {row['current_short']:g} A (8/20 us)")

    out_side_tvs = bom_out_side_tvs()
    if out_side_tvs not in tvs:
        raise SystemExit(f"D2 on the BOM ({out_side_tvs}) is not a Table 2 row read here: {sorted(tvs)}")
    print(f"\n=== 3. Margins of the BOM divider values against {out_side_tvs} (D2 on the BOM)")
    old_cold = tvs[out_side_tvs]["cold"]
    for name in SERIES:
        r = results[name]
        print(f"{name}: {1e3*(r['trip_minimum']-SAFE_FIVE_VOLT_MAXIMUM):.0f} mV above 5.5 V; "
              f"{1e3*(old_cold-r['trip_maximum_cold']):.0f} mV below the {old_cold:.3f} V cold TVS minimum; "
              f"{1e3*(DOWNSTREAM_HAND_OFF-r['trip_maximum_hot']):.0f} mV below the 6.5 V hand-off; re-enable floor {r['re_enable_floor']:.3f} V")

    print("\n=== 4. Closing the lockout band (re-enable floor >= 5.5 V at every corner): how the decided pair was found")
    print("Continuous ratio (bottom 10 k, top in 10 ohm steps; the Task 7a-2 ceiling method):")
    for name, series in SERIES.items():
        for drift in (0.0, 0.01):
            if drift and "ERA" in name:
                continue
            c_top, c_bottom = continuous_closing_ratio(drift=drift, **series)
            r = summary(corners(c_top, c_bottom, drift=drift, **series))
            print(f"  {name}{' + 1 % drift' if drift else ''}: ratio {(c_top+c_bottom)/c_bottom:.3f}; trip ceiling "
                  f"-40 C {r['trip_maximum_cold']:.3f} V, 125 C {r['trip_maximum_hot']:.3f} V")
    new = tvs["SM6T7V5AY"]
    print(f"R16 re-picked (E24 + E96), R17 kept at {bottom/1e3:g} k, lowest trip maximum, checked against SM6T7V5AY "
          f"(stand-off {new['stand_off']:.2f} V, cold minimum breakdown {new['cold']:.3f} V):")
    def describe(label, result):
        print(f"    {label}: trip {result['trip_minimum']:.3f}-{result['trip_maximum']:.3f} V (maximum {result['trip_maximum_cold']:.3f} V "
              f"at -40 C, {result['trip_maximum_hot']:.3f} V at 125 C); re-enable floor {result['re_enable_floor']:.3f} V")
        print(f"      margin below the SM6T7V5AY cold minimum breakdown: {1e3*(new['cold']-result['trip_maximum_cold']):.0f} mV; "
              f"trip maximum {'above' if result['trip_maximum'] > new['stand_off'] else 'below'} its {new['stand_off']:.2f} V "
              f"stand-off by {1e3*abs(result['trip_maximum']-new['stand_off']):.0f} mV; "
              f"{'above' if result['trip_maximum'] > DOWNSTREAM_HAND_OFF else 'below'} the 6.5 V hand-off by "
              f"{1e3*abs(result['trip_maximum']-DOWNSTREAM_HAND_OFF):.0f} mV")

    for name, series in SERIES.items():
        p_top, p_bottom, r = best_closing_pair(bottom, **series)
        nominal = RISING_REFERENCE[1] * (p_top + p_bottom) / p_bottom
        print(f"  {name}: {p_top/1e3:g} k / {p_bottom/1e3:g} k (Thevenin {p_top*p_bottom/(p_top+p_bottom)/1e3:.2f} k), "
              f"nominal trip {nominal:.3f} V")
        describe("worst case", r)
        describe("same pair with an added 1 % resistor drift", summary(corners(p_top, p_bottom, drift=0.01, **series)))
        print_window(f"    detail, {name}", p_top, p_bottom, **series)

if __name__ == "__main__":
    main()
