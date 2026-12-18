# Sub-plan: netlist diode/resistance simulation for mcu-stm32h725

Detail for item 1 of `2026-12-18-mcu-validation-tooling.md`. Goal: turn the
power-path claims in `modules/mcu-stm32h725/v0.0.1/README.md` into executed
checks over the KiCad netlist.

## 0. Source discovery (blocking for track A; no verified URLs yet)

The community tools **diodenetlist** and **kcontrol** could not be located from
this session (GitHub search returns zero hits for the names; guessed GitHub
and GitLab paths 404). Do not commit any URL for them until verified.

- [ ] Search from a browser: `diodenetlist`, `kcontrol netlist diode`,
  `diode netlist KiCad`; check the kicad-power-supply / netlist-testing
  community pages, hackaday.io and Reddit r/kicad for the authors' links.
- [ ] Record the found repo (host, path, license, last activity) here.
  If the license is GPL-class, the tool stays outside the CC0 tree
  (`~/tools/`), never vendored.
- [ ] If not found or stalled: **track B is the default** — the repo already
  does simulation in-house, stdlib-only (see `mcu-calculations/`
  `ovp_hot_plug_filter_simulation.py` as the model script).

## A. External tool track (only if step 0 succeeded)

- [ ] Build out of tree; run its KiCad-netlist reader on
  `/tmp/mcu.netlist` (export: `kicad-cli sch export netlist
  modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch -o /tmp/mcu.netlist`).
- [ ] Map netlist pins (already named `<side>-<row>-<pos>` and part pins) to
  the tool's node model; diff its component count against BOM.csv (93 + J2).
- [ ] Run the five scenarios (section C) with the tool; log outputs here.

## B. In-house simulator (default; CC0, matches repo precedent)

- [ ] New script `docs/superpowers/specs/mcu-calculations/netlist_diode_sim.py`:
  parse `/tmp/mcu.netlist` with the existing `mcu-footprint/s_expression.py`;
  build the net graph.
- [ ] Classify components from BOM.csv Footprint/Manufacturer Part:
  TVS = `SM6T*` + `BAS*` (clamping), ideal diode = `LM74700`, MOSFET =
  `DMN3404`, ESD part = `ESDA6V1`, switch = `TPS62903` / `TPS25903`...
  (TPS25940), series R/C from the resistors/capacitors.
- [ ] Part state machine: a TVS passes when the driving voltage exceeds its
  datasheet breakdown min, then sits passed until replaced; MOSFET can be
  failed short or (for scenario 4) failed open; ideal diode passes on
  >~2 V reverse; cite the datasheet page for each constant from
  `modules/mcu-stm32h725/v0.0.1/datasheets/` in the script header, like
  the model script does.
- [ ] Resistance math for the impedance checks (Thevenin over the resistors
  and capacitors in the paths; reuse `usb_pair_impedance.py` helpers if
  suitable).
- [ ] Companion `test_netlist_diode_sim.py` with the repo's test style.

## C. Scenarios (pass conditions; same five as the parent plan)

- [ ] 1. Rail 9–12 V: `D1` SM6T6V8CAY passes (VRM 5.80 V, VBR min 6.45 V,
  DS6905 p. 3); supply chain must then be dead; README line 56 "a 9 to 12 V
  mistake makes that TVS fail short".
- [ ] 2. Rail 3.3 V: no diode passes; TPS62903 cannot hold its 3.322 V set
  point → brown-out, no damage (README power table; set point from
  TPS62903 p. 24 Table 9-2).
- [ ] 3. VBUS 20 V: OVP trips at ≤6.36 V (R16/R17 divider window from
  `ovp_divider_window.py`); FETs off; "protection does not cover a 20 V
  source" means: survives to 18 V, trip at 20 V — both must read out.
- [ ] 4. One rail-ground DMN3404 failed open: surviving parallel MOSFET
  still blocks ESD; assert the netlist contains no detection net for the
  loss (README: "the module has no circuit that detects the loss of one").
- [ ] 5. USB-only: with the + signal rows unjumpered, RAIL GND has no
  finite impedance to VBUS (floating net); jumpering the 3V3 hole to a +
  row closes it — measure the resulting impedance and check the README's
  "about 3 V or more" boundary.

## D. Landing

- [ ] Each executed scenario appends one line to the power-path doc /
  footprint doc §9 evidence (figures with script + datasheet citation), and
  ticks the box above.
- [ ] Any mismatch between sim and README: open/close in
  [Issue 1](https://github.com/jlaustill/gdh-electric/issues/1) — never
  silently edit the README.
- [ ] Hygiene: `python3 -I` stdlib only, no tool output committed unless it
  becomes a module deliverable (it shouldn't; these are design checks).
