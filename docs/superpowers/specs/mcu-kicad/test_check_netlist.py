"""Failing-case tests for check_netlist.py's pin-tie check (KiCad plan Review Focus 1, 3 and 5): each wrong schematic the
plan names, made by moving pins between nets of the committed schematic's netlist, must fail the check. Dedicated to the
public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_check_netlist.py
"""

import copy
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_board  # noqa: E402
import check_netlist  # noqa: E402
import design_sources  # noqa: E402


@pytest.fixture(scope="module")
def committed_netlist():
    return check_netlist.export_netlist(check_board.SCHEMATIC_PATH)


def moved(netlist, moves):
    """A copy of netlist with each (reference, pin) of moves taken off its net and put on the named net."""
    changed = copy.deepcopy(netlist)
    for (reference, pin), net in moves.items():
        node = next(node for nodes in changed["nets"].values() for node in nodes
                    if (node["reference"], node["pin"]) == (reference, pin))
        for nodes in changed["nets"].values():
            if node in nodes:
                nodes.remove(node)
        changed["nets"].setdefault(net, []).append(node)
    return changed


def pin_ties_output(netlist, capsys):
    report = design_sources.CheckReport()
    check_netlist.check_pin_ties(netlist, report)
    return report.failures, capsys.readouterr().out


def test_the_committed_netlist_passes_the_pin_ties(committed_netlist, capsys):
    failures, output = pin_ties_output(committed_netlist, capsys)
    assert failures == 0, output


def test_rail_ground_merged_into_module_ground_fails_the_pin_ties(committed_netlist, capsys):
    merged = copy.deepcopy(committed_netlist)
    merged["nets"]["GND"] += merged["nets"].pop("RAIL_GND")
    failures, output = pin_ties_output(merged, capsys)
    assert failures == 1 and output.startswith("FAIL  pin ties"), output


def test_a_ground_leg_mosfet_with_source_and_drain_swapped_fails_the_pin_ties(committed_netlist, capsys):
    swapped = moved(committed_netlist, {("Q3", "2"): "RAIL_GND", ("Q3", "3"): "GND"})
    failures, output = pin_ties_output(swapped, capsys)
    assert failures == 1 and "Q3" in output, output


def test_d_plus_and_d_minus_swapped_at_the_connector_fails_the_pin_ties(committed_netlist, capsys):
    swapped = moved(committed_netlist, {("J1", "A6"): "PA11", ("J1", "B6"): "PA11",
                                        ("J1", "A7"): "PA12", ("J1", "B7"): "PA12"})
    failures, output = pin_ties_output(swapped, capsys)
    assert failures == 1 and "J1" in output, output


def test_both_configuration_channel_contacts_on_one_resistor_fails_the_pin_ties(committed_netlist, capsys):
    shared = moved(committed_netlist, {("J1", "B5"): "CC1"})
    failures, output = pin_ties_output(shared, capsys)
    assert failures == 1 and "J1" in output, output


def test_one_plug_orientation_left_unconnected_fails_the_pin_ties(committed_netlist, capsys):
    one_sided = moved(committed_netlist, {("J1", "B6"): "unconnected-(J1-D+-PadB6)",
                                          ("J1", "B7"): "unconnected-(J1-D--PadB7)"})
    failures, output = pin_ties_output(one_sided, capsys)
    assert failures == 1 and "J1" in output, output
