#!/usr/bin/env python3
"""Copper track temperature rise from the IPC-2221 design chart formula.

Run: python3 -I track_temperature_rise.py --self-test   (standard library only)
     python3 -I track_temperature_rise.py CURRENT_A WIDTH_MM [--ounces 1] [--internal]

Cited by `modules/mcu-stm32h725/v0.0.1/kicad/fabrication-notes.md` ("Track widths") and used by the KiCad plan's Task 9
board check. The footprint doc section 8 ("3V3 pour") sizes the 3V3-hole bus with the same formula.

IPC-2221 (the curve fit to its conductor-sizing chart, section 6.2):
    I = k x dT^0.44 x A^0.725
with I in amperes, dT the rise in kelvin, A the cross-section in square mils, k = 0.048 for external layers and 0.024 for
internal layers. One ounce of copper is 1.378 mil (35 um) thick.
"""
import argparse
import math
import sys

MILS_PER_MILLIMETER = 1000 / 25.4
MILS_PER_OUNCE = 1.378
EXTERNAL_CONSTANT = 0.048
INTERNAL_CONSTANT = 0.024
RISE_EXPONENT = 0.44
AREA_EXPONENT = 0.725


def layer_constant(internal_layer):
    return INTERNAL_CONSTANT if internal_layer else EXTERNAL_CONSTANT


def temperature_rise_kelvin(current_amperes, width_millimeters, copper_ounces, internal_layer):
    """Rise above the board, in kelvin, of a track carrying current_amperes continuously."""
    area_square_mils = width_millimeters * MILS_PER_MILLIMETER * copper_ounces * MILS_PER_OUNCE
    carried_at_one_kelvin = layer_constant(internal_layer) * area_square_mils ** AREA_EXPONENT
    return (current_amperes / carried_at_one_kelvin) ** (1 / RISE_EXPONENT)


def width_for_rise_millimeters(current_amperes, rise_kelvin, copper_ounces, internal_layer):
    """Width, in millimeters, at which current_amperes raises the track by rise_kelvin."""
    area_square_mils = (current_amperes / (layer_constant(internal_layer) * rise_kelvin ** RISE_EXPONENT)) \
        ** (1 / AREA_EXPONENT)
    return area_square_mils / (copper_ounces * MILS_PER_OUNCE) / MILS_PER_MILLIMETER


def self_test():
    """The three figures the Task 6 re-review computed for 5.5 A on 1 oz internal copper, each within 5 %."""
    failures = 0

    def check(condition, message):
        nonlocal failures
        print(("PASS  " if condition else "FAIL  ") + message)
        failures += 0 if condition else 1

    def near(value, expected):
        return math.isfinite(value) and abs(value - expected) <= 0.05 * expected

    cases = (("5 mm of 1 oz internal copper at 5.5 A rises about 23 K",
              lambda: temperature_rise_kelvin(5.5, 5.0, 1, internal_layer=True), 23.0),
             ("a 20 K rise at 5.5 A needs about 5.4 mm of 1 oz internal copper",
              lambda: width_for_rise_millimeters(5.5, 20.0, 1, internal_layer=True), 5.4),
             ("a 10 K rise at 5.5 A needs about 8.2 mm of 1 oz internal copper",
              lambda: width_for_rise_millimeters(5.5, 10.0, 1, internal_layer=True), 8.2))
    for message, compute, expected in cases:
        try:
            value = compute()
        except Exception as error:  # a missing or broken function is a failed check, not a crash
            check(False, f"{message} ({type(error).__name__}: {error})")
            continue
        check(near(value, expected), f"{message} (computed {value:.2f})")
    try:
        round_trip = temperature_rise_kelvin(1.2, width_for_rise_millimeters(1.2, 10.0, 1, False), 1, False)
    except Exception as error:
        check(False, f"width_for_rise_millimeters inverts temperature_rise_kelvin ({type(error).__name__}: {error})")
    else:
        check(abs(round_trip - 10.0) < 1e-9, f"width_for_rise_millimeters inverts temperature_rise_kelvin "
                                             f"(1.2 A external, 10 K -> {round_trip:.9f} K)")
    print("ALL CHECKS PASSED" if failures == 0 else f"{failures} CHECK(S) FAILED")
    return 0 if failures == 0 else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true", help="check the formula against the test figures")
    parser.add_argument("current", nargs="?", type=float, help="continuous current, amperes")
    parser.add_argument("width", nargs="?", type=float, help="track width, millimeters")
    parser.add_argument("--ounces", type=float, default=1.0, help="copper weight (default 1 oz)")
    parser.add_argument("--internal", action="store_true", help="internal layer (default external)")
    arguments = parser.parse_args()
    if arguments.self_test:
        return self_test()
    if arguments.current is None or arguments.width is None:
        parser.error("give CURRENT_A and WIDTH_MM, or --self-test")
    rise = temperature_rise_kelvin(arguments.current, arguments.width, arguments.ounces, arguments.internal)
    print(f"{arguments.current} A in {arguments.width} mm of {arguments.ounces} oz "
          f"{'internal' if arguments.internal else 'external'} copper: {rise:.1f} K rise")
    return 0


if __name__ == "__main__":
    sys.exit(main())
