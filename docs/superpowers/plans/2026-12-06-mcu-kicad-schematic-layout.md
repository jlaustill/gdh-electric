# mcu-stm32h725 KiCad Schematic and Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** produce the KiCad schematic, the routed 4-layer board and the module-folder outputs of `mcu-stm32h725` v0.0.1, with
agents doing all the work and the owner reviewing the results at four checkpoints.

**Architecture:** scripts write the design; nobody draws it by hand or through MCP edit tools.
1. `generate_schematic.py` writes one flat `.kicad_sch` from `BOM.csv`, `kicad/parts.csv`, the footprint doc §8 pin-map table
   and an authored, doc-cited `connections.csv`. `check_netlist.py` then compares `kicad-cli sch export netlist` with sources
   the generator does not read: `pin-ties.csv` (written from the datasheets by a different task), the §8 table, `BOM.csv` and
   `parts.csv`.
2. The board is built in stages through the `pcbnew` Python API: board and rules, a placement table, scripted critical routes
   and planes. A pinned Freerouting run then routes only the remaining package-to-hole nets. `check_board.py` and
   `kicad-cli pcb drc --schematic-parity` gate every stage.
3. **Scripts against the KiCad MCP tools (decided here):** the MCP server is used only to look (`get_schematic_view`,
   `get_board_2d_view`). It writes nothing. Reasons: MCP edits cannot be re-run when a doc table changes (Task 7c is changing
   them now), they leave no reviewable diff, they need hundreds of calls for this part count, and the server itself flags its
   zone fill as unstable. The existing library build is script-generated and reproducible; this plan keeps that property for
   the schematic. The board is reproducible up to the Freerouting run; after it, the `.kicad_pcb` is the record.

**Tech Stack:** KiCad 9.0.9 (`kicad-cli`, `pcbnew` Python API under `/usr/bin/python3`), Python standard library only,
Freerouting 2.6.0 on Java 21, `inkscape`, `pdftotext`, the committed scripts in `docs/superpowers/specs/mcu-footprint/` and
`docs/superpowers/specs/mcu-calculations/`.

**Spec:** all under `docs/superpowers/specs/` unless a path is given.
- `2026-12-05-mcu-footprint-design.md` (the "footprint doc"): geometry §2, rules §3, power §6, pin map and placement sketch §8,
  ratings and exceptions §9.
- `2026-12-05-mcu-circuit-blocks.md` (the "blocks doc"): every power and strap pin's circuit, §4 rows B1–B16, §6, §9.
- `2026-12-05-mcu-power-path-parts.md`, `2026-12-05-mcu-usb-c-parts.md`, `2026-12-05-mcu-passives.md`,
  `2026-12-05-mcu-button-parts.md`, `2026-12-05-mcu-crystal-research.md`, `2026-12-03-mcu-selection-design.md`.
- `spec/README.md` (doctrine and module conformance), `CLAUDE.md` (repo conventions).
- `modules/mcu-stm32h725/v0.0.1/BOM.csv` and `modules/mcu-stm32h725/v0.0.1/kicad/` (libraries, `parts.csv`, `NOTICE.md`).
- The brief for this plan and the ledger sit in `.superpowers/sdd/2026-12-05-mcu-component-selection/` (not in git):
  `kicad-plan-brief.md`, `progress.md`, `final-review.md`.

**This plan holds no pin assignment, part value or count.** The docs and files above hold them, and Task 7c is still editing
them. Every step names the doc section or file to read. If a step and a doc disagree, the doc wins and the step is reported.

**Verified on this machine in a scratch probe (2026-12-06, KiCad 9.0.9).** The plan relies on these facts:
- A script-written `.kicad_sch` that embeds symbols copied from the project library in `lib_symbols`, including the multi-unit
  module-holes symbol, passes `kicad-cli sch export netlist` and `kicad-cli sch erc`.
- A global label gives the bare net name. A local label on the root sheet gives the name with a `/` prefix.
- `kicad-cli` does not expand `${KIPRJMOD}` in the netlist or BOM exports. The Datasheet field comes out as written.
- A footprint whose path is `/<UUID of the symbol's first unit>` passes `kicad-cli pcb drc --schematic-parity`.
- "Exclude from BOM" set on a footprint but not on its symbol is a parity warning. "Exclude from BOM" and "exclude from position
  files" set on one footprint instance raise no library-mismatch warning. "Allow missing courtyard" set on one instance does.
- `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` works without a display. `kicad-cli pcb drc` has no refill option.
- `pcbnew.ExportSpecctraDSN` writes `(type power)` for a layer whose type is `pcbnew.LT_POWER`.
- `pcbnew.SaveBoard` also writes the `.kicad_pro` and a `.kicad_prl`. The repository `.gitignore` already ignores `*.kicad_prl`.
- `kicad-cli sch export svg` writes one file per sheet into a directory, so one flat sheet gives one `Schematic.svg`. Its
  `<title>` line carries the export time, so two exports differ in that line only.
- A PDF that `inkscape` makes from that SVG has no searchable text. The SVG itself holds the text.
- `kicad-cli pcb export svg` has the same time stamp in its `<title>` line. Every Gerber (`%TF.CreationDate`), the Gerber job
  file (`CreationDate`) and every drill file (the `; DRILL file … date` line) carries the export time too. Nothing else
  differed between two exports of one board.

## Global Constraints

Quoted from `.superpowers/sdd/2026-12-05-mcu-component-selection/global-constraints.md`:
- **Temperature:** every part is rated for **Ta −40…+125 °C** minimum. Continuous-operation core parts (regulators, MCU support,
  passives) must hold the full range. Only non-critical **mechanical** parts may relax the cold end (USB-C at −25 °C was
  accepted before). The hot end is never relaxed.
- **Qualification:** AEC-Q100 for ICs (Grade 1 or 0), AEC-Q101 for discretes, AEC-Q200 for passives. The qualification must
  apply to the **exact orderable code**, not just the series.
- **Sourcing:** LCSC is preferred. A part not on LCSC is allowed, because the module is assembled at PCBWay, but it must be
  flagged to the owner.
- **Datasheets:** Download every one. Check that it starts with `%PDF` and that `pdftotext -l 2` contains the part number. Save
  as `modules/mcu-stm32h725/v0.0.1/datasheets/<MfgPart>_<SupplierCode>.pdf`, with `/` replaced by `-`. Cite page and table for
  every number used.
- **Flat bottom:** no components on the bottom. Through-hole legs, such as USB-C shell tabs, must be trimmable flush or avoided.
- **Right to repair:** prefer packages a person can hand-rework (leaded or visible-pad). A leadless part needs a stated reason.
- **Doctrine:** anything silently omittable goes on the module; anything the use case forces goes on a carrier
  (`spec/README.md` Part 1 §5).
- **Purpose-built ICs [user]:** where a purpose-made IC exists for a job (USB port protection, power muxing, ideal-diode
  ORing), prefer it over a discrete construction.
- **Pins:** no CubeMX. Assign pins from DS13311 tables only.
- **Decisions:** a pick is **[proposed]** until the owner says yes; commit as soon as the owner agrees, not at session end.

Quoted from the spec docs:
- **Ruling R10** (ledger): "effective capacitance at 125 °C and working DC bias must be ≥ the row's stated minimum; where a row
  gives only a nominal, effective ≥ 80 % of nominal". **Layout effect:** a capacitor the blocks doc places "at the pin" is
  placed at that pin and on that net. No capacitor is added to or removed from the 3V3 net (power-path doc §3.6, output
  capacitor limit).
- **Ruling R12** (passives doc): "a passive in a hot zone (MCU, SMPS, regulator) must be rated to at least 150 °C."
  **Layout effect:** a part stays in the zone its doc row was checked for. Layout never moves a part into a hotter zone.
- **Stack-up** (footprint doc §8): "4 layers, 1 oz copper on all four", "Fab note: 1 oz copper on all four layers, inner layers
  included."
- **Licensing** (`spec/README.md` Part 2 §5): "Design files are dedicated to the public domain under **CC0 1.0 Universal**".
  Every file this plan authors is CC0. KiCad-derived library items stay CC-BY-SA 4.0 under `kicad/NOTICE.md`.

Rules for this plan:
- **Names are spelled out.** No invented abbreviation in a net name, file name, script name, function, variable or CSV column.
  Allowed short forms are the datasheet's own pin names and the footprint doc §8 signal names, plus universal ones (USB, ESD,
  ID). A net is `REGULATOR_ENABLE`, not `REG_EN`.
- **Write "decision D2" for an owner decision and "ruling R12" for a controller ruling.** Bare `D2` and `R12` mean the parts
  (final-review M5).
- **Python:** run every script in `docs/superpowers/specs/mcu-kicad/` with `/usr/bin/python3 -I -B`. `pcbnew` imports only
  there; the `python3` first on PATH is a PlatformIO environment. Run the existing scripts as their docstrings say
  (`python3 -I`). Standard library only. Each new script adds its own directory and `../mcu-footprint` to `sys.path`, as
  `build_kicad_library.py` does. Delete any `__pycache__` a run leaves in the repository.
- **Generated library files are never edited by hand.** `kicad/gdh-mcu-stm32h725.kicad_sym`, `kicad/gdh-mcu-stm32h725.pretty/`,
  `kicad/parts.csv` and the lib tables change only through `build_kicad_library.py --overwrite` and
  `generate_module_footprint.py`, followed by a second run that is byte-identical.
- **The schematic is never edited by hand.** Change `connections.csv` or a doc, then run the generator.
- **Coordinates:** the docs use y up with the origin at the module centre. KiCad uses y down. Only
  `design_sources.kicad_position()` and `design_sources.document_position()` convert between them.
- **Untrusted data:** a download goes into a new directory under the session scratchpad. Scripts that read it run with `-I`.
- **Blocked sites:** if a site refuses automated requests, record "not checked" and ask the owner. Do not work around it.
- **No rule is relaxed to make a check pass.** A violation is fixed, or it gets a row in `kicad/check-waivers.csv` with a
  justification, or the task stops and the owner decides.
- **Git:** work on `main`, commit after each task (owner's solo workflow). Never touch `.claude/`,
  `Hi-AT-Air-Temperature-Sensor.pdf` or the `*.whl` in the repository root.
- Use they/them for unnamed people.

## Review Focus

The five failures most likely to reach a fabricated board, most likely first. Each has its test in the task named.

1. **Rail GND merged into GND.** The rail-GND holes are a separate net from module ground (footprint doc §6, decision D2;
   power-path doc §2.5). One label, one zone or one via that joins them removes the reverse-polarity protection, and the board
   still works on the bench. Tests: Task 3 Step 3 pins every part pin of the ground leg to its net by name; Task 5 Step 2
   proves the netlist check fails when rail ground is named `GND`; Task 9
   Step 7 runs `check_board.py`, which asserts that every copper item on the rail-GND net touches only the parts
   `connections.csv` puts on it.
2. **Mirrored or rotated placement.** The docs are y up and KiCad is y down. A sign error gives a board that passes DRC with
   the USB-C at the wrong end or the MCU turned. Test: Task 7 Step 5 and Task 8 Step 5 assert, through
   `document_position()`, every hole pad against its §8 table row, the MCU pin-1 pad against §8 "MCU orientation", and J1
   against `usb_c_center_x` in `fit-test.scad`.
3. **A consistent but wrong pinout or polarity.** A MOSFET with source and drain swapped, a reversed TVS or diode, or an ideal
   diode facing the wrong way, or the two resistors of a divider in each other's places, passes every check that compares
   the schematic with its own input table. Test: Task 3 writes `pin-ties.csv` from the datasheet pin tables, by an author who
   never sees `connections.csv`; it pins both ends of every two-pin part by part number. Task 5 Step 3 asserts every row,
   and Task 5 Step 2 proves the check fails on each kind of swap.
4. **Something on the bottom.** A flipped footprint, exposed bottom copper or an open via under the module breaks the
   flat-bottom rule and can short on a carrier. Test: Task 10 Step 7 asserts no footprint on the back, no back paste, back
   mask openings only at through-hole pads, and every via covered on the back.
5. **USB-C wired almost right.** One resistor shared by both CC pins, D+ and D− swapped, or only one orientation's contacts
   connected: each works with some cables and not others. Test: Task 3 Step 3 writes the rows (each CC pin on its own net with
   its own resistor to ground, both contacts of each data line on one net and on the MCU pin §8 names for it, every unused
   contact `no_connect`); Task 5 Step 2 proves the check fails on each of the three mistakes.

---

## File structure

New scripts, all in `docs/superpowers/specs/mcu-kicad/`, CC0:

| File | Responsibility |
|---|---|
| `design_sources.py` | Reads `BOM.csv`, `parts.csv`, the §8 pin map, `connections.csv`, `pin-ties.csv`, `check-waivers.csv`, `fabrication-rules.csv`, `placement.csv`. Holds the coordinate conversion. Nothing else parses these files |
| `generate_schematic.py` | Writes `mcu-stm32h725.kicad_sch` |
| `check_netlist.py` | Compares the exported netlist with the sources |
| `check_report.py` | Fails on any ERC or DRC violation that has no waiver row |
| `write_designator_table.py` | Writes the designator → function → net table (final-review M6) |
| `create_board.py` | New board: layers, rules, net classes, outline, every footprint linked to its symbol |
| `place_components.py` | Applies `placement.csv` |
| `route_critical.py` | Planes and the routes that are done deliberately |
| `route_remaining.py` | Freerouting run for the remaining nets |
| `finish_board.py` | Final zone fill, silkscreen, fabrication notes layer |
| `check_board.py` | Board assertions per stage |
| `export_outputs.py` | Writes the module-folder outputs |
| `check_outputs.py` | BOM ↔ schematic ↔ board ↔ outputs ↔ docs |

New calculation, in `docs/superpowers/specs/mcu-calculations/`: `track_temperature_rise.py`.

New files in `modules/mcu-stm32h725/v0.0.1/kicad/`, CC0:

| File | Written by | Content |
|---|---|---|
| `pin-ties.csv` | Task 3, by hand from datasheets | What each pin must or must not share a net with |
| `connections.csv` | Task 4, by hand from the docs | Every component pin's net, with the part's function and a doc citation |
| `check-waivers.csv` | Tasks 5 and 10 | Each accepted ERC or DRC item with its reason |
| `fabrication-rules.csv` | Task 6 | The fab's limits and this board's design values, each with its source |
| `fabrication-notes.md` | Tasks 1, 6, 9, 10 | Owner answers on fabrication, stack-up, notes for the order |
| `placement.csv` | Task 8 | Position, rotation and zone of every part, in document coordinates |
| `mcu-stm32h725.kicad_pro`, `.kicad_sch`, `.kicad_pcb` | scripts | The KiCad project |

Generated doc: `docs/superpowers/specs/2026-12-06-mcu-designator-table.md`.

Outputs in `modules/mcu-stm32h725/v0.0.1/`: `BOM.csv` (exists, stays hand-kept), `PickAndPlace.csv`, `Schematic.svg`,
`Schematic.pdf`, `Gerber.zip`, `PCB-Top.svg`, `Picture.png`.

**Shared conventions for every check script:** one line per check starting `PASS`, `FAIL` or `INFO`, as `check_pinmap.py`
prints them; the last line is `ALL CHECKS PASSED` and the exit status is 0 only when no line is `FAIL`.

---

### Task 1: Baseline gate and owner questions (owner checkpoint 1)

No layout work starts before the owner answers. Questions 1 and 8 can change the BOM or the spec, so they come before the
schematic too.

**Files:**
- Create: `modules/mcu-stm32h725/v0.0.1/kicad/fabrication-notes.md`
- Modify (only to record answers, tagged **[user, date]**): `docs/superpowers/specs/2026-12-05-mcu-usb-c-parts.md`,
  `docs/superpowers/specs/2026-12-05-mcu-footprint-design.md` §9

**Interfaces:**
- Produces: `fabrication-notes.md` with one `## Owner answers` section, one bullet per question below, in the same order, each
  starting with the question's bold title. Tasks 5, 6, 8, 9 and 10 read their answer there.

- [ ] **Step 1: Check that Task 7c has landed.**

Run, from the repository root (every command in this plan runs from there unless it says otherwise):
```bash
git status --short -- docs/superpowers/specs modules
git log --oneline 86e598e..HEAD -- modules/mcu-stm32h725/v0.0.1/BOM.csv
python3 -I docs/superpowers/specs/mcu-footprint/check_pinmap.py
python3 -I docs/superpowers/specs/mcu-footprint/check_kicad_library.py
python3 -I docs/superpowers/specs/mcu-calculations/power_pin_coverage_check.py
```
Expected: the first command prints nothing; the second prints at least one commit; `check_pinmap.py` ends with `ALL CHECKS PASSED`; `check_kicad_library.py` exits 0; the last prints `RESULT: PASS`.
If the second command prints nothing, Task 7c has not been committed: stop and report.

- [ ] **Step 2: Check that every doc section this plan cites still exists.** For each "§" citation in this plan, find the
  heading in the named doc (`grep -n '^#'`). If Task 7c moved one, note the new number in `fabrication-notes.md` under
  `## Section references` and use it. Expected: every citation resolves to one heading.

- [ ] **Step 3: Put the eight questions to the owner, one at a time, in this order.** Give the plain-language line first, then
  the options, then the recommendation.

| # | Question, in plain terms | Options | Recommendation and reason |
|---|---|---|---|
| 1 | **USB-C shell termination.** The metal shell of the USB-C socket has to be wired to something. A static discharge from a finger or a cable usually lands on it, and the mandatory ESD bench test fires into it (USB-C doc §4) | (a) straight to module ground; (b) through a resistor and capacitor in parallel; (c) left unconnected | **(a).** It gives the discharge the shortest path into the ground plane and away from D+, D− and VBUS. (b) suits a product with a separate chassis ground, which a breadboard module does not have, and it adds two parts that need the full selection process. (c) lets the shell charge up and arc to the contacts. (a) adds no part |
| 2 | **Fab house and its rule set.** Which factory's limits the board is designed to, and the board finish | (a) PCBWay, standard 4-layer process, 1.6 mm, 1 oz on all four layers, ENIG; (b) the same with lead-free HASL; (c) another fab | **(a).** PCBWay built `crd-mcp2562`. The Molex drawing asks for 1.60 mm (USB-C doc §0). ENIG is flat, which the MCU's fine-pitch leads and the two leadless ICs need, and it survives repeated soldering of the hole rows |
| 3 | **Thermal vias under the VBUS protection IC.** TI's land pattern puts small vias in the centre pad. They are open on top, where solder paste sits, so a little solder can run down them (ledger, Task 7b minor) | (a) keep TI's pattern, drill as in the footprint, covered by soldermask on the bottom, if the fab's standard process allows that drill; (b) the fab's standard minimum drill, same covering; (c) plugged and capped vias | **(a), falling back to (b)** if the fab charges extra for the small drill. The docs put this IC's own heat at a few tens of milliwatts (passives doc §5, CC resistor row), so (c) buys nothing for its cost. The bottom stays covered either way (flat bottom) |
| 4 | **How the USB-C shell legs are soldered.** The four legs go through slots in the board, then get trimmed flush with the bottom (footprint doc §9, assembly step) | (a) the assembler solders them as ordinary through-hole legs and trims them flush; (b) pin-in-paste in the reflow pass; (c) the owner solders and trims by hand | **(a), with (c) as the fallback** if PCBWay declines to trim. (b) needs paste-volume tuning that nobody here can verify |
| 5 | **The two ground-leg MOSFETs.** They share the current. If their copper is shared they heat each other and the margin shrinks; if one fails open, nothing detects it (ledger, Task 2 minor M-g) | (a) give each its own copper and vias, and accept that a single open MOSFET is not detected; (b) accept shared copper as well | **(a).** Separate copper costs nothing. Detecting an open MOSFET would need a new circuit, which is out of scope |
| 6 | **Silkscreen word beside the rail holes.** The module footprint prints "GND" there, but those holes are the rail ground, not module ground, and the decided note says "USB-only: use the GND holes" | (a) "RAIL GND"; (b) keep "GND"; (c) "−" | **(a).** With (b), the decided note points at the wrong holes. It changes the footprint generator, not a hand edit |
| 7 | **Pin names on the board.** Whether each hole is labelled | (a) every signal name on the bottom silkscreen beside its hole, and position numbers on the top; (b) names on the top; (c) none | **(a).** The top is covered by sockets, pins and parts. The bottom is flat and empty, so the full pin map fits there and can be read by turning the module over |
| 8 | **Datasheet folder convention** (final-review M2 and M3). Some BOM rows point at a family datasheet named for a sibling part, and the folder holds PDFs of rejected candidates | (a) add one sentence to `spec/README.md` Part 2 §4 allowing a family sheet, and add a `datasheets/INDEX.md` with one line per PDF that is not a BOM part's own sheet; (b) one renamed copy per orderable part, and delete the rejected ones | **(a).** (b) stores the same PDF many times. A spec edit needs the owner's yes |

- [ ] **Step 4: Record each answer** in `fabrication-notes.md` (`## Owner answers`), quoting the owner's words, tagged
  **[user, date]**. Also record answer 1 in the USB-C doc §0 and answers 5 and 6 in the footprint doc §9.

- [ ] **Step 5: Branch on answer 1.** If the answer adds parts (option (b) or another circuit): stop this plan. A
  component-selection add-on task picks the parts under the Global Constraints, adds their datasheets, their `BOM.csv` rows
  and their `parts.csv` rows through `build_kicad_library.py`, and gets the owner's yes. This plan resumes at Task 2 after
  that commit. If the answer is (a) or (c): continue.

- [ ] **Step 6: Apply answer 8.** For (a): make the `spec/README.md` edit in the owner's approved wording and write
  `modules/mcu-stm32h725/v0.0.1/datasheets/INDEX.md`. Expected: every PDF in `datasheets/` is either named in the `Datasheet`
  column of `BOM.csv` or has a line in `INDEX.md`.

- [ ] **Step 7: Commit.**
```bash
git add modules/mcu-stm32h725/v0.0.1 docs/superpowers/specs spec/README.md
git commit -m "MCU KiCad: owner answers before schematic and layout [user]"
```

### Task 2: KiCad project, source readers and symbols on the sheet

**Files:**
- Create: `docs/superpowers/specs/mcu-kicad/design_sources.py`, `docs/superpowers/specs/mcu-kicad/generate_schematic.py`,
  `docs/superpowers/specs/mcu-kicad/check_netlist.py`
- Create (generated): `modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pro`, `mcu-stm32h725.kicad_sch`

**Interfaces:**
- Consumes: `check_pinmap.parse_pin_map(document_text)` and `s_expression.parse` / `dump` / `Quoted` from
  `docs/superpowers/specs/mcu-footprint/`.
- Produces, in `design_sources.py`:
  - `MODULE_VERSION_DIRECTORY`, `KICAD_DIRECTORY`, `PROJECT_NAME = "mcu-stm32h725"`.
  - `BOARD_CENTER_MILLIMETERS = (150.0, 100.0)`: where the module centre sits in KiCad board coordinates.
  - `kicad_position(document_x: float, document_y: float) -> tuple[float, float]`, which returns
    `(150.0 + document_x, 100.0 - document_y)`, and its inverse `document_position(kicad_x, kicad_y)`.
  - `read_bill_of_materials() -> list[dict[str, str]]`: `BOM.csv` rows, keyed by the header names.
  - `read_designator_parts() -> dict[str, dict[str, str]]`: one entry per designator: its BOM row plus `Symbol` and
    `Footprint` from the `parts.csv` row with the same `ID`.
  - `read_pin_map() -> list[dict]`: the §8 rows from `check_pinmap.parse_pin_map`.
  - `MODULE_HOLES_REFERENCE = "J2"` and `MODULE_HOLES_SYMBOL`: the `Symbol` of the `parts.csv` row whose `ID` is `module`.
    The self-test fails if `BOM.csv` uses that reference.
- Produces, in `generate_schematic.py`: command line
  `generate_schematic.py [--output-directory DIR] [--designators A,B,...]`. Default output is `KICAD_DIRECTORY`. Without
  `connections.csv` it places symbols and fields only. UUIDs come from `uuid.uuid5` over a fixed namespace and the item's
  name, so two runs are byte-identical.
- Produces, in `check_netlist.py`: command line `check_netlist.py [--components-only] NETLIST_FILE`.

- [ ] **Step 1: Write `design_sources.py` with a self-test** (`design_sources.py --self-test`) that asserts:
  - `document_position(*kicad_position(x, y)) == (x, y)` for the four corner holes of the §8 table;
  - a hole with positive document y gets a KiCad y below `BOARD_CENTER_MILLIMETERS[1]`;
  - the designators of `read_designator_parts()` equal the designators listed in `BOM.csv`, and their count equals the sum of
    the `Quantity` column;
  - every `Symbol` and `Footprint` resolves to a file entry in the project library or in `/usr/share/kicad`.

Run: `/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/design_sources.py --self-test`
Expected: `ALL CHECKS PASSED`.

- [ ] **Step 2: Write the Datasheet-link check first** (the first check of the project, ledger Task 7b minor). In
  `check_netlist.py`, the check `datasheet links` takes each component's Datasheet field from the netlist, replaces
  `${KIPRJMOD}` with the directory of the netlist's schematic, and passes when the path is an existing file that starts with
  `%PDF`. The module-holes symbol's field must be the URL form `check_kicad_library.py` accepts.

Run it on a netlist that does not exist yet:
`/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_netlist.py --components-only /nonexistent.net`
Expected: FAIL, "netlist not found".

- [ ] **Step 3: Write `generate_schematic.py` for symbols and fields.**
  - One flat sheet, so `Schematic.svg` is one file (`spec/README.md` Part 2 §2). Page size large enough for every block; A1
    to start.
  - `lib_symbols` holds a copy of each used symbol, taken from the project library or the bundled library `parts.csv` names.
  - Each instance carries Reference, Value (the BOM `Name`), Footprint (`parts.csv`), Datasheet (as in the library symbol),
    `Manufacturer`, `Manufacturer Part`, `LCSC`. Generic passives get these fields from the BOM row.
  - The module-holes symbol is placed with all its units, reference `MODULE_HOLES_REFERENCE`, `in_bom no`.
  - Every symbol origin is on the 1.27 mm grid.
  - Write a minimal `mcu-stm32h725.kicad_pro` only if none exists; never overwrite one.

- [ ] **Step 4: Place one part and run the first check.** Pick the first designator in `BOM.csv` whose `parts.csv` symbol is in
  the project library.

Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/generate_schematic.py --output-directory "$SCRATCH/one" --designators <that designator>
cp -r modules/mcu-stm32h725/v0.0.1/kicad/{fp-lib-table,sym-lib-table,gdh-mcu-stm32h725.kicad_sym,gdh-mcu-stm32h725.pretty} "$SCRATCH/one/"
kicad-cli sch export netlist -o "$SCRATCH/one/one.net" "$SCRATCH/one/mcu-stm32h725.kicad_sch"
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_netlist.py --components-only "$SCRATCH/one/one.net"
```
(`$SCRATCH` is a new directory under the session scratchpad.)
Expected: `FAIL  datasheet links`, because `$SCRATCH/one/../datasheets/` does not exist. That proves the check resolves the
path from the project folder, as KiCad's project variable does. Then generate the same designator into the default directory,
export its netlist to `$SCRATCH/one-in-place.net` and run the check on it.
Expected: `PASS  datasheet links`.

- [ ] **Step 5: Add the component checks to `check_netlist.py`** and generate all symbols. The checks, each against a source
  the generator's own output cannot satisfy by accident:
  - the netlist's references, without the module-holes reference and without `#`-prefixed ones, equal the `BOM.csv`
    designators;
  - per designator: Value equals the BOM `Name`; `Manufacturer Part` and `LCSC` equal the BOM row; Footprint and the symbol's
    library name equal the `parts.csv` row;
  - `datasheet links` for every component.

Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/generate_schematic.py
kicad-cli sch export netlist -o "$SCRATCH/all.net" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_netlist.py --components-only "$SCRATCH/all.net"
```
Expected: `ALL CHECKS PASSED`.

- [ ] **Step 6: Reproducibility.** Run the generator into `$SCRATCH/again` and compare.
Run: `cmp modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch "$SCRATCH/again/mcu-stm32h725.kicad_sch"`
Expected: no output.

- [ ] **Step 7: Commit.**
```bash
git add docs/superpowers/specs/mcu-kicad modules/mcu-stm32h725/v0.0.1/kicad
git commit -m "MCU KiCad: project, source readers and every BOM symbol on the sheet"
```

### Task 3: Pin-tie table, from the datasheets

This table is the independent reference for Review Focus 1, 3 and 5. **Its author does not read or write `connections.csv`.**
Run this task with a fresh agent, before Task 4.

**Files:**
- Create: `modules/mcu-stm32h725/v0.0.1/kicad/pin-ties.csv`
- Modify: `docs/superpowers/specs/mcu-kicad/design_sources.py` (reader)

**Interfaces:**
- Produces: `pin-ties.csv`, UTF-8, comma-separated, header
  `Identifier,Kind,First,Second,Source,Reason`.
  - A pin reference is `<Designator>.<pin number>`, with the pin number as the library symbol gives it.
  - `Kind` is one of:
    - `same_net`: `First` and `Second` are pin references that must share a net;
    - `different_net`: two pin references that must not share a net;
    - `net_named`: `First` is a pin reference, `Second` the exact net name. Used only for `GND`, `RAIL_GND`, `VIN`, `3V3` and
      the footprint doc §8 signal names;
    - `no_connect`: `First` is a pin reference that connects to nothing; `Second` is empty.
    - `part_between`: for a two-pin part with no polarity (resistor, capacitor, inductor, ferrite bead, bidirectional TVS,
      button). `First` is the part's BOM `Manufacturer Part`, with no designator. `Second` is its two ends, separated by
      `|`. An end is a pin reference of a part with three or more pins, a module-holes pad (`J2.<pad>`), one of the fixed
      net names, or `node:<words>`: a private name for a net that only two-pin parts touch. Rows that use the same node name
      must land on one net.
    - `role`: `First` is a designator, `Second` a sentence saying which position it takes. One row for each designator of
      a part with three or more pins whose BOM row has more than one designator (for example which MOSFET is in which
      stage). Where a doc already assigns the designator, the row follows the doc.
  - `Source` cites a datasheet file with page and table, or a doc with section. `Reason` says in plain words what breaks if
    the row is violated.
- Produces: `design_sources.read_pin_ties() -> list[dict[str, str]]` (every kind except `role`) and
  `design_sources.read_designator_roles() -> dict[str, str]` (the `role` rows only).
- The `part_between` check in Task 5 must find one assignment of designators to rows, and of nets to node names, under which
  every row holds: each designator of that `Manufacturer Part` takes exactly one row, and each row exactly one designator.
  So the number of `part_between` rows for a part equals its BOM `Quantity`.

- [ ] **Step 1: Write the rows for every part on the BOM**, `role` rows first, then one part at a time, with its datasheet open (`pdftotext -layout`, pin table and typical-application figure) beside the doc section that
  fixes its circuit:
  - MCU supply, strap and oscillator pins: blocks doc §4 rows B1–B15 and §9. Every MCU pin that the §8 table does not list
    gets at least one row.
  - Regulator: power-path doc §3.2 and §3.6.
  - Ideal-diode controllers and their MOSFETs, the ground-leg MOSFET pair, the VIN TVS: power-path doc §2.2 "Series stacks",
    §2.4, §2.5, §3.6.
  - VBUS protection IC, its TVS parts, capacitors and resistors, and the signals broken out to holes: USB-C doc §5.3
    (including the "Pins" list) and §5.4 "Stack".
  - USB-C receptacle, CC resistors, ESD array: USB-C doc §1, §3.2, §6.
  - Buttons, their resistors and ESD diodes: blocks doc §4 rows B12 and B13, §6.5, §6.6.
  - VBAT, VREF+ and VDDA networks: blocks doc §4 rows B7–B9, §6.1, §6.2; passives doc §4.
  - Every two-pin part without polarity gets one `part_between` row with **both** ends. This includes each half of every
    resistor divider (feedback, enable, over-voltage), each series and pull resistor, both inductors, the bead, and every
    capacitor, decoupling capacitors included.

- [ ] **Step 2: Write the polarity rows explicitly** (Review Focus 3). For each MOSFET: which pin faces the input and which
  the output, from the doc's description of the body-diode direction. For each diode and unidirectional TVS: which pin is on
  the higher-voltage net. For each ideal-diode controller: ANODE, CATHODE and GATE against the MOSFET's pins.

- [ ] **Step 3: Write the Review Focus 1 and 5 rows.**
  - The ground leg, pinned on the parts and not on the holes (both hole nets come from the symbol, so a hole-to-hole row
    could never fail): `net_named` for the source, drain and gate-network end of each ground-leg MOSFET, and for each pin of
    the VIN TVS, with `RAIL_GND`, `GND` or `VIN` as power-path doc §2.5 and §3.6 give them. Add `different_net` between each
    MOSFET's source and drain.
  - `different_net` between the two CC contacts; `same_net` from each CC contact to its own resistor; `net_named` `GND` for
    each resistor's other pin.
  - `same_net` between the two contacts of D+, and between the two of D−; `same_net` from each to the MCU pin the §8 table
    gives for that line; `different_net` between D+ and D−.
  - `no_connect` for every receptacle contact the docs do not use, and for every other pin the docs leave open (the USB-C doc
    and blocks doc §6.6 name them).

- [ ] **Step 4: Check coverage.** Add `read_pin_ties()` and extend `design_sources.py --self-test`:
  - every pin reference names a designator in `BOM.csv` (or `J2`) and a pin number its symbol has;
  - every pin of every part with a polarity or with three or more pins appears in at least one row, except MCU pins listed
    in the §8 table;
  - for every two-pin part without polarity, the count of its `part_between` rows equals its BOM `Quantity`;
  - every multi-designator part with three or more pins has a `role` row per designator;
  - no `Source` or `Reason` is empty.

Run: `/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/design_sources.py --self-test`
Expected: `ALL CHECKS PASSED`.

- [ ] **Step 5: Commit.**
```bash
git add modules/mcu-stm32h725/v0.0.1/kicad/pin-ties.csv docs/superpowers/specs/mcu-kicad/design_sources.py
git commit -m "MCU KiCad: pin-tie table from the datasheets"
```

### Task 4: Connection table (designator → function → net)

**Files:**
- Create: `modules/mcu-stm32h725/v0.0.1/kicad/connections.csv`
- Modify: `docs/superpowers/specs/mcu-kicad/design_sources.py` (reader)

**Interfaces:**
- Produces: `connections.csv`, UTF-8, comma-separated, header
  `Designator,Block,Function,Pin number,Pin name,Net,Source`.
  - One row per pin of every BOM part, **except** MCU pins that the §8 table lists and all module-holes pins: the generator
    derives those from §8 (hole net = the §8 `Signal`; rail holes = the symbol's pin name).
  - `Net` is a net name, or `no connect`.
  - `Block` is one of: `MCU decoupling`, `MCU core supply`, `Analog supply and reference`, `Backup supply`,
    `USB transceiver supply`, `Reset and boot`, `HSE crystal`, `LSE crystal`, `USB-C port`, `VBUS protection`, `Power path`,
    `Regulator`.
  - `Function` is one plain sentence per designator, the same on each of its rows: what the part does and for which pin or
    net ("Decoupling capacitor at MCU VDD pin <n>"). It is printed beside the symbol and in the designator table.
  - `Source` cites the doc section, and the blocks-doc row where there is one.
  - ERC power flags are rows too: `Designator` `#FLG<n>`, `Block` of the net's block, `Function` saying why the net has no
    power-output pin ("3V3 is driven through the regulator's inductor"), `Pin number` `1`.
- Produces: `design_sources.read_connections() -> list[dict[str, str]]` and
  `design_sources.POWER_GROUP_BLOCKS = ("USB-C port", "VBUS protection", "Power path", "Regulator")`.

- [ ] **Step 1: Write the rows from the docs,** block by block, using the same doc sections as Task 3 Step 1. **The author of
  this table does not open `pin-ties.csv`.** They take only `design_sources.read_designator_roles()` from it, so both tables
  agree on which of several identical ICs or transistors is which. Which two-pin designator sits at which position is
  decided here: assign the designators of each BOM row to that row's positions in ascending order of MCU pin number, then in
  the order the docs list the remaining positions, and state the position in `Function`. Where a doc names a designator for
  a position, follow the doc.

- [ ] **Step 2: Name the nets.** A net that reaches a hole takes the §8 `Signal` name. `GND`, `RAIL_GND`, `VIN` and `3V3` are
  fixed. Every other net gets a spelled-out name that says what it carries (`VBUS_CONNECTOR`, `VBUS_PROTECTED`,
  `ORED_SUPPLY`, `CORE_SUPPLY`, `REGULATOR_SWITCH_NODE`, `REGULATOR_FEEDBACK`, `CC1`, `HSE_CRYSTAL_INPUT`, …).

- [ ] **Step 3: Check the table against itself and the BOM.** Add `read_connections()` and extend the self-test:
  - each designator in `BOM.csv` has exactly one row per pin of its symbol, minus the derived MCU pins; no other designator
    appears except `#FLG` rows;
  - `Function` and `Block` are constant per designator;
  - every net name is made of `_`-separated words from a list in the script, `ALLOWED_NET_WORDS`, plus the §8 signal names
    and the pin names in the library. An unknown word fails, which forces a look at each new abbreviation;
  - every net has at least two pins, counting the derived hole and MCU pins;
  - the per-pin capacitor rows of blocks doc §4 row B1 cover every VDD pin in blocks doc §9, one each.

Run: `/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/design_sources.py --self-test`
Expected: `ALL CHECKS PASSED`.

- [ ] **Step 4: Commit.**
```bash
git add modules/mcu-stm32h725/v0.0.1/kicad/connections.csv docs/superpowers/specs/mcu-kicad/design_sources.py
git commit -m "MCU KiCad: connection table (designator, function, net)"
```

### Task 5: Nets, netlist check, ERC, designator table (owner checkpoint 2)

**Files:**
- Modify: `docs/superpowers/specs/mcu-kicad/generate_schematic.py`, `docs/superpowers/specs/mcu-kicad/check_netlist.py`
- Create: `docs/superpowers/specs/mcu-kicad/check_report.py`, `docs/superpowers/specs/mcu-kicad/write_designator_table.py`,
  `modules/mcu-stm32h725/v0.0.1/kicad/check-waivers.csv`, `docs/superpowers/specs/2026-12-06-mcu-designator-table.md`

**Interfaces:**
- Consumes: `read_connections()`, `read_pin_ties()`, `read_pin_map()`, `read_designator_parts()`.
- Produces: `check-waivers.csv`, header `Check,Rule,Item,Justification,Approved by`. `Check` is `erc` or `drc`; `Rule` is
  KiCad's violation type; `Item` is a substring that must appear in the violation's item descriptions.
- Produces: `check_report.py --kind erc|drc REPORT.json`: passes when every violation in the JSON report matches a waiver
  row, and every waiver row matches at least one violation.
- Produces: `design_sources.read_waivers(check: str) -> list[dict[str, str]]`.
- Produces: a new generator option `--connections FILE`, to read a connection table other than the committed one (used by the
  negative tests).

- [ ] **Step 1: Write the netlist checks in `check_netlist.py` (full mode).**
  - `pin ties`: every `pin-ties.csv` row holds on the netlist, including the `part_between` assignment (Task 3
    Interfaces).
  - `hole nets`: every module-holes pad is on the net named by its §8 `Signal` (rail pads: by the symbol's pin name).
  - `MCU pins to holes`: for every §8 row whose LQFP144 column is a plain number, that MCU pin is on the hole's net. (Rows
    for GND, 3V3 and the protection-chip signals carry no MCU pin number.)
  - `plain signal nets`: a hole net holds exactly its hole and its MCU pin, unless the net is in
    `HOLE_NETS_WITH_MODULE_PARTS`. Fill that constant from footprint doc §3 ("Broken out even though used on the module"),
    the §8 rows with no LQFP144 pin, and the §8 notes; put the citation in a comment beside it.
  - `no unused MCU pin`: no MCU pin is unconnected. The docs break out or wire every pin (footprint doc §3 count table;
    blocks doc §9), so the expected number of unused MCU pins is zero.
  - `no-connects`: the set of unconnected pins in the netlist equals the `no_connect` rows.
  - `connections`: every `connections.csv` row holds, and no net has a pin that neither `connections.csv` nor the §8
    derivation put there.
  - `net names`: no net name starts with `/`, `Net-(` or `unconnected-(` except the `no_connect` pins.

- [ ] **Step 2: Prove the checks fail on the Review Focus mistakes.** For each case, copy `connections.csv` to `$SCRATCH`,
  make the change, generate into `$SCRATCH` with a `--connections` option, export the netlist and run the check.
  Expected for every case: at least one `FAIL  pin ties` line, exit status 1.
  1. Rail GND named `GND`.
  2. One MOSFET's source and drain nets swapped.
  3. One unidirectional TVS reversed.
  4. Both CC contacts on one net.
  5. D+ and D− swapped at the receptacle.
  6. One orientation's D+ contact set to `no connect`.
  7. The two resistors of one divider exchanged (their designators swapped between the two positions).
  8. The two inductors exchanged.

- [ ] **Step 3: Add nets to the generator and run the real check.**
  - Each connected pin gets a short wire stub and a **global label** with the net name (a local label would give `/NAME`).
  - Each `no connect` pin gets a no-connect flag.
  - `#FLG` rows become `power:PWR_FLAG` symbols, `in_bom no`, `on_board no`.
  - Symbols are grouped by `Block` inside a titled rectangle; the title carries the block name and its doc section. The
    module-holes units form a block `Module holes`. The `Function` sentence is printed beside each symbol.
  - No two symbols, labels or texts overlap.

Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/generate_schematic.py
kicad-cli sch export netlist -o "$SCRATCH/all.net" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_netlist.py "$SCRATCH/all.net"
```
Expected: `ALL CHECKS PASSED`. If `pin ties` fails, the datasheet decides which table is wrong; fix that table and record
the correction in the commit message. Do not edit a row only to make the check pass.

- [ ] **Step 4: ERC.**
Run:
```bash
kicad-cli sch erc --severity-all --format json -o "$SCRATCH/erc.json" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_report.py --kind erc "$SCRATCH/erc.json"
```
Expected: `ALL CHECKS PASSED`. Fix every violation at its source. A violation that is correct by design gets a waiver row
with the doc section that justifies it. A "power pin not driven" violation is closed by a `#FLG` row with its reason, never
by a waiver.

- [ ] **Step 5: Look at the sheet.** Export it and read the picture.
Run: `kicad-cli sch export svg -e -o "$SCRATCH/sheet" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch`
Then open the SVG (or the MCP tool `get_schematic_view`) and check: every block title is readable, no text overlaps, every
label is whole. Expected: one SVG file; nothing overlaps. Adjust the generator's block layout until that holds.

- [ ] **Step 6: Write the designator table** (final-review M6). `write_designator_table.py` writes
  `docs/superpowers/specs/2026-12-06-mcu-designator-table.md`: a first line saying it is generated and from which files, then
  one table per `Block` with the columns Designator, Part (BOM `Manufacturer Part`), Value, Function, Nets (pin name → net).
Run it twice into two files and `cmp` them. Expected: no output. Every `BOM.csv` designator appears once.

- [ ] **Step 7: Commit, then owner checkpoint 2.**
```bash
git add docs/superpowers/specs modules/mcu-stm32h725/v0.0.1/kicad
git commit -m "MCU KiCad: schematic nets, netlist check, ERC clean, designator table"
```
Give the owner a PDF of the sheet (`kicad-cli sch export pdf`) and the designator table, with this guide:
- **What you are looking at:** each box is one circuit block from the blocks doc. A label is a named wire: every pin with the
  same label is connected, like a variable used in several places. The sentence beside each part says what it does.
- **What to check:** (1) pick three parts you know from the decisions (for example the reset button, a CC resistor, the
  regulator) and read their labels against what you decided; (2) the block list matches the circuit you approved, with
  nothing extra and nothing missing; (3) in KiCad, right-click any part and choose "Show Datasheet": the PDF must open. This
  is the one check an agent cannot run, because `kicad-cli` does not expand the project variable.
- **What was machine-checked:** every pin against the datasheet pin-tie table, every hole against the §8 pin map, every part
  against the BOM, and the electrical rules check.

If the datasheet does not open, change `PROJECT_DATASHEET_PREFIX` in `build_kicad_library.py` and `check_kicad_library.py`,
rebuild the library with the build script, regenerate the schematic and repeat Step 3. Layout starts only after the owner's
yes.

### Task 6: Fabrication rules, stack-up and library touch-ups

**Files:**
- Create: `modules/mcu-stm32h725/v0.0.1/kicad/fabrication-rules.csv`,
  `docs/superpowers/specs/mcu-calculations/track_temperature_rise.py`
- Modify: `modules/mcu-stm32h725/v0.0.1/kicad/fabrication-notes.md`,
  `docs/superpowers/specs/mcu-footprint/generate_module_footprint.py`,
  `docs/superpowers/specs/mcu-footprint/build_kicad_library.py`,
  `docs/superpowers/specs/mcu-footprint/check_kicad_library.py`,
  `docs/superpowers/specs/mcu-kicad/design_sources.py` (reader)
- Regenerate: `modules/mcu-stm32h725/v0.0.1/kicad/gdh-mcu-stm32h725.pretty/`, `gdh-mcu-stm32h725.kicad_sym`

**Interfaces:**
- Produces: `fabrication-rules.csv`, header `Kind,Rule,Value,Unit,Source`. `Kind` is `fabrication limit` (the fab's published
  minimum or maximum) or `design value` (what this board uses). `Rule` names, each present once per `Kind` where it applies:
  `track width`, `clearance`, `via drill`, `via diameter`, `annular width`, `hole to hole`, `copper to board edge`,
  `soldermask web`, `silkscreen text height`, `silkscreen line width`, `board thickness`, `outer copper weight`,
  `inner copper weight`, `surface finish`.
- Produces: `design_sources.read_fabrication_rules() -> dict[tuple[str, str], str]`, keyed by `(Kind, Rule)`.
- Produces: `track_temperature_rise.temperature_rise_kelvin(current_amperes: float, width_millimeters: float,
  copper_ounces: float, internal_layer: bool) -> float` and
  `width_for_rise_millimeters(current_amperes, rise_kelvin, copper_ounces, internal_layer) -> float`, both from the IPC-2221
  formula the footprint doc §8 cites.

- [ ] **Step 1: Read the fab's published capability and assembly pages** for the house the owner chose (question 2), and write
  each limit into `fabrication-rules.csv` with the page URL and the date in `Source`. If the site refuses automated requests,
  stop and ask the owner to save the pages. Record in `fabrication-notes.md`: the layer build the fab offers for 4 layers at
  the chosen thickness with 1 oz inner copper (dielectric heights), whether fiducials or tooling holes are required for
  assembly, and the drill size answer to question 3.

- [ ] **Step 2: Write `track_temperature_rise.py` with its checks first.** Its `--self-test` asserts the three figures the
  Task 6 re-review computed for 5.5 A on 1 oz internal copper: 5 mm gives about 23 K, 20 K needs about 5.4 mm, 10 K needs
  about 8.2 mm (each within 5 %). These are test vectors for the formula only. The design currents are read from the docs in
  Step 3.
Run: `python3 -I docs/superpowers/specs/mcu-calculations/track_temperature_rise.py --self-test`
Expected: FAIL before the functions exist, `ALL CHECKS PASSED` after.

- [ ] **Step 3: Write the design values.** Each is at or above its fab limit.
  - Net classes, by net name from `connections.csv`: `Signal` (default), `Supply` (VIN, VBUS, the ORed node, 3V3, rail GND
    and the regulator's switch node), `Core supply` (the MCU's own SMPS nets), `USB pair`, `Crystal`.
  - Each `Supply` width comes from `width_for_rise_millimeters` at the current the docs give for that net (power-path doc
    §3.7 table and §3.6; footprint doc §8 "3V3 pour" for the hole bus and the neck) for a rise of 10 K. Write the current,
    the doc citation and the result in `fabrication-notes.md`.
  - The 3V3-hole bus: at least the width footprint doc §8 states, and at least 5.5 mm where the corridor allows (ledger,
    Task 6 minor: the stated width gives about 23 K, not 20 K). Record the rise at the width used.
  - `USB pair`: aim for 90 Ω differential from the fab's dielectric height; if that needs a width under the fab limit, use
    the limit and record the resulting impedance. Full speed tolerates it (footprint doc §8 "USB").
  - Inner-layer hole pads are kept (not removed). The footprint doc's passage calculation assumed the 1.4 mm print holes and
    removed pads; Task 9 recomputes it with the real drill and pad.

- [ ] **Step 4: Library touch-ups, through the scripts only.**
  - `generate_module_footprint.py`: emit `(attr through_hole allow_missing_courtyard)` (ledger, Task 7b minor). Apply the
    owner's answer to question 6 to the rail label text.
  - `build_kicad_library.py`: make the thermal-via text and drill of the VBUS protection IC's footprint say what the owner
    chose in question 3, with the bottom covered by soldermask. Add `encoding="utf-8"` to its `read_text` / `write_text`
    calls. In `check_kicad_library.py`, remove the unused `bill` parameter (ledger, Task 7b minors).
  - Do not set "exclude from BOM" or "exclude from position files" in the library: a carrier places this footprint as a real
    part. Task 7 sets both on this board's instance.

Run:
```bash
python3 -I docs/superpowers/specs/mcu-footprint/build_kicad_library.py --overwrite
python3 -I docs/superpowers/specs/mcu-footprint/build_kicad_library.py --output-directory "$SCRATCH/library"
diff -r "$SCRATCH/library" modules/mcu-stm32h725/v0.0.1/kicad --exclude='mcu-stm32h725.*' --exclude='pin-ties.csv' --exclude='connections.csv' --exclude='check-waivers.csv' --exclude='fabrication-*' --exclude='NOTICE.md'
python3 -I docs/superpowers/specs/mcu-footprint/check_kicad_library.py
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/generate_schematic.py
git status --short modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch
```
Expected: the `diff` prints nothing (the two libraries, `parts.csv` and both lib tables are byte-identical);
`check_kicad_library.py` exits 0; `git status` prints nothing for the schematic, because only footprints changed.

- [ ] **Step 5: Commit.**
```bash
git add docs/superpowers/specs modules/mcu-stm32h725/v0.0.1/kicad
git commit -m "MCU KiCad: fabrication rules, track sizing, library touch-ups"
```

### Task 7: Board creation: outline, holes, stack-up, rules

**Files:**
- Create: `docs/superpowers/specs/mcu-kicad/create_board.py`, `docs/superpowers/specs/mcu-kicad/check_board.py`
- Create (generated): `modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb`; rewritten: `mcu-stm32h725.kicad_pro`

**Interfaces:**
- Consumes: `read_fabrication_rules()`, `kicad_position()`, `document_position()`, the exported netlist, and
  `generate_module_footprint.py`'s `read_scad` for the board size and the hole positions in `fit-test.scad`.
- Produces: `create_board.py [--overwrite]`: writes a new board. It refuses to replace a board that holds tracks unless
  `--overwrite` is given.
- Produces: `check_board.py --stage created|placed|critical|finished [--only NAME]`: each stage runs its own assertions and
  all earlier ones. `--only` limits the `critical` stage to the assertions of one `route_critical.py` function.
- Produces: the KiCad group name `stage:<name>` on every item a stage script adds. A stage script first deletes the items of
  its own group, so any stage can be run again.

- [ ] **Step 1: Write the `created` assertions in `check_board.py`.**
  - Four copper layers. The two inner layers have type power (so the autorouter leaves them alone).
  - The board thickness, the minimum rules and the net classes equal `fabrication-rules.csv`.
  - The `Edge.Cuts` outline is the rectangle `fit-test.scad` gives, centred on `BOARD_CENTER_MILLIMETERS`.
  - The module-holes footprint is at the board centre, unrotated, locked, on the front, excluded from the BOM and from
    position files. Every one of its pads, through `document_position()`, equals its §8 table row; the rail pads equal the
    `fit-test.scad` rail functions.
  - Every netlist component has one footprint with the `parts.csv` footprint name and the symbol's path; every pad's net
    equals the netlist.
  - The grid origin and the drill/place origin are at the board centre.

Run: `/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_board.py --stage created`
Expected: FAIL, "board not found".

- [ ] **Step 2: Write `create_board.py`.** It exports the netlist with `kicad-cli`, creates the board with
  `pcbnew.NewBoard`, sets layers, rules and net classes through the `pcbnew` API, loads each footprint with
  `pcbnew.FootprintLoad`, sets the path to `/<UUID of the symbol's first unit>`, assigns pad nets, parks the parts in rows
  outside the outline, places and locks the module-holes footprint, adds a GND zone covering the whole board on the first
  inner layer, and saves with `pcbnew.SaveBoard`. If the fab's assembly rules need fiducials (Task 6 Step 1), it adds them as
  board-only footprints from KiCad's bundled `Fiducial` library, excluded from the BOM and from position files, and
  `placement.csv` positions them in Task 8. It excludes the module-holes footprint from the BOM and from position files
  on this instance only. Its symbol instance is already `in_bom no` (Task 2), so the parity check sees matching flags.

- [ ] **Step 3: Run and check parity.**
Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/create_board.py
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_board.py --stage created
kicad-cli pcb drc --schematic-parity --severity-all --format json -o "$SCRATCH/drc.json" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb
```
Expected: `ALL CHECKS PASSED`; the JSON's schematic-parity list is empty. Unconnected items and parts outside the outline
are expected at this stage and are not waived.

- [ ] **Step 4: Install Freerouting, pinned, and prove it runs here.** Do this now so a failure surfaces before placement.
Run:
```bash
mkdir -p ~/.local/share/freerouting && cd ~/.local/share/freerouting
curl -L -o freerouting-2.6.0.jar https://github.com/freerouting/freerouting/releases/download/v2.6.0/freerouting-2.6.0.jar
echo "a2929fe37767a71d119f52ac99a1615a9aa2b0538742fa514ddafd72a7785729  freerouting-2.6.0.jar" | sha256sum -c -
java -jar freerouting-2.6.0.jar -help
```
Expected: `freerouting-2.6.0.jar: OK` (the digest GitHub reported for the release asset on 2026-12-06). If the checksum
fails, delete the file and stop.

Then build a scratch board that has what the real run will have: four layers with both inner layers typed power, a GND zone
on the first inner layer, three parts, two unrouted nets, and one more net already routed with a locked track that sits in a
group named `stage:critical:smoke`. Export its DSN, route it without the window (`-de <dsn> -do <ses>`, plus the pass-limit
and no-GUI options that `-help` lists), and import the SES with `pcbnew.ImportSpecctraSES`.
Expected, all four:
- no unconnected item afterwards;
- the locked track is still there, unchanged, locked and in its group;
- no track on either inner layer;
- the zone is still there.

Record the exact working command in `fabrication-notes.md`. **Fallbacks, also recorded there:** if the import drops or
changes the locked track or its group, `route_remaining.py` imports the SES into a scratch copy of the board and copies only
the new tracks and vias into the real board. If this version cannot run without a display, Task 10 Step 3 routes every
remaining net.

- [ ] **Step 5: Mirror test** (Review Focus 2). In a scratch copy of `design_sources.py`, change `kicad_position` to return
  `100.0 + document_y`. Create a board in `$SCRATCH` with it and run the `created` stage.
Expected: `FAIL` on the hole-position check. Discard the copy.

- [ ] **Step 6: Commit.**
```bash
git add docs/superpowers/specs/mcu-kicad modules/mcu-stm32h725/v0.0.1/kicad
git commit -m "MCU KiCad: board with outline, holes, stack-up and fab rules"
```

### Task 8: Placement (owner checkpoint 3)

**Files:**
- Create: `modules/mcu-stm32h725/v0.0.1/kicad/placement.csv`, `docs/superpowers/specs/mcu-kicad/place_components.py`
- Modify: `docs/superpowers/specs/mcu-kicad/check_board.py`, `docs/superpowers/specs/mcu-kicad/design_sources.py` (reader),
  `modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb`

**Interfaces:**
- Produces: `placement.csv`, header `Designator,X,Y,Rotation,Zone,Source`. X and Y are document coordinates in millimetres (y
  up, origin at the module centre). `Rotation` is KiCad's footprint angle. `Zone` is one of `MCU`, `SMPS`, `Crystal`,
  `Analog`, `Buttons`, `USB-C port`, `Power`. `Source` cites the doc line that fixes or constrains the position.
- Produces: `design_sources.read_placement() -> dict[str, dict[str, str]]`.
- Produces: `place_components.py`: moves every footprint to its row; adds the keep-out rule areas of Step 2; changes nothing
  else.

- [ ] **Step 1: Write the `placed` assertions.** Each is a relation to a doc, not a number in this plan.
  - Every BOM designator has a row and is inside the outline, on the front, clear of the board edge by the fab limit.
  - The MCU is centred on the module centre, and its pin-1 pad is in the quadrant footprint doc §8 "MCU orientation" names.
  - J1 is centred at `usb_c_center_x` from `fit-test.scad` on the +y edge, and the board-edge line its footprint draws on
    `F.Fab` lies on the `Edge.Cuts` line (Molex's recommended position; USB-C doc §0 and §2.4).
  - The two buttons are at the `fit-test.scad` positions, and each footprint's pad extent is longer along y than along x
    (button doc §2).
  - Each crystal with its load capacitors, the SMPS parts, the VDDA and VREF+ parts and the VBAT parts sit where footprint
    doc §8 "Where the parts go" puts them, within 2 mm of the table's position or range.
  - Every part whose `Block` is in `POWER_GROUP_BLOCKS` is on the +y side of the MCU's +y pad row, and no other part lies
    inside the bounding box of those parts, except J1's own port parts (power-path doc §3.7, constraints 1 and 3). No
    power-group part lies inside the bounding box of the MCU and its decoupling capacitors.
  - A part has `Zone` `Power` or `USB-C port` exactly when its `Block` is in `POWER_GROUP_BLOCKS`, and each `Zone` value
    equals the zone the part's doc row names (passives doc §2 "Placement" and the §5 `Zone` column; ruling R12: a part stays
    in the zone its doc row was checked for).
  - Each capacitor that blocks doc §4 places "at the pin" has a pad within 4.0 mm, centre to centre, of that pin's pad
    **[plan decision: the docs give no distance]**. The check prints the distance for each.
  - The ESD array is nearer to J1 than to the MCU (USB-C doc §4, criterion (f)); each CC resistor is the nearest part to its CC contact (USB-C doc §6); the connector-side TVS and
    capacitor are the nearest parts to the VBUS contacts (USB-C doc §5.3 item 3).
  - The two ground-leg MOSFETs are apart by at least one footprint body width, if the owner chose separate copper
    (question 5).
  - The corridors footprint doc §8 reserves for the top-edge fan-out are empty of parts.
  - No courtyard overlaps another.

- [ ] **Step 2: Write `place_components.py` and the rule areas.** It adds, in group `stage:placed`:
  - under and around each crystal and its load capacitors, on the front layer: a rule area that forbids tracks and vias of
    every other net (footprint doc §8: guard ring, "no L1 trace between the crystal and its pins");
  - on the first inner layer under each crystal: no cut-outs allowed (no vias there);
  - a rule area on both outer layers, between the power area and the MCU area, that forbids copper fill (power-path doc
    §3.7 constraint 3).

- [ ] **Step 3: Write `placement.csv`.** Start from footprint doc §8 "Where the parts go" and `fit-test.scad`, then the
  constraints in power-path doc §3.7, USB-C doc §4 to §6, passives doc §2 ("Placement") and §5 (the `Zone` column), and
  button doc §2. Follow the layout section of each IC's datasheet for the regulator, the two ideal-diode controllers and the
  VBUS protection IC, and cite the page in `Source`. Keep the switching loops small: the SMPS parts of blocks doc §4 rows
  B3–B6 around their pins, and the regulator with its inductor and its input and output capacitors.

- [ ] **Step 4: Place, look, repeat.**
Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/place_components.py
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_board.py --stage placed
kicad-cli pcb export svg --layers F.Cu,F.Fab,F.Courtyard,Edge.Cuts,User.Drawings --page-size-mode 2 -o "$SCRATCH/placement.svg" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb
```
Expected: `ALL CHECKS PASSED`. Read the picture after each run (or `get_board_2d_view`).
**If the parts do not fit under these assertions, stop.** Do not relax an assertion. Report which constraint is short and
by how much, with the options the docs already name (footprint doc §8: the ORed-node copper figure is the owner's lever;
rotating the MCU was "not evaluated"). The owner decides.

- [ ] **Step 5: Rotation test** (Review Focus 2). In a scratch copy of `placement.csv`, add 90 to the MCU's rotation and
  negate J1's X. Place into a scratch copy of the board and run the `placed` stage.
Expected: `FAIL` on the MCU pin-1 check and on the J1 check.

- [ ] **Step 6: Commit, then owner checkpoint 3.**
```bash
git add docs/superpowers/specs/mcu-kicad modules/mcu-stm32h725/v0.0.1/kicad
git commit -m "MCU KiCad: placement"
```
Give the owner the placement picture and a 3D view (`kicad-cli pcb render --side top`), with this guide:
- **What you are looking at:** the board from above, USB-C end at the top. Nothing is wired yet.
- **What to check:** (1) the USB-C socket, the two buttons and both rail-hole groups are where your printed fit test had
  them; (2) with sockets on the inner rows, a finger still reaches both buttons; (3) the warm parts (regulator, its inductor,
  the power MOSFETs) are grouped at the USB-C end, away from the MCU; (4) nothing sits where a header or socket body goes.
- **What was machine-checked:** every hole against the pin map, the MCU's orientation, the connector's edge position, the
  crystal and power-area rules, and that no parts overlap.
- **Open trade-offs to decide now, if the check reported any:** copper area on the ORed node against footprint doc §8's
  figure; any capacitor farther than 4 mm from its pin.

Routing starts only after the owner's yes.

### Task 9: Critical routing and planes

**Files:**
- Create: `docs/superpowers/specs/mcu-kicad/route_critical.py`
- Modify: `docs/superpowers/specs/mcu-kicad/check_board.py`, `modules/mcu-stm32h725/v0.0.1/kicad/fabrication-notes.md`,
  `modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb`

**Interfaces:**
- Consumes: the placed board, `read_connections()`, the net classes, `track_temperature_rise`.
- Produces: `route_critical.py [--only FUNCTION]`. One function per group, each in its own KiCad group
  `stage:critical:<function>` and each locked after it is added:
  `route_microcontroller_switching_supply`, `route_high_speed_crystal`, `route_low_speed_crystal`,
  `route_analog_supply_and_reference`, `route_decoupling_and_ground_vias`, `route_usb_pair`,
  `route_regulator_loops`, `route_supply_path`, `route_rail_ground_leg`, `route_3v3_pour_neck_and_hole_bus`,
  `route_under_body_signals`, `route_reset_branch`.
- Layer names used below: L1 = `F.Cu`, L2 = `In1.Cu`, L3 = `In2.Cu`, L4 = `B.Cu` (footprint doc §8 "Stack-up").

- [ ] **Step 1: Write the `critical` assertions.** Each cites the doc that sets it.
  - **Ground return:** L2 holds no track. After filling, the L2 GND zone is one connected piece. Each MCU VSS pin has its own
    via to L2, not shared with another pin (blocks doc §4 row B2). No via lies under a crystal.
  - **MCU switching supply** (blocks doc §4 rows B3–B6; footprint doc §8): the switch-node net has no via and stays on L1;
    the check prints its copper length and the bounding box of the loop's parts.
  - **Crystals** (footprint doc §8 "Where the parts go"): each crystal net is on L1 only, has no via, and is enclosed by a
    GND guard track that has at least two vias to L2; nothing else crosses the rule area.
  - **USB pair** (footprint doc §8 "Routes under the package body"): the stubs to the two holes are on L1; the run to J1 is
    on L4 under the body and returns to L1 at the connector; each net has exactly the vias that route needs; the two nets'
    lengths differ by at most 2 mm **[plan decision: full speed tolerates more]**; along each net from J1, the ESD array's
    pad comes before the MCU pin; both orientation contacts are joined at J1.
  - **Regulator** (power-path doc §3.7 constraint 2; the datasheet's layout section): the input capacitor, the IC and the
    inductor join on L1 with no via in the switch node; VIN and GND copper at the IC carry vias into the inner ground; the
    feedback and output-sense traces start at the output capacitor.
  - **Supply path** (power-path doc §2.2 "Series stacks"; USB-C doc §5.4 "Stack"): walking each stack from its source, the
    parts' pads appear in the doc's order, and the connector-side TVS and capacitor come first on VBUS; every segment on a
    `Supply` net is at least its class width; the ORed-node copper area on L1 plus L3, with its vias, is printed beside the
    constraint 6 figure.
  - **Rail ground leg** (Review Focus 1): every copper item on the rail-GND net touches only pads that `connections.csv`
    puts on that net; the VIN TVS sits across the VIN and rail-GND pins, before the ideal diode; if the owner chose separate
    copper (question 5), the two MOSFETs share no pour.
  - **3V3** (footprint doc §8 "3V3 pour"): on L3 the pour covers the MCU area; the regulator reaches it through one neck;
    the 3V3-hole bus leaves from the regulator's output capacitor, is not joined to the pour on L3, is at least its design
    width, and enters the hole through both neighbouring gaps. The check prints the bus rise, from
    `temperature_rise_kelvin` at the current §8 sizes the bus for, and the passage resistance with the real drill and pad
    sizes.
  - **Under-body signals and the reset branch** (footprint doc §8): the two exception nets run on L4 inside the pad ring and
    leave where §8 says; the reset button's branch runs on L3 outside the pour.
  - **Analog** (footprint doc §8 "Where the parts go"; blocks doc §4 row B7): the VREF+ trace has GND on both sides; VSSA
    joins the plane at the VDDA capacitors.
  - **Heat** (power-path doc §3.7 constraint 3): no L1 copper wider than a `Supply` track joins the power area to the MCU
    area.
  - L3 holds only the nets footprint doc §8 puts there.

Run: `/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_board.py --stage critical`
Expected: FAIL on every group, because nothing is routed.

- [ ] **Step 2: Planes first.** Write `route_3v3_pour_neck_and_hole_bus` and `route_decoupling_and_ground_vias`; fill zones
  with `pcbnew.ZONE_FILLER`; save; run the stage with `--only` for these two groups' assertions. Expected: their lines pass.

- [ ] **Step 3: The noise-sensitive groups.** `route_microcontroller_switching_supply`, `route_high_speed_crystal`,
  `route_low_speed_crystal`, `route_analog_supply_and_reference`. After each, export a picture of the area and read it.
  Expected: their lines pass.

- [ ] **Step 4: The supply groups.** `route_regulator_loops`, `route_supply_path`, `route_rail_ground_leg`. Expected: their
  lines pass. Write the printed ORed-node area and the bus rise into `fabrication-notes.md` under `## As-built figures`.

- [ ] **Step 5: USB and the under-body routes.** `route_usb_pair`, `route_under_body_signals`, `route_reset_branch`.
  Expected: their lines pass.

- [ ] **Step 6: Rail-ground negative test** (Review Focus 1). In a scratch copy of the board, add one via from a rail-GND
  pad to L2 and run the stage.
Expected: `FAIL` on the rail ground leg line (and a DRC short).

- [ ] **Step 7: Whole stage and DRC on the routed nets.**
Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/route_critical.py
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_board.py --stage critical
kicad-cli pcb drc --schematic-parity --severity-all --format json -o "$SCRATCH/drc.json" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb
```
Expected: `ALL CHECKS PASSED`. The DRC report holds no clearance, short, hole or courtyard violation; unconnected items
remain only on nets Task 10 routes.

- [ ] **Step 8: Commit.**
```bash
git add docs/superpowers/specs/mcu-kicad modules/mcu-stm32h725/v0.0.1/kicad
git commit -m "MCU KiCad: planes and critical routes"
```

### Task 10: Remaining routing, fills, silkscreen, DRC clean

**Files:**
- Create: `docs/superpowers/specs/mcu-kicad/route_remaining.py`, `docs/superpowers/specs/mcu-kicad/finish_board.py`
- Modify: `docs/superpowers/specs/mcu-kicad/check_board.py`, `modules/mcu-stm32h725/v0.0.1/kicad/check-waivers.csv`,
  `modules/mcu-stm32h725/v0.0.1/kicad/fabrication-notes.md`, `modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb`

**Interfaces:**
- Consumes: the Freerouting command recorded in Task 7 Step 4; `stage:critical:*` groups (locked).
- Produces: `route_remaining.py [--passes N]`: deletes group `stage:remaining`, exports a DSN, runs Freerouting, imports the
  SES, puts the new tracks and vias in `stage:remaining`.
- Produces: `finish_board.py`: deletes group `stage:finished`, then adds the outer-layer ground fills, the silkscreen and the
  fabrication-notes text; fills every zone; saves.

**Decision: Freerouting, not a scripted fan-out.** The §8 sketch shows the hole nets route without crossings, so a scripted
fan-out is possible, but it would be a custom router that must dodge every decoupling capacitor and every critical route.
Freerouting does that already. The sketch's split (outer rows on L1, inner rows on L4) is a routability proof, not a
requirement, so the autorouter may deviate from it. What is required is asserted in Step 1.

- [ ] **Step 1: Write the `finished` assertions.**
  - No unconnected item. No track on L2. On L3, only the Task 9 nets.
  - Every net routed in group `stage:remaining` has at most two vias, and no via inside a crystal rule area.
  - No item of a `stage:critical:*` group moved or changed: `route_remaining.py` records a digest of those items before the
    run and fails if it differs after the import.
  - The 3V3 pour on L3 has no slot: after filling it is one piece (footprint doc §8 "no trace slots it").
  - **Flat bottom** (Review Focus 4): no footprint on the back; nothing on `B.Paste`; every `B.Mask` opening is a
    through-hole pad of the module holes or of J1's shell legs; every via is covered on the back.
  - **Outer ground fills:** L1 has local GND fills only (crystal guards, the power area). L4 has a GND fill under soldermask,
    split by the copper-free strip of Task 8 Step 2 **[plan decision, from power-path doc §3.7 constraint 3]**.
  - **Silkscreen** holds: the module name and version (`spec/README.md` Part 2 §1); the two rail-end names (footprint
    doc §2); the rail label the owner chose (question 6); the text "USB-only: use the GND holes" (footprint doc §9,
    decision D2); a note at the VREF+ resistor naming it and saying to remove it before driving an external reference (blocks
    doc §6.2); the names RESET and BOOT0 at the buttons; the pin names as the owner chose (question 7); a pin-1 mark at the
    MCU. No silkscreen is on a pad or a hole, and all text meets the fab's height and line limits.
  - Every reference designator is on `F.Fab`; it is on the silkscreen only where it fits without touching a pad.

- [ ] **Step 2: Autoroute.**
Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/route_remaining.py
kicad-cli pcb drc --schematic-parity --severity-all --format json -o "$SCRATCH/drc.json" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb
```
Expected: the script prints the count of nets it routed and `0 unrouted`. Read a picture of each outer layer.

- [ ] **Step 3: If nets stay unrouted** after three runs with rising pass limits: route the remaining nets in
  `route_remaining.py` with explicit functions, in group `stage:remaining`, following the §8 sketch (outer rows on L1 through
  the inner-row gaps, inner rows on L4 with one via each). Do not lower a rule and do not move a critical route. If a net
  still cannot be routed, stop and report it with a picture; the owner decides between a placement change and a rule change.

- [ ] **Step 4: Finish the board.**
Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/finish_board.py
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_board.py --stage finished
```
Expected: `ALL CHECKS PASSED`.

- [ ] **Step 5: DRC clean.** `kicad-cli pcb drc` does not refill zones, so it must run on the board `finish_board.py` saved.
Run:
```bash
kicad-cli pcb drc --schematic-parity --severity-all --format json -o "$SCRATCH/drc.json" modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_pcb
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_report.py --kind drc "$SCRATCH/drc.json"
```
Expected: `ALL CHECKS PASSED`, with an empty parity list and an empty unconnected list. Expected waiver candidates, each
needing its row and reason: J1's body past the board edge (the mating face is proud by design, USB-C doc §0). Anything else
is fixed, not waived, unless the owner approves the row.

- [ ] **Step 6: Fabrication notes.** Complete `fabrication-notes.md` with a `## Notes for the order` section: layer count,
  thickness, copper weights (inner included), finish, via covering, the answer on the IC's thermal vias, "do not fit or
  solder the hole rows", the J1 shell-leg method and the trim-flush step, "J1 overhangs the +y edge: keep that edge free of
  rails and break-off tabs", and whether inner pads on unconnected holes are kept. Put the same notes as text on
  `User.Comments`.

- [ ] **Step 7: Flat-bottom negative test** (Review Focus 4). In a scratch copy of the board, flip one capacitor to the back
  and remove the back covering of one via; run the `finished` stage.
Expected: two `FAIL` lines in the flat-bottom check.

- [ ] **Step 8: Commit.**
```bash
git add docs/superpowers/specs/mcu-kicad modules/mcu-stm32h725/v0.0.1/kicad
git commit -m "MCU KiCad: board routed, filled, silkscreened, DRC clean"
```

### Task 11: Module-folder outputs

**Decisions on formats:**
- **`BOM.csv` stays the hand-kept, owner-approved file.** It is an input of the schematic (Task 2) and a deliverable. It is
  not overwritten from KiCad. KiCad's BOM export is a cross-check: it must list the same designators, quantities and part
  numbers.
- **Footprint names (final-review M4):** `kicad/parts.csv` is the authority for KiCad footprint names. The `Footprint` column
  of `BOM.csv` keeps its short package names for people and assemblers, as `crd-mcp2562` has them.
- **`PickAndPlace.csv` uses the repository's existing columns** (`modules/crd-mcp2562/v0.0.1/PickAndPlace.csv`): tab-delimited,
  UTF-8, unquoted header, quoted fields, millimetres with the `mm` suffix. One format across modules matters more than
  KiCad's native columns. The origin is the module centre, y up, so the numbers equal `placement.csv`.

**Files:**
- Create: `docs/superpowers/specs/mcu-kicad/export_outputs.py`
- Create (generated), in `modules/mcu-stm32h725/v0.0.1/`: `PickAndPlace.csv`, `Schematic.svg`, `Schematic.pdf`, `Gerber.zip`,
  `PCB-Top.svg`, `Picture.png`

**Interfaces:**
- Produces: `export_outputs.py [--output-directory DIR] [--compare-with DIR]`: writes the six files. Default is the module
  version folder.
  - The two SVG files are written with the export time removed from their `<title>` line, and `PickAndPlace.csv` has no
    time in it, so two runs give identical bytes for those three.
  - `Gerber.zip` has sorted entry names and a fixed archive time. **The Gerber, job and drill files inside are shipped
    exactly as KiCad wrote them**, creation-date lines included; a script does not rewrite files that go to the fab.
  - `--compare-with DIR` compares the six files with those in `DIR` and prints each difference. For `Gerber.zip` it unpacks
    both and ignores the creation-date lines listed under "Verified on this machine". For `Schematic.pdf` and `Picture.png`
    it only checks that both exist and are not empty.

- [ ] **Step 1: Write `export_outputs.py`.** It runs, in a new scratch directory:
  - `kicad-cli sch export svg -e` → the single sheet file, written to `Schematic.svg` with the export time removed from its
    `<title>` line, so two runs are identical;
  - `inkscape Schematic.svg --export-type=pdf --export-filename=Schematic.pdf` (`CLAUDE.md`);
  - `kicad-cli pcb export gerbers` for the four copper layers, both masks, both silkscreens, front paste and `Edge.Cuts`,
    and `kicad-cli pcb export drill --format excellon --excellon-separate-th`, all with the drill/place origin; zipped to
    `Gerber.zip`;
  - `kicad-cli pcb export pos --format csv --units mm --use-drill-file-origin --side front`, converted to the repository
    columns: `Mid X`/`Mid Y` and `Ref X`/`Ref Y` are the footprint position, `Pad X`/`Pad Y` the first pad's centre (from
    `pcbnew`), `Layer` is `T`, `Rotation` is KiCad's angle, `Comment` is the BOM `Name`, `Footprint` is the BOM `Footprint`;
  - `kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet` of the front copper, mask,
    silkscreen and `Edge.Cuts`, with an oversized dark `<rect>` inserted as the first drawn element → `PCB-Top.svg`
    (`CLAUDE.md`, "Board images");
  - `kicad-cli pcb render --side top` → `Picture.png` (a placeholder until a photo of a built board exists).

- [ ] **Step 2: Run it and check each file.**
Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/export_outputs.py
cd modules/mcu-stm32h725/v0.0.1 && file BOM.csv PickAndPlace.csv Schematic.svg Schematic.pdf Gerber.zip PCB-Top.svg Picture.png
unzip -l Gerber.zip
grep -c "$(sed -n 2p BOM.csv | cut -f6 | tr -d '"')" Schematic.svg
pdfinfo Schematic.pdf | grep Pages
```
Expected: both CSV files are UTF-8 text; the zip lists one Gerber per exported layer and the plated and non-plated drill
files; the `grep` prints at least 1 (the first BOM part number is in the SVG's text); the PDF has one page. Open
`Schematic.pdf`, `PCB-Top.svg` and `Picture.png` and read them: the schematic labels are whole, and the silkscreen text is
legible on a white page.

- [ ] **Step 3: Second run is identical.**
Run:
```bash
/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/export_outputs.py --output-directory "$SCRATCH/outputs" --compare-with modules/mcu-stm32h725/v0.0.1
```
Expected: `ALL CHECKS PASSED`, with no difference printed. Then change one track width in a scratch copy of the board,
export from it, and compare again. Expected: a difference in one copper Gerber.

- [ ] **Step 4: Commit.**
```bash
git add docs/superpowers/specs/mcu-kicad modules/mcu-stm32h725/v0.0.1
git commit -m "MCU module outputs: schematic, Gerbers, pick-and-place, board images"
```

### Task 12: Final consistency check (owner checkpoint 4, before ordering)

**Files:**
- Create: `docs/superpowers/specs/mcu-kicad/check_outputs.py`
- Modify: `docs/superpowers/specs/2026-12-05-mcu-footprint-design.md` (§7 and §9 status lines only)

**Interfaces:**
- Produces: `check_outputs.py`: one command that re-runs every check of this plan and the cross-file comparisons below.

- [ ] **Step 1: Write `check_outputs.py`.** It fails on the first of these that does not hold:
  - **Docs ↔ sources:** `check_pinmap.py`, `check_kicad_library.py` and `design_sources.py --self-test` pass.
  - **Docs ↔ schematic:** a fresh `generate_schematic.py` run is byte-identical to the committed `.kicad_sch`, and
    `check_netlist.py` passes on its netlist. A doc or table edited after Task 5 without regeneration fails here.
  - **Schematic ↔ board:** `kicad-cli pcb drc --schematic-parity` gives an empty parity list, and `check_report.py` passes
    for ERC and DRC.
  - **Board:** `check_board.py --stage finished` passes.
  - **BOM ↔ schematic:** `kicad-cli sch export bom` lists, per `Manufacturer Part`, the same designators as `BOM.csv`; the
    count of designators equals the sum of `Quantity`.
  - **BOM ↔ board ↔ pick-and-place:** the designators in `PickAndPlace.csv` equal the `BOM.csv` designators; each position
    equals `placement.csv`; the module-holes footprint is in neither file.
  - **Outputs ↔ schematic and board:** a fresh `export_outputs.py` run with `--compare-with` the committed files reports no
    difference; the `Edge.Cuts` Gerber's extent equals the `fit-test.scad` board size.
  - **Docs ↔ BOM:** the row and placement counts that footprint doc §9 states ("BOM status") equal `BOM.csv`.
  - **Datasheets:** every `Datasheet` path in `BOM.csv` exists; every other PDF is in `datasheets/INDEX.md` (if the owner
    chose that in question 8).
  - **Hygiene:** no `/tmp`, `/home` or `.superpowers/` path in any committed file this plan wrote; no `__pycache__` in the
    repository.

Run: `/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_outputs.py`
Expected: `ALL CHECKS PASSED`.

- [ ] **Step 2: Staleness test.** In a scratch copy of the repository, change one value in `BOM.csv` and run the check.
Expected: `FAIL` on "Docs ↔ schematic" or "BOM ↔ schematic".

- [ ] **Step 3: Close the deferred items this plan owned.** In footprint doc §7 and §9, mark as closed, with the task that
  closed each: the Datasheet-field check, the module-holes courtyard flag and BOM/position exclusion, the thermal-via
  decision, the J1 shell-leg method, the rail silkscreen word, the J1 shell termination, the designator table, the bus rise
  figure and the inner-pad note, the ground-leg MOSFET copper. Leave the bench tests and the owner's to-dos open.

- [ ] **Step 4: Commit.**
```bash
git add docs/superpowers/specs modules/mcu-stm32h725/v0.0.1
git commit -m "MCU KiCad: final consistency check; deferred layout items closed"
```

- [ ] **Step 5: Owner checkpoint 4, the review before ordering.** Give the owner `Schematic.pdf`, `PCB-Top.svg`,
  `Picture.png`, the designator table, `fabrication-notes.md` and the `check_outputs.py` output, with this guide:
  - **What to check on the board picture:** (1) the text on the board reads correctly: module name and version, both rail-end
    names, the rail label, "USB-only: use the GND holes", the VREF+ note, RESET and BOOT0; (2) the USB-C socket overhangs the
    edge slightly, by design; (3) the bottom is bare except for the labels you chose.
  - **What to decide:** each row of `check-waivers.csv` (every rule the board breaks on purpose, with the reason); the
    as-built figures in `fabrication-notes.md` against the docs' targets (ORed-node copper area, 3V3-hole bus rise, capacitor
    distances); the notes for the order.
  - **What is still open and is not settled by this plan:** the mandatory bench tests and the owner to-dos in footprint doc
    §9; the BOM rows with no LCSC stock in the §9 sourcing table; the module README that §9 says its list feeds.
  - **What "yes" means:** the files in `modules/mcu-stm32h725/v0.0.1/` go to the fab as they are.
