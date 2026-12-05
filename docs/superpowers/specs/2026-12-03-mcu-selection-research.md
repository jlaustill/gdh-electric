# MCU selection research — raw vendor survey (2026-12-03)

Raw reports from the four parallel research agents that ran the vendor sweep for
[`2026-12-03-mcu-selection-design.md`](2026-12-03-mcu-selection-design.md).
Preserved verbatim (harness framing removed) so the survey never has to be redone.

**Pass rule applied:** some orderable part number rated **Ta (ambient) ≥ 125 °C** and **≥ 3 on-chip CAN controllers**.
Parts rated only by junction temperature (Tj) are listed separately as near misses.

**Caveats:** LCSC's search endpoint blocked automated queries, so stock was checked only where an LCSC C-code was already known; “unchecked” means unknown, not zero.
Scratchpad paths mentioned inside the reports no longer exist. Stock/price figures are as of 2026-12-03.

---

## ST + Microchip

### ST + Microchip MCUs with at least 3 on-chip CAN controllers and Ta ≥ 125 °C

I found 10 passing families: 7 from ST and 2 from Microchip that I confirmed in the datasheets, plus 1 ST row whose CAN count I did not check per package. Microchip's datasheet PDFs and product pages return HTTP 403 to automated fetches. I read their datasheets from distributor-hosted copies (Octopart, rs-online, rlocman) or from onlinedocs pages, so some revisions are older than current.

**LCSC:** the `/ftps/wm/search/global` endpoint returns "Access Denied". The `/ftps/wm/product/detail?productCode=C…` endpoint works, but only when I already have the C-code. The figures below are for the exact part queried, checked 2026-12-03. "unchecked" means I found no C-code.

#### PASSING

| Vendor | Family | Representative orderable PN | CAN (count, type) | Ta | Tj max | AEC-Q100 | Core / MHz (realistic MHz at Ta 125) | Flash / RAM | Packages (smallest–largest) | Price | LCSC | Citation: CAN count | Citation: temperature |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ST | STM32H725 / H735 (H735 = H725 + crypto) | STM32H725ZGT3 (LQFP144; listed at DigiKey, Future, ST eStore); STM32H725VGH3 | 3 FDCAN (2 FDCAN + 1 TT-FDCAN). **The 68-pin H725R/H735R has only 2 (1/1).** | −40…125 (suffix 3) | 140 (SMPS, range 3 only); 125 on LDO, so Tj = Ta at 125 °C | none | Cortex-M7, 550 MHz. VOS0 (520/550 MHz) is limited to Tj ≤ 105, so about **400 MHz (VOS1)** hot | 512 KB–1 MB / 564 KB | 3-CAN: TFBGA100 / WLCSP115 up to LQFP176 / UFBGA176 (VFQFPN68 has 2 CAN) | LCSC $19.90 (H725VGH3, qty 1) | H725VGH3 C6303469: listed, stock 0. H725RGV3 C5271074 is the 2-CAN part. ZGT3 not found | DS13311 Rev 5, Table 2 p18–19 ("FDCAN/TT-FDCAN 2/1", R = 1/1). H735: DS13312 Rev 4, Table 2 p18 | DS13311 Rev 5, §8 Ordering p278 ("3 = Extended industrial –40 to 125 °C"); Table 14 p118 (140 °C range 3 only; VOS0 105 °C); Table 13 p116 (VOS1 400 MHz). H735: ordering p280, Table 14 p119 |
| ST | STM32G473 / G474 / G483 / G484 | STM32G474RET3 (LQFP64; DigiKey) | 3 FDCAN (CAN FD). Table 2 gives 3 for every package | −40…125 (suffix 3) | 130 (operating), 150 abs-max | none | Cortex-M4F, 170 | up to 512 KB / 128 KB | LQFP48 / UFQFPN48 to LQFP128 | DigiKey about €8; ST eStore $6.68 at 500 | G474RET3 C1236669: stock 0, $16.23. G474RBT3 (128 KB flash) C1235414: **3326 in stock, $4.08** | DS12288 Rev 6, Table 2 p15 ("FDCANs 3"). G473 DS12712 Rev 5 p15; G483 DS12997 Rev 4 p14; G484 DS12983 Rev 5 p15 | DS12288 Rev 6, Table 124 p232 ("3 = −40 to 125 °C (130 °C junction)"); Table 17 p84. G473 Table 119 p225; G483 p227; G484 Table 123 p231 |
| ST | STM32G55x / G56x (new 2026, datasheet Rev 1) | STM32G564RET3. ST's product page lists it; orderable status not confirmed with a distributor | 3 FDCAN. Table 1 gives 3 for all packages, 40–128 pins | −40…125 (suffix 3) | 140 | none | Cortex-M33, 280. VOS0 is limited to Tj ≤ 105, so **240 MHz (VOS1)** hot | up to 512 KB / 112 KB | UFQFPN40 to LQFP128 | about $1.03 at 10k is the series entry price (CNX), not this part | unchecked | DS14920 Rev 1, Table 1 p6. G55x: DS15237 Rev 1, Table 1 p6 | DS14920 Rev 1, Table 18 p90–91 (suffix 3 Ta 125; Tj 140 in VOS1/2); §7 Ordering p201 ("3 = Ta –40 to 125 °C, Tj = 140 °C"). G55x p199 |
| ST | STM32F413 / F423 | STM32F413ZHT3, STM32F423ZHT3 (both "Active" on ST; Octopart). F413VHT3 is only "Proposal" | 3 bxCAN (classic CAN 2.0B) | −40…125 (suffix 3) | 130 in the operating table, but the abs-max table says 125 (datasheet conflict) | none | Cortex-M4F, 100 (power scale 1; not temperature-derated) | 1–1.5 MB / 320 KB | UFQFPN48 / WLCSP81 to LQFP144 / UFBGA144 | about $9.02 (F413ZHT3, Octopart) | F413CHU3TR C3227333: stock 0, $20.93 | DS11581 Rev 8, Table 2 p14 ("CAN 3"). F423: DS11580 Rev 8, Table 2 p15 | DS11581 Rev 8, Table 114 p194 ("3 = –40 to 125 °C"); Table 17 p81 (range 3 Ta 125 / Tj 130); abs-max p80 (Tj 125). F423: Table 114 p201 |
| ST | SPC58 "Chorus" (2B, 4B, C/EC, G/EG/NG, NE, NN, NH lines; Power Architecture e200z2/z4) | SPC584B70E5NHC0X (eTQFP144; N = 120 MHz at 125 °C, H = 8× CAN FD; DigiKey). SPC582B60E3MH00X (eTQFP100; M = 80 MHz at 125 °C; DigiKey / Avnet) | 4B: 8 MCAN; 2B: 7; C/EC and G/NG: 8; NE: 8; NH: 16 (all CAN FD). The usable count is set by the ordering-code letter (for example 2B "D = 3×" / "H = 7×") and by package. I did not check the SPC582B per-package count, which the datasheet defers to its "IO_Definition file" | −40…125 (TA_125 grade). NN also has a characterised TA_140 grade | 150 (NE/NN: up to 165) | Grade 1 | e200z4 at 120–200 (2B: z2 at 80) | 1–10 MB | eTQFP64 to FPBGA386 | unchecked | unchecked | SPC584B DS11701 Rev 4, p8 feature table ("MCAN 8"), p12. SPC582B DS11597 Rev 5, p6 ("MCAN 7"). NH DS12304 Rev 5, p12 ("Sixteen MCAN"). NN DS11734 Rev 6: p1 says "7 MCAN" but p12 says "Eight" (inconsistent) | SPC584B DS11701 Rev 4: p17 (TJ_125 grade at TA = 125 °C); Fig. 59 p128 (L/M/N = MHz at 125 °C); p22 Grade 1. SPC582B: p16 (TA −40…125); Fig. 42 p100. NN: p18 (TA_125 / TA_140) |
| ST | SPC57 K line (SPC574K) | SPC574K72E5C6FAR (eTQFP144; DigiKey, about €10.5) | 3 M_CAN; 2 support ISO CAN FD | −40…125 (code C) | 150 | AEC-Q100 qualified (grade letter not quoted in what I read) | e200z4 tri-core, 160 | 2.5 MB | eTQFP144, eLQFP176 | about €10.5 | unchecked | DocID023601 Rev 6, p11 ("M_CAN 3 (2/1)"), p16 | p30 (TA −40…125); Fig. 58 p135 ("C = 125 ºC Ta") |
| ST | SPC56 (90 nm): SPC564A, SPC56EL / SPC564L, SPC560B/C, SPC564B / SPC56EC, SPC56AP / SPC560P60 | SPC564A80L7CFAR (LQFP176, 150 MHz; DigiKey) | Classic FlexCAN 2.0B. 564A: 3; 56EL: 3; 560B54/60/64: 6; 564B / 56EC: 6; 560B/C40/50: 2–6 by part and package; 56AP60: 3 (one doubles as safety port) | −40…125 (code C) | 150 (56EL) | AEC-Q100 qualified | e200z4 at 150 (564A); z0 / z4 variants | 0.25–4 MB | LQFP64 to PBGA324 | unchecked | unchecked | 564A: Doc ID 15399 Rev 9, Table 2 p9 ("CAN 3"). 56EL: DocID023953 Rev 5, p9. 560B64: DocID15131 Rev 9, p9 ("6"). 564B: DocID17478 Rev 9, p10 ("6"). 56AP60: DocID18340 Rev 6, p9 ("3") | 564A: p100 (TA −40…125); Fig. 35 p146 ("C = –40 to 125 °C"). 56EL: p76; Fig. 41 p125. 560B64: Fig. 37 p126. 564B: p56; Fig. 40 p116. 56AP: p52; Fig. 40 p101 |
| ST | Stellar SR5E1 | SR5E1E770C30F01X is the datasheet's example code (eLQFP176). **Part number UNVERIFIED**: no distributor hit | 4 MCAN (CAN FD) | −40…125 | 150 | Grade 1 | 2× Cortex-M7 at 300 (+ M0+ HSM) | 2 MB | eTQFP100 (E3) / eTQFP144 / eLQFP176. **UNVERIFIED (count not checked per package):** the 4-CAN figure is from a feature table that marks only the 144/176-pin packages | unchecked | unchecked | DS13808 Rev 8, p2, p4, p6 ("CAN (with CAN-FD) 4") | p12 (TA −40…125); p2 (Tj 150); p16 (Grade 1); Fig. 36 p91 |
| Microchip | PIC32MK MCM (GPK/MCM family; **GPK has no CAN**) | PIC32MK1024MCM100-E/PT | 4 CAN FD (MCM 64- and 100-pin) | −40…125 (E) | 140 | none stated | MIPS32 microAptiv, 120. **80 MHz in E-temp** | 512 KB–1 MB / 128–256 KB | 64 VQFN/TQFP to 100 TQFP | LCSC $22.82 (qty 1) | **C1019339: 31 in stock** | DS60001519**D** (I read Rev D; Rev E exists): p1 ("Up to four CAN FD"); Table 2 p2 (MCM CAN FD = 4, GPK = —) | Table 37-1 / 37-2 p679 (E: 80 MHz, TA 125, TJ 140); Product ID p778 ("E = −40 to +125 °C") |
| Microchip | PIC32MK GPE / MCF (GP/MC family; **GPD has no CAN**) | PIC32MK1024MCF100-E/PT (DigiKey lists it at 80 MHz) | 4 CAN 2.0B (classic) | −40…125 (E) | 140 | Grade 1 "planned" in Rev D | microAptiv, 120. **80 MHz in E-temp** | 512 KB–1 MB / 128–256 KB | 64 QFN/TQFP to 100 TQFP | unchecked | unchecked | DS60001402**D** (2017; Rev G is current): p1 ("Up to four CAN"); Tables 1–2 p2 (GPE / MCF = 4, GPD = —) | Table 36-1 / 36-2 p614 (E: 80 MHz, TA 125, TJ 140); Product ID p688 |

#### NEAR-MISS

**ST, 3+ CAN but the temperature rating falls short:**
- **STM32H723 / H733 / H730:** 3 FDCAN, but the ordering scheme offers only suffix 6, so Ta is −40…85 and Tj 125. H723 is DS13313 Rev 5, where Table 13 has a stray "temperature range 3" row that no orderable suffix backs.
- **STM32H7P4 / H7P5 (new; DS15208 Rev 1, pre-release):** 3 FDCAN (p7). This is a Tj grade, not Ta: the ordering code (p222) defines suffix 3 as "−40 °C < TJ < +125 °C". Table 14 (p109) shows Ta 125 only as an absolute maximum that depends on dissipation, with Tj 140 only in VOS2.
- **STM32N657 / N6 (DS14791 Rev 11):** 3 FDCAN (p15). Suffix 3 reads "−40 to 125 °C" (p262), but TJMAX is 125 (p140), so it is Tj-only.
- **STM32MP25 (an MPU; DS14284 Rev 5):** up to 3 FDCAN. Suffix 3 is Tj −40…125 (p104), so it is Tj-only.
- **STM32H5E5 / H5F5 (DS14971 / DS14972 Rev 1):** 3 FDCAN. The best suffix is 7: Ta −40…105, reaching 125 only at low dissipation, with Tj 130.
- **STM32F765 / 767 / 769 / 777 / 779 (DS11532 Rev 9; DS11243 Rev 8):** 3 bxCAN, but Ta is at most 105 (suffix 7) and Tj 125.

**ST, Ta 125 available but only 2 CAN:**
- G491 / G4A1 (2 FDCAN; DS13122 Rev 4)
- H562 / H563 / H573 (2 FDCAN; suffix 3 is SMPS-only; DS14258 Rev 6)
- H745 / H755 (2 FDCAN; suffix 3; DS12923 Rev 3)
- G0B1 / G0C1 (2 FDCAN; DS13560 Rev 6)
- L496 (2 bxCAN; DS11585 Rev 20)
- C5A3 (2 FDCAN, Ta 125 / Tj 140; DS15137 Rev 3)
- Automotive SPC5 parts with 2 CAN: SPC563M, SPC560P50 (also only 105 °C at 64 MHz), SPC572L, SPC574S, SPC570S

**ST, 2 CAN and at most 105 °C:** H743 / H7A3 / H747 / H7R / H7S, H523 / H533, F2 / F105 / F107 / F469. U5, U3, L5 and C0 have 1 FDCAN.

**ST, UNVERIFIED:**
- **Stellar SR6P / SR6G:** data briefs only. SR6P7 has 12 CAN FD (DB4504 Rev 4, Tj 165 target) and SR6G7 has 20. No ambient grade is published and the full datasheets are not public. It would likely pass if a Grade 1 ambient variant exists.
- **STM32A4 / A5 / A9 (automotive STM32):** sampling only, with no datasheet available.

**Microchip, verified:**
- **PIC32CZ CA80 / CA90 / CA91:** up to 6 CAN FD on 176/208-pin parts, 4 on 144-pin and 2 on 100-pin (onlinedocs Table 1-1 / 1-2, Rev K 05/2025). The features page tops out at −40…+105 °C, so it fails temperature. Keil lists −40…125, and the Rev K ordering diagram (an image I could not read) "added a new temperature range". **This is the row most likely to flip to PASS; check the current PDF.**
- **PIC32CK SG / GC:** at most 2 CAN FD (onlinedocs Table 1-1 / 1-2). Microchip has a 125 °C electrical chapter for it.
- **dsPIC33AK512MPS512:** 2 CAN FD (DS70005591A, CAN1/CAN2 registers p188). In Rev A, Grade 1 at 125 °C is still "planned".
- **PIC32MK GPG / MCJ:** 1 CAN FD (DS60001570C).

**Microchip, UNVERIFIED (from my recall, not checked in a datasheet):**
- SAM E5x, SAM C21, PIC32CM JH, PIC32CX SG: 2 CAN FD, with 125 °C options
- SAM V70 / V71 / E70: 2 MCAN, Ta 105 (Grade 2)
- PIC32MZ EF / DA: 2 CAN 2.0B
- dsPIC33CK MP7xx: 2 CAN FD
- dsPIC33CH: 1–2

I did not reach Microchip's parametric selector. The statement that no other Microchip family has 3 or more CAN rests on recall plus these checks.

#### Notes
- STM32 suffix "3" means Ta −40…125 on H725/H735, G4, G5, F413/F423, H5, G0, L4 and C5. On N6, MP25 and H7P the same suffix is a Tj range. Verify per family.
- Downloaded datasheets are in `/tmp/claude-1000/s/611255291146/scratchpad/stmchp/`, with Microchip copies under `/tmp/claude-1000/s/611255291146/scratchpad/stmchp/mchp/`.
- I wrote no files in the repo.

---

## NXP

### NXP MCUs with Ta ≥ 125 °C and at least 3 on-chip CAN controllers

**How I sourced it.** `www.nxp.com` blocks automated fetches from this host. NXP's own CDN `https://cache.nxp.com/docs/en/data-sheet/<NAME>.pdf` works, and the filename is case-sensitive. Every row below comes from a current official NXP datasheet unless marked otherwise.
- Part numbers for S32K1 and S32K3 were checked against the orderable-part spreadsheets embedded in those datasheets (extracted with `pdfdetach`).
- LCSC's search endpoint returns Access Denied. Its product-detail endpoint (`/ftps/wm/product/detail?productCode=Cxxxx`) works, so stock was checked wherever web search turned up an LCSC C-code.
- No datasheet states an AEC-Q100 grade. The column says "not stated"; Ta 125 is the Grade-1 range.
- "Smallest package" means the smallest in the family. I did not check that all 3+ CANs are bonded out in that package unless the note says so.

#### PASS

| vendor | family | representative orderable P/N | CAN count + type | Ta | Tj max | AEC-Q100 | core / max MHz | flash / RAM | smallest – largest pkg | price | LCSC | citation (CAN ; temp) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NXP | S32K14x (K144/146/148) | FS32K146HAT0MLQT (in official orderable list) | 3 FlexCAN. FD on 1 of 3 (K144), 2 of 3 (K146), 3 of 3 (K148). FD needs option letter A/F/J/L/G | −40…125 (M grade) | 135 | not stated | Cortex-M4F, **80 MHz at M grade** (112 MHz HSRUN is not allowed with M) | 1 MB / not re-checked | 48-LQFP (K144) – 176-LQFP (K148) | $7.22 @1 | C427701, 300 in stock | S32K1XX Rev 15 (5 Mar 2026), Fig 3 "product series comparison" (PDF p6) ; §4.2 ordering figure (p8: M = −40…125, "U1 112 MHz not valid with M") and Table 5 thermal operating characteristics (p12: M grade Ta 125 / Tj 135) |
| NXP | S32K3xx | S32K344EHT1MPBST (in official dashboard) | 6 FlexCAN, all FD. Family: 3 (K310/311), 4, 6, 8, up to 12 (S32K389) | −40…125 (M) | 150 | not stated | 1× M7 lockstep, 160 MHz (family 120–320) | 4 MB / 512 KB | 48-LQFP (K310/311, 3 CAN) – 437-ball BGA (K389); K344 itself in 172-HDQFP | $24.02 @1 | C5201242, 61 in stock | S32K3XX Rev 14 (10 Apr 2026), Table 1 FlexCAN row (p13) ; ordering figure (p17: V = 105, M = 125 Ta) and Table 4 thermal (p22: M Tamb 125, Tj 150). No 150 °C Ta grade exists. |
| NXP | S32K39/37/36 | S32K396EHT1MKUST (LCSC, DigiKey) | 6 FlexCAN FD | −40…125 (M) | 150 | not stated | 3× M7 (1 lockstep pair + 2 split-lock), 320 MHz | 6 MB / 800 KB | 176-LQFP-EP – 289-MAPBGA | $56.61 @1 | C22731942, 0 in stock | S32K396 DS Rev 5 (2 Jun 2026), Table 1 (p4) ; Fig 4 ordering (p11) and Table 6 thermal (p15) |
| NXP | **MCX E31/E32 (industrial, new)** | MCXE317MPB | 6 FlexCAN, FD optional. E315/E316 have 3, E327 has 4, E31B/E32B have 6 | −40…125 (M) | 135 | none (industrial, SIL2) | M7, 120 MHz (E31B/E32x: 160 MHz) | 2 MB / 192 KB | 48-LQFP (E315/316, 3 CAN) – 172-HDQFP | — | unchecked | MCXEP172M160FB0 Rev 5.1 (13 Oct 2026), Table 1 (p5) and Table 2 ordering (p6–7) ; Table 5 thermal (p10). PCN 202603021I corrected Ta from 135 to 125. |
| NXP | MCX E24x (industrial S32K1 sibling) — **CONDITIONAL** | MCXE247VLQ | 3 FlexCAN; FD on 1 (E245), 2 (E246), 3 (E247) | V grade: 105 in HSRUN; **125 in RUN mode only, and only if Tj ≤ 125** (almost no self-heating headroom) | 125 | none | M4F, 112 MHz (HSRUN, Ta ≤ 105) | 2 MB / 256 KB | 48-LQFP (E245, still 3 CAN) – 144-LQFP | — | unchecked | MCXEP144M112F70 Rev 2 (07/2025), Table 1 (p7) and §3.2 table (p8–9) ; Table 4 thermal, footnotes 1–2 (p11). Every orderable P/N is V-suffix; distributors list 105 °C. |
| NXP | MPC574xB/C/G | SPC5748GGK1MMJ6 (G = CAN FD); classic-only SPC5748GK1MMJ6 is on LCSC | 8 FlexCAN (574xB/C: 6). FD only with option F/B/G/H; blank = classic | −40…125 (M) | 150 | not stated | 2× e200z4 at 160 MHz + e200z2 at 80 MHz | 6 MB / 768 KB | 176-LQFP-EP – 324-MAPBGA | $38.48 @1 (GK1) | C3220005 (GK1), 0 in stock | MPC5748G Rev 6 (11/2018), Table 1 (p5) ; §3.2 ordering (p9) and Table 6 (p12: Ta 125 / Tj 150). MPC5746C Rev 6: Table 1 (p5), §3.2 (p9), Table 7 (p12). |
| NXP | MPC574xP | SPC5744PFK1MLQ9 (DS Table 57) | 3 FlexCAN, classic only | −40…125 (M); K option −40…135 | 150 (165 option) | not stated | 2× e200z4 lockstep, 200 MHz | 2.5 MB / 384 KB | 144-LQFP – 257-MAPBGA | $14.87 @1 (K1A variant) | C407852 is the mask variant SPC5744PFK1**A**MLQ9, 127 in stock | MPC5744P Rev 6.1 (11/2017), Table 1 (p3–4) ; Table 13 (p58) and §5 / Table 57 (p112) |
| NXP | MPC5777C | SPC5777CCK3MME3 (C = ISO CAN FD) | 4 FlexCAN (classic) + 2 M_CAN (FD) = 6. FD needs option C/D/L/S/T | −40…125 | 150 | not stated | 3× e200z7 (2 lockstep), 264 MHz | 8 MB / 512 KB | 416- – 516-MAPBGA | — | not found | MPC5777C Rev 15 (03/2021), features (p4) ; Table 3 device operating conditions (p10) and Fig 49 / Table 57 (p86) |
| NXP | MPC5775B/E | SPC5775EDK3MME3 | 4 FlexCAN + 2 M_CAN (FD) | −40…125 | 150 | not stated | 3× e200z7, 264 MHz | 4 MB / 512 KB | 416-MAPBGA only | — | not found | MPC5775E Rev 2 (03/2020), p4 ; Table 3 (p9) and Fig 42 / Table 51 (p79) |
| NXP | MPC5746R | SPC5746RK1MMT5 (Table 60 labels it "Sample PD") | 4 FlexCAN, classic | −40…125 | 150 | not stated | e200z4, 200 MHz | 4 MB / 256 KB | 144-LQFP – 252-MAPBGA | — | SPC5743RK1MLQ5 is C1341670, 0 in stock | MPC5746R Rev 7 (02/2020), block diagram FlexCAN_0–3 (p5) ; Table 3 (p8) and Table 60 (p90) |
| NXP | MPC5777M | SPC5777MK0MVA8 ("Production PD") | 4 MCAN + 1 TTCAN | −40…125 | 150 | not stated | e200z7 at 300 MHz + e200z4 I/O core at 200 MHz | not checked / 404 KB | 416- – 512-TEPBGA | — | not found | MPC5777M Rev 6 (06/2016), feature table (p5) ; Table 8 (p23) and Table 75 (p133) |
| NXP | MPC560xB (5605B/06B/07B) | SPC5606BF1MLQ6 | 6 FlexCAN, classic | −40…125 (M) | 150 | not stated | e200z0h, 64 MHz | 1 MB / 80 KB | 100-LQFP – 176-LQFP | $15.01 @1 | C782297, 231 in stock | MPC5607B Rev 10 (10/2021), Table 1 (p3) ; TA/TJ M-grade (p38) and Fig 40 product code (p107) |
| NXP | MPC564xB/C | SPC5646CCF0MLU1 (P/N from a distributor listing only) | up to 6 FlexCAN, classic | −40…125 (M) | 150 | not stated | e200z4d at 120 MHz + e200z0h at 80 MHz | 3 MB / 256 KB | 176-LQFP – 256-BGA | — | not found | MPC5646C Rev 7 (11/2021), Table 1 (p4) ; TA M-grade (p43) and ordering §6 (p108–109) |
| NXP | S32E2 (real-time *processor* with optional on-chip flash) | S32E288ABCAAMJGR (Mouser listing, 53-week lead time) | 24 FlexCAN FD | −40…125 (M) | 150 | not stated | 8× Cortex-R52, up to 1 GHz | 0/16/32/64 MB / large | 400- – 975-ball MAPBGA | — | unchecked | S32E27 Rev 6 (9 Jul 2025), Table 1 (p7) ; Fig 2 ordering (p8) and Table 5 (p15) |

**Older 90 nm parts that also pass (one-line check only):**
- MPC5644A: 3 FlexCAN, M = −40…125 (DS Rev 7.1).
- MPC5674F: 4 FlexCAN, Ta 125, 324-BGA (DS Rev 11).
- MPC5676R: 4 FlexCAN, Ta 125 (DS Rev 4).

**UNVERIFIED (no datasheet retrieved):**
- S32Z2: 24 CAN FD, Tj 150 per NXP pages; it has no on-chip flash.
- S32K5: no public datasheet.
- S32R radar parts: not checked.

#### NEAR-MISS

- **i.MX RT1062, the part you designed around: fails on temperature; CAN passes.** It has 3 controllers: 2 classic FlexCAN plus 1 FlexCAN FD (IMXRT1060CEC Rev 4, p4).
  - No i.MX RT datasheet gives any Ta rating, only Tj.
  - Consumer parts (e.g. MIMXRT1062DVJ6A): Tj 0…95 (CEC Rev 4, Table 10, p26).
  - Industrial "C" parts: Tj −40…105 (AN13592 Rev 1, table p3).
  - RT1060X 225-BGA (XVN5B): Tj −40…125 per AN13592 Rev 1 (p2–3). No datasheet I could retrieve contains "XVN" (IMXRT1060XCEC lists only DVN6B), so Tj 125 is **UNVERIFIED at the part-number level**.
- **i.MX RT1064:** same 3 CAN, Tj −40…105 (IMXRT1064IEC Rev 3, p22).
- **i.MX RT1170/1175/1176:** 3 CAN FD. MIMXRT1176AVM8A has Tj −40…125 (IMXRT1170AEC Rev 5, Table 11, p30); the industrial grade is Tj 105. The "Class II @125 °C ambient" text is a latch-up test condition, not an operating Ta.
- **i.MX RT1160 (MIMXRT1166XVM5A):** 3 CAN FD, Tj −40…125 extended (IMXRT1160XEC Rev 3, p28).
- **i.MX RT1180:** 3 CAN FD (RT1181/1182 have 2), Tj −40…125 extended industrial (IMXRT1180EC Rev 10, Table 1 p8–9).
- **S32K142W/S32K144W:** fail on CAN. They are rated Ta −40…150 (W grade, Tj 170) but have only 2 FlexCAN FD (S32K1XX Rev 15, p7 and Table 6, p12).
- **S32G2/S32G3 (processors):** 4 FlexCAN plus LLCE CAN, but Ta max 105 / Tj 125 (S32G2 Rev 8, S32G3 Rev 4).
- **Kinetis KV5x (e.g. MKV56F1M0VLQ24):** 3 FlexCAN, but Ta 105 / Tj 125 (KV5XP144M240 Rev 5, p18).
- **MPC5775K:** 4 FlexCAN + 1 MCAN-FD, but Ta 105 (MPC5775KDS, p13).
- **MPC5645S:** 3 FlexCAN, but Ta max 105.
- **MCX N23x:** Ta 125 (as printed), but only 2 CAN FD.
- **MCX A17x/18x/25x/26x:** Ta 125, but at most 2 CAN FD (MCXAP144M240F61 Rev 5).

**Fail on CAN count (2 or fewer):** i.MX RT1050, LPC546xx, Kinetis KE1xF (also Ta 105), MPC5643L, MPC5634M, MPC5606S, S32M2xx. RT1040 has at least 2 FlexCAN (only its consumer datasheet was retrieved); not checked further.

#### Key points
- The smallest 125 °C, 3+ CAN options in QFP packages are the S32K144 (48-LQFP; its 3-CAN bond-out at 48 pins is not verified) and the MCX E315/E316 (48-LQFP, 3 CAN). MCX E245 is listed with 3 CAN in 48-LQFP, but it is in the conditional row.
- Most CAN FD per dollar in stock at LCSC: FS32K146HAT0MLQT ($7.22, 2 of 3 controllers FD) and S32K344EHT1MPBST ($24, 6 FD).
- The datasheet text is cached in `/tmp/claude-1000/s/611255291146/scratchpad/nxp/` (`c_*.txt`). Nothing was written to the repo.

---

## Infineon + TI

### Infineon + TI MCUs with Ta ≥ 125 °C and at least 3 on-chip CAN controllers

Nothing could be checked against LCSC. The `wmsc.lcsc.com/ftps/wm/search/global` endpoint returned **Access Denied** (Akamai), and the local JLCPCB database in the KiCad MCP is empty. Every row is therefore "LCSC: unchecked".

Prices are ti.com list prices scraped from TI product pages; I found none for Infineon parts. I downloaded the datasheets I cite to `/tmp/claude-1000/s/611255291146/scratchpad/tiifx/` (PDF plus `-layout` text).

#### PASS

| Vendor | Family | Representative orderable (passes) | CAN count + type | Ta | Tj max | AEC-Q100 | Core / MHz | Flash / RAM | Smallest – largest pkg | Price | Citation (CAN ; temperature) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TI | Hercules TMS570LS12x/11x (also LS1227, LS1115) | TMS5701224CPGEQQ1 | 3 DCAN (CAN 2.0B) | −40..125 | 150 | Q1 suffix; grade not stated in DS | Cortex-R4F lockstep, 160–180 MHz | 1.25 MB / 192 KB | LQFP-144 – nFBGA-337 | $21.13 | SPNS190B (Feb 2015) p1 Features ; p41 §5.1 "TA −40..125", ordering addendum p165 |
| TI | TMS570LS31x | TMS5703137DPGEQQ1 | 3 DCAN (2.0B) | −40..125 | 150 | Q1, grade not stated | R4F lockstep, 180 MHz | 3 MB / 256 KB | LQFP-144 – nFBGA-337 | $29.86 | SPNS162C (Apr 2015) p1 ; p41 |
| TI | TMS570LS07x | **TMS5700714APGEQQ1** (PGE only) | 3 DCAN on PGE-144; **only 2 on PZ-100** | −40..125 | 150 | Q1, grade not stated | R4F, 160 MHz | 768 KB / 128 KB | LQFP-144 is the only passing package | not scraped (the PZ part is $13.12 but fails) | SPNS226E (Nov 2016) p1 "Up to three", p24 Table 4-25 (PZ: DCAN1/2 only) ; p36 |
| TI | TMS570LC43x | TMS5704357BZWTQQ1 | 4 DCAN (2.0B) | −40..125 | 150 | Q1, grade not stated | R5F lockstep, 300 MHz | 4 MB / 512 KB | nFBGA-337 only | $59.56 | SPNS195C (Jun 2016) p1 ; p55 ROC "TA −40..125, TJ −40..150" |
| TI | C2000 F2838x (**Q suffix only**) | F28386DPTPQ / F28384DPTPQR | 2 DCAN + 1 MCAN (CAN FD) = 3 | −40..125 (Q) | 150 | **Grade 1** (DS p333) | 2× C28x 200 MHz + CM4 125 MHz | C28x 512 KB + CM4 512 KB flash (Table 5-1) / up to 216 KB + 96 KB | HLQFP-176 – nFBGA-337 | $20.67 (F28384DPTPQR) | SPRSP14E (Jun 2023) p1 Features + p10 Table 5-1 ; p91 §7.4 ROC "TA Q version (AEC-Q100) −40..125" |
| TI | C2000 F28P65x | F28P659DK8PTPQ1 (also industrial F28P650DK6PTP) | 1 DCAN + 2 MCAN (FD) = 3 | −40..125 (all grades) | 150 | Q1 = AEC-Q100; grade not stated | 2× C28x + CLA, 200 MHz | 1.28 MB / 248 KB | HTQFP-100 – nFBGA-256 (also nFBGA-169) | $10.12 (Q1 PTP), $9.52 (Q1 PZP reel) | SPRSP69D (Aug 2025) p1–2, p8 Table 4-1 ; p9 and p102 §6.4 ROC "TA −40..125, TJ −40..150". All 3 CANs on the 100-pin package not verified. |
| TI | C2000 F29H85x / F29P58x / F29P32x (**Q or S temperature code**) | F29H859TU8QPTSRQ1 (6 CAN FD); cheapest pass F29P329SM1QPZSRQ1 (3 CAN FD) | H85x: 6 MCAN; P58x: 4; P32x: 3 (all CAN FD) | −40..125 (Q/S codes) | 150 | **Grade 1** (Table 4-1) | C29x 200 MHz (up to 3 CPUs, lockstep) + HSM | H85x 4 MB / 452 KB; P32x 1–2 MB / 260 KB | HTQFP-100 – nFBGA-256 | $16.47 (H859 Q1), $5.10 (P329SM1 Q1) | SPRSP93E (Sep 2026) p11 Table 4-1. I checked the CAN row column by column: 6/4/3/6/4 = H859/P589/P329/H850/P580. Temperature: p11 "Q and S TA −40..125" and p109 ROC. Count is per device; per-package pinout not checked. |
| Infineon | TRAVEO T2G body entry CYT2B7 (also CYT2B6, CYT2B9, CYT2BL) | CYT2B75CADQ0AZEGS (100-LQFP, E-grade) | 6 CAN FD; 5 on 64-LQFP. CYT2B6: 3–4; B9/BL: 5–8 | −40..125 (E-grade only) | 150 | automotive, grade not stated | M4F 160 MHz + M0+ 100 MHz | 1088 KB + 96 KB work-flash / 128 KB | LQFP-64 – LQFP-176 | not found | 002-18043 Rev *N (2026-03-10) p2, p8, p10, Table 58 p204 ; p9, p133 SID36 "TA −40..125 E-grade", SID38 TJ ≤150, nomenclature Table 59 p208 |
| Infineon | TRAVEO T2G body high CYT4BF (also CYT3BB/4BB) | CYT4BF8CEDQ0AEEGS (176-TEQFP, E) | 10 CAN FD (CYT3BB/4BB: 7–8) | −40..125 (E) | 150 | not stated | 2× M7 350 MHz + M0+ | 8384 KB / 1024 KB | TEQFP-176 – BGA-320 | not found | 002-21617 Rev *P (2026-08-07) p2, p9, p11 ; p199 SID36/SID38, nomenclature Table 67 p307. CYT3BB/4BB: 002-26591 Rev *M p9, p176. |
| Infineon | TRAVEO T2G cluster CYT3DL | (E-grade variant; orderable code not extracted) | 4 CAN FD | −40..125 (E) | not captured | not stated | M7 240 MHz | 4160 KB / – | TEQFP-216 – BGA-272 | not found | 002-27763 Rev *L p3, p10, p13 ; p147 SID36_12 |
| Infineon | XMC7000 XMC7200 (industrial) | XMC7200-F176K8384AA | 10 CAN FD | −40..125 (only grade) | 150 | n/a (industrial) | 1–2× M7 350 MHz + M0+ | 8384 KB / 1024 KB | TEQFP-176 – BGA-272 | not found | 002-33522 Rev *C (2024-12-05) p2, p7, p9, ordering p196 ; p8, p120 SID36, SID38 TJ ≤150 |
| Infineon | XMC7000 XMC7100 | XMC7100-F100K2112AA | 8 CAN FD (7 or 8 on 100-TEQFP) | −40..125 | 150 | n/a | M7 250 MHz | up to 4160 KB / 768 KB | TEQFP-100 – BGA-272 | not found | 002-33896 **Rev *A** (2022, Rutronik copy; current is Rev *C) p2, p7, p9 ; p107 SID36/SID38, ordering p182 |
| Infineon | XMC4700/4800 (K suffix) | XMC4700-F144K2048 AA | 6 MultiCAN nodes (classic CAN 2.0B) | −40..125 (K); F = −40..85 | 150 (abs-max only) | n/a | M4F 144 MHz | 2 MB / 352 KB | LQFP-100 – LFBGA-196 | not found | **UNVERIFIED citation:** values come from the HTML datasheet on documentation.infineon.com (no revision or date shown): Table 2 (N[0..5]) ; Table 19 (Temp. Range K). The PDF copy I downloaded was truncated. |
| Infineon | XMC4500 (K suffix) | **UNVERIFIED** orderable (no K part number confirmed; DS says "contact sales") | 3 MultiCAN nodes (classic) | −40..125 (K) | 150 (abs-max) | n/a | M4F 120 MHz | 1 MB / 160 KB | LQFP-100 – LQFP-144 / LFBGA-144 | not found | **UNVERIFIED:** HTML datasheet Table 2 (N0–N2; XMC4504 has none) ; Table 18 |
| Infineon | AURIX TC23x | SAK-TC233LP-32F200F AC | 6 nodes (2 MultiCAN+ modules × 3), CAN FD | −40..125 (SAK); 150 (SAL) | – | AURIX automotive | TC1.6E 200 MHz | 2 MB / 184 KB | TQFP-100 – LFBGA-292 | not found | TC23x **A-step** DS V1.1 (2015-06) p7, p9 Table 1-1 (all 6 nodes pinned on TQFP-100, pp138–179) ; p10 "Tambient −40…+125/+150 °C". Current silicon is AC-step; the orderable's existence comes from an infineon.com part URL only. |
| Infineon | AURIX TC27x | SAK-TC275TP-64F200N DC | 4 nodes (1 MultiCAN+); FD capability per variant not checked | −40..125 (SAK) | 150 | AURIX automotive | 3× TC1.6P 200 MHz | 4 MB / – | LQFP-176 – LFBGA-292 | not found | TC27x DC-step DS V1.0 (2017-01, Farnell 3204903) p8, p10 "CAN Nodes 4" ; p162 Table "TA −40..125 SAK, TJ −40..150" |
| Infineon | AURIX TC3xx (TC375/377 representative) | SAK-TC375TP-96F300W AA (LQFP-176) | TC37x: 8 CAN FD (2×4); TC35x/36x: 8; TC37xEXT/38x/39x: 12 (3×4); TC33x/33xEXT: 4 | SAK −40..125; SAL −40..150 | 150 (SAK) | AURIX automotive | TC1.6.2P 300 MHz (TC37x) | 6 MB / 768–992 KB | LQFP-176 – LFBGA-292 | not found | TC37x DS V1.0 (2020-01, Farnell 3177162) p7 "2 MCMCAN modules with 4 nodes", p10 ; p217 Table 3-3 "TA −40..125 SAK", p218 TJ. SAK/SAL definition: TC37x variants addendum V1.4 p1, CAN "2/2x4" p4. Other members: TC3x China-edition addendum V1.1 (2026-06) pp4–22, TC38x addendum V1.9, TC33xEXT addendum V1.4. |

#### NEAR-MISS (fails one requirement narrowly)
- **TI AM263x (AM2631/2/4, 4 MCAN CAN FD):** only Tj is specified; there is no Ta rating anywhere. Industrial grade A is Tj −40..105, automotive I is Tj −40..125, automotive M is Tj −40..150. The ti.com "−40 to 150" is Tj. AEC-Q100 grade is not stated. Source: SPRSP74F p6, p66. The M grade may reach Ta 125 °C, depending on self-heating.
- **TI AM263Px (8 MCAN):** Tj only. Extended industrial is Tj 125; extended automotive is Tj 150, but flash-in-package parts are limited to 125. Source: SPRSP81E p8.
- **TI F2838x S-suffix (e.g. F28384DPTPS):** Tj −40..125 only. The addendum's "−40 to 125" is Tj (SPRSP14E p91).
- **TI F29H85x T-code parts (e.g. F29H850TU9TZEXR):** Ta −40..105 / Tj 125 (SPRSP93E p12).
- **TI RM46L852 (3 DCAN) and RM57L843 (4 DCAN):** Ta −40..105 (SPNS185C p52; SPNS215C p54).
- **TI TMS570LS0432 (SPNS186C p1) and the TMS570LS0714 PZ-100:** only 2 DCAN, though Ta is 125.
- **TI F2837xD/S (SPRS880P p1):** 2 DCAN; the Q version is Ta 125.
- **TI F28P55x (SPRSP85D):** 2 MCAN only, Ta 125.
- **TI F28003x (SPRSP61C):** 1 DCAN + 1 MCAN = 2.
- **TI MSPM0G351x (SLASF A2C p1, p54):** 2 CAN-FD, Ta 125. This is the highest CAN count in MSPM0.
- **TI AM62P (SPRSP89F p2), an MPU rather than an MCU:** 4 CAN FD but Tj −40..125 only.
- **TI AM243x / AM261x / AM2732:** 2 MCAN each, and Tj-only ratings (AM2732 is Tj 140).
- **TI TM4C129x (SPMS410):** 2 CAN and Ta max 105 (extended), so it fails both requirements.
- **Infineon TRAVEO T2G S-grade parts:** Ta 105. Only E-grade parts pass.
- **Infineon XMC4400:** 2 MultiCAN nodes, though K = −40..125 (HTML DS Table 3/19). XMC4100/4200/4300 have ≤2 nodes (UNVERIFIED, not checked).
- **Infineon XMC1400:** 2 nodes and max 105 °C (UNVERIFIED: search snippet only).
- **Infineon PSOC Control C3:** at most 2 CAN FD (UNVERIFIED: search snippets of the datasheet listing). PSOC 4 / 4 HV / 5LP / 6 were not checked (UNVERIFIED); from memory, none has ≥3 CAN.
- **Infineon AURIX TC4xx (TC4Dx):** Infineon's promo page claims 20 CAN FD nodes + 4 CAN XL, which is a likely pass. The datasheet is behind an NDA and the temperature is unconfirmed, so it is UNVERIFIED.
- **AURIX TC21x/TC22x/TC26x/TC29x and legacy TC1xxx, XC2000, Traveo I, FR/MB91/MB96:** not checked (UNVERIFIED). From memory, TC26x/TC29x are MultiCAN+ with about 4 nodes at SAK 125 °C, which would be likely passes.

#### Caveats on the PASS table
- **F28P65x and F29:** the CAN count comes from each datasheet's device comparison table. I did not confirm all CANs are pinned out on the 100-pin packages.
- **TC3x China edition:** this addendum lists TC334LP/TC336LP as "2/8" and TC333LP as "2/6". These are China-edition (…F300C) codes, so verify the global TC33x variants separately.
- **TC37x addendum (V1.4):** it is a community-forum copy marked "RESTRICTED". The TC37xEXT addendum is the official infineon.com copy.

---

## Renesas + Chinese vendors

I found 17 passing families (some only conditionally): 6 Renesas RH850, 4 general-purpose Chinese parts and 7 from Chinese automotive specialists. Five of them rest partly on product briefs or product pages instead of datasheets, and are marked UNVERIFIED. I handled Renesas myself; two parallel agents covered the Chinese vendors.

- **LCSC stock is "unchecked" for almost everything.** The `wmsc.lcsc.com/ftps/wm/search/global` endpoint returns Access Denied, and the local JLCPCB parts database is empty. The `/ftps/wm/product/detail?productCode=C…` endpoint does work once a C-code is known, which gave the few stock and price figures below.
- **Your leads that were wrong:**
  - RX65N has only 2 CAN, not 3.
  - RX72M has 3 CAN but tops out at Ta 105.
  - GD32H759 has 3 CAN FD but tops out at Ta 105.
  - SemiDrive E3 has no internal flash.
  - The datasheets for Flagchip FC7300 and SemiDrive E3 were not found; those rows rest on product briefs only.

### Passing families (some orderable variant rated Ta ≥ 125 °C and ≥ 3 on-chip CAN)

| Vendor | Family | Passing part number | CAN | Ta | Tj max | AEC-Q100 | Core / MHz | Flash / RAM | Packages (smallest–largest) | Price | LCSC | Citations (CAN; temperature) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Renesas | RH850/F1KM-S4 | R7F7016504ABG-C (BGA233); LQFP Ta125 parts: R7F701A554AFP-C (LQFP100) and others | 8 CAN FD (RS-CANFD) on every package | −40..125 (only parts ending "4", "-C") | 150 | Not stated in the datasheet | G3KH, 240 | 3–4 MB + 128 KB data flash / 384–576 KB | LQFP100–FPBGA272 | — | unchecked | CAN: R01DS0442EJ0100 Rev 1.00, Table 1B.1, p.13. Temp: Table 1B.3, p.18 (BGA Ta125 column) and §3B.2.4, p.237 (Tj 150). LQFP Ta125 parts: R01UH0957EJ0110 Rev 1.10, Table 1.3, p.8 and Notice 2 ("Max Tj 150 while Max Ta 125") |
| Renesas | RH850/F1KM-S1 | R7F7016844AFP-C (LQFP100, 1 MB) | 6 CAN FD on 100-pin; 80-pin 3; 48-pin 1; 64-pin 1 or 3 (table column alignment unclear) | −40..125 (suffix 4) | 150 | Not stated | G3KH, 120 | 512 KB–1 MB / up to 128 KB | LQFP48–LQFP100 | about $7.4–10 (Renesas part page) | unchecked | CAN: R01DS0442EJ0100, Table 1C.1, p.29. Temp: Table 1C.2, p.30 and §3C.2.4, p.338. Renesas's parameter table says "CAN 6 / CAN-FD 0", which conflicts with the datasheet |
| Renesas | RH850/F1KH-D8 | R7F7017144ABG-C (BGA324); R7F7017104ABG-C (BGA233) | 12 CAN FD (324-pin); 8 (176/233-pin), read from column layout | −40..125 (BGA only) | 150 | Not stated | 2× G3KH, 240 | 6–8 MB / about 1 MB | LQFP176 (105 °C only)–BGA324 | — | unchecked | CAN: R01DS0442EJ0100, Table 1A.1, p.4. Temp: Table 1A.2, p.6 and §3A.2.4, p.136 |
| Renesas | RH850/F1K | R7F7016124AFP-C (LQFP144, 6 classic CAN); Premium R7F7016204AFP (LQFP100, 6 CAN FD) | 6–7 classic CAN (RS-CAN), or 6 CAN FD + 1 classic on Premium | −40..125 (suffix 4) | 150 | Not stated | G3KH, 80/120 | 768 KB–2 MB / 32–128 KB + 64 KB | LQFP100–LQFP176 | — | unchecked | R01UH0562EJ0110 Rev 1.10. CAN: Table 1.1, p.73 and Table 1.2, pp.74–75. Temp: Table 1.2 and §40.2.4, p.2790 |
| Renesas | RH850/F1H | R7F7015014AFP (LQFP176) | **UNVERIFIED**: the overview table is an image | −40..125 (suffix 4) | 150 | — | 2× G3M, 240 | 3–6 MB | LQFP176–BGA272 | — | unchecked | Temp: R01DS0234EJ0111 Rev 1.11, §1.2.3 and §1.2.4, p.5 |
| Renesas | RH850/F1L | **UNVERIFIED** | Product page says 1/3/4/6 CAN; the 48-pin part has only 1 (R01DS0214EJ0131) | Product page says up to 125 | — | — | — | — | LQFP48–LQFP176 | — | unchecked | Main datasheet is behind a Cloudflare challenge |
| GigaDevice | GD32A7 (A711/A712; A714) | GD32A712AVT3TB | 8 M_CAN (FD per GigaDevice's product page); LQFP64 has 7; 120 MHz "B" parts 5–6; A714 12 | −40..125 | 150 | Grade 1 per GigaDevice's web page; the datasheet cites only AEC-Q100 ESD and latch-up tests | Cortex-M7, 160 (A714: 320) | 2 MB / 256 KB | QFN56–LQFP176 | — | unchecked | GD32A711_A712 DS Rev 1.2. CAN: Tables 2-1/2-2, pp.7–8. Temp: Tables 3-2/3-3, p.13. A714 has no public datasheet: UNVERIFIED |
| GigaDevice | GD32G553 (grade 3) | GD32G553VET3 | 3 CAN FD on every package | −40..125 only at low power dissipation; 115 at maximum | 135 | None ("industrial") | Cortex-M33, 170 | 512 KB / 128 KB | QFN48–LQFP128 | — | unchecked | GD32G553xx DS Rev 2.1. CAN: Table 2-1, p.13. Temp: Tables 4-2/4-3, pp.111–112. Ordering: Table 6-1, p.177. **Conditional pass** |
| Geehy | G32A14x5 (G32A1465/1445/1425) | G32A1465UAT0MLLT | 3 CAN FD | −40..125 in run mode; the 112 MHz high-speed run mode is limited to Ta 105 | 135 | "AEC-Q100", grade not stated | Cortex-M4F, 112 | 1 MB / 128 KB | LQFP48–LQFP100 | — | unchecked | G32A1465 DS V1.5. CAN and temp: Table 1, p.5. High-speed run limit: Table 6, note 2, p.31. Ordering: Table 53, p.100 |
| Nuvoton | M2A23 | M2A23SG5AC | 3 CAN FD in every variant | −40..125 (suffix C) | 135 | Grade 1 per a distributor brochure; the datasheet states no grade | Cortex-M23, 72 | 256 KB / 24 KB | QFN48–LQFP64 | — | unchecked | DS_M2A23_Series_EN Rev 1.00. CAN: §3.3, p.21. Temp: p.20 and §8.1.3, p.133 |
| Yuntu | YTM32B1ME0 | YTM32B1ME05G0MLHT | 6 CAN FD (FlexCAN) on every package | −40..125 | 150 | "AEC-Q100 qualified", grade not named | Cortex-M33, 120 | 1 MB + 256 KB data flash / 128 KB | LQFP64–LQFP144 | — | unchecked | YTM32B1ME0x DS Rev 2.1. CAN: §5 Table 1, p.12. Temp: §6.1.1, p.14 |
| Yuntu | YTM32B1MD1 | YTM32B1MD14G0MLHT | 3 CAN FD | −40..125 | 150 | "AEC-Q100 qualified" | Cortex-M33, 120 | 512 KB / 64 KB | LQFP64–LQFP100 | — | unchecked | YTM32B1MD1x DS Rev 1.8. CAN: §5 Table 1, p.13. Temp: §6.1.1, p.15 |
| Yuntu | YTM32B1HA0 | YTM32B1HA01G0MLQT | 8 CAN FD (144/176-pin); 6 on the 100-pin MLLT | −40..125 | 150 | "AEC-Q100 qualified" | Cortex-M7 lockstep, 200 | 2.25 MB / 416 KB | LQFP100–LQFP176 | MLLT about $8.45 @1 | MLLT is C51949902, 0 in stock | YTM32B1HA0x DS Rev 1.6. CAN: §5 Table 1, p.16. Temp: §6.1.1, p.18 |
| Flagchip | FC4150 | FC4150F2MBS1P100T1A | 6 FlexCAN (4 on LQFP64); only 3 have FD, and only in the BS1/BS3 variants | −40..125 | 150 | Grade 1 | Cortex-M4F, 150 | up to 2 MB / 256 KB | LQFP64–LQFP176-EP (the 176-EP is not yet AEC-qualified) | — | unchecked | FC4150F2M DS Rev A2. CAN: §1.1.2 and the order-code list inside the PDF. Temp: pp.12–14 and §3.3, p.16 |
| Flagchip | FC7300 | FC7300F4MDS (full order code UNVERIFIED) | 4/6/10 FlexCAN, FD optional | −40..125 | 150 | Grade 1 | Cortex-M7 lockstep, 300 | 4–8 MB / 256–512 KB | LQFP176-EP–BGA320 | — | unchecked | **Product brief only** (PB-FC7300Fxx-V0.1, Table 1, pp.7–8): PARTLY UNVERIFIED |
| Autochips | AC7840x | AC78406HGLA | Up to 4 CAN FD (sub-series 6); sub-series 5 and 3 have 3 | −40..125 ("A" suffix = Grade 1) | not stated | Grade 1 | Cortex-M4F, 120 | 512 KB–1 MB / up to 124 KB | LQFP64–LQFP144 | — | unchecked | AC7840x 数据手册 v1.1. CAN: p.9 and order code, p.11. Temp: pp.9 and 11. Whether all 4 CAN are pinned out on the 64-pin package was not checked |
| ZhiXin | Z20K14xM | Z20K148MCMQLT (Z20K146MCMLLT is also stocked) | "Up to 8 CAN (optional FD)"; per-part count is from the vendor website only (14xMC 8, Z20K144MS 4): UNVERIFIED | −40..125 (M grade) | 135 | Datasheet mentions only AEC-Q100 ESD tests; vendor claims Grade 1 | Cortex-M4F, 160 | up to 2 MB / 256 KB | LQFP64–LQFP144 | Z20K146MCMLLT $6.25; Z20K146MCMQLT $8.09 | Z20K146MCMLLT C20624077 (1 in stock); Z20K146MCMQLT C20624074 (19 in stock) | Z20K14xMC-DS V1.0. CAN: §1.1, p.4. Temp: §2.3 Table 3, p.10 |
| SemiDrive | E3 (E32/E34/E36) | E3206/E3210 (LQFP176), E3430/E3640 (BGA324); full order codes UNVERIFIED | 8 / 16 / 24 CAN FD | Not stated (Grade 1 implies 125) | 150 | Grade 1 | Cortex-R5F lockstep, 400–600 | **No internal flash** (external NOR) / 0.5–4 MB SRAM | LQFP176–BGA324 | — | unchecked | **Preliminary product briefs only**: PARTLY UNVERIFIED |

### Rated by junction temperature only (no ambient spec; does not meet your "orderable Ta ≥ 125" rule as written)
Renesas rates these high-end RH850 parts only by Tj. They can only reach a 125 °C ambient with good thermal design at low power.
- **RH850/U2A:** 7–16 CAN FD channels. Tj 150/160. R01DS0494ED0100 Rev 1.00: Table 1.1, p.3 (ordering, Tj) and §1.4 table (2/3), p.6 (CAN).
- **RH850/U2B:** 8–10 CAN FD. Tj 160. R01DS0492EJ0110 Rev 1.10: ordering, p.2 and Table 1.3, p.5.
- **RH850/U2C:** 4–14 CAN FD plus 1–2 CAN XL. Tj 160. R01DS0510EJ0100: pp.14–15.
- **RH850/P1x-C:** 2–3 M_CAN plus 1 M_TTCAN. Tj 150. R01DS0506ED0100: Table 1.2, p.4.
- **RH850/C1H and C1M:** 4 classic CAN. Tj 150. R01UH0414EJ0160: Table 1.1, p.50.
- **RH850/C1M-A and E2x:** not checked (UNVERIFIED).

### Near misses
- **Renesas RX72M, RX72N, RX66N, RX64M, RX71M:** 3 classic CAN, but the best grade is the G version at Ta −40..105. Datasheets R01DS0332, R01DS0343, R01DS0344, R01DS0173, R01DS0249, features page.
- **Renesas RX65N/RX651:** only 2 CAN, Ta 105 (R01DS0276EJ0240, §1.1).
- **Renesas RX66T, RX26T, RX660, RX671:** 1, 1 (FD), 1 (FD) and 2 CAN respectively, all Ta ≤ 105.
- **Renesas RA8 (RA8M1, RA8T2, RA8P1):** only 2 CAN FD. Some variants are rated Tj 125, but that is junction, not ambient. From Renesas product pages, UNVERIFIED.
- **Renesas RL78/F24:** only 1 CAN FD, although it has a Ta 150 grade. From search results, UNVERIFIED.
- **Renesas Synergy S7G2:** 2 CAN, Ta ≤ 105.
- **GD32H759, H757, H737:** 3 CAN FD, but Ta ≤ 105 and Tj 125.
- **GD32H75E:** 3 CAN FD. A footnote mentions a Ta-125 "grade 3" version, but the only orderable part is grade 7 (Ta 105). Worth watching.
- **GD32A508 and GD32E508:** 3 CAN, Ta ≤ 105.
- **GD32A503 and GD32A513:** Ta 125, but only 2 CAN FD.
- **Artery AT32F455, F456, F457:** 3 CAN (F456 and F457 have FD), Ta 105. From Artery's product page, UNVERIFIED.
- **Artery AT32A403A and AT32A423:** 2 CAN, Ta 105.
- **Nuvoton M460 (M467):** 4 CAN FD, Ta ≤ 105.
- **WCH CH32H417:** 3 CAN, but Ta 85 and Tj 105.
- **HPMicro HPM6700, HPM6400, HPM6200, HPM5300:** 4 CAN FD, but Ta 105 and Tj 125 (HPM6700/6400 confirmed in datasheet Rev 2.7).
- **SemiDrive E31 (E3106, E3118, E3119):** 8–10 CAN FD, but Grade 2 with Tj 125, so ambient tops out around 105.
- **Yuntu YTM32B1MC0, ZhiXin Z20K11xM, Autochips AC781x, ChipON KF32A140:** Ta 125 but only 2 CAN.
- **XHSC HC32A4A0:** 2 CAN, Grade 2.
- **UNVERIFIED leads with no datasheet found:**
  - **ChipON KF32A158:** vendor marketing claims 3 CAN FD; temperature not found (ChipON advertises the KF32A family as Grade 1, −40..125).
  - **Novosense NS800RT737x:** 2 CAN FD plus 1 classic CAN; temperature unknown.
  - **Nations N32A455:** listed at −40..125; Grade 1 vs Grade 2 unclear, CAN count unknown.
  - **Autochips AC7870x:** Grade 1; CAN count not found.
  - **Flagchip FC7240:** no documents found.
  - **CETC58 CKS32K14x:** −40..125 per a third-party article; CAN count unknown.
- **Not checked:** Chipsea, Hangshun HK32, Puya, MindMotion, Geehy APM32A407, BYD BF7006AM, Fudan FM33A, CMSemicon BAT32A.

The downloaded datasheets are in `/tmp/claude-1000/s/611255291146/scratchpad/ds/` (Renesas), `/tmp/claude-1000/s/611255291146/scratchpad/dsA/` (GigaDevice, Geehy, Nuvoton and other general-purpose vendors) and `/tmp/claude-1000/s/611255291146/scratchpad/dsB/` (Chinese automotive vendors).
