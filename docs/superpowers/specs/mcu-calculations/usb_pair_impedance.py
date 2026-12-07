#!/usr/bin/env python3
"""Differential impedance of the USB pair (edge-coupled surface microstrip) on PCBWay's 4-layer, 1.6 mm, 1 oz build.

Run: python3 -I usb_pair_impedance.py             (prints the chosen geometry over the three prepreg heights)
     python3 -I usb_pair_impedance.py --self-test

Cited by `modules/mcu-stm32h725/v0.0.1/kicad/fabrication-notes.md` ("USB pair"). Written in the KiCad plan's Task 6.

Formulas, IPC-2141A (the closed-form microstrip approximations; valid for 0.1 < w/h < 2.0 and 1 < er < 15, about
+-5 to 10 % against a field solver):
    Z0    = 87 / sqrt(er + 1.41) x ln(5.98 h / (0.8 w + t))
    Zdiff = 2 Z0 x (1 - 0.48 exp(-0.96 s / h))
with h the dielectric height under the track, w the track width, t the copper thickness, s the gap between the tracks
and er the dielectric constant. Solder mask over the tracks lowers the result by a few ohms; the formulas ignore it.

Stack-up, PCBWay "Multi-layer laminated structure" page (https://www.pcbway.com/multi-layer-laminated-structure.html,
read 2026-12-06), 4-layer, 1.6 mm, 1 oz outer and inner: L1-L2 and L3-L4 are one 7628 prepreg, RC 46 %, DK 4.74,
0.1960 mm before lamination and 0.1855 / 0.1785 / 0.1715 mm after it for 70 / 50 / 30 % inner-layer copper. Outer
copper is 0.5 oz base plated to 1 oz (0.035 mm). The USB run is on L1 over the L2 ground plane and on L4 over the L3
3V3 pour (footprint doc section 8, "USB"), both with the same prepreg.
"""
import math
import sys

DIELECTRIC_CONSTANT = 4.74
COPPER_THICKNESS_MILLIMETERS = 0.035
PREPREG_HEIGHTS_MILLIMETERS = {"70 % inner copper": 0.1855, "50 % inner copper": 0.1785, "30 % inner copper": 0.1715}
TRACK_WIDTH_MILLIMETERS = 0.25
GAP_MILLIMETERS = 0.20
TARGET_OHMS = 90.0


def single_ended_ohms(width, height, thickness=COPPER_THICKNESS_MILLIMETERS, dielectric=DIELECTRIC_CONSTANT):
    return 87 / math.sqrt(dielectric + 1.41) * math.log(5.98 * height / (0.8 * width + thickness))


def differential_ohms(width, gap, height, thickness=COPPER_THICKNESS_MILLIMETERS, dielectric=DIELECTRIC_CONSTANT):
    return 2 * single_ended_ohms(width, height, thickness, dielectric) * (1 - 0.48 * math.exp(-0.96 * gap / height))


def self_test():
    failures = 0

    def check(condition, message):
        nonlocal failures
        print(("PASS  " if condition else "FAIL  ") + message)
        failures += 0 if condition else 1

    # Hand calculation (KiCad plan Task 6): w 0.25, t 0.035, h 0.1855, er 4.74 -> 87 / 2.480 x ln(1.1093 / 0.235)
    # = 35.08 x 1.552 = 54.4 ohms; s 0.2 -> 2 x 54.4 x (1 - 0.48 x exp(-1.035)) = 90.3 ohms.
    single = single_ended_ohms(0.25, 0.1855)
    check(abs(single - 54.4) < 0.2, f"single-ended 0.25 mm over 0.1855 mm: {single:.2f} ohms (hand: 54.4)")
    pair = differential_ohms(0.25, 0.20, 0.1855)
    check(abs(pair - 90.3) < 0.3, f"differential 0.25 / 0.20 mm over 0.1855 mm: {pair:.2f} ohms (hand: 90.3)")
    narrower = differential_ohms(0.20, 0.20, 0.1855)
    check(narrower > pair, f"a narrower track raises the impedance ({narrower:.1f} > {pair:.1f} ohms)")
    for name, height in PREPREG_HEIGHTS_MILLIMETERS.items():
        width_ratio = TRACK_WIDTH_MILLIMETERS / height
        check(0.1 < width_ratio < 2.0, f"{name}: w/h = {width_ratio:.2f}, inside the formula's 0.1-2.0 range")
    print("ALL CHECKS PASSED" if failures == 0 else f"{failures} CHECK(S) FAILED")
    return 0 if failures == 0 else 1


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    if sys.argv[1:]:
        raise SystemExit(__doc__)
    print(f"USB pair {TRACK_WIDTH_MILLIMETERS} mm tracks, {GAP_MILLIMETERS} mm gap, target {TARGET_OHMS:.0f} ohms:")
    for name, height in PREPREG_HEIGHTS_MILLIMETERS.items():
        single = single_ended_ohms(TRACK_WIDTH_MILLIMETERS, height)
        pair = differential_ohms(TRACK_WIDTH_MILLIMETERS, GAP_MILLIMETERS, height)
        print(f"  prepreg {height} mm ({name}): single-ended {single:.1f} ohms, differential {pair:.1f} ohms "
              f"({100 * (pair - TARGET_OHMS) / TARGET_OHMS:+.1f} %)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
