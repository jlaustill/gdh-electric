"""Tests for lse_crystal_drive_level.py. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_lse_crystal_drive_level.py

The transconductance check values are ST's own: AN2867 Rev 25, Table 7 (p. 31), prints gm_crit for each tested crystal.
The tests with 80 kilohms, 1.4 pF and 7 pF hold the functions to the figures of the Abracon ABS07AIG, which was Y2
until 2026-12-11. The crystal research document's search table gives those figures for it.
"""

import csv
import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lse_crystal_drive_level as drive  # noqa: E402

KILOHM = 1e3
PICOFARAD = 1e-12
MICROWATT = 1e-6
NANOAMPERE = 1e-9
BILL_OF_MATERIALS = pathlib.Path(__file__).resolve().parents[4] / "modules/mcu-stm32h725/v0.0.1/BOM.csv"

# AN2867 Rev 25, Table 7: (series resistance in kilohms, C0 in pF, CL in pF, printed gm_crit in microamperes per volt).
ST_TABLE_7_ROWS = [
    (90, 1.5, 5, 0.6447),     # RIVER TFX-05X
    (90, 1.5, 7, 1.1026),
    (90, 1.5, 9, 1.6824),
    (90, 1.5, 12.5, 2.9910),
    (90, 1.4, 6, 0.8356),     # SII SC-12S
    (90, 1.4, 7, 1.0768),
    (90, 1.4, 9, 1.6506),
]


@pytest.mark.parametrize("resistance, shunt, load, printed", ST_TABLE_7_ROWS)
def test_the_critical_transconductance_matches_the_values_st_prints(resistance, shunt, load, printed):
    value = drive.critical_transconductance(resistance * KILOHM, shunt * PICOFARAD, load * PICOFARAD)

    assert value * 1e6 == pytest.approx(printed, abs=0.00006)


def test_the_abracon_crystal_at_its_guaranteed_limits_needs_0_957_microamperes_per_volt():
    """The figure the crystal research document gives for the ABS07AIG at 80 kilohms, 1.4 pF and CL 7 pF."""
    value = drive.critical_transconductance(80 * KILOHM, 1.4 * PICOFARAD, 7 * PICOFARAD)

    assert value * 1e6 == pytest.approx(0.957, abs=0.0005)


def bill_of_materials_row(designator):
    with open(BILL_OF_MATERIALS, encoding="utf-8", newline="") as handle:
        return next(row for row in csv.DictReader(handle, delimiter="\t") if row["Designator"] == designator)


def test_the_constants_are_the_figures_of_the_parts_in_the_bill_of_materials():
    """A part change that does not reach this script fails here. Y2's part number carries its load capacitance, and
    the Name of C35 and C36 is their value."""
    crystal, capacitors = bill_of_materials_row("Y2"), bill_of_materials_row("C35,C36")

    assert crystal["Manufacturer Part"] == "CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA"
    assert f"-{drive.LOAD_CAPACITANCE / PICOFARAD:.0f}PF-" in crystal["Manufacturer Part"]
    assert capacitors["Name"] == f"{drive.LOAD_CAPACITOR / PICOFARAD:.0f}pF"


def test_the_constants_are_the_figures_of_the_micro_crystal_sheet():
    """CM7V-T1A, Version 8.0/10.2016, p. 1, "ELECTRICAL CHARACTERISTICS AT 25 C": series resistance at most 70 kilohms,
    static capacitance 1.2 pF typical, drive level at most 1.0 microwatt. The part is the 6 pF option."""
    assert drive.SERIES_RESISTANCE_AT_25_C == 70 * KILOHM
    assert drive.SHUNT_CAPACITANCE == pytest.approx(1.2 * PICOFARAD, rel=1e-12)
    assert drive.LOAD_CAPACITANCE == pytest.approx(6 * PICOFARAD, rel=1e-12)
    assert drive.DRIVE_LEVEL_MAXIMUM == pytest.approx(1.0 * MICROWATT, rel=1e-12)


def test_the_load_capacitors_give_the_crystal_its_rated_load_at_the_assumed_stray_capacitance():
    """Passives document 2.2: CL1 = CL2 = 2 x (CL - Cs). With CL 6 pF and Cs 4.5 pF that is 3 pF."""
    wanted = 2 * (drive.LOAD_CAPACITANCE - drive.STRAY_CAPACITANCE)

    assert drive.LOAD_CAPACITOR == pytest.approx(wanted, rel=1e-12)
    assert drive.LOAD_CAPACITOR == pytest.approx(3 * PICOFARAD, rel=1e-12)


def test_the_hot_series_resistance_is_the_25_c_maximum_times_the_upper_ratio_of_the_research_document():
    """Crystal research document: another maker's typical data shows the series resistance rising 1.25 to 1.43 times
    from 25 to 150 C. 1.43 x 70 kilohms = 100.1 kilohms, taken as 100."""
    assert drive.SERIES_RESISTANCE_HOT_ESTIMATE == pytest.approx(1.43 * drive.SERIES_RESISTANCE_AT_25_C, rel=0.002)
    assert drive.SERIES_RESISTANCE_HOT_ESTIMATE == 100 * KILOHM


def test_the_modules_crystal_at_its_printed_figures_needs_0_615_microamperes_per_volt():
    """By hand: 4 x 70e3 x (2 pi x 32768)^2 x (7.2e-12)^2 = 0.6153 microamperes per volt."""
    value = drive.critical_transconductance(drive.SERIES_RESISTANCE_AT_25_C, drive.SHUNT_CAPACITANCE,
                                            drive.LOAD_CAPACITANCE)

    assert value * 1e6 == pytest.approx(0.6153, abs=0.0001)


def test_the_modules_crystal_reaches_its_drive_level_maximum_at_3_61_volts_on_its_printed_figures():
    """sqrt(8 x 1.0e-6 / 0.6153e-6) = 3.606 V, which is above the 3.6 V supply maximum by 0.006 V."""
    swing = drive.swing_at_drive_level(drive.SERIES_RESISTANCE_AT_25_C, drive.SHUNT_CAPACITANCE,
                                       drive.LOAD_CAPACITANCE, drive.DRIVE_LEVEL_MAXIMUM)

    assert swing == pytest.approx(3.606, abs=0.0005)
    assert 0 < swing - drive.SUPPLY_MAXIMUM < 0.01


def test_the_bench_pass_limit_is_3_02_volts_at_the_hot_estimate():
    """The limit goes with 1 / sqrt(series resistance): 3.606 V x sqrt(70 / 100) = 3.017 V."""
    assert drive.bench_pass_limit() == pytest.approx(3.017, abs=0.0005)


def test_the_drive_level_agrees_with_the_formula_in_an2867_section_3_5_2():
    """AN2867: DL = ESR x (pi x F x Ctot)^2 x Vpp^2 / 2, with ESR = Rm x (1 + C0 / CL)^2 (section 3.5.1). On a
    symmetric load each pin carries 2 x CL to ground, so Ctot = 2 x CL."""
    resistance, shunt, load, swing = 80 * KILOHM, 1.4 * PICOFARAD, 7 * PICOFARAD, 1.3
    loaded_resistance = resistance * (1 + shunt / load) ** 2
    st_formula = loaded_resistance * (math.pi * drive.FREQUENCY * 2 * load) ** 2 * swing ** 2 / 2

    assert drive.drive_level(resistance, shunt, load, swing) == pytest.approx(st_formula, rel=1e-12)


def test_the_drive_level_is_the_power_in_the_motional_resistance():
    """From the crystal's own model: the two pins swing in antiphase, so 2 x the pin amplitude lies across the crystal.
    The motional current is that voltage times omega x (C0 + CL). The power is Rm x the RMS current squared."""
    resistance, shunt, load, swing = 60 * KILOHM, 1.0 * PICOFARAD, 7 * PICOFARAD, 0.8
    amplitude_across_crystal = 2 * (swing / 2)
    motional_current = 2 * math.pi * drive.FREQUENCY * (shunt + load) * amplitude_across_crystal
    power = resistance * motional_current ** 2 / 2

    assert drive.drive_level(resistance, shunt, load, swing) == pytest.approx(power, rel=1e-12)


def test_the_application_note_formula_gives_0_416_microwatts_at_a_rail_to_rail_swing():
    """AN2867 section 3.5.2 as printed, with this board's values: Ctot = CL1 + Cs / 2 = 5 + 4.5 / 2 = 7.25 pF, and
    ESR = 80 kilohms x (1 + 1.4 / 7)^2 = 115.2 kilohms (section 3.5.1). By hand:
    115.2e3 x (pi x 32768 x 7.25e-12)^2 x 3.6^2 / 2 = 0.4158 microwatts."""
    value = drive.drive_level_by_application_note(80 * KILOHM, 1.4 * PICOFARAD, 7 * PICOFARAD, 7.25 * PICOFARAD, 3.6)

    assert value / MICROWATT == pytest.approx(0.4158, abs=0.0001)


def test_the_application_note_formula_gives_0_191_microwatts_for_this_board_at_a_rail_to_rail_swing():
    """AN2867 section 3.5.2 as printed, with this board's values: Ctot = CL1 + Cs / 2 = 3 + 4.5 / 2 = 5.25 pF, and
    ESR = 70 kilohms x (1 + 1.2 / 6)^2 = 100.8 kilohms (section 3.5.1). By hand:
    100.8e3 x (pi x 32768 x 5.25e-12)^2 x 3.6^2 / 2 = 0.1908 microwatts."""
    pin_capacitance = drive.LOAD_CAPACITOR + drive.STRAY_CAPACITANCE / 2
    value = drive.drive_level_by_application_note(drive.SERIES_RESISTANCE_AT_25_C, drive.SHUNT_CAPACITANCE,
                                                  drive.LOAD_CAPACITANCE, pin_capacitance, drive.SUPPLY_MAXIMUM)

    assert pin_capacitance == pytest.approx(5.25 * PICOFARAD, rel=1e-12)
    assert value / MICROWATT == pytest.approx(0.1908, abs=0.0001)


def test_the_stricter_drive_level_is_the_application_note_formula_with_twice_the_load_at_each_pin():
    arguments = (80 * KILOHM, 1.4 * PICOFARAD, 7 * PICOFARAD)
    by_note = drive.drive_level_by_application_note(*arguments, 2 * 7 * PICOFARAD, 1.3)

    assert by_note > 0
    assert drive.drive_level(*arguments, 1.3) == pytest.approx(by_note, rel=1e-12)


def test_four_times_the_power_at_twice_the_swing():
    arguments = (80 * KILOHM, 1.4 * PICOFARAD, 7 * PICOFARAD)

    assert drive.drive_level(*arguments, 1.0) > 0
    assert drive.drive_level(*arguments, 2.0) == pytest.approx(4 * drive.drive_level(*arguments, 1.0), rel=1e-12)


def test_the_swing_at_a_drive_level_is_the_inverse_of_the_drive_level():
    arguments = (80 * KILOHM, 1.4 * PICOFARAD, 7 * PICOFARAD)
    swing = drive.swing_at_drive_level(*arguments, 0.5 * MICROWATT)

    assert drive.drive_level(*arguments, swing) == pytest.approx(0.5 * MICROWATT, rel=1e-12)
    assert swing == pytest.approx(2.044, abs=0.001)


def test_the_supply_current_bounds_the_power_the_oscillator_can_put_into_the_crystal():
    """The fundamental of a one-way current is at most twice its mean (class C), and at most its mean without
    clipping (class A). In steady state that fundamental is gm_crit x the pin amplitude, so the power into the crystal
    is the fundamental squared over 2 x gm_crit. Here: 900 nA and 1 microampere per volt."""
    class_a, class_c = drive.supply_current_bounds(900 * NANOAMPERE, 1e-6)

    assert class_a / MICROWATT == pytest.approx(0.405, rel=1e-9)
    assert class_c / MICROWATT == pytest.approx(1.62, rel=1e-9)


def test_the_estimate_caps_the_class_c_power_at_what_a_rail_to_rail_swing_gives():
    """900 nA into a loop of 0.6153 microamperes per volt: class A (900e-9)^2 / (2 x 0.6153e-6) = 0.658 microwatts,
    class C four times that, which is more than the 0.997 microwatts of a 3.6 V swing. The swing cannot be larger."""
    class_a, class_c = drive.most_power_by_supply_current(drive.SERIES_RESISTANCE_AT_25_C, 900 * NANOAMPERE)

    assert class_a / MICROWATT == pytest.approx(0.658, abs=0.0005)
    assert class_c / MICROWATT == pytest.approx(0.997, abs=0.0005)


def test_on_the_printed_figures_the_supply_current_keeps_every_setting_inside_the_drive_level_maximum():
    for setting, (name, limit, current) in drive.DRIVE_SETTINGS.items():
        class_a, class_c = drive.most_power_by_supply_current(drive.SERIES_RESISTANCE_AT_25_C, current)

        assert class_a <= class_c <= drive.DRIVE_LEVEL_MAXIMUM, setting


def test_at_the_hot_estimate_the_supply_current_keeps_setting_10_inside_the_maximum_and_not_setting_11():
    powers = {setting: drive.most_power_by_supply_current(drive.SERIES_RESISTANCE_HOT_ESTIMATE, current)[1]
              for setting, (name, limit, current) in drive.DRIVE_SETTINGS.items()}

    assert powers["10"] / MICROWATT == pytest.approx(0.688, abs=0.0005)
    assert powers["10"] <= drive.DRIVE_LEVEL_MAXIMUM < powers["11"]


def test_the_report_names_the_pass_limit_for_the_bench(capsys):
    drive.main()
    report = capsys.readouterr().out

    assert "0.615 uA/V" in report
    assert "3.61 V" in report
    assert "Pass: at most 3.02 V peak to peak" in report


def test_the_report_gives_what_the_application_note_formula_allows_at_a_rail_to_rail_swing(capsys):
    """0.191 microwatts at 70 kilohms and 0.273 at 100 kilohms: by ST's formula the supply itself keeps the crystal
    inside 1.0 microwatt. The report must show this next to the stricter figure."""
    drive.main()
    report = capsys.readouterr().out

    assert "0.191 uW" in report
    assert "0.273 uW" in report


def test_the_report_does_not_name_the_part_that_y2_was(capsys):
    drive.main()
    report = capsys.readouterr().out

    assert "ABS07AIG" not in report
    assert "CM7V-T1A" in report
