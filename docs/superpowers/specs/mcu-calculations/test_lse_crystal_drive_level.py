"""Tests for lse_crystal_drive_level.py. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_lse_crystal_drive_level.py

The transconductance check values are ST's own: AN2867 Rev 25, Table 7 (p. 31), prints gm_crit for each tested crystal.
"""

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


def test_the_modules_crystal_at_its_guaranteed_limits_needs_0_957_microamperes_per_volt():
    """The figure the footprint document gives in section 5 for the ABS07AIG at 80 kilohms, 1.4 pF and CL 7 pF."""
    value = drive.critical_transconductance(80 * KILOHM, 1.4 * PICOFARAD, 7 * PICOFARAD)

    assert value * 1e6 == pytest.approx(0.957, abs=0.0005)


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


def test_the_report_names_the_pass_limit_for_the_bench(capsys):
    drive.main()
    report = capsys.readouterr().out

    assert "0.957" in report
    assert "2.04 V" in report


def test_the_report_gives_what_the_application_note_formula_allows_at_a_rail_to_rail_swing(capsys):
    """0.416 microwatts at 80 kilohms and 0.478 at 92 kilohms: by ST's formula the supply itself keeps the crystal
    inside 0.5 microwatts. The report must show this next to the stricter figure."""
    drive.main()
    report = capsys.readouterr().out

    assert "0.416 uW" in report
    assert "0.478 uW" in report
