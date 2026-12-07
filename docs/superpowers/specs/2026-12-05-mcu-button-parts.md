# mcu-stm32h725: RESET and BOOT0 button parts (2026-12-05)

Research record for plan Task 5.

**Decided [user, 2026-12-06]: the C&K KSC623J LFG (LCSC C386734) is chosen** for both buttons. The research and the alternatives below stay as the
record. The missing AEC-Q200 rating is a documented exception (footprint doc §9). The external NRST pull-up of §8 follows from this choice.
One part serves both buttons (footprint doc §3: top side, beside the MCU, near the USB-C end, flat bottom).

## Result in four lines

1. **No tactile switch with AEC-Q200 on its exact orderable code was found.** The global constraint
   ("AEC-Q200 on the exact code") cannot be met by any candidate. No sheet for the parts below says
   "AEC" or "Q200" (searched the text of each PDF), and a web search for an AEC-Q200 tactile switch returned
   only unrelated passives. The C&K PTS815 sheet (opened) says "Commercial grade" and −20…+70 °C. The
   PTS variants the brief calls "AEC-Q200" were **not found**: PTS810, PTS820 and PTS830 are 85 °C
   in a mid-2016 guide, and no newer PTS sheet was opened. Details in §3.
2. **+125 °C is the filter that removes almost everything.** In the listings and sheets read, Alps Alpine,
   Panasonic, Omron, E-Switch, TE and Würth all stop at +70…+90 °C (Alps from its own catalogue page; the
   others from LCSC listing fields or search summaries, see §5). Only **C&K gold-contact parts** and the **RAFI MICON 5** family reach +125 °C
   with −40 °C at the cold end, so no cold-end relaxation is needed.
3. **Chosen [user, 2026-12-06]: C&K KSC623J LFG** (LCSC C386734). Its 7.7 mm actuator is the only one that a fingertip
   can reach beside 8.5 mm sockets. Runner-up: **RAFI 1.14.005.101/0000** (LCSC C29288628), better contact
   rating and life, 3.85 mm actuator (needs a fingernail or a probe).
4. **Stock:** the top pick has **0 at LCSC** and 14,901 at DigiKey UK (15-week lead). Flagged in §4.

## 1. Rules applied

| Rule | Source |
|---|---|
| Ta −40…+125 °C; the hot end is never relaxed; the cold end may relax only if no −40 °C part exists | `spec/README.md` Part 1 §4 ("every module must be rated for -40C to 125C"); the plan's rule for this module adds that only non-critical mechanical parts may relax the cold end |
| AEC-Q200 on the exact orderable code | the plan's rule for this module: AEC-Q100 for ICs, AEC-Q101 for discretes, AEC-Q200 for passives, on the exact orderable code, not just the series (`spec/README.md` Part 1 §4, robust by default) |
| SMT on top, nothing through to the bottom | task brief, footprint doc §1 |
| Hand-reworkable footprint (visible leads or pads) | the plan's rule for this module: prefer packages a person can hand-rework; a leadless part needs a stated reason (`spec/README.md` Part 1 §2, right to repair) |
| LCSC preferred; off-LCSC allowed but flagged | the plan's rule for this module: LCSC is preferred; a part not on LCSC is allowed, because the module is assembled at PCBWay, but it must be flagged to the owner |
| Size about 6 × 6 mm or smaller | task brief |

## 2. Finger-reach geometry (computed here, not measured)

Inputs: inner-row female sockets centred at 24.13 mm from the module centre line; socket body 2.54 mm wide, so
the socket face is at 22.86 mm. Socket height about 8.5 mm (owner). Buttons centred at x = −8.5 and −16.5 mm.

- **Inner button (x = −8.5):** the gap to the socket face is 11.2–13.0 mm for every candidate. Any part is
  reachable.
- **Outer button (x = −16.5): the tight one.** The gap to the socket face is **3.2–5.0 mm** (table below),
  a corridor 3–5 mm wide between a button and an 8.5 mm wall.
- "Depth below socket tops" = 8.5 mm − actuator height. A fingertip rests on the socket tops and can dip
  perhaps 1–2 mm into a corridor this narrow. This dip figure is **Claude's estimate, not a measurement**. The
  printed fit-test model could settle it: print a 7.7 mm and a 3.85 mm post at the button positions.

| Part | Actuator height | Depth below socket tops | Gap at x = −16.5 | Reach (estimate) |
|---|---|---|---|---|
| C&K KSC6 (KSC623J) | 7.7 mm | 0.8 mm | 3.3 mm | **fingertip** |
| C&K KSC4 / KSC8 (not stocked, see §4) | 5.2 / 4.9 mm | 3.3 / 3.6 mm | 3.3 mm | fingernail or tool |
| RAFI MICON 5 S | 3.85 mm | 4.65 mm | 3.2 mm (6.4 across x) or 3.8 mm (5.1 across x) | fingernail or tool |
| C&K KSC3 (KSC323J) | 3.5 mm | 5.0 mm | 3.3 mm | tool |
| C&K KSR2 | 2.5 mm | 6.0 mm | 3.4–4.5 mm | tool |
| C&K KMR2 | 1.9 mm | 6.6 mm | 4.3–5.0 mm | probe only |

The brief says "a finger or a probe must reach them", so a tool-reachable part passes the letter of the brief.
The 7.7 mm stem is the only one that also passes for a bare finger.

**Placement conflict to settle in layout (applies to the top pick).** The two buttons sit 8.0 mm apart.
KSC bodies are 6.2 mm wide, which leaves 1.8 mm between them. The J-bend land pattern is 8.6 mm long
(KSC datasheet PDF page 2), so **its long axis must run along y**, not x, or the two footprints overlap.
RAFI's land pattern is 7.4 × 5.63 mm and fits either way (7.4 < 8.0). The fit-test model uses a 6 mm
outline; 6.2 mm is 0.2 mm larger.

## 3. Qualification: what each maker actually says

| Part | What the document says | Where |
|---|---|---|
| C&K KSC | "Typical Applications • **Automotive**". Also, verbatim: "This datasheet does not provide enough information for applications that require a certain level of quality or safety such as automotive, medical systems, or safety equipement. Please contact customer service for the contractual specification package." No "AEC" or "Q200" anywhere (searched the text of the PDF). | KSC datasheet PDF p.1 |
| C&K KMR, KSR | Same "Typical Applications • Automotive" list; no "AEC" or "Q200" (searched). | KMR/KSR sheets p.1 |
| RAFI MICON 5 S | **No qualification statement.** The data sheet lists "IMDS entry" and protection class "IP67 (IP6K7)" per ISO 20653. Neither is an AEC-Q200 claim. (The RAFI brochure's "ideal for automotive applications" line is about the RACON ST series, not MICON 5 S.) | RAFI datasheet PDF p.1; brochure |
| C&K PTS815 | Opened: Typical Applications "IoT devices, Home Automation, Remote Controls"; "Commercial grade"; OPERATING TEMPERATURE −20…+70 °C. No "AEC" or "Q200". | `PTS815SJG250SMTRLFS_C411883.pdf` PDF p.1 (scratchpad) |
| Alps Alpine SKRP | Page marks "Automotive use ●" and says "satisfies the needs in automotive applications", but the operating range is −40…+90 °C and note 1 says "The automotive operating temperature range to be individually discussed upon request." No AEC wording in the page. | Alps catalogue pp. 170 and 208 (PDF pp. 3, 1) |

**Consequence for the owner:** pick on the other criteria and treat qualification as a gap to disclose, or ask
Littelfuse (C&K) and RAFI for written qualification data on the exact code. Alps said they discuss an
automotive range on request; their sheet's own range is +90 °C, so it stays a near-miss unless they commit
to +125 °C in writing.

## 4. Ranked candidates

Provenance tags: **[PDF p.N]** = read in the datasheet file named in §6; **[LCSC API]** = LCSC product-detail
JSON or the JLCPCB parts API, read 2026-12-05; **[DigiKey UK/IE/HK/US]** = regional DigiKey page read by page
fetch 2026-12-05; **not checked** = not looked at.

| # | Part (exact code) | Temp range | Life | Force | Size, actuator height | Seal | Footprint | Stock seen |
|---|---|---|---|---|---|---|---|---|
| **1 [user, 2026-12-06]** | **C&K KSC623J LFG**, gold, J-bend, hard actuator | −40…+125 °C gold [PDF p.1]; DigiKey UK lists the same [DigiKey UK] | 300,000 [PDF p.11] | 1.7 ± 0.5 N [PDF p.11]; 170 gf [DigiKey UK] | 6.2 × 6.2 mm; **7.7 mm** [PDF p.11] | IP67 [PDF p.1] | 4 J-bend pads, 8.6 mm overall, pad rows 4 mm apart, pads about 1 mm high [PDF p.2, read from the drawing]; land pattern 1.2 mm longer than the body at each end, so an iron reaches the pads | **LCSC C386734: 0** (price list from $0.45) [LCSC API]. DigiKey UK **14,901**, 15 weeks, £0.93 at 1 [DigiKey UK] |
| 2 | **RAFI 1.14.005.101/0000** (MICON 5 S, gold, snap-action) | −40…+125 °C; storage −40…+90 °C [PDF p.1] | 1,000,000; B10 1,300,000 [PDF p.1] | "Operating force, min. 2.5 ± 0.5 N", max 4 N [PDF p.2]; DigiKey lists 408 gf [DigiKey UK] | 6.4 × 5.1 mm; **3.85 ± 0.1 mm** [PDF p.2] | IP67 (IP6K7) front and rear [PDF p.1] | 6 pads at 2.54 mm pitch, 0.55 mm wide; land pattern 7.4 × 5.63 mm, 0.5 mm longer than the body at each end [PDF p.4]; the drawing shows pads only, no holes or pegs [PDF p.4] | **LCSC C29288628: 24** [LCSC API]. DigiKey UK **1,563**, 12 weeks, £1.97 at 1 [DigiKey UK] |
| 3 | RAFI 1.14.105.101/0000 (MICON 5 SL, same body) | −40…+125 °C [`rafi-1141051010000.pdf` p.1] | **10,000,000** [same, p.1] | 2.5 ± 0.5 N, max 4 N | same as #2 | same as #2 | same as #2 | LCSC C24659301: 10 [LCSC API]. DigiKey IE **1,089**, 12 weeks, €2.49 at 1 [DigiKey IE] |
| 4 | C&K KSC323J LFG (KSC3, 3.5 mm) | −40…+125 °C [DigiKey US] | 300,000 [DigiKey US] | 200 gf [DigiKey US] | 6.2 × 6.2 mm; 3.5 mm [DigiKey US] | IP67 | same pads as #1 | LCSC C2798494: **125** [LCSC API]. DigiKey US **70,151**, 15 weeks, $1.04 at 1 [DigiKey US] |
| 5 | C&K KSR223G LFG (KSR2, soft actuator) | −40…+125 °C gold [PDF p.1] | 100,000 [PDF p.1] | 1.9–2.6 N [PDF p.1] | 6 × 3.8 mm; 2.5 mm [LCSC API; PDF p.2 drawing] | IP50 | gull-wing | LCSC C221786: **1,418** [LCSC API]. DigiKey not checked |
| 6 | C&K KMR223G LFG (KMR2) | −40…+125 °C gold [PDF p.1] | 200,000 [PDF p.1] | 2.0 ± 0.5 N [PDF p.1] | 4.2 × 2.8 mm; 1.9 mm [PDF p.2] | IP40 | gull-wing | LCSC C221678: **5,996** [LCSC API]. DigiKey not checked |

Ranking basis, in order: (1) reaches +125 °C with −40 °C (all six do); (2) finger reach at the tight button;
(3) sealing and contact rating (KSC needs an external NRST pull-up, §4 notes; RAFI needs none); (4) stock; (5) life. Qualification is equal (none) for every row.

### Notes on the top two

- **KSC623J LFG.**
  - Contact rating: gold, **maximum 10 mA, minimum current 0.1 mA**, minimum voltage 20 mV [PDF p.1]. The
    KSC footnote offers a 10 µA "ultra low current" version only for KSC2 and KSC4, so KSC6 has none.
    **This pick needs an external NRST pull-up. It is a requirement of the pick, not an option:**
    - **RESET (NRST).** The internal pull-up RPU is 30 / 40 / 50 kΩ min / typ / max at VIN = VSS
      (DS13311 Rev 5 Table 61, p.167; the same figures are in Table 55, p.160). At 3.3 V the pressed switch
      then carries 110 / 82.5 / 66 µA. At 3.135 V (3.3 V −5 %) and RPU = 50 kΩ it carries 63 µA. **The
      internal pull-up alone is below the 0.1 mA minimum at typical and at maximum RPU.**
    - **Fix: add an external pull-up from NRST to 3V3, R ≤ 84 kΩ.** The worst case needs 100 µA with
      RPU = 50 kΩ and VDD = 3.135 V; the internal part gives 63 µA, so the external resistor must add at
      least 37 µA, and 3.135 V / 37 µA = 84 kΩ. **Recommended 10 kΩ (5 %)**: 0.36 mA at the worst corner
      (3.135 V, RPU 50 kΩ, resistor 10.5 kΩ), 0.41 mA nominal, well under the 10 mA maximum. These are Claude's
      calculations, not a maker figure.
    - **Table 61 check, all met:** the table's only requirements are RPU (above), the filtered pulse VF(NRST) at
      most 50 ns and the unfiltered pulse VNF(NRST) at least 350 ns (1.71…3.6 V) or 1000 ns (1.62…3.6 V).
      A 10 kΩ pull-up changes none of these. Figure 27 (p.168) note 2: the level must be able to go below
      VIL(NRST) max. Table 55, p.159, gives VIL max 0.3 VDD = 0.99 V at 3.3 V. The pressed switch pulls NRST to
      about 3.3 V × 0.1 Ω / 8 kΩ, which is well under 1 mV. **Departure from Figure 27:** the figure shows only
      the internal RPU plus the 100 nF capacitor, so the external pull-up is an addition to ST's drawing.
      Table 61 states no NRST output-low current limit; the MCU's reset driver would sink about 3.3 V / (10 kΩ ∥ 40 kΩ)
      = 0.41 mA, which is [inferred], not a datasheet pass.
    - **BOOT0** needs no change: with the circuit-blocks pull-down of 10 kΩ and a 1 kΩ series resistor, a pressed
      button carries 3.3 V / 11 kΩ = 300 µA (above 0.1 mA). For the current rule alone the pull-down limit is 33 kΩ.
    - **Optional (reviewer M4):** NRST's 100 nF capacitor discharges through the pressed contacts with only
      milliohms in the path, a brief current above the 10 mA rating. A 330–390 Ω resistor between the button and
      NRST limits it to about 10 mA and leaves NRST at about 0.15 V (3.3 V × 390 / 8,390) against 0.99 V VIL.
    - **Alternative with no extra part:** the RAFI runner-up rates 10 µA minimum [PDF p.2], so the internal
      66…110 µA alone is enough.
  - **The datasheet revision is old.** The KSC6 page (p.11) is dated "1 mar 17" (checked in the saved file). The current Littelfuse KSC6 sheet could
    not be downloaded (Littelfuse blocks automated requests); a 2024 revision is reported to exist, so the owner
    should download the current KSC6 sheet by hand and recheck the 0.1 mA minimum and the liability wording. The +125 °C gold rating comes from this older
    sheet and from the DigiKey UK listing, which agree.
  - The exact orderable code needs the "3" gold digit and "LFG" suffix (how-to-order key, [PDF p.11]).
    The silver code KSC621J LFS is **+85 °C** and must not be ordered by mistake.
  - Height: 7.7 mm is 0.8 mm below an 8.5 mm socket. The stem will stand almost level with the sockets, so
    an enclosure must clear it.
- **RAFI 1.14.005.101/0000.**
  - Use `.101`, not `.201`: RAFI states that `.201` "does not offer any tactile or acoustic feedback"
    (RAFI e-catalogue page for `.201`). The DigiKey stock figure of 1,989 belongs to `.201`.
  - **Force wording conflict, not reconciled:** the datasheet says "Operating force, min. 2.5 ± 0.5 N" and
    "Operating force, max. 4 N" [PDF p.2]; DigiKey UK lists "408gf" (4 N). These are probably the two ends of
    one range, but the datasheet does not say so.
  - **Storage maximum is +90 °C** against +125 °C operating [PDF p.1]. Reels and unpopulated boards
    must not sit above 90 °C before assembly.
  - Packaging is a 2,100-piece spool, minimum order 2,100 pieces [PDF p.1]; the stock figures above are cut tape.
  - Contact rating: 10 µA and 0.02 V minimum, 100 mA maximum [PDF p.2]. This is the better dry-circuit rating and puts
    no limit on the pull resistors.
  - Conformal coating needs care: RAFI says to leave the elastomer area uncoated and not to press before the
    coating hardens (RAFI "Media Robust Electronics" sheet, 13 Feb 2025,
    `ecatalog.rafi-group.com/EN/US/download/DOC_BA_Media-robust-electronics-MICON-5-S-SL-SAFETY_DL.pdf`,
    read 2026-12-05, not kept).
  - Pad assignment: the centre pad on each side is terminal 3, the outer pads are terminal 4; the switch
    closes 3 to 4 [PDF p.5].

## 5. Near-misses and eliminated parts

| Part | Reason | Source and strength |
|---|---|---|
| C&K KSC, KMR, KSR, KSS, KMS **silver** codes (for example KSC641J LFS, LCSC C226344, 11,765 in stock) | +85 °C. The hot end cannot relax. | KSC/KMR/KSR sheets, silver column [PDF p.1] |
| C&K KSS243G LFG (LCSC C221795) | 1.7 mm actuator: unreachable. (DigiKey titles KSS323G and KSS343G "Side Actuated"; the LCSC listing for KSS243G says vertical. Not resolved, not needed.) | [LCSC API] |
| C&K KMS233GP (LCSC C221703) | Listed as right-angle: not top-actuated | [LCSC API] |
| C&K KMT low-profile (for example KMT033 NGJ LHG, 125 °C, 0 stock) | 0.65 mm actuator: unreachable | [LCSC API] |
| C&K PTS810 / PTS820 / PTS830 | 85 °C in the selection guide | C&K selection guide (pages dated mid-2016, Farnell copy); **a newer high-temperature PTS variant is not excluded** |
| C&K PTS815 | The sheet says "Commercial grade", −20…+70 °C (the LCSC field for C411883 says −40…+90 °C; the sheet wins) | `PTS815SJG250SMTRLFS_C411883.pdf` PDF p.1 |
| C&K KMR4 (gold codes) | Gold reaches +125 °C, same as KMR2, but the part is a 4.2 × 3.55 mm low-height switch; actuator height not read | C&K selection guide, KMR4 gold column; not a candidate on reach grounds, **height not read** |
| Alps Alpine SKSC (for example SKSCLBE010, LCSC C115361) | −30…+85 °C | [LCSC API] listing only |
| Alps Alpine SKRP, SKRK, SKTH, SKSU | −40…+90 °C at best (SKRK −40…+85 °C); "automotive range on request" | Alps TACT list of varieties, catalogue p.170 (`SKRPABE010_C115360.pdf` PDF p.3; that page does not list SKTD or SKSC) |
| Alps Alpine SKTD | −30…+85 °C for SKTDLDE010 | [LCSC API] listing only |
| Panasonic EVP-AW, EVQ-P, EVQ-Q | −40…+85 °C or narrower | [LCSC API] listings; EVP-AW not opened as a datasheet |
| Omron B3U, B3FS, B3W | −25…+70 °C | [LCSC API] listings; no Omron datasheet opened |
| E-Switch TL3342, TL3315 | −20…+70 °C; TL3312NF160Q −40…+85 °C | [LCSC API]; TL3312 [DigiKey US] |
| TE FSM series | −35…+85 °C (FSMSM); FSM4JH −40…+105 °C but through-hole | [LCSC API] |
| Würth WS-TASU, WS-TASV | Reported −40…+85 °C; **not checked beyond a search-result summary** | treat as unverified |
| Diptronics T6S | **not checked** (temperature never seen) | none |
| Schurter TCS6F | Reported +85 °C by a search summary; not opened | search summary only |
| RAFI 1.14.005.201/0000 | Reaches +125 °C and 1,000,000 cycles, but RAFI says it "does not offer any tactile or acoustic feedback" | RAFI e-catalogue page for `.201`; DigiKey UK lists it at 1,989 in stock |
| C&K KSC4 (5.2 mm), KSC8 (4.9 mm), KSC9 (7.7 mm) gold codes | Would be intermediate heights, but **no stocked gold code was found**: KSC443G 70SH LFG (LCSC C221753) has 0 stock; KSC8 on LCSC is silver only; KSC943J LFG seen only on a reseller page. DigiKey search for KSC923J LFG returned nothing. | bounded check, **not exhaustive** |

## 6. Datasheet files

| File | Role | Checks |
|---|---|---|
| `modules/mcu-stm32h725/v0.0.1/datasheets/KSC623J-LFG_C386734.pdf` | **top pick** (saved in the repo) | starts `%PDF`; 17 pages; `pdftotext -l 2` contains "KSC"; this is the C&K **KSC series** sheet as LCSC serves it for C386734 (the exact code appears as KSC621/631/641 in the p.11 table plus the p.11 how-to-order key, not as "KSC623J") |
| `1.14.005.101-0000_C29288628.pdf` (session copy, not kept) | runner-up; not in the repo | starts `%PDF`; 8 pages; text contains "1.14.005.101"; page numbers above refer to this copy |
| `rafi-1141051010000.pdf` (session copy, not kept) | MICON 5 SL, near-sibling | starts `%PDF`; 8 pages; contains "1.14.105.101" |
| `PTS815SJG250SMTRLFS_C411883.pdf` (session copy, not kept) | C&K PTS815 near-miss | starts `%PDF`; 2 pages; contains "PTS 815" |
| `KMR223G-LFG_C221678.pdf`, `KSR223G-LFG_C221786.pdf`, `SKRPABE010_C115360.pdf` (session copies, not kept) | LCSC's copies for candidates 6, 5 and the Alps near-miss | start `%PDF`; the Alps file is a scanned image (read by eye, pp. 1 to 3) |
| `ckswitches-KSC-series-farnell-2706287.pdf`, `ckswitches-tactile-selection-guide-farnell-2631234.pdf`, `rafi-brochure.pdf` | cross-checks | start `%PDF` |

The session copies were not kept; only the KSC sheet is in the repo [Final review fix, 2026-12-06: the session folder path
was removed].
The LCSC copy of the KSC datasheet for C2799388 is an 862-page, 47 MB catalogue; it was not saved.

## 7. Open items for the owner (status 2026-12-06)

Decided [user, 2026-12-06]: item 2 (KSC623J LFG) and, by choosing it, item 1 (no AEC-Q200 tactile switch exists; documented exception, footprint doc §9) and
item 5 (the extra NRST pull-up, circuit-blocks B12). Items 3 and 4 were carried into Task 7 [Final review fix, 2026-12-06]: the stock
route is in footprint doc §9 (sourcing exceptions, PCBWay sourcing), and the KiCad library uses the KSC6xxJ footprint with the
long axis along y written into the footprint doc §8 placement table. The original text follows.

1. **Accept no AEC-Q200 on the switch?** If not, the options are to ask Littelfuse and RAFI for qualification
   data on the exact code, or to drop the +125 °C floor (the global constraint says the hot end never
   relaxes).
2. **KSC623J LFG against RAFI 1.14.005.101:** finger reach and a 14,901-unit DigiKey stock, against
   LCSC availability (24 units), 10× the life and a 10 µA contact rating.
3. **Stock route:** LCSC C386734 has no stock, so the module build would need DigiKey or Mouser stock
   consigned to PCBWay. Flag this on the order.
4. **Outline:** 6.2 mm bodies, 6.8 mm terminal-to-terminal and an 8.6 mm land pattern (KSC PDF p.2); keep the long axis along y (§2). Update the
   fit-test model if it should show the real size.
5. **Cost of the KSC pick:** one extra 10 kΩ NRST pull-up on the module, plus a departure from DS13311
   Figure 27 (§4 notes). The RAFI part needs neither.

## 8. Requirements for the passives task (the KSC623J LFG pick is accepted [user, 2026-12-06])

- **NRST external pull-up to 3V3: R ≤ 84 kΩ, 10 kΩ 5 % recommended.** Reason: KSC gold minimum current 0.1 mA
  [KSC PDF p.1] against internal RPU 30/40/50 kΩ [DS13311 Table 61, p.167]. Circuit-blocks B12 now carries this
  10 kΩ pull-up [Final review fix, 2026-12-06: this line said B12 had only the internal pull-up]. Must be −40…+125 °C,
  AEC-Q200.
- BOOT0 pull-down 10 kΩ with a 1 kΩ series resistor (circuit-blocks B13) already meets the 0.1 mA minimum
  (300 µA); keep the pull-down at 33 kΩ or less.
- Optional 330–390 Ω between the NRST button and NRST (inrush limit, §4 notes).
- If the owner picks the RAFI part instead, none of the above is required.
