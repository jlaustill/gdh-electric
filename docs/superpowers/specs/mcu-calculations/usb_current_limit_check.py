#!/usr/bin/env python3
"""Can the TPS25940A-Q1 ILIM resistor (R18) cap the USB draw at 0.9 A and still carry the module's load?

Run: python3 -I usb_current_limit_check.py   (standard library only)

Cited by `2026-12-05-mcu-usb-c-parts.md` section 5.3 item 4 (ILIM, the USB current-limit evaluation). Written in the
final-review fix wave (2026-12-06) after the owner's answer to final-review M12: "The module limiting USB current to 900 mA
would be a good bonus, but I wouldn't call it a requirement." Owner decision [user condition, 2026-12-06]: no USB
current limit; fault protection at 1.88-2.29 A, R18 stays 42.2 kilohms (Task 7c records it).

Limit, TPS25940-Q1 datasheet SLVSDJ0E (modules/mcu-stm32h725/v0.0.1/datasheets/TPS25940AQRVCTQ1_C2155733.pdf):
- Eq. 4, p. 20: I(LIM) = 89 / R(ILIM), with R(ILIM) in kilohms. Recommended R(ILIM) 16.9-150 kilohms (p. 5).
- Table 7.5, p. 7 (-40...+125 C): 88.7 kilohms gives 0.90 / 0.99 / 1.07 A; 42.2 kilohms gives 1.92 / 2.08 / 2.25 A.
  Larger resistors are scaled from the 88.7 kilohm row (I proportional to 1/R) [analysis].
- Correction (Task 7c, 2026-12-06): the orderable TPS25940AQRVCTQ1 is the TPS25940-Q1 variant (device comparison table,
  p. 3: auto-retry, 0.5 A minimum limit; orderable addendum p. 43, marking 2594AQ). So the 150 kilohm row (0.53-0.63 A),
  marked "Only for TPS25940-Q1/TPS25940L-Q1", does apply. An earlier version of this docstring said it did not. The
  scaling above lands on that row (88.7/150 x 0.90-1.07 A = 0.53-0.63 A) and its spread, 0.63 / 0.53 = 1.19, equals
  the 88.7 kilohm row's, so every figure below and the conclusion are unchanged.
- Resistor error, applied the way the usb-c doc gets 1.88-2.29 A for R18 today: tolerance + TCR x 100 K, as a factor
  (1 +- error) on the current.

Load, from the power-path and circuit-blocks docs:
- 3V3 output cases, circuit-blocks doc section 5 table: 0.77 A (Ta 125 C, thermal policy obeyed, 3V3 hole 500 mA, D1),
  0.87 A (Ta 125 C firmware fault), 0.88 A (Ta 25 C, full speed), 0.92 A (hottest point that still allows VOS0, the
  module's peak). Each includes the 500 mA hole budget.
- VBUS current = 3.3 V x I(OUT) / 93 % / 4.4 V, the power-path doc's basis (section 2.3: 0.97 A at 1.2 A out).
  Sensitivity: 3.42 V (the top of the 3.22-3.42 V set-point window, power-path section 3.2) and 4.3 V at the regulator
  (4.4 V at the connector less the TPS25940A-Q1 and ORing MOSFET drops, about 0.09 V at 0.75 A).
- Start-up: dVdT inrush 23 mA worst into about 13 uF (usb-c doc section 5.3 item 4, dVdT); 3V3 charging current at the
  minimum soft-start time 11 mA for the module alone and 74 mA with 470 uF added at the hole (power-path section 3.2,
  reason 3, with the module at its 82.7 uF high end from `rail_3v3_capacitance.py`), reflected to VBUS through the same
  efficiency.
"""
TABLE_88K7 = (0.90, 0.99, 1.07)
TABLE_42K2 = (1.92, 2.08, 2.25)
TARGET_MAXIMUM = 0.9
TEMPERATURE_SPAN = 100  # K from 25 C to 125 C
SERIES = {
    "Vishay CRCW0805 e3 (1 %, 100 ppm, on the BOM)": 0.01 + 100e-6 * TEMPERATURE_SPAN,
    "ROHM ESR10 EZPF (1 %, 100 ppm, the first pick)": 0.01 + 100e-6 * TEMPERATURE_SPAN,
    "ROHM ESR10 EZPD (0.5 %, 100 ppm)": 0.005 + 100e-6 * TEMPERATURE_SPAN,
    "Panasonic ERA-6AEB (0.1 %, 25 ppm)": 0.001 + 25e-6 * TEMPERATURE_SPAN,
}
E96 = [1.00, 1.02, 1.05, 1.07, 1.10, 1.13, 1.15, 1.18, 1.21, 1.24, 1.27, 1.30, 1.33, 1.37, 1.40, 1.43, 1.47, 1.50]
OPERATING_POINTS = (("Ta 125 C, policy obeyed, hole 500 mA", 0.77), ("Ta 125 C, firmware fault", 0.87),
                    ("Ta 25 C, full speed", 0.88), ("module peak (VOS0 at Tj 105 C)", 0.92))
EFFICIENCY = 0.93


def limit(r_kilohms, error):
    scale = 88.7 / r_kilohms
    return TABLE_88K7[0] * scale * (1 - error), 89 / r_kilohms, TABLE_88K7[2] * scale * (1 + error)


def vbus_current(output_current, output_voltage=3.3, input_voltage=4.4):
    return output_voltage * output_current / EFFICIENCY / input_voltage


def main():
    error = SERIES["Vishay CRCW0805 e3 (1 %, 100 ppm, on the BOM)"]
    print(f"Today, R18 = 42.2 k: {TABLE_42K2[0]*(1-error):.2f}-{TABLE_42K2[2]*(1+error):.2f} A (table row x (1 -+ {error:.0%}))")

    print("\n=== 1. VBUS draw (3.3 V x I / 93 % / VIN)")
    draws = {}
    for label, output in OPERATING_POINTS:
        base = vbus_current(output)
        wide = vbus_current(output, 3.42, 4.3)
        draws[label] = (base, wide)
        print(f"  {label:38s} {output:.2f} A out: {base:.3f} A at 3.3 V / 4.4 V; {wide:.3f} A at 3.42 V / 4.3 V")
    module_start = vbus_current(0.011)
    added_start = vbus_current(0.074)
    print(f"  start-up adders: dVdT inrush 0.023 A (ends before the regulator ramps); 3V3 charging {module_start:.3f} A "
          f"(module), {added_start:.3f} A (470 uF added)")

    print("\n=== 2. Smallest E96 R18 with a limit maximum <= 0.9 A, per series")
    candidates = sorted(set([88.7, 90.9, 93.1, 95.3, 97.6] + [round(m * 100, 1) for m in E96]))  # E96, 88.7-150 k
    for name, series_error in SERIES.items():
        chosen = next(r for r in candidates if limit(r, series_error)[2] <= TARGET_MAXIMUM)
        low, typical, high = limit(chosen, series_error)
        peak_base, peak_wide = draws["module peak (VOS0 at Tj 105 C)"]
        policy_base, _ = draws["Ta 125 C, policy obeyed, hole 500 mA"]
        fault_base, _ = draws["Ta 125 C, firmware fault"]
        print(f"  {name}: {chosen:g} k -> {low:.3f} / {typical:.3f} / {high:.3f} A (minimum / Eq. 4 / maximum)")
        print(f"    minimum minus module peak draw: {1e3*(low-peak_base):+.0f} mA (3.3 V / 4.4 V), "
              f"{1e3*(low-peak_wide):+.0f} mA (3.42 V / 4.3 V); minus the 125 C policy draw {1e3*(low-policy_base):+.0f} mA; "
              f"minus the 125 C fault draw {1e3*(low-fault_base):+.0f} mA")
        hole_base = low * EFFICIENCY * 4.4 / 3.3 - 0.42
        hole_wide = low * EFFICIENCY * 4.3 / 3.42 - 0.42
        print(f"    3V3 hole that this minimum still carries at the module peak (MCU side 0.42 A): "
              f"{1e3*hole_base:.0f} mA (3.3 V / 4.4 V), {1e3*hole_wide:.0f} mA (3.42 V / 4.3 V)")

    print("\n=== 3. The window the limit would have to fit")
    ratio_needed = TARGET_MAXIMUM / draws["module peak (VOS0 at Tj 105 C)"][0]
    print(f"  0.9 A over the module peak draw: {ratio_needed:.3f} (3.3 V / 4.4 V basis)")
    for name, series_error in SERIES.items():
        spread = (TABLE_88K7[2] * (1 + series_error)) / (TABLE_88K7[0] * (1 - series_error))
        print(f"  limit spread maximum / minimum, {name}: {spread:.3f}; best minimum under a 0.9 A maximum "
              f"{TARGET_MAXIMUM/spread:.3f} A")


if __name__ == "__main__":
    main()
