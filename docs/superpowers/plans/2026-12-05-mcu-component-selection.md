# mcu-stm32h725 Component Selection Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** choose and document every remaining part of `mcu-stm32h725` v0.0.1, verified to the same standard as the
crystals, so that KiCad work starts from a complete, datasheet-backed BOM skeleton.

**Architecture:** this is hardware selection, not code. A task's "test" is a **verification step**: the datasheet
check that a candidate must pass, run by the executor against the downloaded PDF. Selection follows the pattern
that worked for the crystals:
1. A research agent finds candidates against hard requirements.
2. Claude re-checks the top pick against its PDF.
3. The owner picks.
4. The pick is committed.

Task 1 fixes the circuit; Tasks 2–6 are independent of one another and can run in parallel; Task 7 needs all of
them; Task 8 hands off to KiCad.

**Tech stack:** DS13311 (STM32H725 datasheet), RM0468, AN5419 (H72x/73x hardware getting started), AN2867,
the NUCLEO-H723ZG schematic (MB1364), `pdftotext -layout`, LCSC/JLCPCB and DigiKey lookups, KiCad MCP,
easyeda2kicad.

**Spec:**
- `docs/superpowers/specs/2026-12-05-mcu-footprint-design.md` (form factor, pin rules, crystals §5, power §6).
- `docs/superpowers/specs/2026-12-03-mcu-selection-design.md` (part, thermal §4).
- `spec/README.md` (doctrine).

## Global Constraints

- **Temperature:** every part is rated for **Ta −40…+125 °C** minimum. Continuous-operation core parts
  (regulators, MCU support, passives) must hold the full range. Only non-critical **mechanical** parts may relax
  the cold end (USB-C at −25 °C was accepted before). The hot end is never relaxed.
- **Qualification:** AEC-Q100 for ICs (Grade 1 or 0), AEC-Q101 for discretes, AEC-Q200 for passives. The
  qualification must apply to the **exact orderable code**, not just the series.
- **Sourcing:** LCSC is preferred. A part not on LCSC is allowed, because the module is assembled at PCBWay, but
  it must be flagged to the owner.
- **Datasheets:**
  - Download every one. Check that it starts with `%PDF` and that `pdftotext -l 2` contains the part number.
  - Save as `modules/mcu-stm32h725/v0.0.1/datasheets/<MfgPart>_<SupplierCode>.pdf`, with `/` replaced by `-`.
  - Cite page and table for every number used.
- **Flat bottom:** no components on the bottom. Through-hole legs, such as USB-C shell tabs, must be trimmable
  flush or avoided.
- **Right to repair:** prefer packages a person can hand-rework (leaded or visible-pad). A leadless part needs a
  stated reason.
- **Doctrine:** anything silently omittable goes on the module; anything the use case forces goes on a carrier
  (`spec/README.md` Part 1 §5).
- **Pins:** no CubeMX. Assign pins from DS13311 tables only.
- **Decisions:** a pick is **[proposed]** until the owner says yes; commit as soon as the owner agrees, not at session end.

## Review Focus

1. **Hot ambient derates everything.** At 125 °C, MLCC capacitance falls (more so under DC bias), regulators
   derate, and inductor saturation current drops. A part that meets the circuit only at 25 °C fails silently in
   the field. Tasks 2 and 4 each check effective value at 125 °C.
2. **USB-C plugged in with VIN on the rail.** The ORing must not back-feed USB VBUS into the breadboard rail, or
   the rail into a laptop's USB port. Task 2 checks reverse current in both directions.
3. **Module turned 180°.** VIN and GND swap, and the module must survive indefinitely (footprint doc §6).
   Task 2 checks that it survives −5.5 V on VIN.
4. **Something drives the 3V3 pin.** A user tying the 3V3 pin to another 3.3 V supply must not damage the
   regulator. Task 2 checks the regulator's behavior when its output is driven above its setpoint.
5. **USB-C shell legs breaking the flat bottom,** and USB ESD hits arriving at a port that is exposed by design.
   Task 3 checks both.

---

### Task 1: Owner decisions and circuit-block freeze

**Files:**
- Create: `docs/superpowers/specs/2026-12-0X-mcu-circuit-blocks.md` (use the date the work is done).

**Interfaces:**
- Produces: a table, one row per circuit block: function | values | requirement each part must meet | source
  (doc, page). Tasks 2–6 search against these rows.

- [ ] **Step 1: Ask the owner the open doctrine questions** (Claude's recommendation in brackets):
  1. **ESD/TVS on the 100 broken-out GPIO?** [No. What to protect against depends on what each pin is wired to,
     so it is use-case-forced: the carrier's or the connected module's job, as `crd-mcp2562` does for CAN. The
     module's own external ports, VIN and USB-C, are protected.]
  2. **Status/power LED?** [None. Doctrine puts LEDs on carriers.]
  3. **Headers fitted at the factory or supplied loose?** [Loose. A module going onto a carrier must be soldered
     flat without pins.]
  4. **3V3 pin current budget for external parts?** [300 mA, which sizes the regulator in Task 2.]
- [ ] **Step 2: Extract the reference circuit.**
  - Sources: AN5419 (SMPS-only supply configuration), DS13311 §5–6 power sections, and the NUCLEO-H723ZG
    schematic.
  - Values needed: SMPS inductor value and saturation current; VLXSMPS filter; VFBSMPS and VCAP capacitors;
    VDDLDO handling in SMPS mode; per-pin VDD decoupling and bulk; VDDA filter; VREF+ handling (it is broken
    out); VBAT default when no battery is fitted; VDD33USB/VDD50USB; PDR_ON strap; NRST and BOOT0 networks;
    crystal load capacitors (CL1 = CL2 = 2·(CL − Cs), Cs estimated, tune on the bench).
- [ ] **Step 3: Verify coverage.**
  - Check: every power or strap pin in the LQFP144 list (DS13311 Table 8) has a row in the table.
  - The pins are: VDD ×N, VSS ×N, VCAP ×3, VDDLDO ×3, VSSSMPS, VLXSMPS, VDDSMPS, VFBSMPS, VDD33USB, VDD50USB,
    VDDA, VSSA, VREF+, VBAT, PDR_ON, NRST, BOOT0, PH0/PH1, PC14/PC15.
  - Expected: no pin without a row.
- [ ] **Step 4: Commit** the blocks doc with the owner's answers tagged **[user]**.

### Task 2: Power path (VIN/VBUS ORing, reverse polarity, input protection, 3.3 V regulator)

**Interfaces:**
- Consumes: the Task 1 current budget (MCU worst case at the chosen clock + the 3V3 pin budget).
- Produces: part numbers for the ORing/mux, the reverse-polarity element, the VIN TVS, the regulator, and the
  regulator's inductor, capacitors and feedback divider. The regulator's parts are also listed for Task 4.

- [ ] **Step 1: Research.** Re-check the old design's TPS2116 and TLV62569 against the constraints, as candidates
  only. Search for AEC-Q100 Grade 1/0 alternatives: a switching regulator (thermal budget; footprint doc §6) and
  a power mux or ideal-diode ORing with reverse-current blocking.
- [ ] **Step 2: Verify the top pick against its datasheet.** Check each of:
  - AEC-Q100 on the exact code.
  - Ta −40…+125 at the required current.
  - Dissipation at 125 °C ambient from θJA, stated in watts against the module's budget.
  - Survives VIN = −5.5 V indefinitely (Review Focus 3).
  - No reverse current VIN→VBUS or VBUS→VIN (Review Focus 2).
  - Behavior with the output driven to 3.6 V (Review Focus 4).
  - Expected: every item passes, with page citations.
- [ ] **Step 3: Owner picks; commit** with the datasheets.

### Task 3: USB-C port

**Interfaces:**
- Produces: the receptacle, the CC resistors (5.1 kΩ ×2), D+/D− ESD protection and VBUS TVS.

- [ ] **Step 1: Research.** Re-check the HYP TC020-24LB02R-C3 (accepted earlier at −25…+165 °C) and the
  USB6B1RL as candidates. Search for AEC-Q101 low-capacitance ESD parts for D+/D−; Full Speed at 12 Mbit/s
  tolerates a few pF.
- [ ] **Step 2: Verify against the datasheets.** Check each of:
  - Receptacle legs: SMT only, or through-hole legs trimmable flush (Review Focus 5).
  - Placement fits the off-center position: centered 13.97 mm from the module center line, flush with the board
    edge (footprint doc §3).
  - Rated mating cycles.
  - ESD part's clamping voltage below the MCU pin's absolute maximum.
  - Expected: all pass, with citations.
- [ ] **Step 3: Owner picks; commit.**

### Task 4: MCU support passives, SMPS inductor, ferrite

**Interfaces:**
- Consumes: the Task 1 values and the Task 2 regulator's passives.
- Produces: one orderable part per value: MLCCs, resistors, the SMPS inductor, the ferrite bead, and the crystal
  load capacitors (C0G).

- [ ] **Step 1: Research** AEC-Q200 families.
  - MLCC: X7R/X7S/X8R for bulk and decoupling, C0G for crystal load and filter capacitors.
  - Thick-film resistors.
  - A shielded SMPS inductor.
  - A ferrite bead for VDDA.
  - Prefer one manufacturer series per class, which keeps the BOM short and reworkable (0603 or larger).
- [ ] **Step 2: Verify.** For each capacitor, compute the **effective capacitance at 125 °C and its DC bias**
  from the manufacturer's curves (Murata SimSurfing, TDK, Samsung tools) and compare it with the Task 1 minimum.
  For the inductor, check saturation current at 125 °C against the AN5419 requirement. Expected: every effective
  value ≥ its required minimum (Review Focus 1).
- [ ] **Step 3: Owner reviews the table; commit.**

### Task 5: Buttons (RESET, BOOT0)

**Interfaces:**
- Produces: one tactile switch part used for both buttons.

- [ ] **Step 1: Research** SMT tactile switches rated to +125 °C, top-actuated, about 6 × 6 mm or smaller.
- [ ] **Step 2: Verify.** Check each of:
  - Operating temperature reaches +125 °C.
  - Actuator height lets a finger press it beside 8.5 mm female sockets.
  - Footprint is SMT on top with nothing through to the bottom.
  - Life cycles rating.
  - Expected: all pass.
- [ ] **Step 3: Owner picks; commit.**

### Task 6: Headers (male down-pins, female up-sockets)

**Interfaces:**
- Produces: the male 1×28 (×2) and 1×3 (×2, rail) and female 1×28 (×2) parts, listed under "breadboard kit,
  supplied loose" if Task 1 decision 3 holds.

- [ ] **Step 1: Research** 2.54 mm headers with a housing rated to +125 °C or more (PA9T, LCP or similar, not
  nylon 6/6), gold-flash contacts, and a female socket whose tails can be trimmed flush.
- [ ] **Step 2: Verify.** Check each of:
  - Housing temperature rating and plating, from the datasheet.
  - Male pin length is right for breadboard depth.
  - The tails of print 2's female socket trim flush (owner bench check).
- [ ] **Step 3: Owner picks; commit.**

### Task 7: Pin assignment

**Files:**
- Modify: `docs/superpowers/specs/2026-12-05-mcu-footprint-design.md`: add a "Pin map" section of 112 rows,
  hole → signal.

**Interfaces:**
- Consumes: the 100-signal list (footprint doc §3), the bootloader pins (crystal research doc), the Task 2/3
  power pins.
- Produces: the hole-to-signal map that the KiCad symbol and footprint pin numbers follow.

- [ ] **Step 1: Draft from DS13311.**
  - Work from the alternate-function tables, not CubeMX.
  - **Outer rows:** FDCAN1–3, USART1 (PA9/PA10, bootloader), SPI, I2C and SWD (PA13/PA14, plus PB3 SWO).
  - Keep FDCAN1 on PD0/PD1, the bootloader's CAN pins.
  - Group ADC pins near VREF+ and a GND hole.
  - Spread GND holes about every 9 pins.
- [ ] **Step 2: Verify mechanically.**
  - Every one of the 100 signals appears exactly once.
  - Every GPIO named exists on LQFP144.
  - Each bootloader interface (USART1, FDCAN1 PD0/PD1, USB) has all its pins reachable.
  - Expected: a script count of signals = 100 and no duplicates.
- [ ] **Step 3: Owner reviews; commit.**

### Task 8: BOM skeleton and KiCad libraries (handoff)

**Files:**
- Create: `modules/mcu-stm32h725/v0.0.1/BOM.csv` (draft, UTF-8, with a `Datasheet` column) and
  `modules/mcu-stm32h725/v0.0.1/datasheets/`.

- [ ] **Step 1: Assemble the BOM** from Tasks 2–6 plus the MCU and crystals.
- [ ] **Step 2: Get a symbol and footprint for every part.** Try easyeda2kicad first, then KiCad's bundled
  libraries, then build from the datasheet. Footprints include the 2.2" × 2.8" outline with every hole at its
  footprint-doc §2 position.
- [ ] **Step 3: Verify.** Every BOM row has a datasheet file, a symbol and a footprint; the footprint's hole
  coordinates match `mcu-footprint/fit-test.scad`. Expected: no gaps.
- [ ] **Step 4: Commit**, then write the KiCad schematic/layout plan (a separate plan).
