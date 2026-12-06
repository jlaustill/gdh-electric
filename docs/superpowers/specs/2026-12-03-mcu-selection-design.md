# MCU module — MCU Selection Decision (restart)

**Status:** MCU + package **locked** (§3). Everything in §6 is explicitly **open**. Not yet a module: no name, version folder, schematic or BOM.
**Decision date:** 2026-12-03 (documented 2026-12-05; the deciding session never wrote it down)
**Author:** Joshua Austill
**License:** CC0 1.0 (per GDH default)
**Supersedes:** the 2026-06-16 STM32H725RGV3 decision and the 2026-07-23 i.MX RT1062 design, both deleted in `164e504` ("remove MCU module work to start fresh"). Read them from git history if needed (`cbe2b46`, `5610210`).

> **Provenance key.** Each claim is marked:
> - **[user]**: the owner's own words or decision.
> - **[DS]**: re-verified on 2026-12-05 against DS13311 Rev 5 (the datasheet filed beside this doc).
> - **[12-03]**: carried from the 2026-12-03 research session, not re-verified.

---

## 1. Why the restart

The earlier attempts started from a long ranked wish-list. This time the owner set **only two requirements, and both are non-negotiable** **[user]**:

> "rated to −40C − 125C MINIMUM, a lower low end and/or a higher high end would be a bonus. Must have at least 3 can bus channels built in. That's it, those are the 100% non negotiables"

How the two rules were applied:
- **Temperature means ambient (Ta), not junction (Tj).** A part rated "Tj 125 °C" can only handle roughly 105 °C of air, which is how the i.MX RT1062 fell short. Parts rated only by Tj were kept as near misses, not passes.
- **The rating must belong to an orderable part number.** A family "spanning" 125 °C does not count. The grade is in the suffix: on STM32H725, `…3` = −40…125 °C and `…6` = −40…85 °C **[DS]**.
- **"3 CAN" means 3 CAN controllers on the chip.** The bus transceivers are separate parts (e.g. `crd-mcp2562`).

## 2. The field

A four-way parallel vendor sweep (ST + Microchip, NXP, Infineon + TI, Renesas + Chinese vendors) found **about 50 families from 9 vendors** that pass both rules, with datasheet citations for every row **[12-03]**.

- **Group A:** ARM Cortex-M parts with free open toolchains (GCC/Clang). 27 families, tabled in full in §7.
- **Group B:** parts that mostly need vendor compilers and tools:
  - AURIX TC2xx/TC3xx. Its SAL grade is **−40…150 °C ambient**, the hottest grade found.
  - SPC58 / MPC57xx PowerPC.
  - RH850.
  - TI C2000 and Hercules.
  - PIC32MK (MIPS).
- **Raw survey:** the four research reports, verbatim with all citations and near misses, are in [`2026-12-03-mcu-selection-research.md`](2026-12-03-mcu-selection-research.md).
- **Shareable view:** group A was also published as a sortable claude.ai artifact, private to the owner: <https://claude.ai/artifact/Y46z7WHNKbgHiFMkD4o13K>. The table in §7 is the durable copy.

Notable near misses: the whole **i.MX RT** line has the CAN count but is rated by junction temperature only. **STM32H723/H730/H733** top out at 85 °C ambient. **NXP S32K142W/144W** are rated 150 °C ambient but have only 2 CAN.

## 3. Decision (locked)

**MCU: STMicroelectronics STM32H725ZG, LQFP144** **[user]**. The owner picked it from the group-A table on 2026-12-03 ("The STM32H725ZG looks perfect … what do you think?") and confirmed it as decided on 2026-12-05: "I had decided on the STM32H725 … and a 22mm square 144 pin footprint."

| Item | Value |
|---|---|
| Orderable part | **`STM32H725ZGT3`**. The full code is derived from the ordering scheme **[DS]** p.278: `Z` = 144 pins, `G` = 1024 KB flash, `T` = LQFP, `3` = −40…125 °C. |
| Core | Arm Cortex-M7, double-precision FPU, 550 MHz headline **[DS]** |
| Memory | 1 MB flash, 564 KB RAM **[DS]** |
| CAN | **3**: FDCAN / TT-FDCAN = **2/1** on the ZGT column of Table 2 **[DS]** |
| Temperature | Range 3: **Ta −40…125 °C** at maximum power dissipation; Tj max 140 °C **[DS]** |
| Package | LQFP144, 0.5 mm pitch. **Body 20 × 20 mm; 22.00 mm across the lead tips** (Table 131: D1/E1 = 20.00, D/E = 22.00 BSC) **[DS]** |
| SVD | Official ST SVD (`STM32H725`, 120 peripherals incl. FDCAN1–3) **[12-03]**. Register code will be generated from the **stm32-rs patched** SVD **[user]**: "generating register code from cnx, use the patched one". |

### "Automotive grade" ≠ AEC-Q100

The STM32H725ZGT3's temperature range is the same as **AEC-Q100 Grade 1** (−40…125 °C ambient). The part is **not AEC-Q100 qualified**: DS13311 calls range 3 "extended industrial" and contains no mention of AEC-Q100 or automotive qualification **[DS]**. Describe it as "**extended industrial, −40…125 °C ambient (Grade-1 temperature range), not AEC-Q100 qualified**". The 2026-06-16 decision recorded the same distinction: the ambient range is a temperature spec, AEC-Q100 is a qualification regime, and the requirement is the former.

### Why the 144-pin package (a correction to 2026-06-16)

The June decision anchored on the 68-pin `STM32H725RGV3` and claimed 3 FDCAN on it. **That was wrong.** Table 2 gives the RGV column **1/1**, i.e. only 2 CAN **[DS]**. Every package from 100 pins up has all three; LQFP144 does, and it is hand-solderable with no BGA fan-out. Never use the 68-pin package for this module.


### Variant review (2026-12-05) — ZGT3 confirmed **[user]**

Re-checked to confirm `STM32H725ZGT3` is the best STM32H7x5 variant. Choosing a variant **cannot fix the 125 °C thermal ceiling** (§4.2): the clock and voltage-scaling level set the power, and the package changes θJA by at most ~15%.

| Axis | Choice | Why |
|---|---|---|
| H725 vs **H735** | **H725** | Same die, pinout and thermals. The H735 adds an AES/HASH accelerator, OTFDEC and **Secure access mode** (ST Root Secure Services: a private key unique to each chip, for locked firmware installation) **[DS13312 Rev 4]**. Lock-down capability works against a CC0 right-to-repair module, and software AES has ample headroom at CAN rates (estimate). On 2026-12-05 the H735ZGT3 was out of stock at ST eStore and on Findchips (15-week lead time). |
| Flash E vs **G** | **G (1 MB)** | The 512 KB part saves little; the anti-landfill rule favors more. The H735 only exists as xG. |
| Package | **LQFP144** | See below. |

Packages with all 3 CAN and a range-3 option (WLCSP115 has no extended range, Table 2 note 3 **[DS]**):

| Package | GPIO | θJA °C/W | θJB °C/W | Range 3 in distribution (2026-12-05) |
|---|---|---|---|---|
| LQFP100 (VGT3) | 67 | 43.8 | 19.8 | ST lists it active, no distributor stock |
| TFBGA100 (VGH3) | 74 | 43.2 | 24.8 | LCSC C6303469 listed, 0 stock **[12-03]** |
| **LQFP144 (ZGT3)** | **97** | **44.8** | **24.4** | **Yes: ST eStore, DigiKey** |
| UFBGA169 (AGI3) | 121 | 38 | 18 | Active, no distributor stock; 0.5 mm-pitch BGA needs HDI |
| LQFP176 | 119 | 48.3 | 29.1 | No range-3 part found |

GPIO counts and θ values are from Table 2 and Table 139 **[DS]**. LQFP100 gains only 2% on θJA, and LQFP176 is worse. The BGAs gain ~15% but aren't stocked in range 3 and aren't hand-solderable. LQFP144 is the stocked, hand-solderable part with the most I/O.

**Drop-in alternate: `STM32H735ZGT3`.** It is pin-compatible, so it fits the same board if someone needs hardware crypto. It has its own SVD (stm32-rs `devices/stm32h735.yaml`), so register code must be regenerated for it.

### ⚠️ Part-number traps

- **`STM32H725ZGT6` is the 85 °C part**, and it is what LCSC lists (C730156) **[12-03]**. A value-substitution or BOM-matching tool will happily offer it. It fails the temperature requirement. Reject any `…6` suffix.
- The 68-pin `STM32H725RGV3` (LCSC C5271074 **[12-03]**) has the right temperature grade but only 2 CAN **[DS]**.

## 4. Consequences the design must honor

### 4.1 Core supply must be the on-chip SMPS

At VOS1 (400 MHz) the junction limit is **140 °C on the SMPS** and **125 °C on the LDO** (Table 14). The 140 °C figure applies only to temperature-range-3 parts **[DS]**. At 125 °C ambient the LDO leaves zero self-heating headroom, so the module **must** use the SMPS step-down: an inductor on VLXSMPS, pins 15–17 on LQFP144 **[DS]**.

### 4.2 Thermal budget at 125 °C caps the clock well below 400 MHz

| Quantity | Value | Source |
|---|---|---|
| Headroom | 140 − 125 = **15 °C** | **[DS]** Table 14 |
| θJA, LQFP144 (JEDEC test board) | **44.8 °C/W** | **[DS]** Table 139 |
| Power budget | 15 / 44.8 ≈ **0.33 W**: ≈ 100 mA at 3.3 V, ≈ 93 mA at 3.6 V | derived |
| VOS1 400 MHz worst-case IDD, SMPS, Tj 140 | **160 mA** (peripherals off) to **200 mA** (all on) = 0.53–0.72 W at 3.3–3.6 V → **+24…32 °C**, Tj ≈ 149–157 °C, **over the limit** | **[DS]** Table 24 |
| VOS2 200–300 MHz, peripherals off | 110 mA = 0.36–0.40 W → +16…18 °C, over | **[DS]** Table 24 |
| VOS3 170 MHz | 74 mA (peripherals off) = 0.24–0.27 W → +11…12 °C, **fits**; 93 mA (all on) = 0.31–0.33 W → +14…15 °C, **zero margin at 3.6 V** | **[DS]** Table 24 |

So, **at worst case on a JEDEC board, at 125 °C ambient the H725 is at best a ~170 MHz part, with essentially no margin left.** Three things make this worse:
- **Supply voltage:** Table 24 gives typical values at 3 V, but its maxima are only tied to the Table 13 operating conditions (VDD up to 3.6 V), so the calculation above spans 3.3–3.6 V.
- **Extrapolated maxima:** Table 24 footnote 3 says ST *extrapolated* the SMPS maxima from LDO consumption; they were not measured.
- **I/O current:** the table is CoreMark from ITCM/DTCM with all I/O in analog mode, so I/O drive current comes on top.

Three things improve it:
- **Typical silicon** draws far less: 47–72 mA typical on the SMPS at 400 MHz.
- **A module with solid ground planes**, soldered to a carrier, sheds heat better than the JEDEC board. Perhaps ~300 MHz **[12-03, estimate]**.
- **Dynamic scaling:** run fast when the module is cool and drop the VOS level when it is hot.

**Decision D1 [user, 2026-12-06]:** the ~170 MHz figure assumes the MCU is the only heat source; with the 3V3 hole loaded it holds only with the hole derated (500 mA to Ta 120 °C, published as 225 mA at 125 °C until the oven soak), see `2026-12-05-mcu-power-path-parts.md` §0 and §3.7 [Final review fix, 2026-12-06: pointer added].

Below 105 °C junction the full 520/550 MHz (VOS0) is available **[DS]**.


### 4.3 Thermal policy: closed loop on the on-chip sensor **[user, 2026-12-05]**

The module does not promise a fixed clock at 125 °C. Bare-metal firmware reads the H725's **digital temperature sensor (DTS)**, which measures the junction **[DS §3.21]**:
- **Scaling:** run VOS0 (up to 550 MHz) when cool, and step the voltage-scaling level and clock down as the junction temperature rises.
- **Threshold:** above Tj 30 °C the DTS offset error is **−7…+2 °C** **[DS Table 95]**, so a reading can be up to 7 °C low. Throttle at a **reading of ≤ 133 °C** to guarantee Tj ≤ 140 °C. The VOS0 105 °C limit needs the same 7 °C margin.
- **Board:** heat leaves an LQFP through its leads (θJB 24.4 °C/W), so solid ground planes and ground connections into the carrier matter more than the package choice.
- **Validation:** on the first build, run a 125 °C oven soak logging DTS readings against clock speed (the same pattern as the crd-mcp2562 24 h soak).

## 5. Considered, not chosen

These were the assistant's suggestions in the 12-03 session. The owner did not adopt them; they are recorded so they aren't re-proposed blind.
- **STM32G474:** 3 FD CAN and 170 MHz at 125 °C with far less heat. 3,326 in stock at LCSC (G474RBT3, $4.08) **[12-03]**. It was raised because the H725's guaranteed 125 °C performance (§4.2) is about the same; the H725 wins on RAM, the M7 core, and headroom whenever it isn't 125 °C.
- **"Require a free, open toolchain" as the next cut:** proposed, never answered. The H725 sits in group A, so the choice is consistent with it either way.

## 6. Open items (explicitly NOT decided)

- ~~O1 — Sourcing vs the LCSC rule.~~ **Resolved 2026-12-05 [user]:** the MCU is exempt from the LCSC-only rule. "LCSC isn't likely to stock a truly automotive grade part for the MCU, if they do, bonus, if not, I can use pcbway or some other manufacturer." Never accept the LCSC-listed `STM32H725ZGT6` (85 °C) as a substitute. Channel check on 2026-12-05: [ST eStore](https://estore.st.com/en/stm32h725zgt3-cpn.html) in stock at $15.10 (1–9 pcs) to $8.28 (≥1,080); [DigiKey](https://www.digikey.com/en/products/detail/stmicroelectronics/STM32H725ZGT3/18085495) 8 in stock at $14.98.
- ~~O2 — Thermal operating point.~~ **Resolved 2026-12-05 [user]:** closed-loop DTS throttling (§4.3), validated by a 125 °C oven soak on the first build.
- ~~O3 — Firmware burden.~~ **Resolved 2026-12-05 [user]:** "now I'm finished up [svd2cnx], so this is no longer a concern, everything will be bare metal going forward." Firmware is bare metal on cnx register code generated from the stm32-rs patched SVD; there is no vendor HAL, CubeMX or RTOS dependency.
- ~~O4 — SVD home.~~ **Resolved 2026-12-05 [user]:** commit it in this repo at module level (the chip's register map is not tied to a board revision): `modules/mcu-stm32h725/registers/`, holding the stm32-rs patched SVD, the generated `.cnx` and `svd2cnx-report.md`. svd2cnx stamps the SVD's sha256 into its output, so the committed SVD lets anyone regenerate and verify it even if stm32-rs is gone. **Before committing the SVD:** verify its license (it derives from ST's file, reported as Apache-2.0 on 12-03, not re-verified) and add the folder's own license notice, since it is not CC0. Spec Part 2 §1 also needs an amendment to allow a module-level folder beside the version folders.
- **O5 — Toolchain dependency on cnx.** The `svd2cnx` design is merged (smeltworks/cnx#2589). On 2026-12-05 the tracking issue [smeltworks/cnx#2582](https://github.com/smeltworks/cnx/issues/2582) and epic #2585 were still open on GitHub. Per the cnx rule, there is no local workaround script; register code comes only from `svd2cnx`.
- ~~O6 — Module name.~~ **Resolved 2026-12-05 [user]:** `modules/mcu-stm32h725/`, first version `v0.0.1`. The name follows `crd-mcp2562` (role plus chip) and stays valid with the H735 alternate. The on-module vs carrier split is still open, as part of the footprint work.
- **O7 — Datasheet supplier code.** The spec names datasheets `<ManufacturerPart>_<SupplierCode>.pdf`. Keep `datasheets/STM32H725ZGT3.pdf` until PCBWay or another assembler quotes the part, then add the distributor part number they buy.

## 7. Group A — full comparison table (as of 2026-12-03)

All rows are **[12-03]**, from the research reports in [`2026-12-03-mcu-selection-research.md`](2026-12-03-mcu-selection-research.md). Exceptions: the H725 row's CAN count and temperature were re-checked **[DS]**.
- **Every max rating in group A is 125 °C.** The hotter ambient grades found (AURIX SAL at 150 °C, SPC58NN at 140 °C) are all in group B.
- **† = the source didn't say whether the clock is derated when hot.**
- **"not checked" LCSC = unknown, not zero.**

| Vendor | Family | Example part | CAN | Pins · packages | Min rated | Max rated | MHz @ 125 °C | LCSC (2026-12-03) | Status | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| ST | STM32G473 / G474 / G483 / G484 | `STM32G474RET3` | 3 FD, every package | 48–128 · UFQFPN48, LQFP48 to LQFP128 | −40 °C @ 170 MHz | 125 °C @ 170 MHz | 170 | G474RBT3 · C1235414 · 3,326 @ $4.08 | pass | Cortex-M4F. Suffix 3 = Ta −40…125, Tj 130. G474RET3 (C1236669) shows 0 stock. DS12288 Rev 6, Tables 2 and 124. |
| ST | STM32G55x / G56x | `STM32G564RET3` | 3 FD, every package | 40–128 · UFQFPN40 to LQFP128 | −40 °C @ 280 MHz | 125 °C @ 240 MHz | 240 | not checked | pass | Cortex-M33. 280 MHz needs Tj ≤ 105 °C. Tj 140. New in 2026 (DS14920 Rev 1); distributor availability not confirmed. |
| ST | **STM32H725 / H735** | `STM32H725ZGT3` | 3 FD (2 FDCAN + 1 TT-FDCAN) | 100–176 · TFBGA100, WLCSP115, LQFP100 to 176, UFBGA176. The 68-pin package has only 2 CAN | −40 °C @ 550 MHz | 125 °C @ 400 MHz | 400 | H725VGH3 · C6303469 · 0 @ $19.90 | pass | Cortex-M7. 520/550 MHz needs Tj ≤ 105 °C. Tj 140 on the SMPS supply only. H735 adds crypto. DS13311 Rev 5. |
| ST | STM32F413 / F423 | `STM32F413ZHT3` | 3 classic (bxCAN) | 48–144 · UFQFPN48, WLCSP81, LQFP64 to 144, UFBGA144 | −40 °C @ 100 MHz | 125 °C @ 100 MHz | 100 | F413CHU3TR · C3227333 · 0 @ $20.93 | pass | Cortex-M4F. The datasheet gives Tj max as 130 in one table and 125 in another. DS11581 Rev 8. |
| NXP | S32K14x (K144 / K146 / K148) | `FS32K146HAT0MLQT` | 3 (FD on 1, 2 or 3) | 48–176 · LQFP48 (K144) to LQFP176 (K148) | −40 °C @ 80 MHz | 125 °C @ 80 MHz | 80 | FS32K146HAT0MLQT · C427701 · 300 @ $7.22 | pass | Cortex-M4F. The 112 MHz mode is not allowed on the 125 °C (M) grade. Tj 135. 3-CAN bond-out on 48-pin not checked. S32K1XX Rev 15. |
| NXP | S32K3xx (K310 to K389) | `S32K344EHT1MPBST` | 3–12 FD (K344: 6) | 48–437 · LQFP48 (K310/311, 3 CAN) to 437-BGA (K389); K344 in 172-HDQFP | −40 °C @ 160 MHz (K344) | 125 °C @ 160 MHz (K344) | 160 † | S32K344EHT1MPBST · C5201242 · 61 @ $24.02 | pass | Cortex-M7 lockstep; family spans 120–320 MHz. Tj 150. No 150 °C ambient grade exists. S32K3XX Rev 14. |
| NXP | S32K39 / K37 / K36 | `S32K396EHT1MKUST` | 6 FD | 176–289 · LQFP176-EP, 289-BGA | −40 °C @ 320 MHz | 125 °C @ 320 MHz | 320 † | S32K396 · C22731942 · 0 @ $56.61 | pass | 3× Cortex-M7. Tj 150. S32K396 DS Rev 5. |
| NXP | MCX E31 / E32 | `MCXE317MPB` | 3–6 FD (E315/316: 3, E327: 4, E31B/E32B: 6) | 48–172 · LQFP48 (E315/316) to 172-HDQFP | −40 °C @ 160 MHz | 125 °C @ 160 MHz | 160 † | not checked | pass | Cortex-M7 at 120 or 160 MHz by part. Industrial, not AEC. Tj 135; a 2026 PCN cut Ta from 135 to 125. MCXEP172M160FB0 Rev 5.1. |
| NXP | MCX E24x | `MCXE247VLQ` | 3 (FD on 1, 2 or 3) | 48–144 · LQFP48 to LQFP144 | −40 °C @ 112 MHz | 125 °C, normal run mode only | Run mode only | not checked | conditional | 125 °C only in normal run mode and only while Tj ≤ 125, so almost no self-heating headroom; 112 MHz needs ≤ 105 °C. Distributors list it as 105 °C. MCXEP144M112F70 Rev 2. |
| Infineon | TRAVEO T2G CYT2B7 (also B6, B9, BL) | `CYT2B75CADQ0AZEGS` | 6 FD (5 on 64-pin; B6: 3–4, B9/BL: 5–8) | 64–176 · LQFP64 to LQFP176 | −40 °C @ 160 MHz | 125 °C @ 160 MHz | 160 † | not checked | pass | Cortex-M4F plus a 100 MHz M0+. Only the E grade reaches 125 °C; S grade is 105. Tj 150. 002-18043 Rev *N. |
| Infineon | TRAVEO T2G CYT4BF (also 3BB, 4BB) | `CYT4BF8CEDQ0AEEGS` | 10 FD (3BB/4BB: 7–8) | 176–320 · TEQFP176, BGA272, BGA320 | −40 °C @ 350 MHz | 125 °C @ 350 MHz | 350 † | not checked | pass | 2× Cortex-M7 plus M0+, 8 MB flash. E grade only. Tj 150. 002-21617 Rev *P. |
| Infineon | TRAVEO T2G CYT3DL | `E-grade code not extracted` | 4 FD | 216–272 · TEQFP216, BGA272 | −40 °C @ 240 MHz | 125 °C @ 240 MHz | 240 † | not checked | pass | Cortex-M7 cluster/graphics part. E grade only. 002-27763 Rev *L. |
| Infineon | XMC7200 | `XMC7200-F176K8384AA` | 10 FD | 176–272 · TEQFP176, BGA272 | −40 °C @ 350 MHz | 125 °C @ 350 MHz | 350 † | not checked | pass | Industrial sibling of CYT4BF; −40…125 is its only grade. Tj 150. 002-33522 Rev *C. |
| Infineon | XMC7100 | `XMC7100-F100K2112AA` | 8 FD (7–8 on 100-pin) | 100–272 · TEQFP100 to BGA272 | −40 °C @ 250 MHz | 125 °C @ 250 MHz | 250 † | not checked | pass | Cortex-M7. Tj 150. Cited from 002-33896 Rev *A; current is Rev *C. |
| Infineon | XMC4700 / XMC4800 (K suffix) | `XMC4700-F144K2048 AA` | 6 classic (MultiCAN) | 100–196 · LQFP100 to LFBGA196 | −40 °C @ 144 MHz | 125 °C @ 144 MHz | 144 † | not checked | partly unverified | Cortex-M4F. K suffix = 125 °C, F = 85 °C. Cited from an undated HTML datasheet. |
| Infineon | XMC4500 (K suffix) | `No K-grade part number confirmed` | 3 classic (MultiCAN) | 100–144 · LQFP100, LQFP144, LFBGA144 | −40 °C @ 120 MHz | 125 °C @ 120 MHz | 120 † | not checked | partly unverified | Cortex-M4F. Datasheet says to contact sales for the K grade. XMC4504 has no CAN. |
| GigaDevice | GD32A7 (A711 / A712) | `GD32A712AVT3TB` | 8 FD (7 on LQFP64; 120 MHz B parts: 5–6) | 56–176 · QFN56 to LQFP176 | −40 °C @ 160 MHz | 125 °C @ 160 MHz | 160 † | not checked | pass | Cortex-M7. Tj 150. Web page says AEC-Q100 Grade 1; datasheet lists only ESD and latch-up tests. A714 (12 CAN, 320 MHz) has no public datasheet. DS Rev 1.2. |
| GigaDevice | GD32G553 | `GD32G553VET3` | 3 FD, every package | 48–128 · QFN48 to LQFP128 | −40 °C @ 170 MHz | 125 °C at low power only; 115 °C at full | 170 | not checked | conditional | Cortex-M33. Reaches 125 °C only at low power dissipation. Industrial, Tj 135. GD32G553xx DS Rev 2.1. |
| Geehy | G32A14x5 (1425 / 1445 / 1465) | `G32A1465UAT0MLLT` | 3 FD | 48–100 · LQFP48 to LQFP100 | −40 °C @ 112 MHz | 125 °C, normal run mode only | Below 112 | not checked | conditional | Cortex-M4F. 112 MHz high-speed mode is limited to 105 °C; normal-run clock not captured. AEC-Q100 claimed, grade not stated. Tj 135. DS V1.5. |
| Nuvoton | M2A23 | `M2A23SG5AC` | 3 FD, every variant | 48–64 · QFN48 to LQFP64 | −40 °C @ 72 MHz | 125 °C @ 72 MHz | 72 † | not checked | pass | Cortex-M23, 256 KB flash. Suffix C = 125 °C, Tj 135. Grade 1 per a distributor brochure only. DS Rev 1.00. |
| Yuntu | YTM32B1ME0 | `YTM32B1ME05G0MLHT` | 6 FD, every package | 64–144 · LQFP64 to LQFP144 | −40 °C @ 120 MHz | 125 °C @ 120 MHz | 120 † | not checked | pass | Cortex-M33, 1 MB flash. AEC-Q100, grade not named. Tj 150. DS Rev 2.1. |
| Yuntu | YTM32B1MD1 | `YTM32B1MD14G0MLHT` | 3 FD | 64–100 · LQFP64 to LQFP100 | −40 °C @ 120 MHz | 125 °C @ 120 MHz | 120 † | not checked | pass | Cortex-M33, 512 KB flash. Tj 150. DS Rev 1.8. |
| Yuntu | YTM32B1HA0 | `YTM32B1HA01G0MLQT` | 8 FD (6 on 100-pin) | 100–176 · LQFP100 to LQFP176 | −40 °C @ 200 MHz | 125 °C @ 200 MHz | 200 † | HA0 100-pin · C51949902 · 0 @ $8.45 | pass | Cortex-M7 lockstep, 2.25 MB flash. Tj 150. DS Rev 1.6. |
| Flagchip | FC4150 | `FC4150F2MBS1P100T1A` | 6 (4 on LQFP64); FD on 3, BS1/BS3 parts only | 64–176 · LQFP64 to LQFP176-EP (176-EP not yet AEC-qualified) | −40 °C @ 150 MHz | 125 °C @ 150 MHz | 150 † | not checked | pass | Cortex-M4F. AEC-Q100 Grade 1. Tj 150. DS Rev A2. |
| Flagchip | FC7300 | `FC7300F4MDS (full code unverified)` | 4 / 6 / 10 (FD optional) | 176–320 · LQFP176-EP to BGA320 | −40 °C @ 300 MHz | 125 °C @ 300 MHz | 300 † | not checked | partly unverified | Cortex-M7 lockstep, Grade 1. Product brief only; no datasheet found. |
| Autochips | AC7840x | `AC78406HGLA` | 3–4 FD (sub-series 6: 4; 5 and 3: 3) | 64–144 · LQFP64 to LQFP144 | −40 °C @ 120 MHz | 125 °C @ 120 MHz | 120 † | not checked | pass | Cortex-M4F. A suffix = Grade 1. 4-CAN bond-out on 64-pin not checked. Chinese-language DS v1.1. |
| ZhiXin | Z20K14xM | `Z20K148MCMQLT` | Up to 8 (FD optional) | 64–144 · LQFP64 to LQFP144 | −40 °C @ 160 MHz | 125 °C @ 160 MHz | 160 † | Z20K146MCMQLT · C20624074 · 19 @ $8.09 | partly unverified | Cortex-M4F. Tj 135. Per-part CAN count from the vendor site only. Vendor claims Grade 1; datasheet lists only ESD tests. DS V1.0. |
