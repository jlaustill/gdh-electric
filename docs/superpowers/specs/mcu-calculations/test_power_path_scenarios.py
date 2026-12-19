"""Tests for power_path_scenarios.py. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_power_path_scenarios.py
"""

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import power_path_scenarios as scenarios  # noqa: E402


def netlist_with(rail_ground, gate):
    return {"nets": {
        "/RAIL_GND": [{"reference": reference, "pin": "1", "pin type": ""} for reference in rail_ground],
        "/RAIL_GROUND_SWITCH_GATE": [{"reference": reference, "pin": "1", "pin type": ""} for reference in gate],
    }}


def test_tvs_power_limit_is_the_junction_headroom_over_the_thermal_resistance():
    assert scenarios.tvs_steady_power_limit(125.0, 25.0) == pytest.approx(1.0)


def test_tvs_survives_only_below_a_fraction_of_an_ampere_on_the_bare_footprint():
    # 125 C of headroom over 145 C/W is 0.862 W; at the 6.45 V minimum breakdown that is 0.134 A.
    assert scenarios.tvs_surviving_current_limit(145.0, 25.0) == pytest.approx(0.1337, abs=1e-4)


def test_the_enable_divider_starts_the_regulator_at_four_times_the_en_threshold():
    assert scenarios.regulator_start_range() == pytest.approx((3.88, 4.12))


def test_the_regulator_stays_off_with_three_point_three_volts_on_the_rail():
    assert not scenarios.regulator_can_start_from_rail(3.3)


def test_regulator_start_refuses_a_rail_where_the_ideal_diode_starts():
    with pytest.raises(ValueError):
        scenarios.regulator_can_start_from_rail(4.0)


def test_cc_resistors_take_their_rated_power_at_eighteen_volts():
    assert scenarios.cc_resistor_watts(18) == pytest.approx(0.0635, abs=1e-4)
    assert scenarios.cc_resistor_watts(18) <= scenarios.CC_RESISTOR_RATING_WATTS


def test_floating_row_gate_matches_the_divider_of_leakage_and_gate_network():
    # 50 uA at 5.8 V is 116 k; 3.322 V x 101 k / 217 k = 1.546 V at VIN, 0.99 of it at the gate.
    assert scenarios.floating_row_gate_volts(85) == pytest.approx(1.531, abs=1e-3)
    assert scenarios.floating_row_gate_volts(25) < scenarios.GATE_THRESHOLD_MINIMUM_VOLTS < scenarios.floating_row_gate_volts(85)


def test_rail_ground_pair_drop_halves_one_mosfets_drop():
    assert scenarios.rail_ground_pair_drop(3.0, 85) == pytest.approx(0.5 * 0.095 / 2)


def test_rail_ground_pair_drop_refuses_a_gate_below_the_datasheet_row():
    with pytest.raises(ValueError):
        scenarios.rail_ground_pair_drop(2.5, 25)


def test_isolation_passes_on_the_designed_nets():
    assert scenarios.rail_ground_isolation_problems(netlist_with(["D1", "Q3", "Q4", "J2"], ["R14", "R15", "Q3", "Q4"])) == []


def test_isolation_fails_when_the_microcontroller_reaches_the_gate_net():
    problems = scenarios.rail_ground_isolation_problems(netlist_with(["D1", "Q3", "Q4"], ["R14", "R15", "Q3", "Q4", "U1"]))
    assert any("microcontroller" in problem for problem in problems)


def test_isolation_fails_when_a_net_is_missing():
    assert scenarios.rail_ground_isolation_problems({"nets": {}}) == [
        "net RAIL_GND is not in the netlist", "net RAIL_GROUND_SWITCH_GATE is not in the netlist"]


def test_the_committed_schematic_passes():
    lines, passed = scenarios.report(scenarios.check_netlist.export_netlist(scenarios.SCHEMATIC))
    assert passed, lines
