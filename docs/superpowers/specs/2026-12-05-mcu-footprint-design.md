# mcu-stm32h725 — footprint and pin-out (2026-12-05)

Companion to `2026-12-03-mcu-selection-design.md` (the part: STM32H725ZGT3, LQFP144).
Provenance: **[user]** = the owner decided it; **[user, 2026-12-06]** = the owner decided it in the component-selection decisions; **[proposed]** = Claude's proposal, not yet confirmed;
**[Fritzing]** = read from Fritzing's MB-102 breadboard part (`fritzing-parts`, `core/breadboard2.fzp`,
`svg/core/breadboard/breadboard2.svg`, 72 px = 1"). That part is an illustrative model drawn on a 0.1" grid
by construction, **not a manufacturer drawing**. BusBoard's BB830 datasheet (Rev 7) gives only the outline,
6.50" × 2.20", with no hole positions. No dimensioned hole drawing for either board was found. The printed
fit test (§4) is therefore the real check.

## 1. Form factor **[user]**

- Breadboard-friendly **and** carrier-ready, like `crd-mcp2562`.
- The module straddles **one power rail running between two breadboards**. It takes VIN and GND from that rail.
- Two rows of 0.1" holes down each long side. The NUCLEO-H723ZG morpho headers are a **style reference only**:
  copied exactly, they would not fit a breadboard.
  - **Outer rows:** male pins pointing down, into the breadboard.
  - **Inner rows:** female sockets pointing up, for jumper wires. Their tails are trimmed as flush as possible.
- **Flat bottom, no components.** A carrier solders to the same holes using plain round pads.
- One USB-C. Two buttons. No Ethernet. The goal is the most versatile board possible.
- About 30 pins per row. Fewer is better; one more is acceptable.

## 2. Geometry: designed to the standard breadboard, not one specific board **[user]**

The reference is the common 830-point MB-102 / BB830 pattern. Fritzing's MB-102 part **[Fritzing]**:

| Feature | Position across the board | Notes |
|---|---|---|
| Power-rail pair | 0.1" and 0.2" from the edge | rail center at 0.15" |
| Terminal strip J…F | 0.5"…0.9" | 0.3" gap from the rail |
| Center channel | between 0.9" and 1.2" | no holes |
| Terminal strip E…A | 1.2"…1.6" | |
| Rail groups | 5 holes, then a 1-hole gap (0.6" period) | |

Every hole sits on the 0.1" grid across the board. The owner measured about 18.5 mm from the rail center to
column F on their own board. That agrees with 0.75" (19.05 mm) on the grid.

Measured from the center of the shared rail, which is the module center:

| Module feature | Offset | Lands in |
|---|---|---|
| VIN / GND pins | ±0.05" (1.27 mm) | the rail's two rows |
| Inner rows (female, up) | ±0.95" (24.13 mm) | over the channel: no hole, by design |
| Outer rows (male, down) | ±1.05" (26.67 mm) | the first column past the channel: E on one board, F on the other. Leaves 4 free holes per position. **[user]** prefers this to landing in the near strip with 1 free hole |
| Board edge **[user]** | ±1.10" (27.94 mm): 2.2" (55.88 mm) wide | 55 mm would clip the outer pads (edge 27.50 mm, pad edge 27.52 mm) |

**Rail-hole phase along the length varies between boards.** Fritzing's model puts the rail holes in line with
the terminal columns. The owner's board shifts them half a pitch (1.27 mm). **The module therefore has a VIN/GND
rail group at both ends [user]:**
- **"in line" end** (opposite the USB-C): rail holes at the same positions along the length as signal rows 1–3.
- **"half pitch" end** (the USB-C end): rail holes shifted half a pitch from the signal rows.

The two groups are wired together. **Only the end that matches the breadboard gets pins.** Pins on the other
end would land on plastic 1.27 mm from a hole and stop the module seating. A carrier can solder to either end,
or both. **The two ends are not equal for current [final review, 2026-12-09; widened: user, 2026-12-10].** The link
between them runs about 65 mm under the MCU, mostly on L4. The first layout laid it 0.4 mm wide: 87 mΩ on VIN and 84 mΩ
on rail GND at 20 °C. The owner asked for wider copper ("widen"), so each leg is now 0.6 to 2.0 mm wide and changes
layer through two vias at a time. With the vias counted, that is about 39 mΩ on VIN and 36 mΩ on rail GND at 20 °C, and
55 and 51 mΩ at 125 °C. Fed from the in-line end at 0.97 A (1.2 A out, 4.4 V in), the two legs drop about 0.10 V and
dissipate about 0.10 W hot, and the rail-GND pins at that end sit up to about 0.09 V from module ground: the ≤ 37 mV of
the ground-leg MOSFETs (power-path doc §2.5) plus the link. The half-pitch end feeds the power path directly.
`check_board.py` holds each leg to at most 45 mΩ at 20 °C **[user, 2026-12-10: accepted at checkpoint 4]**, the
as-built figures with a little room (as built: `kicad/fabrication-notes.md`, "As-built figures"). The silkscreen must
name each end ("in line" / "half pitch") so the builder knows which to populate.

**Assumes exactly one rail strip between the two terminal areas.** If both boards keep their rail strips, the
four rail rows put one side's outer row in the near strip and its inner row over live holes.

**Verified by the first print (2026-12-05) [user]:** "Everything lines up exactly as I expected", on two
breadboards sharing one rail strip.

## 3. Pin-out rules **[user]**

- **On the module and not broken out:** the HSE crystal (PH0/PH1). CAN bit timing needs it, and a crystal cannot
  work across a header. The 32.768 kHz LSE crystal (PC14/PC15) is handled the same way **[user]**: without it the RTC runs on the
  internal LSI, 29.4–33.6 kHz over −40…125 °C (DS13311 Table 42), up to ~2 h/day of drift. Both crystals are
  to be the best automotive (AEC-Q200) parts available.
- **Broken out even though used on the module.** A module sealed inside an enclosure must still expose these to
  whatever it is wired to (right to repair):
  - **PA11/PA12** (USB D−/D+): routed to the USB-C **and** to header pins.
  - **NRST and BOOT0:** wired to the two buttons (RESET, BOOT0) **and** to header pins. Holding BOOT0 at reset
    starts the ROM USB DFU bootloader, so the board can be reflashed with no programmer.
- **Outer rows carry the signals people use most:** CAN, UART, SPI and SWD. The breadboard reaches the outer
  rows directly; inner-row pins need a jumper.

### Count: 28 per row **[user]**

Checked pin by pin against DS13311 Table 8 (LQFP144 column):

| | Count |
|---|---|
| LQFP144 GPIO (Table 2; Table 8 agrees; includes PH0/PH1, PC14/PC15, PA13/PA14) | 97 |
| − HSE crystal PH0/PH1 | −2 |
| − LSE crystal PC14/PC15 | −2 |
| GPIO broken out (PA11/PA12 included) | 93 |
| + PC2_C, PC3_C (pins 30/31: analog-only ADC inputs, not counted as GPIO) | +2 |
| + NRST, BOOT0, VBAT, VREF+, 3V3 out | +5 |
| + protection-chip signals: TPS25940A-Q1 IMON, FLT, PGOOD, DEVSLP and TPS62903-Q1 PG **[user, 2026-12-06, item 9]** (§8) | +5 |
| **Signal holes** | **105** |

Kept on the module, no hole: PDR_ON (strapped to VDD so the internal reset supervisor stays on), VDDA, the SMPS
pins, the VCAPs, VDDLDO, and the USB supply pins.

At 28 per row (112 holes), 12 holes remained for GND, about one every 9 pins. Five of the inner-row ones now carry the
protection-chip signals **[user, 2026-12-06, item 9]**, so **7 GND holes** remain in the rows: three on each outer row and one on
L inner (§8). At 26 per row, only 4 would have remained.
VIN and GND from the rail are separate holes, outside these rows.

**Placement [user].** The rail pins sit on the module's center line, which is also where the 22 mm LQFP144
wants to sit. So the rail groups go at the two ends, clear of the MCU: 3 VIN + 3 GND each, inside one 5-hole rail
group. The **USB-C is off center** at the half-pitch end, centered 0.55" (13.97 mm) from the center line. That
puts it over the near terminal strip, which the module covers anyway, and clear of the rail group. The RESET and
BOOT0 buttons sit on the other side of the center line, between the MCU and that end's rail group.

## 4. Fit test

`mcu-footprint/fit-test.scad` (parametric OpenSCAD) → `mcu-footprint/fit-test.stl`. It is a 1.6 mm plate with
every hole at its §2 position, 28 per row, plus both rail groups. Raised outlines show the MCU, the USB-C and
the buttons. Print 1 used one rail group with grooves that took either phase. It confirmed the rows and the
width. Print 2 has exact rail holes at both ends. **Print 2 verified 2026-12-05 [user]:** "fitment is perfect"
(photo: half-pitch rail end seated, outer rows in the first column past each channel, USB-C over the covered strip).

Print it flat, raised outlines up. If the pins will not go in, raise `hole_diameter` (default 1.4 mm); if they
fall out, lower it.

How to test:
1. Fit male headers with the plastic spacer **under** the plate, short tails up through the holes, so the long
   pins reach full depth in the breadboard.
2. Fit female sockets on top in the inner rows.
3. Plug it into two breadboards sharing one rail strip, then check:

- The outer pins enter the first column past the channel on **both** boards.
- Pins in the matching rail group (only that one) seat in the rail; 3 per net fit inside one rail group.
- Whether the edge margins look right.

## 5. Crystals **[user, 2026-12-05]**

Research and alternates: `2026-12-05-mcu-crystal-research.md`. Datasheets: `modules/mcu-stm32h725/v0.0.1/datasheets/`.

| Ref | Part | What | Key numbers |
|---|---|---|---|
| HSE | **ECS ECS-400-8-33B2Q-JVY-TR3** | 40 MHz, 3.2 × 2.5 mm, AEC-Q200, −40…+150 °C | CL 8 pF, ESR 35 Ω, C0 2 pF → gm_crit 0.884 mA/V (limit 1.5); ±20 ppm at 25 °C, ±150 ppm over temperature |
| LSE | **Micro Crystal CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA** (LCSC C5366535) **[crystal change, 2026-12-11]** | 32.768 kHz, 3.2 × 1.5 mm, AEC-Q200, −40…+125 °C | CL 6 pF, ESR 70 kΩ maximum **at 25 °C** (50 kΩ typical), C0 1.2 pF typical → gm_crit 0.615 µA/V at LSEDRV = 10 (limit 1.7). Drive level 1.0 µW maximum |
| ~~LSE~~ | ~~**Abracon ABS07AIG-32.768kHz-7-T** (LCSC C6277873)~~ Y2 until 2026-12-11 | ~~32.768 kHz, 3.2 × 1.5 mm, AEC-Q200, −40…+125 °C~~ | ~~CL 7 pF, ESR 80 kΩ **guaranteed over −40…+125**, C0 <1.4 pF → gm_crit 0.957 µA/V at LSEDRV = 10 (limit 1.7)~~ |

- **Why 40 MHz:** FDCAN runs straight off hse_ck (RM0468 §8.7.19, the reset default), and 40 MHz divides every
  common CAN/CAN FD rate up to 5 Mbit/s. The USB DFU bootloader uses HSI48 + CRS (AN2606 Table 143), so the HSE
  frequency cannot break USB recovery.
- **Firmware:** ~~set LSEDRV = 10 (medium-high) at normal temperature; when hot, see the LSE decision below.~~ One LSEDRV setting
  for all temperatures, written before the LSE starts: 10 (medium-high) until the bench measurement passes at 11
  [user, 2026-12-11; the LSE decision below]. Load capacitors are CL1 = CL2 = 2·(CL − Cs). Size them once the
  layout gives the stray capacitance Cs, then tune on the bench (AN2867 §3.3, §4.2).
- **CAN FD rates [user]:** 5 Mbit/s is beyond anything the owner has seen in use, so 40 MHz is sufficient;
  no further bitrate decision is needed.
- **Sourcing:** the HSE is not on LCSC (DigiKey stocks it). It ships with the MCU through PCBWay.
- **Crystal change [crystal change, 2026-12-11; user, 2026-12-11: "yes to all", to four questions. The second was "do you want
  the crystal Y2 changed to the Micro Crystal CM7V-T1A 6 pF part, with C35 and C36 changed to 3 pF, in the schematic, the BOM and
  the records?"]:** Y2 is the Micro Crystal CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA. C35 and C36 are 3 pF, TDK CGA3E2NP01H030C080AA.
  - **Why:** the drive level. The part allows 1.0 µW where the ABS07AIG allows 0.5 µW, and a 6 pF load puts less current
    through the crystal than a 7 pF load. On the printed figures the swing at which the crystal reaches its maximum rises from
    2.04 V to 3.61 V (crystal research doc, "LSE drive level: crystal search (2026-12-11)").
  - **What the change gives up:** Micro Crystal prints the ESR maximum for 25 °C only, and a typical C0. Abracon guarantees
    80 kΩ over −40…+125 °C and prints a C0 maximum. So the figures for a hot crystal rest on an estimate (to-do 5, §9).
  - **Start-up margin:** gm_crit is 0.615 µA/V at 70 kΩ. At LSEDRV = 10 ST's start-up condition holds up to 193 kΩ, which is
    2.76 times the 25 °C maximum. The ABS07AIG had 142 kΩ, 1.78 times its guaranteed maximum.
  - **Frequency:** the load capacitors can correct for a stray capacitance Cs of 3 to 6 pF. With the 7 pF part the range was 3 to
    7 pF. A 1 pF error in the load moves the frequency by about 36 ppm, where it was about 33 ppm [analysis:
    C1 / (2·(C0 + CL)²), with C1 3.7 fF typical for the CM7V-T1A, and 4.7 fF and the C0 maximum for the ABS07AIG].
  - **The copper did not move on 2026-12-11.** ~~Y2 keeps its pads of 1.00 × 1.80 mm at 2.55 mm centres. Micro Crystal draws
    the same pads at 2.50 mm centres, so each pad lies 0.025 mm further out than the maker draws it (`kicad/NOTICE.md`).~~
    `mcu-kicad/update_board_parts.py` wrote the new part texts into the board, and no layout stage ran again
    (`kicad/fabrication-notes.md`, the entry of 2026-12-11).
    **[layout agent, 2026-12-12]:** Y2's pads are now 1.00 × 1.80 mm at 2.50 mm centres, as Micro Crystal draws them. They
    moved when the board was laid again for the copper at the USB-C receptacle (`kicad/fabrication-notes.md`, "Shell legs
    of the USB-C receptacle").
- **LSE decision [user, 2026-12-06, D5]:** the ABS07AIG is rated +125 °C but sits in a ≈ 133–143 °C zone at Ta 125 °C. The owner keeps it
  as a **documented exception** (§9) with these conditions:
  - **[crystal change, 2026-12-11]:** Y2 is now the CM7V-T1A (the entry above). Its ratings are the same: −40…+125 °C in
    operation and −55…+125 °C in storage. So the exception and its conditions apply to the new part. The entries below were
    written for the ABS07AIG. Each figure that changes with the part has an update with this tag.
  - Firmware enables the **LSE clock security system fallback**~~, and sets **LSEDRV = 11** when hot~~. The owner's ruling of
    2026-12-11 replaces the struck words: one LSEDRV setting for all temperatures (last item below).
  - The search for a **150 °C 32.768 kHz crystal** or an **AEC-Q100 MEMS 32 kHz oscillator** is finished: **none found**, so the
    ABS07AIG stays [Task 7a-2 update]. Record: `2026-12-05-mcu-crystal-research.md` ("LSE above +125 °C: search result (2026-12-06)").
  - **Two findings on "LSEDRV = 11 when hot" [analysis, 2026-12-11]** (owner to-do 5, §9). ~~The owner's decision stands as written
    until the owner rules on them:~~ The owner ruled on them on 2026-12-11 (last item):
    - **The drive level is not shown on paper.** It is now a bench measurement with a pass limit: ~~at most 2.04 V peak to peak
      at OSC32_IN~~. Until it passes, firmware stays at LSEDRV = 10.
      **[crystal change, 2026-12-11]:** with the CM7V-T1A the pass limit is at most **3.02 V** peak to peak at OSC32_IN
      [analysis, with an inferred ESR for the hot crystal]. On the figures that Micro Crystal prints for 25 °C the limit is
      3.61 V, which is above the 3.6 V supply maximum (to-do 5, §9).
    - **ST's documents disagree on a change while the oscillator runs.** RM0468 Rev 3 p. 322: "The driving capability must be
      set before enabling the LSE oscillator." AN2867 Rev 25 Table 5 lists the H7's LSE with the oscillators whose
      transconductance is "modifiable on the fly (dynamically)". With the LSE clock security system on, firmware cannot stop
      the LSE to change the setting: LSECSSON clears only after a backup-domain reset or an LSE failure (RM0468 §8.5.3,
      p. 325).
    - **Ruling [user, 2026-12-11]:** "yes" to this recommendation of the analysis: "I recommend one setting written
      before the oscillator starts: 10 until the bench measurement passes at 11, cold and hot." So firmware uses one
      setting for all temperatures and writes it before the LSE starts. The setting is 10 until the bench measurement
      passes at 11, cold and hot. After that it is 11. If the measurement does not pass, the setting stays 10, which
      meets ST's start-up condition up to 142 kΩ. Firmware does not change the setting while the oscillator runs. This
      entry was the analysis's proposal [proposed, 2026-12-11] until the owner ruled. The measurement is still open
      (to-do 5, §9).
      **[crystal change, 2026-12-11]:** with the CM7V-T1A, LSEDRV = 10 meets ST's start-up condition up to 193 kΩ. The
      ruling is unchanged.

## 6. Power input **[user, 2026-12-05]**

**Decided power items [user, 2026-12-06]** (details in `2026-12-05-mcu-power-path-parts.md` §0 and `2026-12-05-mcu-usb-c-parts.md` §0):
- **Parts approved as picked:** TPS62903-Q1 buck, two LM74700-Q1 ideal diodes with DMN3404LQ-7 MOSFETs, SM6T6V8CAY VIN TVS, TPS25940A-Q1
  VBUS OVP, TPD2E2U06-Q1 D+/D− ESD array.
- **D1:** the 3V3 hole is rated 500 mA to Ta 120 °C, derated above, published as 225 mA at 125 °C until the oven soak.
- **D2:** two DMN3404LQ-7 low-side MOSFETs block the rail-GND leg. The USB-only cost is documented: "USB-only: use the GND holes".
- **D3:** VBUS fault ceiling 18 V (TPS25940A-Q1); the 20 V residual risk is documented.
- **D4:** USB-C receptacle Molex 201267-0005, documented as a service port.
- **Rated path when hot:** the header holes PA11/PA12, not the USB-C port.
- The exceptions and mandatory bench tests are collected in §9.

- **VIN = 5 V nominal**, from the shared breadboard rail or a carrier. It has reverse-polarity protection and is
  diode-ORed with USB-C VBUS into **one on-module 3.3 V regulator**, which also feeds the 3V3 header pin.
- **Why not 3.3 V straight to the MCU:**
  - The USB-C port needs a 5 V → 3.3 V regulator anyway.
  - MB-102 breadboard power modules have a 3.3 V / 5 V jumper per rail. One wrong jumper would put 5 V on an MCU
    rated 3.6 V max.
  - With 5 V input, the same mistake in reverse (3.3 V on the rail) only browns the board out.
- **Rail pin sides [Task 7b, 2026-12-06]:** VIN is the −x rail row and rail GND is the +x row, per the `fit-test.scad`
  labels, which `mcu-footprint/generate_module_footprint.py` enforces.
- **Reverse polarity:** the footprint is symmetric about the rail, so a module plugged in turned 180° swaps VIN
  and GND. That makes the protection silently omittable, so it goes on the module.
- **Settled [Final review fix, 2026-12-06: this list was still marked "to settle in the schematic"]:**
  - At 125 °C ambient the MCU's thermal budget is about zero (selection doc §4.2), and a linear 5 → 3.3 V
    regulator would add ~0.25 W beside it. So the module uses a switching regulator, the TPS62903-Q1.
  - The ORing and reverse-polarity parts are picked and approved [user, 2026-12-06]: two LM74700-Q1 ideal-diode controllers with
    DMN3404LQ-7 MOSFETs, and two DMN3404LQ-7 in the rail-GND leg (power-path doc §0).

## 7. Open

- ~~Pin assignment: which signal goes on which hole.~~ See §8 **[user, 2026-12-06]**.
- ~~Power-path parts: the 3.3 V regulator, the VIN/VBUS ORing, and reverse-polarity protection (§6).~~ Approved 2026-12-06 (§6).
- Owner to-dos: the one list in §9 ("Open owner to-dos") [Task 7c, 2026-12-06].
- ~~Task 7 (BOM and KiCad libraries): verify the Molex 201267-0005 flat bottom and flush edge from Molex's drawing (fallback 217179-0001).~~
  Closed [Task 7b, 2026-12-06]: flat bottom passes as trimmable flush (assembly step in §9), mating face 0.18 mm proud at Molex's
  recommended edge position. The fallback is not needed. **Edge position decided [user, 2026-12-06]: Molex's recommended
  position**, with the drawing's PCB edge (F.Fab on the KiCad footprint) on the module edge; the 0.18 mm inboard alternative is not
  used. At the far end of a ±0.2 mm edge-cut tolerance the face is at most 0.02 mm behind the cut edge [analysis]. Molex's drawing is
  committed [user, 2026-12-06]. See `2026-12-05-mcu-usb-c-parts.md` §0.
- Bench: the mandatory IEC 61000-4-2 ESD test, the 125 °C oven soak, the USB hot-plug and OVP re-enable test and the soft-start
  check (§9). A no-VBUS PGOOD/FLT check is recommended, not mandatory, and awaits the owner **[proposed]** (§9).
- ~~Search for a 150 °C 32.768 kHz crystal or an AEC-Q100 MEMS 32 kHz oscillator (§5, D5).~~ Finished: none found, so the ABS07AIG
  stays (§5, §9). **[crystal change, 2026-12-11]:** Y2 is now the Micro Crystal CM7V-T1A, with the same +125 °C rating (§5).
- **Open check (D5):** does LSEDRV = 11 stay within the ABS07AIG's 0.5 µW drive-level maximum? Verify before firmware uses drive
  level 11 ~~when hot~~ (`2026-12-05-mcu-crystal-research.md`, firmware notes) [Final review fix, 2026-12-06]. It is owner to-do 5 in §9.
  **Analysed [analysis, 2026-12-11]:** published figures do not settle it. It is now a bench measurement with a pass limit, and
  the change "when hot" meets a conflict between two ST documents (§5, D5; §9, to-do 5).
  **Ruled [user, 2026-12-11]:** one LSEDRV setting for all temperatures, written before the LSE starts: 10 until the measurement
  passes at 11, cold and hot (§5, D5). The measurement is still open.
  **[crystal change, 2026-12-11]:** the crystal is now the CM7V-T1A, with a 1.0 µW maximum. The pass limit is 3.02 V peak to
  peak, where it was 2.04 V (§9, to-do 5). The measurement is still open.
- Circuit-blocks §6.6 decided **[user, 2026-12-06]**: one ESD diode each on NRST and BOOT0, at the buttons. **Part decided [user,
  2026-12-06, D7 (b)]: ESDA6V1LY on both, D5 on NRST and D6 on BOOT0**, so the BOOT0 hole is limited to 0–5 V (§8 BOOT0 note, §9).
  The BOM carries option (b) in one row [Task 7c, 2026-12-06]; option (a), ESDA14V2LY on BOOT0, is the record (circuit-blocks §6.6).
- ~~Spec amendments~~ approved by the owner 2026-12-05 and made in `spec/README.md` (Part 1 §3, Part 2 §1, §5).
- ~~Deferred layout items the KiCad plan owned~~ **Closed [KiCad plan Task 12, 2026-12-09]**, each by the task named
  (`docs/superpowers/plans/2026-12-06-mcu-kicad-schematic-layout.md`):
  - the Datasheet-field check: `check_netlist.py`'s `datasheet links` check (Task 2);
  - the module-holes footprint: the missing-courtyard flag `allow_missing_courtyard` (Task 6), and its exclusion from the BOM
    and the position files (Task 7), checked against `BOM.csv` and `PickAndPlace.csv` by `check_outputs.py` (Task 12);
  - the thermal vias under U5: TI's pattern, covered on the bottom [user, 2026-12-06, KiCad plan question 3]; footprint
    (Task 6) and the order notes in `kicad/fabrication-notes.md` (Task 10);
  - the J1 shell-leg method: the assembler solders them as through-hole legs and trims them flush, the owner as the fallback
    [user, 2026-12-06, KiCad plan question 4]; the order notes (Task 10);
  - the rail silkscreen word: "RAIL GND" (§9; footprint generator, Task 6; on two lines, Task 8);
  - the J1 shell termination: straight to module ground [user, 2026-12-06, KiCad plan question 1]; the connection table
    (Task 4), and on the board the DRC with schematic parity passes (Task 10);
  - the designator table: `2026-12-06-mcu-designator-table.md` (Task 5);
  - the 3V3-hole bus rise figure and the inner-pad note: recomputed from the built board in `kicad/fabrication-notes.md`
    "As-built figures" (Task 9); inner-layer pads kept (Task 6), in the order notes (Task 10);
  - the ground-leg MOSFET copper: separate tracks and vias (Task 9) and an L1 fill keep-out round each MOSFET's ground
    copper (Task 10) (§9).
  The bench tests and the owner to-dos in §9 stay open.

## 8. Pin map **[user, 2026-12-06]**

The owner approved the pin map and the 4-layer, 1 oz stack-up on 2026-12-06. The placement sketch below stays a sketch.

The pins are assigned from DS13311 Rev 5 alone, with no CubeMX:
- Table 8 for the LQFP144 pin numbers, the I/O structures and the additional functions;
- Table 9 for the alternate functions and their AF numbers.

The KiCad symbol and footprint pin numbers follow this table.

**Conventions.**
- Coordinates are those of `mcu-footprint/fit-test.scad`. The origin is the module center. x runs across the
  breadboards and y runs along the rail.
- **L** is the −x side and **R** the +x side, seen from the top. Outer rows sit at x = ±26.67 mm and inner rows at
  ±24.13 mm (§2).
- Position 1 is at the −y end: the "in line" rail end, opposite the USB-C. y = (position − 14.5) × 2.54 mm.
- **MCU orientation [user, 2026-12-06]:** pin 1 toward the (−x, +y) corner, as the pin-1 dot in `fit-test.scad`. With
  that orientation:
  - the package's left edge (pins 1–36) faces the L rows;
  - the bottom edge (37–72) faces position 1;
  - the right edge (73–108) faces the R rows;
  - the top edge (109–144) faces the USB-C end.

  So PA11/PA12 (pins 100/101) sit at the +y end of the right edge, the corner nearest the USB-C. BOOT0 (135) is
  on the top edge, near the buttons. VREF+ (35) and most ADC pins sit at the (−x, −y) corner.
- **MCU position [user, 2026-12-07, KiCad plan Task 8]: centre at (+2.54, −10.16)**, one pitch toward +x and four
  toward −y (`fit-test.scad` `mcu_center_x`, `mcu_center_y`). The owner first chose "about 5 mm" toward −y (two
  pitches). The packed board then needed a third (below), and the owner, looking at the draft: "There is plenty of
  room to shift the MCU down and to the right". One pitch right is the most the 3V3-hole bus allows: it needs 5.5 mm on
  L3 between the pour's right edge (x ≈ 13 + 2.54) and the R inner row's pads (x 23.28).
  - **Why.** Task 8 measured the +y end before placing anything. The 41 power-group parts have 548 mm² of courtyard there.
    With the MCU centred, the area left to them after the buttons, the rail holes and the two corridors was 642 mm², and
    that is with the buttons allowed inside the power area. That is 85 % fill, and it leaves 94 mm² of L1 for every route,
    the spacing between parts and the ORed-node copper. The estimate under "The +y end is the second tight spot" below
    ("600–800 mm²", not measured) was too high.
  - **What the move gives.** Each millimetre adds about 38 mm² at the +y end. At −5.08 the power group has about
    833 mm² for its 548 mm² of courtyard, about 66 % fill. That estimate left out the module's own silkscreen labels at
    the +y end ("VIN", "half pitch", "RAIL GND"), which no part may cover: about 70 mm², so about 72 %, and at −5.08 the
    packed placement could not find room for the USB ideal-diode pair. The third pitch adds about 96 mm² and the
    power group then packs, back near 66 %. The −y end below the MCU was empty, so nothing there is lost; the fourth
    pitch spends more of it. The pitch to the right gives the crowded left edge 2.54 mm more width. The owner's choice also lets the buttons sit inside the power
    area, as this section's sketch already had them, with the regulator "above the buttons". The MCU also sits 5 mm
    farther from the power group (power path doc §3.7, constraint 1).
  - **What moves with it.** Every coordinate tied to the MCU moves by +2.54 mm in x and −10.16 mm in y:
    - the pin positions given in this section;
    - the "Where the parts go" table, which is read relative to the MCU centre;
    - the left-edge corridor;
    - the 3V3 pour extent (±13 mm about the MCU centre), the via ring and the NRST notch.

    The holes, the rail groups, the USB-C, the buttons and the +y-end corridors stay where they are. Whole pitches keep
    each pin's offset to the hole grid, so every escape through a row gap described here is unchanged.
  - **Route sketches re-checked at the new position [analysis].** Each sketch keeps its layer and its gaps. Only the
    lengths change, as follows:
    - the USB pair: about 47 mm instead of 37 mm, still fine for 12 Mbit/s;
    - BOOT0: about 20 mm on L1 instead of 10 mm;
    - the RESET branch and the VREF+ trace to L outer 15 (L inner 9 since M1, Task 10): about 10–13 mm longer each (the left-edge traces also gain
      the 2.54 mm to the right);
    - the top-edge fan-out to positions 24–28: about 10 mm longer;
    - the 3V3 neck: about 10 mm longer. It carries about 0.27 A and has no minimum length;
    - the USB_POWER_GOOD strip between the pour and the bus narrows from about 4 mm to about 2 mm, still room for
      its one trace.

    The 3V3-hole bus, the USB_POWER_GOOD route and the other protection-chip routes are drawn against the holes, so they
    do not change.

### Board view

GND is in bold. **(TT)** marks a pin that takes at most 4.0 V (see "5 V" below). The outer rows are the breadboard
pins; the inner rows are the sockets above the channel.

| Position | y (mm) | L outer | L inner | R inner | R outer |
|---|---|---|---|---|---|
| 1 | −34.29 | PB1 | PE10 | PE15 | PE11 |
| 2 | −31.75 | PB0 (TT) | PE9 (TT) | PB14 | PE12 |
| 3 | −29.21 | PC5 (TT) | PE8 (TT) | PB15 | PE13 |
| 4 | −26.67 | PC4 (TT) | PE7 (TT) | PD8 | PE14 |
| 5 | −24.13 | **GND** | PF15 | PD9 | PB10 |
| 6 | −21.59 | PA7 (TT) | PF14 | PD10 | PB11 |
| 7 | −19.05 | PA6 | PF11 | PD11 | PB12 |
| 8 | −16.51 | PA5 (TT) | PB2 | PD12 | PB13 |
| 9 | −13.97 | PA4 (TT) | VREF+ | PD13 | **GND** |
| 10 | −11.43 | PA3 | **GND** | USB_POWER_GOOD | PC9 |
| 11 | −8.89 | PA2 | PC3_C (TT) | PD14 | PA8 |
| 12 | −6.35 | PA1 | PC2_C (TT) | PD15 | PA9 |
| 13 | −3.81 | PA0 | PC1 | PG6 | PA10 |
| 14 | −1.27 | **GND** | PC0 | PG7 | PA11 |
| 15 | 1.27 | PF9 | PF10 | PG8 | PA12 |
| 16 | 3.81 | PF7 | PF8 | PC6 | **GND** |
| 17 | 6.35 | PF6 | PC13 | PC7 | 3V3 |
| 18 | 8.89 | VBAT | PE6 | PC8 | PA13 |
| 19 | 11.43 | PE5 | 3V3_POWER_GOOD | USB_FAULT | PA14 |
| 20 | 13.97 | **GND** | PE4 | PD2 | NRST |
| 21 | 16.51 | PE2 | PE3 | PD3 | PB3 |
| 22 | 19.05 | PE1 | PB5 | PD4 | PA15 |
| 23 | 21.59 | PE0 | PB4 | PD5 | PC10 |
| 24 | 24.13 | PB9 | PG14 | PD6 | PC11 |
| 25 | 26.67 | PB8 | PG13 | PD7 | PC12 |
| 26 | 29.21 | BOOT0 | PG12 | PG9 | **GND** |
| 27 | 31.75 | PB7 | PG11 | PG10 | PD0 |
| 28 | 34.29 | PB6 | USB_LOW_CURRENT_MODE | USB_CURRENT_MONITOR | PD1 |

### Pin map table

One row per hole. The Functions column lists only the functions this map intends the pin for; every pin has
more.

| Side | Row | Position | x (mm) | y (mm) | Signal | LQFP144 pin | I/O structure | Functions (AFn: DS13311 Table 9; no AF: Table 8 additional function) | Note |
|---|---|---|---|---|---|---|---|---|---|
| L | outer | 1 | −26.67 | −34.29 | PB1 | 50 | FT_ha | ADC12_INP5, TIM3_CH4 (AF2), TIM1_CH3N (AF1) |  |
| L | outer | 2 | −26.67 | −31.75 | PB0 | 49 | TT_ha | ADC12_INP9, TIM3_CH3 (AF2), OPAMP1_VINP |  |
| L | outer | 3 | −26.67 | −29.21 | PC5 | 48 | TT_ha | ADC12_INP8, ADC12_INN4 |  |
| L | outer | 4 | −26.67 | −26.67 | PC4 | 47 | TT_ha | ADC12_INP4 |  |
| L | outer | 5 | −26.67 | −24.13 | GND | — | — | — | analog group ground |
| L | outer | 6 | −26.67 | −21.59 | PA7 | 46 | TT_ha | SPI1_MOSI (AF5), ADC12_INP7, TIM3_CH2 (AF2) | bootloader SPI1 |
| L | outer | 7 | −26.67 | −19.05 | PA6 | 45 | FT_ha | SPI1_MISO (AF5), ADC12_INP3, TIM3_CH1 (AF2) | bootloader SPI1 |
| L | outer | 8 | −26.67 | −16.51 | PA5 | 44 | TT_ha | SPI1_SCK (AF5), DAC1_OUT2, ADC12_INP19 | bootloader SPI1 |
| L | outer | 9 | −26.67 | −13.97 | PA4 | 43 | TT_ha | SPI1_NSS (AF5), DAC1_OUT1, ADC12_INP18 | bootloader SPI1 |
| L | outer | 10 | −26.67 | −11.43 | PA3 | 40 | FT_ha | USART2_RX (AF7), ADC12_INP15, TIM2_CH4 (AF1) | bootloader USART2 |
| L | outer | 11 | −26.67 | −8.89 | PA2 | 39 | FT_ha | USART2_TX (AF7), ADC12_INP14, TIM2_CH3 (AF1) | bootloader USART2 |
| L | outer | 12 | −26.67 | −6.35 | PA1 | 38 | FT_ha | ADC1_INP17, TIM2_CH2 (AF1), UART4_RX (AF8) |  |
| L | outer | 13 | −26.67 | −3.81 | PA0 | 37 | FT_ha | ADC1_INP16, WKUP1, TIM2_CH1 (AF1), UART4_TX (AF8) |  |
| L | outer | 14 | −26.67 | −1.27 | GND | — | — | — | beside VREF+ |
| L | inner | 9 | −24.13 | −13.97 | VREF+ | 35 | — | — | ADC/DAC reference, 4.0 V max; 47 Ω from VDDA fitted (B8): remove it before driving an external reference, do not load |
| L | inner | 11 | −24.13 | −8.89 | PC3_C | 31 | TT_a | ADC3_INP1 | ADC3 direct input; digital functions of PC3 only through the analog switch, ≤ 1 mA |
| L | inner | 12 | −24.13 | −6.35 | PC2_C | 30 | TT_a | ADC3_INP0, ADC3_INN1 | ADC3 direct input; digital functions of PC2 only through the analog switch, ≤ 1 mA |
| L | inner | 13 | −24.13 | −3.81 | PC1 | 29 | FT_ha | ADC123_INP11, ADC123_INN10 |  |
| L | inner | 14 | −24.13 | −1.27 | PC0 | 28 | FT_ha | ADC123_INP10 |  |
| L | outer | 20 | −26.67 | 13.97 | GND | — | — | — | between the ADC holes and CAN 3 |
| L | outer | 16 | −26.67 | 3.81 | PF7 | 21 | FT_ha | FDCAN3_TX (AF2), UART7_TX (AF7), ADC3_INP3, SPI5_SCK (AF5) | CAN 3 |
| L | outer | 17 | −26.67 | 6.35 | PF6 | 20 | FT_ha | FDCAN3_RX (AF2), UART7_RX (AF7), ADC3_INP8, SPI5_NSS (AF5) | CAN 3 |
| L | inner | 17 | −24.13 | 6.35 | PC13 | 9 | FT | WKUP4, RTC_TS | low drive (±3 mA): suits a button input |
| L | outer | 24 | −26.67 | 24.13 | PB9 | 137 | FT_fh | I2C1_SDA (AF4), TIM4_CH4 (AF2) | bootloader I2C1 SDA |
| L | outer | 25 | −26.67 | 26.67 | PB8 | 136 | FT_fh | I2C1_SCL (AF4), TIM4_CH3 (AF2) |  |
| L | outer | 26 | −26.67 | 29.21 | BOOT0 | 135 | B | — | also the BOOT0 button; high at reset starts the ROM bootloader (B13); 0–5 V: the ESD diode D6 conducts above about 5.9 V (circuit-blocks B13, §6.6) **[user, 2026-12-06, D7]** |
| L | outer | 27 | −26.67 | 31.75 | PB7 | 134 | FT_fa | I2C1_SDA (AF4), TIM4_CH2 (AF2) |  |
| L | outer | 28 | −26.67 | 34.29 | PB6 | 133 | FT_fh | I2C1_SCL (AF4), TIM4_CH1 (AF2) | bootloader I2C1 SCL |
| L | inner | 1 | −24.13 | −34.29 | PE10 | 60 | FT_ha | TIM1_CH2N (AF1), UART7_CTS (AF7) |  |
| L | inner | 2 | −24.13 | −31.75 | PE9 | 59 | TT_ha | TIM1_CH1 (AF1) |  |
| L | inner | 3 | −24.13 | −29.21 | PE8 | 58 | TT_ha | UART7_TX (AF7), TIM1_CH1N (AF1) |  |
| L | inner | 4 | −24.13 | −26.67 | PE7 | 57 | TT_ha | UART7_RX (AF7), TIM1_ETR (AF1) |  |
| L | inner | 5 | −24.13 | −24.13 | PF15 | 54 | FT_fh | I2C4_SDA (AF4) |  |
| L | inner | 6 | −24.13 | −21.59 | PF14 | 53 | FT_fha | I2C4_SCL (AF4), ADC2_INP6 |  |
| L | inner | 7 | −24.13 | −19.05 | PF11 | 52 | FT_ha | ADC1_INP2, SPI5_MOSI (AF5) |  |
| L | inner | 8 | −24.13 | −16.51 | PB2 | 51 | FT_ha | RTC_OUT (AF0), SPI3_MOSI (AF7) |  |
| L | inner | 15 | −24.13 | 1.27 | PF10 | 24 | FT_ha | ADC3_INP6 |  |
| L | inner | 10 | −24.13 | −11.43 | GND | — | — | — |  |
| L | outer | 15 | −26.67 | 1.27 | PF9 | 23 | FT_ha | ADC3_INP2, SPI5_MOSI (AF5), TIM14_CH1 (AF9) |  |
| L | inner | 16 | −24.13 | 3.81 | PF8 | 22 | FT_ha | ADC3_INP7, SPI5_MISO (AF5), TIM13_CH1 (AF9) |  |
| L | outer | 18 | −26.67 | 8.89 | VBAT | 8 | — | — | backup supply, 4.0 V max; diode + resistor from VDD by default (B9) |
| L | inner | 18 | −24.13 | 8.89 | PE6 | 5 | FT_h | SPI4_MOSI (AF5), TIM15_CH2 (AF4) |  |
| L | outer | 19 | −26.67 | 11.43 | PE5 | 4 | FT_h | SPI4_MISO (AF5), TIM15_CH1 (AF4) |  |
| L | inner | 20 | −24.13 | 13.97 | PE4 | 3 | FT_h | SPI4_NSS (AF5), TIM15_CH1N (AF4) |  |
| L | inner | 21 | −24.13 | 16.51 | PE3 | 2 | FT_h | USART10_TX (AF11) |  |
| L | outer | 21 | −26.67 | 16.51 | PE2 | 1 | FT_h | SPI4_SCK (AF5), USART10_RX (AF4) |  |
| L | inner | 19 | −24.13 | 11.43 | 3V3_POWER_GOOD | U2 TPS62903-Q1 pin 1 (PG) | open drain, active high | — | high = 3.3 V rail in regulation (low below 88–96 % of the set point); needs a pull-up, at most 1 mA sink (≥ 4.7 kΩ to 3V3): the MCU's internal pull-up works; no ESD (decision 1) |
| L | outer | 22 | −26.67 | 19.05 | PE1 | 139 | FT_h | UART8_TX (AF8) |  |
| L | outer | 23 | −26.67 | 21.59 | PE0 | 138 | FT_h | UART8_RX (AF8) |  |
| L | inner | 22 | −24.13 | 19.05 | PB5 | 132 | FT_h | SPI3_MOSI (AF7), TIM3_CH2 (AF2) |  |
| L | inner | 23 | −24.13 | 21.59 | PB4 | 131 | FT_h | SPI3_MISO (AF6), TIM3_CH1 (AF2) | NJTRST after reset |
| L | inner | 24 | −24.13 | 24.13 | PG14 | 127 | FT_h | USART6_TX, SPI6_MOSI (AF5) |  |
| L | inner | 25 | −24.13 | 26.67 | PG13 | 126 | FT_h | SPI6_SCK (AF5), LPTIM1_OUT (AF1) |  |
| L | inner | 26 | −24.13 | 29.21 | PG12 | 125 | FT_h | SPI6_MISO (AF5), USART10_TX (AF4) |  |
| L | inner | 27 | −24.13 | 31.75 | PG11 | 124 | FT_h | USART10_RX (AF4), SPI1_SCK (AF5) |  |
| L | inner | 28 | −24.13 | 34.29 | USB_LOW_CURRENT_MODE | U5 TPS25940A-Q1 pin 1 (DEVSLP) | input, active high; 10 kΩ pull-down R19 | — | high cuts the USB current limit to 0.55–0.8 A: brown-out risk with a heavy 3V3-hole load; drive push-pull (an MCU pull-up cannot lift it past R19); R19 holds normal mode; no ESD (decision 1) |
| R | inner | 1 | 24.13 | −34.29 | PE15 | 65 | FT_h | TIM1_BKIN (AF1) |  |
| R | inner | 2 | 24.13 | −31.75 | PB14 | 74 | FT_h | SPI2_MISO (AF5), TIM12_CH1 (AF2) |  |
| R | inner | 3 | 24.13 | −29.21 | PB15 | 75 | FT_h | SPI2_MOSI (AF5), TIM12_CH2 (AF2) |  |
| R | inner | 4 | 24.13 | −26.67 | PD8 | 76 | FT_h | USART3_TX (AF7) | bootloader USART3, second option |
| R | inner | 5 | 24.13 | −24.13 | PD9 | 77 | FT_h | USART3_RX (AF7) | bootloader USART3, second option |
| R | inner | 6 | 24.13 | −21.59 | PD10 | 78 | FT_h | USART3_CK (AF7) |  |
| R | inner | 7 | 24.13 | −19.05 | PD11 | 81 | FT_h | I2C4_SMBA (AF4), LPTIM2_IN2 (AF3) |  |
| R | inner | 8 | 24.13 | −16.51 | PD12 | 82 | FT_fh | TIM4_CH1 (AF2), I2C4_SCL (AF4) |  |
| R | inner | 9 | 24.13 | −13.97 | PD13 | 83 | FT_fh | TIM4_CH2 (AF2), I2C4_SDA (AF4) |  |
| R | inner | 10 | 24.13 | −11.43 | USB_POWER_GOOD | U5 TPS25940A-Q1 pin 2 (PGOOD) | open drain, active high | — | high = USB power passing through the switch (PGTH tied to OUT); needs a pull-up: the MCU's internal pull-up works; reads high with no VBUS as well (notes on single pins); no ESD (decision 1) |
| R | inner | 11 | 24.13 | −8.89 | PD14 | 84 | FT_h | TIM4_CH3 (AF2), UART9_RX (AF11) |  |
| R | inner | 12 | 24.13 | −6.35 | PD15 | 85 | FT_h | TIM4_CH4 (AF2), UART9_TX (AF11) |  |
| R | inner | 13 | 24.13 | −3.81 | PG6 | 86 | FT_h | TIM17_BKIN (AF1) |  |
| R | inner | 14 | 24.13 | −1.27 | PG7 | 87 | FT_h | USART6_CK (AF7) |  |
| R | inner | 15 | 24.13 | 1.27 | PG8 | 88 | FT_h | SPI6_NSS (AF5), USART6_RTS (AF7) |  |
| R | inner | 16 | 24.13 | 3.81 | PC6 | 93 | FT_h | USART6_TX (AF7), TIM3_CH1 (AF2), TIM8_CH1 (AF3) |  |
| R | inner | 17 | 24.13 | 6.35 | PC7 | 94 | FT_h | USART6_RX (AF7), TIM3_CH2 (AF2), TIM8_CH2 (AF3) |  |
| R | inner | 18 | 24.13 | 8.89 | PC8 | 95 | FT_h | TIM3_CH3 (AF2), TIM8_CH3 (AF3), SDMMC1_D0 (AF12) |  |
| R | inner | 19 | 24.13 | 11.43 | USB_FAULT | U5 TPS25940A-Q1 pin 20 (FLT) | open drain, active low | — | low = USB fault: VBUS under- or overvoltage, reverse current or overtemperature; needs a pull-up: the MCU's internal pull-up works; no ESD (decision 1) |
| R | inner | 20 | 24.13 | 13.97 | PD2 | 114 | FT_h | UART5_RX (AF8), SDMMC1_CMD (AF12) |  |
| R | inner | 21 | 24.13 | 16.51 | PD3 | 115 | FT_h | USART2_CTS (AF7), SPI2_SCK (AF5) |  |
| R | inner | 22 | 24.13 | 19.05 | PD4 | 116 | FT_h | USART2_RTS (AF7) |  |
| R | inner | 23 | 24.13 | 21.59 | PD5 | 117 | FT_h | USART2_TX (AF7) |  |
| R | inner | 24 | 24.13 | 24.13 | PD6 | 120 | FT_h | USART2_RX (AF7), SPI3_MOSI (AF5) |  |
| R | inner | 25 | 24.13 | 26.67 | PD7 | 121 | FT_h | SPI1_MOSI (AF5), USART2_CK (AF7) |  |
| R | inner | 26 | 24.13 | 29.21 | PG9 | 122 | FT_h | FDCAN3_TX (AF2), SPI1_MISO (AF5), USART6_RX (AF7) |  |
| R | inner | 27 | 24.13 | 31.75 | PG10 | 123 | FT_h | FDCAN3_RX (AF2), SPI1_NSS (AF5) |  |
| R | inner | 28 | 24.13 | 34.29 | USB_CURRENT_MONITOR | U5 TPS25940A-Q1 pin 19 (IMON) | analog current output | — | 52.3 µA per A of VBUS current (47.78–57.23 µA/A); the reader fits a resistor to GND, for example 15.8 kΩ (notes on single pins); no capacitor on the pin; no ESD (decision 1) |
| R | outer | 1 | 26.67 | −34.29 | PE11 | 61 | FT_ha | SPI4_NSS (AF5), TIM1_CH2 (AF1) | bootloader SPI4 |
| R | outer | 2 | 26.67 | −31.75 | PE12 | 62 | FT_h | SPI4_SCK (AF5), TIM1_CH3N (AF1) | bootloader SPI4 |
| R | outer | 3 | 26.67 | −29.21 | PE13 | 63 | FT_h | SPI4_MISO (AF5), TIM1_CH3 (AF1) | bootloader SPI4 |
| R | outer | 4 | 26.67 | −26.67 | PE14 | 64 | FT_h | SPI4_MOSI (AF5), TIM1_CH4 (AF1) | bootloader SPI4 |
| R | outer | 5 | 26.67 | −24.13 | PB10 | 66 | FT_fh | USART3_TX (AF7), I2C2_SCL (AF4), TIM2_CH3 (AF1) | bootloader USART3 |
| R | outer | 6 | 26.67 | −21.59 | PB11 | 67 | FT_f | USART3_RX (AF7), I2C2_SDA (AF4), TIM2_CH4 (AF1) | bootloader USART3 |
| R | outer | 7 | 26.67 | −19.05 | PB12 | 72 | FT_h | FDCAN2_RX (AF9) | CAN 2 |
| R | outer | 8 | 26.67 | −16.51 | PB13 | 73 | FT_h | FDCAN2_TX (AF9) | CAN 2 |
| R | outer | 9 | 26.67 | −13.97 | GND | — | — | — | beside CAN 2 |
| R | outer | 10 | 26.67 | −11.43 | PC9 | 96 | FT_fh | I2C3_SDA (AF4), MCO2 (AF0), TIM3_CH4 (AF2) | bootloader I2C3 SDA |
| R | outer | 11 | 26.67 | −8.89 | PA8 | 97 | FT_fh | I2C3_SCL (AF4), MCO1 (AF0), TIM1_CH1 (AF1) | bootloader I2C3 SCL |
| R | outer | 12 | 26.67 | −6.35 | PA9 | 98 | FT_u | USART1_TX (AF7) | bootloader USART1 |
| R | outer | 13 | 26.67 | −3.81 | PA10 | 99 | FT_u | USART1_RX (AF7) | bootloader USART1 |
| R | outer | 14 | 26.67 | −1.27 | PA11 | 100 | FT_u | OTG_HS_DM | USB D−, full speed (12 Mbit/s); also wired to the USB-C: keep its breadboard strip empty when using USB |
| R | outer | 15 | 26.67 | 1.27 | PA12 | 101 | FT_u | OTG_HS_DP | USB D+, full speed (12 Mbit/s); also wired to the USB-C: keep its breadboard strip empty when using USB |
| R | outer | 16 | 26.67 | 3.81 | GND | — | — | — | debug cluster; beside USB |
| R | outer | 17 | 26.67 | 6.35 | 3V3 | — | — | — | debug cluster (probe VTref); regulator output, 500 mA for external parts up to Ta 120 °C; derated above, published as 225 mA at 125 °C until the oven soak **[user, 2026-12-06, D1]** |
| R | outer | 18 | 26.67 | 8.89 | PA13 | 102 | FT | SWDIO (AF0) | debug cluster |
| R | outer | 19 | 26.67 | 11.43 | PA14 | 107 | FT | SWCLK (AF0) | debug cluster |
| R | outer | 20 | 26.67 | 13.97 | NRST | 27 | RST | — | debug cluster; also the RESET button; drive open-drain only (B12); 4.0 V max |
| R | outer | 21 | 26.67 | 16.51 | PB3 | 130 | FT_h | TRACESWO (AF0) | debug cluster (SWO) |
| R | outer | 22 | 26.67 | 19.05 | PA15 | 108 | FT | SPI3_NSS (AF6), TIM2_CH1 (AF1) | bootloader SPI3 |
| R | outer | 23 | 26.67 | 21.59 | PC10 | 109 | FT_fh | SPI3_SCK (AF6), UART4_TX (AF8) | bootloader SPI3 |
| R | outer | 24 | 26.67 | 24.13 | PC11 | 110 | FT_fh | SPI3_MISO (AF6), UART4_RX (AF8) | bootloader SPI3 |
| R | outer | 25 | 26.67 | 26.67 | PC12 | 111 | FT_h | SPI3_MOSI (AF6), UART5_TX (AF8) | bootloader SPI3 |
| R | outer | 26 | 26.67 | 29.21 | GND | — | — | — | beside the CAN pins |
| R | outer | 27 | 26.67 | 31.75 | PD0 | 112 | FT_h | FDCAN1_RX (AF9) | CAN 1, ROM bootloader CAN |
| R | outer | 28 | 26.67 | 34.29 | PD1 | 113 | FT_h | FDCAN1_TX (AF9) | CAN 1, ROM bootloader CAN |

### Rationale

**Outer rows.** The outer rows hold 56 holes: 50 signals and 6 GND. They carry:
- all three FDCAN peripherals;
- the debug set and BOOT0;
- USB D−/D+;
- every ROM-bootloader interface, on the pins DS13311 Table 8 marks "(boot)" (pp. 68–91; AN2606 Table 143
  agrees): USART1, USART2, USART3 (PB10/PB11), FDCAN1, USB, I2C1 (PB6/PB9), I2C3 (PA8/PC9), SPI1, SPI3 and SPI4.
  USART3's second option (PD8/PD9) is on an inner row; the bootloader needs one. The script derives the
  "(boot)" pins from Table 8 itself and fails if any interface has no option wholly on the outer rows;
- the analog group.

The outer-row SPI and I2C are the bootloader's own: SPI1 on PA4–PA7, I2C1 on PB6/PB9 and I2C3 on PA8/PC9. PB7
and PB8 sit beside I2C1, so I2C1 also works on PB6/PB7 or PB8/PB9.

**The 13 outer-row interfaces share no pin.** They are FDCAN1–3, USART1–3, SWD+SWO, SPI1, SPI3, SPI4, I2C1, I2C3
and USB, and the script checks this. SWO takes PB3, so SPI3 uses PC10 for SCK, not its other SCK pin PB3.
UART7 is not one of them: FDCAN3 now uses its outer pair PF7/PF6 (cost table below). UART7 still reaches outer
holes on PF7/PF6 (AF7) when FDCAN3 is unused, or on PA15/PA8 (AF11) when SPI3_NSS and I2C3_SCL are unused, and
inner holes on PE8/PE7 (L inner 3/4, AF7).

**Debug cluster (R outer 16–21).** The holes read GND, 3V3, SWDIO, SWCLK, NRST, SWO. A probe needs six adjacent
holes, including VTref (3V3) and the reset line for connect-under-reset. NRST comes before SWO because their
routes under the package arrive in that order (placement sketch). NRST is a slow net with 100 nF at its pin, so
its long route from pin 27 costs nothing electrically. BOOT0 stays on L outer 26, near its pin and the BOOT0
button. A UART-flashing adapter that drives both reset and boot select therefore reaches both sides.

The debug set (ruling R14) and the rule that every ROM-bootloader interface sits on an outer row with no
cross-board trace (ruling R15) together need two R outer holes that the round-0 map gave to I2C3 or FDCAN3. The
options and what they cost:

| Option | What moves | Cost |
|---|---|---|
| **Chosen** | FDCAN3 moves from PG9/PG10 to PF7/PF6 (AF2, Table 9), whose holes already sit on the L outer row level with their pins (now L outer 21–22, after the GND moved to 20, below; **L outer 16–17 since M1 [Task 10, 2026-12-08]**, see "Left row, M1"). PG9/PG10 drop to R inner 26–27, after PD7. I2C3 (PA8/PC9) stays on R outer 10–11, beside its pins. PE9/PE10, the R inner pins nearest the package center, cross to L inner 1–2 (round 1) | No row loses package order, the change adds no cross-board trace (NRST and PB3 still cross, as in round 1), and every ROM-bootloader interface has its pins on an outer row, with **no R15 exception**. USART3's second option (PD8/PD9) stays on R inner; the bootloader needs one USART3 option. Costs: UART7 loses its own outer pair (it shares PF7/PF6 with FDCAN3; alternatives above). FDCAN3 leaves the CAN cluster, so a carrier using all three CAN wires both sides. CAN 3 sits beside the analog group: GND at L outer 20 now separates FDCAN3_TX (21) from PC0 (ADC, 19), but both CAN lines toggle with all bus traffic and couple into nearby ADC wiring, as SPI1_SCK does (see "Analog group"). ADC3_INP3/INP8 on those pins are unusable while FDCAN3 runs. Moving that GND from L outer 23 to 20 (round 3) adds 3 crossings on L and leaves I2C1 SDA (PB9, 24) four holes from its nearest GND |
| Round-1 map | I2C3 on R inner 20–21; FDCAN3 on PG9/PG10 (R outer 27–28); UART7 on PF7/PF6 | Keeps the five-hole FDCAN1+FDCAN3 cluster and a fourth outer UART, but puts I2C3, a ROM-bootloader interface (AN2606 Table 143; Table 8 marks `I2C3_SCL(boot)` and `I2C3_SDA(boot)`, p. 82), on an inner row. Ruled out by R15 |
| R14's anticipated option | I2C3 crosses to the L outer PF7/PF6 holes; UART7 goes back to L inner | Two traces from the right edge cross the whole board on an inner layer. R15 accepts that only as a listed exception |

**CAN.** Each pair sits side by side in one row, in package order.
- **FDCAN1** stays on PD0/PD1, the ROM bootloader's CAN pins (AF9). R outer 27–28, with GND at 26.
- **FDCAN2** is on PB12/PB13 (AF9). R outer 7–8, with GND at 9. The other LQFP144 option is PB5/PB6. PB6 is the
  bootloader's I2C1 SCL and PB5 is a SPI1/SPI3 MOSI pin, so PB5/PB6 would take pins from other outer-row
  interfaces. PB12/PB13 take nothing another outer-row interface needs.
- **FDCAN3** is on PF7/PF6 (AF2). L outer 16–17 (M1, Task 10; before it 21–22), in package order: TX (PF7), then RX
  (PF6), with PF9 at 15 and GND at L outer 14 below them (before M1, GND sat directly below at 20). Every GPIO is broken out, so no option takes a pin away; what an option costs is a shared
  function or an outer-row slot:

  | FDCAN3 pins | Cost |
  |---|---|
  | **PF7/PF6 (chosen)** | Shares the pins with UART7 (AF7), SPI5_SCK/NSS (AF5) and ADC3_INP3/INP8; sits beside the analog group |
  | PG9/PG10 | Needs two R outer holes. R outer holds only bootloader, CAN and debug holes, so I2C3 would leave the outer row (R15) |
  | PD12/PD13 | The same R outer squeeze (R15), plus I2C4 on those pins and TIM4_CH1/CH2, the only TIM4 encoder pair not shared with I2C1 |

- A carrier with transceivers reaches each CAN pair and a ground in three holes on R (FDCAN1, FDCAN2), and in
  four on L (GND, PF9, FDCAN3_TX, FDCAN3_RX at L outer 14–17; three before M1).

**Analog group (L outer 1–13 and L inner 8–16, since M1 [Task 10, 2026-12-08]).** The ADC-capable pins of the
bottom edge stay on L outer 1–13 in package order: PB1, PB0, PC5, PC4, PA7–PA0, with GND at 5 and 14. The left edge's
ADC pins moved to the L inner row with VREF+: VREF+ at L inner 9, GND at 10, then PC3_C, PC2_C, PC1, PC0 at 11–14, PF10
at 15 and PF8 at 16; PF9 is on L outer 15. PF7/PF6 at L outer 16–17 are ADC3 inputs too, but the proposed use gives
them to FDCAN3. Before M1 the group was L outer 1–19 around VREF+ at L outer 15, with PF8–PF10 on L inner 9–12.

USART2 (PA2/PA3) and SPI1 (PA4–PA7) sit inside the group, because the ADC-capable pins are also those
interfaces' pins. SPI1_SCK (L outer 8, one position from VREF+ at L inner 9), and FDCAN3 (L outer 16–17) beside PF9
and PF10 (ADC3, 15) and two positions from PC0 (14), will couple into nearby ADC wiring on a breadboard. A user doing precise analog work should keep SPI1
and FDCAN3 quiet, or use SPI3/SPI4 and FDCAN1/FDCAN2.

**USB (R outer 14–15).** PA11/PA12 sit beside GND at 16. The pair is the on-chip **full-speed** PHY,
12 Mbit/s; high speed would need an external ULPI PHY (DS13311 §3, p. 53: "Internal FS OTG PHY support"). The
holes are a stub on the pair, which also runs to the USB-C (footprint doc §3; route in the placement sketch).
The stub is about 17 mm in a straight line, from the leads at (11, 4.75/5.25) to the holes at
(26.67, −1.27/+1.27). That is short for full-speed edges. The larger hazard is the breadboard strip under each
hole, so keep both strips empty when using the USB-C.

**Sides.** Each side has 50 MCU-side signals (with the five protection-chip holes, L has 52 and R 53). The left package edge
carries only 17 of them and the right edge 26, so
the splits of the bottom and top edges sit off center. The bottom edge splits between pins 60 and 61, and the
top edge between 123 and 124. So L takes PE7–PE10 and PG11–PG13 from the +x half. The two exceptions are NRST
(left edge, on R) and PB3 (top edge, on R); both run under the package body on L4 (placement sketch).

**GND [user, 2026-12-06, item 9].** Seven: three per outer row, at 5/14/20 (L) and 9/16/26 (R), and L inner 10, beside
VREF+ (9) and PC3_C (11) since M1 (before it, beside the ADC3 pins PF8–PF10). The inner rows' other five grounds (L inner 19 and 28, R inner 10, 19 and 28) now carry the protection-chip signals
(notes on single pins). Position 10 is kept as GND on L rather than R **[analysis, Task 7c: the owner left the exact hole to
placement]**: the USB-C, the TPS25940A-Q1 and the 3V3-hole bus are on +x,
so R inner 10 is the nearer hole for the switch's PGOOD, and L inner 10 keeps the ADC pins' ground. Per row: no outer row has more
than 9 signal holes between grounds or ends (L outer 8, R outer 9). The inner rows have long runs (L inner 18 after GND 10; R inner
has no GND), so a carrier using inner-row signals takes its ground from the nearest outer-row GND hole.

**Left row, M1 [Task 10, 2026-12-08; owner: "A, pre-approved if it routes"].** The left pad row faces the column of
at-pin capacitors 0.23 mm from the pad toes, so each left-row signal leaves inward: on L1 under the package body to a
via, then on L4 to its hole. With the earlier map those L4 traces had to cross each other (outer-row VREF+, PC3_C…PC0,
PF7, PF6 and PC13 against inner-row PF8–PF10, VBAT and PE2–PE6), and no Freerouting screen routed them all. M1 moves 19
signals so that the holes follow the order in which the traces leave the package, and no two of them cross:
- PE2–PE6 and PC13 run north-west through a band north of the VCORE feed, to L outer 19–21 and L inner 17–21;
- PF6, PF7 and PF8 pass between the left row's supply vias; PF6 and PF7 reach L outer 16–17 through the L inner 16/17 gap;
- PF9, PF10 and PC0–PC3_C run south of the feed, then up beside the L inner row; PF9 passes the L inner 15/16 gap to
  L outer 15. PC3_C used to climb to L inner 11 on L1. Since the SMPS parts were placed again **[user, 2026-12-10,
  choice (c)]** it reaches its hole on L4 like the others: C25's GND pad took the L1 strip beside the hole row;
- VREF+ keeps its guarded L1 corridor and ends at L inner 9; VBAT runs on L1 to L outer 18.

| Signal | Before | M1 |
|---|---|---|
| VREF+ | L outer 15 | L inner 9 |
| PC3_C | L outer 16 | L inner 11 |
| PC2_C | L outer 17 | L inner 12 |
| PC1 | L outer 18 | L inner 13 |
| PC0 | L outer 19 | L inner 14 |
| PF7 | L outer 21 | L outer 16 |
| PF6 | L outer 22 | L outer 17 |
| PC13 | L outer 23 | L inner 17 |
| PF10 | L inner 9 | L inner 15 |
| PF9 | L inner 11 | L outer 15 |
| PF8 | L inner 12 | L inner 16 |
| VBAT | L inner 13 | L outer 18 |
| PE6 | L inner 14 | L inner 18 |
| PE5 | L inner 15 | L outer 19 |
| PE4 | L inner 16 | L inner 20 |
| PE3 | L inner 17 | L inner 21 |
| PE2 | L inner 18 | L outer 21 |
| PE1 | L inner 20 | L outer 22 |
| PE0 | L inner 21 | L outer 23 |

Costs: VREF+ and the left edge's ADC pins (PC0–PC3_C, PF8, PF10) are inner-row sockets, not breadboard pins; FDCAN3's
nearest GND is L outer 14, two holes below TX, not adjacent; PE0, PE1, PE2, PE5, VBAT and PF9 gain outer-row pins, and
PC13, PC0–PC3_C lose theirs. Every ROM-bootloader interface stays on the outer rows, and check_pinmap passes (Verification).

### 5 V

Each hole's I/O structure (Table 8) is in the table. DS13311 Table 10 (p. 114) sets the input limits:
- **FT pins** take up to Min(VDD, VDDA, VDD33USB, VBAT) + 4.0 V, applied to the supplies of that pin's I/O
  structure (note 3). So they take 5 V **only while the module is powered**; unpowered, the limit is 4.0 V.
  To sustain more than 4 V, the pin's internal pull-up/pull-down must be off (note 4).
- **TT pins** take 4.0 V maximum, powered or not.
- **NRST** (RST) and the supply pins **VREF+** and **VBAT** take 4.0 V maximum. **BOOT0** (B) takes 0–9 V at the pin, but the
  BOOT0 hole is limited to 0–5 V by its ESD diode D6 (circuit-blocks B13, §6.6) **[user, 2026-12-06, D7]**.
- The five protection-chip holes are not MCU pins; their limits come from the TPS25940-Q1 and TPS62903-Q1 sheets (notes on
  single pins).
- FT pins drive only 3.3 V levels.

The 11 TT holes:
- L outer: PB0 (position 2), PC5 (3), PC4 (4), PA7 (6), PA5 (8), PA4 (9);
- L inner: PE9 (position 2), PE8 (3), PE7 (4), PC3_C (11), PC2_C (12) (L outer 16–17 before M1).

**Three of the four bootloader SPI1 pins (PA4, PA5, PA7) are TT.** For a 5 V SPI part, use SPI3 (R outer 22–25)
or SPI4 (R outer 1–4); all their pins are FT.

Every UART and CAN pin on the outer rows is FT: USART1–3 and FDCAN1–3. That covers 5 V logic and 5 V CAN
transceivers whose logic side is not set by a VIO pin. So no swap was needed for 5 V.

### Placement sketch [proposed]

This is a sketch, not a layout. It checks that the map can be routed, so that the hole numbers can lock before
the layout starts.

**Stack-up [user, 2026-12-06]: 4 layers, 1 oz copper on all four (was an assumption).**
- L1 holds the parts and the outer-row traces.
- L2 is solid GND.
- L3 is the 3V3 pour. No signal crosses it (see "3V3 pour"); NRST's RESET-button branch, the 3V3-hole bus and the
  five protection-chip signal routes run on L3 outside it. The backup diode's 3V3 feed joins the pour's left edge on
  L3 **[layout agent, 2026-12-10]** (see "3V3 pour").
- **Fab note: 1 oz copper on all four layers, inner layers included.** The 3V3-hole bus width below assumes it;
  at 0.5 oz inner copper that bus must be about twice as wide.
- L4 is the bottom: inner-row traces plus three routes under the package body (NRST, SWO, and the USB pair to
  the USB-C), no parts (flat bottom). L4 copper stays under soldermask, and a carrier should keep exposed copper
  out from under the module.
- In a common 4-layer build (thin L1–L2 and L3–L4 prepreg, thick core), L4's nearest plane is L3, not L2. Under
  the pour, L4 return current flows in the pour and through the decoupling capacitors; outside it, in L2 across
  the core. That is adequate for these GPIO and for full-speed USB, and is why nothing faster runs on L4.

Task 2 already assumes inner ground copper ("vias into the inner ground", power path doc §3.7, constraint 2).

**Why two signal layers are enough for the hole nets.** This argument covers the package-to-hole nets only. The
nets outside it are listed at the end.
- Each row is in package order. The script counts **0 inversions within any row**, leaving out NRST and PB3.
- So no two traces to the same row cross. Every crossing is between an outer-row trace and an inner-row trace.
  The script counts 111 such crossings on L and 86 on R. The longest set of mutually crossing traces is 2 on
  each side.
- Outer-row traces therefore run on L1 and inner-row traces on L4, each layer crossing-free. Each inner-row
  trace takes one via, placed in a staggered ring outside the package pads.
- The L1 traces pass the inner row through the gaps between its pads, one trace per gap. With 1.7 mm pads on
  the 2.54 mm pitch, each gap is 0.84 mm. 25 outer signals per side need at most 25 of the 27 gaps.
- Cheap swap taken (round 1): BOOT0 is back in package order, which removes 3 inversions on L.

**Routes under the package body (L4).** L4 has no trace inside the via ring. Three routes use that space: each
drops through a via inside the pad ring and leaves between two ring vias where no L4 trace leaves. Their order
around the package keeps them from crossing each other.
- **NRST** (the R-side exception): pin 27 on the left edge, out under the right edge between pins 96 and 99,
  then through the R inner row between positions 19 and 20, to R outer 20. R inner 19 (USB_FAULT, a GND hole before item 9)
  takes no L4 trace: its route arrives on L3 ("Nets outside the two-layer argument"). Pins 96–113 all go to
  R outer on L1, so no L4 trace leaves that stretch of the right edge.
- **SWO (PB3)** (the other exception): pin 130 on the top edge, out under the right edge just above NRST, through
  the same inner-row gap, then up between the two rows past R outer 20 to R outer 21. Two traces at 0.15/0.15 mm
  use 0.75 mm of the 0.84 mm gap. Relief if the fab rules are tighter: on L4, gap 18/19 (between PC8's trace into
  R inner 18 and R inner 19, whose USB_FAULT route is on L3) is also free, so NRST can take it alone and SWO keep gap 19/20. NRST leaves below SWO, so it takes the lower hole; that sets the cluster's
  NRST-then-SWO order. Routing PB3 here removes the 6 crossings it would make on L1 (with PA15, PC10–PC12, PD0 and PD1).
- **USB D−/D+ to the USB-C.** The stub from pins 100/101 to R outer 14/15 runs on L1. The run to the USB-C (x
  9.5–18.5, y 28.2–35.6) cannot:
  - on L1, the fan-out of pins 102–113 to R outer 18–28 (8 traces) lies between the pins and the connector,
    and the connector sits at the board edge, so the pair cannot go around;
  - on L4, the fan-out of pins 114–123 to R inner 20–27 does the same.

  So the pair drops through two vias inside the pad ring at pins 100/101, crosses under the body on L4 and
  leaves under the top edge at the 123/124 side split. There the R-side L4 fan-out turns toward +x and the L-side
  toward −x; the ring vias of pins 123 and 124 sit apart to open the channel. The pair runs up between the two
  fan-outs, turns toward +x below the rail group, and returns to L1 through two vias at the connector. The L4
  traces to R inner 25–27 pass below the connector contacts before rising to their holes, so they do not cross
  the pair. The run is about 37 mm, over the 3V3 pour and then L2: fine for 12 Mbit/s.
- **Nets outside the two-layer argument:** the buttons (BOOT0 runs about 10 mm on L1; NRST's RESET branch runs
  on L3, below), the power nets (VDD and VCAP decoupling at each pin on L1, the 3V3 pour and the 3V3-hole
  bus on L3, and VIN, VBUS and the power path at the +y end on L1), and the five protection-chip signals.
- **Protection-chip signal routes, all on L3 outside the pour [analysis; holes from user, 2026-12-06, item 9].** The five holes
  that replaced inner-row GND holes are fed from the power group at the +y end, so they add no L1 or L4 crossing. These are
  sketch routes; the layout confirms them.
  - **R inner 28, USB_CURRENT_MONITOR (IMON):** the hole nearest the TPS25940A-Q1 beside the USB-C, entered from inboard above
    the top of the 3V3-hole bus. IMON is the only analog output, so it gets the shortest run.
  - **R inner 19, USB_FAULT (FLT):** through the R inner gap 27/28 into the strip between the R inner and R outer rows, down that
    strip, and into the hole from outboard. The strip is free on L3 above the bus entry at positions 16–18 (the bus enters those
    gaps from inboard), so the L4 NRST/SWO routes and the 18/19 relief gap are untouched.
  - **R inner 10, USB_POWER_GOOD (PGOOD):** down the 4 mm strip between the pour's right edge (x ≈ 13) and the bus (x ≈ 17.5),
    then below the bus end (y < 3) outboard to the hole.
  - **L inner 28, USB_LOW_CURRENT_MODE (DEVSLP):** along the +y board end at y ≈ 34.5, above the rail group, to the hole. It
    cuts slightly into the L3 ORed-node area proposed below.
  - **L inner 19, 3V3_POWER_GOOD (TPS62903-Q1 PG):** from the regulator at the centre of the +y end, above the buttons, then down
    outboard of the RESET branch (x ≈ −20) and into the hole from inboard, so it does not cross the RESET branch.

**3V3 pour (L3).**
- **Extent:** the package and its decoupling capacitors, out to about ±13 mm, just past the via ring. Signal
  vias pass through it as clearance holes; no trace slots it.
- **Feed:** the regulator reaches the pour through one neck on L3, not a sheet. The neck enters the pour's top
  edge anywhere to the right of the RESET branch. It carries **only MCU current**: about 0.27 A worst case
  (power path doc §3.7 table, row with 0 A at the hole). About 1 mm wide is ample (under 1 °C rise, IPC-2221
  internal-layer formula); there is no minimum length (see "Capacitance").
- **3V3 hole (R outer 17): tapped on the regulator side of the neck [analysis].** A short or another supply on
  the hole makes the TPS62903 source its current limit, 4–5.5 A (power path doc §3.4; datasheet p. 6). It has no
  hiccup mode, so only thermal shutdown ends that. The bottom silkscreen and the README warn of the other supply
  (§9, "3V3 output note"). So the hole has its own path, sized for **5.5 A continuous**:
  - a bus on L3 from the regulator's output capacitor down the R side, between the pour's right edge (x ≈ 13)
    and the R inner row (x ≈ 23), clear of the USB pair's connector vias. It runs against the inner-row side
    (x ≈ 17.5–22.5), about 4 mm from the pour, and is not joined to the pour on L3. It is **≥ 5 mm wide**: the IPC-2221
    internal-layer formula gives about 23 °C rise at 5.5 A for 5 mm of 1 oz copper (8.2 mm for 10 °C; corrected from
    "about 20 °C" in KiCad plan Task 6, which sets the bus at 5.5 mm, 19.3 °C: `kicad/fabrication-notes.md`). L3 carries
    no other signal under the bus; the USB_POWER_GOOD route uses the 4 mm between the bus and the pour ("Nets outside the
    two-layer argument"). The strip is about 10 mm wide;
  - into the hole through the R inner row on L3, by both gaps beside R inner 17 (16/17 and 17/18) in parallel.
    Assumptions: the 1.4 mm holes of `fit-test.scad`, non-functional L3 pads removed, 0.25 mm from copper to an
    unconnected hole. Each gap then gives 2.54 − 1.4 − 2 × 0.25 ≈ 0.64 mm of copper over about 2 mm of length
    (about 0.54 mm if the pads stay, at 1.7 mm with 0.15 mm clearance). The two in parallel are about 0.8 mΩ at
    20 °C and 1.1 mΩ at 125 °C, so about 33 mW at 5.5 A, in a passage cooled by the wide bus on one side and the
    plated hole on the other.

  Hole load steps and shorts therefore stay off VDD, VDDA and VREF+.
- **Heat (constraint 3):** two L3 coppers now leave the power area (the five protection-chip routes are thin signal traces and
  carry no heat worth counting). The neck is the only one joined to the MCU
  area. The 3V3-hole bus is wide, but it runs about 4 mm outside the pour's right edge down to y ≈ 6 and ends at
  the hole and its breadboard or carrier pin. Heat in it reaches the MCU area only across that 4 mm through the
  board, which is weaker than a joined pour but not zero.
- **Capacitance (§3.6):** with the pour, the MCU's 3V3 capacitors join the regulator output: about 27 µF nominal
  (B1 6 µF, B3 14.7 µF, B10 5.8 µF) plus the 22 µF output capacitor, 49 µF nominal. That is below §3.6's
  100 µF effective limit even if every MCU capacitor counts as output capacitance (**update [inferred], after the owner's 2026-12-06 approval of the 10 µF consolidation:** the approved 10 µF
  consolidation raises these to about B1 11 µF, B3 20 µF and B10 12 µF, so about 44 µF, or about 66 µF nominal with the output capacitor;
  still below the limit. **Counted from the BOM [Final review fix, 2026-12-06]:** the whole 3V3 net, VDDA, VREF+ and VBAT included,
  carries **71.3 µF nominal, 55.8–82.7 µF effective** (`mcu-calculations/rail_3v3_capacitance.py`; the figure the passives and
  power-path docs cite), about 17 µF under the limit at the high end), so the neck does not need
  §3.6's ≥ 10 mΩ of trace. (Round 2 sized the neck at ≥ 20 mm for that. That length gives 10 mΩ only at 20 °C;
  at −40 °C it is about 7.5 mΩ, and holding 10 mΩ cold would need about 27 mm. The requirement is now dropped.)
- **NRST's RESET branch:** from NRST's via inside the pad ring, a stub of about 4 mm runs to the pour's left
  edge. That is a dead-end notch at y ≈ −4, far from the feed at the top edge. The branch then climbs outside
  the pour at x ≈ −14…−16 to the RESET button at (−16.5, 20), under L2 and clear of the neck.
- **Backup diode's feed [layout agent, 2026-12-10]:** the pour ends 4.6 mm right of the backup diode's 3V3 pad. A
  via between the diode's two lower pads takes the pad to L3. A 0.4 mm track runs 4.2 mm on L3 from the via straight
  into the pour's left edge, right of the RESET branch's climb. It carries only the backup supply's current. It is
  no second neck: it leaves the pour and ends at the diode. `kicad/fabrication-notes.md`, "As-built figures",
  gives the figures and the reason.

**Where the parts go (mm, relative to the MCU centre, which is at (+2.54, −10.16) in module coordinates (see "MCU position"); lead tips at x, y = ±11 from that centre).** The buttons are the exception: their positions are module coordinates, as in `fit-test.scad`.

| Part | Pins | Place | Note |
|---|---|---|---|
| LSE crystal + 2 caps | 10/11, left edge, y ≈ +4.25/+3.75 | x ≈ −14, y ≈ +5.5, above the SMPS | 32 kHz is the most noise-sensitive node. Keep it on the far side of the SMPS from VLXSMPS, with a GND guard ring and L2 solid under it |
| SMPS: 2.2 µH, 220 pF, input and output caps | 14–17, left edge, y ≈ +0.75…+2.25 | x ≈ −13…−17, y ≈ 0…+3.5 | The tight loop of circuit blocks B3–B6. Keep the switch node small |
| HSE crystal + 2 caps | 25/26, left edge, y ≈ −3.25/−3.75 | x ≈ −14, y ≈ −4.5 | GND guard; no L1 trace between the crystal and its pins |
| VDDA bead, VREF+ 47 Ω, 1 µF + 100 nF | 34–36, left edge, y ≈ −8 | x ≈ −13, y ≈ −9, at the (−x, −y) corner | The VREF+ trace to L outer 15 (L inner 9 since M1) runs up the L corridor outboard of the SMPS (x ≈ −20) over solid L2, with a GND guard. Its filter caps are at the pin |
| VBAT diode, resistor, caps | 8, left edge, y ≈ +5.25 | x ≈ −13, y ≈ +8.5, above the LSE | |
| RESET and BOOT0 buttons | NRST 27; BOOT0 135 at (−4.25, 11) | (−16.5, 20) and (−8.5, 20), as in `fit-test.scad` | BOOT0 runs about 20 mm on L1 (10 mm before the MCU moved to (+2.54, −10.16)). NRST's RESET branch runs on L3 outside the 3V3 pour. **KSC623J long axis along y:** the buttons are 8.0 mm apart and the J-bend land pattern is 8.6 mm long, so turned along x the two footprints overlap (`2026-12-05-mcu-button-parts.md` §2) [Final review fix, 2026-12-06] |
| Regulator and power path, Task 3 OVP | — | at the +y (USB-C, half-pitch) end, beside the rail group, as far from the MCU as possible (power path doc §3.7, constraint 1). The rail group fills y 27.94–33.02 and the board ends at 35.56 (`fit-test.scad`), so constraint 1's "past the rail group" cannot be literal | Keep a corridor on each side for the top-edge fan-out to positions 24–28: x ±19…±23, about 4 mm |
| VDD 100 nF ×13, VCAP 100 nF ×3 | all edges | at each pin | |

**The left-edge corridor is the tight spot.** The left edge carries both crystals, the SMPS, VDDA/VREF+ and VBAT.
- Those parts fill x ≈ −11…−17.
- That leaves x ≈ −17…−23 (6 mm) for the L1 traces climbing to L outer 15–23: VREF+, PC3_C…PC0, PF7, PF6, PC13.
  At 0.15/0.15 mm that is room for about 20 traces; 8 are needed.
- How those traces leave the package:
  - PF7/PF6 (y −1.25/−0.75) leave through the gap between the SMPS parts (y ≥ 0) and the HSE (y ≤ −3);
  - VREF+ and PC3_C…PC0 (y −8.25…−4.75) leave below the HSE;
  - all of them turn up outboard of the parts, at x ≈ −18…−22.
  - PC13 (y +4.75) leaves between the LSE and the VBAT parts.
- The L-side inner-row traces (PF8–PF10, VBAT, PE2–PE6) run on L4, shielded from the crystals and the SMPS by
  L2.
- **As placed [KiCad plan Task 8, Claude's ruling under the owner's grant "you can move any component you need to",
  2026-12-07].** The plan above did not fit once the parts had sizes. Thirteen capacitors must sit within 4 mm of their
  left-edge pins (6 mm for those of 1 µF and more), so they take the first column beside the pins, and the 1210 SMPS
  capacitors need the second. So:
  - ~~PC13, PF6/PF7 and PC0…PC3_C leave on L4~~ **Withdrawn [KiCad plan Task 9, 2026-12-07]:** on L4 they would cross
    the L-side inner-row traces 60 times (the crossing count above, with those seven moved to L4). They stay on L1 under
    the two-layer argument above. A Freerouting run on the placed board (inner layers off, GND and 3V3 left to the
    planes) completed every hole net, so the left side still routes with the parts as placed.
  - The crystal traces stay on L1 with no via. Each crystal pair leaves through a lane kept clear in the first
    column. The LSE crystal sits just above its lane and the HSE crystal just below, so the SMPS capacitors fill the
    column between them.
  - ~~The 220 pF VLXSMPS snubber (blocks doc §4 B4) sits about 6 mm from pin 15, below the SMPS capacitors: no spot
    at the switch node was left. Task 9 routes it as short as it can.~~ **Placed again [user, 2026-12-10, choice
    (c)]:** the final review found the input capacitors' copper 12 to 15 mm long, and the owner chose to place the
    SMPS parts again for a shorter input loop. An input capacitor (C23) now stands at pins 16 and 19, on 1.6 mm of
    track. The inductor stands one column out, on 6.3 mm of switch-node track, and the snubber sits at the inductor's
    switch pad. As built, with what the move cost: `kicad/fabrication-notes.md`, "As-built figures", "SMPS input loop".
  - The positions are in `kicad/placement.csv`. The "Where the parts go" table below stays the pre-layout sketch, and
    the placement check holds each group within 6 mm of its row.
  - **The left row leaves inward [KiCad plan Task 10, 2026-12-08].** The first column sits 0.23 mm from the pad toes,
    so no left-row signal leaves outward on L1 after all: each runs under the body on L1 to a via and on L4 to its hole,
    in the M1 hole order (Rationale, "Left row, M1"). VREF+ and VBAT stay on L1 outboard of the parts.

**The +y end is the second tight spot: ORed-node copper (power path doc §3.7, constraint 6).**
- Constraint 6 asks for about 645 mm² of copper with vias on the ORed node.
- After the x ±19…±23 corridors, the buttons, the USB-C, the rail holes and the power ICs, about 600–800 mm²
  of L1 remain at the +y end (scoped re-review estimate, not measured).
- L3 at the +y end carries the 3V3 neck, the RESET branch, the start of the 5 mm 3V3-hole bus and the starts of the five
  protection-chip routes. L4 carries the top-edge fan-out and the USB
  pair, so it adds nothing.
- **Proposed allocation:** the ORed node on L1 around the ORing FETs, plus a matching area on L3 at the +y end
  outside the pour and its neck, joined by vias. If the measured area falls short, the owner's lever is the
  constraint 6 figure itself (145 → 141 °C at 645 mm², §2.3).

**Not evaluated:** rotating the MCU 90°, so the left edge faces the open −y end. That would give the crystals and
the SMPS more room. It changes every assignment, so it is left for the owner to raise if the layout proves
tight.

### Notes on single pins

- **PC13** has its output levels specified at only ±3 mA (DS Table 57, p. 163), against ±8 mA for other pins
  (Table 56, p. 162). It suits a button input (WKUP4), not an LED.
- **PC2_C and PC3_C** are ADC3 direct inputs. On LQFP144 the digital functions of PC2/PC3 reach these holes only
  through the analog switch (Table 8 note 2, p. 94; 1 mA output limit, Table 11, p. 115). §3 calls them "analog-only".
- **PA13, PA14, PA15, PB3 and PB4** come out of reset as debug pins. Table 8 names them JTMS/SWDIO, JTCK/SWCLK,
  JTDI, JTDO/TRACESWO and NJTRST. Firmware must reassign PA15, PB3 and PB4 before using them as GPIO.
- **3V3 and GND** have no LQFP144 pin: 3V3 is the regulator output, and GND is the ground plane.
- **The five protection-chip holes [user, 2026-12-06, item 9]** have no LQFP144 pin either; each is a pin of a power-path chip.
  Which signal sits on which hole is a Task 7c choice by placement [analysis] (§8 rationale "GND"; routes in the placement sketch).
  The figures are from the TPS25940-Q1 sheet (SLVSDJ0E) and the TPS62903-Q1 sheet (SLVSG65A); the derivations are [analysis] in
  `2026-12-05-mcu-usb-c-parts.md` §5.3 item 4 ("Pins", ILIM) and `2026-12-05-mcu-power-path-parts.md` §3.6 (PG pin).
  - **USB_CURRENT_MONITOR (R inner 28, IMON, pin 19):** a current output, 47.78 / 52.3 / 57.23 µA per A of VBUS current, specified
    from 1 A (p. 7). The reader fits a resistor to GND of at least 1 kΩ (p. 5) and no capacitor ("This pin must not have a bypass
    capacitor", p. 22). Example: 15.8 kΩ gives 0.826 V/A typical and at most 2.08 V at the 2.29 A limit, inside the linear range
    down to VIN 4.4 V. Below 1 A (the module draws ≤ 0.742 A) the reading is indicative only. Fit the resistor before wiring the hole
    to an MCU pin: the open-circuit voltage is unspecified. Rated −0.3 to 7 V (p. 5). DevSleep turns IMON off (p. 23).
  - **USB_FAULT (R inner 19, FLT, pin 20) and USB_POWER_GOOD (R inner 10, PGOOD, pin 2):** open drain, rated −0.3 to 20 V, at most
    10 mA sink (p. 5); the reader fits the pull-up (an MCU internal pull-up works; an external one of ≥ 1 kΩ to 3.3 V sinks at most
    3.4 mA at the 3.42 V top of the rail window [analysis]). FLT goes low on VBUS under- or
    overvoltage, reverse current and overtemperature (p. 21). PGOOD is high when the switch is fully on (PGTH tied to OUT on the
    module, 35 ms deglitch with C49, p. 22). With no VBUS, FLT reads high and PGOOD probably does too (unspecified; recommended bench check [proposed], §9),
    so neither shows whether USB is plugged in.
  - **USB_LOW_CURRENT_MODE (L inner 28, DEVSLP, pin 1):** input, rated −0.3 to 20 V (p. 5), 10 kΩ pull-down R19 on the module, so an
    open hole is normal mode. Driven high (≥ 2.0 V, push-pull: an MCU pull-up alone reaches at most 0.86 V against R19), the switch
    limits at 0.55–0.8 A (p. 7) and turns off IMON and its reverse comparator (p. 23). That leaves about 260 mA for the 3V3 hole at
    the MCU's peak: a heavier load browns the module out until a reset releases the pin.
  - **3V3_POWER_GOOD (L inner 19, TPS62903-Q1 PG, pin 1):** open drain, high when the 3.3 V rail is above 93–99 % of its set point
    (rising), low below 88–96 % (falling) (p. 6). The reader fits the pull-up, at most 1 mA sink (p. 5): an external one of
    ≥ 4.7 kΩ to 3.3 V sinks at most 0.73 mA at 3.42 V [analysis]; the MCU's internal pull-up works. Undefined below VIN 1.8 V (p. 18). Rated −0.3 to 19.5 V (p. 5).

### Verification

`python3 -I mcu-footprint/check_pinmap.py` reads this table and DS13311 itself. By default it uses
`modules/mcu-stm32h725/v0.0.1/datasheets/STM32H725ZGT3.pdf` through `pdftotext -layout`, or a `.txt` given as the second argument. It checks:
- the hole set and the x/y coordinates;
- the 105 signals, each exactly once, against the list derived from Table 8 (97 GPIO, minus the 4 crystal
  pins, plus PC2_C/PC3_C and the 5 non-GPIO signals) plus the 5 protection-chip signals, whose rows are checked exactly
  against the script's own list (hole, chip pin, pin type, no functions);
- each LQFP144 pin number and I/O structure against Table 8, and the pin names against the pinout figure for
  pins 1–36 and 73–108;
- each function with "(AFn)", which must be in cell AFn of that pin's **own** Table 9 row;
- each function without an AF number, which must be absent from that pin's Table 9 row and present in its own
  Table 8 entry. An alternate function listed without its AF number fails;
- that no Note claims 5 V on a pin that is not FT, except BOOT0's note on its 0–5 V hole range;
- the 13 outer-row interfaces, and that no pin is in two of them;
- that the bootloader list covers exactly the pins Table 8 marks "(boot)", and that each bootloader interface
  has one option wholly on the outer rows;
- the six-hole debug cluster, the adjacent pairs, and the GND holes per row: their positions in every row, and at most 9 signal
  holes between grounds or ends on the outer rows (the inner rows have no run limit since item 9);
- each signal's side against its package edge;
- package order within each row and the crossings between rows;
- that the board view agrees with the table, signal by signal and "(TT)" mark by mark.

Output (2026-12-08, Task 10, after the M1 left-row reassignment):

```text
PASS  DS13311 Table 8: all 144 LQFP144 pins parsed (144 found)
PASS  LQFP144 figure (pins 1-36, 73-108) agrees with Table 8 (72 pins compared, disagreements: none)
PASS  LQFP144 GPIO count from Table 8 = 97 (expected 97)
PASS  PC2_C and PC3_C present on LQFP144 as analog-only (ANA) pins
PASS  every LQFP144 GPIO has a Table 9 row (missing: none)
PASS  pin map has 112 rows (expected 112)
PASS  every hole (L/R x outer/inner x positions 1-28) appears exactly once
PASS  x/y match side, row and y = (position - 14.5) x 2.54 mm
PASS  signal holes = 105 (expected 105), duplicates: none
PASS  signals equal the 105-signal list (93 GPIO + PC2_C, PC3_C + NRST, BOOT0, VBAT, VREF+, 3V3 + 5 protection-chip signals); missing: none, unexpected: none
PASS  GND holes = 7 (expected 7)
PASS  crystal pins PH0/PH1/PC14/PC15 not broken out
PASS  the 5 protection-chip signals sit at their inner-row holes, each naming its chip pin and pin type, no functions
PASS  every LQFP144 pin number matches Table 8
PASS  every I/O structure matches Table 8
PASS  every function in the map (187) is in the pin's own Table 9 cell (AF given) or own Table 8 entry (no AF)
PASS  no Note claims 5 V on a pin that is not FT (BOOT0's rated 0-5 V hole range excepted)
INFO  TT holes (4.0 V max, Table 10): PB0 L outer 2, PC5 L outer 3, PC4 L outer 4, PA7 L outer 6, PA5 L outer 8, PA4 L outer 9, PC3_C L inner 11, PC2_C L inner 12, PE9 L inner 2, PE8 L inner 3, PE7 L inner 4
PASS  outer row: FDCAN1 (ROM bootloader CAN): PD0=FDCAN1_RX R27, PD1=FDCAN1_TX R28
PASS  outer row: FDCAN2: PB12=FDCAN2_RX R7, PB13=FDCAN2_TX R8
PASS  outer row: FDCAN3: PF7=FDCAN3_TX L16, PF6=FDCAN3_RX L17
PASS  outer row: USART1 (ROM bootloader): PA9=USART1_TX R12, PA10=USART1_RX R13
PASS  outer row: USART2 (ROM bootloader): PA2=USART2_TX L11, PA3=USART2_RX L10
PASS  outer row: USART3 (ROM bootloader): PB10=USART3_TX R5, PB11=USART3_RX R6
PASS  outer row: SWD + SWO: PA13=SWDIO R18, PA14=SWCLK R19, PB3=TRACESWO R21
PASS  outer row: SPI1 (ROM bootloader): PA4=SPI1_NSS L9, PA5=SPI1_SCK L8, PA6=SPI1_MISO L7, PA7=SPI1_MOSI L6
PASS  outer row: SPI3 (ROM bootloader): PA15=SPI3_NSS R22, PC10=SPI3_SCK R23, PC11=SPI3_MISO R24, PC12=SPI3_MOSI R25
PASS  outer row: SPI4 (ROM bootloader): PE11=SPI4_NSS R1, PE12=SPI4_SCK R2, PE13=SPI4_MISO R3, PE14=SPI4_MOSI R4
PASS  outer row: I2C1 (ROM bootloader): PB6=I2C1_SCL L28, PB9=I2C1_SDA L24
PASS  outer row: I2C3 (ROM bootloader): PA8=I2C3_SCL R11, PC9=I2C3_SDA R10
PASS  outer row: USB (ROM bootloader DFU): PA11=OTG_HS_DM R14, PA12=OTG_HS_DP R15
PASS  the 13 outer-row interfaces share no pin (33 pins, shared: none)
PASS  outer row: NRST at R20
PASS  outer row: BOOT0 at L26
PASS  outer row: 3V3 at R17
INFO  debug cluster at R outer 16-21: GND, 3V3, PA13, PA14, NRST, PB3
PASS  GND, 3V3, SWDIO, SWCLK, SWO and NRST are six consecutive holes in one outer row
PASS  PD0/PD1 side by side in one row
PASS  PB12/PB13 side by side in one row
PASS  PF7/PF6 side by side in one row
PASS  PA9/PA10 side by side in one row
PASS  PA11/PA12 side by side in one row
PASS  PC9/PA8 side by side in one row
PASS  a GND hole sits next to the USB D-/D+ pair
PASS  a GND hole sits next to VREF+
PASS  a GND hole sits next to 3V3
PASS  L outer: GND at [5, 14, 20] (expected [5, 14, 20]), longest run of signals without GND = 8 (limit 9)
PASS  L inner: GND at [10] (expected [10]; the inner rows carry the protection-chip signals, no run limit), longest run = 18
PASS  R inner: GND at [] (expected []; the inner rows carry the protection-chip signals, no run limit), longest run = 28
PASS  R outer: GND at [9, 16, 26] (expected [9, 16, 26]), longest run of signals without GND = 9 (limit 9)
PASS  every signal is on the side its package edge faces (bottom and top edges split once); exceptions: NRST, PB3
PASS  side L: each row in package order (inversions within rows = 0, exceptions excluded)
PASS  side L: crossings between the two rows = 53; longest mutually crossing set = 2 traces, so two signal layers suffice (outer row on one, inner row on the other)
PASS  side R: each row in package order (inversions within rows = 0, exceptions excluded)
PASS  side R: crossings between the two rows = 86; longest mutually crossing set = 2 traces, so two signal layers suffice (outer row on one, inner row on the other)
PASS  BOOTLOADER_INTERFACES covers exactly the 28 LQFP144 pins Table 8 marks (boot)
PASS  bootloader USART1: present PA9+PA10; on outer rows: PA9+PA10
PASS  bootloader USART2: present PA2+PA3; on outer rows: PA2+PA3
PASS  bootloader USART3: present PB10+PB11/PD8+PD9; on outer rows: PB10+PB11
PASS  bootloader FDCAN1: present PD0+PD1; on outer rows: PD0+PD1
PASS  bootloader USB DFU: present PA11+PA12; on outer rows: PA11+PA12
PASS  bootloader I2C1: present PB6+PB9; on outer rows: PB6+PB9
PASS  bootloader I2C3: present PA8+PC9; on outer rows: PA8+PC9
PASS  bootloader SPI1: present PA4+PA5+PA6+PA7; on outer rows: PA4+PA5+PA6+PA7
PASS  bootloader SPI3: present PC10+PC11+PC12+PA15; on outer rows: PC10+PC11+PC12+PA15
PASS  bootloader SPI4: present PE11+PE12+PE13+PE14; on outer rows: PE11+PE12+PE13+PE14
INFO  side L signals by package edge: left 17, bottom 20, right 0, top 13
INFO  side R signals by package edge: left 1, bottom 8, right 26, top 14
PASS  board view agrees with the 112-row table
PASS  board view marks (TT) on exactly the TT holes of the table

ALL CHECKS PASSED
```

**The KiCad module symbol follows this table [crystal change, 2026-12-11].** `mcu-footprint/check_kicad_library.py` compares the
pin names of the symbol `GDH_MCU_STM32H725_Module` with this table, hole by hole. From the hole map change of 2026-12-08 until
2026-12-11 the committed symbol named 19 left-row holes after their earlier signals, because the library was not generated
again. The schematic drawing showed those names inside the M1 symbol. The nets, the board and this table were right
(`kicad/fabrication-notes.md`, "Hole names in the module symbol").

## 9. Ratings and documented exceptions [user, 2026-12-06]

Where the module does not meet the global rule (Ta −40…+125 °C, AEC-Q grade on the exact code), or carries a condition a user must know,
it is listed here. Each line points to the doc that holds the evidence. This list feeds the module README.

- **USB-C receptacle: a service port.** Molex 201267-0005, rating per Molex's answer (+85 or +105 °C; owner query open, to-do 4
  below). No receptacle reaching +125 °C exists. For hot sealed installations, the rated path is the header holes PA11/PA12. J1 sits at
  Molex's recommended edge position, its mating face 0.18 mm proud of the module edge [user, 2026-12-06]. See
  `2026-12-05-mcu-usb-c-parts.md` §0, §2.4.
- **LSE crystal ~~ABS07AIG~~ CM7V-T1A [crystal change, 2026-12-11]: +125 °C in a ≈ 133–143 °C zone.** Firmware enables the LSE clock security system fallback ~~and sets LSEDRV = 11 when
  hot~~. The search for a 150 °C crystal or an AEC-Q100 MEMS oscillator is **finished: none found**, so the ABS07AIG stays
  (`2026-12-05-mcu-crystal-research.md`, "LSE above +125 °C: search result (2026-12-06)"). See also §5. **Open check:** LSEDRV = 11
  against the ABS07AIG's 0.5 µW drive-level maximum, to verify before firmware uses drive level 11 (owner to-do 5 below).
  **Analysed [analysis, 2026-12-11]:** it is a bench measurement, at most 2.04 V peak to peak at OSC32_IN. Firmware stays at
  LSEDRV = 10 until it passes, and sets LSEDRV before it enables the LSE (to-do 5 below; §5, D5).
  **Ruled [user, 2026-12-11]:** firmware uses one LSEDRV setting for all temperatures: 10 until the measurement passes at 11,
  cold and hot, and 11 after that (§5, D5).
  **[crystal change, 2026-12-11]:** Y2 is now the Micro Crystal CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA. It is also rated to +125 °C, so
  the exception stands for it. Its drive-level maximum is 1.0 µW, and the bench limit is 3.02 V peak to peak where it was
  2.04 V (to-do 5 below, and §5).
- **Buttons: no AEC-Q200 tactile switch exists.** C&K KSC623J LFG (gold contacts, −40…+125 °C) is used. See `2026-12-05-mcu-button-parts.md` "Result in four lines" and §7.
- **BOOT0 hole: 0–5 V [user, 2026-12-06, D7 (b)].** NRST and BOOT0 each carry an ESDA6V1LY (D5, D6). The BOOT0 pin is rated 0–9 V,
  but D6 conducts above about 5.9 V: a stiff source above that destroys it, probably short, which holds BOOT0 low, and the board still
  boots from flash. See `2026-12-05-mcu-circuit-blocks.md` B13, §6.6.
- **3V3 hole current derating (D1).** 500 mA to Ta 120 °C, derated above, published as 225 mA at 125 °C until the oven soak. See
  `2026-12-05-mcu-power-path-parts.md` §0, §3.7.
- **USB-only ground caveat (D2).** Silkscreen and README text: "USB-only: use the GND holes". With USB-only power and nothing driving the
  + rail row, the rail GND row is not a return path. See `2026-12-05-mcu-power-path-parts.md` §0, §2.5.
- **3V3 output note [user, 2026-12-11: "add it"].** Bottom silkscreen and README text: "3V3 is an output: do not connect
  another supply". A supply on the 3V3 hole that sits below the regulator's 3.322 V set point takes up to the regulator's
  current limit, 4–5.5 A, and only thermal shutdown ends that. The owner asked for the note on the bottom silkscreen. The
  sentence and its place are the layout agent's choices (`kicad/fabrication-notes.md`, "Silkscreen"). See
  `2026-12-05-mcu-power-path-parts.md` §3.4.
- **Rail ground silkscreen: "RAIL GND" [user, 2026-12-06, KiCad plan question 6].** The rail-ground holes are printed "RAIL GND",
  not "GND", so "USB-only: use the GND holes" points only at module-ground holes. Set in `generate_module_footprint.py`.
  **On two lines, "RAIL" over "GND" [user, 2026-12-07, Task 8 checkpoint 3],** 1.8 mm tall so it fits beside the USB-C
  receptacle. At the +y end the VIN and RAIL / GND labels sit half a pitch higher, RAIL / GND 0.6 mm further left, and
  "half pitch" 1.2 mm higher [user, 2026-12-07: "move up and to left a bit", "up a bit"], so no label touches the
  receptacle's or the BOOT0 button's pads (`fit-test.scad` top markings; checked on the board by `check_board.py`).
  **Closed [KiCad plan Task 12]:** printed by the footprint generator (KiCad plan Task 6), on two lines (Task 8).
- **Ground-leg MOSFETs: separate copper [user, 2026-12-06, KiCad plan question 5].** The two rail-ground-leg MOSFETs get their own
  copper and vias, so they do not heat each other. Accepted: a single MOSFET that fails open is not detected (detecting it needs a
  circuit outside this module's scope). See `2026-12-05-mcu-power-path-parts.md` §2.5.
  **Closed [KiCad plan Task 12]:** built as separate tracks and vias (KiCad plan Task 9), with an L1 fill keep-out round each
  MOSFET's ground copper (Task 10).
- **GND holes in the rows: 7 [user, 2026-12-06, item 9].** Three on each outer row and one on L inner (position 10). The other five
  inner-row grounds carry the protection-chip signals, so a carrier that uses inner-row signals takes its ground from the nearest
  outer-row GND hole (§3, §8 rationale "GND").
- **Protection-chip holes [user, 2026-12-06, item 9; which signal sits on which hole: analysis, Task 7c].** USB_CURRENT_MONITOR (R inner 28), USB_FAULT (R inner 19), USB_POWER_GOOD
  (R inner 10), USB_LOW_CURRENT_MODE (L inner 28) and 3V3_POWER_GOOD (L inner 19). The open-drain outputs need the reader's pull-up;
  IMON needs the reader's resistor and no capacitor; DEVSLP must be driven push-pull; none has ESD protection. FLT and probably PGOOD
  read high with no VBUS, so neither shows whether USB is plugged in (recommended bench check below, [proposed]). See §8, notes on single pins, and
  `2026-12-05-mcu-usb-c-parts.md` §5.3 item 4, "Pins".
- **18 V VBUS ceiling (D3).** TPS25940A-Q1 OVP. The part's absolute maximum is 20 V, so a 20 V (PD) source is not covered. The leadless
  WQFN package is accepted. A TVS with stand-off above 18 V is fitted at the connector VBUS pin; it covers ESD and hot-plug ringing, not a large surge (clamp about 30 V) **[user, 2026-12-06]**. That TVS, SM6T22AY, leaves ringing between 20 V and about 21 V unclamped; the owner accepted that band [user, 2026-12-06, short list]. See `2026-12-05-mcu-usb-c-parts.md` §0, §5.3 item 3.
- **No USB current limit [user condition, 2026-12-06].** The TPS25940A-Q1 limit, 1.88–2.29 A (R18 42.2 kΩ), is fault protection, not a
  500/900 mA USB limit. The optional USB_LOW_CURRENT_MODE hole selects a 0.55–0.8 A limit; with it, a 3V3-hole load above about 260 mA at
  the MCU's peak browns the module out. See `2026-12-05-mcu-usb-c-parts.md` §5.3 item 4 (ILIM) and `2026-12-05-mcu-power-path-parts.md`
  §6 item 5.
- **OVP window [user, 2026-12-06, lockout option 2 with D8 (a)].** Trip 6.026–6.360 V, re-enable floor 5.591 V (D2 SM6T7V5AY, R16/R17
  ERA-6AEB 53.6 kΩ / 10.2 kΩ, C50 2.2 nF). The ORed node and the U4 ANODE take up to 6.5 V DC, 8.36 V and 12.0 V transient. See
  `2026-12-05-mcu-usb-c-parts.md` §5.3 item 4 and §5.4.
- **Exceptions the owner granted:**
  - **Second class II capacitor series:** Murata GCJ (GCJ188R91H104KA01D) for the 21 × 100 nF, beside TDK CGA X8R (`2026-12-05-mcu-passives.md` §2).
    Task 7a-2 and its fix round use GCJ at 7 more positions: 6 × 100 nF (C40–C45) and the 10 nF dVdT capacitor GCJ188R91H103KA01D
    (C49). **The owner widened the grant to all 28 GCJ parts [user, 2026-12-06, short list].**
  - **HSE load capacitors ±0.5 pF:** B14 relaxed from ±0.25 pF; TDK CGA3E2NP01H080D080AA, 8 pF (`2026-12-05-mcu-passives.md` §2.2).
  - **X8L regulator output capacitor:** TI's TDK CGA6P1X8L1C226M250AC is outside the X7R/X8R/C0G list. Accepted with the soak check that the board
    next to the regulator stays ≤ 150 °C (`2026-12-05-mcu-passives.md` §6).
  - **Three resistor series [user, 2026-12-06]:** ROHM ESR10 EZPF for most rows, Vishay CRCW0805 e3 (…FKEA) for R9–R12 and R18
    (resistors (a)), and Panasonic ERA-6AEB for R16 and R17 (D8 (a)), against the one-series rule. Each CRCW row passes at
    CRCW0805's standard 0.125 W rating at its local worst-case temperature (`2026-12-05-mcu-passives.md` §5).
  - **Rows sourced outside LCSC:** every row in the sourcing list below, including the DigiKey-only rows R1, R2/R13/R15 and R7/R8
    and the non-LCSC C50 [user, 2026-12-06].
- **Sourcing exceptions [complete per-row list, Final review fix, 2026-12-06; renumbered and updated in Task 7c].** Parts not stocked
  at LCSC go through PCBWay sourcing. Every BOM row with no LCSC code or with 0 LCSC stock is listed below, by BOM ID. Stock was seen
  on 2026-12-06 (LCSC product API; DigiKey product pages) unless a date is given. "Not checked" in the LCSC column means LCSC search
  blocks automated lookup and no LCSC code was known; in the other column it means no other supplier was checked. Mouser timed out
  and Future Electronics and Octopart refused automated requests, so none of them was checked. Owner status names the owner decision
  that covers the row; **every row is approved** as of batch 2. Stock changes; recheck at order time.

  | ID | Designators | Part | LCSC | Other stock seen | Owner status |
  |---|---|---|---|---|---|
  | 1 | U1 | STM32H725ZGT3 | no code (LCSC lists only the 85 °C ZGT6) | DigiKey, ST eStore (selection doc §3) | approved: the MCU and its exemption from the LCSC rule [user, 2026-12-05] |
  | 7 | D1 | SM6T6V8CAY | C1854502, **0** | not checked | approved [user, 2026-12-06] (power-path doc §0 item 5) |
  | 14 | Y1 | ECS-400-8-33B2Q-JVY-TR3 | not listed | DigiKey (§5) | approved [user] (§5, HSE) |
  | 17 | SW1, SW2 | KSC623J LFG | C386734, **0** | DigiKey UK 14,901 (2026-12-05, button doc) | approved [user, 2026-12-06] |
  | 19 | C22–C27 | CGA6P3X8R1C106K250AB | C2168004, **0** | RS and Farnell list it (passives doc §2) | approved [user, 2026-12-06] (TDK 150 °C capacitors, 10 µF consolidation) |
  | 20 | C28–C30 | CGA5L3X8R1E225K160AB | AB code not listed (AE code C5331033, 0) | Newark 1,124 (2026-12-05) | approved [user, 2026-12-06] (TDK 150 °C capacitors) |
  | 21 | C31, C46–C48 | CGA4J3X8R1C105K125AB | C2168274, **0** | Newark 210 (2026-12-05) | approved [user, 2026-12-06]: C31 (TDK 150 °C capacitors), C46–C48 (LM74700-Q1 capacitors, short list) |
  | 22 | C32 | CGA3E2NP01H221J080AA | not listed | not checked | approved [user, 2026-12-06] (TDK 150 °C capacitors) |
  | 23 | C33, C34 | CGA3E2NP01H080D080AA | not listed | not checked | approved [user, 2026-12-06] (HSE load capacitors) |
  | 24 | C35, C36 | ~~CGA3E2NP01H050C080AA~~ CGA3E2NP01H030C080AA [crystal change, 2026-12-11] | not checked | a web search on 2026-12-11 found no distributor listing for this code: **no confirmed stocked source**. TDK's product page gives the status "Production" | the series: approved [user, 2026-12-06] (TDK 150 °C capacitors). The 3 pF value: [user, 2026-12-11] (crystal change, §5). Confirm a source at order time |
  | 25 | C37 | CGA6P1X8L1C226M250AC (X8L) | C2181897, **0** | not checked | approved [user, 2026-12-06] (TI's X8L output capacitor, with the soak check) |
  | 26 | R1 | ESR10EZPF47R0 | not checked (LCSC search blocks automated lookup; no C-code known), 2026-12-06 | DigiKey 9,966 | approved [user, 2026-12-06] (DigiKey-only rows accepted) |
  | 27 | R2, R13, R15 | ESR10EZPF1003 | not checked (LCSC search blocks automated lookup; no C-code known), 2026-12-06 | DigiKey 81,611 | approved [user, 2026-12-06] (as R1) |
  | 31 | R7, R8 | ESR10EZPF5101 | not checked (LCSC search blocks automated lookup; no C-code known), 2026-12-06 | DigiKey 7,899 | approved [user, 2026-12-06] (as R1) |
  | 33 | R10 | CRCW080524K9FKEA | not checked; the only listing seen, C1511851 (50), is CRCW080524K9FKEA**C**, Vishay's commodity line without AEC-Q200 | DigiKey stock not shown: **no confirmed stocked source** | approved [user, 2026-12-06, resistors (a)]; confirm a source at order time |
  | 34 | R11 | CRCW080516K9FKEA | not checked | DigiKey 20,366 | approved [user, 2026-12-06, resistors (a)] |
  | 35 | R12 | CRCW0805300KFKEA | not checked | DigiKey 42,742 | approved [user, 2026-12-06, resistors (a)] |
  | 37 | C38 | CGA6P1X8R1E106K250AC | C3845949, **0** | not checked | approved [user, 2026-12-06, short list] |
  | 39 | R16 | ERA-6AEB5362V | not checked | DigiKey 12,230 | approved [user, 2026-12-06, D8 (a)] |
  | 40 | R17 | ERA-6AEB1022V | C4131009, **0** | DigiKey not confirmed (the page fetched showed a different part): **no confirmed stocked source** | approved [user, 2026-12-06, D8 (a)] |
  | 41 | R18 | CRCW080542K2FKEA | not checked | DigiKey 9,749 | approved [user, 2026-12-06, resistors (a)] |
  | 42 | C39 | CGA6M1X8R1E685K200AC | C3837954, **0** | not checked | approved [user, 2026-12-06, D9 (a)] |
  | 43 | C50 | CGA3E2NP01H222J080AA | not found | DigiKey 32,570 | approved [user, 2026-12-06] as a non-LCSC exception |

  - **Low stock, not zero:** D2 SM6T7V5AY has 25 at LCSC (C1975643; DigiKey 1,185), C49 GCJ188R91H103KA01D has 10 (C7197744) and U5
    TPS25940AQRVCTQ1 has 250 (C2155733). R9 CRCW0805113KFKEA is stocked at LCSC (C4317507, 6,550).
  - **Resistor series, decided [user, 2026-12-06, resistors (a)]: Vishay CRCW0805 e3 (…FKEA) for R9–R12 and R18**, because their
    ESR10 codes have no stocked source (DigiKey Active but "not normally stocked", 8-week lead). AEC-Q200, −55…+155 °C, ±1 %,
    ±100 ppm/K, 0805 (Vishay document 20035, committed sheet `CRCW0805113KFKEA_C4317507.pdf`, revision 05-Aug-2022). Four of the five
    codes have a stocked source seen (R9 at LCSC; R11, R12 and R18 at DigiKey); **R10 has none confirmed** (row 33). It cannot
    replace the whole ESR10 set: at CRCW0805's standard 0.125 W rating, derated to 0 at 155 °C, R7/R8's 64 mW at an 18 V fault fails
    across their local 126–136 °C, and R1's 13.6 mW holds only to about 146 °C; R16/R17 need better than 1 %, so they are ERA-6AEB
    (D8). [Task 7c correction: an earlier version of this bullet used a 0.25 W rating, which is not the standard 0805 rating.] ROHM's
    own SDR10 anti-surge series is "E96: Build to order" (SDR10 sheet), so it does not solve the E96 codes either. Details: passives
    doc §5 and §8 item 10.
  - **History of this list:** Task 7a-2 corrected TPD2E2U06QDBZRQ1 (LCSC C488151), TPS25940AQRVCTQ1 (C2155733) and Molex 2012670005
    (C565324), which earlier lines called "not found". TPS62902-Q1 (LCSC 0) is not on the BOM; TPS62903-Q1 is stocked at LCSC only
    (2,808). Task 7c renumbered the IDs after the D5/D6 merge and dropped the rows the resistor decision moved to stocked or
    checked codes.
- **BOM status: complete and decided [Task 7c, 2026-12-06].** `modules/mcu-stm32h725/v0.0.1/BOM.csv` has 43 rows and 93 placements.
  The D7 (b) decision merged D5 and D6 into one ESDA6V1LY row (the IDs after it moved down by one), and R19, the DEVSLP pull-down,
  joined the R4/R5 row. (The final review fix had 44 rows and 92 placements.) Every part the docs require has a row, including the
  support parts Task 7a found unpicked:
  - the regulator inductor (L2);
  - the regulator input capacitor (C38);
  - the SS/TR capacitor (C40);
  - the LM74700-Q1 capacitors (C41–C48);
  - the TPS25940A-Q1 externals (C39, C49, C50, R16–R19).

  The picks are recorded in the power-path doc §3.2 and §3.6, the USB-C doc §5.3 item 4 and the passives doc §5 and §6. What the
  owner decided in batch 2 [user, 2026-12-06]:
  - ~~Every Task 7a and 7a-2 pick is [proposed].~~ **Closed:** the short list was approved ("all yes except 9"; item 9 became the five
    protection-chip holes, "all five"), and D6, D7 (b), D8 (a), D9 (a) and resistors (a) decided the rest. The NRST/BOOT0 ESD row is
    option (b), ESDA6V1LY on both (`2026-12-05-mcu-circuit-blocks.md` §6.6).
  - **D2: SM6T7V5AY** (lockout option 2). It replaced the Task 3 pick SM6T6V8AY.
  - **L2: XAL5030-222MEC approved (D6).** The Coilcraft derating curves could not be fetched, so its hot Isat stays an owner to-do
    (to-do 1 below). It holds 5.6 A unless heat cuts Isat by more than 39 %. The smaller XGL4020-222MEC fallback holds only if the cut
    is ≤ 9.7 % (power-path §3.6). Its 5.4 × 5.2 mm footprint is not the XGL4020's 4 × 4 mm. None of the five Würth datasheets checked
    in fix round 1 gives a hot Isat either. Of those five, only WE-LHMI 7030HT 7443734648022 (14.7 A typical) meets every requirement,
    and it is 7.3 × 6.6 mm and not on LCSC (power-path §3.6 lists what was not checked).
  - **OVP re-enable lockout: option 2 with the ERA-6AEB divider (D8 (a)).** D2 SM6T7V5AY, R16 ERA-6AEB5362V 53.6 kΩ, R17
    ERA-6AEB1022V 10.2 kΩ and C50 2.2 nF (approved as a non-LCSC exception). Trip 6.026–6.360 V and re-enable floor 5.591 V, so the
    band is closed; the §5.4 hand-off becomes ≥ 6.5 V DC, 8.36 V and 12.0 V transient (USB-C §5.3 item 4, lockout measure 3).
  - **C39: 6.8 µF (D9 (a)).** 0 in stock at LCSC (sourcing row 42). The lockout and C39's ringing need the bench hot-plug test
    (mandatory bench tests below).
  - ~~GCJ beyond the 21 × 100 nF.~~ **Closed (short list):** the grant covers all 28 GCJ parts. The 10 nF GCJ had only 10 in stock
    at LCSC on 2026-12-06 (low stock, above).
  - **USB-only current: no USB current limit; fault protection at 1.88–2.29 A [user condition].** The owner's answer to M12: "The
    module limiting USB current to 900 mA would be a good bonus, but I wouldn't call it a requirement." No 1 % ILIM resistor caps the
    draw at 0.9 A and still carries the 0.742 A peak (USB-C §5.3 item 4, ILIM), so R18 stays 42.2 kΩ. The optional low-current hole
    is in the ratings above.
  - **Gate-enable window.** The soft start is sized to cover an estimated 22.5 ms worst case; bench item 3 confirms it
    (power-path §3.2), and it stays a mandatory bench test (below).
  - **Sourcing.** See the per-row sourcing list above.
- **Assembly step [Task 7b, 2026-12-06]: trim J1 shell legs flush with the bottom face.** The Molex 201267-0005 shell legs
  reach 2.30 mm below the seating plane, about 0.70 mm proud of the 1.60 mm board. Trimmed flush, they meet the flat-bottom
  constraint. See `2026-12-05-mcu-usb-c-parts.md` §0. **Method closed [user, 2026-12-06, KiCad plan question 4]:** the assembler
  solders the legs as through-hole legs and trims them flush; if the assembler declines, the owner does. It is in the order notes
  (`kicad/fabrication-notes.md`, KiCad plan Task 10).
- **Open owner to-dos, in one list [Task 7c, 2026-12-06]:**
  1. Coilcraft's hot Isat for L2 XAL5030-222MEC, or a bench measurement (power-path §3.6).
  2. ~~Download the TDK per-part PDFs for every TDK code (`2026-12-05-mcu-passives.md` §8 item 1).~~ **Done [to-do 2,
     2026-12-11]** (status below).
  3. ~~TDK's hot Isat for the SMPS inductor L1 TFM252012ALMA2R2MTAA, or a bench measurement (`2026-12-05-mcu-passives.md` §8 item 5).~~
     **Passes on TDK's published curves [to-do 3, 2026-12-11]** (status below).
  4. Ask Molex which rating the 201267-0005 has, +85 or +105 °C (`2026-12-05-mcu-usb-c-parts.md` §0, §7 item 4).
     **Closed, not needed [user, 2026-12-19]:** "molex's answer doesn't matter, the usb connector is only for
     breadboard use, any high temp use case will pin out the usb anyways". The owner emailed Molex on 2026-12-11 and
     had no answer by 2026-12-19. The README keeps the receptacle at +85 °C and sends hot installations to the
     PA11 and PA12 holes.
  5. Check LSEDRV = 11 against ~~the ABS07AIG's 0.5 µW~~ the crystal's drive-level maximum before firmware uses drive level 11
     ~~when hot~~ (§5; `2026-12-05-mcu-crystal-research.md`, firmware notes). The owner's ruling of 2026-12-11 drops "when hot":
     one setting for all temperatures (§5, D5). **[crystal change, 2026-12-11]:** the crystal is the CM7V-T1A and its maximum
     is 1.0 µW. The check stays a bench measurement, with a pass limit of 3.02 V peak to peak (status below).
  6. Save Coilcraft's XAL5030 land-pattern drawing by hand. Coilcraft's site refuses automated downloads; the KiCad footprint is
     KiCad's bundled one, which agrees with EasyEDA and a quoted Coilcraft figure.
     **Done [analysis, 2026-12-19].** Coilcraft's applications engineer answered the owner's email on 2026-12-14: the
     drawing is in the datasheet. It is: page 4 (Document 908-4, revised 02/26/26) of
     `datasheets/XAL5030-222MEC_C920280.pdf`, the same file as Coilcraft's own `xal50xx.pdf` (byte-identical). Its text
     is drawn as outlines, so `pdftotext` does not find it; render the page. Recommended land pattern: pads 1.18 mm
     wide and 4.70 mm long, centers 3.31 mm apart. L2's pads on the board: 1.180 x 4.700 mm, centers 3.310 mm
     apart. They match. The drawing also marks the start (short) lead with a bar on the part and says to connect the
     high dv/dt side there. L2's pad 1 is the switch node, and KiCad's footprint had no pad 1 mark. Done the same day
     [user, 2026-12-19: "yes" to adding the mark]: the outline line on the pad 1 side is 0.30 mm wide, and an order
     note tells the assembler (`kicad/fabrication-notes.md`, "Silkscreen" and "Notes for the order").

  **Status of the six to-dos [to-do review, 2026-12-11].** All six stay open. To-do 5 is analysed and has a pass limit. The
  other five need a person at a browser, or the first board. **Later the same day: to-do 2 is done, and to-do 3 passes on
  TDK's published curves** (their entries below). The other four stay open. For to-dos 1, 5 and 6 a search for parts
  that publish the needed data is recorded [search, 2026-12-11].
  **After the search [crystal change, 2026-12-11]:** the owner took the search's crystal for to-do 5. The to-do stays open as a
  bench measurement with a higher pass limit (its entry below). **Coilcraft in a browser [user, 2026-12-11: "yes to all"; the
  first question was to open Coilcraft's website in the browser]:** the browser session got Cloudflare's page "Performing
  security verification", and the page did not clear in two waits of about 12 s and 25 s. No agent worked around the check. So
  to-dos 1 and 6 stay open.
  - **The makers' sites still refuse automated requests.** A request with a browser User-Agent got HTTP 403 from coilcraft.com
    (a Cloudflare challenge page) and from product.tdk.com ("Access Denied"), and no answer from molex.com. st.com answered.
    This attempt downloaded nothing for to-dos 1, 2, 3, 4 and 6.
  - **To-do 1, L2 hot Isat.** The committed sheet (Coilcraft Document 908, revised 02/26/26, four pages) has no Isat against
    temperature. Its page 1 links "Click for temperature derating information" to Coilcraft's web tool. By hand: open that
    tool for XAL5030-222, read Isat (30 % drop) at 125 °C, and save the curve as
    `datasheets/XAL5030-222MEC-derating_Coilcraft.pdf`. Pass: at least 5.6 A at 125 °C, which lets heat cut the 9.2 A by at
    most 39 % (power-path §3.6). Without the curve: measure inductance against DC current at 125 °C on the first board.
    **Search [search, 2026-12-11]:** four parts of other makers publish hot saturation data, and none of them fits L2's
    pads. Two parts fit the pads and publish 25 °C data only (power-path §3.6, the search entry). The to-do stays open
    with Coilcraft's data or the bench measurement.
    **[analysis, 2026-12-19]:** the owner emailed Coilcraft on 2026-12-11. Their applications engineer answered on
    2026-12-14 with a link to the Power Inductor Finder set to XAL5030-222 at 125 °C ambient ("Click this link to
    view the L vs I curve at 125C ambient"). In the browser session the link stops at Cloudflare's "Verify you are
    human" check, which was not clicked, so nothing was read. The owner opens the link and reads the curve.
    **Done [analysis, 2026-12-19].** The owner exported the tool's curves. Pass: the 30 % drop comes at 10.0 A at
    125 °C, against 5.6 A (power-path §3.6). The data is `datasheets/XAL5030-222MEC-inductance-125C_Coilcraft.xlsx`,
    Coilcraft's export as downloaded, in place of the PDF named above.
  - **To-do 2, TDK capacitor sheets.** The BOM has ten TDK capacitor codes (IDs 19 to 25, 37, 42 and 43). Each of their files
    in `datasheets/` is the same TDK catalog ("Automotive grade, high temperature application", April 2019, 16 pages), byte
    for byte. By hand: for each code, open `product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=<code>`, use
    "Save Page as PDF", and save it over the file of that code. Keep one copy of the catalog under its own name: the passives
    doc cites its pages. The codes: CGA6P3X8R1C106K250AB, CGA5L3X8R1E225K160AB, CGA4J3X8R1C105K125AB, CGA3E2NP01H221J080AA,
    CGA3E2NP01H080D080AA, CGA3E2NP01H050C080AA, CGA6P1X8L1C226M250AC, CGA6P1X8R1E106K250AC, CGA6M1X8R1E685K200AC and
    CGA3E2NP01H222J080AA.
    **Done [to-do 2, 2026-12-11; user, 2026-12-11: do it with the browser].** product.tdk.com opened in a browser session,
    and each page's own "Save Page as PDF" gave the sheet of its code. Each of the ten files in `datasheets/` is now TDK's
    sheet for that code: the ratings, the characteristic graphs as pictures and the land pattern, on 3 pages (5 for
    CGA3E2NP01H222J080AA). Each sheet names its own code and none of the other nine. The catalog stays once, as
    `datasheets/TDK-CGA-high-temperature-catalog_20190401.pdf`, and `check_outputs.py` lists it as a kept file. TDK's CSV
    export of the curves is saved with the passives research. The points that the passives doc transcribes agree with it
    (`2026-12-05-mcu-passives.md` §8 item 1, Appendix A).
    **[crystal change, 2026-12-11]:** C35 and C36 took the code CGA3E2NP01H030C080AA. Its sheet came from TDK's page for that
    code in the same way (3 pages), and the sheet of CGA3E2NP01H050C080AA left the folder. The folder still holds ten TDK
    part sheets.
  - **To-do 3, L1 hot Isat.** TDK publishes no figure above 85 °C: "Please contact us for the rated current vs. temperature
    characteristics (derating) at a product temperature of 85 °C or higher" (sheet p. 1). The question to send TDK: "For
    TFM252012ALMA2R2MTAA, what is the saturation current Isat (inductance drop of 30 %) at a product temperature of 125 °C and
    of 150 °C? A curve of inductance against DC current at those temperatures also answers it." Pass: at least 1.7 A at
    125 °C, a derating of at most 39 % from the rated 2.8 A. Between 1.0 A and 1.7 A (at most 64 %) it needs the owner's
    acceptance (passives doc §3). Without TDK's answer: the same bench measurement as to-do 1.
    **Passes on TDK's published curves [to-do 3, 2026-12-11].** The sheet has no hot figure, but TDK's product page has: the settings
    of its "DC Bias Characteristic" graph offer the ambient temperatures −55, 20, 110 and 150 °C. The page opened in a
    browser session, and its CSV export is saved with the passives research. The inductance is 30 % below its 0 A value
    at 2.64 A at 110 °C and at 2.46 A at 150 °C, against 3.17 A at 20 °C on the same curves. So heat takes 23 % off at
    150 °C, where the limit allows 39 %, and the 150 °C figure is 1.45 times the 1.7 A need. TDK marks the graphs "for
    reference only" and does not guarantee them, so they count as typical curves. Calculation:
    `mcu-calculations/smps_inductor_hot_saturation.py`, with tests. Record: passives doc §3 and §8 item 5. The question
    for TDK is not needed for this limit. A bench measurement stays possible if the owner wants a figure for the
    boards themselves.
  - **To-do 4, Molex rating.** The two committed Molex sheets still disagree: the part sheet gives −40 to +105 °C
    (`2012670005_C565324.pdf`, p. 1) and the family datasheet gives −30 to +85 °C for series 201267
    (`Molex-USB-Type-C-family_987651-4081.pdf`, p. 5). The committed customer drawing has no temperature note. Two sheets
    name the deciding document: the part sheet lists "Product Specification 2012670005-000 (PDF)" on Molex's page for the
    part, and note 3 of the drawing reads "PRODUCT SPEC REFER TO PS-201267-001". By hand: download the product
    specification, read the operating temperature, and save it as `datasheets/2012670005-product-specification_Molex.pdf`
    (to commit it is the owner's choice, as with the drawing). If it does not settle the figure, the question to send Molex:
    "For part 2012670005, your part detail sheet gives an operating temperature of −40 to +105 °C and your USB Type-C family
    datasheet 987651-4081 gives −30 to +85 °C for series 201267. Which range applies to this part?" The working value stays
    +85 °C.
  - **To-do 5, drive level at LSEDRV = 11 [analysis, 2026-12-11].** Calculation: `mcu-calculations/lse_crystal_drive_level.py`,
    with tests. **[crystal change, 2026-12-11]:** Y2 is now the Micro Crystal CM7V-T1A at 6 pF, and the script computes for
    it. The entries below keep the ABS07AIG's figures, struck where the new part changes them. The last entry gives the new
    figures.
    - **No published figure settles it.** ST gives no oscillation amplitude for the LSE. DS13311 Table 38 gives Gm_crit_max and
      a typical supply current only.
    - **The pass limit.** With the crystal at its rated load, drive level = gm_crit × Vpp² / 8, where Vpp is the peak-to-peak
      voltage at OSC32_IN. ~~The crystal reaches its 0.5 µW maximum at **2.04 V** for the guaranteed 80 kΩ, and at 1.91 V for
      the 92 kΩ estimated at 150 °C [inferred, crystal research doc]. Its 0.1 µW typical figure is at 0.91 V.~~
    - **ST's own formula is less strict.** ~~AN2867 Rev 25 §3.5.2 counts CL1 + Cs/2 = 7.25 pF at the pin, where the rated load
      puts 2 × CL = 14 pF there. By ST's formula a swing as large as the 3.6 V supply gives 0.42 µW (0.48 µW at 92 kΩ), so
      no setting could exceed 0.5 µW. The two figures differ 3.7 times.~~ The pass limit uses the stricter one, and the
      script's docstring gives the reason.
    - **The supply current does not settle it.** ~~An estimate from ST's typical LSE current keeps the drive level inside
      0.5 µW at LSEDRV = 00 and 01. At 10 and 11 it does not exclude a swing above 2.04 V [inferred: typical current, ideal
      amplifier].~~
    - **The bench check.** On the first board, measure the swing at OSC32_IN at LSEDRV = 10 and at 11, at 25 °C and hot, with
      a probe of at most 1 pF. ST recommends 0.1 pF for the LSE, because the pin is very sensitive to load capacitance
      (AN2867 §3.5.2). Pass: ~~at most 2.04 V peak to peak~~ at most **3.02 V** peak to peak [crystal change, 2026-12-11].
    - **No series resistor.** Y2, C35 and C36 are the only parts on the two oscillator nets (`kicad/connections.csv`), so
      there is no pad for the series resistor of AN2867 §3.5.3. The LSEDRV setting is the only control.
    - **A change while the oscillator runs** is in question between two ST documents. The owner's ruling of 2026-12-11
      keeps firmware clear of the question: one setting, written before the LSE starts (§5, D5, which also has the two
      ST passages).
    - **Search [search, 2026-12-11]:** four 3.2 × 1.5 mm crystals with a 1.0 µW maximum close this check on their
      printed 25 °C figures, each at a 6 pF load. The one in stock is Micro Crystal CM7V-T1A: its limit is 3.61 V where
      the present part has 2.04 V, and it needs 3 pF load capacitors. The choice of the crystal is the owner's (crystal
      research doc, "LSE drive level: crystal search (2026-12-11)"). ~~Until the owner rules, the to-do and its 2.04 V
      limit stay.~~ **Ruled [user, 2026-12-11]:** the owner took the CM7V-T1A with 3 pF load capacitors (§5, the crystal
      change).
    - **With the CM7V-T1A [crystal change, 2026-12-11; analysis]:**
      - **At 25 °C the printed figures close the check.** Micro Crystal prints a 70 kΩ maximum and a typical C0 of 1.2 pF,
        both for 25 °C. With them gm_crit is 0.615 µA/V, and the crystal reaches its 1.0 µW maximum at **3.61 V**. The supply
        is at most 3.6 V. So at 25 °C no LSEDRV setting can put more than 1.0 µW into the crystal.
      - **The margin is 0.006 V, and it rests on a typical C0.** Each 0.1 pF of C0 above 1.2 pF lowers the limit by 1.4 %.
      - **Hot, the figures rest on an estimate.** Micro Crystal prints no ESR for a hot crystal. The estimate is 100 kΩ:
        the 70 kΩ times 1.43, the upper end of the rise from 25 to 150 °C in another maker's typical data [inferred,
        crystal research doc]. At 100 kΩ the crystal reaches 1.0 µW at **3.02 V**. That is the pass limit, cold and hot.
      - **ST's own formula** counts CL1 + Cs/2 = 5.25 pF at the pin, where the rated load puts 2 × CL = 12 pF there. By it
        a swing as large as the 3.6 V supply gives 0.19 µW (0.27 µW at 100 kΩ). The two figures differ 5.2 times, and the
        pass limit uses the stricter one.
      - **The supply current.** The estimate from ST's typical LSE current keeps the drive level inside 1.0 µW at every
        setting on the 25 °C figures. At 100 kΩ it keeps LSEDRV = 00, 01 and 10 inside 1.0 µW. It does not exclude more
        than 1.0 µW at LSEDRV = 11 [inferred: typical current, ideal amplifier].
      - **The to-do stays open as the bench measurement.** The figures do not cover LSEDRV = 11 with a hot crystal.
  - **To-do 6, XAL5030 land pattern.** The committed sheet has no dimension or land-pattern drawing: its four pages hold
    ratings, curves and packaging. By hand: from Coilcraft's XAL5030 page, save the drawing with the recommended land
    pattern as `datasheets/XAL5030-land-pattern_Coilcraft.pdf`. The layout agent then checks the KiCad footprint
    `L_Coilcraft_XAL5030-XXX` against it.
    **Search [search, 2026-12-11]:** the sheets of Bourns SRP5030CA-2R2M and Codaca VSEB0530H-2R2MC print land patterns
    that agree with the footprint's pads to 0.1 mm at each pad edge (power-path §3.6). That does not check the footprint
    against Coilcraft's drawing, so the to-do stays open.
- **Mandatory bench tests.**
  - IEC 61000-4-2 ESD on a prototype, at the connector shell, VBUS, D+ and D− (`2026-12-05-mcu-usb-c-parts.md` §4).
  - 125 °C oven soak at 1.2 A out, 3V3 hole loaded (`2026-12-05-mcu-power-path-parts.md` §7 item 4). It decides whether the 225 mA figure
    relaxes. It also checks that the board next to the regulator stays ≤ 150 °C for TI's X8L output capacitor
    (`2026-12-05-mcu-passives.md` §6) and for the 150 °C passives and 155 °C resistors in the regulator zone (passives doc §5).
  - **USB hot-plug and OVP re-enable** [Final review fix, 2026-12-06]: hot-plug a 5.25 V source and a 5.5 V source through a 1–2 m
    cable and watch OUT and FLT; after a forced OVP trip, check that the switch re-enables at each source voltage. Repeat with C50
    removed. This checks C50's value and the C39 ringing (`2026-12-05-mcu-usb-c-parts.md` §5.3 item 4).
  - **Soft start and the gate-enable window** (`2026-12-05-mcu-power-path-parts.md` §3.2, bench item 3): it stays mandatory with the
    approved 100 nF soft-start capacitor [user, 2026-12-06, short list].
- **Recommended bench check [proposed, Task 7c, 2026-12-06].** It awaits the owner and is not one of the mandatory tests above.
  - **PGOOD and FLT with VBUS absent:** TI does not specify PGOOD with the chip unpowered; check what the USB_POWER_GOOD and
    USB_FAULT holes read through a pull-up with no VBUS (`2026-12-05-mcu-usb-c-parts.md` §5.3 item 4, "Pins").
