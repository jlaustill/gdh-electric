#!/usr/bin/env python3
"""Does the LSE oscillator keep the 32.768 kHz crystal Y2 inside its 1.0 microwatt drive level?

Run: python3 -I lse_crystal_drive_level.py   (standard library only)
Tests: test_lse_crystal_drive_level.py

Cited by `2026-12-05-mcu-footprint-design.md` section 9 (LSE crystal, and owner to-do 5) and by
`2026-12-05-mcu-crystal-research.md` ("LSE above +125 C", firmware notes, and the crystal search). Written 2026-12-11 to
answer the open check of owner decision D5: does LSEDRV = 11 stay within the crystal's drive-level maximum? Y2 is the
Micro Crystal CM7V-T1A, 6 pF, since 2026-12-11. The crystal research document gives the figures of the part before it.

Result in four lines:
- The drive level follows from one measured figure, the peak-to-peak voltage at the OSC32_IN pin:
  drive level = gm_crit x Vpp^2 / 8.
- On the figures that Micro Crystal prints, 1.0 microwatt is reached at 3.61 V. The supply is at most 3.6 V, so at
  25 C no LSEDRV setting can exceed 1.0 microwatt. The margin is 0.006 V, and it rests on a typical shunt capacitance.
- Micro Crystal prints the series resistance at 25 C only. At an estimated 100 kilohms for a hot crystal the limit is
  3.02 V [inferred]. ST publishes no oscillation amplitude for the LSE. The supply current that ST does publish keeps
  LSEDRV = 10 inside 1.0 microwatt at that estimate. It does not show the same for LSEDRV = 11.
- So the check stays a bench measurement, with a pass limit of 3.02 V cold and hot. ST's own formula (AN2867 section
  3.5.2) counts less capacitance at the pin and gives 0.19 microwatt at a swing as large as the 3.6 V supply.

Sources:
- Crystal, Micro Crystal CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA, datasheet Version 8.0/10.2016, p. 1
  (modules/mcu-stm32h725/v0.0.1/datasheets/CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA_C5366535.pdf), "ELECTRICAL
  CHARACTERISTICS AT 25 C": series resistance 50 kilohms typical and 70 kilohms maximum, static capacitance C0 1.2 pF
  typical, load capacitance option 6.0 pF, drive level 1.0 microwatt maximum. The sheet prints no maximum for C0, no
  typical drive level and no series resistance for another temperature.
- Oscillator, STM32H725 datasheet DS13311 Rev 5, Table 38, p. 147
  (modules/mcu-stm32h725/v0.0.1/datasheets/STM32H725ZGT3.pdf): Gm_crit_max 0.5 / 0.75 / 1.7 / 2.7 microamperes per
  volt and a typical LSE supply current of 290 / 390 / 550 / 900 nA for LSEDRV = 00 / 01 / 10 / 11. ST gives no
  maximum for the current and no oscillation amplitude. Figure 25, note 1, p. 148: "An external resistor is not
  required between OSC32_IN and OSC32_OUT and it is forbidden to add one."
- The board (modules/mcu-stm32h725/v0.0.1/kicad/connections.csv): the crystal Y2 and the load capacitors C35 and
  C36, 3 pF each, are the only parts on the two oscillator nets. There is no pad for the series resistor that AN2867
  section 3.5.3 uses to cut a drive level. The 3 pF value assumes a stray capacitance Cs of about 4.5 pF
  (`2026-12-05-mcu-passives.md` section 2.2).
- Method, ST application note AN2867 Rev 25 (st.com, read 2026-12-11, not committed):
  - section 3.4, gm_crit = 4 x ESR x (2 pi F)^2 x (C0 + CL)^2. Table 7, p. 31, prints gm_crit for tested crystals.
    The tests hold this script to seven of those rows.
  - section 3.5.1, drive level = ESR x IQ^2, with ESR = Rm x (1 + C0 / CL)^2.
  - section 3.5.2, drive level = ESR x (pi x F x Ctot)^2 x Vpp^2 / 2, with Vpp measured at the amplifier input
    through a probe of at most 1 pF. ST recommends 0.1 pF for the LSE.
  - Table 5, p. 25: Gm_crit_max is one fifth of the oscillator's minimum transconductance (2.5 / 3.75 / 8.5 / 13.5
    microamperes per volt), so ST's start-up condition keeps a gain margin of 5. The table's colour code puts the H7
    with the "LSE oscillators with transconductance modifiable on the fly (dynamically)".
- Reference manual RM0468 Rev 3 (st.com, read 2026-12-11, not committed), p. 322: "The driving capability must be set
  before enabling the LSE oscillator." This disagrees with AN2867's Table 5. Section 8.5.3, p. 325: with the LSE
  clock security system on, LSECSSON clears only after a backup-domain reset or an LSE failure, so firmware cannot
  stop the LSE to change LSEDRV. The footprint document, section 5 (D5), has the ruling that follows from this.
- The 100 kilohm figure is an estimate of the series resistance of a hot crystal [inferred]. The crystal research
  document reads a rise of 1.25 to 1.43 times from 25 to 150 C in another maker's typical data. This script takes the
  upper ratio: 1.43 x 70 kilohms = 100.1 kilohms. It is not a Micro Crystal figure.

Method [analysis]:
- AN2867's Ctot is the capacitance from the measured pin to ground. With equal capacitance on both pins, each pin
  carries 2 x CL when the crystal sees its rated load CL. Section 3.5.2 writes Ctot = CL1 + Cs / 2 + Cprobe. For
  this board that is 3 + 4.5 / 2 = 5.25 pF, less than half of 2 x CL = 12 pF, and the drive level goes with the
  square.
- The two do not agree because AN2867 counts Cs in two ways. Section 3.3 sets the load as CL1 x CL2 / (CL1 + CL2)
  + Cs, so all of Cs loads the crystal. Section 3.5.2 puts only Cs / 2 at the pin. If the crystal sees its rated
  6 pF, as section 3.3 intends and as the bench tuning of C35 and C36 sets it, the current through the crystal is
  that of 2 x CL at the pin voltage, wherever the stray capacitance sits.
- So this script holds to 2 x CL, which gives the larger drive level. With it, the two AN2867 formulas reduce to:
  drive level = gm_crit x Vpp^2 / 8. The report also prints the figure by section 3.5.2 as ST writes it.
- The same result follows from the crystal's model. The two pins swing in antiphase, so twice the pin amplitude
  lies across the crystal. The motional current is that voltage times 2 pi F x (C0 + CL). The drive level is the
  series resistance times the RMS current squared. A test holds the script to both derivations.
- The limit goes with 1 / (C0 + CL), so each 0.1 pF of C0 above the typical 1.2 pF lowers it by 1.4 %.
- Power estimate from the supply current: in steady state the amplifier's current at 32.768 kHz has the amplitude
  gm_crit x (pin amplitude). That amplitude is at most the mean current when the amplifier does not clip (class A),
  and at most twice the mean when it conducts in short pulses (class C). The mean is at most the LSE supply
  current. So the power into the crystal is at most (supply current)^2 / (2 x gm_crit) for class A, and four times
  that for class C. The pin swing cannot be more than the supply voltage, which caps the estimate. ST's supply
  current is a typical value measured with ST's own crystal, so this is an estimate and not a guaranteed bound.
"""
import math

FREQUENCY = 32768.0                       # Hz
SERIES_RESISTANCE_AT_25_C = 70e3          # ohms, CM7V-T1A maximum, printed for 25 C only
SERIES_RESISTANCE_HOT_ESTIMATE = 100e3    # ohms, 1.43 x the 25 C maximum (crystal research document) [inferred]
SHUNT_CAPACITANCE = 1.2e-12               # farads, CM7V-T1A C0 typical. The sheet prints no maximum
LOAD_CAPACITANCE = 6e-12                  # farads, the 6 pF option
DRIVE_LEVEL_MAXIMUM = 1.0e-6              # watts, CM7V-T1A
SUPPLY_MAXIMUM = 3.6                      # volts, the highest VDD or VBAT that DS13311 allows
LOAD_CAPACITOR = 3e-12                    # farads, C35 and C36
STRAY_CAPACITANCE = 4.5e-12               # farads, the Cs that the 3 pF value assumes (passives document 2.2)

# LSEDRV setting: (ST's name, Gm_crit_max in amperes per volt, typical supply current in amperes). DS13311 Table 38.
DRIVE_SETTINGS = {
    "00": ("low", 0.5e-6, 290e-9),
    "01": ("medium low", 0.75e-6, 390e-9),
    "10": ("medium high", 1.7e-6, 550e-9),
    "11": ("high", 2.7e-6, 900e-9),
}
SWINGS = (0.2, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, SUPPLY_MAXIMUM)   # volts peak to peak at OSC32_IN


def critical_transconductance(resistance, shunt, load):
    """AN2867 section 3.4: the transconductance at which the loop just sustains oscillation, in amperes per volt."""
    return 4 * resistance * (2 * math.pi * FREQUENCY) ** 2 * (shunt + load) ** 2


def drive_level(resistance, shunt, load, swing):
    """The power in the crystal, in watts, for a peak-to-peak voltage `swing` at one oscillator pin."""
    return critical_transconductance(resistance, shunt, load) * swing ** 2 / 8


def drive_level_by_application_note(resistance, shunt, load, pin_capacitance, swing):
    """AN2867 section 3.5.2 as ST prints it: the power in the crystal, in watts, for a peak-to-peak voltage `swing`
    at a pin that carries `pin_capacitance` to ground. The resistance is ST's ESR = Rm x (1 + C0 / CL)^2."""
    loaded_resistance = resistance * (1 + shunt / load) ** 2
    return loaded_resistance * (math.pi * FREQUENCY * pin_capacitance) ** 2 * swing ** 2 / 2


def swing_at_drive_level(resistance, shunt, load, power):
    """The peak-to-peak voltage at one oscillator pin at which the crystal dissipates `power` watts."""
    return math.sqrt(8 * power / critical_transconductance(resistance, shunt, load))


def supply_current_bounds(supply_current, transconductance):
    """(class A, class C): the most power, in watts, that an amplifier which draws `supply_current` can put into a
    crystal loop whose critical transconductance is `transconductance`."""
    class_a = supply_current ** 2 / (2 * transconductance)
    return class_a, 4 * class_a


def most_power_by_supply_current(resistance, supply_current):
    """(class A, class C) for Y2 at the series resistance `resistance`, in watts: supply_current_bounds(), with each
    figure capped at the drive level of a swing as large as the supply maximum."""
    crystal = (resistance, SHUNT_CAPACITANCE, LOAD_CAPACITANCE)
    at_the_rail = drive_level(*crystal, SUPPLY_MAXIMUM)
    class_a, class_c = supply_current_bounds(supply_current, critical_transconductance(*crystal))
    return min(class_a, at_the_rail), min(class_c, at_the_rail)


def bench_pass_limit():
    """The peak-to-peak voltage at OSC32_IN, in volts, at which Y2 reaches its drive-level maximum at the estimated
    series resistance of a hot crystal. The limit at 25 C is higher, so this one serves cold and hot."""
    return swing_at_drive_level(SERIES_RESISTANCE_HOT_ESTIMATE, SHUNT_CAPACITANCE, LOAD_CAPACITANCE,
                                DRIVE_LEVEL_MAXIMUM)


def kilohms(resistance):
    return f"{resistance / 1e3:.0f} kilohms"


def main():
    crystal = (SHUNT_CAPACITANCE, LOAD_CAPACITANCE)
    printed, hot = SERIES_RESISTANCE_AT_25_C, SERIES_RESISTANCE_HOT_ESTIMATE
    at_printed = critical_transconductance(printed, *crystal)
    at_hot = critical_transconductance(hot, *crystal)
    maximum = f"{DRIVE_LEVEL_MAXIMUM * 1e6:.1f} uW"

    print(f"=== 1. Critical transconductance of the CM7V-T1A (C0 {SHUNT_CAPACITANCE * 1e12:.1f} pF typical, "
          f"CL {LOAD_CAPACITANCE * 1e12:.0f} pF)")
    print(f"  at the {kilohms(printed)} maximum (25 C): {at_printed * 1e6:.3f} uA/V, "
          f"at the estimated {kilohms(hot)} (hot): {at_hot * 1e6:.3f} uA/V")
    for setting, (name, limit, _) in DRIVE_SETTINGS.items():
        ceiling = printed * limit / at_printed
        verdicts = ", ".join(("met" if value <= limit else "not met") + f" at {kilohms(resistance)}"
                             for resistance, value in ((printed, at_printed), (hot, at_hot)))
        print(f"  LSEDRV = {setting} ({name}): Gm_crit_max {limit * 1e6:.2f} uA/V, ST's start-up condition holds up "
              f"to {kilohms(ceiling)} ({verdicts})")

    print("\n=== 2. Drive level against the peak-to-peak voltage at OSC32_IN (drive level = gm_crit x Vpp^2 / 8)")
    print(f"  Vpp       {kilohms(printed)}    {kilohms(hot)}")
    for swing in SWINGS:
        cold = drive_level(printed, *crystal, swing)
        warm = drive_level(hot, *crystal, swing)
        note = "  (the supply maximum: the swing cannot be larger)" if swing == SUPPLY_MAXIMUM else ""
        print(f"  {swing:.2f} V    {cold * 1e6:6.3f} uW     {warm * 1e6:6.3f} uW{note}")

    print("\n=== 3. The pass limit for the bench")
    at_25_c = swing_at_drive_level(printed, *crystal, DRIVE_LEVEL_MAXIMUM)
    print(f"  {kilohms(printed)} (maximum at 25 C): {maximum} (maximum) at {at_25_c:.2f} V peak to peak. That is "
          f"{at_25_c - SUPPLY_MAXIMUM:.3f} V above the")
    print(f"    {SUPPLY_MAXIMUM:.1f} V supply maximum, so on the printed figures the crystal stays inside {maximum} "
          f"at 25 C at every swing.")
    print(f"  {kilohms(hot)} (estimated, hot): {maximum} (maximum) at {bench_pass_limit():.2f} V peak to peak.")
    print(f"  Pass: at most {bench_pass_limit():.2f} V peak to peak, cold and hot.")
    print("  Measure at OSC32_IN with a probe of at most 1 pF (AN2867 section 3.5.2), at LSEDRV = 10 and at 11.")

    pin_capacitance = LOAD_CAPACITOR + STRAY_CAPACITANCE / 2
    print("\n=== 4. The same check by AN2867 section 3.5.2 as ST prints it "
          f"(Ctot = CL1 + Cs / 2 = {pin_capacitance * 1e12:.2f} pF, no probe)")
    for resistance in (printed, hot):
        at_the_rail = drive_level_by_application_note(resistance, *crystal, pin_capacitance, SUPPLY_MAXIMUM)
        verdict = f"inside {maximum}" if at_the_rail <= DRIVE_LEVEL_MAXIMUM else f"above {maximum}"
        print(f"  {kilohms(resistance)}: {at_the_rail * 1e6:.3f} uW at a rail-to-rail swing of {SUPPLY_MAXIMUM:.1f} V: "
              f"{verdict}")
    stricter = (2 * LOAD_CAPACITANCE / pin_capacitance) ** 2
    print(f"  By ST's formula the supply voltage alone keeps the crystal inside {maximum} at every LSEDRV setting.")
    print(f"  Section 2 counts 2 x CL at the pin and is {stricter:.1f} times stricter. The pass limit of section 3 "
          f"uses it.")

    print("\n=== 5. What the published supply current allows (an estimate, not a guaranteed bound)")
    for resistance in (printed, hot):
        rail_limit = drive_level(resistance, *crystal, SUPPLY_MAXIMUM)
        print(f"  at {kilohms(resistance)}: a rail-to-rail swing at {SUPPLY_MAXIMUM:.1f} V would put "
              f"{rail_limit * 1e6:.3f} uW into the crystal")
        for setting, (name, _, current) in DRIVE_SETTINGS.items():
            class_a, class_c = most_power_by_supply_current(resistance, current)
            verdict = f"inside {maximum}" if class_c <= DRIVE_LEVEL_MAXIMUM else f"{maximum} is not excluded"
            print(f"    LSEDRV = {setting}: {current * 1e9:.0f} nA typical -> at most {class_a * 1e6:.3f} uW (class A) "
                  f"or {class_c * 1e6:.3f} uW (class C): {verdict}")

    ceiling = printed * DRIVE_SETTINGS["10"][1] / at_printed
    print("\n=== 6. Conclusion")
    print(f"  On the figures that Micro Crystal prints for 25 C, the crystal stays inside {maximum} at every swing up "
          f"to the")
    print(f"  {SUPPLY_MAXIMUM:.1f} V supply maximum (section 3), with a margin of {at_25_c - SUPPLY_MAXIMUM:.3f} V. "
          f"Micro Crystal prints no series resistance")
    print(f"  for a hot crystal. At the estimated {kilohms(hot)} the limit is {bench_pass_limit():.2f} V. There the "
          f"published supply current")
    print(f"  keeps LSEDRV = 10 inside {maximum} and does not show it for LSEDRV = 11 (section 5). The check is the "
          f"bench")
    print(f"  measurement of section 3. LSEDRV = 10 meets ST's start-up condition up to {kilohms(ceiling)}, "
          f"{ceiling / printed:.2f} times the")
    print(f"  25 C maximum and {ceiling / hot:.2f} times the hot estimate.")


if __name__ == "__main__":
    main()
