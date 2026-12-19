# Sub-plan: netlist diode/resistance simulation for mcu-stm32h725

Detail for item 1 of `2026-12-18-mcu-validation-tooling.md`. Goal: turn the
power-path claims in `modules/mcu-stm32h725/v0.0.1/README.md` into executed
checks over the KiCad netlist.

## 0. Source discovery — DONE: BetterSPICE (2026-12-19)

**github.com/arwidcool/BetterSPICE** — Rust/WebAssembly circuit simulator,
v1.2.0 (2026-12-17): imports KiCad 6–10 designs with a report, SPICE
semantics checked signal-by-signal against ngspice, 160,784 vendor SPICE
models from 70+ manufacturers, 132-part Part Wizard whose **Curves** step
digitizes datasheet graphs, transient/AC/DC analysis (F5), `bspice derate`,
a Failure-estimate tab with "Fail this part", headless CLI (`bspice
verify/derate`, budgets enforced on the command line), browser app at
app.bspicesim.com.

- [x] Found: host GitHub, license **GNU Affero GPL v3 + Commons Clause**
  (NOASSERTION on GitHub). Consequence: the tool never enters the CC0 tree;
  anything it outputs must be re-authored with our own datasheet citations
  before it lands in a doc.
- [ ] Install out of tree (Ubuntu installer per their release list — **check
  arm64 availability on this machine first**; if absent, AppImage, NixOS,
  or the browser app for the interactive scenarios and CLI where possible).
- [ ] diodenetlist/kcontrol: never located; BetterSPICE covers the same
  ground, drop the search.
- [ ] Track B (in-house stdlib sim, model: `mcu-calculations/ovp_hot_plug_filter_simulation.py`)
  stays as the fallback and as the home of any scripted check we want in
  CI — BetterSPICE cannot run in the repo's CI if it's arm64-less.

## A. BetterSPICE track (now the primary track)

- [ ] Import `modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch`
  (File > Import, or CLI); read the import report; expect the module-holes
  symbol J2 to import inert — it is copper, not a part.
- [ ] Component parity: 93 BOM components (+ J2 inert) after import.
- [ ] Model assignment pass per part family, checking the vendor catalog
  first (TPS62903, TPS25940, LM74700, DMN3404L, TDK GCJ/CGA, Muraro SM6T
  — 70+ makers may or may not include the exact codes). Where a code is
  missing: Part Wizard from our `datasheets/` PDF, **Curves** step for
  the TDK capacitor/TFM inductor curves (we already digitized the same
  curves in `smps_inductor_hot_saturation.py`) and SMPS/clamp types for
  the TI parts.
- [ ] Mark unmodeled parts honestly in this plan rather than assigning a
  look-alike — the tool itself tags models Unverified until datasheet-checked.
- [ ] Run the five scenarios (section C): F5 transient for 1–3, "Fail
  this part" for 4, DC analysis for 5; `bspice derate` output compared
  against the README ratings table (500 mA / 225 mA / 1.88–2.29 A rows).
- [ ] Keep every model file we author outside the repo (AGPL boundary:
  the part definitions derived from vendor datasheets stay in `~/tools/`);
  record in docs only the scenario outcomes plus our own citations.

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
