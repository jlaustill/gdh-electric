# mcu-stm32h725 — power path parts (Task 2, revised after review, 2026-12-05)

Companion to:
- `2026-12-05-mcu-footprint-design.md` (§3 GND holes and SWD, §6 power input);
- `2026-12-05-mcu-circuit-blocks.md` (B16, §5 budget);
- `2026-12-05-mcu-usb-c-parts.md` (§5 VBUS);
- the plan `docs/superpowers/plans/2026-12-05-mcu-component-selection.md` (Task 2).

**Status (2026-12-06):** the owner decided every open item in §0 and approved the power path parts as picked. Decided items
are tagged **[user, 2026-12-06]**. The research, alternatives and options below stay as the record of why. A **[proposed]** tag
that remains marks Claude's proposal the owner did not decide separately (the thermal layout constraints in §3.7, the bench items).

Provenance tags:
- **[datasheet]** = read from a maker PDF (page counts PDF pages; table named where there is one).
- **[listing]** = a distributor or LCSC page.
- **[snippet]** = a web-search summary I did not open.
- **[analysis]** = my own arithmetic or reasoning.
- **[bench]** = cannot be shown from datasheets, needs a test.
- **[review]** = found by the Task 2 reviewer and checked by me.

Proposed parts' datasheets are in `modules/mcu-stm32h725/v0.0.1/datasheets/`. The sheets of the candidates that were not
chosen are not kept in the repo; §8 gives each one's document number so it can be found again. The heat and loss calculations
are committed in `docs/superpowers/specs/mcu-calculations/` [Final review fix, 2026-12-06].

## 0. Owner decisions (decided 2026-12-06)

**Decided [user, 2026-12-06]:**
- **D1, 3V3 hole current (option A).** The 3V3 hole is rated **500 mA up to Ta 120 °C, with derating above 120 °C**. Until the
  oven soak (§7 item 4) the module publishes the conservative figure **225 mA at Ta 125 °C**. The figure is relaxed if the soak
  data allows. The two model figures below stay as context: model A (this doc's §3.7) gives about 0.355 A at 125 °C, and
  model B (θJB 24.4 °C/W plus board-to-air, found in the Task 2 re-review) gives about 0.225 A. The published figure takes the
  lower one. This replaces the 350 mA proposal below.
- **D2, rail-GND blocking (option b).** Two DMN3404LQ-7 low-side MOSFETs in the rail-GND leg (§2.5). The USB-only cost is
  documented on the silkscreen and in the README with this text: **"USB-only: use the GND holes"**. With USB-only power and the
  + row undriven, the rail GND row is not a return path.
- **Parts approved as picked:** TI TPS62903-Q1 buck (TPS62902-Q1 stays the drop-in on the same footprint), two TI LM74700-Q1
  ideal-diode controllers, DMN3404LQ-7 for all four MOSFET positions, ST SM6T6V8CAY VIN TVS (5.8 V stand-off as picked), and
  the configuration in §3.2 and the EN divider and gate network values in §3.6.

The text below is the original research record. Where a **[proposed]** tag in the items below carries a decided item, the
decision above wins.

**Lead item (decided as D1 above): at Ta 125 °C, worst-case MCU silicon cannot always hold Tj ≤ 140 °C, at any clock (§3.7).**
- **The floor.** DS13311's worst-case SMPS current at Tj 140 °C has a floor that no clock setting removes:
  - **67 mA** running at VOS3, 25–60 MHz, all peripherals off (Table 24, p. 128). At VDD 3.3–3.4 V that is
    **0.22–0.23 W**, which raises Tj by 9.9–10.2 °C at θJA 44.8 °C/W (Table 139, p. 275).
  - **50 mA** in Stop with every domain in DStop, SVOS5 (Table 30, p. 132): **0.17 W**, +7.4–7.6 °C.
  - Only the DStandby modes are lower (9.8 mA or less, Table 30). In those modes the CPU domain is off, so they are
    not running modes.
- **The consequence.** The MCU has 15 °C of headroom (140 − 125). So a board raised by more than about **5 °C** by
  the power path leaves worst-case silicon above Tj 140 °C even at 25 MHz. For VOS3 at 170 MHz with all
  peripherals on (93 mA, 0.31 W), the limit is about **1.3 °C**. The power path's own board rise is:
  - **1.4–5.6 °C** at the 0.77 A policy point (3V3 hole at 500 mA);
  - **2.9–11.4 °C** at 1.2 A.
  The range runs from the h = 20 W/m²K two-sided case to the h = 10 W/m²K one-sided case.
- **How big the shortfall is.** With worst-case silicon at the 25 MHz floor and the pessimistic coupling, the
  highest ambient that holds Tj 140 °C is:
  - **124.3 °C** at 0.77 A;
  - 118.5 °C at 1.2 A;
  - 120.6 °C at 0.77 A for 170 MHz with all peripherals on.
  The shortfall is a few degrees of ambient, not a broken design. The SMPS maxima are extrapolated (Table 24
  note 3), and typical silicon draws far less.
- **Levers, with numbers (§3.7):**
  1. **Derate the 3V3 hole at high ambient.** Under the pessimistic coupling at Ta 125 °C, the hole may carry at
     most:
     - 0.44 A for the 25 MHz floor;
     - 0.355 A for VOS3 170 MHz with peripherals off.
  2. **Thermal design.** Using θJB 24.4 °C/W (Table 139), the board-to-air resistance of a uniform board must be
     ≤ (15 − P_MCU × 24.4) / (P_MCU + P_path). At the floor that is **≤ 21 °C/W at 0.77 A** and **≤ 14 °C/W at
     1.2 A**. The estimate for this board alone is 6.3–25.2 °C/W. Heat leaving through the plated holes into the
     carrier or breadboard is what closes the gap. The oven soak measures it.
  3. **Regulator efficiency and placement.** Typical rather than maximum RDS(on) saves about 0.024 W at 0.77 A. Even
     a 95 % path would only cut the pessimistic rise from 5.6 to about 3.4 °C. Placement (§3.7 constraints 1–3)
     keeps the local rise at the MCU below the board average, by an amount not yet quantified.
  4. **Accept a lower guaranteed ambient for worst-case silicon:** 124 °C at 0.77 A, or 120 °C with 170 MHz and
     all peripherals on.
- **[proposed], superseded by D1 above (owner: 500 mA to Ta 120 °C, published 225 mA at 125 °C until the soak):**
  - Specify the 3V3 hole as **500 mA up to Ta 120 °C, falling linearly to 350 mA at Ta 125 °C**. This assumes
    worst-case silicon at VOS3 170 MHz, VDD 3.3 V and the pessimistic coupling. At 120 °C it covers all
    peripherals on (0.31 W); at 125 °C it covers peripherals off (0.244 W). I/O drive power (Table 139 note,
    P_I/O) comes on top.
  - Make lever 2's ≤ 21 °C/W a pass criterion of the oven soak (bench item 4).
  - Keep the closed-loop DTS policy for typical silicon.
- **Correction to flag for the selection doc** (§4.2): its "~170 MHz at best" assumed no other
  heat source on the board. With the 3V3 hole loaded, that holds only with the derating above. [Final review fix, 2026-12-06:
  §4.2 now carries a one-line pointer to decision D1.]

1. **Module turned 180° (Focus 3): FAIL as currently drawn (§2.5).**
   - The module's ICs survive −5.5 V on VIN only when the module is the only ground connection.
   - Any second ground path shorts the rail supply through the module's ground copper. Examples: a USB host, a
     breadboard supply powered from the same PC, an ST-Link on SWD, or a jumper from any of the 12 signal-row GND
     holes.
   - Options, each with trade-offs (§2.5):
     - (a) rely on the rail supply's current limit;
     - (b) **[user, 2026-12-06]** two parallel low-side reverse-blocking MOSFETs in the rail-GND leg (DMN3404LQ-7). They
       add ≤ 37 mV of ground offset at 1.2 A out.
       - **Cost (USB-only power):** while nothing drives the + rail row, the FETs are off. The rail GND row is then
         **not a return path at all**.
       - A peripheral fed from the 3V3 hole and grounded on that row floats up until its return current finds
         a path through I/O protection diodes into MCU pins, which DS13311 limits to −5/+0 mA per pin and ±25 mA in
         total (Table 11, p. 115).
       - The row works as a return again once the + row carries about 3 V or more, for example with the 3V3 hole
         jumpered to it.
       - No gate drive or purpose-built part was found that removes this cost safely (§2.5). **Decided (D2): the owner
         accepted option (b) and documents it on the silkscreen and in the README ("USB-only: use the GND holes").**
         Option (a) was the alternative and is not taken;
     - (c) a footprint key. The symmetric geometry allows none on a breadboard.
2. **Regulator: TI TPS62903-Q1 [user, 2026-12-06], with TPS62902-Q1 as a drop-in on the same footprint.**
   - Both are leadless (VQFN-HR 2.2 × 2.0 mm, wettable flanks).
   - **Why leadless (corrected): Focus 4, not heat** (§3.3).
     - The leaded Grade 1 parts found either turn their low-side FET on above the set point, so they sink from a
       supply driving the 3V3 hole (AP64350Q at +5 %, AP63203Q at +10 %);
     - or they need ≥ 4.5 V in (TPS54340-Q1);
     - or they guarantee specifications only to Tj 125–135 °C.
   - **Trade for the owner.**
     - **AP64350Q** (SO-8EP, leaded, 40 V input) holds about 1.4 A at Ta 125 °C on its own curve. It would also
       survive a 24 V VBUS fault without an OVP switch. It fails Focus 4 unless the 3V3 hole is declared "never
       back-drive".
     - **TPS62903-Q1** passes Focus 4 cleanly but is leadless and rated 19.5 V.
   - **Sourcing as seen 2026-12-05:**
     - TPS62902: 0 at LCSC, 0 at DigiKey (restock 08-Jul-2027).
     - TPS62903: 2,808 at LCSC at $12.25 each in ones (about 5.5× DigiKey's $2.24); 0 at DigiKey (restock
       07-Jan-2027).
3. **ORing: keep both TI LM74700-Q1 ideal-diode controllers [user, 2026-12-06]**, each with an N-MOSFET.
   - Task 3's TPS25940A-Q1 cannot replace the VBUS-side one. It lets about 0.9–3 A flow backwards before its
     −55…−77 mV reverse trip (§2.6).
   - The VBUS stack is in series: **connector → SM6T22AY (D3) + 6.8 µF (C39) at the connector (owner decision B, USB-C doc
     §5.3 item 3) → TPS25940A-Q1 (OVP) → SM6T7V5AY (D2) + 1 µF (C46) on OUT → LM74700-Q1 + MOSFET → ORed node.**
     [Final review fix, 2026-12-06: the connector-side parts added. D2 decided [user, 2026-12-06]: SM6T7V5AY, with lockout
     option 2 and the ERA-6AEB divider, USB-C doc §5.3 item 4, "Coupled owner decision".]
4. **MOSFET [user, 2026-12-06]: Diodes DMN3404LQ-7** (AEC-Q101, LCSC C461021, 2,735 in stock) for all four positions: two
   in the ORing and **two in parallel on the low side**. With one low-side FET and the original 10 k gate resistor,
   the stacked corner reaches ≈ 151 °C, over its 150 °C rating (§2.4).
   - Vishay SQ2318CES-T1_GE3 is the alternate (not chosen). It is rated 175 °C, but it is not on LCSC, and at the low side's
     ≈ 4.3 V gate drive its RDS(on) comes only from a typical curve (§2.4).
5. **VIN TVS: ST SM6T6V8CAY (bidirectional), across the VIN and rail-GND pins [user, 2026-12-06].**
   - LCSC C1854502 showed **0 in stock**.
   - The stand-off question (§4) was not decided separately. The owner approved the part as picked, so the 5.8 V stand-off stands.
6. **Thermal layout constraints.** At 1.2 A the power path makes ≈ 0.45 W (USB-powered, the worse case). That can
   lift the board 2.9–11.4 °C and cut the MCU's allowance from 0.33 W to about 0.08–0.27 W (§3.7). Below the
   0.22 W floor, worst-case silicon cannot hold Tj 140 °C at any clock: see the lead item.
7. **USB-only power cannot be limited to 500 mA by anything here** (§6, item 5).
8. **Bench items** (§7).
9. **Corrections for Task 3** (§2.6):
   - Its §5.4 sentence "Task 2 may use that [TPS25940 reverse blocking], or its own ORing" must become "keep the
     ideal diode".
   - Under the junction-temperature rule (§1.1), TPS25940A-Q1 is *conditional*: its EC tables stop at Tj 125 °C, and
     it runs at about 127–128 °C [review].

## 1. Requirements used

| Item | Value | Source |
|---|---|---|
| Regulator output | **≥ 1.2 A continuous, rated at Ta 125 °C** (worst totals ≈ 0.88–0.92 A plus margin) | Controller update after the Task 1 review (supersedes the blocks doc's 1.5 A) |
| Output window | 3.0–3.6 V at all loads | blocks doc B16; DS13311 Table 13 |
| Inputs | VIN 5 V nominal from the rail; USB-C VBUS 5 V; diode-ORed into one regulator | footprint doc §6 [user] |
| Reverse polarity | Module turned 180° (VIN and rail GND swapped) survives indefinitely, **including when the module has other ground connections** | footprint doc §6 [user]; Review Focus 3 |
| Reverse current | none from VIN into VBUS (laptop) or from VBUS into the rail | Review Focus 2 |
| Output driven | another supply holds the 3V3 hole at up to 3.6 V | Review Focus 4 |
| Tolerance Task 3 requires of Task 2's input parts | must tolerate **≥ 6.5 V DC, ≥ 8.36 V (D2's maximum breakdown) and ≥ 12.0 V transient** (125 °C figures) behind the OVP switch [user, 2026-12-06: lockout option 2 with the ERA-6AEB divider and D2 SM6T7V5AY, USB-C doc §5.3 item 4; with the first D2 pick, SM6T6V8AY, the figures were 7.55 V and 11.1 V]; with a TVS only, 15.2 V at 275 A 8/20 µs at 125 °C [analysis: 14.4 V × (1 + 5.7×10⁻⁴ × 100), SM6TY Table 2, p. 3] | USB-C doc §5.3–5.4 |
| Temperature | Ta −40…+125 °C; AEC-Q100 Grade 1/0 on the orderable code; junction rule in §1.1 | global constraints |

### 1.1 Junction-temperature rule (applied to every part)

At Ta 125 °C, plus the local board rise (§3.7), compute Tj from the part's own dissipation. Then classify:

- **Pass:** Tj stays inside the range over which the datasheet's **electrical characteristics are guaranteed**.
- **Conditional:** Tj is above that range but inside the recommended or absolute operating junction limit. The part
  works, but its specifications are not guaranteed and its lifetime is derated where the datasheet says so.
- **Fail:** Tj is above the recommended operating limit, or above the absolute maximum.

For discretes (MOSFET, TVS), which give 25 °C specifications plus curves, the limit is the rated Tj maximum, with
margin.

| Part | EC range / recommended Tj | Tj at Ta 125 °C | Class |
|---|---|---|---|
| TPS62903-Q1 / TPS62902-Q1 | EC to 165 °C (p. 6, p. 20) / 165 °C (p. 5) | 146–153 °C at 1.2 A (§3.3), + board rise | **Pass** |
| LM74700-Q1 | EC to 125 °C (p. 6) / 150 °C, lifetime derated above 125 °C (p. 5) | 125.1 °C self-heating (0.7 mW × 189.8 °C/W); ≈ 128–137 °C with the local board rise | **Conditional.** It carries no load current; the parameters that matter (reverse threshold, POR) are guaranteed only to 125 °C |
| DMN3404LQ-7 | Tj max 150 °C (p. 2) | Stacked corner: VIN 4.4 V, 1.2 A out, top board rise 11.4–11.8 °C, minimum pad. ORing ≈ 145 °C; low side, two in parallel, ≈ 140 °C (§2.4) | **Pass.** Margin ≈ 5 °C (ORing) and ≈ 10 °C (low side), using the board-average rise; the power group runs above average. A drain pour on the ORed node takes the ORing FET to ≈ 141 °C. Check in the oven soak. *A single low-side FET with the 10 k gate resistor reached ≈ 151 °C, a fail [review]* |
| SM6T6V8CAY | Tj op 150 °C (p. 2) | leakage only | **Pass** |
| TPS25940A-Q1 (Task 3) | EC to 125 °C (p. 6–7) | ≈ 127–128 °C [review] | **Conditional** (for Task 3) |
| LMR33620-Q1 | EC to 125 °C (p. 6) | > 140 °C | Conditional; 0 A guaranteed |
| LM74202-Q1 | recommended Tj ≤ 125 °C (p. 4) | ≈ 135 °C | **Fail** |
| A6986 | EC to 135 °C (p. 13), operation to 150 °C | > 140 °C at 1.2 A | Conditional |
| AP64350Q | EC Tj −40…+150 °C (p. 6) | within, by its derating curve (p. 13) | Pass thermally; fails Focus 4 |

## 2. ORing and reverse polarity

### 2.1 Candidates, ranked

| Rank | Part | What it is | Input / absolute maximum | Reverse polarity | Qualification and temperature | Package | Verdict |
|---|---|---|---|---|---|---|---|
| **1** | **TI LM74700-Q1 ×2** (LM74700QDBVRQ1) **+ N-MOSFET ×2** | Ideal-diode controller, purpose-built for ORing (§10.2, p. 22) | ANODE 3.2–65 V (3.9 V start-up, p. 1); operating min **4 V** in the table (p. 6); ANODE abs. max ±65 V; CATHODE−ANODE −5…+75 V (p. 5) | **−65 V** (p. 1, p. 5) | **AEC-Q100 Grade 1, −40…+125 °C ambient** (p. 1); EC to Tj 125 °C (p. 6); recommended Tj to 150 °C (p. 5) | SOT-23-6, leaded | **[proposed].** Conditional under §1.1. LCSC **C2941042, 1,836 in stock**, seen 2026-12-05 |
| 2 | TI LM74700D-Q1 | Same controller | same (p. 1) | −65 V | Grade 1 (p. 1) | **SOIC-8**, easiest to rework | Same silicon in a larger leaded package. Stock not checked |
| 3 | TI LM74703-Q1 / LM74704-Q1 | Same core, adds a FETGOOD output | 3.2–65 V (p. 1) | −65 V (p. 1) | Grade 1 (p. 1) | SOT-23-8 | Not needed: nothing reads FETGOOD. Not examined further |
| 4 | TI LM74202-Q1 ×2 | Integrated ideal diode: back-to-back FETs, OVP, current limit | **4.2–40 V operating** (p. 5), POR 3.89–4.14 V (p. 5); abs. max ±42 V (p. 4) | −40 V (p. 1) | Grade 1 (p. 1), **recommended Tj max 125 °C** (p. 4) | HTSSOP-16, leaded | **Fails §1.1.** RON up to 265 mΩ at 125 °C (p. 6) gives 0.25 W at 0.97 A, +9.6 °C at 38.6 °C/W (p. 4) [analysis]. The 4.2 V minimum is also tight against a sagging VBUS |
| — | TI LM74701-Q1 | Same family, integrated VDS clamp | 3.2–65 V | −33 V | Grade 1 (p. 1) | SOT-23-8 | Its extra feature (no input TVS for ISO7637) does not apply here. Not examined |

Near-misses and rejects:

| Part | Why not |
|---|---|
| TI **TPS2116** (old design) | No automotive version: `ti.com/lit/ds/symlink/tps2116-q1.pdf` returned an HTML 404 page. **TA −40…+105 °C** (p. 4). VIN abs. max **6 V** (p. 4), below the TVS breakdown of 6.45 V min. No negative-input rating (−0.3 V, p. 4). |
| TI **LM66100-Q1** | Grade 1 (p. 1), −6 V reverse standoff, purpose-built for ORing. **VIN abs. max 6 V** (p. 4), below the 6.45 V minimum breakdown of either SM6T6V8 TVS. Fails on both inputs. In comparator mode, reverse current can reach 0.5–1 A before it blocks (IRCB, p. 5). |
| TI TPS2121 / TPS2117 / LM66200 | No -Q1 datasheet: each `…-q1.pdf` URL returned a 404. |
| TI LM73100 | Catalog grade only (2.7–23 V, −15 V) [snippet]; `lm73100-q1.pdf` returned a 404. |
| TI TPS25940A-Q1 as the VBUS ORing element | Reverse trip −55…−77 mV with RON 26–64 mΩ: a DC back-feed of up to about 0.9–3 A (§2.6). |
| Two Schottky diodes | Not purpose-built. About 0.4–0.5 W in the conducting diode at 1 A. mA-range leakage at 125 °C [general knowledge] is a reverse current into the other source. |
| P-MOSFET reverse polarity + a 5.5 V mux | Discrete construction; the mux candidates all have a 6 V maximum. |

### 2.2 How the proposed ORing works

- Each input has its own LM74700-Q1 and N-MOSFET.
- The MOSFET's source is on the input (ANODE) and its drain on the shared node (CATHODE), so its body diode points
  toward the node.
- The controller drives the gate from its charge pump to hold the drop near 20 mV (V(AK REG) 13–29 mV, p. 6).
- When the node rises above an input, the controller pulls the gate down within 0.45 µs typical, 0.75 µs maximum
  (p. 7). The reverse-biased body diode then blocks.
- The higher input feeds the node. EN is tied to ANODE.

Series stacks:
- **VIN pins → SM6T6V8CAY (across VIN and rail GND) → LM74700-Q1 + MOSFET → ORed node.** The rail-GND pins reach
  module ground through the low-side MOSFET (§2.5, option b).
- **USB-C VBUS → SM6T22AY (D3) + 6.8 µF (C39) at the connector (owner decision B) → TPS25940A-Q1 (Task 3 OVP) →
  SM6T7V5AY (D2, decided [user, 2026-12-06]: USB-C doc §5.3 item 4, "Coupled owner decision") + 1 µF (C46) →
  LM74700-Q1 + MOSFET → ORed node.** [Final review fix, 2026-12-06: connector-side parts and the D2 status added; D2 updated in
  Task 7c.]
- **ORed node → TPS62903-Q1 → 3.3 V rail.**

### 2.3 Verification of the top pick (LM74700-Q1 + DMN3404LQ-7)

Load current in each ORing MOSFET: 0.97 A at 1.2 A out (1.2 A × 3.3 V / 93 % / 4.4 V) [analysis].

| Check | Result | Citation |
|---|---|---|
| AEC-Q100 / Q101 on the exact code | **Pass.** LM74700QDBVRQ1 is a -Q1 orderable, Grade 1 −40…+125 °C ambient. DMN3404LQ-7 is listed as "Automotive" in the ordering table, and the datasheet states AEC-Q101 for that code | LM74700-Q1 p. 1; DMN3404L p. 1 |
| Dissipation and Tj at Ta 125 °C | Controller: 130 µA × 5 V ≈ 0.7 mW (IQ max, p. 6), +0.12 °C. MOSFET: 0.97² A² × 28 mΩ (max at VGS 10 V, 25 °C, p. 3) × 1.75 (Fig. 5 normalised RDS(on) at 150 °C, p. 4) = **0.046 W**, +8 °C at 173 °C/W (minimum pad, p. 2), Tj ≈ 133 °C before board rise, **≈ 145 °C** at the top board rise (11.4–11.8 °C). It is ≈ 141 °C at 90 °C/W with a 1 in² drain pour on the ORed node (p. 2 note 7) | [analysis]; §1.1 |
| Reverse polarity, module the only ground (Focus 3, part 1) | **ICs pass.** Details below this table | LM74700-Q1 p. 5, 7, 14 |
| Reverse polarity, any second ground path (Focus 3, part 2) | **FAIL as drawn**; options in §2.5 | §2.5 |
| No reverse current either way (Focus 2) | **Pass.** Details below this table | as cited |
| Output driven to 3.6 V (Focus 4) | A driven 3V3 that back-feeds the node through the regulator (§3.4) is blocked here: the node is above both ANODEs, so both controllers are in reverse-blocking mode | [analysis] |
| VBUS node limits | **Pass** with margin: 65 V controller, 30 V MOSFET (DMN3404LQ, p. 1) or 40 V (SQ2318CES), against 12.0 V (OVP case, D2 SM6T7V5AY; 11.1 V with the first D2 pick) or 15.2 V (TVS-only). The ORing alone also survives a sustained 24 V; the regulator does not (§3.5) | p. 5 |
| Start-up and low input | Details below this table | LM74700-Q1 p. 6, 13 |

**Focus 3 details (module the only ground).**
- LM74700-Q1:
  - ANODE abs. max −65 V, recommended −60 V (p. 5).
  - With USB at +5 V, CATHODE−ANODE = 10.5 V. That is inside −5…+75 V (abs., p. 5) and ANODE−CATHODE ≥ −70 V
    (recommended, p. 5).
  - EN tied to ANODE meets the rule "EN to GND, V(ANODE) ≤ 0 V: V(ANODE) … 65 + V(ANODE)" (p. 5).
  - GATE is held at ANODE in reverse-protection mode (Figure 9-2, p. 14) [review].
  - CATHODE sink current ≤ 2.06 µA (p. 7).
- MOSFET:
  - VDS = 10.5 V against its 30 V rating; the body diode is reverse-biased.
  - IDSS ≤ 1 µA at 30 V, 25 °C (DMN3404L p. 3). **No hot IDSS is given.** SQ2318CES gives ≤ 50 µA at 40 V, 125 °C
    (p. 2).

**Focus 2 details (reverse current).**
- The gate is pulled off when V(AK) < −11 mV (−17…−2 mV, p. 6), within 0.75 µs (p. 7).
- The datasheet states "zero DC reverse current flow" (p. 1).
- What remains flowing back into the blocked source:
  - MOSFET leakage (above). **DMN3404LQ-7 gives IDSS only at 25 °C (≤ 1 µA, p. 3), so its hot leakage is
    unbounded by its datasheet.** SQ2318CES's ≤ 50 µA at 125 °C (p. 2) is indicative only, since it is a
    different die. Hot leakage into the blocked input is a bench measurement (bench item 3);
  - CATHODE current ≤ 2.2 µA (p. 7).
- Each controller draws its 80–130 µA quiescent current from its own input (p. 6). That is a load, not a back-feed.

**Start-up and low input.**
- Operation is guaranteed from ANODE = 4 V (p. 6). Start-up needs ANODE ≥ 3.9 V max (POR rising, p. 6). Running
  continues down to the falling POR, 2.2–3.1 V (p. 6).
- The gate also waits for the charge-pump UVLO (p. 13). Until then, load current flows in the body diode: about
  0.75 V × 0.97 A = 0.73 W, +126 °C at 173 °C/W (DMN3404L VSD p. 3) [analysis]. That cannot be sustained.
- **Mitigation:** the regulator's EN divider (§3.2) keeps the load off until the node is about 4 V. Bench item 3
  checks the remaining window.

### 2.4 MOSFET requirements and the chosen part [user, 2026-12-06]

**Requirements:**
- N-channel, AEC-Q101.
- VDS ≥ 20 V: it sees ≥ 10.5 V in reversal, plus surge margin.
- **VGS rating ≥ 15 V.** In the ORing the gate rises up to about 14 V above the source. LM74700-Q1 recommends an
  "external MOSFET max VGS rating ≥ 15 V" (p. 5); its charge pump turns off at 11.6–13.9 V (p. 7). In the low-side
  position the gate sees the VIN TVS clamp, up to about 15 V.
- RDS(on) ≤ 30 mΩ at VGS 10 V and ≤ 45 mΩ at VGS 4.5 V, at 25 °C. The 4.5 V figure matters for the low side,
  which is driven from VIN.
- Tj max ≥ 150 °C.
- Leaded.

| | **Diodes DMN3404LQ-7 [user, 2026-12-06]** | Vishay SQ2318CES-T1_GE3 (alternate) |
|---|---|---|
| Qualification | AEC-Q101, "Automotive" code (p. 1) | AEC-Q101 (p. 1) |
| VDS / VGS | 30 V / ±20 V (p. 1–2) | 40 V / ±20 V (p. 1) |
| RDS(on) max, 25 °C | 28 mΩ at 10 V; 42 mΩ at 4.5 V (p. 3) | 31 mΩ at 10 V; 36 mΩ at 4.5 V; 63 mΩ at 10 V and 175 °C (p. 1–2) |
| Hot RDS(on) | ×1.75 at 150 °C (normalised, Fig. 5, p. 4) | 63 mΩ max at 175 °C (p. 2) |
| Tj max / θJA | 150 °C / 173 °C/W minimum pad, 90 °C/W with 1 in² copper (p. 2) | 175 °C / 166 °C/W **on a 1" square FR4 board** (p. 1, note b); no minimum-pad figure; junction-to-foot (drain) 50 °C/W |
| VGS(th) | 1.0–2.0 V (p. 3) | 1.5–2.5 V (p. 2); RDS(on) specified only at VGS ≥ 4.5 V |
| IDSS | ≤ 1 µA at 30 V, **25 °C only** (p. 3) | ≤ 50 µA at 40 V, 125 °C (p. 2) |
| Body diode VSD | 0.75 V typ, 1.0 V max at 1 A (p. 3) | — |
| Stock 2026-12-05 | **LCSC C461021: 2,735** (as seen) | LCSC not found; DigiKey 232 |

DMN3404LQ-7 is proposed because it is stocked at LCSC.
- Its weaker points are the 150 °C Tj limit and the missing hot leakage figure.
- The SQ2318CES footprint is the same SOT-23 pinout family. Confirm G/S/D order in the schematic.
- The SQ2318CES datasheet PDF has a damaged cross-reference table. A second download was byte-identical, so the
  defect is in Vishay's file.

**Low-side position (option b): corrected after re-review [analysis].**
- **The gate voltage.** The first network (10 k from VIN, 100 k gate–source) gave VGS = 0.909 × VIN, which is
  ≈ 4.0 V at VIN 4.4 V. The corrected network is **1 kΩ series and 100 kΩ gate–source**. It gives
  VGS = 0.99 × (VIN − offset) ≈ **4.3 V** at VIN 4.4 V. The 1 k still limits gate current during a VIN surge,
  since the TVS clamps VIN to ≤ 15.2 V, against VGS ±20 V.
- **RDS(on) at 4.3 V, hot, maximum.**
  - Fig. 6 (p. 4) gives typical values at 150 °C: about 69 mΩ at VGS 4 V and about 54 mΩ at 4.5 V.
  - Interpolating linearly at 4.3 V gives ≈ 60 mΩ typical.
  - Scaling to a maximum by 42/33 (the maximum and typical at 4.5 V, 25 °C, p. 3) gives **≈ 77 mΩ**.
  - The linear interpolation and the typical-to-maximum scaling are both estimates.
- **Stacked corner** (VIN 4.4 V; 0.97 A in at 1.2 A out; Ta 125 °C; top board rise 11.8 °C, conservative, since the revised path totals give 10.8–11.4 °C; minimum pad; script
  `mcu-calculations/power_path_thermal_budget.py`):

| Construction | Offset | Loss per FET | Tj | Class |
|---|---|---|---|---|
| 1 × DMN3404LQ-7, 10 k / 100 k (as reviewed) | ≈ 85 mV | 0.082 W | ≈ 151 °C | **Fail** (over 150 °C) |
| 1 × DMN3404LQ-7, 1 k / 100 k | ≈ 75 mV | 0.072 W | ≈ 149 °C | No margin |
| 1 × DMN3404LQ-7, 1 k / 100 k, 1 in² drain copper (90 °C/W) | ≈ 75 mV | 0.072 W | ≈ 143 °C | Pass. **The drain is the rail-GND island, not the ground plane**, and SOT-23 heat leaves through the drain lead. So the 1 in² (645 mm², about 16 % of this board) must be rail-GND copper with vias |
| 1 × SQ2318CES, 1 k / 100 k | ≈ 74 mV | 0.072 W | ≈ 149 °C, against 175 °C | Pass, but its 166 °C/W already assumes a 1" square board. The ×1.05 for 4.3 V against 4.5 V is from the typical "On-Resistance vs. Gate-to-Source Voltage" curve (p. 4), and ×2.03 is the 175 °C/25 °C ratio at 10 V (p. 2). Not on LCSC |
| **2 × DMN3404LQ-7 in parallel, 1 k / 100 k [user, 2026-12-06]** | **≈ 37 mV** | **0.018 W** | **≈ 140 °C** | **Pass, ≈ 10 °C margin**, minimum pad, on LCSC. RDS(on) rises with temperature, so the hotter FET sheds current and the pair shares it [standard MOSFET behaviour] |

- At the hot operating points, the offset of the pair is about 24 mV at 0.77 A out and 27 mV at 0.87 A out.

### 2.5 Module turned 180°: shared-ground analysis and options (Focus 3) [analysis]

**What happens.** Turned 180°, the module's rail-GND holes sit in the +5 V rail row and its VIN holes in the 0 V
row. Two cases:

1. **The module is the only ground connection.** Module ground follows the +5 V row, so VIN = −5 V relative to the
   module. Every part is inside its ratings (§2.3) and nothing conducts. **Pass.**
2. **Anything else ties module ground to the rail supply's 0 V.** Examples:
   - the USB-C cable to a host that shares ground with the rail supply (an MB-102 fed from the same PC);
   - an ST-Link on the outer-row SWD pins;
   - a jumper from any of the **12 signal-row GND holes** (footprint doc §3) to the breadboard's other rail.

   Then the +5 V rail flows through the rail-GND holes, the module ground plane and that other path to the supply's
   0 V. **No module part sees a damaging voltage; the rail supply is shorted through module copper.** USB is not
   needed for this. Survival then depends on:
   - **The current:** only the supply's current limit. A PC USB port allows about 1–3 A. A bench supply is set by
     the user. An ATX-type 5 V supply delivers tens of amps.
   - **The parts in series that carry it:** 3 breadboard rail contacts, the module ground copper, and the other
     path. A USB cable ground or a jumper may survive; a debugger's ground wire may not.

   **Verdict as currently drawn: FAIL.**

**Options for the owner:**

| Option | What | Result for Focus 3 | Cost |
|---|---|---|---|
| (a) Rely on the supply's current limit; rate the copper | Size module ground copper (rail-GND to signal-GND and to USB-C GND) for ≥ 3 A continuous, for a PC-port limit. Declare supplies without a current limit out of scope | Passes only for current-limited supplies; the external path (cable, debugger ground) is outside the module's control | No parts. Leaves a known way to burn a debugger ground lead or a breadboard contact. Does not meet "indefinitely" for an ATX-class rail |
| **(b) Block the rail-GND leg [user, 2026-12-06, D2]** | **Two N-MOSFETs in parallel** between the rail-GND pins and module ground. **Drains on the rail-GND pins, sources on module ground**, so the body diodes conduct normal return current (module GND → rail GND) and block +5 V on the rail-GND pins. **Gates from the VIN pins** through 1 kΩ, with 100 kΩ gate-to-source [values proposed; §2.4] | **Pass in every grounding case.** Reversed: the rail-GND pins are at +5 V and the VIN pins at the system 0 V, so VGS ≤ 0 and the FETs are off. The body diodes are reverse-biased by 5 V against VDS 30 V. The VIN-side LM74700-Q1 also sees ANODE ≈ 0 V and stays off. The module runs from USB if USB is present. With no second ground, module ground floats and nothing conducts | Two DMN3404LQ-7 + 2 resistors. **Ground offset** ≤ 37 mV (details below the table). Heat 0.036 W at 1.2 A. **USB-only cost:** with the + rail row undriven the gates sit at 0 V and the body diodes conduct only module GND → rail GND, so the **rail GND row is not a return path at all** for loads fed from the 3V3 hole (details below). The 12 signal-row GND holes stay solid |
| (c) Footprint key | Make a reversed module impossible to seat | **Not possible on a breadboard.** The module straddles one symmetric rail strip. A 180° turn swaps the rail rows and the two ends, and rail-hole phase is uniform along the strip, so the populated end's pins still land in rail holes. The outer rows land in the mirror-image columns on the other board. Only a carrier with an asymmetric connector can key it. A silkscreen orientation mark helps people, not physics | No parts; does not solve the breadboard case |
| (d) Polarity-agnostic input (note only) | An ideal-diode bridge on the rail pins, so either orientation powers the module | Would pass and also run reversed | Four elements in the power path, more loss. Not researched (no AEC-Q100 bridge controller checked) |

**Option (b) ground offset.** The rail input current is 0.97 A at 1.2 A out with VIN 4.4 V (0.85 A at 5 V). Each FET carries half. At VGS ≈ 4.3 V and Tj 150 °C, each FET's RDS(on) is about 77 mΩ maximum (§2.4), so the pair is about 38.5 mΩ. That gives **≤ 37 mV** at 1.2 A out, about 24 mV at 0.77 A and about 27 mV at 0.87 A (`mcu-calculations/power_path_thermal_budget.py`). At 25 °C the typical figure is about 16 mV (33 mΩ typical per FET).

**Option (b) with USB-only power: the rail GND row stops being a ground [review N1, analysis].**
- **What happens.** USB powers the module and nothing drives the + rail row. The gates then sit at 0 V and both
  FETs are off. Their body diodes conduct only from module GND to the rail-GND pins. A peripheral fed from the 3V3
  hole and grounded on the rail GND row needs current to flow the other way, from the rail GND row into module
  GND, and that direction is blocked.
- **Result.** The peripheral's ground floats up until its return current finds another path, usually through
  protection diodes between its ground and its signal pins into MCU pins. DS13311 limits injected current to
  **−5/+0 mA per FT pin and ±25 mA in total** (Table 11, p. 115).
- **Why it matters.** The module straddles the rail shared by both breadboards (footprint doc). Peripherals on both
  boards would naturally use that GND row, and USB-only bench use is common.
- **Exception: the + row carries ≥ ≈ 3 V.** Example: the 3V3 hole jumpered to the + row, a common way to power the
  breadboard from the module.
  - The gates then get 3.3 V × 100/101 ≈ 3.3 V, above VGS(th) ≤ 2.0 V (p. 3).
  - The FETs are on: ≤ 82 mΩ at VGS 3 V and 25 °C (p. 3), about 144 mΩ hot (×1.75), or about 72 mΩ for the pair.
  - The rail GND row is then a return in both directions.
  - The VIN-side LM74700-Q1 sees ANODE 3.3 V below its CATHODE, so it stays in reverse blocking.
  - Hazard: adding a 5 V supply to that + row later would drive the 3V3 hole to 5 V. That is a wiring error
    whatever this option does.

**Is there a gate drive that turns the FETs on whenever polarity is right, even without VIN?** The test case is
one sequence:
1. USB powers the module first.
2. A reversed rail arrives: the module is pressed in while USB is live, or the rail supply is switched on later.
3. The supply is current-limited (say 1 A) and shares ground with the USB host.

| Scheme | Result in that sequence |
|---|---|
| Gate from the ORed node (or the 3V3 rail) unconditionally | **Fails.** It turns the FETs on with the rail reversed and shorts the rail again [review] |
| Gate from the ORed node, plus a pull-down transistor that senses drain–source (or the voltage between the two rail rows) with a VBE or VGS(th) threshold (0.4–2.5 V) | **Fails.** The FETs are already on when the reversal arrives, so drain–source collapses to I × RDS(on) ≈ 11–40 mV at 1 A (the pair, cold typical to hot maximum). That is far below any VBE or VGS(th) threshold. The fault also has the same sign as a legitimate peripheral return (rail GND → module GND). The FETs stay on, and this degrades to option (a) |
| A precision current trip across the FETs (comparator, reference, latch) | **Cannot discriminate.** RDS(on) spans about 0.68–1.75× across −40…+150 °C (Fig. 5, p. 4). A legitimate 0.5 A hole return reads up to 0.5 A × 38.5 mΩ ≈ 19 mV hot. A 1 A-limited fault reads about 11–15 mV cold (the pair at about 11–15 mΩ typical, Fig. 5–6). The ranges overlap, so no threshold separates them |
| Decide before connecting: FETs off by default, turn on only if the open drain reads near 0 V | **Fails.** An unconnected or floating peripheral GND row and a reversed + row both read as "not yet driven" until current flows. A reversal that arrives after the decision (step 2) is never seen |
| MCU firmware pulses the gate and reads the drain | Not proposed. Protection would then depend on firmware (GDH boundary: protection is hardware) |

- **Purpose-built parts.** None found that conducts in both directions and blocks a reversed + row.
  - TI's AEC-Q100 reverse-polarity controllers (LM74500/01/02-Q1, LM74610-Q1, LM74700/D/03-Q1) are high-side
    ideal diodes, each deciding from its own input polarity [snippet; LM74700-Q1 datasheet read].
  - The back-to-back LM74502-Q1 blocks both directions, but it still needs a supply on its input, which here is VIN.
  - A protected low-side switch (current limit plus thermal shutdown) would thermal-cycle indefinitely in the
    reversed case. That does not meet "survive indefinitely" cleanly. Not researched further.
- **Polyfuse (PPTC) in parallel (near-miss, not researched).** To hold the 0.5 A hole return at 125 °C, it needs a
  part whose room-temperature trip is about 2–3 A. A 1–3 A PC-port fault might then never trip it
  [analysis, no datasheet read].

**Result: no scheme found; the cost is part of the owner decision.**
- **(b) as drawn, cost documented [user, 2026-12-06, D2].** Silkscreen and README text, as decided: "USB-only: use the GND
  holes". The longer form stays as the README detail: the rail GND row is a return only while the + row is ≥ 3 V.
- **Or (a).** Not taken. The rail GND row would always be a ground, at the cost of the shared-ground short.

**Decided (b) [user, 2026-12-06, D2].** It meets the owner's "survive indefinitely" rule (footprint doc §6) in every grounding case,
for two SOT-23s and two resistors, at two costs:
- a ≤ 37 mV offset on the rail-GND pins; at the in-line rail end the link between the two rail groups adds up to about
  50 mV more at 0.97 A and 125 °C (footprint doc §2) [final review, 2026-12-09; about 115 mV before the link was
  widened: user, 2026-12-10];
- the USB-only rail-GND limitation above.

### 2.6 Why the TPS25940A-Q1 cannot replace the VBUS-side ideal diode [review, checked]

- TPS25940A-Q1 blocks reverse current only when V(IN) − V(OUT) < V(REVTH) = **−77…−55 mV**. Its RON is 26–58 mΩ at
  Tj ≤ 85 °C, and up to 64 mΩ at Tj ≤ 125 °C (Table 7.5, p. 7; Task 3's `TPS25940-Q1.pdf`).
- Without the LM74700-Q1, VIN could hold the ORed node up to 55 mV above VBUS without a trip. That is a steady
  **≈ 0.9 A (55 mV / 64 mΩ) to ≈ 3 A (77 mV / 26 mΩ)** from the rail into the laptop's VBUS, a Focus 2 failure.
- The LM74700-Q1 turns off at −11 mV (−17…−2 mV, p. 6).
- **Keep both LM74700-Q1.** The TPS25940's reverse blocking is a fault backstop, not an ORing element.

## 3. 3.3 V regulator

### 3.1 Candidates, ranked against 1.2 A at Ta 125 °C and Focus 4

The continuous rating at Ta 125 °C is my bound from §3.3's method unless the datasheet gives a curve.

| Rank | Part | Input (operating / abs. max) | Qualification and temperature | Package | Continuous at Ta 125 °C | Focus 4 | Verdict |
|---|---|---|---|---|---|---|---|
| **1** | **TI TPS62903-Q1** (TPS62903QRYTRQ1) | 3–18 V / 19.5 V (p. 5) | **Grade 1 TA** (p. 1); EC and recommended Tj to **165 °C** (p. 5–6, p. 20) | VQFN-HR 9-pin 2.2 × 2.0 mm, 0.5 mm pitch, **wettable flanks**, no thermal pad (p. 1, p. 43) | **≈ 1.5 A** at θJA 97.2 °C/W (JEDEC), **≈ 1.8 A** at 73.5 °C/W (TI EVM) (p. 5) | **Pass by inference** with automatic PFM (§3.4) | **[proposed]**. LCSC C20345985, 2,808. Current limit 4–5.5 A (p. 6) needs a larger inductor |
| 2 | TI TPS62902-Q1 | same | same | same footprint | same (same RDS(on), p. 6) | same | **Drop-in**, lower current limit 2.7–3.9 A (p. 6); better technically; **0 stock at LCSC and DigiKey** |
| 3 | Diodes **AP64350Q** (AP64350QSP-13) [review] | 3.8–40 V / 42 V (p. 5) | **Grade 1 TA** (p. 1); EC Tj −40…+150 °C (p. 6) | **SO-8EP, leaded**, θJA 45 °C/W (p. 5) | **≈ 1.4 A** at 125 °C, VOUT 3.3 V, VIN 12 V, 500 kHz (Fig. 24, p. 13); 5 V in has less switching loss | **Fails:** "the low-side power MOSFET turns on when the output voltage exceeds its target by 5 %" (p. 12). 3.6 V on a 3.3 V set point is +9 % and trips it, so it sinks from the other supply | **Best leaded option.** Owner trade in §0 item 2. Would survive 24 V on VBUS unaided. Stock not checked |
| 4 | TI LMR36015-Q1 / LM61460-Q1 [review] | 4.2–60 V (LMR36015, p. 1); LM61460 36 V class | Grade 1; **EC to Tj 150 °C** (LMR36015 p. 7; LM61460 p. 1–2, p. 5) | VQFN-HR, leadless | not computed | not checked | Leadless alternatives with a high input rating; LMR36015's 4.2 V minimum is tight. Not assessed further |
| 5 | TI LMR33620-Q1 | 3.8–36 V / 38 V (p. 5) | Grade 1 TA (p. 1); **EC only to Tj 125 °C** (p. 6); "above 125 °C … degrades the lifetime" (p. 5, note 3) | VQFN-HR 3 × 2 mm | **0 A guaranteed** (§1.1); < 1.8 A to Tj 150 °C [analysis: conduction only, 75/50 mΩ typ (p. 1) × 1.5 = 0.148 W at 1.2 A against 25 °C / 72.5 °C/W = 0.345 W (p. 6)] | not checked | Conditional |
| 6 | ST A6986 | 4–38 V / 40 V (p. 6) | "AECQ100 qualification" (p. 1), **grade not stated**; EC only to **Tj 135 °C** (p. 13) | **HTSSOP-16, leaded**, RthJA 40 °C/W (p. 7) | < 1.0 A to stay ≤ 135 °C [analysis: 180/150 mΩ typ (p. 8) × 1.5 = 0.37 W conduction at 1.2 A, before switching loss] | not checked | Conditional |
| 7 | Diodes AP63203Q (AP63203QWU-7) | 3.8–32 V / 35 V (p. 5) | Grade 1 TA (p. 1); Tj 150 °C (p. 5) | TSOT-26, leaded, θJA 89 °C/W (p. 5) | ≈ 0.55 A at VIN 12 V (Fig. 76, p. 24) | **Fails:** low side turns on above 110 % (p. 23) | Fails both |

Near-misses and rejects:

| Part | Why not |
|---|---|
| TI **TLV62569** (old design) | No automotive version (`tlv62569-q1.pdf` returned a 404). Recommended Tj −40…+125 °C (p. 4). VIN abs. max 6 V (p. 3), below the TVS breakdown. |
| TI **TPS54340-Q1 / TPS54360B-Q1** [review] | Leaded HSOP-8, Grade 1 (p. 1), 42 °C/W (p. 4). **VIN minimum 4.5 V** (p. 4–5), above a loaded VBUS of about 4.4 V. Asynchronous, so it needs a Schottky. |
| TI LMR14020-Q1, TPS560430-Q1 [review] | Recommended Tj to 125 °C; TPS560430 is a 0.6 A part. |
| TI TPS62130A-Q1 / TPS6216x-Q1 | "Device temperature grade: −40 °C to 125 °C **operating junction** temperature range" (p. 1 of each). |
| TI TPS629210-Q1 | 1 A maximum (p. 1); junction-only rating −40…+150 °C (p. 1). |
| ST A6983 | AEC-Q100 with no grade stated; Tj −40…+150 °C (p. 1, p. 7); RDS(on) 0.26/0.18 Ω max (p. 8). |
| Any linear regulator | (5 − 3.3) V × 1.2 A = 2.04 W. Footprint doc §6. |
| Any part with a 6–7 V abs. max (TPS6281x-Q1, TPS62850x-Q1 class) | Below the 6.45 V minimum TVS breakdown. Not downloaded. |
| ADI/Maxim MAX20xxx, MPS MPQ, Richtek RTQ, ST L6981 | **Not checked.** |

### 3.2 Configuration [user, 2026-12-06]

- **MODE/S-CONF = 16.9 kΩ** (Table 8-1 row 7, p. 14). This gives external feedback, **1 MHz**, **output discharge
  off** and **automatic PFM/PWM**. All four settings are required:
  - Discharge off and PFM: required by Focus 4 (§3.4).
  - 1 MHz: required by the heat budget. At 2.5 MHz the 25 °C efficiency is about 92 % against 95 % (Fig. 9-52
    against 9-58, p. 37–38). The same bound as §3.3 then gives about 165 °C (JEDEC) or 156 °C (EVM) at 1.2 A
    (`mcu-calculations/regulator_heat_bound.py`, 2.5 MHz case).
  - Alternative: row 15, **95.3 kΩ** (VSET, 1 MHz, discharge off, PFM). With VSET at "249 kΩ or larger / open" it
    gives 3.3 V (Table 8-2, p. 15). It saves two resistors but cannot be retrimmed.
- **Feedback divider: 113 kΩ / 24.9 kΩ → 3.322 V** (TI's table, p. 24; VFB 0.6 V). With ±1.5 % accuracy (p. 1) and
  1 % resistors, the worst case is about 3.22–3.42 V [analysis].
- **EN divider from the ORed node: 300 kΩ / 100 kΩ [user, 2026-12-06; analysis].**
  - EN thresholds: 0.97–1.03 V rising, 0.82–0.88 V falling (p. 6). The regulator starts at 3.88–4.12 V and stops at
    3.28–3.52 V.
  - The start point sits near the LM74700-Q1 POR (≤ 3.9 V). The charge-pump UVLO (p. 13) can still leave a short
    body-diode window at start-up (bench item 3).
  - A higher ratio would conflict with a loaded VBUS of about 4.4 V. Task 3's TPS25940 dVdT soft start can shorten
    the window.
  - EN leakage ≤ 310 nA (p. 6) is negligible at these resistor values.
- **SS/TR capacitor [Task 7a-2; approved [user, 2026-12-06, short list]]: 100 nF, Murata GCJ188R91H104KA01D** (C40). The
  soft-start timing stays a mandatory bench item (bench item 3). This is the BOM's 100 nF X8R part:
  50 V, AEC-Q200, LCSC C437421. Fallback: TDK CGA3E3X8R1H104K080AB, 100 nF X8R 50 V (TDK catalog p. 15). TI asks for an
  AEC-Q200 X8R part rated 16 V (Table 9-1, p. 23).
  - **Soft-start time:** Tss = Css × VREF / ISS (Eq. 18, p. 27), with VREF = VFB / 0.75 = 0.8 V and ISS = 2.25 / 2.5 / 2.75 µA
    (p. 7). That gives **24.6 / 32 / 39.9 ms** over −40…+125 °C, and 23.3 ms minimum at 150 °C.
    [analysis: ±10 % tolerance; −6 % cold, −5.6 % at 125 °C and −11 % at 150 °C (passives doc A.1, A.3); the pin bias is
    ≤ 0.8 V, so there is no DC-bias loss.]
  - **Reason 1, the gate-enable window (§2.3).** Each LM74700-Q1 keeps its gate off for
    T = ENTDLY + C(VCAP) × V(VCAP UVLOR) / I(VCAP) (Eq. 1, p. 13). Until then the load current flows in the body diode.
    - With VCAP = 2 × 100 nF (§3.6), T is 4.5 ms typical at ANODE 12 V.
    - At a 5 V input T is about 7.4 ms typical (Figure 7-5, p. 8: about 180 µA at ANODE 4.5 V).
    - Scaled worst case: up to **22.5 ms**, from 110 µs + 220 nF × 7.7 V / 76 µA [analysis]. The 76 µA is the 162 µA minimum,
      which the datasheet gives at ANODE 12 V, scaled by the lowest Figure 7-5 curve (140 µA against 300 µA typical).
    - The minimum Tss is sized to cover this window, so the regulator is still ramping when the gates turn on.
    - How much load the body diode carries depends on where in the ramp the gates turn on. At the estimated worst case the
      output is about 91 % up (22.5 ms of a 24.6 ms ramp), so the diode carries close to full load only for the last few
      milliseconds. At the typical 7.4 ms of a 32 ms ramp the output is about 23 % up.
    - The 22.5 ms is an estimate, not a datasheet limit. Bench item 3 confirms the window.
  - **Reason 2, the EN stop point.** While a gate is off, the node sits one body-diode drop below the input. A small start-up
    current keeps it above the 3.28–3.52 V EN stop point (above) when VBUS is loaded to 4.4 V.
  - **Reason 3, inrush into the 3V3 net.** The module has **71.3 µF nominal, 55.8–82.7 µF effective** on the 3V3 net,
    counted from the BOM (`mcu-calculations/rail_3v3_capacitance.py`; the figure the passives and footprint docs also cite),
    and the user may add more at the 3V3 hole. At the minimum Tss, with the module at its 82.7 µF high end, the charging
    current is 11 mA for the module alone, 25 mA with 100 µF added and 74 mA with 470 µF added [analysis; Final review fix,
    2026-12-06: was "about 69 µF" and 10 / 24 / 76 mA].
  - **The prebias rule is met:** it asks for ≥ 250 µs, which means Css > 0.75 nF (p. 18 note).
  - **Cost: start-up is slower.**
    - Worst case from USB plug-in to 3.3 V: about 49 ms. That is the TPS25940A-Q1 turn-on delay (1.8 ms) + its ramp (5.6 ms)
      + the start-up delay (≤ 1.4 ms, p. 7) + Tss (39.9 ms).
    - This is inside the USB attach time of 100 ms (TSIGATT) [general knowledge; confirm], before firmware start-up is counted.
    - The MCU has no VDD rise-time limit (DS13311 Table 19, p. 123: 0 to ∞).

### 3.3 Heat at Ta 125 °C (method and result) [analysis]

The efficiency curves are at 25 °C and VIN ≥ 6 V, so I bound the IC loss as the sum of two parts:
- Conduction at the **maximum** RDS(on), 111 mΩ high side and 41 mΩ low side (p. 6). These are under the EC header
  Tj −40…+165 °C, so they apply hot. They are taken at the real post-ORing input (4.4 V and 5 V, which means a
  higher duty cycle than the curves).
- **Plus** the remaining loss from the 1 MHz curve (Vin 6 V: about 95 % at 1–1.2 A, 94.5 % at 1.5 A, 94 % at 2 A;
  Fig. 9-58/9-59, p. 38), minus that curve's own typical conduction loss, scaled with current.
  - That remainder includes the EVM inductor's loss, so the bound is conservative.
  - The graph reading is good to about ±0.5 %, which is about ±2 °C.
- Script: `mcu-calculations/regulator_heat_bound.py`.

| Output | IC loss, VIN 4.4 V | Tj, JEDEC θJA 97.2 | Tj, EVM θJA 73.5 | Path total: rail / USB* |
|---|---|---|---|---|
| 0.27 A (no load on the 3V3 hole) | ≤ 0.042 W | 129 °C | 128 °C | ≈ 0.049 / 0.050 W |
| 0.77 A (thermal policy obeyed, hole at 500 mA) | ≤ 0.156 W | 140 °C | 136 °C | ≈ 0.213 / **0.223 W** |
| 0.87 A (firmware fault) | ≤ 0.184 W | 143 °C | 139 °C | ≈ 0.257 / 0.270 W |
| **1.2 A (requirement)** | **≤ 0.291 W** | **153 °C** | **146 °C** | **≈ 0.430 / 0.454 W** |
| 1.5 A | ≤ 0.405 W | 164 °C | 155 °C | — |
| 2.0 A | ≤ 0.633 W | 187 °C (over) | 172 °C (over) | — |

\* The path total is the IC, plus the inductor (40 mΩ assumed), plus one ORing MOSFET, plus the input-side element.
For the rail-powered path that is the option (b) low-side pair (2 × 77 mΩ in parallel, §2.4). For the USB-powered
path it is the TPS25940A-Q1 (RON ≤ 64 mΩ). The USB-powered path is the worse of the two, and §3.7 uses it. Script:
`mcu-calculations/power_path_thermal_budget.py` (fix round 2; it supersedes the path totals in `regulator_heat_bound.py`).

**Limits.**
- Recommended Tj is 165 °C (p. 5). Thermal shutdown is at 168 °C minimum (p. 6). TI states "compliant electrical
  specifications up to TJ = 165 °C" (§8.3.10, p. 19–20).
- A few rows are specified only to Tj 150 °C: shutdown current, UVLO rising, SW and PG leakage (p. 6).
- Tj reaches 165 °C at **1.52 A (JEDEC) or 1.82 A (EVM)**.
- Against Tj 150 °C, 1.2 A passes only on EVM-class copper: 0.290 W against an allowance of 0.340 W (EVM) or
  0.257 W (JEDEC).
- Most of the heat comes from the user's 500 mA on the 3V3 hole, not from the MCU.

**Why leadless (corrected).** A leaded Grade 1 buck that holds 1.2 A at Ta 125 °C does exist: AP64350Q (≈ 1.4 A,
Fig. 24, p. 13) [review]. The leadless pick rests on the other leaded candidates failing:
- **Focus 4:** AP64350Q turns its low-side FET on at +5 % (p. 12), and AP63203Q at +10 % (p. 23). Either would sink
  current from a supply holding the 3V3 hole at 3.6 V.
- **Input range:** TPS54340-Q1 needs VIN ≥ 4.5 V (p. 4).
- **Junction rule (§1.1):** A6986, LMR33620-Q1, LMR14020-Q1 and TPS560430-Q1 are guaranteed only to Tj 125–135 °C.

The TPS6290x-Q1 passes Focus 4 with no output-OVP low-side turn-on: a grep of the whole datasheet finds none
[review]. Its flanks are wettable, so the joint is visible and it can be reworked with hot air. If the owner accepts
"the 3V3 hole must never be back-driven" as a documented rule, AP64350Q becomes the leaded alternative.

### 3.4 Verification of the top pick (TPS62903-Q1; TPS62902-Q1 identical except its current limit)

| Check | Result | Citation |
|---|---|---|
| AEC-Q100 on the exact code | **Pass.** TPS62903QRYTRQ1 is Active with op temp "−40 to 165" (p. 47); Grade 1, −40…+125 °C TA | p. 1 |
| Ta −40…+125 at the required current | **Pass** (§1.1): Tj ≤ 153 °C (JEDEC) / 146 °C (EVM) at 1.2 A, plus the board rise of §3.7, against 165 °C | §3.3 |
| Input against the VBUS/VIN TVS | **Pass:** 18 V operating, 19.5 V abs. max (p. 5), against 6.5 V DC and 12.0 V transient (OVP case, D2 SM6T7V5AY; 11.1 V with the first D2 pick) or 15.2 V (TVS-only). **Fails a sustained 20–24 V** without Task 3's OVP switch (§3.5) | p. 5 |
| −5.5 V on VIN (Focus 3) | **Pass by construction:** the ORed node never goes below 0 V | §2.3, §2.5 |
| Output driven to 3.6 V, input present (Focus 4) | **Pass by inference [analysis, bench item 2].** Details below this table | p. 5, 6, 16, 21 |
| Output driven to 3.6 V, no input (Focus 4) | **[analysis, bench]**. Details below this table | p. 5, 6, 14, 18 |
| Output driven *below* the set point | With ±1.5 % accuracy, a "3.3 V" supply is below the 3.322 V set point about half the time. The regulator then sources up to its current limit (TPS62903: 4–5.5 A; TPS62902: 2.7–3.9 A; p. 6) into that supply, drawing about 3 A from the input; the TPS25940 limit may act first on USB. This favours TPS62902. **Silkscreen [proposed]: "3V3 OUT — do not connect another supply"** **Decided [user, 2026-12-11: "add it"]: the bottom silkscreen says "3V3 is an output: do not connect another supply" (`kicad/fabrication-notes.md`, "Silkscreen").** | p. 6 |

**Output driven to 3.6 V, input present.**
- In power-save mode the device runs in PFM while the inductor current is discontinuous (p. 21).
- The SS/TR paragraph says "in PFM mode, the device does not sink current from the output" (p. 16). That is a
  statement about tracking, so the pass is an inference.
- The datasheet has no output-OVP low-side turn-on.
- With the output held above the set point the device stops switching. The other supply feeds the divider:
  3.6 V / 137.9 kΩ ≈ 26 µA. VOS and FB are rated to 6 V (p. 5).
- **Forced PWM must not be used.** It sinks up to the low-side sink limit, 1.3–2.5 A (p. 6), and pumps that charge
  into the ORed node, which the ideal diodes isolate.

**Output driven to 3.6 V, no input.**
- Current flows from the 3V3 hole through the inductor and the high-side body diode into the input node. The SW
  rating "−0.3 to VIN + 0.3 V" (p. 5) is noted "while switching", so this case is not covered.
- The node settles at about 2.9–3.1 V.
- **The EN divider keeps the regulator off:** EN ≈ 0.73–0.78 V, below the 0.82 V minimum falling threshold (p. 6).
- The ILKG;SW ≤ 7 µA row (EN = 0 V, VSW = VOS = 5.5 V, Tj ≤ 150 °C, p. 6) supports the "EN low" case, but it does not
  state VIN.
- Steady draw ≈ shutdown ≤ 3.5 µA (p. 6) + divider ≈ 7.5 µA + 2 × ≤ 2.2 µA CATHODE current (LM74700-Q1 p. 7)
  ≈ 15 µA.
- Discharge is off (row 7). The discharge resistor is active in UVLO above about 2 V (p. 18), so with it off it
  never loads the other supply.
- Both LM74700-Q1 block.

### 3.5 Absolute-maximum chain for matching with Task 3 (explicit)

| Element | Operating max | Absolute max | Sustained 20–24 V on the ORed node |
|---|---|---|---|
| VBUS-side LM74700-Q1 | 60 V (p. 5) | ±65 V (p. 5) | survives |
| DMN3404LQ-7 / SQ2318CES | — | VDS 30 V / 40 V, VGS ±20 V | survives |
| TPS6290x-Q1 VIN | 18 V (p. 5) | **19.5 V** (p. 5) | **destroyed** |
| TPS25940A-Q1 (Task 3, upstream) | 18 V | 20 V, 22 V for 10 ms (Task 3 §5.2) | binding element above 18 V |

- **Requirement on Task 3:** the ORed node must stay **≤ 18 V operating and ≤ 19.5 V absolute**. Any 5 V OVP switch
  meets this.
- A TVS-only VBUS meets it for transients (15.2 V) but not for a sustained faulty charger.
- A chain that survives 24 V unaided needs a ≥ 24 V regulator:
  - AP64350Q: leaded, 40 V, EC to 150 °C, but **fails Focus 4**;
  - LMR36015-Q1 or LM61460-Q1: leadless, EC to 150 °C, not assessed further;
  - LMR33620-Q1 or A6986: conditional under §1.1.

### 3.6 Regulator surroundings: requirements, and the Task 7a-2 picks

| Part | Requirement | Source |
|---|---|---|
| Inductor | Details below this table | TPS62903-Q1 p. 5, 6, 19, 25–26 |
| Output capacitor | Details below this table | p. 5, 26, 39 |
| Input capacitor | **≥ 3 µF effective**, 10 µF nominal (p. 5, 26), at up to 6.5 V DC and 125 °C. **Rated ≥ 25 V.** X7R, X7S or X8R; AEC-Q200. TI lists TDK CGA6P1X8R1E106K250AE (Table 9-5, p. 26). **Pick [Task 7a-2], approved [user, 2026-12-06, short list]: TDK CGA6P1X8R1E106K250AC (C38)**, 10 µF ±10 %, 25 V, X8R, 1210, AEC-Q200, −55…+150 °C (TDK catalog p. 3, p. 15). Effective at 6.5 V and 125 °C: **8.2 µF**, against a 3 µF minimum; 7.1 µF at 150 °C [analysis, from TDK's served curves: bias factor 0.970 at 6.5 V; 125 °C factor 0.938 taken from the 12.5 V curve, conservative]. LCSC C3845949, **0 in stock on 2026-12-06**. Fallback: TI's code CGA6P1X8R1E106K250AE (DigiKey lists it; not in either TDK catalog on hand, so its curve was not checked) | p. 5, 26 |
| MODE/S-CONF resistor | 16.9 kΩ, E96 1 %, TC ≤ ±200 ppm/°C (Table 8-1 note 1, p. 14); AEC-Q200 | p. 14 |
| Feedback divider | 113 kΩ / 24.9 kΩ, 1 %, AEC-Q200 | p. 24 |
| EN divider | 300 kΩ / 100 kΩ, 1 %, AEC-Q200 [user, 2026-12-06] | §3.2 |
| Low-side MOSFETs (option b) | **Two DMN3404LQ-7 in parallel**, gates tied. Gate network: **1 kΩ** series from VIN, 100 kΩ gate–source, AEC-Q200 [user, 2026-12-06]. Minimum pad is enough (§2.4) | §2.4, §2.5 |
| SS/TR capacitor | **100 nF GCJ188R91H104KA01D (C40) [Task 7a-2; approved [user, 2026-12-06, short list]]**, Tss 24.6 / 32 / 39.9 ms; reasons in §3.2 | §3.2 |
| LM74700-Q1 ×2 | **VCAP ≥ 0.1 µF**, **CATHODE ≥ 0.1 µF**, **ANODE ≥ 22 nF** (p. 5). VCAP rated ≥ 25 V (13.9 V above ANODE, p. 7). The VIN-side ANODE capacitor sees −5.5 V when reversed, which a ceramic capacitor tolerates | LM74700-Q1 p. 5, 7 |
| ↳ picks [Task 7a-2; approved [user, 2026-12-06, short list]] | Effective values are at 125 °C and working bias, tolerance included (passives rulings R10, R13). **VCAP: 2 × GCJ188R91H104KA01D in parallel per controller** (U3: C41, C42; U4: C43, C44), 50 V. One gives only about 65 nF at 13.9 V, so two are needed: 129–136 nF effective [analysis: Murata bias factor about 0.80 at 13.9 V, −5.6 % at 125 °C, and a further 0.952 for the bias–temperature interaction taken from TDK's 100 nF X8R curve]. **ANODE, U3 (VIN side): GCJ188R91H104KA01D (C45)**, about 80 nF at 7.6 V. **ANODE, U4 (VBUS side): TDK CGA4J3X8R1C105K125AB 1 µF (C46).** This node is also the TPS25940A-Q1 OUT, which needs ≥ 0.1 µF (TPS25940-Q1 p. 5). **CATHODE, one per controller: CGA4J3X8R1C105K125AB 1 µF (C47 at U3, C48 at U4)**, 0.83 µF effective at 6.5 V. The ORed node and the U4 ANODE stay at or below about 8.36 V DC and 12.0 V transient. Those are D2 SM6T7V5AY's breakdown maximum and its 53 A clamp, both taken at 125 °C [user, 2026-12-06: lockout option 2, USB-C doc §5.3 item 4 and §5.4]; with the first D2 pick, SM6T6V8AY, they were 7.55 V and 11.1 V (SM6T6V8 breakdown maximum 7.14 V at 25 °C, §4). That is inside the 16 V rating; the input capacitor is 25 V only because TI asks for it. **If the owner raises the VIN TVS stand-off (§4: SM6T12CAY clamps 16.7 V), these 1 µF parts must move to 25 V.** All three are BOM series (LCSC C437421 and C2168274; C2168274 shows 0 stock on 2026-12-06). Gate-enable delay with 2 × 100 nF: §3.2. **Fallbacks:** TDK CGA3E3X8R1H104K080AB (2 × 100 nF gives 167 nF) for VCAP and the U3 ANODE; CGA5L3X8R1E225K160AB 2.2 µF 25 V (1.87 µF effective; Newark only) for the CATHODE and U4 ANODE | LM74700-Q1 p. 5, 7, 13 |
| PG pin | Open-drain, pin 1. **Broken out to the 3V3_POWER_GOOD hole, L inner 19 [user, 2026-12-06, item 9; footprint doc §8]**, with no pull-up on the module: the reader fits one (the MCU's internal pull-up works; an external one of at least 4.7 kΩ to 3.3 V sinks at most 0.73 mA at the 3.42 V top of the rail window, within the 1 mA recommended maximum, p. 5 [analysis]). TI allows a pull-up to any voltage up to the recommended VIN (§8.3.6, p. 18); the pin's absolute maximum is 19.5 V (p. 5). PG is high above 93–99 % of the set point (rising) and low below 88–96 % (falling), with VPG,OL ≤ 0.4 V at 1 mA and 25–550 nA leakage at 5 V (p. 6). It is undefined below VIN 1.8 V and low from 1.8 V to UVLO (Table 8-3, p. 18). Task 7a-2 had left it open | p. 5, 6, 18 |

**Inductor requirements.**
- **2.2 µH** ±20 %.
- ΔIL = 3.3 × (1 − 3.3/6.5) / (1.76 µH × 1 MHz) = 0.92 A, so IL,max = 1.66 A. Adding 20 % gives
  **Isat ≥ 2.0 A at 125 °C** (p. 25–26).
- **To survive a short on the 3V3 hole:** Isat (30 % drop, 125 °C) ≥ **5.6 A with TPS62903** or **4.0 A with
  TPS62902** (p. 6, p. 19).
- **DCR ≤ 40 mΩ at 125 °C.**
- Shielded, AEC-Q200.
- TI lists Coilcraft XGL4020-222ME, 6.2 A (Table 9-4, p. 26). The AEC-Q200 code XGL4020-222MEC is the fallback below.
- **Pick [Task 7a-2], approved [user, 2026-12-06, D6]: Coilcraft XAL5030-222MEC (L2)**. Owner to-do: Coilcraft's hot Isat
  figure or a bench measurement (footprint doc §9). LCSC C920280, 1,258 in stock on 2026-12-06, $8.49 at 1.
  Source: Coilcraft Document 908-1, `XAL5030-222MEC_C920280.pdf`, p. 1:
  - "AEC-Q200 qualified"; ambient −40…+125 °C with the 40 °C-rise Irms current; "Maximum part temperature +165 °C (ambient +
    temp rise)". Shielded composite core.
  - 2.2 µH ±20 %, DCR 13.2 typ and **14.5 mΩ max**, SRF 38 MHz.
  - **Isat 9.2 A at a 30 % drop**, a DC value at 25 °C (note 5).
  - Irms 7.2 A for a 20 °C rise, 9.7 A for 40 °C.

  Against the requirements [analysis]:
  - DCR at 125 °C is 14.5 × (1 + 0.00393 × 100) = **20.2 mΩ**, inside 40 mΩ.
  - Self-heating at 1.2 A is about 0.6 °C, so the part temperature is the board temperature. That sits inside 165 °C
    up to the regulator-zone limit (§3.7).
  - **Hot Isat is not published in the PDF.** The derating curves sit behind Coilcraft's web tool, which this machine
    cannot load. 9.2 A still meets 5.6 A unless heat cuts Isat by more than **39 %**.
  - **Hot Isat from Coilcraft: pass [analysis, 2026-12-19].** Coilcraft's applications engineer sent the owner a link to
    the Power Inductor Finder at 125 °C ambient (email of 2026-12-14), and the owner exported its curves.
    `datasheets/XAL5030-222MEC-inductance-125C_Coilcraft.xlsx` ("Inductance vs Ipeak Current 125°C ambient", 286
    points to 27.9 A) gives 2.199 µH at 0 A and 1.853 µH at 5.6 A, 84 % of it. The 30 % drop comes at **10.0 A**,
    against the 5.6 A needed. The tool's figures are typical, like the PDF's 9.2 A. Its temperature-rise curve gives
    0.8 °C at 1.2 A DC, in line with the 0.6 °C above.

  Footprint: 5.4 × 5.2 mm (LCSC listing; take the land pattern from Coilcraft's drawing). It is **not** the 4 × 4 mm
  XGL4020 footprint, so Task 7b must use the XAL5030 one.
- **Fallback: Coilcraft XGL4020-222MEC**, TI's code. LCSC C6012410, 2,240 in stock on 2026-12-06, $5.32 at 1. Source:
  Document 1529-1, `XGL4020-222MEC_C6012410.pdf` (removed from the repository [user, 2026-12-06, datasheet folder: one copy per BOM part]; in git history at b32450d), p. 1:
  - Same AEC-Q200, +125 °C ambient and +165 °C part-temperature lines.
  - DCR 21.5 mΩ max, which is 29.9 mΩ at 125 °C.
  - Isat 2.7 / 4.4 / **6.2 A** at a 10 / 20 / 30 % drop, at 25 °C.
  - Irms 6.7 A for a 20 °C rise.
  - **6.2 A meets 5.6 A only if heat cuts Isat by ≤ 9.7 %.** No hot curve was obtained. Choosing it smaller and cheaper,
    accepting that unproven margin, is an owner decision.
- **Würth survey [Task 7a-2 fix round 1, 2026-12-06].** Würth datasheets (we-online.com, as served in a browser on 2026-12-06):

  | Würth part | Series, size | AEC-Q200 | Operating temperature (part, including self-heating) | Isat at 10 % / 30 % drop, typical | DCR max at 20 °C → 125 °C | Verdict |
  |---|---|---|---|---|---|---|
  | 78439344022 | WE-XHMA 6030 | "Compliant [Rev. E]" | −40…+125 °C | 7.5 / 16.25 A | 11.6 → 16.3 mΩ (10.5 mΩ ±10 %) | Fails: 125 °C part limit, under R12's 150 °C and the XAL5030's 165 °C |
  | 74438356022HT | WE-MAPI 4020HT | Grade 0 | −55…+150 °C | 3.7 / 7.6 A | 32.2 → 45.5 mΩ | Fails DCR ≤ 40 mΩ at 125 °C |
  | 7443732448022 | WE-LHMI 4020HT | Grade 0 | −55…+150 °C | 2.9 / 6.0 A | 61 → 86.2 mΩ | Fails DCR |
  | 7443733448022 | WE-LHMI 5020HT | Grade 0 | −55…+150 °C | 3.0 / 6.7 A | 38 → 53.7 mΩ | Fails DCR |
  | 7443734648022 | WE-LHMI 7030HT | Grade 0 | −55…+150 °C | 6.8 / **14.7 A** | 17 → 24.0 mΩ | Meets every requirement; 7.3 × 6.6 × 3.0 mm; no LCSC or JLCPCB listing |

  - DCR at 125 °C is the 20 °C maximum × (1 + 0.00393 × 105) [analysis].
  - **No hot Isat is in these five datasheets.** Each gives Isat as a typical value at an unstated temperature, and the "Typical
    Inductance vs. Current" curve carries no temperature label. So none of the five settles the hot-Isat question.
  - **Not checked:** WE-MAPI 6030HT, WE-LHMI 7050HT, the WE-XHMI "Performance" sub-series (−55…+150 °C per Würth's series page,
    AEC-Q200 not stated there), and Würth's REDEXPERT tool, which may hold temperature-dependent curves.
  - 7443734648022 (`7443734648022_Wurth.pdf` (removed from the repository [user, 2026-12-06, datasheet folder: one copy per BOM part]; in git history at b32450d), p. 1) has the most 25 °C margin: 14.7 A still meets 5.6 A unless heat cuts Isat by
    more than 62 %, against 39 % for the XAL5030. Its cost is a larger footprint and no LCSC listing. **XAL5030-222MEC stays the
    pick**; 7443734648022 is an owner option if margin matters more than size and sourcing.
  - 74438356022HT appears only as a JLCPCB shop listing (C21914647, 0 stock); LCSC's product API returns nothing for that code.
- **Search for a part with published hot saturation data [search, 2026-12-11; user, 2026-12-11: search deeper for
  parts that publish the needed data].** This entry records a search. **It changes no part.** XAL5030-222MEC stays the
  pick until the owner rules. A part counts as orderable when LCSC, DigiKey or Mouser lists it [user, 2026-12-11].

  | Part | Body, and the maker's land pattern | On L2's pads | Part temperature | DCR max → at 125 °C | Isat as printed | Hot saturation data | Where to buy |
  |---|---|---|---|---|---|---|---|
  | Coilcraft XAL5030-222MEC (L2 now) | Land pattern not in the PDF (footprint doc §9, to-do 6) | Yes | +165 °C | 14.5 → 20.2 mΩ | 9.2 A at a 30 % drop, 25 °C | Not in the PDF (above) | LCSC C920280: 1,210 in stock, $8.487 at 1 (product interface, 2026-12-11) |
  | Sumida CDMC60D28L150NP-2R2MC | 7.0 × 6.6 × 3.0 mm. Pads 2.25 × 3.5 mm, 8.0 mm over both | No | −55…+150 °C | 18.7 → 26.4 mΩ | 10.5 A typical at a 20 % drop | **One curve with the legend "L (20°C & 150 °C)"** (p. 4). About 2.07 µH at 5.6 A [the search's reading of the graph] | No LCSC, DigiKey or Mouser listing found for 2.2 µH |
  | Sumida CDMC60D28T150NP-2R2MC | The same body and pads | No | −55…+150 °C | 27.4 → 38.7 mΩ | 19.0 A typical at a 20 % drop | **The same legend** (p. 3). Two traces that almost coincide (p. 4) | No listing found for 2.2 µH |
  | Sumida CDMC50D28L150NP-2R2MC, sheet marked "Provisional" | 5.65 × 5.25 × 3.0 mm. Pads 1.9 × 2.8 mm, 6.75 mm over both | No | −55…+150 °C | 28.7 → **40.5 mΩ**, 0.5 mΩ over the limit | 6.6 A typical at a 20 % drop | **The same legend** (p. 3) | Not confirmed |
  | TDK SPM5030VT-2R2M-D, status "Production (NRND)" | 5.30 × 5.10 × 3.00 mm. Pads 2.15 × 2.60 mm, 6.5 mm over both | No | −55…+155 °C | 22 → 31.1 mΩ | 12.3 A typical | **TDK's product page, curves at −55, −40, 20, 85, 105, 125 and 155 °C.** 30 % drop at 13.5 A (20 °C), 11.9 A (125 °C) and 11.2 A (155 °C). 1.90 µH at 5.6 A and 125 °C | DigiKey lists it [search snippet, stock not read] |
  | TDK SPM5030VC-2R2M-D, status "Production" | The same body and pads | No | −55…+155 °C | 22.3 → 31.5 mΩ | 13.9 A typical at a 30 % drop | The page gives the 20 °C curve only (30 % drop at 14.0 A). Without current the inductance is 2.16 µH at −55 °C and 2.23 µH at 155 °C | DigiKey: 1,498 in stock, 12 weeks lead time [search snippet of two regional pages. A third showed 0] |
  | Bourns SRP5030CA-2R2M | 5.5 × 5.3 × 2.9 mm. Pads 1.25 × 4.7 mm at 3.25 mm centres | **Yes** | −55…+155 °C | 14.5 → 20.2 mΩ | 10 A typical at a 30 % drop, 25 °C | None. One curve with no temperature [the search's reading] | DigiKey lists it, 20 weeks lead time [search snippet] |
  | Codaca VSEB0530H-2R2MC | 5.55 × 5.35 × 3.0 mm. Pads 1.3 × 4.8 mm at 3.35 mm centres | **Yes** | −55…+170 °C | 13.0 → 18.1 mΩ | 8.3 A typical at a 30 % drop, 25 °C | None. "All data is tested on 25℃ ambient temperature" | DigiKey: 615 in stock [search snippet] |
  | Sumida WMT0530T150DS-2R2MC | Not read by Claude | Yes [the search's reading] | Not read by Claude | 14.5 → 20.5 mΩ | 8.5 A at a 30 % drop (10.0 A typical) | None [the search's reading] | No listing found |
  | Panasonic ETQP3M2R2KVP | 5.5 × 5.0 × 3.0 mm. Pads 1.9 × 2.79 mm, 6.756 mm over both. No wiring under the body | No | −55…+155 °C | 22.0 → 31.1 mΩ | 10.1 A at a 30 % drop | None. The curves carry no temperature | LCSC C412307: 3,076 in stock, $0.8016 at 1 (product interface, 2026-12-11) |

  - **L2's pads** are 1.18 × 4.70 mm at 3.31 mm centres (board file). "On L2's pads" compares the maker's land pattern
    with them.
  - **Every part in the table is shielded and AEC-Q200** by its sheet or page. The part temperature is the maker's
    operating range. The sheets of the two Sumida L150 parts do not say whether it includes self-heating. The other
    sheets and pages that Claude read say that it does. DCR at 125 °C is the maximum × (1 + 0.00393 × the rise from
    the sheet's 20 or 25 °C) [analysis].
  - **Sources.** Read by Claude on 2026-12-11, for each figure without another label:
    - Sumida CDMC60D28/L150 (Ver. 2025-09-30, p. 1–4), CDMC60D28/T150 (Ver. 2023-09-21, p. 1–4) and CDMC50D28/L150
      (Ver. 2025-09-30, p. 1–3).
    - Bourns SRP5030CA, p. 1. Codaca VSEB0530H, revised 09/15/2025, p. 1. Sumida WMT0530T150DS, Ver. 2025-11-19, p. 2.
    - Panasonic "PCC-M0530M-LP(MC)" of 10 May 2019, from LCSC's link for C412307.
    - TDK's product pages for the two SPM5030 parts, read in a browser session. The curve figures come from the page's
      CSV export, with straight lines between the points.
    - The stock figures marked "search snippet" are lines of a web search result. No agent read DigiKey's or Mouser's
      pages, which refuse automated requests.
  - **Result 1: hot saturation data exists for four parts, and none of them fits L2's pads.** The three Sumida parts
    print one inductance curve for 20 °C and 150 °C. No listing was found for the two larger ones at 2.2 µH. The smaller
    one is provisional and its DCR is 0.5 mΩ over the limit, which is 0.8 mW at 1.2 A [analysis]. TDK publishes hot
    curves for SPM5030VT only, and TDK does not recommend that part for new designs. For its successor SPM5030VC, TDK
    says "Interchangeability is not guaranteed" and gives no hot curve.
  - **Result 2: two parts fit L2's pads and print a land pattern.** They are Bourns SRP5030CA-2R2M and Codaca
    VSEB0530H-2R2MC. Each prints saturation at 25 °C only, so neither answers the hot Isat question. Each land pattern
    agrees with L2's pads to 0.1 mm at each pad edge, so either part can go on L2's footprint as it is. That does not
    check the footprint against Coilcraft's drawing.
  - **Bourns SRP6530A** prints "L @ 125 °C" curves, but not for its 2.2 µH value [the search's reading].
  - **Not read:** Eaton HCM1A0503V3-2R2-R (eaton.com refused the request, HTTP 403). Würth WE-MAPI 6030HT, WE-LHMI
    7050HT and WE-XHMI (we-online.com refused the request, HTTP 403). Coilcraft's website, which holds the XAL5030
    derating data and the land-pattern drawing, refuses automated requests. No document was taken from another
    route.
  - **Recommendation [Claude, 2026-12-11; not a decision]:** keep XAL5030-222MEC. Its 9.2 A at 25 °C allows a 39 % fall
    before the 5.6 A limit. The four parts with hot data lose 0 % (Sumida) and 12 % at 125 °C (TDK SPM5030VT) [analysis].
    They are composite-core parts like the XAL5030, but they are other makers' materials, so this is an indication
    and not Coilcraft's figure. The two to-dos stay open until Coilcraft's own data is read or the bench measurement
    is made (footprint doc §9, to-dos 1 and 6). **Both closed 2026-12-19** with Coilcraft's own data: 10.0 A at
    125 °C (above), and the land pattern on the datasheet's page 4.

**Output capacitor requirements.**
- **10–100 µF effective** directly at the output, 22 µF nominal (p. 5, 26), X7R or X8R.
- Counted at 3.3 V bias and 125 °C.
- MCU decoupling spread along the net counts as distributed load, provided there is ≥ 10 mΩ of trace (§9.4.2,
  p. 39).
- Large bulk capacitance at the 3V3 hole is not proven [bench].

### 3.7 Thermal layout constraints and the MCU budget [analysis]

**Board coupling.**
- Board: 55.9 × 71.1 mm. On a breadboard its flat bottom largely blocks one face.
- With h ≈ 10–20 W/m²K (convection plus radiation), board-to-air is 12.6–25.2 °C/W one-sided and 6.3–12.6 °C/W
  two-sided.
- The power path's heat lifts the board average. The figures use the worse USB-powered path totals from §3.3
  (`mcu-calculations/power_path_thermal_budget.py`).

| Output (3V3 hole) | Path loss | Board rise | MCU allowance (15 − ΔT) / 44.8 | Highest Ta for Tj 140 °C, floor 0.225 W / 170 MHz all on 0.307 W | Board-to-air needed at the floor (θJB 24.4) |
|---|---|---|---|---|---|
| 0.27 A (0 A) | 0.050 W | +0.3…1.3 °C | 0.31–0.33 W | 128.7 / 125.0 °C | ≤ 34.6 °C/W |
| 0.52 A (0.25 A) | 0.124 W | +0.8…3.1 °C | 0.27–0.32 W | 126.8 / 123.1 °C | ≤ 27.3 °C/W |
| **0.77 A (0.5 A, policy point)** | **0.223 W** | **+1.4…5.6 °C** | **0.21–0.30 W** | **124.3 / 120.6 °C** | **≤ 21.2 °C/W** |
| 0.87 A (firmware fault) | 0.270 W | +1.7…6.8 °C | 0.18–0.30 W | 123.1 / 119.5 °C | ≤ 19.2 °C/W |
| 1.2 A (requirement) | 0.454 W | +2.9…11.4 °C | 0.08–0.27 W | 118.5 / 114.8 °C | ≤ 14.0 °C/W |

The "highest Ta" column uses the pessimistic coupling (h = 10 W/m²K, one face).

- **MCU floor against the allowance [review N2].**
  - DS13311's worst-case SMPS current at Tj 140 °C is at least 67 mA while running, at any clock (Table 24, p. 128:
    VOS3, 25–60 MHz, peripherals off). That is 0.22–0.23 W at VDD 3.3–3.4 V and 0.24 W at 3.6 V.
  - In Stop with all domains in DStop it is 50 mA, 0.17 W (Table 30, p. 132).
  - Wherever the allowance falls below that floor, **worst-case silicon exceeds Tj 140 °C at Ta 125 °C whatever the
    clock**. Closed-loop DTS throttling (selection doc §4.3) cannot fix this.
  - That happens above about 4.9 °C of board rise (about 1.3 °C for 170 MHz with all peripherals on). So it occurs
    in the pessimistic half of the 0.77 A row, and for most of the 1.2 A row.
  - The maxima are extrapolated (Table 24 note 3). Typical silicon is far lower, so this is a worst-case risk, not
    a predicted failure.
  - The owner levers and the derating decision (D1) are in §0. Under the pessimistic coupling at
    Ta 125 °C, the 3V3 hole may carry at most 0.44 A at the floor, and 0.355 A for VOS3 170 MHz with peripherals
    off.
- **Board-to-air column.**
  - It treats the board as one uniform temperature and gives the board-to-air resistance needed to hold the floor.
    The formula is (15 − P_MCU × θJB) / (P_MCU + P_path), with θJB 24.4 °C/W (Table 139).
  - For comparison, the JEDEC figures imply about 44.8 − 24.4 ≈ 20 °C/W for the JEDEC test board. That board is
    larger than this module (JESD51-7 high-conductivity board, about 114 × 76 mm [recall, standard not opened]).
  - So at 0.77 A this 55.9 × 71.1 mm board must shed heat at least as well as the JEDEC board. The plated holes into
    the carrier or breadboard have to make up the area. The oven soak measures it.

**Constraints [proposed]:**
1. Group the regulator, inductor, input and output capacitors, both ORing stages, the low-side MOSFET pair and Task 3's
   TPS25940 at the **half-pitch (USB-C) end**, past the rail group, as far from the MCU as the board allows.
2. **The TPS6290x has no thermal pad.** "The package uses the pins for power dissipation. Thermal vias on the VIN
   and GND pins help to spread the heat" (p. 43). Give VIN and GND wide top-layer copper with vias into the inner
   ground near the pins. Keep the SW node small (EMI). The EVM θJA (73.5 °C/W) is the design basis.
3. **No wide top-layer pour joining the power area to the MCU area.** The ground plane stays electrically
   continuous, but the low-resistance heat path should run into the board edge and the carrier/breadboard pins, not
   toward the MCU.
4. **Board temperature next to the regulator.** From ΨJB 24.7–28 °C/W (p. 6) at 0.29 W, Tj ≤ 165 °C needs
   T_board ≤ 157 °C, and Tj ≤ 150 °C needs ≤ 142 °C. The oven soak measures it.
5. The oven soak (bench item 4) logs the MCU DTS with the 3V3 hole loaded, plus the board temperature at both ends.
6. **ORing MOSFET drain pour.** Give the ORed node (both ORing drains) about 1 in² (645 mm²) of copper with vias. It takes the ORing FETs from
   ≈ 145 °C to ≈ 141 °C at the stacked corner (§2.3). The low-side pair needs no extra copper (§2.4).

## 4. VIN TVS

| Rank | Part | Placement | Key numbers (DS6905 Rev 10) | Verdict |
|---|---|---|---|---|
| **1** | **ST SM6T6V8CAY** (bidirectional), LCSC **C1854502** | **Across the VIN pins and the rail-GND pins**, ahead of the LM74700-Q1 and the low-side MOSFET, where the two rail groups join | AEC-Q101 (p. 1); VRM 5.8 V; VBR 6.45–7.14 V; VCL 10.5 V at 57 A (10/1000 µs) and 14.4 V at 275 A (8/20 µs); IRM 20 µA at 25 °C, 50 µA at 85 °C (Table 2, p. 3); Tj −55…+150 °C (p. 2) | **[proposed].** Bidirectional, so a reversed module only leaks through it. **0 at LCSC** as seen; a snippet reported 2,290 at JLCPCB [snippet] |
| 2 | ST SM6T6V8AY (unidirectional), LCSC C2970030, 2,225 | On the ORed node, after both ideal diodes | same row | In-stock fallback. With Task 3's OUT-side TVS (D2, now SM6T7V5AY) this makes a third, redundant TVS. VIN surges then reach the ORing parts unclamped (65 V controller, 30 V MOSFET) |
| ✗ | Any unidirectional TVS across the VIN port | — | — | **Rejected:** it conducts forward indefinitely in reversal |

**Stand-off: an owner question, framed by the real threats.**
- On a breadboard rail the realistic threats are ESD and hot-plug ringing (up to about 2 × VIN). Load dump belongs
  on a carrier (doctrine).
- A 5.8 V stand-off turns a survivable 9–12 V mistake into a TVS that fails short. The 65 V controller, the 30 V
  MOSFET and the 19.5 V regulator would all survive 12 V.
- A higher stand-off with a smaller surge rating is a legitimate choice. SM6T12CAY: VRM 10.2 V, VCL 16.7 V at
  36 A (Table 2, p. 3). Its 8/20 µs clamp at full surge, 21.7 V at 184 A, exceeds the regulator's 19.5 V; that
  surge level is not a breadboard threat.
- At 125 °C the 6V8's VBR minimum rises to about 6.82 V (note 1, p. 3).

## 5. Power path in one paragraph [user, 2026-12-06]

VIN (3 holes at each rail end, wired together) meets a bidirectional SM6T6V8CAY across VIN and rail GND, then an
LM74700-Q1 with a DMN3404LQ-7 (source on VIN, drain on the ORed node). The rail-GND holes reach module ground through
two parallel DMN3404LQ-7 whose gates are driven from VIN through 1 kΩ. They conduct when polarity is right, adding ≤ 37 mV, and block
when the module is turned 180°. With USB-only power and the + row undriven, they are off. The rail GND row is then
not a return path, so peripherals must be grounded at the GND holes (owner decision D2, §0: "USB-only: use the GND holes").

USB-C VBUS passes Task 3's connector-side SM6T22AY and 6.8 µF capacitor (owner decision B), the TPS25940A-Q1, and the OUT-side
SM6T7V5AY with its 1 µF, then its own LM74700-Q1 + DMN3404LQ-7 into the same node. The OUT-side TVS is **decided [user,
2026-12-06]: SM6T7V5AY**, with lockout option 2 and the ERA-6AEB divider (USB-C doc §5.3 item 4, "Coupled owner decision").
[Final review fix, 2026-12-06: connector-side parts and the D2 status added; D2 updated in Task 7c.]
The higher input feeds the node through a MOSFET dropping tens of millivolts. The other input is blocked within
0.75 µs, with only µA of leakage back into it.

A module turned 180° is safe whether or not anything else grounds it. The rail-GND leg blocks, the VIN leg sees
about 0 V, and the module runs from USB if USB is present.

The node feeds a TPS62903-Q1 buck: 1 MHz, automatic PFM, no output discharge, EN divider to about 4 V, a 2.2 µH
inductor, and 3.3 V set by 113 k/24.9 k. A supply driving the 3V3 hole to 3.6 V stops the buck switching (inferred,
bench item 2). With no input, the EN divider keeps the buck off and the back-fed node draws about 15 µA. All power
parts sit at the USB-C end, away from the MCU.

## 6. Notes and concerns

1. **TPS62903 against TPS62902.**
   - They share the footprint, die resistances and heat.
   - The 62902's lower current limit suits the inductor and a supply wrongly tied to the 3V3 hole.
   - The 62903 is in stock. Design the inductor for the 62903 (≥ 5.6 A) and either part fits.
2. **LCSC price for TPS62903QRYTRQ1** is $12.25 in ones against DigiKey's $2.24. Confirm it at order time.
3. **Floating VIN.** With nothing on VIN and USB powering the node, MOSFET leakage can lift the open VIN pins to a
   volt or two. That is high-impedance and harmless [analysis].
4. **The LM74700-Q1 datasheet is a 2020 revision** (SNOSD17G).
5. **USB-only current.**
   - Nothing here limits the VBUS draw: about 0.97 A at 1.2 A out.
   - That is more than a default USB 2.0 port (500 mA) or Type-C default current (500/900 mA) allows.
   - Options: document it; let firmware read CC with the ADC and limit load; or use the TPS25940's current limit.
   - **[Task 7a-2] The TPS25940A-Q1 limit is set at 1.88–2.29 A** (R(ILIM) 42.2 kΩ ±1 %, ±100 ppm/°C; TI tabulates 1.92–2.25 A for
     the exact value, p. 7; USB-C doc §5.3 item 4). That is fault protection
     above the 0.97 A budget, not a 500/900 mA USB limit.
   - **[Final review fix, 2026-12-06]** The owner: a 900 mA limit "would be a good bonus, but I wouldn't call it a requirement".
     The evaluation (USB-C doc §5.3 item 4, ILIM; `mcu-calculations/usb_current_limit_check.py`) finds that no 1 % ILIM
     resistor caps the draw at 0.9 A and still carries the module's 0.742 A peak draw at the 3.3 V / 93 % / 4.4 V basis used
     here (a 0.1 % part leaves 2 mA, no usable margin).
   - **Decided [user condition, 2026-12-06]: no USB current limit; fault protection at 1.88–2.29 A.** R18 stays 42.2 kΩ (now
     Vishay CRCW080542K2FKEA).
   - **Optional low-current mode [user, 2026-12-06, item 9]:** the USB_LOW_CURRENT_MODE hole (L inner 28) drives the TPS25940A-Q1
     DEVSLP pin. High selects DevSleep, a 0.55–0.8 A limit (TPS25940-Q1 p. 7); open or low is normal mode (10 kΩ pull-down R19).
     **Caveat: brown-out.** At the 0.55 A minimum about 260 mA remain for the 3V3 hole at the MCU's 0.42 A peak, half the decided
     500 mA; a heavier load stalls the switch at its limit and the module cycles through restarts until firmware leaves the mode or a
     reset releases the pin [analysis; USB-C doc §5.3 item 4, ILIM].
6. **Stock is as seen on 2026-12-05 only.** LCSC search is blocked from this machine. LCSC codes came from web
   searches and were checked on LCSC's product API.

## 7. Bench items

1. **3.6 V on the 3V3 hole with no input.**
   - Measure the input-node voltage and the current drawn (≈ 15 µA expected).
   - Confirm the EN divider holds the buck off.
2. **3.6 V on the 3V3 hole with VIN present.** Confirm no sinking (PFM).
3. **VBUS sagging toward 4 V at 1 A.** Measure the start and stop points, any body-diode window at start-up, and the
   MOSFET temperature. Also, at 125 °C, measure the leakage back into each blocked input (VIN blocked with USB
   live, and the reverse). DMN3404LQ-7 gives no hot IDSS (§2.3).
4. **125 °C oven soak at 1.2 A out, 3V3 hole loaded.**
   - Log the regulator board temperature (§3.7, limit 157/142 °C), the board temperature at both ends, and the MCU
     DTS.
   - Repeat at the 0.77 A policy point with the MCU at VOS3 25 MHz.
   - Derive the board-to-air resistance from the board rise and the total dissipation. **Pass if it is ≤ 21 °C/W at
     0.77 A** (§3.7). This decides whether the published 225 mA at 125 °C (D1, §0) can be relaxed, and the soak can also show it must be tightened.
5. **Module turned 180°, with a shared ground on purpose.**
   - Use a current-limited rail supply at 1 A, then 3 A.
   - Tie a second ground in turn through a USB host on the same PC, an ST-Link, and a jumper from a signal-row GND
     hole.
   - With option (b) fitted, confirm no current flows in the rail-GND leg, and that the module runs from USB when it
     is present.
   - Without option (b), measure the fault current and the temperature rise of the ground path and the USB-C GND
     contacts, to document option (a).
   - **USB-only, normal orientation, with option (b)** [review N1]:
     - Power the module from USB with the + rail row undriven. Feed a load (for example 100 mA) from the 3V3 hole
       and return it to the rail GND row. Confirm that the row floats. Measure how far, and any current injected
       into a connected MCU pin.
     - Then jumper the 3V3 hole to the + row. Confirm the row becomes a return, and measure the drain–source drop
       of the pair.

## 8. Citations (datasheets read)

| Part | Document | Saved as |
|---|---|---|
| LM74700-Q1 | TI SNOSD17G, Dec 2020 | `datasheets/LM74700QDBVRQ1_C2941042.pdf` |
| TPS62903-Q1 | TI SLVSG65A, Mar 2023 | `datasheets/TPS62903QRYTRQ1_C20345985.pdf` |
| TPS62902-Q1 | TI SLVSG70, Apr 2023 | `datasheets/TPS62902QRYTRQ1_C22445520.pdf` (removed from the repository [user, 2026-12-06, datasheet folder: one copy per BOM part]; in git history at b32450d) |
| DMN3404L / DMN3404LQ | Diodes DS31787 Rev 9-2, Jul 2021 | `datasheets/DMN3404LQ-7_C461021.pdf` |
| SM6T6V8CAY / SM6T6V8AY | ST DS6905 Rev 10, May 2019 | `datasheets/SM6T6V8CAY_C1854502.pdf` |
| SM6T7V5AY (D2) | ST DS6905 Rev 11, Table 2 p. 3 (same family sheet) | `datasheets/SM6T7V5AY_C1975643.pdf` |
| SQ2318CES (alternate) | Vishay S22-1013 Rev A, 12-Dec-2022 | `datasheets/SQ2318CES-T1_GE3_DigiKey.pdf` (removed from the repository [user, 2026-12-06, datasheet folder: one copy per BOM part]; in git history at b32450d) |
| TPS25940A-Q1 (Task 3) | TI SLVSDJ0E, Table 7.5 p. 7 | `datasheets/TPS25940AQRVCTQ1_C2155733.pdf` |
| Others (not kept in the repo; found again by part and document number) | TPS2116 SLVSFG1A; TLV62569 SLVSDG1C; LM66100-Q1 SLVSGD6A; LM74202-Q1 SLVSFD0; LM74703-Q1; LM74701-Q1; LM74700D-Q1; LM76202-Q1; TPS62130A-Q1; TPS6216x-Q1; TPS629210-Q1; LMR33620-Q1 SNVSB27C; LMR33630-Q1; ST A6986 DocID026211 Rev 8; A6983 DS14234 Rev 3; Diodes AP63200Q/01Q/03Q/05Q DS43698 Rev 1-2; Diodes AP64350Q DS42745 Rev 1-2; TPS54340-Q1; LMR36015-Q1; LM61460-Q1; TPS2121; TPS2117; LM66200 | not kept |

**Stock as seen 2026-12-05** (LCSC product API, DigiKey page):

| Part | LCSC | DigiKey |
|---|---|---|
| LM74700QDBVRQ1 | C2941042, **1,836** | not checked |
| TPS62903QRYTRQ1 | C20345985, **2,808** | 0 |
| TPS62902QRYTRQ1 | C22445520, **0** | 0 |
| DMN3404LQ-7 | C461021, **2,735** | not checked |
| SM6T6V8CAY | C1854502, **0** | not checked |
| SM6T6V8AY | C2970030, **2,225** | not checked |
| SM6T7V5AY (D2, decided 2026-12-06) | C1975643, **25** (seen 2026-12-06) | 1,185 (2026-12-06) |
| SQ2318AES | C145326, **0** (discontinued) | not checked |
| SQ2318CES-T1_GE3 | not found | **232** |

Not checked: AP64350Q, LM74700D-Q1, A6986, AP63203Q, LMR33620-Q1.

## 9. Scenario checks of the module README [analysis, 2026-12-19]

Section 1 of `docs/superpowers/plans/2026-12-18-mcu-validation-tooling.md`. Two methods:
- **[sim]** BetterSPICE 1.2.0 (`bspice ngspice`), with vendor models: ST `SM6TY.LIB` rev 1.0 for D1–D3, Diodes Inc's
  `DMN3404L` subcircuit for Q1–Q4, TI `TPS25940A_TRANS` Final 1.3 for U5. U2 (TI's model is Cadence-encrypted), U3 and
  U4 (no LM74700 model) have no runnable model. Each scenario is a reduced deck of the parts it needs, on the nets of
  the KiCad netlist, in `mcu-simulation/` with `run_deck.py`. The decks name the vendor model files and copy none.
- **[calc]** `mcu-calculations/power_path_scenarios.py` (datasheet arithmetic and a netlist check, with tests).

The DMN3404L model is a typical part, not a worst case: VGS(th) 1.71 V at 250 µA and 25 °C (datasheet 1.0 / 1.5 / 2.0 V,
p. 3), RDS(on) 34.6 mΩ at VGS 4.5 V (33 typical, 42 maximum). At VGS 3 V it reads 49 / 55 / 59 mΩ at −40 / 25 / 85 °C
against 57 / 63 / 71 typical and 74 / 82 / 95 maximum. Its hot RDS(on) rises less than the datasheet's.

1. **Rail at 9 to 12 V (README: "A 9 to 12 V mistake makes that TVS fail short").**
   - [sim, 25 °C] A stiff source drives 91 A into D1 at 9 V and 232 A at 12 V. Behind a current-limited supply D1 sits
     at 6.89 V for 0.1 A, 6.92 V for 0.25 A, 6.97 V for 1 A and 7.04 V for 3 A: 0.69, 1.73, 6.97 and 21.1 W.
   - [calc] For a 150 °C junction at 25 °C ambient D1 takes 0.86 W steady on the recommended footprint (Rth(j-a)
     about 145 °C/W, DS6905 Figure 12, p. 5) and 2.5 W with 5 cm² of copper under each lead (about 50 °C/W). D1
     survives a supply limited below about 0.13 to 0.39 A, depending on the copper.
   - Result: the README sentence holds for a stiff source and for a bench supply limited at 1 A or more. It does not
     hold for a supply limited near 0.1 A. The model has no self-heating, so the real clamp voltage, and the power,
     run a little higher.
   - The parts behind D1 stay within their absolute maxima at 12 V: 65 V (LM74700-Q1), 30 V (DMN3404LQ-7) and 19.5 V
     (TPS62903-Q1) (§4).
2. **Rail at 3.3 V (README: "3.3 V on the rail does no damage: the module browns out").**
   - [calc] U3 does not start below 3.9 V, so Q1's body diode feeds ORED_SUPPLY, which then stays at or below
     3.3 V. The EN divider (R12 300 kΩ over R13 100 kΩ) starts the regulator only at 3.88 to 4.12 V on ORED_SUPPLY
     (§3.2; EN rising 0.97 to 1.03 V, TPS62903-Q1 p. 6). So the regulator stays off and 3V3 has no supply. No part
     sees more than 3.3 V.
   - Result: the README sentence holds. "Browns out" here means the module does not run at all.
3. **VBUS above the trip (README: the switch opens between 6.03 and 6.36 V; survives 18 V; no cover for 20 V).**
   - [sim, 25 °C; the TI model has no temperature dependence] VBUS ramped at 50 mV/ms with a 10 Ω load (0.5 A) in
     place of U4. U5 opens at VBUS 6.194 V, inside the window of `ovp_divider_window.py`. USB_FAULT and
     USB_POWER_GOOD go low at the same moment. VBUS_PROTECTED then stays at 0 V (at most 1.1 µV) up to 20 V.
   - [sim] D3 leaks 0.092 µA at 18 V and 0.094 µA at 20 V, within its 0.2 µA at 25 °C (DS6905 Table 2, p. 3). At 20 V
     it is still below its 20.9 V minimum breakdown, so nothing clamps and U5's IN sits at its 20 V absolute maximum.
   - [calc] R7 and R8 (5.1 kΩ on CC1 and CC2) take 63.5 mW at 18 V, within the 64 mW the USB-C doc rates them for
     (§0, §6).
   - Result: the README sentences hold. The 6.03 and 6.36 V edges stay with `ovp_divider_window.py`; the model gives
     one nominal trip point.
4. **One rail-ground MOSFET fails open (README: "goes unnoticed").**
   - [calc] RAIL_GND reaches only D1, Q3, Q4 and the holes of J2. RAIL_GROUND_SWITCH_GATE reaches only R14, R15, Q3
     and Q4. No microcontroller pin is on either net, so nothing can see the loss.
   - [sim] With Q4 left out, Q3 carries the whole 0.970 A at the stacked corner (VIN 4.4 V) with VGS 4.32 V, the
     inputs of §2.4. As a typical part it drops 33.7 / 39.8 / 41.5 mV at 25 / 125 / 150 °C (33 to 40 mW).
   - Result: the README sentence holds. §2.4's worst case still stands: one DMN3404LQ-7 at the 77 mΩ maximum reaches
     about 149 °C at the stacked corner, against 150 °C. The README does not say that.
5. **USB only, and the RAIL GND row (README: not a return with the + row undriven; a return from about 3 V).**
   - [sim] + row floating (VIN driven by nothing), ORED_SUPPLY 5 V, load 6.6 Ω from the 3V3 hole (3.322 V) to
     RAIL_GND, Q1 off as a 30 MΩ leak (IDSS 1 µA at 30 V, DMN3404L p. 3). D1's leakage from RAIL_GND into VIN lifts
     the gates through R14 and R15.
     - With ST's D1 model alone (25 °C): gate 0.75 V, load current about 7 µA. The row is not a return.
     - With D1 as a resistor that passes its IRM maximum at VRM 5.8 V (DS6905 Table 2, p. 3; ST's model does not
       converge hot in this deck): at 20 µA (the 25 °C maximum) the gate sits at 0.86 V and the load takes 8 to
       18 µA from 25 to 125 °C. At 50 µA (the 85 °C maximum) the gate sits at 1.53 V and the load takes 0.05, 1.4
       and 7.7 mA at 25, 85 and 125 °C.
     - [calc] 0.85 V and 1.53 V against the 1.0 V VGS(th) minimum (p. 3, at 25 °C; lower when hot, Figure 7). A
       low-threshold MOSFET with a high-leakage D1, hot, makes the row a weak, partial return.
     - Typical D1 leakage is far lower (DS6905 Figure 9: under 1 µA at VRM up to 150 °C), so a typical module holds
       the gates off.
   - [sim] + row driven by a stiff source, swept 0 to 5 V, same load. At 0 V the load current is 0.000 A. The drop across Q3 and Q4 falls below 37 mV from a + row of 2.5 V
     at −40 °C, 2.3 V at 25 °C and 2.2 V at 125 °C. At 3.0 V it is 12 / 13 / 15 mV. D1 is left out of this deck: the
     row stays below its breakdown, and ST's bidirectional subcircuit does not converge below about −30 °C. At
     25 °C, with and without D1, the results differ by 50 µV at most.
   - [calc] With the datasheet maximum RDS(on) at VGS 3 V the pair drops 18.5 / 20.5 / 23.8 mV at −40 / 25 / 85 °C
     for 0.5 A at a + row of 3.0 V (VGS 2.97 V), below the 37 mV accepted in normal use (§2.5).
   - Result: "a return from about 3 V" holds. A typical part already returns from about 2.2 to 2.5 V, so "about 3 V
     or more" is the safe side. The datasheet gives no RDS(on) at VGS 3 V above 85 °C. "Not a return path" holds for
     a typical module. At the worst-case corner the row is a partial return of a few milliamperes: unreliable either
     way, which the README's advice (use the GND holes) already covers.
