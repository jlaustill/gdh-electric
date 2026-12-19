# mcu-stm32h725: power-path simulation decks

Dedicated to the public domain under CC0 1.0. These ngspice decks are the [sim] evidence of the power-path doc §9
(`../2026-12-05-mcu-power-path-parts.md`), from section 1 of `../../plans/2026-12-18-mcu-validation-tooling.md`.

Each deck holds the parts that its scenario needs, on the nets of the KiCad netlist, with the vendor models of
BetterSPICE 1.2.0's library. The decks name the vendor files in `/usr/lib/BetterSPICE/models` and copy none of
them. BetterSPICE itself is GNU AGPL v3 with the Commons Clause, and stays out of this repository.

Run one with `/usr/bin/python3 -I -B run_deck.py DECK.cir --temps=25,125 --signals 'V(NET)'` (BetterSPICE 1.2.0
installed from its `.deb`). Tests: `/usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_run_deck.py`.

| Deck | Scenario | What it gives |
|---|---|---|
| `dmn3404l_model_check.cir` | (models) | DMN3404L model against its datasheet: VGS(th) at 250 µA, RDS(on) at VGS 4.5 V and 3 V |
| `sm6t6v8cay_smoke.cir` | (models) | ST's SM6T6V8CAY runs in BetterSPICE's ngspice; D1's I-V to 9 V |
| `scenario1_rail_9_to_12v.cir` | 1 | D1 behind a stiff 9 V and 12 V source, and behind 0.1, 0.25, 1 and 3 A limits |
| `scenario3_vbus_over_voltage.cir` | 3 | U5's trip on a VBUS ramp, then 18 V and 20 V; D3's current through `VD3` |
| `scenario4_one_mosfet_open.cir` | 4 | Q3 alone at the stacked corner: drop and VGS |
| `scenario5_driven_row.cir` | 5 | + row swept 0 to 5 V: the drop across Q3 and Q4 (D1 left out, see the deck) |
| `scenario5_driven_row_with_d1.cir` | 5 | The same with D1, at 25 °C, to show that D1 changes nothing |
| `scenario5_floating_row_d1_model.cir` | 5 | + row floating, D1 as ST's model (25 °C only: it does not converge hot) |
| `scenario5_floating_row_leak_25c.cir` | 5 | + row floating, D1 as a resistor at its 25 °C IRM maximum |
| `scenario5_floating_row_leak_85c.cir` | 5 | + row floating, D1 as a resistor at its 85 °C IRM maximum |

Known limits of the models (power-path doc §9): the DMN3404L model is a typical part; TI's TPS25940A model has no
temperature dependence; ST's bidirectional SM6T6V8CAY subcircuit does not converge cold, or hot beside the
DMN3404L model. U2 (encrypted), U3 and U4 (no model) appear in no deck.
