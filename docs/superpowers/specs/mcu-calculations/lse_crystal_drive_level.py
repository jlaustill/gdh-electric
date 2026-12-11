#!/usr/bin/env python3
"""Does the LSE oscillator at LSEDRV = 11 keep the 32.768 kHz crystal inside its 0.5 microwatt drive level?

Run: python3 -I lse_crystal_drive_level.py   (standard library only)
Tests: test_lse_crystal_drive_level.py

Cited by `2026-12-05-mcu-footprint-design.md` section 9 (LSE crystal, and owner to-do 5) and by
`2026-12-05-mcu-crystal-research.md` ("LSE above +125 C", firmware notes). Written 2026-12-11 to answer the open check
of owner decision D5: "does LSEDRV = 11 stay within ABS07AIG's 0.5 microwatt drive-level maximum?"

Result in four lines:
- The drive level follows from one measured figure, the peak-to-peak voltage at the OSC32_IN pin:
  drive level = gm_crit x Vpp^2 / 8. At the crystal's guaranteed limits, 0.5 microwatt is reached at 2.04 V.
- ST's own formula (AN2867 section 3.5.2) counts less capacitance at the pin. With it, a swing as large as the
  3.6 V supply gives 0.42 microwatt, so by ST's formula no LSEDRV setting can exceed 0.5 microwatt. The figure
  above is the stricter of the two, and the Method paragraph says why this script holds to it.
- ST publishes no oscillation amplitude for the LSE. The supply current that ST does publish does not exclude a
  swing above 2.04 V at LSEDRV = 11, and it does not exclude it at LSEDRV = 10 either.
- So the check is a bench measurement with a pass limit, and it is not closed on paper.

Sources:
- Crystal, Abracon ABS07AIG-32.768kHz-7-T, datasheet revised 06-07-22, p. 1 and p. 2
  (modules/mcu-stm32h725/v0.0.1/datasheets/ABS07AIG-32.768kHz-7-T_C6277873.pdf): series resistance at most 80 kilohms
  over -40...+125 C, shunt capacitance C0 below 1.4 pF, load capacitance option 7 pF, drive level 0.1 microwatt
  typical and 0.5 microwatt maximum.
- Oscillator, STM32H725 datasheet DS13311 Rev 5, Table 38, p. 147
  (modules/mcu-stm32h725/v0.0.1/datasheets/STM32H725ZGT3.pdf): Gm_crit_max 0.5 / 0.75 / 1.7 / 2.7 microamperes per
  volt and a typical LSE supply current of 290 / 390 / 550 / 900 nA for LSEDRV = 00 / 01 / 10 / 11. ST gives no
  maximum for the current and no oscillation amplitude. Figure 25, note 1, p. 148: "An external resistor is not
  required between OSC32_IN and OSC32_OUT and it is forbidden to add one."
- The board (modules/mcu-stm32h725/v0.0.1/kicad/connections.csv): the crystal Y2 and the load capacitors C35 and
  C36, 5 pF each, are the only parts on the two oscillator nets. There is no pad for the series resistor that AN2867
  section 3.5.3 uses to cut a drive level. The 5 pF value assumes a stray capacitance Cs of about 4.5 pF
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
  stop the LSE to change LSEDRV. The footprint document, section 5 (D5), has the proposal that follows from this.
- The 92 kilohm figure is the crystal research document's estimate of the series resistance at 150 C [inferred there
  from another maker's typical data]. It is not an Abracon figure.

Method [analysis]:
- AN2867's Ctot is the capacitance from the measured pin to ground. With equal capacitance on both pins, each pin
  carries 2 x CL when the crystal sees its rated load CL. Section 3.5.2 writes Ctot = CL1 + Cs / 2 + Cprobe. For
  this board that is 5 + 4.5 / 2 = 7.25 pF, about half of 2 x CL = 14 pF, and the drive level goes with the square.
- The two do not agree because AN2867 counts Cs in two ways. Section 3.3 sets the load as CL1 x CL2 / (CL1 + CL2)
  + Cs, so all of Cs loads the crystal. Section 3.5.2 puts only Cs / 2 at the pin. If the crystal sees its rated
  7 pF, as section 3.3 intends and as the bench tuning of C35 and C36 sets it, the current through the crystal is
  that of 2 x CL at the pin voltage, wherever the stray capacitance sits.
- So this script holds to 2 x CL, which gives the larger drive level. With it, the two AN2867 formulas reduce to:
  drive level = gm_crit x Vpp^2 / 8. The report also prints the figure by section 3.5.2 as ST writes it.
- The same result follows from the crystal's model. The two pins swing in antiphase, so twice the pin amplitude
  lies across the crystal. The motional current is that voltage times 2 pi F x (C0 + CL). The drive level is the
  series resistance times the RMS current squared. A test holds the script to both derivations.
- Power estimate from the supply current: in steady state the amplifier's current at 32.768 kHz has the amplitude
  gm_crit x (pin amplitude). That amplitude is at most the mean current when the amplifier does not clip (class A),
  and at most twice the mean when it conducts in short pulses (class C). The mean is at most the LSE supply
  current. So the power into the crystal is at most (supply current)^2 / (2 x gm_crit) for class A, and four times
  that for class C. The pin swing cannot be more than the supply voltage, which caps the estimate. ST's supply
  current is a typical value measured with ST's own crystal, so this is an estimate and not a guaranteed bound.
"""
import math

FREQUENCY = 32768.0                       # Hz
SERIES_RESISTANCE_GUARANTEED = 80e3       # ohms, ABS07AIG maximum over -40...+125 C
SERIES_RESISTANCE_AT_150_C = 92e3         # ohms, estimate of the crystal research document [inferred]
SHUNT_CAPACITANCE = 1.4e-12               # farads, ABS07AIG C0 maximum
LOAD_CAPACITANCE = 7e-12                  # farads, the "-7" option
DRIVE_LEVEL_MAXIMUM = 0.5e-6              # watts, ABS07AIG
DRIVE_LEVEL_TYPICAL = 0.1e-6              # watts, ABS07AIG
SUPPLY_MAXIMUM = 3.6                      # volts, the highest VDD or VBAT that DS13311 allows
LOAD_CAPACITOR = 5e-12                    # farads, C35 and C36
STRAY_CAPACITANCE = 4.5e-12               # farads, the Cs that the 5 pF value assumes (passives document 2.2)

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


def main():
    crystal = (SHUNT_CAPACITANCE, LOAD_CAPACITANCE)
    guaranteed = critical_transconductance(SERIES_RESISTANCE_GUARANTEED, *crystal)
    hot = critical_transconductance(SERIES_RESISTANCE_AT_150_C, *crystal)

    print("=== 1. Critical transconductance of the ABS07AIG (C0 1.4 pF, CL 7 pF)")
    print(f"  at the guaranteed 80 kilohms: {guaranteed*1e6:.3f} uA/V, "
          f"at the estimated 92 kilohms (150 C): {hot*1e6:.3f} uA/V")
    for setting, (name, limit, _) in DRIVE_SETTINGS.items():
        ceiling = SERIES_RESISTANCE_GUARANTEED * limit / guaranteed
        verdict = "met" if guaranteed <= limit else "not met at 80 kilohms"
        print(f"  LSEDRV = {setting} ({name}): Gm_crit_max {limit*1e6:.2f} uA/V, ST's start-up condition holds up to "
              f"{ceiling/1e3:.0f} kilohms ({verdict})")

    print("\n=== 2. Drive level against the peak-to-peak voltage at OSC32_IN (drive level = gm_crit x Vpp^2 / 8)")
    print("  Vpp       80 kilohms    92 kilohms")
    for swing in SWINGS:
        cold = drive_level(SERIES_RESISTANCE_GUARANTEED, *crystal, swing)
        warm = drive_level(SERIES_RESISTANCE_AT_150_C, *crystal, swing)
        note = "  (the supply maximum: the swing cannot be larger)" if swing == SUPPLY_MAXIMUM else ""
        print(f"  {swing:.2f} V    {cold*1e6:6.3f} uW     {warm*1e6:6.3f} uW{note}")

    print("\n=== 3. The pass limit for the bench")
    for label, resistance in (("80 kilohms (guaranteed to +125 C)", SERIES_RESISTANCE_GUARANTEED),
                              ("92 kilohms (estimated at 150 C)", SERIES_RESISTANCE_AT_150_C)):
        maximum = swing_at_drive_level(resistance, *crystal, DRIVE_LEVEL_MAXIMUM)
        typical = swing_at_drive_level(resistance, *crystal, DRIVE_LEVEL_TYPICAL)
        print(f"  {label}: 0.5 uW (maximum) at {maximum:.2f} V peak to peak, "
              f"0.1 uW (typical) at {typical:.2f} V")
    print("  Measure at OSC32_IN with a probe of at most 1 pF (AN2867 section 3.5.2), at LSEDRV = 10 and at 11.")

    pin_capacitance = LOAD_CAPACITOR + STRAY_CAPACITANCE / 2
    print("\n=== 4. The same check by AN2867 section 3.5.2 as ST prints it "
          f"(Ctot = CL1 + Cs / 2 = {pin_capacitance*1e12:.2f} pF, no probe)")
    for label, resistance in (("80 kilohms", SERIES_RESISTANCE_GUARANTEED),
                              ("92 kilohms", SERIES_RESISTANCE_AT_150_C)):
        at_the_rail = drive_level_by_application_note(resistance, *crystal, pin_capacitance, SUPPLY_MAXIMUM)
        verdict = "inside 0.5 uW" if at_the_rail <= DRIVE_LEVEL_MAXIMUM else "above 0.5 uW"
        print(f"  {label}: {at_the_rail*1e6:.3f} uW at a rail-to-rail swing of {SUPPLY_MAXIMUM:.1f} V: {verdict}")
    print("  By ST's formula the supply voltage alone keeps the crystal inside 0.5 uW at every LSEDRV setting.")
    print("  Section 2 counts 2 x CL at the pin and is 3.7 times stricter. The pass limit of section 3 uses it.")

    print("\n=== 5. What the published supply current allows (an estimate, not a guaranteed bound)")
    rail_limit = drive_level(SERIES_RESISTANCE_GUARANTEED, *crystal, SUPPLY_MAXIMUM)
    print(f"  rail-to-rail swing at {SUPPLY_MAXIMUM:.1f} V would put {rail_limit*1e6:.2f} uW into the crystal "
          f"at 80 kilohms")
    for setting, (name, _, current) in DRIVE_SETTINGS.items():
        class_a, class_c = supply_current_bounds(current, guaranteed)
        class_c = min(class_c, rail_limit)
        verdict = "inside 0.5 uW" if class_c <= DRIVE_LEVEL_MAXIMUM else "0.5 uW is not excluded"
        print(f"  LSEDRV = {setting}: {current*1e9:.0f} nA typical -> at most {class_a*1e6:.3f} uW (class A) or "
              f"{class_c*1e6:.3f} uW (class C): {verdict}")

    print("\n=== 6. Conclusion")
    print("  By ST's own formula (section 4) no LSEDRV setting can exceed 0.5 uW. By the stricter figure (section 2)")
    print("  the crystal stays inside 0.5 uW only while the swing at OSC32_IN is at most 2.04 V, and the published")
    print("  supply current does not show that at LSEDRV = 10 or 11. The check is the bench measurement of section 3.")
    print("  LSEDRV = 10 already meets ST's start-up condition up to 142 kilohms, 1.78 times the guaranteed maximum.")


if __name__ == "__main__":
    main()
