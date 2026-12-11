# mcu-stm32h725: support passives, SMPS inductor, ferrite (2026-12-05)

Research record for plan Task 4, revised in fix rounds 1 and 2.

**Status (2026-12-06): the owner approved the picks and decided the open items.** Decided items are tagged **[user, 2026-12-06]**.
The research and alternatives stay as the record of why. Decisions:
- **The 150 °C parts approved:** the TDK capacitors, and the SMPS inductor, bead and resistors as picked (the owner's list names the TDK
  parts; the bead and resistors are covered by the same batch approval).
- **21 × 100 nF: Murata GCJ188R91H104KA01D chosen** (it was the stocked alternative; it replaces TDK CGA3E3X8R1H104K080AB, 0 LCSC stock).
  The owner accepts it as a second class II series. Its sheet is now committed (§9).
- **10 µF consolidation approved** (B1, B3, B10 bulk 4.7 µF to 10 µF).
- **HSE load capacitors: TDK CGA3E2NP01H080D080AA, 8 pF, 0603, NP0, ±0.5 pF.** B14's tolerance is relaxed from ±0.25 pF to ±0.5 pF.
  The TDK catalog (`TDK-CGA-high-temperature-catalog_20190401.pdf`, pdf p. 11) lists this code at 0.50 pF tolerance.
  TDK's sheet for the part (`CGA3E2NP01H080D080AA.pdf`, p. 1) states "8pF ±0.5pF" [to-do 2, 2026-12-11].
- **TI's X8L output capacitor accepted** (TDK CGA6P1X8L1C226M250AC, 22 µF), with a soak check: the board next to the regulator must stay
  ≤ 150 °C in the oven soak (§6).
- **Batch 2 [user, 2026-12-06]:** the GCJ grant widened from 21 to 28 positions (§6); the Task 7a-2 regulator and TPS25940A-Q1
  picks approved (§6); the resistors became three series by owner exception: ROHM ESR10 EZPF, Vishay CRCW0805 e3 for R9–R12 and
  R18, Panasonic ERA-6AEB for R16 and R17 (§5). Recorded in Task 7c.
- **Owner to-dos:** ~~TDK per-part PDFs,~~ ~~TDK inductor hot Isat,~~ Molex rating query (§8). The TDK per-part sheets are
  saved [to-do 2, 2026-12-11] (§8 item 1). The inductor's hot Isat passes on TDK's published curves
  [to-do 3, 2026-12-11] (§3, §8 item 5).
- **Values and requirements:** `2026-12-05-mcu-circuit-blocks.md` §4 (rows B1–B16).
- **Crystal load facts:** `2026-12-05-mcu-footprint-design.md` §5.
- **CC resistor requirement:** `2026-12-05-mcu-usb-c-parts.md` §3.2 and §6.
- **Board temperatures:** `2026-12-05-mcu-power-path-parts.md` (Task 2) §3.7.

**Controller rulings applied:**
- **R12:** a passive in a hot zone (MCU, SMPS, regulator) must be rated to at least 150 °C.
- **R13:** rule R10 counts the part's −10 % tolerance together with the typical temperature and DC-bias curves.

**Zone temperatures used [inferred]:** at Ta 125 °C, about **133–143 °C** in the MCU/SMPS zone.
- **How it is built:** the first review's estimate of ≈ 132 °C (MCU Tj − P × θJB at 0.33 W) plus Task 2's board rise.
- **Task 2's board rise:** +1.4…5.6 °C at the 0.77 A policy point, and +2.9…11.4 °C at the 1.2 A requirement
  (power-path doc §3.7 table).
- **Regulator zone:** no prediction is given here; see §6.

## Result in brief

1. **The sourcing regression is the biggest change:**
   - Every 150 °C capacitor picked here showed **0 stock at LCSC** on 2026-12-05, or no LCSC listing at all.
   - Of the parts changed in round 1, only the bead (3,755) and the 2.0 Ω damping resistor (9,650) are stocked at
     LCSC. The inductor and the 10 kΩ and 1 kΩ resistors, unchanged from round 1, were already stocked.
   - The module is assembled at PCBWay, so a non-LCSC part is allowed but flagged (global constraints).
   - Stock figures are labelled by source. "Not found" on a stock aggregator does not mean zero stock.
   - **A stocked alternative exists for the 21-off 100 nF:** Murata GCJ188R91H104KA01D (X8R, 150 °C, LCSC C437421,
     47,860). **Chosen [user, 2026-12-06]**: the owner granted the exception to "one series per class" (§2).
2. **One series per class, all rated −55…+150 °C or higher, with the exceptions the owner granted:**
   - **MLCC class II:** TDK **CGA high-temperature X8R**, and Murata **GCJ X8R** for the 21 × 100 nF [user, 2026-12-06]. Task 7a-2
     and its fix round use GCJ at 7 more positions (6 × 100 nF and the 10 nF dVdT capacitor, §6), 28 in all. **The owner widened
     the GCJ grant to all 28 [user, 2026-12-06, short list].**
   - **MLCC class I:** TDK **CGA high-temperature NP0** (0 ± 30 ppm/°C to 150 °C), all 0603.
   - **Resistors: three series, an owner exception to the one-series rule [user, 2026-12-06]:** ROHM **ESR10 EZPF** (−55…+155 °C)
     for most rows; Vishay **CRCW0805 e3** (…FKEA, −55…+155 °C) for R9–R12 and R18, whose ESR10 codes have no stocked source; and
     Panasonic **ERA-6AEB** thin film (±0.1 %, −55…+155 °C) for the OVP divider R16 and R17 (§5). The ±0.5 % ESR10 EZPD that
     Task 7a-2 first used for R16 and R17 is not on the BOM.
   - **SMPS inductor:** TDK **TFM252012ALMA2R2MTAA** (−55…+150 °C including self-heating).
   - **VDDA bead:** Murata **BLM18KN601EH1D** (−55…+175 °C), damped by a 2.0 Ω ESR10 resistor in series.
   - **TDK datasheets [to-do 2, 2026-12-11]:** each TDK capacitor on the BOM has TDK's own sheet for its exact code (§9).
     The sheet states the capacitance, the tolerance, the rated voltage, the temperature characteristic, AEC-Q200 "YES"
     and an operating range of "-55 to 150°C". ~~For all TDK capacitors it is TDK's CGA high-temperature catalog, as
     hosted by LCSC.~~ One copy of that catalog stays (`TDK-CGA-high-temperature-catalog_20190401.pdf`). It states
     AEC-Q200 and −55…+150 °C, and it lists every exact code.
   - **TDK per-part curves:** these are transcribed from TDK's web tool (Appendix A). TDK's CSV export of the same curves
     is in `mcu-passives-research/`, and the per-part sheets show the curves as pictures [to-do 2, 2026-12-11]. ~~TDK's own
     per-part PDFs must be downloaded by the owner, because product.tdk.com refuses automated requests (§8 item 1).~~
3. **Rule R10 (R13 reading) across the MCU zone (up to ≈ 143 °C): every row with a pick passes.**
   - **The tightest row is the TDK 100 nF:** 82.5 nF at 143 °C (3 % margin). It reaches the 80 nF floor at ≈ 147 °C
     (3.3 V) and ≈ 146.6 °C (1.4 V, VCAP).
   - The 2.2 µF, the 10 µF and the B8 window pass even at 150 °C.
   - **What is measured:** TDK's curve has points at 125 °C and 150 °C only. Values between them are a straight line
     **[inferred]**.
4. **R13 step-ups:**
   - B7, B9 and B10 move from 1 µF to **2.2 µF** (1206).
   - B8 (VREF+) stays at **1 µF**, with a 0.86–1.24 µF total inside its 0.5–1.5 µF window.
5. **SMPS inductor:**
   - B4 is corrected to "Isat ≥ 1.7 A at 125 °C".
   - The pick has 2.8 A at 25 °C. **TDK does not publish Isat above 85 °C**, so this is an owner open item.
6. **VDDA filter:**
   - The filter is bead + 2.0 Ω + (2.2 µF + 100 nF).
   - The resonance near 52–63 kHz has Q 0.53–0.66, so it does not peak.
   - The drop at 10 mA is ≈ 22 mV (blocks doc B7, corrected).
7. **The HSE load capacitor is decided [user, 2026-12-06]:** TDK 8 pF, ±0.5 pF, with B14 relaxed to match (§2.2). The
   original finding: no candidate is rated to 150 °C, meets ±0.25 pF, and was seen in stock.

## 1. Method and its limits

**Effective capacitance (R10 as read under R13):**
- Effective = nominal × 0.9 (−10 % tolerance) × bias factor × temperature factor.
- **Bias factor:** C(V)/C(0 V) at 25 °C. **Temperature factor:** C(T)/C(25 °C) at 0 V. Both come from the maker's
  per-part curve.
- Values are shown at 125 °C (R10), at 143 °C (top of the MCU zone) and at 150 °C (rating limit).
- Multiplying the two factors is an approximation. TDK also plots temperature at half the rated voltage, which bounds
  the combined effect. All working voltages here are ≤ 21 % of rating.

**Data sources:**
- **TDK curves:**
  - Transcribed on 2026-12-05 from the "Characteristic Graph" panels of TDK's product pages (product.tdk.com). The
    panels serve their curves as chart data points.
  - TDK labels the data "for reference only and does not guarantee product characteristics", and the page states no
    measurement conditions.
  - Every curve is normalised to the nominal value at 0 V and 25 °C, so the tolerance stacks on top of it.
  - Temperature points are at −55, −25, −10, 10, 20, 25, 40, 60, 85, 105, 125 and 150 °C. The X8R parts are flat to
    125 °C and then fall steeply. Appendix A holds the points and screenshots.
- **Murata curves (bead, GCJ alternative):** converted from the vector paths on Murata's product pages, read on
  2026-12-05. They are dense (≥ 200 points). Conditions are printed under each graph. Appendix A.
- **A check on the interpolation:** Murata's dense X8R curve for GCJ188R91H104KA01D reads −5.6 % at 125 °C, −6.5 % at
  132 °C and −11.0 % at 150 °C. A straight line gives −7.1 % at 132 °C, so for that part interpolation is
  pessimistic. It is a different maker's dielectric, so this supports the TDK figures but does not prove them.
- **Small-signal note:** all makers measure at about 1 Vrms. Decoupling sees millivolts, so in-circuit values are
  somewhat lower.

**Gathering notes:**
- curl to product.tdk.com returns 403, so the TDK pages were read in a normal browser tab.
- The TDK catalog in `datasheets/` is the LCSC-hosted copy, fetched by plain curl:
  `datasheet.lcsc.com/datasheet/pdf/5bea9c011193d8df3bccc5399cd10868.pdf`, "Multilayer Ceramic Chip Capacitors,
  Automotive grade, high temperature application, CGA series", April 2019, 16 pp.
- TDK's browser site serves a newer revision dated 2026-11-24. It was not saved.
- **2026-12-11 [to-do 2]:** the per-part sheets and the CSV files came from the same product pages, opened in a browser
  session. Each sheet is the page's own "Save Page as PDF". Each CSV file is a graph panel's "Download data as CSV".
  The site limits the PDF export: a request 16 to 22 seconds after the last one got "The server is currently busy.
  Please try again later.", and requests 61 seconds or more apart passed.

## 2. Capacitors: one row per circuit-block value

**Where the sources are:**
- Datasheets are in `modules/mcu-stm32h725/v0.0.1/datasheets/`. "TDK catalog" means
  the TDK CGA catalog, `TDK-CGA-high-temperature-catalog_20190401.pdf` [to-do 2, 2026-12-11]
  ~~(one copy per CGA part, e.g. `CGA6P3X8R1C106K250AB_C2168004.pdf` [user, 2026-12-06])~~:
  - "AEC-Q200 compliant" and "–55 to +150°C" (pdf p. 3);
  - X8R ±15 % and NP0 0 ± 30 ppm/°C, both −55…+150 °C;
  - exact codes in the range tables (pdf p. 11, 12 or 15).
- TDK's product page for each code also states "Product Status: Production" and "AEC-Q200: YES" (read 2026-12-05). The
  file of each CGA part on the BOM is now that page as TDK's own PDF, saved 2026-12-11 (§9) [to-do 2, 2026-12-11].

**Placement:** every part in this table sits in the MCU/SMPS zone. Task 2 owns the regulator's parts.

**Effective values with −10 % tolerance (R13), at the working voltage, typical curves:**

| Value / rows | Qty | Part [user, 2026-12-06] | Size, dielectric, tol., voltage | Floor (blocks doc) | Bias factor | 125 °C | 143 °C [inferred] | 150 °C | Verdict across the MCU zone | Catalog page | LCSC (seen 2026-12-05) | Other stock seen |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **100 nF**: B1 ×13, B5 VCAP ×3, B7, B8, B9, B10, B12 NRST | 21 | TDK **CGA3E3X8R1H104K080AB** (not chosen: replaced by the Murata part in the next row) | 0603, X8R, ±10 %, 50 V | ≥ 80 nF at 3.3 V (B5: at 1.4 V) | 1.021 at 3.3 V; 1.016 at 1.4 V | **93.1 nF** (1.4 V: 92.6) | **82.5 nF** (82.1) | 78.4 nF (78.0) | **Pass** to ≈ 147 °C (3.3 V) and ≈ 146.6 °C (1.4 V). 3 % margin at 143 °C | p. 15 | C2167197, **0** | Newark 223,401 (via findchips) |
| ↳ **chosen [user, 2026-12-06]** (was the stocked alternative) | **27 on the BOM**: the 21 here + 6 power-path positions (C40 SS/TR, C41–C44 LM74700-Q1 VCAP, C45 U3 ANODE; §6) [Final review fix, 2026-12-06] | Murata **GCJ188R91H104KA01D** | 0603, X8R, ±10 %, 50 V, soft termination | same | 0.998 at 3.3 V; 1.007 at 1.4 V | 84.8 nF | **82.0 nF** (82.7), read | 79.9 nF (80.6) | **Pass** to ≈ 149.8 °C (3.3 V), and to 150 °C at 1.4 V | Murata sheet, committed (§9) | C437421, **47,860** | — |
| **2.2 µF** (R13 step-up): B7 VDDA, B9 VBAT, B10 VDD33USB | 3 | TDK **CGA5L3X8R1E225K160AB** | 1206, X8R, ±10 %, 25 V | ≥ 0.80 µF at 3.3 V | 1.017 | **2.03 µF** | **1.80 µF** | 1.71 µF | **Pass** to 150 °C, ≥ 2.1× | p. 15 | AB code not found; C5331033 (AE code) **0** | Newark 1,124 |
| **1 µF**: B8 VREF+ | **4 on the BOM**: B8 (C31) + 3 LM74700-Q1 positions (C46–C48; §6) [Final review fix, 2026-12-06] | TDK **CGA4J3X8R1C105K125AB** | 0805, X8R, ±10 %, 16 V | Total at VREF+ 0.5–1.5 µF, ESR ≤ 2 Ω | 1.002 at 3.3 V | 0.907 µF | 0.817 µF | 0.783 µF | **Pass**: total 0.86–1.24 µF to 150 °C (§2.1) | p. 15 | C2168274, **0** | Newark 210 |
| **10 µF**: B3 VDDSMPS ×2, B5 VFBSMPS ×2, B1 bulk, B10 VDD50USB | 6 | TDK **CGA6P3X8R1C106K250AB** | 1210, X8R, ±10 %, 16 V | B3 total ≥ 4.7 µF at 3.3 V; B5 total ≥ 10 µF at 1.4 V; B1/B10 ≥ 3.8 µF | 1.004 at 3.3 V; 1.010 at 1.4 V | **9.08 µF** (1.4 V: 9.14) | **8.13 µF** (8.18) | 7.75 µF (7.80) | **Pass** to 150 °C. B5 pair 15.6 µF and B3 pair 15.5 µF at 150 °C | p. 15 | C2168004, **0** | not found at findchips; RS and Farnell list it (stock not seen) |
| **220 pF**: B4 VLXSMPS–VSSSMPS | 1 | TDK **CGA3E2NP01H221J080AA** | 0603, NP0, ±5 %, 50 V | C0G, ≥ 25 V, AEC-Q200 | none (class I) | 209–231 pF | same | same, ±0.4 % drift at 150 °C | **Pass** | p. 12 | not found | not found at findchips |
| **LSE load ×2**: B15 | 2 | TDK ~~**CGA3E2NP01H050C080AA**~~ **CGA3E2NP01H030C080AA** [crystal change, 2026-12-11] | 0603, NP0, **±0.25 pF**, 50 V | C0G, AEC-Q200, ±0.25 pF or tighter, ≥ 50 V | none | ~~4.75–5.25 pF~~ 2.75–3.25 pF | same | same | **Pass** | p. 11 | ~~not found~~ not checked | ~~not found at findchips~~ a web search on 2026-12-11 found no distributor listing for this code |
| **HSE load ×2**: B14 | 2 | TDK **CGA3E2NP01H080D080AA** [user, 2026-12-06] | 0603, NP0, **±0.5 pF**, 50 V | C0G, AEC-Q200, ±0.5 pF (B14 relaxed), ≥ 50 V | none (class I) | 7.5–8.5 pF | same | same | **Pass** (§2.2) | p. 11 | not found | not found at findchips |

**The Murata GCJ alternative:**
- **Its sheet:** "−15 to 15 %, −55 to 150 ℃", "AEC-Q200 Rev.D", "Soft Termination … for Automotive Powertrain/Safety
  Equipment" (Murata reference sheet, Apr. 4 2026, pp. 1–3).
- **Decided [user, 2026-12-06]:** GCJ for the 100 nF as a second class II series. The alternative was TDK at every value, with 0 LCSC
  stock on the 21-off part.
- A lead, not checked: Murata GCJ offers other X8R values. If they are stocked, an all-GCJ class II series could keep
  one series per class with LCSC stock. Task 7a-2 fix round 1 checked one value: GCJ188R91H103KA01D (10 nF) is LCSC C7197744,
  10 in stock on 2026-12-06, and is now the dVdT capacitor (§6).

### 2.1 Supporting numbers

**ESR, from TDK's ESR curves (25 °C, 0 V; Appendix A):**
- **10 µF:**
  - 3.5 mΩ at 2.16 MHz, 4.3 mΩ at 2.4 MHz, 6.8 mΩ at 2.64 MHz (interpolated; the highest sampled point inside the band
    is 6.3 mΩ).
  - Narrow peak of 12.3 mΩ at 3.02 MHz.
  - Against DS13311's ≤ 20 mΩ: pass. Hot ESR is not given.
- **2.2 µF:** 4.4 mΩ at 2.4 MHz.
- **1 µF:** 5.0 mΩ at 2.4 MHz, against B8's ≤ 2 Ω.

**Self-heating:** the B3 input capacitors carry about 0.21 A rms between them. TDK's ripple curve for the 10 µF
part gives a 0.04 °C rise at 0.25 A rms, 1 MHz.

**B8 window (VREF+, 1 µF + 100 nF), required 0.5–1.5 µF:**
- **Low end (−10 %, 150 °C):** 0.783 + 0.078 = **0.86 µF**.
- **High end (+10 %):** the temperature curve peaks at +1.4 % at 60 °C, and the bias curve at +1.1 % near 1.25–2 V.
  - 1.1 × 1.014 × 1.011 µF + 0.1 × 1.1 × 1.016 × 1.021 µF = **1.24 µF**.

**3.3 V net capacitance, counted from the BOM [Final review fix, 2026-12-06; `mcu-calculations/rail_3v3_capacitance.py`]:**
- **What is on the net:** on 3V3 copper, C37 22 µF (regulator output) + 4 × 10 µF (B1 bulk, B3 ×2, B10 VDD50USB) + 2.2 µF and
  14 × 100 nF (B10 VDD33USB, B1 ×13); behind the VDDA bead, the VREF+ 47 Ω and the VBAT diode and resistor, 2 × 2.2 µF + 1 µF +
  3 × 100 nF (B7, B8, B9).
- **Total: 71.3 µF nominal, 55.8–82.7 µF effective.** The low end is this doc's §2 table at 125 °C (−10 %, bias at 3.3 V, typical
  temperature curve) and TI's −50 % for the X8L C37; the high end is +10 % times the largest curve gains quoted in this section
  (temperature +1.6 %, bias +2.1 %) and TI's +20 % for C37. 65.6 µF nominal of it sits on 3V3 copper. This is the one figure the
  footprint and power-path docs cite.
- **Not counted:** NRST's 100 nF (B12) and **VCORE**, which carries 2 × 10 µF + 3 × 100 nF.
- **Against TI's limit:** TPS62903-Q1 allows 10–100 µF effective (p. 5), so the high end leaves about 17 µF for capacitance a
  user adds at the 3V3 hole.

### 2.2 Crystal load capacitors (B14, B15)

The formula is CL1 = CL2 = 2·(CL − Cs) (AN2867 §3.3).
- **Committed values:** the blocks doc uses Cs 3–7 pF and starts at 6 pF (HSE) and 4 pF (LSE), at Cs = 5 pF.
- **Values here:** the start values below assume Cs ≈ 4–4.5 pF **[user, 2026-12-06]** (approved with the HSE and LSE capacitor picks). They depart from
  the committed values of the blocks doc; B14 and B15 are updated there.
- **Provenance fix:** an earlier "Cs 3–5 pF from the brief" was wrong.

| Crystal | CL | Cs = 3 pF | Cs = 4 pF | Cs = 5 pF | Start value [user, 2026-12-06] | Tuning values in the same series (TDK catalog p. 11) |
|---|---|---|---|---|---|---|
| HSE ECS-400-8-33B2Q-JVY-TR3 | 8 pF | 10 pF | 8 pF | 6 pF | **8 pF**, TDK CGA3E2NP01H080D080AA (below) | NP0 0603: 6, 7, 9, 10 pF, all ±0.5 pF |
| LSE CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA [crystal change, 2026-12-11] | 6 pF | 6 pF | 4 pF | 2 pF | **3 pF**, CGA3E2NP01H030C080AA (Cs ≈ 4.5 pF) [user, 2026-12-11] | NP0 0603, each ±0.25 pF: 2 pF (CGA3E2NP01H020C080AA), 2.2 pF, 3.3 pF, 4 pF (CGA3E2NP01H040C080AA) |
| ~~LSE ABS07AIG-32.768kHz-7-T~~ Y2 until 2026-12-11 | ~~7 pF~~ | ~~8 pF~~ | ~~6 pF~~ | ~~4 pF~~ | ~~**5 pF**, CGA3E2NP01H050C080AA (Cs ≈ 4.5 pF)~~ | ~~NP0 0603: 4 pF ±0.25 pF (CGA3E2NP01H040C080AA), 6 pF ±0.5 pF~~ |

**HSE load capacitor: decided [user, 2026-12-06]: TDK CGA3E2NP01H080D080AA (8 pF, ±0.5 pF), with B14 relaxed to ±0.5 pF.**
- **The need as first written:** 8–8.2 pF, rated ≥ 150 °C (R12), ±0.25 pF or tighter (B14), AEC-Q200.
- **The result:** no candidate met all of these and was seen in stock, so the owner relaxed the tolerance. The table is the record.
- **Exact-code check [Task 7a; the code approved [user, 2026-12-06, short list]]:** CGA3E2NP01H080D080AA decodes on the TDK catalog's "Catalog number construction" (pdf p. 4) as
  CGA (series), 3 (0603, 1.60 × 0.80 mm), E (0.80 mm), 2 (life test at 2 × rated voltage), NP0 (0 ± 30 ppm/°C, −55…+150 °C), 1H (50 V),
  080 (8 pF), D (±0.50 pF), 080 (0.80 mm), A (178 mm reel, 4 mm pitch), A (TDK internal code). The range table lists it in the 8 pF,
  1608, 0.50 pF row, 50 V column (pdf p. 11). AEC-Q200: "AEC-Q200 compliant" for the catalog (pdf p. 3). So it is 8 pF, ±0.5 pF, C0G-class
  NP0, rated to 150 °C (≥ 125 °C), AEC-Q200. **LCSC: no code found** (web search 2026-12-06; LCSC lists other TDK NP0 codes, not this one),
  so it goes through PCBWay sourcing.

| Candidate | What it meets | Why it is not picked |
|---|---|---|
| **TDK CGA3E2NP01H080D080AA** (8 pF, NP0, 150 °C, 0603, AEC-Q200; TDK catalog p. 11) | R12, one series per class, 0603 | **Fails B14's ±0.25 pF: it is ±0.5 pF.** TDK's 150 °C NP0 is ±0.5 pF for every value from 6 to 10 pF. Pulling estimate **[inferred]**: ±0.25 pF of CL × ≈ 25 ppm/pF ≈ ±6 ppm (C0 2 pF; motional capacitance ≈ 5 fF assumed, not from the ECS sheet). That is small beside the crystal's ±150 ppm. **Usable if the owner relaxes B14 to ±0.5 pF.** No stock was seen (not at LCSC, not at findchips) |
| **Murata GCM1555G1H8R2BA16D** (8.2 pF ±0.1 pF, X8G 0 ± 30 ppm/°C, −55…+150 °C, AEC-Q200 Rev.D) | R12, tolerance | **No stock seen:** not at LCSC or findchips. A search snippet showed Arrow at 0 with a 14-week lead time. Murata's page says "In Production". It is 0402, and a second class I series. Sheet in the scratchpad (§9) |
| Murata GCM1555C1H8R2BA16D (round 1 pick; C0G, ±0.1 pF, 0402) | Tolerance, stock (LCSC C126518, 5,860) | **Rated to +125 °C only: fails R12** |
| Murata GCM1885C1H8R2CA16D (0603 C0G) | Tolerance | +125 °C; "Not For New Designs" at DigiKey (round 1) |
| Yageo AC0603 8.2 pF C0G (first review's lead) | — | Not verified; believed to be a +125 °C C0G, so likely fails R12 |

- **Owner choice, made 2026-12-06:** (b) relax B14 and take the TDK 8 pF. Not taken: (a) Murata X8G with its lead time and a second
  series, or waiting for stock.
- **Hot-zone note outside this task:** the LSE crystal itself (ABS07AIG) is rated to +125 °C (footprint doc §5) and
  sits in the 133–143 °C MCU zone. The owner decided to keep it as a documented exception (D5, footprint doc §5 and §9).
  **[crystal change, 2026-12-11]:** Y2 is now the Micro Crystal CM7V-T1A, also rated to +125 °C. The exception stands
  (footprint doc §5).
- **LSE choice:** I lean to the smaller start value. Gain margin is the binding number for a 32 kHz crystal
  (footprint doc §5: gm_crit 0.957 µA/V against 1.7 at CL = 7 pF).
  **[crystal change, 2026-12-11]:** with the CM7V-T1A at CL = 6 pF, gm_crit is 0.615 µA/V against 1.7, and the start value
  is 3 pF. The formula and the assumed Cs ≈ 4.5 pF are the same: CL1 = CL2 = 2·(6 − 4.5) = 3 pF. A tolerance of ±0.25 pF on
  each capacitor is ±0.125 pF of load, which is about ±4.5 ppm [analysis: 36 ppm per pF, footprint doc §5].

## 3. SMPS inductor (B4)

**[user, 2026-12-06] TDK TFM252012ALMA2R2MTAA**, unchanged from round 1. ~~The hot Isat question is an owner to-do (§8 item 5).~~
The hot Isat passes on TDK's published curves [to-do 3, 2026-12-11] (the table's fourth row, and §8 item 5).
- Thin-film metal, shielded, 2.5 × 2.0 × 1.2 mm (1008).
- LCSC: **C404804, 11,775**.
- **R12:** rated **−55…+150 °C including self-heating** (sheet p. 1). It self-heats ≈ 1 °C at 0.43 A, so in the
  133–143 °C zone it runs at ≈ 134–144 °C, leaving 6–16 K of headroom.

| Requirement (blocks doc B4) | TFM252012ALMA2R2MTAA | Result |
|---|---|---|
| 2.2 µH | 2.2 µH ±20 % at 1 MHz (p. 1) | Pass |
| DCR ≤ 110 mΩ (treated as maximum) | **84 mΩ max**, 75 mΩ typical (p. 1) | **Pass at 25 °C.** ≈ 117 mΩ max at 125 °C **[inferred]**; ST gives no temperature for its limit. The extra loss is ≈ 6 mW |
| Isat ≥ 1.7 A (30 % drop) at 25 °C | **2.8 A** rated, 3.3 A typical (p. 1) | **Pass**, 1.6×. TDK's five-point L–DC curve (product page) gives 2.09 µH at 1 A and ≈ 1.93 µH at 1.7 A **[interpolated]**, 25 °C [to-do 3, 2026-12-11: TDK labels this curve "Amb. Temp. = 20 °C"] |
| **Isat ≥ 1.7 A at 125 °C, or an owner-accepted figure ≥ 1.0 A** | ~~**Not published.**~~ TDK: "Please contact us for the rated current vs. temperature characteristics (derating) at a product temperature of 85 °C or higher" (p. 1). ~~The product page shows 25 °C curves only~~ **Published on TDK's product page [to-do 3, 2026-12-11]:** the settings of the "DC Bias Characteristic" graph offer the ambient temperatures −55, 20, 110 and 150 °C. The inductance is 30 % below its 0 A value at **2.64 A at 110 °C** and at **2.46 A at 150 °C** (3.17 A at 20 °C), by straight lines between TDK's points. TDK marks the graphs "for reference only" and does not guarantee them. This record reads them as typical curves | ~~**Open (owner to-do, 2026-12-06).**~~ Holding 1.7 A needs ≤ 39 % derating; holding the 1.0 A floor needs ≤ 64 %. ~~Closure: TDK's derating curve for this code, or an L-against-DC-current measurement at 125 °C on the bench~~ **Pass on TDK's reference curves [to-do 3, 2026-12-11]:** 1.45× at 150 °C. The 125 °C figure lies between the two curves [inferred]. Heat takes 23 % off the 20 °C curve at 150 °C. At 1.7 A the inductance is 1.93 µH at 20 °C and 1.92 µH at 150 °C. An estimate of a guaranteed figure, the 2.8 A rating times the ratio of the two curves, is 2.17 A at 150 °C [inferred, not a TDK figure]. Calculation: `mcu-calculations/smps_inductor_hot_saturation.py`, with tests. Curves: Appendix A.3, A.4 |
| Rated current ≥ 1.4 A (40 °C rise) | **2.6 A** (p. 1) | Pass |
| Operating range covers zone temperature + self-heating | −55…+150 °C including self-heating | Pass |
| Shielded, AEC-Q200 | Closed magnetic circuit; "TFM-ALMA series (for automotive)", "AEC-Q200" (p. 1) | Pass |
| Hand rework (leadless) | Chip-style end terminations, visible from above | **Stated reason:** chip power inductors this size have end caps |

**AC loss:** the AC resistance at 2.4 MHz is ≈ 1.3 Ω (TDK page). With ≈ 43 mA rms of ripple that is ≈ 2.4 mW.

## 4. VDDA filter (B7): bead + damping resistor

**[user, 2026-12-06] Murata BLM18KN601EH1D** (0603), in series with **ROHM ESR10EZPF2R00** (2.0 Ω, 0805).
- **Bead:** LCSC **C3717051, 3,755**. **Resistor:** LCSC **C3014169, 9,650**. Both seen 2026-12-05.
- **Bead datasheet:** `BLM18KN601EH1D_C3717051.pdf`, Murata spec JENF243A_9160C-01, unmodified.

| Requirement (B7) | BLM18KN601EH1D | Result |
|---|---|---|
| AEC-Q200 | "CHIP FERRITE BEAD for Automotive powertrain/safety equipment, BLM18KN□□□EH1□ Murata Standard Reference Specification [AEC-Q200]"; exact code in the table (p. 1) | Pass |
| Temperature (R12) | **−55…+175 °C** (p. 1) | Pass |
| DC rating ≥ 100 mA | **860 mA at 125 °C, 560 mA at 150 °C** ambient (p. 1) | Pass, 5.6× at 150 °C |
| DCR ≤ 1 Ω | **0.150 Ω max** (0.165 Ω after testing) (p. 1) | Pass |
| High impedance from 2.4 MHz upward | **\|Z\| ≈ 54 Ω at 2.4 MHz** (R ≈ 10 Ω, X ≈ 53 Ω), 23 Ω at 1 MHz, 621 Ω at 100 MHz (Appendix A) | **Not met as worded**: it is inductive here, ≈ 3.6 µH. It filters as an LC with the VDDA capacitors |

**Damping:**
- **Inputs:** L ≈ 3.6 µH (typical, 25 °C). C at VDDA = 2.2 µF + 100 nF, effective 1.79 µF (−10 %, 150 °C) to
  2.61 µF (+10 %, curve maxima).
- **Undamped:** Z0 1.17–1.42 Ω, f0 52–63 kHz, Q ≈ 8–10 (+18…+19 dB).
  - Likely exciters: TPS62903-Q1 Auto PFM bursts at light load **[inferred]**, and load steps on the 3V3 hole.
- **With 2.0 Ω in series** (R = 2.15–2.22 Ω): Q = 0.53–0.66, no peaking. With L at +25 %: Q = 0.74 (+0.03 dB).
- **Attenuation at 2.4 MHz:** ≈ −63…−66 dB on paper. Layout parasitics will set the real figure.
- **DC drop at 10 mA:** 10 mA × (2.0 + 0.15…0.22 Ω) = **21.5–22.2 mV** (blocks doc B7: "≤ 25 mV").
  - VREF+ follows VDDA through 47 Ω, so it shifts by the same amount with load (≈ 0.7 % of 3.3 V).
  - The ADC is ratiometric to VREF+, so this is a reference shift, not a measurement error.
- **Why 2.0 Ω:** the nearest ESR10 code in the 1.8–2.2 Ω range that I confirmed exists and is stocked. 1R80 and 2R20
  are not checked at LCSC (search blocks automated lookup; a web search found no C-code, Task 4); 2R70 (C510101) has 0 stock.
- **Alternatives not taken:**
  - **Higher-DCR bead:** BLM18AG601SH1D, 125 °C only.
  - **Damping leg:** a capacitor in series with ≈ 1.5 Ω. No DC drop, but two more parts.
  - **Forced PWM** on the TPS62903-Q1 removes the burst exciter only.
- **Temperature caveat:** the bead's inductance at 150 °C is not published. The damping holds with a 25 % shift.

## 5. Resistors

**Three series, an owner exception to the one-series rule [user, 2026-12-06]:**
- **ROHM ESR10 EZPF** for every row not named below: 0805 anti-surge thick film, ±1 %, TCR ±100 ppm/°C, **−55…+155 °C**
  (`ESR10EZPF1002_C510098.pdf` pp. 1–2). Its detail follows.
- **Vishay CRCW0805 e3 (…FKEA) for R9–R12 and R18** [user, 2026-12-06, resistors (a)], because their ESR10 codes have no stocked
  source (§8 item 10). Thick film, ±1 %, ±100 ppm/K, 1 Ω–10 MΩ, AEC-Q200, −55…+155 °C (`CRCW0805113KFKEA_C4317507.pdf`, Vishay
  D/CRCW e3, document 20035, revision 05-Aug-2022, pp. 1–2). **Rated 0.125 W at 70 °C (P70, the standard rating, p. 1),
  derated linearly to 0 at 155 °C (p. 6):** 44.1 mW at 125 °C, 27.9 mW at 136 °C, 17.6 mW at 143 °C, 7.35 mW at 150 °C. The
  checks below use that standard rating only.
- **Panasonic ERA-6AEB for the OVP divider R16 and R17** [user, 2026-12-06, D8 (a)]: thin film, ±0.1 %, ±25 ppm/°C, AEC-Q200,
  −55…+155 °C (`ERA-6AEB1022V_C4131009.pdf` p. 1–2). **Rated 0.125 W at 85 °C, derated linearly to 0 at 155 °C** (p. 2 ratings
  table, p. 3 derating curve): 33.9 mW at 136 °C, 8.9 mW at 150 °C. The ±0.1 % sets the OVP window (USB-C doc §5.3 item 4).

**ROHM ESR10 EZPF detail:**
- **Codes:** F (±1 %) covers 1 Ω–10 MΩ in E24 and E96 (p. 1, Table 1).
- **AEC-Q200:** stated on ROHM's series page ("AEC-Q200 Qualified", "Automotive grade: Yes"), not in the PDF.
- **Power, 1 kΩ–10 MΩ:** 0.4 W at 70 °C, derated linearly to 0 at 155 °C (p. 2, Fig. 3): 0.141 W at 125 °C, **0.0235 W
  at 150 °C**.
- **Power, below 1 kΩ:** 0.5 W at 70 °C (p. 2, Fig. 1): 0.176 W at 125 °C, **0.0294 W at 150 °C**.

| Value / row | Qty | Part [user, 2026-12-06] | Zone | Worst dissipation | Check | LCSC (seen 2026-12-05) |
|---|---|---|---|---|---|---|
| **5.1 kΩ**, USB-C CC1/CC2 Rd | 2 | **ESR10EZPF5101** | USB-C end. Task 2 puts its power group there (power-path doc §3.7 item 1) | **113 mW** at a 24 V fault; **64 mW** at 18 V (USB-C doc §5.1, §6) | USB-C doc §6: "rated power after derating at 125 °C ambient must exceed that, with margin". The local temperature at the connector is Ta + board rise, ≈ 126–136 °C **[inferred]**. The TPS25940 itself adds little (≈ 25 mW). **24 V:** margin holds to ≈ 131 °C local, so it fails at the 1.2 A corner. **18 V:** holds to ≈ 141 °C local, so it passes. **The lever is the VBUS fault ceiling** (USB-C doc §7 item 2), not placement. An 18 V ceiling suits the ESR10 here | not checked (LCSC search blocks automated lookup; no C-code known), 2026-12-06; DigiKey Active 7,899 (round 1) |
| **10 kΩ**, B12 NRST pull-up | 1 | **ESR10EZPF1002** | MCU | 1.1 mW (button held) | ≤ 23.5 mW at 150 °C. Pressed: 0.33 mA ≥ 0.1 mA (KSC623J minimum) | C510098, 8,600 |
| **10 kΩ**, B13 BOOT0 pull-down | 1 | **ESR10EZPF1002** | MCU | 0.9 mW | Holds BOOT0 low against ≤ 15 nA | (same) |
| **1 kΩ**, B13 BOOT0 button series | 1 | **ESR10EZPF1001** | MCU | 0.09 mW | BOOT0 = 3.0 V pressed | C510097, 41,300 |
| **47 Ω**, B8 VDDA → VREF+ | 1 | **ESR10EZPF47R0** | MCU | 13.6 mW if an external 2.5 V reference is fitted without removing it | ≤ 29.4 mW at 150 °C | not checked (LCSC search blocks automated lookup; no C-code known), 2026-12-06 (code valid by ROHM's key) |
| **100 kΩ**, B9 VBAT series | 1 | **ESR10EZPF1003** | MCU | µW | **Value [user, 2026-12-06]: 100 kΩ** (blocks doc §6.1, approved). VBAT pin current with VDD present is unverified | not checked (LCSC search blocks automated lookup; no C-code known), 2026-12-06, as for 47 Ω |
| **2.0 Ω**, B7 bead damper | 1 | **ESR10EZPF2R00** | MCU | 0.2 mW at 10 mA | ≤ 29.4 mW at 150 °C | **C3014169, 9,650** |
| **10 kΩ**, R19, TPS25940A-Q1 DEVSLP pull-down (USB_LOW_CURRENT_MODE hole) [user, 2026-12-06, item 9] | 1 | **ESR10EZPF1002** | USB-C end, ≈ 126–136 °C local (as R7/R8) | ≤ 1.2 mW (hole driven to 3.42 V) | ≤ 23.5 mW even at 150 °C | C510098, 8,600 (as R4/R5; seen 2026-12-06) |

**Rows added in Task 7c [2026-12-06]: the regulator, OVP and ILIM resistors** (picked in Task 7a-2 under power-path §3.6 and
USB-C §5.3 item 4; series by owner exception, above). Dissipations and checks are [analysis]. The regulator zone is taken at
**≤ 150 °C**, the board-temperature limit the oven soak must confirm (§6, regulator zone; power-path §3.7). Above 155 °C, which
§6's predicted 138–157 °C touches at its top, no part in this doc is rated; that is the same soak condition that already binds
the X8L and the 150 °C capacitors. LCSC status is per code, seen 2026-12-06; "not checked" means LCSC search blocks automated
lookup and no LCSC code was known.

| Value / row | Qty | Part | Zone, local worst case | Worst dissipation | Check against the rating at that temperature | LCSC (seen 2026-12-06) |
|---|---|---|---|---|---|---|
| **113 kΩ**, R9, TPS62903-Q1 feedback top | 1 | **CRCW0805113KFKEA** [user, resistors (a)] | regulator zone, ≤ 150 °C | 66 µW (3.322 V across 137.9 kΩ, 24 µA) | CRCW 7.35 mW at 150 °C: passes, ×110 | C4317507, 6,550 |
| **24.9 kΩ**, R10, feedback bottom | 1 | **CRCW080524K9FKEA** [user, resistors (a)] | regulator zone, ≤ 150 °C | 15 µW | 7.35 mW: passes | not checked. The only LCSC listing seen, C1511851 (50), is CRCW080524K9FKEA**C**, Vishay's commodity line without AEC-Q200, so it is not this part. DigiKey stock not shown. **No confirmed stocked source** |
| **16.9 kΩ**, R11, MODE/S-CONF | 1 | **CRCW080516K9FKEA** [user, resistors (a)] | regulator zone, ≤ 150 °C | µW in use; ≤ 2.5 mW even if the pin sat at the 6.5 V DC ceiling | 7.35 mW: passes, ×2.9 on that bound. TC ±100 ppm/K meets TI's ≤ ±200 ppm/°C (Table 8-1 note 1, p. 14) | not checked; DigiKey 20,366 |
| **300 kΩ**, R12, EN divider top | 1 | **CRCW0805300KFKEA** [user, resistors (a)] | regulator zone, ≤ 150 °C | 79 µW at the 6.5 V DC ceiling (16 µA) | 7.35 mW: passes | not checked; DigiKey 42,742 |
| **53.6 kΩ**, R16, OVP divider top | 1 | **ERA-6AEB5362V** [user, D8 (a)] | USB-C end, ≈ 126–136 °C local | 4.3 mW at an 18 V fault | ERA 33.9 mW at 136 °C (8.9 mW at 150 °C): passes | not checked; DigiKey 12,230 |
| **10.2 kΩ**, R17, OVP divider bottom | 1 | **ERA-6AEB1022V** [user, D8 (a)] | USB-C end | 0.8 mW at an 18 V fault | passes | C4131009, **0**; DigiKey not confirmed |
| **42.2 kΩ**, R18, TPS25940A-Q1 ILIM | 1 | **CRCW080542K2FKEA** [user, resistors (a)] | USB-C end, ≈ 126–136 °C local | 18 µW at the 0.87 V typical ILIM bias (TPS25940-Q1 p. 7); ≤ 0.31 mW at the pin's 3.6 V absolute maximum (p. 5) | CRCW 27.9 mW at 136 °C (7.35 mW at 150 °C): passes | not checked; DigiKey 9,749. The first pick ESR10EZPF4222 is C2107614, 0 |

R13 (100 kΩ, EN divider bottom), R14 (1 kΩ, low-side gate series) and R15 (100 kΩ, low-side gate–source) stay ESR10 EZPF on the
R2 and R6 rows of the BOM. At the 6.5 V DC ceiling R13 dissipates 26 µW, R14 about 4 µW and R15 at most 0.42 mW (6.5 V² / 101 kΩ,
with VIN at 6.5 V), far below ESR10's 23.5 mW at 150 °C.

**Not in scope:** the **B9 diode** (no task owned it; the default is approved in the blocks doc §6.1; **picked in Task 7a, approved [user, 2026-12-06, short list]: Nexperia BAS116,215**, blocks doc B9). PDR_ON (B11) needs no resistor.

## 6. Regulator passives (the TI X8L output capacitor is accepted [user, 2026-12-06])

**Decided [user, 2026-12-06]:** TI's X8L output capacitor, TDK CGA6P1X8L1C226M250AC, is accepted although X8L (+15/−40 %) is outside the
brief's dielectric list. The condition is the soak check: the oven soak must show the board next to the regulator at ≤ 150 °C
(see the regulator-zone paragraph below). The original text follows as the record.

**Two sources set what is needed:**
- **TI's values:** TPS62903-Q1 datasheet application section (`TPS62903QRYTRQ1_C20345985.pdf`, SLVSG65A).
- **Task 2's requirements:** power-path doc §3.6.

[Final review fix, 2026-12-06: two stale lines removed here, "Task 2 is still in its fix loop" and "to be picked next round"; Task 2
is finished and the picks are in the table below.]

**Picked [Task 7a-2, 2026-12-06]; approved [user, 2026-12-06, short list and D6, D9]:** see the last column. Calculations are in the power-path doc (§3.2, §3.6) and the USB-C doc (§5.3). Effective values follow R10/R13: nominal × 0.9 × bias factor × temperature factor, at 125 °C and the working bias.

| Item | Task 2 requirement (power-path §3.6) | TI recommendation | Candidate in this doc's series |
|---|---|---|---|
| Inductor | **2.2 µH** ±20 % (1 MHz configuration). Isat ≥ 2.0 A at 125 °C; ≥ 5.6 A at 125 °C to survive a 3V3-hole short (TPS62903). DCR ≤ 40 mΩ at 125 °C. Shielded, AEC-Q200 | 1 µH nominal at 2.5 MHz; 2.2 µH + 22 µF is the standard pairing at 1 MHz (Table 9-3, p. 25). Coilcraft XGL4020-222ME, 2.2 µH, 6.2 A (Table 9-4, p. 26) | A larger TDK TFM-ALMA or similar 150 °C part. The 5.6 A short case is the binding figure. **Pick [Task 7a-2], approved [user, 2026-12-06, D6]: Coilcraft XAL5030-222MEC (L2), LCSC C920280.** Owner to-do: Coilcraft's hot Isat or a bench measurement. AEC-Q200; +125 °C ambient, +165 °C maximum part temperature. Isat 9.2 A (30 % drop, 25 °C); DCR 14.5 mΩ max, 20.2 mΩ at 125 °C (Doc 908-1 p. 1). Hot Isat is unpublished, but 5.6 A holds unless heat cuts Isat by more than 39 %. **Fallback:** XGL4020-222MEC (LCSC C6012410), 6.2 A, which holds only if heat cuts Isat by ≤ 9.7 % (owner decision; power-path §3.6). Also checked: Murata DFE322520FD (125 °C only, fails R12), Eaton HCM1A4020V2 (5 A, obsolete), and TDK SPM5030VC-2R2M-D (web snippet only: −55…+155 °C, 13.9 A typ; its PDF was blocked, so it is unverified). **Würth (fix round 1, five datasheets):** WE-XHMA is limited to 125 °C; WE-MAPI 4020HT and WE-LHMI 4020HT/5020HT fail DCR at 125 °C; WE-LHMI 7030HT 7443734648022 meets every requirement (14.7 A typical, 24.0 mΩ at 125 °C) but is 7.3 × 6.6 mm and not on LCSC. None of the five gives a hot Isat (power-path §3.6, with the list of what was not checked) |
| Output capacitor | **10–100 µF effective**, 22 µF nominal, X7R or X8R, at 3.3 V and 125 °C | 22 µF recommended (§9.2.2.3.3.1, p. 26). TI's BOM part is CGA6P1X8L1C226M250AC (**X8L**). Effective capacitance may vary +20 %/−50 %. Output ESR ≥ 10 mΩ is needed at 100 µF with 1.5 µH or 2.2 µH, and at 200 µF with 1 µH (Table 9-3 note 3) | X8L is outside the brief's list and needed a ruling. The X8R route is **2 × CGA6P3X8R1C106K250AB** (this doc) |
| Input capacitor | **≥ 3 µF effective**, 10 µF nominal, **rated ≥ 25 V**, at up to 6.5 V and 125 °C | CGA6P1X8R1E106K250AE, 10 µF 25 V X8R (Table 9-5, p. 26) | CGA6P1X8R1E106K250AC, same TDK series (TDK catalog p. 15). **Pick [Task 7a-2], approved [user, 2026-12-06, short list] (C38): 8.2 µF effective at 6.5 V and 125 °C** [TDK served curve: bias 0.970 at 6.5 V; 125 °C factor 0.938 from the 12.5 V curve]. 7.1 µF at 150 °C. LCSC C3845949, 0 stock on 2026-12-06. Fallback: CGA6P1X8R1E106K250AE (TI's code, curve not checked) |
| Soft-start capacitor | by Task 4 | AEC-Q200, 16 V, X8R (Table 9-1, p. 23) | TDK CGA X8R. **Pick [Task 7a-2], approved [user, 2026-12-06, short list] (C40): 100 nF GCJ188R91H104KA01D**, giving Tss 24.6 / 32 / 39.9 ms (power-path §3.2). Bias ≤ 0.8 V, so only tolerance and temperature apply: 84.6 nF minimum to 125 °C, 80.1 nF at 150 °C. Fallback: TDK CGA3E3X8R1H104K080AB (catalog p. 15) |
| Feedback divider; MODE/S-CONF; EN divider | 113 kΩ / 24.9 kΩ; 16.9 kΩ (TC ≤ ±200 ppm/°C); 300 kΩ / 100 kΩ, all 1 %, AEC-Q200 | 113 kΩ / 24.9 kΩ for 3.322 V (Table 9-2, p. 24) | **Vishay CRCW0805 e3 (…FKEA) [user, 2026-12-06, resistors (a)]:** CRCW0805113KFKEA (R9), CRCW080524K9FKEA (R10), CRCW080516K9FKEA (R11), CRCW0805300KFKEA (R12); R13 stays ESR10EZPF1003. All values are E96. Checks: §5 |
| LM74700-Q1 capacitors | VCAP ≥ 0.1 µF (rated ≥ 25 V), CATHODE ≥ 0.1 µF, ANODE ≥ 22 nF | — | TDK CGA X8R (100 nF 50 V above). **Picks [Task 7a-2], approved [user, 2026-12-06, short list]:** VCAP 2 × GCJ 100 nF per controller (C41–C44), 129–136 nF effective at 13.9 V and 125 °C (one alone is about 65 nF and fails). U3 ANODE GCJ 100 nF (C45), about 80 nF. U4 ANODE (also TPS25940A-Q1 OUT, ≥ 0.1 µF) and both CATHODEs: CGA4J3X8R1C105K125AB 1 µF (C46–C48), 0.83 µF at 6.5 V and 125 °C (A.1 curve). Fallbacks: TDK CGA3E3X8R1H104K080AB for the 100 nF positions; CGA5L3X8R1E225K160AB for the 1 µF positions (power-path §3.6) |
| TPS25940A-Q1 capacitors (USB-C §5.3) | IN capacitor at the connector, ≤ 10 µF across VBUS (USB 2.0 C(RPB)); dVdT capacitor | IN: "higher than 0.1 μF" when the supply is more than a few inches away (§11, p. 38), which a USB cable is; 0.001–0.1 µF "where acceptable" (§10.2.2.7, p. 31) and for hot-plug damping, sized with Eq. 37 (§11.1, p. 38); "0.1-uF or greater" (§12.1, p. 40). dVdT ≤ 470 nF (p. 5) | **Picks [Task 7a-2 fix round 1], approved [user, 2026-12-06: C39 D9 (a), C49 short list]:** IN at the connector: **TDK CGA6M1X8R1E685K200AC 6.8 µF** 25 V X8R 1210 (C39; catalog p. 15), LCSC C3837954, 0 stock. 5.73 µF at 5 V and 4.24 µF at 18 V, both at 125 °C (TDK served curves, 12.5 V temperature curve), against the 5.44 µF R10 floor; at most 7.6 µF at +10 %, inside USB's 10 µF. The 10 µF CGA6P1X8R1E106K250AC (Task 7a-2's pick, now the fallback) can reach 11.1 µF. dVdT: **Murata GCJ188R91H103KA01D** 10 nF X8R 50 V (C49), same GCJ series as the 100 nF, −55…+150 °C, AEC-Q200 test spec (Murata sheet p. 1–2), LCSC C7197744, only 10 in stock on 2026-12-06. It replaces GCM188R91H103KA37D, so no third class II series is needed. Fallback: TDK CGA3E2X8R1H103K080AA (catalog p. 14; LCSC C5573469, 0 stock). **OVP-pin filter capacitor [Final review fix, 2026-12-06], approved [user, 2026-12-06] as a non-LCSC exception (C50): TDK CGA3E2NP01H222J080AA**, 2.2 nF ±5 % C0G/NP0 50 V 0603 (catalog p. 12), the NP0 series of C32–C36; −55…+150 °C, so it meets R12, and class I, so R10 loses nothing to bias. 2.09 nF at tolerance still removes the hot-plug overshoot in every simulated corner (USB-C §5.3 item 4, lockout measure 2). Not found at LCSC; DigiKey 32,570 (2026-12-06) |

**Regulator-zone temperature (an owner item; these are limits, not predictions):**
- Task 2's figures (power-path doc §3.7 item 4) are limits on the board temperature next to the regulator:
  - **≤ 157 °C** keeps the regulator's junction ≤ 165 °C;
  - **≤ 142 °C** keeps it ≤ 150 °C.
- **Predicted board temperature next to the regulator [inferred]:** ≈ 138–157 °C at the stacked corner. That is
  Task 2's regulator Tj of 146–153 °C plus board rise, less ΨJB × 0.29 W (≈ 7–8 °C). The top exceeds 150 °C ratings.
- **With 150 °C passives beside the regulator, the board-temperature limit at the regulator tightens from 157 °C to
  ≤ 150 °C.** The oven soak (power-path doc §3.7 item 5) must confirm it.
- The X8R 100 nF reaches its 80 nF floor at ≈ 147 °C, so in the regulator zone it needs either a ≤ 147 °C board
  limit or a step-up.

## 7. Near-misses and rejected candidates

| Part | Why not |
|---|---|
| Round 1 Murata GCM X7R: GCM188R71H104KA57D, GCM21BR71H105KA03L, GCM32ER71E106KA57L | Rated +125 °C only; fails R12. LCSC stock was good (312,350 / 76,875 / 3,180) |
| Round 1 Murata GCM C0G: GCM1885C1H221JA16D, GCM1555C1H8R2BA16D, GCM1555C1H5R0CA16D | +125 °C only; fails R12 |
| Round 1 bead BLM18KG601SH1D | +125 °C only; fails R12. Replaced by BLM18KN601EH1D (same impedance and DCR, 175 °C) |
| TDK CGA5L3X8R1H105K160AB (1206, 1 µF 50 V X8R) | Same verdict as the 0805 16 V part; larger |
| TDK CGA3E2X8R1E104K080AA (0603, 100 nF 25 V X8R) | More bias loss than the 50 V part at the same size |
| TDK 1 µF X8R at B7/B9/B10 | Passes at 143 °C (0.817 µF), fails at 150 °C (0.783 µF). R13 steps these rows to 2.2 µF |
| 4.7 µF X8R (e.g. CGA6P3X8R1E475K250AB) | 4.7 × 0.9 × 0.85 = 3.6 µF before bias, against ≥ 3.8 µF. Supports the 10 µF consolidation |
| Murata GCM188L81H104KA57D; TDK CGA6P1X8L1C226M250AC (X8L) | X8L is +15/−40 % to 150 °C, outside the dielectric list |
| Murata GCM1885G1H221JA16D (0603, 220 pF X8G) | "Not For New Designs" at DigiKey (search snippet). The 0402 GCM1555G1H221JA16D is stocked (C1517776, 9,150), but it is 0402 and a second series |
| ESR10EZPF2R70 (C510101) | 0 stock; 28.5 mV drop |
| TDK TFM252012ALVA2R2MTAA (C2047711) | Same ratings as the pick; 0 stock |
| Panasonic ERJ-P06F5101V (CC resistor second source) | 0 stock at LCSC |

## 8. Concerns and owner items

1. ~~**Owner to-do: download the TDK per-part PDFs.**~~ **Done [to-do 2, 2026-12-11].**
   - ~~For each TDK code (§2 and the HSE option), use the product page's "Save Page as PDF" or the graph panels' PDF
     export at `product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=<code>`.~~
   - ~~TDK refuses automated requests (403).~~ These manufacturer files carry the curves R13 relies on.
   - ~~Once saved, they replace the catalog citation and Appendix A for that code.~~
   - **What was saved:** the "Save Page as PDF" sheet of each of the ten TDK capacitor codes on the BOM, over that code's
     file in `datasheets/` (§9). The pages opened in a browser session. A curl request got 403 the same day (footprint
     doc §9).
     **[crystal change, 2026-12-11]:** the sheet of CGA3E2NP01H030C080AA, saved the same way, took the place of the sheet
     of CGA3E2NP01H050C080AA.
   - **What a sheet holds:** the code's ratings on page 1, and the "Characteristic Graphs" as pictures of 870 × 681
     pixels, with no numbers for the points. So Appendix A keeps the points, and TDK's CSV export of the curves is saved
     beside the screenshots (Appendix A.4).
   - **Appendix A checked against the CSV export, 2026-12-11:** all 148 points of A.1 agree to the four decimals printed.
     These figures come out the same from the CSV files: the ESR rows of A.2, the bias factors and effective values of
     §2's TDK rows, the 0.04 °C ripple rise of §2.1, the C38 figures of §6, and the C39 figures of the USB-C doc §5.3.
   - **Catalog citations stay.** They point at the one kept copy, `TDK-CGA-high-temperature-catalog_20190401.pdf`.
2. **Sourcing (decided).** No 150 °C TDK MLCC here has LCSC stock, so they go through PCBWay. The 21-off 100 nF is the Murata
   GCJ188R91H104KA01D (C437421, 47,860 at LCSC), chosen [user, 2026-12-06] as a second class II series.
3. **The TDK X8R 100 nF has 3 % margin at the top of the MCU zone** (143 °C) and reaches the floor at ≈ 147 °C. The chosen Murata
   GCJ reads 82.0 nF at 143 °C and reaches the floor at ≈ 149.8 °C. Do not place either beside the regulator without the
   regulator-zone figure (§6).
4. **The HSE load capacitor is decided [user, 2026-12-06]:** TDK 8 pF, B14 relaxed to ±0.5 pF (§2.2). The options were:
   - TDK 8 pF: ±0.5 pF, which needs B14 relaxed (taken);
   - Murata X8G 8.2 pF: ±0.1 pF, but no stock seen, 0402, and a second series (not taken);
   - the 125 °C options fail R12.
   - Crystal start values also depart from the committed Cs = 5 pF.
5. ~~**Owner to-do: SMPS inductor hot Isat is unpublished.** Request TDK's derating for TFM252012ALMA2R2MTAA, or measure on the
   bench.~~
   **Passes on TDK's published curves [to-do 3, 2026-12-11].**
   - **What TDK publishes:** the product page for TFM252012ALMA2R2MTAA has a "DC Bias Characteristic" graph. Its
     GRAPH SETTINGS offer four ambient temperatures: −55, 20, 110 and 150 °C. The page's "Download data as CSV" gave
     the four curves (Appendix A.4). The page opened in a browser session on 2026-12-11. The review of 2026-12-05 read
     the default curve only.
   - **The figures:** §3, fourth table row. The lowest hot figure is 2.46 A at 150 °C, against the 1.7 A that B4 needs.
   - **Limits:** TDK marks the graphs "for reference only" and does not guarantee them. This record reads them as
     typical curves, because the 20 °C curve agrees with TDK's typical rating of 3.3 A and not with the guaranteed
     2.8 A [inferred]. Each hot curve has four points. TDK's sheet still says "Please contact us" for the derating of the rated current above 85 °C (p. 1). The
     sheet defines that current as the smaller of Isat (inductance change) and Itemp (40 °C of self-heating). The
     curves answer for Isat. For Itemp, the part heats by about 1 °C at the module's 0.43 A (§3).
   - **Other parts, searched 2026-12-11:** no other maker's sheet for a 2.2 µH part of this size prints a saturation
     current or an inductance-against-current curve above room temperature. Read: Vishay IHLP-1008ABEZ-5A ("All test
     data is referenced to 25 °C ambient", document 34609 p. 1), Bourns SRP2512TMA and SRP2510TMA, Abracon
     AOTA-B252012Q, Samsung CIGB252012AG and Murata DFE2HCAH [the search's reading of each maker's PDF. The Vishay
     sheet was read again for this entry]. So the TDK part stays.
6. **Regulator zone:** with 150 °C passives there, the board-temperature limit at the regulator tightens from 157 °C
   to ≤ 150 °C (§6). TI's COUT is X8L: **accepted [user, 2026-12-06], with the soak check** that the board next to the regulator
   stays ≤ 150 °C.
7. **CC resistors:** the 24 V fault case fails above ≈ 131 °C local, which the USB-C end can reach at the 1.2 A corner.
   An 18 V ceiling holds to ≈ 141 °C. **The owner chose 18 V [user, 2026-12-06, D3]** (USB-C doc §0).
8. **The LSE crystal** (ABS07AIG, +125 °C) sits in the 133–143 °C MCU zone. It is outside this task. **Decided [user, 2026-12-06, D5]:** documented exception (footprint doc §5, §9).
   **[crystal change, 2026-12-11]:** Y2 is now the Micro Crystal CM7V-T1A, also +125 °C, with 3 pF load capacitors (§2.2).
9. **The 10 µF consolidation departs from the committed B1/B3/B10 values.** **Approved [user, 2026-12-06].**
10. **ESR10 evidence:** the AEC-Q200 wording is on ROHM's page only. 5101, 47R0 and 1003 have no known LCSC code; LCSC is not checked (search blocks automated lookup), 2026-12-06.
    **Sourcing checked for every resistor code without an LCSC code [Final review fix, 2026-12-06]** (LCSC product API, DigiKey
    product pages; Mouser timed out, Future Electronics and Octopart refused automated requests):
    - stocked at DigiKey: ESR10EZPF47R0 (R1) 9,966; ESR10EZPF1003 (R2, R13, R15) 81,611; ESR10EZPF5101 (R7, R8) 7,899;
    - **no stocked source (the first codes, now replaced):** ESR10EZPF1133 / 2492 / 1692 / 3003 (R9–R12, the regulator's feedback,
      mode and EN resistors) and ESR10EZPF4222 (R18; LCSC C2107614, 0): DigiKey Active but "not normally stocked", 8-week lead. ESR10EZPD4992 / 1022 (R16, R17):
      "not kept in stock", 9 weeks. ROHM's SDR10 anti-surge series does not help: its sheet says "E96: Build to order".
    - **Chosen [user, 2026-12-06, resistors (a)]: Vishay CRCW0805 e3 (…FKEA)** for R9–R12 and R18, AEC-Q200, −55…+155 °C, ±1 %,
      ±100 ppm/K, 0805 (Vishay document 20035; committed sheet `CRCW0805113KFKEA_C4317507.pdf`, revision 05-Aug-2022). Per code,
      2026-12-06: CRCW0805113KFKEA LCSC C4317507, 6,550, and DigiKey 16,816; CRCW080524K9FKEA LCSC not checked, DigiKey stock not
      shown (the LCSC listing C1511851, 50, is the commodity line …FKEAC, not AEC-Q200, so R10 has no confirmed stocked source);
      CRCW080516K9FKEA DigiKey 20,366; CRCW0805300KFKEA DigiKey 42,742; CRCW080542K2FKEA DigiKey 9,749 (the last three: LCSC not
      checked). The standard-rating checks are in §5.
    - **It does not replace the whole ESR10 set**, so the owner granted the exception to the one-series rule. At CRCW0805's
      standard 0.125 W (P70, derated to 0 at 155 °C) R7/R8, which need 64 mW at an 18 V fault at a local 126–136 °C (§5), would
      fail everywhere in that range (27.9 mW at 136 °C; 64 mW holds only to about 111 °C), and R1's 13.6 mW would hold only to
      about 146 °C (7.35 mW at 150 °C). [Task 7c correction:
      this item first used a 0.25 W rating, which is not the committed sheet's standard 0805 rating.] R16/R17 need better than
      1 %, so they are ERA-6AEB (decision D8). The full per-row sourcing list is in footprint doc §9.
11. **The B9 VBAT diode had no task.** Its default is approved in the blocks doc §6.1 [user, 2026-12-06]. Task 7a picked Nexperia BAS116,215, approved [user, 2026-12-06, short list] (blocks doc B9).
12. **Owner to-do: the Molex rating query** (+85 or +105 °C for the 201267-0005; USB-C doc §0, §7 item 4). It does not change any passive.

### 8.1 Blocks-doc edits

**Done, as the rulings allowed:**
- **B4:** the hot-saturation criterion.
- **B7:** the drop figure, the reason for the damper, and the capacitor value, now 2.2 µF throughout the row.

**Owner accepted 2026-12-06; the blocks doc carries these edits (status in the blocks doc):**

| Row | Edit |
|---|---|
| B1 | 4.7 µF bulk → 10 µF |
| B3 | 10 µF + 4.7 µF → 10 µF + 10 µF |
| B7 | Add the 2.0 Ω damper to the circuit column; bead DC rating "at 125 °C" → "at the zone temperature" |
| B9 | 1 µF → 2.2 µF |
| B10 | 4.7 µF → 10 µF; 1 µF → 2.2 µF |
| B14 | ±0.25 pF → ±0.5 pF (the TDK HSE option is chosen); start value per §2.2 |
| B15 | Start value 4 pF → 5 pF |
| All capacitor rows | Add "rated ≥ 150 °C in the MCU and regulator zones (R12)" |

## 9. Datasheets

**Task 4 files in `modules/mcu-stm32h725/v0.0.1/datasheets/` (chosen parts only; the Murata GCJ sheet added 2026-12-06):**

| File | Content | Covers |
|---|---|---|
| `CGA…` files, one per CGA part on the BOM (`<part>_<LCSC code>.pdf`, or `<part>.pdf` with no LCSC code) [to-do 2, 2026-12-11] | TDK's per-part sheet: the product page of that code, saved with the page's "Save Page as PDF" on 2026-12-11 (PDF title "TDK products detailed information PDF."). 3 pages, 5 for CGA3E2NP01H222J080AA: the ratings, the characteristic graphs as pictures, the land pattern. Unmodified | The ten TDK capacitor codes on the BOM, one file each |
| `TDK-CGA-high-temperature-catalog_20190401.pdf` (until 2026-12-11 it was stored once per CGA part [user, 2026-12-06]) | TDK catalog "Multilayer Ceramic Chip Capacitors, Automotive grade, high temperature application, CGA series", April 2019, 16 pp, as hosted by LCSC (the `pdfUrl` for C2167197, C2168274 and C2168004). Unmodified | All TDK capacitors: CGA3E3X8R1H104K080AB, CGA5L3X8R1E225K160AB, CGA4J3X8R1C105K125AB, CGA6P3X8R1C106K250AB, CGA6P1X8R1E106K250AC, CGA6M1X8R1E685K200AC (p. 15); CGA6P1X8L1C226M250AC (p. 16); CGA3E2NP01H221J080AA, CGA3E2NP01H222J080AA (p. 12); ~~CGA3E2NP01H050C080AA~~ CGA3E2NP01H030C080AA [crystal change, 2026-12-11], CGA3E2NP01H080D080AA (p. 11) [Final review fix, 2026-12-06: five codes added] |
| `GCJ188R91H104KA01D_C437421.pdf` | Murata soft-termination MLCC reference sheet GCJ188R91H104KA01-02B, 30 pp, catalog data as of Apr. 4 2026. It names the base code GCJ188R91H104KA01, without the packaging letter D. Unmodified, from LCSC C437421 | All 27 × 100 nF on the BOM: §2's 21 and C40–C45 (§6) [Final review fix, 2026-12-06: was "the 21"] |
| `BLM18KN601EH1D_C3717051.pdf` | Murata BLM18KN_EH AEC-Q200 reference spec JENF243A_9160C-01, 11 pp. Unmodified | VDDA bead |
| `TFM252012ALMA2R2MTAA_C404804.pdf` | TDK TFM-ALMA series sheet (via LCSC) | SMPS inductor |
| `ESR10EZPF1002_C510098.pdf` | ROHM ESR10 EZP series datasheet, Rev. ESR10-IA-012E | All ESR10 codes |
| `CRCW0805113KFKEA_C4317507.pdf` | Vishay D/CRCW e3 series datasheet, document 20035, revision 05-Aug-2022, 10 pp, as LCSC serves it for C4317507. Unmodified [Task 7c, 2026-12-06] | All CRCW0805 e3 codes: R9–R12, R18 |
| `ERA-6AEB5362V.pdf`, `ERA-6AEB1022V_C4131009.pdf` (copies of the sheet committed in Task 7a-2 as ERA-6AEB4992V_C491148.pdf) [user, 2026-12-06] | Panasonic ERA series sheet, as LCSC serves it for C491148 | ERA-6AEB5362V, ERA-6AEB1022V (R16, R17) |

**Checks:**
- All seven start with `%PDF`.
- `pdftotext -l 2` finds the exact code for the bead and the inductor. The ROHM sheet finds the series name "ESR10
  EZP".
- The Vishay CRCW sheet [Task 7c, 2026-12-06]: 10 pages; `pdftotext -l 2` finds the series name "CRCW0805", "AEC-Q200", document
  number 20035 and revision 05-Aug-2022, not the exact code (the codes are built from the sheet's part-numbering key).
- The ten TDK per-part sheets [to-do 2, 2026-12-11]: each starts with `%PDF`. `pdftotext -l 2` finds the exact code in
  each, and no sheet names another of the ten codes.
- In the TDK catalog the codes appear in the range tables (pp. 11, 12, 15, 16), not in the first two pages. All eleven
  exact TDK codes on the BOM or in this doc are present (checked 2026-12-06 with `pdftotext`, page by page).

**Now committed:** `GCJ188R91H104KA01D_C437421.pdf`, once an alternative and now a chosen part (2026-12-06). See the table above.

**Not committed (the session scratchpad held them; it is not durable):**
- **Alternative:** `GCM1555G1H8R2BA16D_Murata.pdf` (Murata X8G 8.2 pF, the HSE option the owner did not take). Download it again
  unmodified into `datasheets/` only if the owner reverses that choice.
- **Agent-assembled composites from round 1:** discarded. They did not conform to spec Part 2 §4 and are
  superseded by Appendix A.
- **Round 1 125 °C sheets:** superseded by the 150 °C picks (ruling R12).

## Appendix A. Research data (transcribed)

**These are transcriptions, not datasheets.**
- **TDK data:** transcribed from TDK's web tool (the "Characteristic Graph" panels of product.tdk.com), read on
  2026-12-05. TDK states: "This data is for reference only and does not guarantee product characteristics."
- **Murata data:** transcribed from Murata's product pages (pim.murata.com), read on 2026-12-05.
- **Values:** numbers are C divided by nominal, as served to the page.
- **Screenshots:** in `mcu-passives-research/`.
- **CSV export [to-do 2, 2026-12-11]:** TDK's own "Download data as CSV" files for the same curves are in
  `mcu-passives-research/` (A.4). All 148 points of A.1 agree with them to the four decimals printed here.

### A.1 TDK DC-bias (25 °C) and temperature curves

**CGA3E3X8R1H104K080AB (100 nF)**, C divided by nominal (the 0 V, 25 °C value):

| DC bias (V) | 0 | 1.25 | 2 | 2.5 | 3.15 | 4 | 5 | 6.3 | 8 | 10 | 12.5 | 16 | 25 | 35 | 50 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal | 1.0000 | 1.0145 | 1.0194 | 1.0204 | 1.0207 | 1.0201 | 1.0178 | 1.0138 | 1.0063 | 0.9945 | 0.9762 | 0.9461 | 0.8551 | 0.7322 | 0.5671 |

| Temperature (°C) | -55 | -25 | -10 | 10 | 20 | 25 | 40 | 60 | 85 | 105 | 125 | 150 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal at 0 V | 0.9139 | 0.9601 | 0.9751 | 0.9906 | 0.9978 | 1.0000 | 1.0109 | 1.0159 | 1.0096 | 1.0112 | 1.0134 | 0.8530 |
| C / nominal at 25 V | 0.7900 | 0.8257 | 0.8366 | 0.8488 | 0.8546 | 0.8571 | 0.8599 | 0.8536 | 0.8376 | 0.8227 | 0.7940 | 0.6955 |

**CGA5L3X8R1E225K160AB (2.2 µF)**, C divided by nominal (the 0 V, 25 °C value):

| DC bias (V) | 0 | 1.25 | 2 | 2.5 | 3.15 | 4 | 5 | 6.3 | 8 | 10 | 12.5 | 16 | 25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal | 1.0000 | 1.0157 | 1.0192 | 1.0190 | 1.0178 | 1.0146 | 1.0090 | 1.0000 | 0.9846 | 0.9616 | 0.9278 | 0.8744 | 0.7282 |

| Temperature (°C) | -55 | -25 | -10 | 10 | 20 | 25 | 40 | 60 | 85 | 105 | 125 | 150 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal at 0 V | 0.9048 | 0.9530 | 0.9708 | 0.9875 | 0.9961 | 1.0000 | 1.0103 | 1.0156 | 1.0091 | 1.0090 | 1.0098 | 0.8503 |
| C / nominal at 12.5 V | 0.8471 | 0.8885 | 0.9019 | 0.9166 | 0.9234 | 0.9260 | 0.9305 | 0.9279 | 0.9150 | 0.9039 | 0.8772 | 0.7481 |

**CGA4J3X8R1C105K125AB (1 µF)**, C divided by nominal (the 0 V, 25 °C value):

| DC bias (V) | 0 | 1.25 | 2 | 2.5 | 3.15 | 4 | 5 | 6.3 | 8 | 10 | 12.5 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal | 1.0000 | 1.0106 | 1.0107 | 1.0079 | 1.0031 | 0.9937 | 0.9805 | 0.9604 | 0.9283 | 0.8840 | 0.8232 | 0.7349 |

| Temperature (°C) | -55 | -25 | -10 | 10 | 20 | 25 | 40 | 60 | 85 | 105 | 125 | 150 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal at 0 V | 0.8901 | 0.9491 | 0.9718 | 0.9861 | 0.9949 | 1.0000 | 1.0082 | 1.0139 | 1.0072 | 1.0064 | 1.0058 | 0.8682 |
| C / nominal at 8 V | 0.8460 | 0.8972 | 0.9119 | 0.9274 | 0.9322 | 0.9371 | 0.9385 | 0.9366 | 0.9251 | 0.9241 | 0.9026 | 0.7736 |

**CGA6P3X8R1C106K250AB (10 µF)**, C divided by nominal (the 0 V, 25 °C value):

| DC bias (V) | 0 | 1.25 | 2 | 2.5 | 3.15 | 4 | 5 | 6.3 | 8 | 10 | 12.5 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal | 1.0000 | 1.0102 | 1.0108 | 1.0090 | 1.0055 | 0.9982 | 0.9867 | 0.9681 | 0.9387 | 0.8982 | 0.8421 | 0.7585 |

| Temperature (°C) | -55 | -25 | -10 | 10 | 20 | 25 | 40 | 60 | 85 | 105 | 125 | 150 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C / nominal at 0 V | 0.9018 | 0.9465 | 0.9668 | 0.9849 | 0.9945 | 1.0000 | 1.0083 | 1.0131 | 1.0062 | 1.0053 | 1.0049 | 0.8580 |
| C / nominal at 8 V | 0.8711 | 0.9165 | 0.9317 | 0.9479 | 0.9552 | 0.9584 | 0.9643 | 0.9640 | 0.9540 | 0.9451 | 0.9219 | 0.7820 |

### A.2 TDK ESR at 25 °C, 0 V (read off the served curve; 480 points per curve)

| Part | 1 MHz | 2.16 MHz | 2.4 MHz | 2.64 MHz | 3.0 MHz | Highest sampled point, 2.16–2.64 MHz |
|---|---|---|---|---|---|---|
| CGA6P3X8R1C106K250AB | 1.8 mΩ | 3.5 mΩ | 4.3 mΩ | 6.8 mΩ | 12.1 mΩ | 6.3 mΩ |
| CGA5L3X8R1E225K160AB | 4.1 mΩ | 4.3 mΩ | 4.4 mΩ | 4.5 mΩ | 4.7 mΩ | 4.7 mΩ |
| CGA4J3X8R1C105K125AB | 5.8 mΩ | 5.1 mΩ | 5.0 mΩ | 5.0 mΩ | 5.1 mΩ | 5.1 mΩ |
| CGA3E3X8R1H104K080AB | 39.5 mΩ | 27.2 mΩ | 26.0 mΩ | 25.2 mΩ | 24.3 mΩ | 27.2 mΩ |

### A.3 Murata and TDK inductor points quoted in this doc

| Part | Source page (read 2026-12-05) | Points used |
|---|---|---|
| Murata GCJ188R91H104KA01D | Murata product page, "C-DC bias" (25 °C, 1 Vrms) and "C-Temp." graphs, converted from the vector path (≥ 200 points) | Bias factor 0.998 at 3.3 V, 1.007 at 1.4 V. Temperature change −5.6 % at 125 °C, −6.5 % at 132 °C, −6.6 % at 133 °C, −8.7 % at 143 °C, −11.0 % at 150 °C |
| Murata BLM18KN601EH1D | Murata product page, frequency characteristic (\|Z\|, R, X) | \|Z\| ≈ 23 Ω at 1 MHz; \|Z\| ≈ 54 Ω at 2.4 MHz (R ≈ 10 Ω, X ≈ 53 Ω, so L ≈ 3.6 µH); \|Z\| ≈ 621 Ω at 100 MHz |
| TDK TFM252012ALMA2R2MTAA | TDK product page, inductance against DC current (25 °C, five points) | 2.09 µH at 1 A; ≈ 1.93 µH at 1.7 A, interpolated between points. AC resistance ≈ 1.3 Ω at 2.4 MHz |
| TDK TFM252012ALMA2R2MTAA, four temperatures [to-do 3, 2026-12-11] | TDK product page (read 2026-12-11), "DC Bias Characteristic" at "Amb. Temp." −55 / 20 / 110 / 150 °C, CSV export (A.4). The 20 °C curve is the one that the row above calls 25 °C | At 0, 1, 2, 3 and 4 A. −55 °C: 2.010, 1.950, 1.800, 1.600, 1.370 µH. 20 °C: 2.180, 2.088, 1.857, 1.576, 1.290 µH. 110 °C: 2.314, 2.156, 1.838, 1.499 µH, no 4 A point. 150 °C: 2.345, 2.163, 1.809, 1.443 µH, no 4 A point |

### A.4 Screenshots and CSV files

In `docs/superpowers/specs/mcu-passives-research/`. The screenshots are cropped from the product pages on 2026-12-05.
The CSV files are TDK's export from the same pages, saved 2026-12-11 [to-do 2]:

| File | Content |
|---|---|
| `CGA3E3X8R1H104K080AB-tdk-graphs.png` | TDK Characteristic Graph panels: impedance, ESR, capacitance, DC bias, temperature, ripple temperature rise |
| `CGA5L3X8R1E225K160AB-tdk-graphs.png` | same, 2.2 µF |
| `CGA4J3X8R1C105K125AB-tdk-graphs.png` | same, 1 µF |
| `CGA6P3X8R1C106K250AB-tdk-graphs.png` | same, 10 µF |
| `GCJ188R91H104KA01D-murata-curves.png` | Murata C-DC bias, C-AC voltage, C-Temp. and temperature-rise graphs |
| `BLM18KN601EH1D-murata-impedance.png` | Murata \|Z\|, R and X against frequency |
| `<part>-tdk-dc-bias.csv`, `<part>-tdk-temperature.csv` | TDK's CSV export of the DC-bias curve and of the two temperature curves (no bias, and one bias voltage). For the four parts of A.1, and for CGA6P1X8R1E106K250AC (C38), CGA6M1X8R1E685K200AC (C39) and CGA6P1X8L1C226M250AC (C37) |
| `<part>-tdk-esr.csv` | TDK's CSV export of the ESR curve, 480 points. For the four parts of A.2 |
| `CGA6P3X8R1C106K250AB-tdk-ripple.csv` | TDK's CSV export of the ripple temperature rise at 100 kHz, 500 kHz and 1 MHz (§2.1) |
| `TFM252012ALMA2R2MTAA-tdk-dc-bias-at-<temperature>.csv`, `TFM252012ALMA2R2MTAA-tdk-temperature-rise.csv` | TDK's CSV export for the SMPS inductor: inductance against DC current at −55, 20, 110 and 150 °C ambient, and the temperature rise against DC current at 20 °C [to-do 3, 2026-12-11] (§3, §8 item 5) |
