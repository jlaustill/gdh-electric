# mcu-stm32h725: validation plan (software)

Checks of the module's design claims with tools outside the in-repo suite. Revised 2026-12-19: the sub-plan
`2026-12-18-mcu-netlist-diode-sim.md` is merged into section 1, and tools that could not be found or verified are
removed (section 0).

Tick `[ ]` → `[x]` as each step is done.

- **In scope:** the power-path claims in `modules/mcu-stm32h725/v0.0.1/README.md`, the USB pair impedance, the
  board render.
- **Out of scope:** the bench tests in the README's "Test status" section. They need boards.
- **Already covered by `check_outputs.py`** (green on 2026-12-18), so not repeated here: ERC, DRC with schematic
  parity, the netlist checks, the BOM export against `BOM.csv`, the in-line rail link resistance (`check_board.py`).
  `mcu-footprint/check_kicad_library.py` checks the KiCad libraries.

Machine: x86_64, `kicad-cli` 9.0.9 at `/usr/bin/kicad-cli`, repo at `~/code/gdh-electric`. Tool installs,
authored models and scratch output stay out of the repo (for example under `~/tools/` and `/tmp`).

Run the suite as `/usr/bin/python3 -I -B docs/superpowers/specs/mcu-kicad/check_outputs.py`. The first `python3`
on PATH is PlatformIO's virtualenv, which cannot import `pcbnew`. Without `-B`, Python writes a `__pycache__` that
fails the suite's hygiene check.

## 0. Tools

Verified on 2026-12-19:

| Tool | What was checked | Use |
|---|---|---|
| BetterSPICE v1.2.0, <https://github.com/arwidcool/BetterSPICE> | Release `betterspice-v1.2.0` (published 2026-12-13) has `BetterSPICE-1.2.0-Linux-amd64.deb`, `-Linux-Full-amd64.deb`, `-Linux-x86_64.AppImage`, `-Linux-Full-x86_64.AppImage` and `SHA256SUMS-full.txt`. The repo's `LICENSE` is GNU AGPL v3 with the Commons Clause (GitHub shows NOASSERTION). Its README lists: KiCad 6–10 import with an import report; operating point, DC sweep, transient; temperature step; "Bypass a part" as open or short; Part Wizard with curve entry; `bspice app simulate`; `bspice verify`; `bspice mcp`. Repo created 2026-11-07 | Section 1, track A |
| atlc 4.6.1 | Ubuntu archive candidate (`apt-cache policy atlc`), not installed. Package description: transmission lines and directional couplers of arbitrary cross section | Section 2 |
| ngspice 42 | Ubuntu archive candidate, not installed. BetterSPICE's README says its Full install runs vendor models in ngspice | Only through BetterSPICE |
| `kicad-cli` 9.0.9 | `pcb render` and `sch export netlist` are present | Sections 1 and 3 |

Not verified: BetterSPICE's README figures (160,784 vendor models, the ngspice agreement tables). They stay vendor
claims until the smoke test (A2) passes.

License consequence: BetterSPICE and any model file we author for it stay out of the CC0 tree. The design documents
record only outcomes, with our own datasheet citations.

Removed on 2026-12-19, because they could not be found or verified:

- diodenetlist, kcontrol and resnet: never located.
- "ST Micro Configuration Builder", and "svdconv / SVDDatabase" with a `--cnx` flag: not located. The register-layer
  section went with them. The firmware requirements stay in the README until firmware exists.
- `kicad-cli pcb pintest` (KiCad 10), the KiCad 10 upgrade decision, a "Placement Test" in the 9.0.9 GUI, and a
  `KICAD_QA_TOOLING` QA harness: not verified.
- `kicad-cli fp` / `sym` integrity checks: in KiCad 9 these commands have only `export svg` and `upgrade`.
- `bspice derate` and a "Fail this part" tab: not in BetterSPICE's README. "Bypass a part" covers failed-open and
  failed-short parts.
- Every arm64 note: this machine is x86_64.

## 1. Power-path scenarios

Each scenario checks sentences of the module README against the circuit. A pass condition cites the README and the
design record. A figure tagged [to compute] or [proposed] is not on record yet.

The netlist, where a step needs it:
`kicad-cli sch export netlist modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch -o "$SCRATCH/mcu.netlist"`,
with `SCRATCH` a directory outside the repo (KiCad s-expression; `docs/superpowers/specs/mcu-footprint/s_expression.py` parses it).

### Track A: BetterSPICE (primary)

- [x] A1. Owner step: download `BetterSPICE-1.2.0-Linux-Full-amd64.deb`, check it against `SHA256SUMS-full.txt`,
  and install it with `sudo apt install ./BetterSPICE-1.2.0-Linux-Full-amd64.deb` [user, 2026-12-19: the `.deb`, no
  AppImage or snap]. That "Full" adds the vendor models and ngspice is inferred from the file sizes; confirm it from
  the release notes.
  - Done 2026-12-19: `bspice 1.2.0 (engine: linked)`, models in `/usr/lib/BetterSPICE/models` (3.5 GB, the vendor
    files unchanged), `bspice ngspice` runs vendor decks.
- [x] A2. Import check, go or no-go. Import `modules/mcu-stm32h725/v0.0.1/kicad/mcu-stm32h725.kicad_sch` and read
  the import report.
  - Go: the report lists all 94 netlist components (the 93 BOM placements and J2, the module-holes symbol, which is
    copper and should import inert) and names no error other than missing models.
  - No-go: write the reason here and run every scenario in track B.
  - Go, 2026-12-19: `bspice import ... --report` read 94 components, 0 errors, 140 nets. U1 to U5 came in as boxes
    with no model, the only warnings besides a wiring-label note. `bspice export-spice` of the import matches the
    KiCad netlist: all 71 two-pin parts and Q1 to Q4 on the same nets (VREF+ renamed VREF_), all 71 R, C and L values
    equal. The import gives every other part a generic model (Q1 to Q4 a level-1 NMOS, D1 to D3 a generic TVS), so
    nothing runs on the imported circuit as it stands.
- [x] A3. Models. Search the catalog for each power-path part. For a part with no catalog model, build one in the
  Part Wizard from `modules/mcu-stm32h725/v0.0.1/datasheets/`. Never assign a look-alike. A part with no model is
  "none", and a scenario that needs it goes to track B.

  | Part | Designators | Model source | Status |
  |---|---|---|---|
  | TPS62903-Q1 (TPS62903QRYTRQ1) | U2 | TI `TPS62903_TRANS` (SLVMDN8) | None: Cadence-encrypted, needs PSpice |
  | LM74700-Q1 (LM74700QDBVRQ1) | U3, U4 | Not in the catalog (`d_lm74700` is one diode inside TI's LM74680 model) | None |
  | TPS25940A-Q1 (TPS25940AQRVCTQ1) | U5 | TI `TPS25940A_TRANS` (SLVMAB0), Final 1.3, 2017; no temperature dependence | Runs |
  | DMN3404LQ-7 | Q1–Q4 | Diodes Inc `DMN3404L`, from the Micro-Cap 12 library | Runs. A typical part: see the power-path doc §9 |
  | ST SM6T6V8CAY, SM6T7V5AY, SM6T22AY | D1, D2, D3 | ST `SM6TY.LIB` rev 1.0, exact part numbers | Runs. SM6T6V8CAY does not converge below about −30 °C |
  | BAS116,215 | D4 | Only Siemens and Panjit BAS116 variants | None (in no scenario) |
  | ESDA6V1LY | D5, D6 | Not in the catalog | None (in no scenario) |
  | TDK CGA capacitors on the power path | | Not searched | Ideal capacitors at nominal value; no scenario depends on their ESR |
  | STM32H725 (no SPICE model) | U1 | Left out | Where a scenario needs its load, a resistor stands for it |

- [x] A3b. Operating point. Amended 2026-12-19: a whole-board operating point means nothing with U2, U3 and U4
  unmodeled. Each scenario instead runs a reduced deck of the parts it needs, on the nets of the KiCad netlist, in
  `docs/superpowers/specs/mcu-simulation/` [user, 2026-12-19: commit the decks]. The decks name the vendor model files
  in `/usr/lib/BetterSPICE/models` and copy none; `run_deck.py` there runs a deck at given temperatures.
  Track A runs scenarios 1, 3, 5 and the simulation half of 4; track B runs 2 and the netlist half of 4.

- [x] A4. Run scenarios 1 to 5 below. For each, record the analysis (operating point, DC sweep, transient,
  temperature step, bypass) and the result. Results: power-path doc §9.

### Track B: stdlib scripts (fallback, and the home of any check that should run in CI)

- [x] B1. For each scenario that track A cannot run, compute the pass quantity from datasheet figures in
  `docs/superpowers/specs/mcu-calculations/power_path_scenarios.py`, with `test_power_path_scenarios.py` beside it.
  No general circuit simulator. Follow `ovp_hot_plug_filter_simulation.py` and `power_path_thermal_budget.py`:
  `python3 -I`, stdlib only, a datasheet page for each constant in the header. Done 2026-12-19: scenarios 1, 2, 4
  and 5 (10 tests). Run with `/usr/bin/python3 -I -B`; it reuses `mcu-kicad/check_netlist.py` for the netlist.

### Scenarios

Circuit facts from the netlist (2026-12-19): D1 sits across VIN and RAIL_GND. Q3 and Q4 have their drains on
RAIL_GND and their sources on GND. Their gates share RAIL_GROUND_SWITCH_GATE, fed from VIN through R14 (1 kΩ) with
R15 (100 kΩ) to GND. D3 sits on VBUS_CONNECTOR, ahead of U5. D2 sits on VBUS_PROTECTED, after U5.

**1. Rail at 9 to 12 V.** README: "A 9 to 12 V mistake makes that TVS fail short." Basis: power-path doc §4, "A
5.8 V stand-off turns a survivable 9–12 V mistake into a TVS that fails short."

- [x] With a stiff source at 9 V and at 12 V, and with a current-limited bench supply at 1 A and at 3 A: D1's
  current and power.
- [x] Pass: with a stiff source, D1's steady power is above what its Rth(j-a) (DS6905 Figure 12) allows for a
  junction at 150 °C [to compute]. Then the README sentence stands.
- [x] Record whether D1 survives behind each current-limited supply. If it does, report to the owner that the
  README sentence holds only for a supply without a current limit. Do not edit the README. Result: D1 dies behind
  1 A and 3 A, and survives a supply limited below about 0.13 to 0.39 A. Reported to the owner 2026-12-19.
- [x] While D1 conducts and is intact: VIN stays below the absolute maximum of LM74700-Q1 (65 V), DMN3404LQ-7
  (30 V) and TPS62903-Q1 (19.5 V) (power-path doc §4).
- [ ] With D1 bypassed as a short: no other part exceeds a rating, and the module runs from USB when USB is
  present. Not run: it needs U3, which has no model.

**2. Rail at 3.3 V.** README: "3.3 V on the rail does no damage: the module browns out."

- [x] Record VIN, ORED_SUPPLY, 3V3 and 3V3_POWER_GOOD with 3.3 V on VIN and no USB. Track B (U2 and U3 have no
  model), by arithmetic: ORED_SUPPLY stays at or below 3.3 V, and the EN divider starts the regulator only at 3.88
  to 4.12 V, so it stays off.
- [x] Pass: no part exceeds a rating, and 3V3 stays below the regulator's 3.322 V set point (power-path doc §3.2:
  113 kΩ / 24.9 kΩ, TPS62903-Q1 p. 24). Record whether the U3 FET turns on: LM74700-Q1 needs 3.9 V to start (power-path doc §2.1, p. 1), so
  the FET's body diode probably feeds ORED_SUPPLY [to confirm in the run].

**3. VBUS above the trip.** README: "The over-voltage switch opens between 6.03 and 6.36 V. The port survives up to
18 V on VBUS and CC. The protection does not cover a 20 V (USB PD) source."

- [x] Slow transient ramp of VBUS (a `_TRANS` model; 50 mV/ms through the trip). Pass: VBUS_PROTECTED falls to 0 V at a VBUS between 6.03 and 6.36 V
  (`mcu-calculations/ovp_divider_window.py`).
- [x] At 18 V on VBUS and on CC1 and CC2. Pass: D3 (SM6T22AY) stays below its VRM of 18.8 V, with at most 1 µA of
  leakage at 85 °C (0.2 µA at 25 °C; DS6905 Table 2, p. 3). U5's IN stays below its 20 V absolute maximum.
  VBUS_PROTECTED stays below D2's VRM of 6.40 V. The Rd resistors on CC1 and CC2 stay within the 18 V and 64 mW
  that the USB-C doc rates them for (§0, §6).
- [x] At 20 V, record without a pass or fail: D3 is still below its VBR minimum of 20.9 V, so nothing clamps, and
  U5's IN sits at its absolute maximum. That is what the README sentence means.

**4. One rail-ground MOSFET fails open.** README: "A rail-ground MOSFET that fails open goes unnoticed. Two MOSFETs
in parallel carry the rail ground, and the module has no circuit that detects the loss of one."

- [x] From the netlist, with every component listed (U1 included): RAIL_GND reaches only D1, Q3, Q4 and the
  RAIL GND holes of J2. RAIL_GROUND_SWITCH_GATE reaches only R14, R15, Q3 and Q4. No microcontroller pin is on
  either net.
- [x] The survivor's heat is on record: power-path doc §2.4 gives one DMN3404LQ-7 with the 1 k / 100 k gate network
  at about 75 mV, 0.072 W and 149 °C at the stacked corner, against its 150 °C rating. That is no margin. In track A,
  bypass Q4 as open and check that Q3's current and VGS (about 4.3 V at VIN 4.4 V, §2.4) match the inputs of
  §2.4.
- [x] Report to the owner: the README sentence does not say that the remaining MOSFET runs with no margin at the
  stacked corner. Do not edit the README.

**5. USB only, and the RAIL GND row.** README: "With USB power alone and nothing driving the + rail row, the RAIL
GND row is not a return path." and "The RAIL GND row becomes a return when the + row carries about 3 V or more."
Basis: power-path doc §2.5, option (b), and §2.4: VGS = 0.99 × the + row voltage, and the body diodes block current
from RAIL_GND into GND.

- Load model for both steps: a resistor of about 6.6 Ω (3.3 V / 0.5 A, the 3V3 hole's rating) from the 3V3 hole
  to RAIL_GND. Do not use an ideal 0.5 A current source: it drives RAIL_GND up until D1 conducts into VIN, and R14
  then turns Q3 and Q4 on, which a real load cannot do.
- [x] With the + row undriven and USB powering the module: the load finds no path through Q3 and Q4. Only leakage
  flows. The return current that is left looks for a path through the microcontroller's I/O protection diodes,
  which DS13311 limits to −5/+0 mA per pin and ±25 mA in total (Table 11, p. 115; power-path doc §0, item 1).
  Record where the current goes. Result, with VIN floating: a typical module holds the gates off (load about 7 µA).
  With D1 at its 85 °C IRM maximum the gates reach 1.53 V, above the 1.0 V VGS(th) minimum, and the row becomes a
  partial return of 0.05 to 7.7 mA from 25 to 125 °C (power-path doc §9, item 5). Reported to the owner. The decks
  have no signal line from the load to the microcontroller, so what such a line injects stays bench item 5 of the
  power-path doc §7.
- [x] Sweep the + row from 0 to 5 V at −40, 25 and 125 °C, with the load above. Record the drop
  across Q3 and Q4 in parallel against the + row voltage. Datasheet anchors (DMN3404L, p. 3): VGS(th) 1.0 to 2.0 V.
  RDS(on) maximum at VGS 3 V: 74 mΩ at −40 °C, 95 mΩ at 85 °C.
- [x] Pass [proposed, revised 2026-12-19]: at a + row of 3.0 V, the drop at 0.5 A stays below 37 mV at every
  temperature, in the simulation and with the datasheet maximum RDS(on) at VGS 3 V. 37 mV is the ground offset that
  the power-path doc accepts in normal use (§2.5, option (b)). The first form, "the drop falls below 37 mV between 2.5
  and 3.5 V", tested the wrong thing: a typical part already returns from 2.2 to 2.5 V, and "about 3 V or more" is
  the safe side of that. Result: 12 to 15 mV simulated, 18.5 to 23.8 mV from the datasheet maximum. Pass.

## 2. Impedance claims

- In-line rail link (README: about 39 mΩ on VIN and 36 mΩ on rail ground at 20 °C). `check_board.py`
  (`link_resistances`) computes it from the tracks and vias, against `INLINE_RAIL_LINK_LIMIT = 45` mΩ, which the
  owner accepted at checkpoint 4. No independent tool was verified. A circuit simulator cannot check it, because a schematic has no
  track resistance. No step here.
- [x] USB pair, independent field solver. The owner installs atlc (`sudo apt install atlc`). Go or no-go: its man
  pages show that it reports the differential (or the odd-mode) impedance of edge-coupled lines. If not, write that
  here and drop the next step. Go (2026-12-19): atlc 4.6.1 installed; `create_bmp_for_microstrip_coupler(1)` says
  atlc then gives the odd-mode, even-mode, differential and common-mode impedances.
- [x] Model the geometry of `mcu-calculations/usb_pair_impedance.py`: tracks 0.25 mm wide with a 0.20 mm gap,
  copper 0.035 mm, εr 4.74, prepreg 0.1715, 0.1785 and 0.1855 mm. The script's IPC-2141A formulas give 87.2 to
  90.3 Ω. Pass: atlc's figure is within 90 Ω ±15 % (`kicad/fabrication-notes.md`, line 243, tagged [recall]).
  Record its difference from the formulas. The script's header expects about 5 to 10 %.
  - Pass (2026-12-19): 95.3, 94.2 and 92.2 Ω for 0.1855, 0.1785 and 0.1715 mm, 5.5 to 6.1 % above the formulas
    (`-b 8 -H 3 -W 12`: cells of 0.0039 to 0.0050 mm, h within 0.0005 mm of target; top-layer copper 2 mm away; no
    solder mask). Lid at 2.5 mm and box 15.4 mm wide: no change. A 0.0023 mm grid gives 95.6 Ω for 0.1785 mm, and a
    100x tighter cutoff (`-c 1e-6`) changes neither grid's figure, so the grid spread is about 1.5 %. atlc rounds
    every dimension to whole cells and picks the cell size itself, so check `-v`'s reported h before trusting a run.
    Recorded in `kicad/fabrication-notes.md`, "USB pair".
  - A second calculator figure: `bspice tline-calc microstrip --diff` gives 92.4 to 95.1 Ω
    (2026-12-19, recorded in `kicad/fabrication-notes.md`, "USB pair"). Its method is not documented in the installed
    manual.

## 3. KiCad

- [x] `kicad-cli pcb render --side top --quality high` to a PNG. Compare it with `Picture.png`. If the board changed
  after `Picture.png` was made, replace `Picture.png`. It is a module deliverable. Done 2026-12-19: the board and
  `Picture.png` last changed in the same commit (d1be8d4), and the render matches it part for part. No change.

## 4. Landing

- [x] Each outcome is one line in the design record: scenarios 1 to 5 in the power-path doc, section 2 in
  `kicad/fabrication-notes.md`. Give the tool, the date and the datasheet citation.
- [x] A result that disagrees with the README is a comment on
  [Issue 1](https://github.com/jlaustill/gdh-electric/issues/1). The owner decides any README change. Posted
  2026-12-19: issuecomment-7867747113.
- [x] Commit no tool output, except a new `Picture.png` from section 3. The decks are inputs, not output.
