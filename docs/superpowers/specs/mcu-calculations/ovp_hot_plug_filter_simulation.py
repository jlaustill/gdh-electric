#!/usr/bin/env python3
"""Hot-plug ringing at the TPS25940A-Q1 IN pin and at its OVP pin behind the OVP-pin RC filter (plan Task 7a-2).

Run: python3 -I ovp_hot_plug_filter_simulation.py   (standard library only)

Cited by `2026-12-05-mcu-usb-c-parts.md` section 5.3: item 4 (lockout measure 2, the OVP-pin filter capacitor C50) and
item 5 (the hot-plug ringing of the connector capacitor C39).

Model [analysis]: a step from a live source into a series R-L-C (cable and connector resistance R, cable inductance L,
connector capacitor C39 at its effective value), then the OVP-pin filter: the divider's Thevenin resistance into the
filter capacitor. The peak is given in VBUS-equivalent volts. R and L are assumed (R 0.2-0.3 ohm, L 1-2 uH); the source
impedance and the switch's own input capacitance are ignored. Forward Euler, 2 ns step, 400 us.

Inputs:
- the divider R16 / R17 from modules/mcu-stm32h725/v0.0.1/BOM.csv (ERA-6AEB 53.6 k / 10.2 k, Thevenin 8.57 k, the owner's
  lockout option 2 [user, 2026-12-06]);
- C39 effective values from the usb-c doc section 5.3 item 5 (TDK served curves): 6.8 uF part 5.73 uF at 125 C and
  5 V, 6.74 uF at its upper end; 10 uF part 8.36 uF and 9.90 uF;
- the trip minimum 6.026 V of the BOM divider (ERA-6AEB, 125 C corner) from `ovp_divider_window.py`.

Sections 1 and 2 are the Task 7a-2 scratch script (ovp_filter_sim.py), moved into the repository in the final-review fix
wave (2026-12-06) with the divider now read from the BOM. Section 3 is new in that wave: it checks the C50 pick
(TDK CGA3E2NP01H222J080AA, 2.2 nF +-5 % C0G) at its tolerance minimum, 2.09 nF, over every source and C39 corner.
Section 4, also new, reproduces the C39 figures of the usb-c doc's item 5 (Task 7a-2 fix round 1): TI's Eq. 37 turn-off spike
(TPS25940-Q1 section 11.1, p. 38) and the unfiltered hot-plug peaks and damping ratios at IN.
"""
import csv
import pathlib
import re

SCRIPT_DIRECTORY = pathlib.Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIRECTORY.parents[3]
BOM = REPOSITORY_ROOT / "modules" / "mcu-stm32h725" / "v0.0.1" / "BOM.csv"


def ohms(text):
    match = re.fullmatch(r"([0-9.]+)\s*([kM]?)Ω", text.strip())
    if not match:
        raise SystemExit(f"BOM value not understood: {text!r}")
    return float(match.group(1)) * {"": 1, "k": 1e3, "M": 1e6}[match.group(2)]


def divider_from_bom():
    with open(BOM, encoding="utf-8") as handle:
        values = {}
        for row in csv.DictReader(handle, delimiter="\t"):
            for designator in row["Designator"].split(","):
                if designator in ("R16", "R17"):
                    values[designator] = ohms(row["Name"])
    return values["R16"], values["R17"]


TOP, BOTTOM = divider_from_bom()
R_TH = TOP * BOTTOM / (TOP + BOTTOM)


def peak(r, l, c, c_filter, v=5.0, dt=2e-9, t_end=400e-6):
    i = vc = vf = 0.0
    best_c = best_f = 0.0
    tau = R_TH * c_filter
    for _ in range(int(t_end / dt)):
        di = (v - vc - r * i) / l
        i += di * dt
        vc += i / c * dt
        vf = vc if tau == 0 else vf + (vc - vf) * dt / tau
        best_c = max(best_c, vc); best_f = max(best_f, vf)
    return best_c, best_f


def main():
    print(f"Divider from BOM.csv: R16 {TOP/1e3:g} k, R17 {BOTTOM/1e3:g} k, Thevenin {R_TH/1e3:.2f} k")
    print("\n=== 1. 5.0 V hot-plug, peak at the OVP pin (VBUS-equivalent)")
    for label, c in (("10 uF part, 8.36 uF", 8.36e-6), ("6.8 uF part, 5.73 uF", 5.73e-6)):
        for r, l in ((0.2, 2e-6), (0.2, 1e-6), (0.3, 1e-6)):
            row = []
            for cf in (0, 1e-9, 2.2e-9, 4.7e-9):
                pc, pf = peak(r, l, c, cf)
                row.append(f"{cf*1e9:.1f} nF -> {pf:.2f} V")
            print(f"{label}, R {r} ohm, L {l*1e6:.0f} uH: " + "; ".join(row) + "   (trip minimum 6.026 V, BOM divider)")

    print("\n=== 2. Lockout case: hot-plug of a 5.25 V and a 5.5 V source (filtered peak, 3 decimals)")
    for v in (5.25, 5.5):
        for label, c in (("10 uF part, 8.36 uF", 8.36e-6), ("6.8 uF part, 5.73 uF", 5.73e-6)):
            for r, l in ((0.2, 2e-6), (0.2, 1e-6), (0.3, 1e-6), (0.3, 2e-6)):
                row = []
                for cf in (0, 1e-9, 2.2e-9, 4.7e-9, 10e-9):
                    pc, pf = peak(r, l, c, cf, v=v)
                    row.append(f"{cf*1e9:.1f} nF {pf:.3f}")
                print(f"  {v} V, {label}, R {r}, L {l*1e6:.0f} uH: " + "; ".join(row))

    print("\n=== 3. C50 at its tolerance minimum (2.2 nF -5 % = 2.09 nF) and two smaller values, worst corner")
    print("Corners: source 5.0 / 5.25 / 5.5 V; C39 5.73 / 6.74 uF (6.8 uF part), 8.36 / 9.90 uF (10 uF part); "
          "R 0.2 / 0.3 ohm; L 1 / 2 uH")
    for cf in (2.09e-9, 1.8e-9, 1.5e-9):
        worst, worst_corner = 0.0, None
        for v in (5.0, 5.25, 5.5):
            for c in (5.73e-6, 6.74e-6, 8.36e-6, 9.90e-6):
                for r, l in ((0.2, 2e-6), (0.2, 1e-6), (0.3, 1e-6), (0.3, 2e-6)):
                    pc, pf = peak(r, l, c, cf, v=v)
                    if pf - v > worst:
                        worst, worst_corner = pf - v, (v, c, r, l)
        corner = ("" if worst_corner is None else
                  f" (at {worst_corner[0]} V, {worst_corner[1]*1e6:.2f} uF, {worst_corner[2]} ohm, {worst_corner[3]*1e6:.0f} uH)")
        print(f"  {cf*1e9:.2f} nF: worst filtered overshoot above the source {worst*1e3:.2f} mV{corner}")

    print("\n=== 4. C39 figures (usb-c doc item 5)")
    fast_trip = 1.5 * 2.29 + 0.375  # A: fast-trip threshold at the top of the R18 = 42.2 k limit range (p. 21)
    print(f"Eq. 37, V(SPIKE) = 5 V + I(LOAD) x sqrt(L / C), I(LOAD) = 1.5 x 2.29 + 0.375 = {fast_trip:.2f} A:")
    for label, c in (("0.1 uF", 0.1e-6), ("1 uF", 1e-6), ("6.8 uF part (5.73 uF)", 5.73e-6), ("10 uF part (8.36 uF)", 8.36e-6)):
        spikes = [5.0 + fast_trip * (l / c) ** 0.5 for l in (1e-6, 2e-6)]
        print(f"  {label:22s}: {spikes[0]:.1f} V at 1 uH, {spikes[1]:.1f} V at 2 uH")
    print("Hot-plug of a live 5.0 V source, no filter (peak at IN, damping ratio R / 2 x sqrt(C / L)):")
    for label, values in (("0.1 uF", (0.1e-6,)), ("6.8 uF part", (5.73e-6, 6.74e-6)), ("10 uF part", (8.36e-6, 9.90e-6))):
        peaks, ratios = [], []
        for c in values:
            for r, l in ((0.2, 1e-6), (0.2, 2e-6), (0.3, 1e-6), (0.3, 2e-6)):
                peaks.append(peak(r, l, c, 0)[0])
                ratios.append(r / 2 * (c / l) ** 0.5)
        print(f"  {label:12s}: peak {min(peaks):.1f}-{max(peaks):.1f} V, damping ratio {min(ratios):.2f}-{max(ratios):.2f}")


if __name__ == "__main__":
    main()
