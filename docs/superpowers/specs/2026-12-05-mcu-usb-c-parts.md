# mcu-stm32h725 — USB-C port parts (Task 3, revised after review, 2026-12-05)

Companion to `2026-12-05-mcu-footprint-design.md` (§3 placement, §6 power) and the plan
`docs/superpowers/plans/2026-12-05-mcu-component-selection.md` (Task 3).
**Status (2026-12-06):** the owner decided the items in §0. Decided items are tagged **[user, 2026-12-06]**. The research,
alternatives and options stay as the record of why. A **[proposed]** tag that remains was not decided separately.
Provenance: **[datasheet]** = read from a maker PDF (page or table cited; page numbers count PDF pages);
**[listing]** = a distributor or LCSC page, not a datasheet; **[snippet]** = a web-search summary I did not open;
**[analysis]** = Claude's own arithmetic or reasoning; **[not reached]** = the maker site was unreachable from here.
Proposed parts' datasheets are in `modules/mcu-stm32h725/v0.0.1/datasheets/`. Naming: `<MfgPart>_<LCSC code>.pdf`
where LCSC sells the part; otherwise the maker name stands in for the supplier code.

## 0. Owner decisions (decided 2026-12-06)

**Decided [user, 2026-12-06]:**
- **D4, receptacle: Molex 201267-0005.**
  - The owner asks Molex which operating rating is right, +85 °C or +105 °C (owner to-do). Until Molex answers, the working
    value stays +85 °C.
  - Task 7 verifies the flat bottom and the flush-with-edge position from Molex's mechanical drawing. **Closed [Task 7b,
    2026-12-06]: both pass** (the "Flat-bottom and flush check" bullet below). The fallback, Molex 217179-0001, is not needed.
  - **The USB-C port is documented as a service port.** The header holes PA11/PA12 are the rated path for hot sealed
    installations, because no receptacle reaching +125 °C was found (§2.2).
  - **Flat-bottom and flush check: closed [Task 7b, 2026-12-06], both pass.** Source: Molex drawing 2012670005
    "Product customer drawing", PSD 000 revision C2 (2025-03-08), 2 sheets, downloaded from RS Components
    (https://docs.rs-online.com/a707/A700000014532055.pdf) because molex.com timed out. A copy, `datasheets/2012670005-customer-drawing_RS.pdf`,
    is **committed [user, 2026-12-06]**: the owner chose to publish it despite its "proprietary to Molex" legend. The RS URL stays its source.
    - **Flat bottom: passes as trimmable flush per the flat-bottom constraint; trim step required.** Sheet 1 (side view):
      the four shell legs reach **2.30 mm below the seating plane**, so on the recommended 1.60 mm board they stand
      **about 0.70 mm proud** of the bottom face. The 24 contacts are SMT (sheet 2). Trim the shell legs flush with the
      bottom face after soldering (footprint doc §9, assembly step).
    - **Flush with the board edge: passes, 0.18 mm proud at Molex's recommended position.** Sheet 2 ("Recommended PCB
      layout", 1.60 mm board) draws the PCB edge **7.13 mm** ahead of the rear shell-slot centre line, and the product
      profile's mating face **0.18 mm** past that edge (7.31 mm from the same line, sheet 1). Placed on the drawing's
      PCB edge, the face overhangs the module edge by 0.18 mm. Placed 0.18 mm further inboard, it is exactly flush, and
      the front shell-slot copper (front edge 0.47 mm inside the drawing's PCB edge) still lands on the board
      [analysis].
    - **J1 edge position, decided [user, 2026-12-06]: Molex's recommended position.** The layout puts the drawing's PCB edge,
      which the KiCad footprint `USB_C_Receptacle_Molex_201267-0005` marks on F.Fab, on the module edge. The mating face then
      sits 0.18 mm proud, so a ±0.2 mm edge-cut tolerance does not recess it in any practical sense: at the far end of that
      tolerance it is at most 0.02 mm behind the cut edge [analysis]. The 0.18 mm inboard position is not used.
    - The Task 7a finding below (part sheet only, no dimensions) is superseded.
    - [Task 7a, 2026-12-06] `2012670005_C565324.pdf` (renamed from `2012670005_Molex.pdf` in Task 7a-2, same bytes) is Molex's 2-page part sheet, not the mechanical drawing. It gives "PCB Locator: Yes", "PCB Retention: None",
      "Termination Interface: Style: Surface Mount" and "PCB Thickness - Recommended: 1.60mm" (p. 1), with no dimensions. The family datasheet
      lists 201267 as "Top-mount, Stand-off 0.35mm" and gives its PCB thickness as 1.60 mm (`Molex-USB-Type-C-family_987651-4081.pdf` p. 6 and p. 5).
      DigiKey lists "Surface Mount, Right Angle; Through Hole", which most likely means the locator pegs go into holes [inferred].
      Whether those pegs reach past the bottom of a 1.6 mm board, and where the mating face sits against the board edge, needs the sales
      drawing.
    - The sales drawings (`molex.com/.../2012670005_sd.pdf`, and `2171790001_sd.pdf` for the fallback, which LCSC links as the C3197684
      datasheet) did not load from this machine (molex.com timed out). The LCSC and Farnell copies for 201267-0005 are the same part
      sheet. The EasyEDA model API refused the request (403).
    - [Task 7a] Owner to-do, now closed for 201267-0005 by the RS copy above: download both sales drawings, or measure a
      sample. The fallback 217179-0001 stays unchecked; it is no longer needed.
    - **Sourcing correction:** Molex 2012670005 is on LCSC as **C565324** (9,530 in stock, $1.84 at 1, seen 2026-12-06 on LCSC's product
      API). §2.1 is corrected to match [Task 7a-2].
- **D3, VBUS and CC fault ceiling: 18 V**, using the **TI TPS25940A-Q1** OVP switch (§5.1, §5.3).
  - Residual risk, documented: 20 V is the part's absolute maximum (22 V for 10 ms), so a 20 V (PD) source, about 21 V with
    ringing, is not covered (§5.1).
  - The leadless WQFN package is accepted.
  - Rd on CC is therefore rated for 18 V, 64 mW at the fault ceiling (§6).
- **ESD array: TI TPD2E2U06-Q1 approved** (§3.2). **The bench IEC 61000-4-2 test (§4) is mandatory**, and the module README
  lists it.
- **Receptacle shell (SHIELD): straight to module GND [user, 2026-12-06, KiCad plan question 1].** The owner chose "Straight to GND"
  over an RC to GND or leaving it open: the shortest path for a discharge into the ground plane, away from D+, D− and VBUS, and no
  added part. The unused TX/RX and SBU contacts are left unconnected (USB 2.0 full-speed device).

The numbered items below are the original questions. Their answers are above.

1. **No Type-C receptacle reaching +125 °C was found in any maker datasheet.** Best readings: Molex 201267-0005
   at +105 °C (part sheet) or +85 °C (family datasheet), the two Molex sheets disagree; most others +85 °C.
   The owner chose Molex 201267-0005 (D4, §2.4). The hot end is not relaxed by me.
2. **HYP TC020-24LB02R-C3 is −25…+85 °C per its own drawing**; the +165 °C figure is only in the LCSC listing.
3. **VBUS fault ceiling (decided: 18 V, D3):** what must the module survive on VBUS and CC: 5.5 V only, up to 18 V, or higher? The
   only Grade 1 OVP part verified (TPS25940xx-Q1) is recommended to **18 V**; 20 V is its absolute maximum
   (22 V for 10 ms). No Grade 1 part with a higher ceiling was found (§5).
4. **ESD (array approved, bench test mandatory):** the datasheet-checkable criteria pass for the chosen array; MCU survival of a 8 kV strike cannot be
   shown from datasheets. **A bench IEC 61000-4-2 test is mandatory** (§4).
5. **Task 2 and Task 4 hand-offs** (§5.4, §6).

## 1. Context used

- USB Full Speed device only; PA11 = D−, PA12 = D+ (DS13311, FT_u pins). The ROM DFU bootloader uses it.
- D+/D− also go to header holes. **Protection sits between the connector and the MCU; the header tap is on the
  MCU side.**
- Owner rule: prefer purpose-built ICs where they exist (global constraints). Surveyed first in §3 and §5.
- MCU ESD: **2 kV HBM on PA11/PA12** (DS13311 Table 52, p. 157 gives 1000 V; footnote 2, p. 158: "Excluding
  VFBSMPS, the maximum value is 2000 V"); CDM 250 V (LQFP).
- MCU pin limits for PA11/PA12 (FT_u): input ≤ min(VDD, VDDA, VDD33USB, VBAT) + 4.0 V (Table 10, p. 114), 7.3 V
  with 3.3 V supplies, 4.0 V unpowered. Positive current injection on PA12 is 0 mA (Table 54, p. 158). This is a
  DC limit for sustained faults, not a yardstick for ESD pulses (§4).

## 2. Receptacle

### 2.1 Candidates (ranked by closeness to the requirement; all fail the hot end)

| Rank | Part | Hot end | Cold end | Mating cycles | Mates with | Stock (as seen 2026-12-05) |
|---|---|---|---|---|---|---|
| 1 | Molex **201267-0005** (2012670005), 24 pos, right-angle top-mount SMT | **+105 °C** [datasheet: Molex part sheet generated 2020-09-23 and 2019-01-16, p. 1, "Temperature Range – Operating −40° to +105°C"] **versus +85 °C** [datasheet: Molex family datasheet "USB Type-C Connectors", 2021-02-26, p. 5, "−30 to +85°C (105450, 105455, 201267 …)"] | −40 °C (part sheet) or −30 °C (family datasheet) | 20,000 (part sheet p. 1); 10,000 min (family datasheet p. 5) | USB Type C plug/cable, "Lock to Mating Part: Yes", recommended PCB 1.60 mm (part sheet p. 1) | DigiKey 23,117 plus 5,000 at the factory, $2.92 at 1 [listing]. **LCSC C565324, 9,530 in stock, $1.84 at 1 (2026-12-06) [Task 7a-2 correction; the earlier "not found" was wrong]** |
| 2 | Molex **217179-0001** (2171790001), 24 pos (16 + 8 dummy). **Top mount, single row, SMT** [datasheet: family datasheet p. 6, "217179 … Top Mount, Single Row, SMT"; 217183 is the "Top Mount, Dual Row, Hybrid" part]. Task 7a-2 corrected the earlier "hybrid SMT + through-hole" | +85 °C [datasheet: family datasheet p. 5, "−40 to +85°C (… 217179 …)"] | −40 °C | 10,000 (family datasheet p. 5) | standard plug | **LCSC C3197684, 5,422** (5,022 on 2026-12-06); DigiKey 59,238 [listing] |
| 3 | HYP **TC020-24LB02R-C3**, 24 pos | **+85 °C** [datasheet: sheet 2/2 note 3] (listing +165 °C is contradicted) | −25 °C | 10,000 [datasheet: sheet 2/2 note 2] | standard plug | **LCSC C23376530, 670** |

**Which Molex 201267 sheet governs.** Neither is binding. The binding document is the product specification
PS-2012670005-000, which both sheets list and which I could not fetch (molex.com is unreachable from this machine).
The part sheet is specific to the order code but older (2019/2020); the family datasheet is newer (2021) and
covers the whole series. **Working value: +85 °C**, until the product specification is obtained. The +105 °C
reading must not be relied on. This is a question for the owner or Molex, not a ruling.

Rejected or leads (receptacles):

| Part | Finding |
|---|---|
| Hirose AU1FRA-24P(805) / AU1FR | **Rejected.** Mating durability "No physical damage. 10 times" [datasheet: AU1 catalog p. 4, same page as "−40 to +105°C"]. A DigiKey article's "over 10,000" does not override the maker catalog. It is a keyed, CPA-latched automotive harness system with a five-part plug (catalog p. 2, p. 8); a standard Type-C plug is unlikely to mate [analysis]. Not on LCSC. |
| JAE DX07 | **Lead, no +125 °C receptacle found.** The JAE page ("Heat resistant up to 125°C, cleared automotive spec tested") is series-level. In the maker brochures the **plug** DX07P022AA6 is "−40℃ 〜 +125℃ (for evaluation to automotive specifications)", including temperature rise when energized [datasheet: JAE MB-0301-7, p. 2]. The **receptacle** brochure DX07S024J says −40…+85 °C [datasheet: p. 2]. Ask JAE sales whether an automotive-tested receptacle code exists. |
| Würth WR-COM Type C receptacle | **Lead, not reached.** "−40…+120 °C" was reported by a web-search snippet only; the maker datasheet URLs returned "Access Denied" or 404. Even +120 °C is below +125 °C. |
| SHOU HAN TYPE-C16PIN (C393939) | −30…+80 °C [datasheet: approval sheet p. 2] |
| G-Switch GT-USB-7010ASV, kinghelm KH-TYPE-C-16P, HCTL HC-TYPE-C-16P-01A | +85 °C per listings; datasheets not text-readable |

### 2.2 Does any receptacle reach +125 °C?

**No, not in any maker datasheet I could open.** The nearest are the Molex 201267 part sheet at +105 °C (conflicting
with its own family datasheet at +85 °C), the JAE DX07 plug at +125 °C (a plug, evaluation-only), and the Würth
snippet at +120 °C (unverified). The LCSC listing search is blocked from this machine, so a part on LCSC could
exist that I did not see.

### 2.3 HYP TC020-24LB02R-C3: flat bottom, placement, flush with the board edge

The PDF is image-only (no text layer, so the `pdftotext` part-number check cannot work). The title block reads
"TC020-24LB02R-C3 … TYPE C 板上单壳 (CL=1.75 L=10.0mm)". I read the rendered sheets.

- **Legs and contacts below the seating plane [datasheet: sheet 1, side view, "1.20 ± 0.10" dimension to the leg
  tips; the thin contact pins end about 1.4 mm below, by my scale measurement against the 3.16 mm body height].**
  Against a 1.6 mm board the legs end **about 0.4 mm inside** the board and the contacts about 0.2 mm inside. No
  trimming is needed. (My earlier "1.62 / 1.37 mm tails" reading was wrong: those are horizontal dimensions in
  section A-A.) Confirm with the 3D model.
- **The D+/D− contacts are through-hole too, not only the shell legs.** Sheet 2 shows round plated holes for the
  B-row contacts (B2, B3, B4, B5, B6, B7, B8, B9, B10, B11) and the parts list has a "DIP contact" row. **SMT-only
  mounting is not possible with this part.** The tails are short enough to stay inside the board, as above.
- **Placement, lateral [analysis]:** shell width 8.94 ± 0.10 mm (sheet 1; layout pattern 9.00 mm). Centered
  13.97 mm from the center line, the body spans 9.50…18.44 mm. Clear of the rail pins at ±1.27 mm by 8.2 mm, and of
  the inner row at 24.13 mm by 5.7 mm.
- **Flush with the board edge [analysis, medium-low confidence from reading dimension lines]:**
  - From the side view, the mating face is **7.75 mm** from the contact row (dimension "7.75") and the front shell
    legs are **7.75 − 4.10 = 3.65 mm** behind the mating face.
  - The layout drawing (sheet 2, "Recommend P.C.B layout") places a heavy reference line **1.15 mm** past the
    front shell-leg slot centers. If that line is the drawing's board edge, the mating face overhangs it by
    3.65 − 1.15 = **2.5 mm**.
  - For a face **flush** with the module edge (x = ±35.56 mm of the 71.12 mm length), place the front leg slot
    centers **3.65 mm inboard** (x = 31.91 mm) and the contact row **7.75 mm inboard** (x = 27.81 mm). The body
    rear is 10.00 ± 0.30 mm from the face, so it ends near x = 25.56 mm. The heavy line then sits 2.5 mm inside
    the board, which is harmless.
  - Neither the 2.2" width (the body is within y = 9.50…18.44 mm of 27.94 mm) nor the header rows (|y| ≥ 24.13 mm)
    conflict.
  - Task 7 must confirm with the HYP 3D model; the 2.5 mm overhang reading is the figure that settles it.
- **Molex 201267-0005: checked in Task 7b [2026-12-06] from Molex's drawing (https://docs.rs-online.com/a707/A700000014532055.pdf), see §0.** Flat bottom passes
  as trimmable flush: the shell legs reach 2.30 mm below the seating plane (sheet 1), about 0.70 mm proud of a 1.60 mm
  board, so a trim step is required. The mating face sits 0.18 mm past the drawing's PCB edge (sheet 2). **217179-0001:
  not computed, and no longer needed.** (Task 7a had no drawing for either part. The "Through Hole" in DigiKey's listing
  is most likely the four plated shell legs [analysis].) **Edge position decided [user, 2026-12-06]: Molex's recommended position**,
  with the drawing's PCB edge on the module edge, so the mating face sits 0.18 mm proud (§0).

### 2.4 Owner decision [user, 2026-12-06, D4]

**Decided: option A, Molex 201267-0005.** Fallback if Task 7's drawing check fails: option B, Molex 217179-0001. [Task 7b,
2026-12-06: the check passed, so the fallback is not needed.]
- Owner to-do: ask Molex which rating is right, +85 °C or +105 °C (product specification PS-2012670005-000).
- Task 7: verify the flat bottom (no legs or contacts below the seating plane beyond the board) and the flush mating face from
  Molex's mechanical drawing. **Closed [Task 7b, 2026-12-06]:** flat bottom passes as trimmable flush (legs about 0.70 mm
  proud of a 1.60 mm board; trim step required), and the mating face is 0.18 mm proud at Molex's recommended edge position
  (§0, §2.3). **That position is the decision [user, 2026-12-06, J1 edge (a)].**
- **Service port.** The USB-C port is documented as a service port. For a hot sealed installation, the rated path is the header
  holes PA11/PA12 (footprint doc §9).

The options as the evidence stood when the owner decided:
- **A (chosen).** Molex 201267-0005, working value +85 °C, possibly +105 °C if Molex's product specification confirms it.
  Cold end −40 °C or −30 °C. Standard plug, 20,000 cycles. Legs and flush position unverified. [Task 7b, 2026-12-06:
  since verified from Molex's drawing, see §0.]
- **B (fallback).** Molex 217179-0001 (+85 °C, −40 °C, LCSC, flat-bottom unverified).
- **C (not chosen).** HYP TC020-24LB02R-C3 (+85 °C, −25 °C), the only one whose drawing I could check (flat bottom passes,
  flush computed in §2.3).
- **D (not taken).** Ask JAE and Würth for an automotive-tested receptacle code, then re-run this survey.

## 3. D+/D− and port protection

### 3.1 Purpose-built ICs (surveyed first)

| Part | Covers | Temperature | Qualification shown | Verdict |
|---|---|---|---|---|
| Microchip **UCS4002-E/6NVAO** | D+, D−, CC short-to-battery (24 V DC), ESD on connector side | **Operating junction −40…+125 °C only**; no ambient rating [datasheet p. 1, p. 14, p. 35] | "VAO = AEC-Q100 Automotive Qualified" (p. 35). **No grade stated.** | **Demoted; not proposed.** Grade 1 and ambient rating are not proven. Orderable code not found at DigiKey; LCSC search blocked. Leadless VQFN. CC channel is of no use on a bus-powered sink (it needs Rd on the connector side, §6). No VBUS protection. Becomes proposable again if Microchip's PPAP or grade letter shows Grade 1 and an ambient rating for the /6NVAO code. |
| TI TPD4S201-Q1, TPD4S481-Q1 | CC, SBU (SBU channels can protect D±) | Grade 2: −40…+105 °C ambient [datasheet p. 1] | AEC-Q100 | Fails +125 °C. |
| ST TCPP01-M12 | CC OVP, VBUS OVP gate driver | Tj −40…+125 °C [datasheet p. 1] | None shown | No D+/D− coverage. |
| Diodes DPO2039DABQ-13 | CC and D± OVP | TJ −40…+150 °C; R_DS(on) tables only to +105 °C; no ambient grade [datasheet p. 3–4] | AEC-Q100 stated (p. 1) | OVP only, no IEC 61000-4-2 rating (HBM ±2 kV, CDM ±0.5 kV, p. 3). |
| ST USB6B1RL | D+/D−, VBUS | −40…+85 °C [datasheet p. 2] | Not AEC-Q101 | Fails. 15 pF D+ to D−, 25 pF to GND. |

Conclusion: **no purpose-built D+/D− port protector is shown to meet the temperature and Grade 1 rules**, so the
discrete array below is proposed. The owner rule is honoured by surveying first, not by accepting an unproven part.

### 3.2 Discrete ESD array for D+/D− **[user, 2026-12-06]**

All are AEC-Q101 (the discrete rule); the exact orderable code is checked.

| Rank | Part | Ch. | Package | Capacitance | Clamp (typical, 25 °C) | Temp. | IEC / ISO rating | Stock (as seen) |
|---|---|---|---|---|---|---|---|---|
| **1 [user, 2026-12-06]** | TI **TPD2E2U06QDBZRQ1** | 2 | SOT-23-3, leaded, hand-reworkable | **1.5 pF typ, 1.9 max** (Table 6.7, p. 5) | 9.7 V at 1 A, 12.4 V at 5 A, TLP; R_DYN 0.6 Ω (p. 5; typical, 25 °C, notes 1 and 3) | **TA −40…+125 °C** (Table 6.5, p. 4) | IEC 61000-4-2 **±25 kV contact**, ±30 kV air; ISO 10605 ±20 kV (p. 1, 4) | **LCSC C488151, 4,580 in stock (2026-12-06) [Task 7a-2 correction]**. DigiKey 213,185 |
| 2 | ST **USBLC6-2SC6Y** (LCSC C2969755) | 2 + VBUS clamp | SOT-23-6, leaded | 2.5 pF typ, 3.5 max (Table 2, p. 2) | 12 V max at 1 A, 17 V max at 5 A, 8/20 µs (Table 2, p. 2) | Tj −40…+150 °C (Table 1, p. 2) | ISO 10605 15 kV contact (p. 1) | **LCSC C2969755, 13,435** |
| 3 | TI TPD4E05U06QDQARQ1 (C81353) | 4 | USON-10, leadless | 0.42–0.5 pF typ (p. 1) | 10 V at 1 A, 14 V at 5 A TLP (p. 5) | TA −40…+125 °C (p. 4) | IEC ±12 kV contact (p. 1) | C81353, 6,804 |

File note [Task 7a-2]: `TPD2E2U06QDBZRQ1_C488151.pdf` is the TI datasheet obtained via DigiKey in Task 3, renamed from
`TPD2E2U06QDBZRQ1_DigiKey.pdf` (same bytes) because the part has the LCSC code C488151.

Not used: LCSC C5310974 ("USBLC6-2SC6Y", brand TECH PUBLIC, not ST, no qualification evidence); C19170930
(ElecSuper, −40…+85 °C).

Sustained-fault check against the DC limit (this is where the DC limit applies, §4): the array stand-off is 5.5 V
and breakdown is ≥ 6.5 V, above the 3.6 V signal range. A 5 V short from VBUS onto D± stays below the 7.3 V
powered limit and does not turn the diode on. With the MCU unpowered the limit is 4.0 V and PA12 allows 0 mA of
positive injection, so a short from VBUS onto D± with the MCU off is **not** covered by the array; only an OVP
series switch (UCS4002, DPO2039) covers it. State to the owner as an accepted risk or a reason to revisit §3.1.

## 4. ESD criterion (replaces the earlier "clamp below the DC absolute maximum" test)

The DS13311 7.3 V figure is a DC limit; a TVS clamp is a 100 ns (TLP) or 8/20 µs figure at 1–30 A. Every TVS on
the market exceeds the DC limit at ESD currents, so that test cannot discriminate. The checkable criteria are:

| Criterion | TPD2E2U06QDBZRQ1 | USBLC6-2SC6Y |
|---|---|---|
| (a) Stand-off above the 3.6 V signal | 5.5 V (p. 5) | 5.25 V at 10 nA typ (Table 2) |
| (b) Breakdown as low as possible above it | 6.5–8.5 V (p. 5) | 6 V min at 1 mA (Table 2) |
| (c) IEC 61000-4-2 rating at the connector pin | ±25 kV contact (p. 1) | not stated; ISO 10605 15 kV contact |
| (d) Lowest clamp and R_DYN at the pulse | 9.7 V / 12.4 V at 1 / 5 A TLP, 0.6 Ω (typ, 25 °C) | 12 V / 17 V max at 1 / 5 A, 8/20 µs |
| (e) Low capacitance for Full Speed (12 Mbit/s) | 1.5 pF | 2.5 pF |
| (f) Placement at the connector, before the header tap and the MCU | layout item | layout item |
| MCU's own rating, PA11/PA12 | **2 kV HBM** (DS13311 Table 52, p. 157; footnote, p. 158) | same |

The array passes (a)–(e) on its datasheet; (f) is a layout rule. What reaches the MCU pin depends on the layout,
the cable and the discharge path, and **cannot be derived from these datasheets**. For example, near
8.5 V + 0.6 Ω × 16 A ≈ 18 V across the diode 30 ns into an 8 kV strike **[analysis]**. So:

**A bench IEC 61000-4-2 test on a prototype (contact discharge to the connector shell, VBUS, D+, D−) is
mandatory.** Added series impedance conflicts with the 28–44 Ω driver requirement (DS13311 Table 118, p. 243,
which says no external series resistor is needed), so it is not proposed.

Correction of the UCS4002 figure: its "8 V typ" clamp is **not an ESD figure**. It is the module-side clamp during
a 24 V hot-plug short into 30 Ω (Table 2-2, p. 16). Its ESD ratings are ±8 kV contact IEC and ±7 kV contact
ISO 10605 on D±_C (abs. max block, p. 14). Its D±_C OVP threshold is 3.6 V min, 4 V typ (p. 15), so a USB Full
Speed high level near 3.6 V could trip it **[analysis]**; its series FET is 4 Ω typ and 6.5 Ω max (p. 15),
against a 28–44 Ω driver.

## 5. VBUS: fault ceiling, OVP and TVS

### 5.1 Threat model (owner chose one ceiling: 18 V, D3 [user, 2026-12-06])

The module is a sink with Rd only and no PD controller, so a compliant source supplies only 5 V (vSafe5V) **[general
knowledge]**. Anything higher on VBUS or CC comes only from a faulty or non-compliant charger, a damaged cable, or
a shorted connector. The ceiling must be one number, used for VBUS and CC alike. A 20 V source can reach about 21 V
(USB PD output tolerance ±5 %) and hot-plug ringing on a ceramic input capacitor goes above the source voltage
**[general knowledge; confirm]**, so a "20 V" fault is not a 20 V design point.

| Ceiling | What it buys | VBUS scheme | CC requirement |
|---|---|---|---|
| **5.5 V only (faults out of scope)** | Compliant sources; no fault tolerance | TVS at the connector, no OVP | no special Rd rating |
| **≤ 18 V sustained (chosen, D3)** | Covered by TPS25940xx-Q1 within its **recommended** 2.7–18 V range (p. 5). Does not cover a PD 20 V source (about 21 V), nor its ringing | OVP switch + TVS (§5.3) | Rd rated for 18 V (64 mW) |
| **20–24 V** | **Not covered by a Grade 1 part I could verify.** At 20 V the TPS25940xx-Q1 sits at its absolute maximum continuously ("extended exposure may affect device reliability", Table 7.1 note, p. 5); 21 V exceeds it (22 V allowed only 10 ms) | none proposed; a higher-rated Grade 1 OVP part is needed | Rd rated for 24 V (113 mW) |

### 5.2 Purpose-built OVP ICs (AEC-Q100), surveyed per the owner rule

| Part | Input rating | Qualification | OVP behaviour | Verdict |
|---|---|---|---|---|
| **TI TPS25940xx-Q1** (TPS25940AQRVCTQ1) | 2.7–18 V operating; **abs. max 20 V, 22 V for 10 ms** (p. 5, Table 7.1) | **AEC-Q100 Grade 1, −40…+125 °C ambient** (p. 1) | OVP threshold set by a divider on a 0.99 V ±2 % reference (V(OVPR), p. 6); disable delay 2 µs (p. 8); reverse-current comparator trips at −55…−77 mV, so it is not an ideal diode (p. 7); 42 mΩ; WQFN-20 3 × 4 mm leadless | **[proposed] for an ≤ 18 V ceiling only.** Datasheet-proven Grade 1. Recommended input is 18 V (p. 5); 20 V is the absolute maximum and above it nothing is guaranteed. Leadless WQFN-20: accepted because no leaded Grade 1 OVP switch with reverse blocking was found, and it is a rework risk (hot air needed) the owner should weigh. **On LCSC: C2155733, 250 in stock, $3.21 at 1 (2026-12-06) [Task 7a-2 correction]**; low stock, so check it at order time. |
| TI TPS25200-Q1 (TPS25200QDRVRQ1) | 2.5–6.5 V operating; abs. max IN **20 V** (p. 3, no 18 V-class recommendation, so lower margin than TPS25940) | AEC-Q100 stated, **grade not stated**; junction −40…+125 °C only (p. 4); order table "−40 to 125" (p. 21) | Fixed 5.25–5.55 V output clamp, disconnect above 7.6 V (p. 1, p. 5) | Fallback; grade and ambient not proven, same problem as UCS4002. WSON-6 leadless. |
| TI LM74502-Q1 | 60 V class | AEC-Q100 [snippet] | OV threshold about 37 V [snippet] | Threshold far above a 5 V rail; not suitable. |
| ADI LTC4367 | up to 100 V [snippet] | AEC-Q100 [snippet]; grade not seen | adjustable OV/UV [snippet] | **Lead, not verified:** analog.com was unreachable. This is the only candidate that might reach a ceiling above 18 V. A second web search (round 2) for a Grade 1 OVP or eFuse part with a 28–60 V rating from onsemi, Diodes, MPS, Richtek, ADI or Nexperia returned none; TI's 28 V eFuse family has no -Q1 datasheet (TI returns 404 for TPS25947-Q1, TPS2663-Q1, TPS2595-Q1 and similar). |

### 5.3 VBUS scheme (for the ≤ 18 V ceiling) **[user, 2026-12-06, D3: TPS25940A-Q1 OVP]**

The owner approved the bidirectional SM6T6V8CAY on VIN (power-path doc). The OUT-side TVS (item 2) is **decided [user, 2026-12-06]:
ST SM6T7V5AY (D2)**, together with lockout option 2 and the ERA-6AEB divider (decision D8 (a)) in item 4, "Coupled owner decision".
It replaces the first pick, SM6T6V8AY, which closed no lockout band [Task 7c, 2026-12-06]. The input-side TVS (item 3) is decided **[user, 2026-12-06]**: fit one with stand-off above 18 V; no low-voltage TVS on the connector side.

1. Connector VBUS → **OVP switch TPS25940xx-Q1**, trip threshold from a divider on the OVP pin (V(OVPR)
   0.99 V ±2 %, p. 6). It opens in about 2 µs on an over-voltage (p. 8). **It is not the ideal diode**: its reverse-current comparator only trips at V(IN) − V(OUT) = −55…−77 mV (−66 mV typ, V(REVTH), Table 7.5, p. 7), so roughly 0.9–3 A can flow backwards through the 42 mΩ switch before it opens [analysis, from the Task 2 review]. The ideal diode (LM74700-Q1 plus MOSFET, Task 2) goes after it.
   **Trip window [analysis]:** the trip must sit above 5.5 V (vSafe5V maximum) and below D2's minimum breakdown at the
   cold end: 7.13 V × (1 + 6.1 × 10⁻⁴ × (−65)) ≈ 6.85 V at −40 °C for the decided SM6T7V5AY (SM6T Table 2 note 1, p. 3); the
   first pick, SM6T6V8AY, gave 6.45 V × (1 + 5.7 × 10⁻⁴ × (−65)) ≈ 6.21 V.
   With ±2 % on the reference plus divider tolerance the window is tight, so the divider is ±0.1 % thin film (ERA-6AEB,
   item 4) and the tolerance goes into the Task 2 hand-off. **Decided [user, 2026-12-06]:** 6.19 V nominal trip,
   **6.026–6.360 V** worst case, re-enable floor 5.591 V (item 4). The first divider's 5.83 V nominal and 5.570–6.107 V stay in
   item 4 as the record [Final review fix, 2026-12-06: the 6.0 V nominal first written here does not fit the worst case].
2. **TVS on the OUT side of the switch, as TI's own §11.1 specifies: "A 18-V TVS across output to GND to absorb
   positive spikes" (TPS25940-Q1 p. 38).** TI names an **18 V** TVS there. On this 5 V node an 18 V part would clamp
   far above what the ORing element and regulator downstream can take (§5.4), so the first proposal was a 5.8 V
   stand-off TVS, ST SM6T6V8AY (LCSC C2970030, 2,225 in stock). **Decided [user, 2026-12-06]: ST SM6T7V5AY (D2)**, the next
   row of the same table, with a 6.40 V stand-off (item 4, lockout measure 3): VRM 6.40 V, VBR 7.13–7.88 V at 10 mA, VCL 11.3 V
   at 53 A (10/1000 µs) and 15.2 V at 266 A (8/20 µs), αT 6.1 × 10⁻⁴/°C (Table 2, p. 3). At 125 °C its VBR maximum is about
   8.36 V and its VCL about 12.0 V at 53 A; its minimum breakdown at −40 °C is 6.847 V [analysis, `mcu-calculations/ovp_divider_window.py`].
   The decided trip maximum, 6.360 V, sits 40 mV below its stand-off. LCSC C1975643, 25 in stock on 2026-12-06. The
   SM6T6V8AY figures below are the record of the first pick. If Task 2's downstream parts tolerate it, TI's
   18 V figure is the alternative. The TVS sees only the few microseconds before the switch opens. Datasheet: AEC-Q101 (p. 1), VRM 5.8 V, VBR 6.45–7.14 V, VCL 10.5 V at 57 A
   (10/1000 µs), 14.4 V at 275 A (8/20 µs), R_D 0.059 Ω (Table 2, p. 3), Tj −55…+150 °C (p. 2). At 125 °C
   (αT 5.7 × 10⁻⁴ per °C, note 1) VBR max is about 7.55 V and VCL about 11.1 V at 57 A [analysis]. A trip above
   5.8 V puts the TVS above its stand-off, where its leakage is not specified. (The decided SM6T7V5AY keeps the whole
   decided trip window below its 6.40 V stand-off; only an added 1 % resistor drift, 6.468 V, crosses it.)
   TI itself recommends an input ceramic capacitor and an optional TVS for hot-plug transients on this family
   (TPS25940-Q1 §11.1, p. 38).
3. **Input side (the connector VBUS pin), judged on the pulse criteria of §4, not the DC maximum.** The switch
   input is rated ±3 kV HBM (Table 7.2, p. 5), with no IEC 61000-4-2 rating. Two things limit what a
   strike or hot-plug transient does there:
   - **Input capacitor charge sharing:** the IN capacitor absorbs part of an ESD or hot-plug pulse. Item 4 sets its
     value (C39, 6.8 µF, approved [user, 2026-12-06, D9 (a)]); its placement at the connector is a layout item.
   - **An optional IEC-rated input TVS, judged at the pulse:** a low stand-off (5.8 V) TVS such as SM6T6V8AY clamps
     an ESD pulse near its VCL (10.5 V at 57 A, 14.4 V at 275 A). That is a pulse clamp above the DC rating
     but for nanoseconds, the same situation as the D± array (§4). Its drawback is the sustained fault: on the
     connector side it conducts any fault above about 7 V and fails short. Whether to accept that (sacrificial
     element, safe failure) or rely on the capacitor alone was left to the owner.
   - **Decision [user, 2026-12-06]:** no low-voltage TVS on the connector side. It would conduct any 7–18 V fault
     and fail short, which cancels D3. Instead, **fit a TVS whose stand-off is above 18 V** on the connector VBUS
     pin, plus the input ceramic capacitor placed right at the connector. That TVS does not conduct inside the
     18 V ceiling. It catches ESD and the hot-plug ringing of a > 5 V fault source (a 12 V source plugged in live
     can ring toward 24 V [typical, low-damping ceramic input], above the switch's 20 V absolute maximum). Its
     limit: at large surge currents it clamps about 30 V, so it protects the switch from ESD and ringing, not from
     a large surge (documented residual risk, as for D3). ESD charge-sharing estimate [analysis]: an 8 kV IEC 61000-4-2 discharge is 150 pF × 8 kV ≈ 1.2 µC,
     which lifts the 6.8 µF C39 by about 0.18 V (0.21 V at its 5.73 µF effective value, item 4) [Final review fix, 2026-12-06:
     this line first said 10 µF and 0.12 V], so the capacitor takes most of the charge if it sits at
     the connector. The bench ESD test with a VBUS discharge still verifies this.
   - **Pick, approved [user, 2026-12-06, short list]: ST SM6T22AY** (unidirectional, SMB / DO-214AA, LCSC **C1974287**, 1,580 in stock
     on 2026-12-06). Checked in DS6905 Rev 11 (`SM6T22AY_C1974287.pdf`, the family sheet LCSC serves for C1974287):
     - AEC-Q101 qualified (p. 1). Tj −55…+150 °C (Table 1, p. 2).
     - VRM 18.8 V; IRM ≤ 0.2 µA at 25 °C, ≤ 1 µA at 85 °C; VBR 20.9 / 22 / 23.1 V (minimum / typical / maximum) at 1 mA, 25 °C
       (Table 2, p. 3). The earlier from-memory figures were right.
     - VCL ≤ 30.6 V at 20 A (10/1000 µs, RD 0.375 Ω) and ≤ 39.3 V at 102 A (8/20 µs, RD 0.159 Ω); αT 9.2 × 10⁻⁴/°C (Table 2, p. 3).
     - **Minimum breakdown at −40 °C:** 20.9 V × (1 + 9.2 × 10⁻⁴ × (−65)) = **19.65 V** (Table 2 note 1), above 18 V. At −55 °C it is 19.36 V.
       Inside the 18 V ceiling the diode stays below its stand-off, so it leaks only IRM.
     - **What it does not cover [analysis]:** the minimum breakdown at 25 °C (20.9 V) already sits above the switch's 20 V absolute
       maximum, and at 125 °C the maximum breakdown rises to 23.1 V × (1 + 9.2 × 10⁻⁴ × 100) ≈ 25.2 V. Ringing between 20 V and the
       breakdown reaches the TPS25940A-Q1 unclamped (22 V is allowed for 10 ms only). No SM6T code fits between: SM6T18AY has VRM 15.3 V,
       below the 18 V ceiling. This follows from the decided stand-off above 18 V; the input capacitor at the connector is what limits
       ringing below breakdown. **The owner accepted this unclamped band, from 20 V to about 21 V [user, 2026-12-06, short list].**
     - **Fallback:** ST SM6T22CAY (bidirectional, same electrical row in Table 2, marking MKY, Table 6 p. 13). It also blocks a reversed
       VBUS source, which the unidirectional part conducts forward. LCSC **C2970498**, 1,600 in stock on 2026-12-06.
     The "about 30 V" clamp figure above is the 10/1000 µs value at 20 A; at the 8/20 µs surge rating it is 39.3 V.
   This scheme does not cover a 20 V PD source (about 21 V) or its hot-plug ringing; see §5.1.
4. **TPS25940A-Q1 external parts [Task 7a-2; every pick approved or decided by the owner, 2026-12-06, recorded in Task 7c].** Datasheet SLVSDJ0E (`TPS25940AQRVCTQ1_C2155733.pdf`, renamed from
   `TPS25940AQRVCTQ1_TI.pdf`, same bytes). The calculations are committed in `mcu-calculations/` [Final review fix, 2026-12-06]:
   `ovp_divider_window.py` (trip and re-enable window, the lockout band, the OUT-side TVS options),
   `ovp_hot_plug_filter_simulation.py` (hot-plug ringing and the OVP-pin filter) and `usb_current_limit_check.py` (ILIM).
   - **OVP divider, decided [user, 2026-12-06, lockout option 2 with D8 (a)]: R16 = 53.6 kΩ, Panasonic ERA-6AEB5362V (IN to OVP);
     R17 = 10.2 kΩ, ERA-6AEB1022V (OVP to GND).**
     - Ratings: ±0.1 %, ±25 ppm/°C, AEC-Q200, −55…+155 °C (`ERA-6AEB1022V_C4131009.pdf`, the ERA series sheet, p. 1–2).
     - **Nominal trip: 0.99 V × 63.8 / 10.2 = 6.19 V.** Worst case [analysis, same method as below;
       `mcu-calculations/ovp_divider_window.py` section 1]:

       | | 25 °C | −40 °C | 125 °C |
       |---|---|---|---|
       | Trip (rising) | 6.052–6.333 V | 6.035–6.351 V | 6.026–6.360 V |
       | Re-enable (falling) | 5.615–5.895 V | 5.599–5.911 V | 5.591–5.920 V |

     - Margins (script section 3): 526 mV above 5.5 V; 497 mV below D2's 6.847 V minimum breakdown at −40 °C; 140 mV below
       §5.4's 6.5 V. The trip maximum is 40 mV below D2's 6.40 V stand-off. With an added 1 % resistor drift (an assumption for
       ERA: the Panasonic sheet held here gives no life-test figure): trip 5.926–6.468 V, re-enable floor 5.498 V (2 mV short of
       5.5 V), 32 mV below 6.5 V.
     - Divider current at 5 V: 78 µA. The OVP pin sees 2.88 V at 18 V; its absolute maximum is 20 V (p. 5).
     - Power [analysis]: at the 18 V fault R16 dissipates 18² × 53.6 / 63.8² ≈ 4.3 mW and R17 about 0.8 mW. ERA-6A is rated
       0.125 W at 85 °C, derated linearly to 0 at 155 °C (sheet p. 2, ratings table; p. 3, derating curve): about 33.9 mW at a
       local 136 °C and 8.9 mW at 150 °C, both above 4.3 mW.
     - Sourcing per code (2026-12-06): ERA-6AEB5362V, LCSC not checked (LCSC search blocks automated lookup), DigiKey 12,230;
       ERA-6AEB1022V, LCSC C4131009 with 0 in stock, DigiKey not confirmed. Both go through PCBWay sourcing (footprint doc §9).
     - **First proposal (the record of what the owner was asked; the next five bullets describe it): R16 = 49.9 kΩ,
       R17 = 10.2 kΩ, ROHM ESR10EZPD4992 / ESR10EZPD1022.**
     - Ratings: ±0.5 %, ±100 ppm/°C, −55…+155 °C (ESR10 datasheet p. 1, Table 1). ROHM's product page lists ESR10EZPD as
       "Recommended" and AEC-Q200.
     - **Nominal trip: 0.99 V × 60.1 / 10.2 = 5.83 V**, near the middle of the 5.5–6.21 V window. A 6.0 V nominal does not
       fit the worst case.
     - Worst case [analysis]: V(OVPR) 0.97–1.01 V and V(OVPF) 0.90–0.94 V; I(OVP) ±100 nA (p. 6); tolerance + TCR applied to
       the two resistors in opposite directions.

       | | 25 °C | −40 °C | 125 °C |
       |---|---|---|---|
       | Trip (rising) | 5.663–6.006 V | 5.603–6.071 V | 5.570–6.107 V |
       | Re-enable (falling) | 5.254–5.590 V | 5.198–5.651 V | 5.168–5.684 V |

     - Margins: 70 mV above 5.5 V (hot end), 140 mV below the 6.21 V cold TVS minimum, about 390 mV below §5.4's 6.5 V.
       ROHM guarantees resistance change after life tests only within 1–2 % (§6.5–6.9, p. 4). An added 1 % drift in opposite
       directions gives 5.479–6.210 V hot and 5.511–6.173 V cold. Only the 5.5 V side is breached, by about 21 mV at 125 °C;
       about 38 mV remains below 6.211 V at −40 °C [analysis].
     - Divider current at 5 V: 83 µA. The OVP pin sees 3.05 V at 18 V; its absolute maximum is 20 V (p. 5).
     - **Re-enable lockout [closed by the owner's option 2, 2026-12-06; still a bench item].** After a trip the switch closes
       again only when IN falls below the re-enable threshold. With the decided ERA divider that threshold is at least 5.591 V,
       above 5.5 V, so the band is closed (measure 3). With the first ESR10 divider it could be as low as 5.168 V. The rest of
       this bullet is the record of why the owner was asked.
       - A source sitting between the re-enable floor and 5.5 V can stay locked out until the cable is unplugged. Type-C vSafe5V
         reaches 5.5 V. Legacy USB 2.0 ports may also reach it: the USB-IF "USB 2.0 VBUS Max Limit" ECN raised the high-power and
         low-power port VBUS maximum from 5.25 V to 5.50 V (ECN change (c), Table 7-1, p. 4; dated 2014-08-11; file
         `USB 2.0 ECN VBUS Max Limit.pdf` in usb.org's USB 2.0 specification package `usb_20_20250603.zip`).
       - The first trip is likely, not rare. Hot-plug ringing on C39 peaks at about 6.3–7.9 V from a 5.0 V source in the series-RLC
         estimate of the C39 bullet below, and at about 7.0–8.7 V from a 5.5 V source, against a 5.570–6.107 V trip with the first
         divider (6.026–6.360 V with the decided one, still below most peaks; C50, measure 2, removes the trigger) [analysis].
       - The roughly 7 % hysteresis cannot fit between 5.5 V and SM6T6V8AY's 6.21 V, so with that D2 no divider ratio removes the
         band. Three measures narrow the band or remove the trigger. The owner took all three: measure 3's option 2 with the ERA
         divider of measure 1, and C50 of measure 2 [user, 2026-12-06]:
         1. **Thin-film divider: decided [user, 2026-12-06, D8 (a)], with an owner exception for a further resistor series.** The
            table compares the two series at the first values, 49.9 k / 10.2 k, as the owner saw them; the decided values are in
            the OVP divider bullet above [analysis, same method as the table above]:

            | | ESR10 EZPD (first pick) | ERA-6AEB (the decided series) |
            |---|---|---|
            | Trip, −40…+125 °C | 5.570–6.107 V | 5.677–5.991 V |
            | Re-enable, worst case | 5.168 V | 5.267 V |
            | Margin above 5.5 V | 70 mV | 177 mV |
            | Margin below the 6.211 V cold TVS minimum | 140 mV | 229 mV |
            | With an added 1 % resistor drift | trip minimum 5.479 V, which breaches 5.5 V; re-enable floor 5.083 V | trip minimum 5.584 V (84 mV margin); 129 mV below 6.211 V; re-enable floor 5.181 V |
            | LCSC | not checked (search blocks automated lookup; no C-code known), 2026-12-06 | both listed (C491148, C4131009), 0 in stock on 2026-12-06 |

            - With ERA, sources up to the base-spec 5.25 V cannot lock out. Sources at 5.27–5.5 V still can.
            - ROHM guarantees the ESR10 life-test resistance change only within 1–2 % (above), so the drift row is a real case for
              ESR10. The 3-page Panasonic sheet held here gives no life-test figure, so the 1 % drift for ERA is an assumption, not a
              datasheet value.
            - Cost: a second resistor series against the passives one-series rule. That is an owner exception of the same kind as
              the GCJ capacitor exception. **Granted [user, 2026-12-06]:** the BOM carries ERA-6AEB for R16 and R17 (passives doc §5,
              footprint doc §9).
         2. **OVP-pin filter capacitor: C50 = 2.2 nF, TDK CGA3E2NP01H222J080AA, fitted [Final review fix, 2026-12-06]; approved
            [user, 2026-12-06] as a non-LCSC exception** (it was a bench option with an unfitted position and no BOM row). A
            capacitor from OVP to GND forms a low-pass filter with the divider's Thevenin resistance, 53.6 kΩ ∥ 10.2 kΩ = 8.57 kΩ
            with the decided divider (8.47 kΩ with the first). 1 / 2.2 / 4.7 nF give τ = 8.6 / 18.9 / 40.3 µs.
            - Simulated hot-plug of a 5.25 V and a 5.5 V source, the lockout case [analysis; series RLC, R 0.2–0.3 Ω, L 1–2 µH,
              source impedance ignored; `mcu-calculations/ovp_hot_plug_filter_simulation.py`, sections 1–2]:
              - **1 nF did not suffice for the first divider.** With the decided 8.57 kΩ the filtered peak reaches 5.68 V (5.25 V
                source) and 5.95 V (5.5 V source) with a 10 µF C39, and 5.51 V and 5.77 V with the 6.8 µF C39. Those were above the
                first divider's 5.570 V (ESR10) or 5.677 V (ERA) trip minimum; they are 78 mV or more below the decided 6.026 V.
                C50 stays 2.2 nF as approved, which removes the overshoot entirely.
              - **2.2 nF or more removes the overshoot** in every corner: the filtered voltage does not rise above the source
                voltage. What is left is the static margin of a 5.5 V source to the trip minimum: 526 mV with the decided divider
                (70 mV with the first ESR10 divider and 177 mV with its ERA variant).
            - **Value [analysis]:** 2.2 nF is the smallest standard value the simulation supports. At its tolerance minimum, 2.09 nF
              (C0G moves only 0 ± 30 ppm/°C, so about 2.08 nF at 150 °C), the worst filtered overshoot over every corner (source
              5.0 / 5.25 / 5.5 V; C39 5.73, 6.74, 8.36 or 9.90 µF effective; R 0.2 / 0.3 Ω; L 1 / 2 µH) is 0.00 mV. With the
              decided divider (8.57 kΩ) 1.8 nF gives 2.3 mV and 1.5 nF gives 47 mV (script section 3; 2.8 mV and 54 mV with the
              first divider's 8.47 kΩ).
            - **Part:** 2.2 nF ±5 %, C0G/NP0, 50 V, 0603, the TDK CGA NP0 series already on the BOM for C32–C36 (TDK catalog
              `TDK-CGA-high-temperature-catalog_20190401.pdf` [to-do 2, 2026-12-11: the catalog's own file. Until then the
              citation named its copy `CGA3E2NP01H222J080AA.pdf`], pdf p. 12, 50 V column; NP0 −55…+150 °C and AEC-Q200,
              pdf p. 3). It meets R12
              (≥ 150 °C) and R10 (a class I dielectric has no DC-bias loss). The pin sees at most 2.88 V (18 V in), against 50 V.
            - **Sourcing:** no LCSC listing found (web search, 2026-12-06; LCSC search is blocked from this machine). DigiKey:
              32,570 in stock, Active, on 2026-12-06. ~~No per-part PDF: TDK refuses automated requests, so the BOM row points at the
              committed TDK catalog like the other TDK rows.~~ Since 2026-12-11 the BOM row's file is TDK's per-part sheet
              [to-do 2]. It states "2.2nF ±5%", "50VDC", "NP0(0±30ppm/°C)", "-55 to 150°C" and AEC-Q200 "YES"
              (`CGA3E2NP01H222J080AA.pdf`, p. 1).
            - A real over-voltage still trips. A 12 V source plugged in live (a step from 0 V, nominal trip) trips about 6 / 14 /
              29 µs later than without the filter (1 / 2.2 / 4.7 nF) with the decided divider: τ × ln(12 / (12 − 6.19)) [analysis].
              With the first divider (5.83 V, 8.47 kΩ) it was 6 / 12 / 26 µs. During that time D2 and the fast-trip comparator (3.5 A, switch off within 1 µs, p. 21) protect OUT
              [analysis].
            - The bench hot-plug test below (also footprint doc §9, mandatory bench tests) confirms the value or tunes it.
         3. **Coupled owner decision: the lockout band, the OUT-side TVS (D2) and the divider series (D8) [Final review fix,
            2026-12-06; numbers from `mcu-calculations/ovp_divider_window.py`]. Decided [user, 2026-12-06]: option 2 with
            ERA-6AEB (D8 (a)): D2 SM6T7V5AY, R16 ERA-6AEB5362V 53.6 kΩ, R17 ERA-6AEB1022V 10.2 kΩ, C50 fitted.** Trip
            6.026–6.360 V, re-enable floor 5.591 V: the band is closed. The §5.4 hand-off becomes ≥ 6.5 V DC (it holds, by 140 mV),
            ≥ 8.36 V (D2's maximum breakdown at 125 °C) and ≥ 12.0 V transient. The analysis follows as the record. Closing the band means a re-enable floor
            of at least 5.5 V at every corner. That needs a higher trip, and the trip ceiling is D2's minimum breakdown at
            −40 °C. So D2, the lockout and D8 are one decision. The table has a column for each divider series, so it reads the
            same whichever way D8 goes.
            - **Ceilings for a closed band** [analysis, continuous ratio]: about 6.25 V (−40 °C) and 6.26 V (125 °C) with ERA;
              6.47 V and 6.50 V with ESR10; 6.69 V and 6.73 V with ESR10 plus a 1 % drift. Every one is above SM6T6V8AY's 6.211 V,
              so option 2 changes D2.
            - **D2, decided [user, 2026-12-06]: ST SM6T7V5AY**, the next row of the same DS6905 Table 2 (p. 3). The PDF LCSC serves for it is
              byte-identical to the committed `SM6T6V8CAY_C1854502.pdf` (DS6905 Rev 10), and its row is the same in Rev 11
              (`SM6T7V5AY_C1975643.pdf`, a copy of the same family sheet [user, 2026-12-06]). VRM 6.40 V; VBR 7.13 / 7.50 / 7.88 V at 10 mA; VCL 11.3 V at
              53 A (10/1000 µs) and 15.2 V at 266 A (8/20 µs); αT 6.1 × 10⁻⁴/°C. AEC-Q101, unidirectional, SMB like D2.
              - Minimum breakdown at −40 °C: 7.13 V × (1 − 6.1 × 10⁻⁴ × 65) = **6.847 V** (6.782 V at −55 °C).
              - At 125 °C: maximum breakdown **8.36 V** and clamp **12.0 V at 53 A** (16.1 V at 266 A), against 7.55 V and 11.1 V
                for SM6T6V8AY.
              - LCSC **C1975643, 25 in stock**, $1.92 at 1; DigiKey 1,185 in stock (both 2026-12-06).

            **Option 1** keeps D2 and the divider ratio. **Option 2** changes D2 to SM6T7V5AY and re-picks R16 (R17 stays 10.2 kΩ, so
            the Thevenin resistance at the OVP pin stays within 2 %) for the lowest trip whose re-enable floor is ≥ 5.5 V.

            | | Option 1, ESR10 EZPD | Option 1, ERA-6AEB | Option 2, ESR10 EZPD | **Option 2, ERA-6AEB (decided)** |
            |---|---|---|---|---|
            | Parts | D2 SM6T6V8AY; R16 / R17 49.9 k / 10.2 k (ESR10EZPD4992 / 1022, the first BOM) | D2 SM6T6V8AY; 49.9 k / 10.2 k (ERA-6AEB4992V / 1022V) | D2 SM6T7V5AY; **R16 54.9 k** (ESR10EZPD5492) / R17 10.2 k | D2 SM6T7V5AY; **R16 53.6 k** (ERA-6AEB5362V) / R17 10.2 k (ERA-6AEB1022V), on the BOM |
            | C50 2.2 nF | fitted | fitted | fitted (keeps hot-plug trips away) | fitted (keeps hot-plug trips away) |
            | Trip, −40…+125 °C | 5.570–6.107 V | 5.677–5.991 V | 6.031–6.617 V | 6.026–6.360 V |
            | Re-enable floor | 5.168 V: **band open** (5.168–5.5 V) | 5.267 V: **band open** (5.267–5.5 V) | 5.596 V: **closed** | 5.591 V: **closed** |
            | Margin below D2's −40 °C minimum breakdown | 140 mV (6.211 V) | 229 mV | 269 mV (6.847 V) | 497 mV |
            | Trip maximum against D2's stand-off | 307 mV above 5.80 V | 191 mV above 5.80 V | 217 mV above 6.40 V | **40 mV below** 6.40 V |
            | §5.4 DC hand-off (≥ 6.5 V) | holds, 393 mV | holds, 509 mV | **must rise to ≥ 6.62 V** | holds, 140 mV |
            | §5.4 transient hand-off (≥ 11.1 V before the decision) | 11.1 V | 11.1 V | **12.0 V** | **12.0 V** |
            | With an added 1 % resistor drift | trip minimum 5.479 V (breaches 5.5 V); floor 5.083 V | trip minimum 5.584 V; floor 5.181 V | trip 5.931–6.731 V; floor 5.502 V (closed); 157 mV below 6.847 V; hand-off ≥ 6.73 V | trip 5.926–6.468 V; floor 5.498 V (2 mV short); 389 mV below 6.847 V; 68 mV above 6.40 V; hand-off holds, 32 mV |
            | New stock exposure | none (but ESR10EZPD4992 / 1022 are not kept in stock at DigiKey, 9 weeks) | ERA codes: LCSC 0; DigiKey 55,689 (4992V); 1022V not confirmed at DigiKey | SM6T7V5AY (LCSC 25); ESR10EZPD5492 not kept in stock at DigiKey (9 weeks), LCSC not checked (search blocks automated lookup), 2026-12-06 | SM6T7V5AY (LCSC C1975643, 25); ERA-6AEB5362V LCSC not checked, DigiKey 12,230; ERA-6AEB1022V LCSC C4131009, 0, not confirmed at DigiKey (all 2026-12-06) |

            - **Downstream consequence of option 2** [analysis; applied in Task 7c to §5.4 and the power-path doc]: the ORed node's parts are rated far above 8.36 V DC and 12.0 V:
              TPS62903-Q1 VIN 18 V operating and 19.5 V absolute, DMN3404LQ-7 30 V, LM74700-Q1 60 V (power-path §3.5); the
              1 µF parts C46–C48 are 16 V and C38 is 25 V. So option 2 changes the §5.4 figures and the matching power-path lines
              (7.55 V and 11.1 V become 8.36 V and 12.0 V; with ESR10 the DC figure becomes 6.62–6.73 V), but no part.
            - **The ERA drift row is an assumption:** the Panasonic sheet held here gives no life-test figure (above).
            - **Recommendation (taken by the owner, 2026-12-06):** fit C50 in every case, and **choose option 2 whichever way D8 goes.** With either divider series,
              option 2 against option 1 closes the band, has more margin below D2's cold minimum breakdown (269 / 497 mV against
              140 / 229 mV) and runs the trip maximum closer to or below D2's stand-off (217 mV above / 40 mV below, against 307 /
              191 mV above). With ESR10 and a 1 % drift, option 1's trip minimum (5.479 V) also falls below 5.5 V; option 2's does not.
              - **With ERA (the better variant):** option 2 also keeps the 6.5 V DC hand-off. Cost: one more ERA code.
              - **With ESR10:** the §5.4 DC hand-off figure rises to 6.62 V (6.73 V with drift). Every ORed-node part is rated far
                above it (next bullet but one), so this changes a number, not a part. The R16 code is no worse to source than today's
                ESR10EZPD4992.
              - **The common cost is SM6T7V5AY's thin LCSC stock (25; DigiKey 1,185).** Option 1 is the fallback if the owner does not
                want to depend on it: C50 removes the hot-plug trigger, so the band that stays open needs a real over-voltage first.
              [Final review fix, 2026-12-06]
            - **The BOM carries the decision [Task 7c, 2026-12-06]:** D2 SM6T7V5AY, R16 ERA-6AEB5362V, R17 ERA-6AEB1022V and C50.
              The ESR10 variant of option 2 (R16 ESR10EZPD5492, DC hand-off 6.62–6.73 V) is not taken, so its figures need no
              recheck.
       - Bench test: hot-plug a 5.25 V source and a 5.5 V source through a 1–2 m cable, and watch OUT and FLT. After a forced
         OVP trip, check that the switch re-enables at each source voltage. Repeat with C50 removed, to see the margin it buys.
     - **Divider series, decided [user, 2026-12-06, D8 (a)]: Panasonic ERA-6AEB** (thin film, ±0.1 %, ±25 ppm/°C), an owner
       exception to the one-series resistor rule (passives doc §5). The codes first compared were ERA-6AEB4992V +
       ERA-6AEB1022V; the BOM carries ERA-6AEB5362V + ERA-6AEB1022V.
       - Datasheet: `ERA-6AEB5362V.pdf` and `ERA-6AEB1022V_C4131009.pdf` (copies of the Panasonic ERA series sheet, as LCSC serves it for C491148). AEC-Q200
         qualified and category temperature −55…+155 °C (p. 1); ERA6AEB ±0.1 %, ±25 ppm/°C, 47 Ω–1 MΩ (p. 2).
       - Trip and re-enable: see the table in measure 1.
       - Sourcing: the 49.9 kΩ is LCSC C491148 and the 10.2 kΩ is LCSC C4131009, both 0 in stock on 2026-12-06. The ESR10 EZPD
         codes are not checked at LCSC (search blocks automated lookup; no C-code known), 2026-12-06. DigiKey [Final review fix,
         2026-12-06]: ERA-6AEB4992V 55,689 in stock (55-week factory lead); ERA-6AEB1022V not confirmed (the product page
         fetched showed a different part). The decided 53.6 kΩ, ERA-6AEB5362V: LCSC not checked (LCSC search blocks automated
         lookup), DigiKey 12,230 (2026-12-06).
   - **ILIM: R18 = 42.2 kΩ, Vishay CRCW080542K2FKEA (±1 %, ±100 ppm/K) [user, 2026-12-06, resistors (a)].** LCSC not checked
     (LCSC search blocks automated lookup); DigiKey 9,749 (2026-12-06). The first pick, ROHM ESR10EZPF4222 (also ±1 % and
     ±100 ppm/°C, so every figure below holds), is LCSC C2107614 with 0 in stock on 2026-12-06 (corrected in fix round 1;
     Task 7a-2 had recorded no LCSC listing).
     - The datasheet tabulates this value: I(LIM) 1.92 / 2.08 / 2.25 A and IOS 1.91 / 2.07 / 2.24 A (p. 7). Eq. 4 (p. 20) gives
       89 / 42.2 = 2.11 A.
     - With ±1 % and ±100 ppm/°C on the resistor: 1.88–2.29 A [analysis].
     - The 1.88 A minimum clears the 0.97 A VBUS budget (power-path §2.3) plus about 23 mA of inrush. The next tabulated value,
       88.7 kΩ (0.90–1.07 A), would cut into that budget.
     - This is fault protection, not a 500/900 mA USB limit. **Decided [user condition, 2026-12-06]: no USB current limit;
       fault protection at 1.88–2.29 A** (power-path §6 item 5).
     - Fast trip: 1.5 × I(LIM) + 0.375 A ≈ 3.5 A (p. 21).
     - The TPS25940AQRVCTQ1 is the auto-retry version: it retries 128 ms after TJ falls below T(TSD) − 12 °C (p. 1, p. 3, p. 21).
     - Fallbacks: the first pick ESR10EZPF4222, or ESR10EZPD4222 (±0.5 %, LCSC not checked).
     - Sourcing [Final review fix, 2026-12-06]: ESR10EZPF4222 is "not normally stocked" at DigiKey as well (8-week lead). That is
       why the owner took the Vishay CRCW0805 e3 code above (footprint doc §9, sourcing).
     - **USB current limit at 0.9 A? [analysis, Final review fix, 2026-12-06; `mcu-calculations/usb_current_limit_check.py`].**
       The owner's answer to the review question (2026-12-06): "The module limiting USB current to 900 mA would be a good bonus,
       but I wouldn't call it a requirement."
       - **Limit side.** I(LIM) = 89 / R(ILIM), R in kΩ (Eq. 4, p. 20); R(ILIM) 16.9–150 kΩ recommended (p. 5). Table 7.5 (p. 7,
         −40…+125 °C) gives 0.90 / 0.99 / 1.07 A at 88.7 kΩ and 0.53–0.63 A at 150 kΩ, a row marked "Only for
         TPS25940-Q1/TPS25940L-Q1". **Correction [Task 7c, 2026-12-06]:** the orderable TPS25940AQRVCTQ1 is that TPS25940-Q1
         variant (device comparison table, p. 3: auto-retry, 0.5 A minimum current limit; marking 2594AQ, orderable addendum
         p. 43), so the 150 kΩ row does apply; this bullet first said it did not. These docs keep the name TPS25940A-Q1 for the
         orderable code. The scaling below lands on that row (88.7 / 150 × 0.90–1.07 A = 0.53–0.63 A), and its spread,
         0.63 / 0.53 = 1.19, equals the 88.7 kΩ row's, so the result is unchanged. Scaling the 88.7 kΩ row by 88.7 / R and adding the resistor's ±2 %
         (1 % + 100 ppm/°C × 100 K, the basis of the 1.88–2.29 A above), the smallest E96 value whose maximum is ≤ 0.9 A is
         **110 kΩ: 0.711–0.880 A** (Eq. 4 gives 0.809 A). That holds for the CRCW0805 e3 on the BOM and for ESR10 EZPF (both 1 %).
         ±0.5 % gives 0.715–0.876 A. ERA (±0.1 %, ±25 ppm/°C) allows 107 kΩ: 0.743–0.890 A. Between the 88.7 kΩ and 150 kΩ rows
         this interpolates TI's table [analysis].
       - **Load side.** VBUS draw = 3.3 V × I(OUT) / 93 % / 4.4 V, the power-path doc's basis (§2.3). The 3V3 output cases of
         circuit-blocks §5 all include the 500 mA hole (D1) and the MCU's worst case: 0.621 A at Ta 125 °C with the thermal policy
         obeyed (0.77 A out), 0.702 A for the hot firmware fault (0.87 A), 0.710 A at 25 °C full speed (0.88 A) and **0.742 A at
         the module peak** (0.92 A out: VOS0 at Tj 105 °C). At the top of the 3.22–3.42 V set-point window (power-path §3.2) with
         4.3 V at the regulator (4.4 V at the connector less the switch and ORing drops) they are 0.659 / 0.744 / 0.753 / 0.787 A.
       - **Start-up.** A limit this low does not stretch start-up by itself. The dVdT inrush is 23 mA worst into about 13 µF (dVdT
         bullet below) and ends before the regulator ramps. The regulator's soft start (≥ 24.6 ms, power-path §3.2) charges the
         3V3 net with 11 mA, or 74 mA with 470 µF added at the hole: 9 / 60 mA at VBUS. TI: with load present during start-up
         "the current never exceeds the overcurrent limit set by R(ILIM)" (p. 20). What stalls start-up is a steady load above
         the limit's minimum: the switch holds I(LIM), OUT sags, the buck draws more current, and the ORed node falls to the
         regulator's EN stop point (3.28–3.52 V). The module then cycles through restarts.
       - **Result: the two conditions do not both hold.** The 110 kΩ minimum (0.711 A) is **31 mA below** the 0.742 A module peak
         draw, and 76 mA below it on the wider basis. No 1 % value (ESR10 or CRCW) fits: the window 0.9 A / 0.742 A is 1.213 wide,
         and the limit's own spread is 1.237 with a 1 % resistor. A 0.1 % ERA part (spread 1.197) fits only on paper: 107 kΩ
         leaves 2 mA on the nominal basis and is 43 mA short on the wider one, and it adds a third resistor code to the
         one-series exception. The limit does hold for the hot
         cases: 90 mA of margin at the 125 °C policy point, 10 mA at the hot firmware fault. At the module peak a 110 kΩ limit
         carries a 3V3 hole of about 460 mA (410 mA on the wider basis), not the decided 500 mA.
       - **Decided [user condition, 2026-12-06]: no USB current limit; fault protection at 1.88–2.29 A; R18 stays 42.2 kΩ.** The
         owner's condition (take a 0.9 A limit only if one resistor caps it and still carries the module) does not hold, as above.
         The alternative that was weighed, a 110 kΩ limit (0.711–0.880 A) with the 3V3-hole budget under USB power cut to about 400 mA, gives up part
         of a decided budget (D1) for a bonus. ESR10EZPF1103 (110 kΩ) is "not normally stocked" at DigiKey (8 weeks, 2026-12-06);
         LCSC not checked.
       - **Optional low-current mode: the USB_LOW_CURRENT_MODE hole [user, 2026-12-06, item 9; figures: analysis].** DEVSLP (pin 1)
         is broken out to L inner 28 with the 10 kΩ pull-down R19 on the module (Pins bullet below). Driving it high puts the
         switch in DevSleep: the current limit becomes I(DEVSLP(LIM)) 0.55 / 0.67 / 0.80 A (p. 7) whatever R18 is, and the
         reverse-current comparator and the current monitor (IMON) are disabled; the other protections stay active (§9.4.1,
         p. 23). The LM74700-Q1 after the switch still blocks back-feed, so losing the reverse comparator costs nothing here.
         - **Caveat: brown-out.** At the 0.55 A minimum the 3V3 output can carry about 0.55 × 0.93 × 4.4 / 3.3 = 0.68 A. Less
           the MCU's 0.42 A peak, about 260 mA remain for the 3V3 hole (about 220 mA at 3.42 V out and 4.3 V in), half the
           decided 500 mA (D1). A heavier load makes the switch hold its limit, OUT sags and the module cycles through restarts
           (Start-up, above). TI: the user must keep the load below the DevSleep limit and leave DevSleep before the load rises
           (p. 23).
         - It recovers on its own: a reset releases the MCU pin, R19 pulls DEVSLP low, and normal mode (1.88–2.29 A) returns.
           An open hole is normal mode.
   - **dVdT: C49 = 10 nF, Murata GCJ188R91H103KA01D, approved [user, 2026-12-06, short list]** [fix round 1; replaces GCM188R91H103KA37D so that no third class II
     series is needed]. It is the same GCJ series as the 100 nF parts.
     - Ratings: X8R, 50 V, ±10 %, −55…+150 °C; "Soft Termination Chip Multilayer Ceramic Capacitors for Automotive", tested to
       AEC-Q200 (`GCJ188R91H103KA01D_C7197744.pdf`, Murata reference sheet GCJ188R91H103KA01-02B, p. 1–2).
     - LCSC C7197744, **only 10 in stock on 2026-12-06**, $0.084 at 5. One per board.
     - The value, tolerance and dielectric code are the same as the GCM part's, so the timing figures below are unchanged.
     - Ramp: tdVdT = 8.3 × 10⁴ × V(IN) × C(dVdT) (Eq. 2, p. 20). That gives **4.15 ms** typical at 5 V and 3.05–5.64 ms worst case
       [analysis: I(dVdT) 0.85–1.15 µA and gain 11.65–12.05 (p. 6–7), plus ±10 % and the X8R temperature span].
     - Turn-on delay: 1.6 ms typical (100 µs + 150 µs per nF, p. 8).
     - Inrush into the about 13 µF behind the switch: 16 mA typical, 23 mA worst. That 13 µF is the U4 ANODE 1 µF, two
       CATHODE 1 µF parts and the regulator's 10 µF.
     - 10 nF is well under the 470 nF maximum (p. 5).
     - **Why not the BOM's 100 nF:** it gives a 41.5 ms ramp and a 15.1 ms turn-on delay. That pushes USB plug-in to 3.3 V out
       to about 115 ms worst case. USB 2.0 allows at most 100 ms from VBUS reaching 4.01 V to the device signalling attach
       (TSIGATT: §7.1.7.3, p. 150; Table 7-14, p. 188, in `usb_20.pdf` of the same usb.org package).
     - Fallbacks: TDK CGA3E2X8R1H103K080AA, 10 nF X8R 50 V (TDK catalog p. 14; LCSC C5573469, 0 in stock on 2026-12-06), then
       the former pick GCM188R91H103KA37D (LCSC C710687, 10,510 in stock), which would add a third class II series.
   - **IN capacitor at the connector: C39 = 6.8 µF, TDK CGA6M1X8R1E685K200AC, approved [user, 2026-12-06, D9 (a)]** [Task 7a-2 fix
     round 1; Task 7a-2 had 10 µF].
     - 6.8 µF ±10 %, 25 V, X8R, 1210 (TDK catalog p. 15), the same TDK CGA series as the regulator input capacitor C38, with the
       same 1210 land pattern. LCSC C3837954, 0 in stock on 2026-12-06, $0.41 at 1. The 10 µF part (C3845949) also shows 0.
     - **Why not 10 µF: the USB limit.** USB 2.0 §7.2.4.1 (p. 177): "The maximum load (CRPB) that can be placed at the downstream
       end of a cable is 10 µF in parallel with 44 Ω." The Device Capacitance ECN (Table 7-7 entry) sets CRPB at 1.0–10.0 µF
       "across the whole VBUS voltage range (0 - 5.25V)". Both files are in usb.org's `usb_20_20250603.zip`.
       - At +10 % and the peak of its TDK bias curve (×1.013 at 2 V), the 10 µF part reaches **11.1 µF**, above the limit.
       - The 6.8 µF part reaches **7.6 µF** (×1.013 at 2 V), inside it.
     - **Effective at 125 °C (R10): 5.73 µF at 5 V, 4.24 µF at 18 V**, against a floor of 5.44 µF (80 % of nominal) [TDK served
       curves for this part: bias factor 0.9915 at 5 V and 0.735 at 18 V; 125 °C ratio 0.9435 from the 12.5 V temperature
       curve]. On the same conservative basis the 10 µF part gives 8.36 µF; Task 7a-2 had given 9.0 µF from the 0 V curve.
     - Item 3's ESD charge-sharing estimate becomes 1.2 µC / 5.73 µF ≈ 0.21 V (0.28 V at 18 V), against 0.14 V with 10 µF.
     - The 25 V rating covers the 18 V ceiling. It only just covers the roughly 24 V ringing that item 3 names.
     - **TI's advice in full** (SLVSDJ0E):
       - §10.2.2.7, p. 31: "Where acceptable, a value in the range of 0.001 μF to 0.1 μF is recommended for C(IN)."
       - §11, p. 38: "If the input supply is located more than a few inches from the device an input ceramic bypass capacitor
         higher than 0.1 μF is recommended." A USB source is a cable length away, so this is the case that applies here.
       - §11.1, p. 38, for hot-plug transients: "A low value ceramic capacitor (C(IN) = 0.001 µF to 0.1 µF) to absorb the energy
         and dampen the transients", sized with Eq. 37: V(SPIKE) = V(IN) + I(LOAD) × √(L(IN) / C(IN)).
       - §12.1, p. 40: "a 0.1-uF or greater ceramic decoupling capacitor is recommended between IN terminal and GND."
     - **Eq. 37 favours a large capacitor** [analysis; `mcu-calculations/ovp_hot_plug_filter_simulation.py` section 4; L(IN) 1–2 µH of cable assumed; I(LOAD) = fast-trip maximum,
       1.5 × 2.29 + 0.375 ≈ 3.8 A]:

       | C(IN) | Turn-off spike, 1 µH | 2 µH |
       |---|---|---|
       | 0.1 µF | 17.0 V | 22.0 V (above the 20 V absolute maximum) |
       | 1 µF | 8.8 V | 10.4 V |
       | 6.8 µF part (5.73 µF) | 6.6 V | 7.3 V |
       | 10 µF part (8.36 µF) | 6.3 V | 6.9 V |

     - **Hot-plug ringing.** Task 7a-2 said a large low-ESR ceramic "rings higher"; that was wrong. A series-RLC step from a live
       5.0 V source [analysis; R 0.2–0.3 Ω, L 1–2 µH, source impedance ignored; `mcu-calculations/ovp_hot_plug_filter_simulation.py`
       section 4] gives:
       - 0.1 µF: damping ratio 0.02–0.05, peak 9.3–9.7 V;
       - 6.8 µF part (5.73–6.74 µF): 6.3–7.9 V;
       - 10 µF part (8.36–9.90 µF): 5.9–7.6 V.

       A larger capacitor is damped better. The cost of 6.8 µF is about 0.3–0.4 V more ringing than 10 µF. Every modelled corner
       then passes the first divider's 6.107 V trip maximum (at 5.73 µF the unfiltered peaks, 6.49–7.91 V, also pass the decided
       6.360 V; script section 1), so a first OVP trip on hot-plug becomes slightly more likely. The OVP-pin filter
       capacitor (C50, lockout measure 2 above) removes that trigger for either value.
     - **Owner decision [user, 2026-12-06, D9 (a)]: 6.8 µF.** It meets USB at tolerance and R10. 10 µF rings 0.3–0.4 V less and lifts 0.07 V less under ESD, but
       can reach 11.1 µF. Both parts are 1210, so the choice does not change the layout. The bench hot-plug test measures the real
       ringing.
     - Fallback: CGA6P1X8R1E106K250AC 10 µF, the C38 part (over the USB limit at tolerance, as above).
   - **Pins [Task 7c: four pins broken out to module holes, user, 2026-12-06, item 9; which signal sits on which hole is a Task 7c
     placement choice, analysis; footprint doc §8].**
     - EN/UVLO is tied to IN. No UVLO is wanted, and the pin must not float (§9.3.1, p. 19). EN/UVLO is rated 20 V like IN (p. 5).
       It stays on the module: it sits at VBUS level, which would damage an MCU pin.
     - **DEVSLP (pin 1) → USB_LOW_CURRENT_MODE, L inner 28**, with a 10 kΩ pull-down R19 to GND (ESR10EZPF1002, the R4/R5 code), so
       an open hole is normal mode (TI allows GND, Table 6-1, p. 4). Check [analysis]: I(DEVSLP) ≤ 1.25 µA into the pin (p. 6)
       lifts it by ≤ 12.5 mV, far below V(DEVSLPF) 0.8 V minimum. A push-pull 3.3 V output clears V(DEVSLPR) 2.0 V maximum and
       sources about 0.34 mA into R19. An MCU pull-up alone (30–50 kΩ, DS13311 Table 55, p. 160) gives at most 3.42 × 10 / 40 =
       0.86 V, below the 1.6 V rising minimum, so the reader must drive the pin push-pull. R19 dissipates ≤ 1.2 mW.
     - **PGTH goes to OUT** (TI: "If unused connect to OUT or GND", Table 6-1, p. 4), so PGOOD reports the switch's own state:
       PGOOD goes high when the FET is fully enhanced and PGTH is above 0.99 V (§9.3.7, p. 22). Deglitch:
       max(3.5 × 10⁶ × C(dVdT), tPGOODR) = 35 ms with the 10 nF C49 (Eq. 7, p. 22).
     - **PGOOD (pin 2) → USB_POWER_GOOD, R inner 10; FLT (pin 20) → USB_FAULT, R inner 19.** Both are open drain with no pull-up
       on the module: the reader fits one (the MCU's internal pull-up works; an external pull-up to 3.3 V of at least 1 kΩ sinks at
       most 3.4 mA at the 3.42 V top of the rail window, well under the 10 mA absolute maximum, p. 5 [analysis]). On-resistance 10–30 Ω (FLT) and 10–35 Ω (PGOOD), leakage ±1 µA
       (p. 7). FLT goes low on under-voltage, over-voltage, reverse current and thermal shutdown (§9.3.5, p. 21).
     - **IMON (pin 19) → USB_CURRENT_MONITOR, R inner 28.** No resistor and no capacitor on the module ("This pin must not have a
       bypass capacitor", §9.3.6, p. 22). Gain 47.78 / 52.3 / 57.23 µA/A, specified from 1 A to 5 A (p. 7). The reader fits
       R(IMON) ≥ 1 kΩ to GND (p. 5). Example [analysis]: 15.8 kΩ. TI's Eq. 5, R(IMONmax) = min(VIN − 2.2, 6) / (1.6 × I(LIM) × GAIN),
       gives ≤ 15.9 kΩ at VIN 5 V with Eq. 4's 2.11 A. At the 2.29 A limit maximum, with maximum gain and the 0.8 µA typical offset
       (Eq. 6; no maximum given), 131.9 µA × 15.8 kΩ = 2.08 V: inside the linear range, which is min(VIN − 2.2, 6) = 2.2 V down to
       VIN 4.4 V, and under 3.3 V. Typical scale 0.826 V/A. The module's own draw (≤ 0.742 A) sits below the 1 A where the gain is
       specified, so readings there are indicative only. With no resistor fitted the pin's open-circuit voltage is unspecified:
       fit the resistor before the hole meets an MCU pin.
     - **Ratings:** PGOOD, FLT and DEVSLP are rated −0.3 to 20 V, IMON −0.3 to 7 V (p. 5; IMON recommended 0–6 V). None of the
       four holes has ESD protection on the module (footprint doc §8, decision 1).
     - **With no VBUS** [analysis; recommended bench check, proposed]: FLT is released and reads high through the reader's
       pull-up (FLT resets when IN falls below V(UVF) 2.1 V, §9.3.5, p. 21). PGOOD is not specified with the chip unpowered and
       probably reads high as well. So neither hole tells whether USB is plugged in. A bench check of PGOOD with VBUS absent is
       recommended **[proposed]**; it awaits the owner and is not mandatory (footprint doc §9).
     - OUT capacitance: the U4 ANODE capacitor, 1 µF (C46, 0.83 µF effective), meets the ≥ 0.1 µF minimum (p. 5).

### 5.4 Hand-off to Task 2 (power path) **[requirement, not a decision]**

| Ceiling chosen | VBUS node after the protection | The ORing element and regulator input must tolerate |
|---|---|---|
| 5.5 V only | TVS at the connector, no OVP | the TVS clamp: ≥ 7.55 V DC breakdown at 125 °C and ≥ 11.1 V at 57 A |
| ≤ 18 V (TPS25940xx-Q1) | held at or below the trip threshold, 6.026–6.360 V with the decided divider (§5.3 item 4), plus the D2 clamp during the trip delay | **≥ 6.5 V DC, ≥ 8.36 V (D2's maximum breakdown at 125 °C) and ≥ 12.0 V transient (D2's clamp at 53 A, 125 °C) [user, 2026-12-06, lockout option 2]**. Before that decision the figures were ≥ 7.55 V and ≥ 11.1 V, from SM6T6V8AY |
| above 18 V | no part proposed | to be set when a part is found |

- **Stack: connector VBUS → [SM6T22AY (D3) + 6.8 µF (C39) at the connector, owner decision B] → OVP (TPS25940A-Q1) →
  [SM6T7V5AY (D2) + 1 µF (C46) on OUT] → ideal diode (LM74700-Q1 + MOSFET, Task 2) → ORed node** [Final review fix, 2026-12-06:
  the connector-side parts added. D2 decided [user, 2026-12-06]: SM6T7V5AY, §5.3 item 4, "Coupled owner decision"]. The TPS25940xx-Q1 must **not** replace the ideal diode: its reverse-current comparator trips only at V(IN) − V(OUT) = −55…−77 mV (V(REVTH), p. 7), which lets about 0.9–3 A flow backwards first. Review Focus 2 (no back-feed into the host's USB port or the rail) is met by the ideal diode, not by the OVP switch.
- Trip tolerance: ±2 % reference plus the divider (§5.3 item 1).
- The 7.1–7.8 V figures given earlier applied to surge transients only; a 5 V source does not flow current through
  the TVS in normal operation.

## 6. CC resistors (requirements for the passives task; the part series is not chosen here)

Task 4 must take this section as an input (the plan does not list Task 3 as a Task 4 input; the controller should
add it).

- **Value:** 5.1 kΩ, one per CC pin (A5 and B5), each to the receptacle GND. Tolerance ±1 % is proposed (the Type-C
  tolerance is wider [general knowledge; confirm]).
- **What is on CC:** only Rd. There is no PD controller, so no ESD diode is needed on CC. A diode with a stand-off
  below the fault ceiling must **not** be added on CC: it sits in parallel with Rd (both go from CC to GND), so Rd
  limits no current and the diode would take the whole fault current. (This corrects the earlier wrong analysis.)
- **Placement:** directly at the receptacle CC pins, with nothing between the pin and the resistor. If a protection
  IC with CC switches (UCS4002 or similar) were ever used, Rd must still sit on the connector side, because such
  switches are open while their supply is below its under-voltage threshold (UCS4002 p. 10, p. 15), and a USB-C host
  that does not see Rd never applies VBUS to a USB-powered module.
- **Power at the fault ceiling:** V²/R = 5.5 V: 6 mW; 18 V: 64 mW; 20 V: 78 mW; 24 V: 113 mW. **The rated power after derating
  at 125 °C ambient must exceed that, with margin.** Typical thick-film derating is roughly 100 % at 70 °C falling to
  0 % at 155 °C, so about 35 % at 125 °C **[general knowledge; check the chosen series' curve]**. At 35 %, 113 mW
  (24 V) needs a rated power near 0.33 W before margin, so about 0.5 W; 64 mW (18 V) needs about 0.18 W, so about 0.25 W. Voltage rating must exceed 24 V. AEC-Q200.
- **Fault duration:** continuous, because the source stays on; use the continuous rating.

## 7. Owner items (status 2026-12-06)

Decided: items 1, 2 and 3 below (D4, D3, ESD array). Still the owner's to-do: item 4 (the Molex rating query). The text below is the
original list. Batch 2 [user, 2026-12-06] decided the rest of this doc's open points: the coupled lockout decision (option 2 with
ERA-6AEB and D2 SM6T7V5AY), C39 6.8 µF, SM6T22AY with its unclamped band, no USB current limit, the J1 edge position, the
committed Molex drawing, and the four TPS25940A-Q1 pin breakouts (§0, §5.3).

1. Receptacle: choose the best-available hot rating (§2.4), or send the JAE and Würth queries.
2. VBUS and CC fault ceiling: 5.5 V, up to 18 V, or higher with a part not yet found (§5.1).
3. Accept the discrete D+/D− array (§3.2), with the MCU-unpowered D± short risk (§3.2) and the mandatory bench ESD
   test (§4); or hold for Microchip's grade evidence on UCS4002.
4. Confirm that Molex PS-2012670005-000 (or a Molex statement) decides +85 versus +105 °C. **Owner to-do: ask Molex.**
5. Tasks 2 and 4 take §5.4 and §6 as inputs.
