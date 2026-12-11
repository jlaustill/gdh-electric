"""Tests for smps_inductor_hot_saturation.py. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_smps_inductor_hot_saturation.py

The curve files are TDK's own export, saved in ../mcu-passives-research/. The figures the tests hold the script to are
the ones that `2026-12-05-mcu-passives.md` section 3 quotes.
"""

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import smps_inductor_hot_saturation as saturation  # noqa: E402

MICROHENRY = 1e-6

# The form of one TDK curve file: five header lines, the label with the ambient temperature, the column names and
# the points.
EXPORT = ('"TDK Corporation"\r\n"Creation Date : December 11, 2026 (GMT)"\r\n\r\n"DC Bias Characteristic"\r\n\r\n'
          '"TFM252012ALMA2R2MTAA(Amb. Temp. = -55 °C)"\r\n"DC/A","Inductance/H"\r\n'
          '"0.00000E+0","2.00000E-6"\r\n"2.00000E+0","1.00000E-6"\r\n\r\n')


def test_the_points_of_an_export_are_amperes_and_henries():
    curve = saturation.read_curve(EXPORT)

    assert curve.points == [(0.0, 2.0e-6), (2.0, 1.0e-6)]


def test_the_label_of_an_export_gives_the_part_and_the_ambient_temperature():
    curve = saturation.read_curve(EXPORT)

    assert curve.part == "TFM252012ALMA2R2MTAA"
    assert curve.ambient_temperature == -55.0


def test_an_export_without_points_is_refused():
    with pytest.raises(ValueError):
        saturation.read_curve('"TDK Corporation"\r\n"TFM252012ALMA2R2MTAA(Amb. Temp. = 20 °C)"\r\n')


def test_an_export_of_another_graph_is_refused():
    """TDK's temperature-rise export has the same label and the same form of points. Its columns have other names."""
    other_graph = EXPORT.replace('"DC/A","Inductance/H"', '"DC/A","Temperature Rise/°C"')

    with pytest.raises(ValueError):
        saturation.read_curve(other_graph)


def test_the_committed_temperature_rise_file_is_not_read_as_an_inductance_curve():
    path = saturation.CURVE_FOLDER / "TFM252012ALMA2R2MTAA-tdk-temperature-rise.csv"

    with pytest.raises(ValueError):
        saturation.read_curve(path.read_text(encoding="utf-8"))


def test_the_current_at_a_drop_is_interpolated_between_the_two_nearest_points():
    """10 units at 0 A and 0 units at 10 A: the line is 30 % down at 3 A."""
    assert saturation.current_at_inductance_drop([(0.0, 10.0), (10.0, 0.0)], 0.30) == pytest.approx(3.0)


def test_the_drop_is_counted_from_the_inductance_at_zero_current():
    """The first segment is flat, so the 30 % point lies in the second one: 10 -> 7 is three tenths of 10 -> 0."""
    points = [(0.0, 10.0), (1.0, 10.0), (2.0, 0.0)]

    assert saturation.current_at_inductance_drop(points, 0.30) == pytest.approx(1.3)


def test_a_curve_that_ends_before_the_drop_gives_no_current():
    assert saturation.current_at_inductance_drop([(0.0, 10.0), (1.0, 9.0)], 0.30) is None


def test_the_inductance_at_a_current_is_interpolated():
    assert saturation.inductance_at_current([(0.0, 10.0), (2.0, 6.0)], 0.5) == pytest.approx(9.0)


def test_the_inductance_past_the_last_point_is_not_guessed():
    assert saturation.inductance_at_current([(0.0, 10.0), (2.0, 6.0)], 2.5) is None


def test_the_committed_curves_are_the_four_temperatures_of_the_tdk_page():
    curves = saturation.committed_curves()

    assert [curve.ambient_temperature for curve in curves] == [-55.0, 20.0, 110.0, 150.0]
    assert {curve.part for curve in curves} == {"TFM252012ALMA2R2MTAA"}


@pytest.mark.parametrize("temperature, current", [(-55.0, 3.839), (20.0, 3.175), (110.0, 2.644), (150.0, 2.458)])
def test_the_thirty_percent_drop_current_of_each_committed_curve(temperature, current):
    """The figures of the passives document, section 3."""
    curve = next(curve for curve in saturation.committed_curves() if curve.ambient_temperature == temperature)

    assert saturation.current_at_inductance_drop(curve.points, 0.30) == pytest.approx(current, abs=0.0005)


@pytest.mark.parametrize("temperature, inductance", [(20.0, 1.926), (110.0, 1.933), (150.0, 1.915)])
def test_the_inductance_at_the_required_current_hardly_moves_with_temperature(temperature, inductance):
    curve = next(curve for curve in saturation.committed_curves() if curve.ambient_temperature == temperature)
    value = saturation.inductance_at_current(curve.points, saturation.REQUIRED_SATURATION_CURRENT)

    assert value / MICROHENRY == pytest.approx(inductance, abs=0.0005)


def test_the_saturation_current_falls_as_the_part_gets_hotter():
    """This order is what lets the 110 C and 150 C curves bracket the 125 C figure that TDK does not give."""
    currents = [saturation.current_at_inductance_drop(curve.points, 0.30) for curve in saturation.committed_curves()]

    assert currents == sorted(currents, reverse=True)


def test_the_hottest_curve_keeps_1_45_times_the_required_current():
    assert saturation.margin_at_the_hottest_curve() == pytest.approx(1.446, abs=0.0005)


def test_the_guaranteed_rating_scaled_by_the_hot_curve_stays_above_the_requirement():
    """2.8 A guaranteed at 20 C, times the ratio of the 150 C curve to the 20 C curve (2.4577 A / 3.1748 A).
    An estimate, not a TDK figure."""
    assert saturation.scaled_guaranteed_current(150.0) == pytest.approx(2.167, abs=0.0005)


@pytest.mark.parametrize("current, verdict", [(2.46, "PASS"), (1.7, "PASS"), (1.69, "OWNER ACCEPTANCE NEEDED"),
                                              (1.0, "OWNER ACCEPTANCE NEEDED"), (0.99, "FAIL")])
def test_the_verdict_follows_row_b4_of_the_circuit_blocks_document(current, verdict):
    """At least 1.7 A passes. From 1.0 A up to 1.7 A the owner must accept the figure. Below 1.0 A it fails."""
    assert saturation.verdict(current) == verdict


def test_the_report_gives_the_hot_figures_and_the_verdict(capsys):
    saturation.main()
    report = capsys.readouterr().out

    assert "110 C" in report and "2.64 A" in report
    assert "150 C" in report and "2.46 A" in report
    assert "PASS" in report
    assert "for reference only" in report
