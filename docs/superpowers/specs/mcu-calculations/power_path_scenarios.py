#!/usr/bin/env python3
"""Power-path scenarios of the module README that need datasheet arithmetic or a netlist check, not a circuit model.
Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B power_path_scenarios.py   (standard library and kicad-cli; prints the report, exits 1 on a
     netlist failure)

Track B of `docs/superpowers/plans/2026-12-18-mcu-validation-tooling.md`, section 1. Track A (BetterSPICE) runs the
parts with vendor models; this script holds what no model covers:

- Scenario 1, rail at 9 to 12 V: the steady power that D1 (SM6T6V8CAY) can take for a 150 C junction, and the supply
  current limit below which D1 survives. SM6TY datasheet DS6905 Rev 10: VBR 6.45 V minimum (Table 2, p. 3),
  Tj max 150 C (p. 1), Rth(j-a) about 145 C/W on the recommended footprint and about 50 C/W with 5 cm2 of copper
  under each lead (Figure 12, p. 5, read from the graph).
- Scenario 2, rail at 3.3 V: whether the regulator starts. LM74700-Q1 starts at 3.9 V (power-path doc section 2.1,
  LM74700-Q1 p. 1), so below that Q1's body diode feeds the ORed supply, which then cannot exceed the rail. The EN
  divider (R12 300 k over R13 100 k) starts TPS62903-Q1 at 3.88 to 4.12 V on the ORed supply (EN rising 0.97 to
  1.03 V, SLVSG65A p. 6; power-path doc section 3.2).
- Scenario 3, the CC resistors: R7 and R8 (5.1 kOhm) at 18 V, against the 64 mW that the USB-C doc rates them for
  (section 0).
- Scenario 4, one rail-ground MOSFET open: the netlist shows no circuit that could detect it.
- Scenario 5, USB only: the drop across Q3 and Q4 in parallel at the 3V3 hole's 0.5 A, from the datasheet maximum
  RDS(on) at VGS 3 V: 74, 82 and 95 mOhm at -40, 25 and 85 C (DMN3404L datasheet p. 3). The gate gets 0.99 times the
  + row voltage (R14 1 k, R15 100 k; power-path doc section 2.4). Pass limit 37 mV, the ground offset that the
  power-path doc accepts in normal use (section 2.5, option (b)).
  With the + row undriven (VIN floating under USB power), D1's leakage from RAIL_GND (at the 3V3 hole's 3.322 V)
  into VIN lifts the gates through R14 and R15. The bound models that leakage as a resistor that passes D1's IRM
  maximum at VRM 5.8 V: 20 uA at 25 C, 50 uA at 85 C (DS6905 Table 2, p. 3), against VGS(th) minimum 1.0 V (DMN3404L
  p. 3, at 25 C; lower when hot, Figure 7).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "mcu-kicad"))
import check_netlist  # noqa: E402

SCHEMATIC = pathlib.Path(__file__).resolve().parents[4] / "modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch"

JUNCTION_MAXIMUM_CELSIUS = 150.0
D1_BREAKDOWN_MINIMUM_VOLTS = 6.45
D1_THERMAL_RESISTANCE_CELSIUS_PER_WATT = {"recommended footprint": 145.0, "5 cm2 copper under each lead": 50.0}

LM74700_START_VOLTS = 3.9
REGULATOR_ENABLE_RISING_VOLTS = (0.97, 1.03)
ENABLE_DIVIDER_RATIO = 100e3 / (300e3 + 100e3)
REGULATOR_SET_POINT_VOLTS = 3.322

CC_RESISTOR_OHMS = 5.1e3
CC_RESISTOR_RATING_WATTS = 0.064

D1_STAND_OFF_VOLTS = 5.8
D1_LEAKAGE_MAXIMUM_AMPERES = {25: 20e-6, 85: 50e-6}
GATE_THRESHOLD_MINIMUM_VOLTS = 1.0
GATE_NETWORK_OHMS = 1e3 + 100e3

GATE_DIVIDER_RATIO = 100e3 / (100e3 + 1e3)
RDS_ON_MAXIMUM_AT_3_VOLTS_OHMS = {-40: 0.074, 25: 0.082, 85: 0.095}
THREE_V_THREE_HOLE_RATING_AMPERES = 0.5
ACCEPTED_GROUND_OFFSET_VOLTS = 0.037

RAIL_GROUND_NET = "RAIL_GND"
RAIL_GROUND_GATE_NET = "RAIL_GROUND_SWITCH_GATE"
RAIL_GROUND_NET_MEMBERS = {"D1", "Q3", "Q4", "J2"}
RAIL_GROUND_GATE_NET_MEMBERS = {"R14", "R15", "Q3", "Q4"}
MICROCONTROLLER = "U1"


def tvs_steady_power_limit(thermal_resistance, ambient):
    """The steady power that takes the junction to its 150 C maximum."""
    return (JUNCTION_MAXIMUM_CELSIUS - ambient) / thermal_resistance


def tvs_surviving_current_limit(thermal_resistance, ambient, clamp_volts=D1_BREAKDOWN_MINIMUM_VOLTS):
    """The largest supply current that D1 can carry for ever. The lowest clamp voltage gives the largest current."""
    return tvs_steady_power_limit(thermal_resistance, ambient) / clamp_volts


def regulator_start_range():
    """The ORed-supply voltage at which the EN divider starts the regulator: (lowest, highest)."""
    return tuple(threshold / ENABLE_DIVIDER_RATIO for threshold in REGULATOR_ENABLE_RISING_VOLTS)


def regulator_can_start_from_rail(rail_volts):
    """False when U3 has not started (its FET off, the body diode feeding the ORed supply, which then stays at or
    below the rail) and the rail is below the lowest start point of the regulator."""
    if rail_volts >= LM74700_START_VOLTS:
        raise ValueError("U3 starts at this rail voltage; the body-diode path does not apply")
    return rail_volts >= regulator_start_range()[0]


def cc_resistor_watts(volts):
    return volts * volts / CC_RESISTOR_OHMS


def floating_row_gate_volts(temperature, rail_ground_volts=REGULATOR_SET_POINT_VOLTS):
    """The gate of Q3 and Q4 with the + row floating and D1 at its IRM maximum, as a resistor from RAIL_GND to VIN."""
    leakage_ohms = D1_STAND_OFF_VOLTS / D1_LEAKAGE_MAXIMUM_AMPERES[temperature]
    vin = rail_ground_volts * GATE_NETWORK_OHMS / (GATE_NETWORK_OHMS + leakage_ohms)
    return GATE_DIVIDER_RATIO * vin


def rail_ground_pair_drop(row_volts, temperature, load_amperes=THREE_V_THREE_HOLE_RATING_AMPERES):
    """The drop across Q3 and Q4 in parallel. Valid only where the gate gets at least the datasheet's 3 V."""
    gate_volts = GATE_DIVIDER_RATIO * row_volts
    if gate_volts < 3.0 - 0.05:
        raise ValueError(f"gate {gate_volts:.2f} V: the datasheet gives no RDS(on) maximum below VGS 3 V")
    return load_amperes * RDS_ON_MAXIMUM_AT_3_VOLTS_OHMS[temperature] / 2


def rail_ground_isolation_problems(netlist):
    """The reasons, if any, that a circuit could see the loss of Q3 or Q4 (scenario 4)."""
    problems = []
    for net, allowed in ((RAIL_GROUND_NET, RAIL_GROUND_NET_MEMBERS), (RAIL_GROUND_GATE_NET, RAIL_GROUND_GATE_NET_MEMBERS)):
        nodes = netlist["nets"].get(net) or netlist["nets"].get("/" + net)
        if nodes is None:
            problems.append(f"net {net} is not in the netlist")
            continue
        members = {node["reference"] for node in nodes}
        if members - allowed:
            problems.append(f"net {net} also reaches {sorted(members - allowed)}")
        if MICROCONTROLLER in members:
            problems.append(f"net {net} reaches a microcontroller pin")
    return problems


def report(netlist):
    lines = ["Scenario 1: D1 behind a supply of 9 to 12 V, 25 C ambient"]
    for copper, resistance in D1_THERMAL_RESISTANCE_CELSIUS_PER_WATT.items():
        lines.append(f"  {copper} ({resistance:.0f} C/W): {tvs_steady_power_limit(resistance, 25):.2f} W steady, "
                     f"so D1 survives a supply limited below {tvs_surviving_current_limit(resistance, 25):.2f} A")
    low, high = regulator_start_range()
    starts = regulator_can_start_from_rail(3.3)
    lines += ["Scenario 2: 3.3 V on the rail, no USB",
              f"  ORed supply at most 3.30 V; the EN divider starts the regulator at {low:.2f} to {high:.2f} V: "
              + ("the regulator can start" if starts else "the regulator stays off, 3V3 has no supply")]
    lines += ["Scenario 3: R7 and R8 on CC1 and CC2",
              f"  {cc_resistor_watts(18) * 1e3:.1f} mW at 18 V against {CC_RESISTOR_RATING_WATTS * 1e3:.0f} mW"]
    problems = rail_ground_isolation_problems(netlist)
    lines += ["Scenario 4: no circuit sees a rail-ground MOSFET fail open",
              "  " + ("PASS" if not problems else "FAIL: " + "; ".join(problems))]
    lines.append("Scenario 5: + row at 3.0 V, 0.5 A returned through Q3 and Q4, datasheet maximum RDS(on) at VGS 3 V")
    for temperature in sorted(RDS_ON_MAXIMUM_AT_3_VOLTS_OHMS):
        drop = rail_ground_pair_drop(3.0, temperature)
        verdict = "PASS" if drop <= ACCEPTED_GROUND_OFFSET_VOLTS else "FAIL"
        lines.append(f"  {temperature:>4} C: {drop * 1e3:.1f} mV against {ACCEPTED_GROUND_OFFSET_VOLTS * 1e3:.0f} mV  {verdict}")
    lines.append("Scenario 5: + row floating, D1 at its IRM maximum, against VGS(th) minimum 1.0 V")
    for temperature in sorted(D1_LEAKAGE_MAXIMUM_AMPERES):
        gate = floating_row_gate_volts(temperature)
        state = "below" if gate < GATE_THRESHOLD_MINIMUM_VOLTS else "above: a low-threshold part conducts"
        lines.append(f"  {temperature:>4} C: gate {gate:.2f} V, {state}")
    return lines, not problems


def main():
    lines, passed = report(check_netlist.export_netlist(SCHEMATIC))
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
