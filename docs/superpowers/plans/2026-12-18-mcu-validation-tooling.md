# mcu-stm32h725: validation tooling plan

Checklist of external validators for the module's schematic and board, beyond the
in-repo suite (`check_outputs.py`, green as of 2026-12-18). Tick `[ ]` → `[X]`
as each step is done. Everything below is software; the bench items in the
module README's Test status section are out of scope here.

Machine assumptions: KiCad 9.0.9 source build at `/usr/local`, libraries at
`/usr/share/kicad`, repo at `~/code/gdh-electric`. Netlist for all netlist-based
steps: `kicad-cli sch export netlist
modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch -o /tmp/mcu.netlist`
(already exported once as `/tmp/nl.sexp`).

## 1. Netlist electrical simulation (power-path claims become executable tests)

- [ ] Get the netlist and confirm it parses: the sexpr above; compare its
  94 components against BOM.csv's 93 designators + J2.
- [x] Locate the netlist/diode simulator: **BetterSPICE** found —
  <https://github.com/arwidcool/BetterSPICE> (Rust, v1.2.0, KiCad import,
  SPICE/ngspice semantics, 160,784 vendor models, headless CLI). License is
  GNU Affero GPL v3 + Commons Clause: tool stays out of the CC0 tree; its
  outputs must be re-authored with our own datasheet citations before they
  land in docs. diodenetlist/kcontrol remain unlocated — BetterSPICE covers
  the same ground.
- [ ] Map the netlist to a diodenetlist net (its netlist reader takes KiCad
  netlists; pins are already named like `R-outer-17`).
- [ ] Scenario: rail at 9–12 V → the SM6T6V8CAY on VIN fails short (README:
  "a 9 to 12 V mistake makes that TVS fail short").
- [ ] Scenario: rail at 3.3 V → module browns out, no damage (README power
  table, line 1).
- [ ] Scenario: VBUS at 20 V → TPS25940 OVP trips, FETs off (README:
  protection does not cover a 20 V source).
- [ ] Scenario: one rail-ground MOSFET fails open → second carries,
  no detection circuit sees it (README power table, last line).
- [ ] Scenario: USB-only, nothing on the + row → RAIL GND is not a return
  path (README USB-only rule).
- [ ] **kcontrol** — same source-discovery caveat as diodenetlist; wrap the
  scenarios above as repeatable scripted tests if a located build cooperates;
  otherwise keep hand-run scenario notes here.

## 2. Impedance claims — independent solver

- [ ] Prefer **BetterSPICE DC analysis** for these impedances (it solves
  output resistance for any divider — no separate tool needed); build
  **resnet** only as a cross-check if BetterSPICE's arm64 build is missing.
- [ ] VIN link between the two rail ends ≈ 39 mΩ at 20 °C; rail ground
  ≈ 36 mΩ (README "Fit it to a breadboard", line 4 — compare with
  `docs/superpowers/specs/mcu-calculations/rail_3v3_capacitance.py`).
- [ ] USB pair impedance cross-check against
  `mcu-calculations/usb_pair_impedance.py`.

## 3. Chip register layer

- [ ] Get **ST Micro Configuration Builder** (official app; Java — runs
  headless-ish or GUI) — validate the micro's designed config: PWR_CR3
  direct-SMPS, VOS0 clock, LSE enable.
- [ ] In the Builder, confirm the LSEDRV encoding it ships agrees with
  RM0468 Rev 3 p. 322 (the module README already says AN5419 has it
  swapped — record which doc the Builder's DB follows).
- [ ] Get **svdconv / SVDDatabase** (author/URL still unverified — locate
  from a browser like BetterSPICE was; the ecosystem is the STM32
  power-config community) and validate the config the Builder emits as an SVD; note this as the
  future CI check for `registers/` per spec §1 (if a `registers/` folder is
  added later, `svdconv --cnx` output must be committed beside the SVD).

## 4. KiCad's own unexercised knobs

- [ ] `kicad-cli pcb render` a 3D PNG and compare against
  `Picture.png` (README says the picture is a render from the board).
- [ ] `kicad-cli sch export bom` — confirm the CSV BOM equals BOM.csv's
  designator sets (the suite does this; keep as a standalone artifact check).
- [ ] `kicad-cli fp` / `kicad-cli sym` integrity over
  `gdh-mcu-stm32h725.pretty` / `.kicad_sym` (resolve every lib_id, no
  dangling entries).
- [ ] The SPICE leg of the QA harness: ngspice is what BetterSPICE checks
  against — treat BetterSPICE as the SPICE check for this module and skip
  wiring ngspice into our own build unless the arm64 question in the sub-plan
  lands the other way.
- [ ] Enable `KICAD_QA_TOOLING` in the source build (or use the `qa/`
  arm64 Dockerfile upstream) and run KiCad's own QA harness against the
  board/schematic.
- [ ] Decision: upgrade the build to **KiCad 10** for `kicad-cli pcb
  pintest` (scripted Placement Test: every pad vs the fab rules in
  `fabrication-rules.csv`). Tag the module output `9.0.9` until then —
  the Gerber version stamp is part of the committed bytes.
- [ ] If not upgrading yet: run the **Placement Test** interactively in
  the 9.0.9 GUI and screenshot results into this plan's notes.

## 5. Landing

- [ ] For each tool that proves a claim or finds a mismatch, append the
  outcome as a line under the relevant doc section (power-path doc, README
  Ratings/exceptions, or Test status) — do not commit tool output as module
  artifacts unless it becomes a deliverable.
- [ ] File or close items in [Issue 1](https://github.com/jlaustill/gdh-electric/issues/1)
  for anything the simulators disagree with the docs.
- [ ] Keep tool builds out of the repo (GPL/CC0 separation; the repo has
  no build dirs — hygiene check would also flag stray paths).
