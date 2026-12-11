#!/usr/bin/env python3
"""Does the SMPS inductor L1 keep 1.7 A of saturation current when it is hot?

Run: python3 -I smps_inductor_hot_saturation.py   (standard library only)
Tests: test_smps_inductor_hot_saturation.py

Cited by `2026-12-05-mcu-passives.md` section 3 and section 8 item 5, and by `2026-12-05-mcu-footprint-design.md`
section 9 (owner to-do 3). Written 2026-12-11.

Result:
- TDK's product page for TFM252012ALMA2R2MTAA gives the inductance against DC current at four ambient temperatures.
  The inductance is 30 % below its value at 0 A at 3.17 A (20 C), at 2.64 A (110 C) and at 2.46 A (150 C).
- The module needs 1.7 A at 125 C. The saturation current falls as the temperature rises, so the 125 C figure lies
  between 2.46 A and 2.64 A [inferred from the order of the four curves]. The 150 C figure is 1.45 times the need.
- At 1.7 A the inductance is 1.93 uH at 20 C, 1.93 uH at 110 C and 1.92 uH at 150 C. Heat hardly moves it there.
- TDK marks the graphs "for reference only" and does not guarantee them. The script reads them as typical curves:
  the 20 C curve agrees with TDK's typical rating of 3.3 A and not with the guaranteed 2.8 A [inferred].

Sources:
- TDK product page for TFM252012ALMA2R2MTAA (product.tdk.com, read 2026-12-11 in a browser session). Graph "DC Bias
  Characteristic", GRAPH SETTINGS, "Amb. Temp." -55 / 20 / 110 / 150 C. The files are the page's own "Download data as
  CSV" export: ../mcu-passives-research/TFM252012ALMA2R2MTAA-tdk-dc-bias-at-*.csv. Above the graphs the page says:
  "This data is for reference only and does not guarantee product characteristics."
- The same page, rating rows: "Rated Current (L Change) [Typ.] 3.3A (30% Down)" and "[Max.] 2.8A (30% Down)". TDK's
  sheet (modules/mcu-stm32h725/v0.0.1/datasheets/TFM252012ALMA2R2MTAA_C404804.pdf, p. 1) gives the same two figures.
- The need: `2026-12-05-mcu-circuit-blocks.md` row B4. Isat at least 1.7 A at a 30 % drop (ST, AN5419), and the same
  at 125 C, or an owner-accepted figure of at least 1.0 A.

Method [analysis]:
- Each hot curve has four points, 1 A apart. The script joins them with straight lines. The slope grows from one
  segment to the next in every curve, so a straight line lies under the curve and gives the smaller current.
  The 20 C curve shows the size of this: the lines give 3.17 A where TDK states 3.3 A typical.
- The 30 % drop is counted from the inductance at 0 A of the same curve. That inductance is higher when hot
  (2.18 uH at 20 C, 2.35 uH at 150 C), so the report also prints the inductance at 1.7 A in microhenries.
- Estimate of a guaranteed hot figure: the guaranteed 2.8 A at 20 C, times the ratio of the hot curve to the 20 C
  curve. This is not a TDK figure. TDK guarantees no saturation current above 20 C.
"""
import pathlib
import re
import typing

CURVE_FOLDER = pathlib.Path(__file__).resolve().parent.parent / "mcu-passives-research"
CURVE_FILES = ("TFM252012ALMA2R2MTAA-tdk-dc-bias-at-minus-55C.csv", "TFM252012ALMA2R2MTAA-tdk-dc-bias-at-20C.csv",
               "TFM252012ALMA2R2MTAA-tdk-dc-bias-at-110C.csv", "TFM252012ALMA2R2MTAA-tdk-dc-bias-at-150C.csv")
INDUCTANCE_DROP = 0.30                    # the drop that defines the saturation current (TDK: "30% Down")
REQUIRED_SATURATION_CURRENT = 1.7         # amperes, circuit-blocks document row B4
OWNER_ACCEPTANCE_FLOOR = 1.0              # amperes, the lowest figure the owner may accept (same row)
RATED_CURRENT_GUARANTEED = 2.8            # amperes, TDK's "[Max.] 2.8A (30% Down)", at 20 C
RATED_CURRENT_TYPICAL = 3.3               # amperes, TDK's "[Typ.] 3.3A (30% Down)", at 20 C
REFERENCE_TEMPERATURE = 20.0              # degrees C, the ambient temperature of TDK's ratings curve
ZONE_TEMPERATURE = (133.0, 143.0)         # degrees C at L1 when the air is at 125 C (passives document, section 3)

LABEL = re.compile(r'^"(?P<part>[A-Z0-9-]+)\(Amb\. Temp\. = (?P<temperature>-?\d+(?:\.\d+)?) °C\)"$')
COLUMNS = '"DC/A","Inductance/H"'             # the column names of a DC bias export
POINT = re.compile(r'^"(?P<current>[-+0-9.E]+)","(?P<inductance>[-+0-9.E]+)"$')


class Curve(typing.NamedTuple):
    part: str
    ambient_temperature: float            # degrees C
    points: list                          # [(amperes, henries), ...] in the order of the file


def read_curve(text):
    """The curve in one TDK "Download data as CSV" export of a DC bias graph."""
    lines = [line.strip() for line in text.splitlines()]
    label, points = None, []
    for line in lines:
        label = LABEL.match(line) or label
        point = POINT.match(line)
        if point:
            points.append((float(point["current"]), float(point["inductance"])))
    if label is None or COLUMNS not in lines or not points:
        raise ValueError(f"not a TDK DC bias export: it needs a label with the ambient temperature, the columns "
                         f"{COLUMNS} and points")
    return Curve(label["part"], float(label["temperature"]), points)


def committed_curves():
    """The curves of the committed TDK files, coldest first."""
    curves = [read_curve((CURVE_FOLDER / name).read_text(encoding="utf-8")) for name in CURVE_FILES]
    return sorted(curves, key=lambda curve: curve.ambient_temperature)


def current_at_inductance_drop(points, drop):
    """The DC current, in amperes, at which the inductance is `drop` (a fraction) below its value at the first
    point. Straight lines join the points. None when the curve ends before the drop."""
    target = points[0][1] * (1 - drop)
    for (current, inductance), (next_current, next_inductance) in zip(points, points[1:]):
        if inductance >= target > next_inductance:
            return current + (next_current - current) * (inductance - target) / (inductance - next_inductance)
    return None


def inductance_at_current(points, current):
    """The inductance at a DC current, by straight lines between the points. None outside the curve."""
    for (low, inductance), (high, next_inductance) in zip(points, points[1:]):
        if low <= current <= high:
            return inductance + (next_inductance - inductance) * (current - low) / (high - low)
    return None


def saturation_current(curve):
    return current_at_inductance_drop(curve.points, INDUCTANCE_DROP)


def curve_at(temperature):
    return next(curve for curve in committed_curves() if curve.ambient_temperature == temperature)


def margin_at_the_hottest_curve():
    """The saturation current of the hottest committed curve, as a multiple of the current the module needs."""
    return saturation_current(committed_curves()[-1]) / REQUIRED_SATURATION_CURRENT


def scaled_guaranteed_current(temperature):
    """An estimate, in amperes: TDK's guaranteed rating at 20 C, times the ratio of the curve at `temperature` to the
    20 C curve. TDK gives no guaranteed figure for a hot part."""
    ratio = saturation_current(curve_at(temperature)) / saturation_current(curve_at(REFERENCE_TEMPERATURE))
    return RATED_CURRENT_GUARANTEED * ratio


def verdict(lowest_hot_current):
    """The result for a hot saturation current in amperes, by row B4: at least 1.7 A passes, and from 1.0 A up to
    1.7 A the owner must accept the figure."""
    if lowest_hot_current >= REQUIRED_SATURATION_CURRENT:
        return "PASS"
    if lowest_hot_current >= OWNER_ACCEPTANCE_FLOOR:
        return "OWNER ACCEPTANCE NEEDED"
    return "FAIL"


def main():
    curves = committed_curves()
    reference = saturation_current(curve_at(REFERENCE_TEMPERATURE))

    print(f"=== 1. TDK's curves for {curves[0].part}: inductance against DC current (for reference only)")
    print("  ambient   L at 0 A   30 % drop at   against 20 C   L at 1.7 A")
    for curve in curves:
        current = saturation_current(curve)
        at_need = inductance_at_current(curve.points, REQUIRED_SATURATION_CURRENT)
        print(f"  {curve.ambient_temperature:5.0f} C   {curve.points[0][1]*1e6:.3f} uH   {current:.2f} A         "
              f"{current/reference:5.2f}          {at_need*1e6:.2f} uH")
    print(f"  TDK states {RATED_CURRENT_TYPICAL} A typical at 20 C. Straight lines between its five points give "
          f"{reference:.2f} A, so the lines read low.")

    hot = [curve for curve in curves if curve.ambient_temperature > REFERENCE_TEMPERATURE]
    lowest = min(saturation_current(curve) for curve in hot)
    print(f"\n=== 2. Against the need: {REQUIRED_SATURATION_CURRENT} A at 125 C "
          f"(L1 sits at {ZONE_TEMPERATURE[0]:.0f} to {ZONE_TEMPERATURE[1]:.0f} C then)")
    for curve in hot:
        current = saturation_current(curve)
        print(f"  {curve.ambient_temperature:.0f} C: {current:.2f} A, {current/REQUIRED_SATURATION_CURRENT:.2f} "
              f"times the need. Heat takes {(1 - current/reference)*100:.0f} % off the 20 C curve. The need allows "
              f"{(1 - REQUIRED_SATURATION_CURRENT/RATED_CURRENT_GUARANTEED)*100:.0f} % off the guaranteed 2.8 A.")
    print("  The 125 C figure lies between the two [inferred: the current falls from curve to curve as heat rises].")
    print(f"  Lowest hot figure {lowest:.2f} A against {REQUIRED_SATURATION_CURRENT} A: {verdict(lowest)} on TDK's "
          f"reference curves, which TDK does not guarantee.")

    print("\n=== 3. Estimate of a guaranteed hot figure (not a TDK figure)")
    for curve in hot:
        estimate = scaled_guaranteed_current(curve.ambient_temperature)
        print(f"  {curve.ambient_temperature:.0f} C: {RATED_CURRENT_GUARANTEED} A x "
              f"{saturation_current(curve)/reference:.3f} = {estimate:.2f} A, "
              f"{estimate/REQUIRED_SATURATION_CURRENT:.2f} times the need")


if __name__ == "__main__":
    main()
