# mcu-stm32h725 — circuit blocks (2026-12-05)

This doc fixes the circuit around the STM32H725ZGT3 (LQFP144). Tasks 2–5 of the component-selection plan
(`docs/superpowers/plans/2026-12-05-mcu-component-selection.md`) search for parts against the rows in §4.
Companion to `2026-12-05-mcu-footprint-design.md` (form factor, pins, crystals §5, power input §6) and
`2026-12-03-mcu-selection-design.md` (thermal §4).

**Provenance key:**
- **[user]**: the owner decided it.
- **[DS]**: read from DS13311 Rev 5 (November 2023).
- **[AN5419]**: read from AN5419 Rev 3 (January 2026).
- **[RM0468]**: read from RM0468 Rev 3 (December 2021).
- **[AN2867]**: read from AN2867 Rev 25 (October 2026).
- **[MB1364]**: read from the NUCLEO-H723ZG schematic, MB1364 revision E-01 (16-Oct-2019).
- **[inferred]**: Claude derived it from the sources and did not read it in them. The reasoning is given.
- **[proposed]**: Claude's proposal, not yet confirmed by the owner.
- **[user, 2026-12-06]**: the owner approved or decided it on 2026-12-06 (component-selection batch, decisions D1–D5 and the approvals of items 6–13).

## 1. Owner decisions [user, 2026-12-05]

1. **No ESD/TVS on the 100 broken-out GPIO.** What to protect against depends on what each pin is wired to, so
   it is the carrier's or the connected module's job. The module's own external ports, VIN and USB-C, are
   protected.
2. **No status/power LED.** Doctrine puts LEDs on carriers.
3. **Headers are not part of the module.** The end user fits them, so there is no header task.
4. **3V3 pin budget: 500 mA for external parts** "if possible", on top of the MCU's own worst case. This sizes
   the regulator in Task 2 (§5).

Already decided before this task (not reopened): direct SMPS core supply, PDR_ON strapped to VDD, the two
crystals, VIN 5 V diode-ORed with VBUS into one 3.3 V regulator that also feeds the 3V3 pin, and VBAT, VREF+,
NRST, BOOT0 and PA11/PA12 broken out to holes (footprint doc §3, §5, §6; selection doc §4.1).

## 2. Sources and what each is used for

| Source | Used for | Caveat |
|---|---|---|
| DS13311 Rev 5 (`modules/mcu-stm32h725/v0.0.1/datasheets/STM32H725ZGT3.pdf`) | Pin list (Table 8), ratings, SMPS component table (Table 16), currents (Table 24) | The SMPS current maxima in Table 24 are extrapolated from LDO data (footnote 3) |
| AN5419 Rev 3 | Supply-pin components (Table 2, pp. 7–8), direct-SMPS circuit (Figure 5, p. 10), BOOT0 (Figure 19, p. 30) | Figure 5 calls for **X5R**, which is rated only to +85 °C. The module uses X7R/X7S/X8R (or C0G) instead, never X5R (125 °C floor) |
| RM0468 Rev 3 | Supply configuration in firmware (§6.4.1, §6.8.4), LSEDRV encoding (RCC_BDCR) | — |
| AN2867 Rev 25 | Crystal load-capacitor formula (§3.3, p. 12–13) | — |
| MB1364 E-01 (NUCLEO-H723ZG) | NRST, BOOT0, PDR_ON, VBAT, VDDA/VREF+ and VDD decoupling values | **Not an SMPS reference.** It is wired for the LDO: VDDLDO tied to VDD, 2 × 2.2 µF on VCAP, no inductor (sheet 4). Its symbol's pin numbers are not the H725 Table 8 numbers (it shows NRST 25, BOOT0 138, PDR_ON 143; Table 8 gives 27, 135, 142). Only its component values are used here, never its pin numbers |

The STM32H735G-DK, the other board AN5419 §8 names (p. 36), would have been an SMPS cross-check. Its
schematic was not reachable by guessed st.com URLs (404), so AN5419 Figure 5 and DS13311 Figure 17 are the
SMPS references.

## 3. Core supply: direct SMPS

The SMPS output is the core supply. VFBSMPS, all three VCAP pins and all three VDDLDO pins are one node
(VCORE), and the LDO is off. AN5419 Figure 5 (p. 10, checked at 300 dpi) and DS13311 Figure 17, left
(p. 120), show the same wiring. AN5419 Table 2 (p. 7): "When the LDO is not used, no capacitor is required.
Connect VDDLDOx to VCAP."

**Firmware obligation.** At power-on reset the SMPS (1.36 V) and the LDO both start, so any wiring boots
**[RM0468 §6.4.1, p. 238]**. Firmware must then write the direct-SMPS setting into PWR_CR3 (LDOEN = 0,
SDEN = 1) before raising VOS or the clock. The lower byte is **write-once per power-on reset**: an invalid
or wrong value locks the register until a power cycle **[RM0468 §6.8.4, p. 287]**. A board whose firmware gets this
wrong can still be recovered: a power cycle clears the lock, and BOOT0 high starts the ROM bootloader.
AN2606 Rev 71 (Table 143 "Power" row, p. 336; Table 144, p. 341) records that bootloader V9.2 on H72x/73x writes PWR_CR3 itself and locks it,
fixed in V9.3. After a session with an older bootloader, the application cannot set PWR_CR3 until the next
power cycle.

## 4. Circuit blocks

Capacitor dielectric for every MLCC below: X7R, X7S or X8R (C0G where stated; never X5R, which stops at +85 °C), AEC-Q200, −40…+125 °C
(plan Global Constraints). **"Effective"** means the capacitance left at the stated DC bias and +125 °C, from
the manufacturer's curves (Task 4). Where ST gives no tolerance, the minimum effective value is
**[inferred]** as 80 % of nominal. That is the ±20 % band DS13311 Table 15 allows for VCAP, the only tolerance
ST states for a supply capacitor.

| # | Block | LQFP144 pins (Table 8) | Circuit and values | Requirement each part must meet | Source |
|---|---|---|---|---|---|
| B1 | VDD decoupling | VDD: 7, 13, 19, 32, 42, 56, 71, 79, 92, 106, 119, 129, 144 (13 pins) | One 100 nF per VDD pin, at the pin (13 total). One **10 µF** bulk on the VDD net **[user, 2026-12-06; was 4.7 µF, passives consolidation]** | 100 nF: effective ≥ 80 nF at 3.3 V **[inferred]**. Bulk: effective ≥ 3.8 µF at 3.3 V **[inferred]**; the 10 µF part is chosen because a 4.7 µF X8R reaches only ≈ 3.6 µF at 150 °C (`2026-12-05-mcu-passives.md` §7). Rated ≥ 10 V **[proposed]** | AN5419 Table 2, p. 7; §7.4, p. 34. MB1364 sheet 4 (C60 4.7 µF + 10 × 100 nF) |
| B2 | Ground | VSS: 6, 12, 18, 33, 41, 55, 69, 80, 89, 104, 118, 128, 141 (13 pins) | Each VSS pin straight to a solid ground plane through its own via. No part | Ground pins within 50 mV of each other | DS Table 10, p. 114. AN5419 §7.3–7.4, p. 34; §9.3, p. 38 |
| B3 | SMPS input | VDDSMPS: 16 | VDDSMPS tied to VDD. **[user, 2026-12-06]** 10 µF + 10 µF at the pin (was 10 µF + 4.7 µF; passives consolidation, AN5419 option 4). AN5419 contradicts itself on the option names: Table 2 calls 10 + 4.7 µF "best performance", but Figure 5 labels it option 2 and makes option 4 10 + 10 µF. Either pair meets DS Table 16. ST's characterization part is 4.7 µF, ESR 100 mΩ | Total effective ≥ 4.7 µF at 3.3 V **[inferred from DS Table 16]**. ESR ≤ 100 mΩ. Rated ≥ 10 V **[proposed]** | DS §3.7.1, p. 27 ("must be kept at the same voltage level as VDD"). AN5419 Table 2, p. 7; Figure 5, p. 10. DS Table 16, p. 120 |
| B4 | SMPS switch node | VLXSMPS: 15 | 2.2 µH from VLXSMPS to the VCORE node. 220 pF from VLXSMPS to VSSSMPS (LQFP/BGA only) | **Inductor:** 2.2 µH. DCR ≤ 110 mΩ (AN5419 governs, being tighter than DS's 150 mΩ; ST does not say typical or maximum, so treat it as maximum **[proposed]**). Isat ≥ 1.7 A (30 % drop) at 25 °C per ST, **and Isat ≥ 1.7 A at 125 °C, or an owner-accepted lower figure of at least 1.0 A** **[proposed; corrected in Task 4 fix round 1 from "comfortably above ≈ 0.5 A"]**. The steady peak is only ≈ 0.5 A (0.43 A + half of a ≈ 0.15 A ripple), but two cases set the floor. At start-up the VDDSMPS inrush is up to 420 mA (DS Table 18, p. 121), which is ≈ 1.0 A on the inductor side **[inferred]**. Under a fault the SMPS current limit sets the peak, and neither DS13311 nor AN5419 publishes it, so ST's 1.7 A is the only stand-in. ~~TDK does not publish hot Isat for the Task 4 pick (`2026-12-05-mcu-passives.md` §3).~~ TDK's product page publishes reference curves at 110 and 150 °C for the Task 4 pick, which TDK does not guarantee, and they pass [to-do 3, 2026-12-11] (`2026-12-05-mcu-passives.md` §3). Operating range covers Ta 125 °C plus self-heating. Rated current ≥ 1.4 A (40 °C rise). Shielded. Switching frequency is 2.4 MHz ± 10 %. AEC-Q200. **220 pF:** C0G **[proposed]**, rated ≥ 25 V **[proposed]**, AEC-Q200 | AN5419 Table 2, p. 7; Figure 5, p. 10. DS Table 16, p. 120; Table 17 note 1, p. 121 |
| B5 | Core supply node (VCORE) | VFBSMPS: 17. VCAP: 68, 103, 140. VDDLDO: 70, 105, 143 | All seven pins on one node **[KiCad plan Task 4, 2026-12-06: was "nine"; the list gives 1 + 3 + 3]**. 2 × 10 µF at VFBSMPS, at the inductor. 100 nF at each VCAP pin. VDDLDO gets no capacitor. 100 nF on all three VCAPs, per AN5419 Table 2's LDO-disabled wording (p. 8): "100 nF close to each VCAP pin". AN5419 Figure 5 note 2 and DS Table 15 note 1 show only two, and Table 8 does not say which LQFP144 VCAP is "VCAP3" | 10 µF: total effective ≥ 10 µF at 1.40 V (VOS0 maximum, DS Table 13) **[inferred from DS Table 16]**. ESR ≤ 20 mΩ each (DS; AN5419 states 5 mΩ for its parts). 100 nF: effective ≥ 80 nF at 1.4 V **[inferred]**. Rated ≥ 6.3 V **[proposed]** | AN5419 Table 2, pp. 7–8; Figure 5, p. 10. DS Figure 17 and Table 16, p. 120; Table 13, p. 117 |
| B6 | SMPS ground | VSSSMPS: 14 | To the ground plane, with the shortest loop through the B3 input capacitors, the B5 10 µF capacitors and the 220 pF | No part | AN5419 Figure 5, p. 10. Layout rule **[inferred]** from the SMPS current loop |
| B7 | Analog supply | VDDA: 36. VSSA: 34 | VDD → ferrite bead → VDDA, with 2.2 µF + 100 nF at the pin **[user, 2026-12-06; raised from 1 µF in Task 4 fix round 2, R13]**. VSSA joins the ground plane at the VDDA capacitors **[proposed]**. MB1364 uses a 0 Ω link (R37) where AN5419 allows a bead | **Bead:** AEC-Q200. DC rating ≥ 100 mA at 125 °C **[proposed]**. DCR ≤ 1 Ω. **Drop at the VDDA load (≤ ~10 mA, §5): ≤ 25 mV [inferred; corrected in Task 4 fix round 1, was ≤ 10 mV].** The reason for the change is damping. The bead acts as ≈ 3.6 µH at these frequencies. With the VDDA capacitors it resonates at ≈ 52–63 kHz, with Q ≈ 8–10 when undamped. A ≈ 2 Ω resistor in series with the bead damps it (`2026-12-05-mcu-passives.md` §4). With 2.0 Ω plus 0.15–0.22 Ω of bead DCR, 10 mA drops ≈ 22 mV. High impedance from 2.4 MHz (SMPS) upward **[proposed]**. **Capacitors:** 2.2 µF effective ≥ 0.8 µF, 100 nF ≥ 80 nF, at 3.3 V **[inferred]** | AN5419 Table 2, p. 7 ("VDDA can be connected to VDD through a ferrite bead"); Figure 3, p. 9. MB1364 sheet 4 (R37, C66, C67) |
| B8 | ADC/DAC reference | VREF+: 35 (broken out). VREF− has no LQFP144 pin; it is tied to VSSA inside | **[user, 2026-12-06]** 47 Ω from VDDA to VREF+, fitted by default, plus 1 µF + 100 nF at the pin. See §6.2 for the trade-off | **Capacitors:** total effective capacitance at VREF+ **0.5–1.5 µF**, so VREFBUF stays usable. ESR ≤ 2 Ω. **Resistor:** 47 Ω, 0603 or larger so it can be removed by hand | AN5419 Table 2, p. 8; Figure 3, p. 9. DS Table 92 (VREFBUF CL 0.5–1.5 µF, ESR 2 Ω), p. 214. MB1364 sheet 4 (R36 0 Ω, C64 1 µF, C58 100 nF) |
| B9 | Backup supply | VBAT: 8 (broken out) | **[user, 2026-12-06]** VDD → diode → resistor → VBAT, plus 2.2 µF + 100 nF at the pin (was 1 µF, R13 step-up). Battery-free default: VBAT ≈ 2.6–2.8 V, a silicon diode drop below VDD. See §6.1 | **Diode:** low-leakage silicon junction. Reverse leakage at 3.6 V and 125 °C far below the MCU's own VBAT-mode maximum (18 µA, DS Table 32 LDO column, Tj 125 °C, backup SRAM and RTC off); target ≤ 1 µA **[proposed]**. That target rules out Schottky diodes. AEC-Q101. **Diode pick [Task 7a], approved [user, 2026-12-06, short list]: Nexperia BAS116,215** (SOT-23, leaded; LCSC C48502). AEC-Q101 qualified (`BAS116,215_C48502.pdf` p. 1, "Features and benefits"; p. 5, test information). Tj max 150 °C (Table 5, p. 2). IR ≤ 80 nA maximum at VR 75 V, Tj 150 °C (Table 7, p. 3). Leakage rises with voltage and temperature, so this bounds the leakage at 3.6 V and 125 °C at ≤ 80 nA, 12× under the 1 µA target. VF ≤ 0.9 V at 1 mA (Table 7). **Fallback:** ROHM BAS116HYFHT116 (SOT-23, AEC-Q101, Tj 150 °C, IR 5 nA at 75 V, from ROHM's product page; the hot leakage figure was not read in a datasheet, and the part was not found at LCSC). **Resistor:** 10–100 kΩ, fixed at 100 kΩ in Task 4 **[user, 2026-12-06]**. **Capacitors:** 2.2 µF and 100 nF, rated ≥ 10 V | AN5419 Table 2, p. 7; §2.1.5, p. 15. DS Table 13 note 2, p. 117; Table 32, p. 133. MB1364 sheet 4 (SB52 to VDD, C61 1 µF) |
| B10 | USB transceiver supply | VDD50USB: 90. VDD33USB: 91 | **[user, 2026-12-06]** Internal USB regulator unused: VDD50USB tied to VDD33USB, both fed from the 3.3 V rail. **10 µF** at VDD50USB (was 4.7 µF), and **2.2 µF** + 100 nF at VDD33USB (was 1 µF) (AN5419 Figure 3, "3.3V" case). See §6.3 | 3.3 V rail within 3.0–3.6 V while USB is in use (sets B16's accuracy). Capacitors: 10 µF effective ≥ 3.8 µF, 2.2 µF ≥ 0.8 µF, 100 nF ≥ 80 nF, at 3.3 V **[inferred]** | AN5419 Table 2, p. 8; Figure 3, p. 9; §2.1.4, p. 13. DS Table 13, p. 116; §3.7.1, p. 27. MB1364 sheet 4 (VDD33USB to 3V3 through SB13) |
| B11 | Supervisor strap | PDR_ON: 142 | Strapped to VDD **[user]**. **[user, 2026-12-06]** Direct copper tie, no part. MB1364 uses 10 kΩ to VDD (R34), with a not-fitted 10 kΩ to GND (R35). Its only use is switching the supervisor off for VDD < 1.71 V, which this module never runs at | None if the tie is direct | AN5419 Table 2, p. 8; §2.2.1, p. 18. MB1364 sheet 3 |
| B12 | Reset | NRST: 27 (broken out) | 100 nF from NRST to GND at the pin. RESET button from NRST to GND **[user]**. **[user, 2026-12-06: the C&K KSC623J is chosen]** External 10 kΩ (5 %) pull-up from NRST to 3V3. The chosen button, the C&K KSC623J (gold contacts), needs at least 0.1 mA through the contact. The internal pull-up alone (30–50 kΩ) gives only 63–110 µA, so an external pull-up of ≤ 84 kΩ is needed (button-parts doc §4). If a button with no minimum-current rating is chosen, the internal pull-up alone suffices. Anything driving the NRST hole must be open-drain **[inferred]**: NRST is bidirectional, and the MCU pulls it low itself for at least 20 µs on every internal reset (AN5419 Figure 15; RM0468 reset chapter) | 100 nF: rated ≥ 10 V, AEC-Q200. Pull-up: 10 kΩ 5 %, AEC-Q200 (≤ 84 kΩ). Button: Task 5 | DS Table 61, p. 167; Figure 27, p. 168; Table 7 ("RST: bidirectional reset pin with embedded weak pull-up"). AN5419 Figure 15, p. 20. MB1364 sheet 3 (C59 100 nF, button B2, ESD diode U20; see §6.6). `2026-12-05-mcu-button-parts.md` §4 (KSC623J minimum current) |
| B13 | Boot select | BOOT0: 135 (broken out) | 10 kΩ from BOOT0 to GND. BOOT0 button to VDD **[user]**. **[user, 2026-12-06]** 1 kΩ in series with the button (§6.5) | **Pull-down:** BOOT0 leakage is at most 15 nA, so 10 kΩ holds the pin at 0.15 mV, far below VIL = 0.19·VDD + 0.1 = 0.73 V at 3.3 V. Leakage does not limit the value. With the 1 kΩ series resistor, a pressed button gives 3.0 V, above VIH = 0.17·VDD + 0.6 = 1.16 V. **The BOOT0 hole is 0–5 V [user, 2026-12-06, D7 (b)].** The pin itself is rated to 9 V, but the ESD diode D6 (ESDA6V1LY) conducts above about 5.9 V; a stiff source above that destroys the diode, probably short, which holds BOOT0 low, and the board still boots from flash (§6.6). Resistors AEC-Q200 (ROHM ESR10 EZPF, passives doc §5) | AN5419 Figure 19, p. 30. DS Table 55, p. 159; Tables 10 and 13, pp. 114–116. MB1364 sheet 3 (R33 10 kΩ). Limits **[inferred]** from Table 55 |
| B14 | HSE crystal | PH0-OSC_IN: 25. PH1-OSC_OUT: 26 | ECS-400-8-33B2Q-JVY-TR3, 40 MHz, CL 8 pF **[user]**. CL1 = CL2 = 2·(CL − Cs). Stray Cs range 3–7 pF gives 10–2 pF. **Initial value 8 pF [user, 2026-12-06]**, TDK CGA3E2NP01H080D080AA (passives §2.2; assumes Cs ≈ 4–4.5 pF). The earlier start value was 6 pF at Cs = 5 pF **[inferred]**; tune on the bench (AN2867 §4.2) | C0G, AEC-Q200, **±0.5 pF [user, 2026-12-06; relaxed from ±0.25 pF]**, rated ≥ 50 V (the approved CGA3E2NP01H080D080AA is 50 V **[user, 2026-12-06, short list]**), 0402 or 0603 | AN2867 §3.3, pp. 12–13 (example uses Cs = 5 pF). DS Table 55 (CIO 5 pF per pin), p. 160. Footprint doc §5 |
| B15 | LSE crystal | PC14-OSC32_IN: 10. PC15-OSC32_OUT: 11 | ~~ABS07AIG-32.768kHz-7-T, CL 7 pF **[user]**. CL1 = CL2 = 2·(7 − Cs). Cs 3–7 pF gives 8–0 pF. **Initial value 5 pF [user, 2026-12-06]**, TDK CGA3E2NP01H050C080AA (passives §2.2; was 4 pF at Cs = 5 pF **[inferred]**)~~ CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA, CL 6 pF **[user, 2026-12-11]** (crystal change, footprint doc §5). CL1 = CL2 = 2·(6 − Cs). Cs 3–6 pF gives 6–0 pF. **Initial value 3 pF [user, 2026-12-11]**, TDK CGA3E2NP01H030C080AA, at the Cs ≈ 4.5 pF of passives §2.2; tune on the bench. MB1364 fits no LSE capacitors (C71/C72, 5.1 pF, not fitted) with its own crystal. Firmware: ~~LSEDRV = 10, medium-high, and LSEDRV = 11 plus the LSE clock security fallback when hot (decision D5, footprint doc §5)~~ one LSEDRV setting for all temperatures, written before the LSE starts: 10, medium-high, until the bench measurement passes at 11. The LSE clock security fallback is on (decision D5 with the ruling of **[user, 2026-12-11]**, footprint doc §5) | Same as B14, except the tolerance stays ±0.25 pF or tighter (B14 alone was relaxed) | AN2867 §3.3. DS Table 38, p. 147. RM0468 RCC_BDCR. MB1364 sheet 3 |
| B16 | 3.3 V rail (regulator output) | Feeds B1, B3, B7, B10, B11, B13 and the 3V3 hole | One on-module regulator, fed from VIN/VBUS through the ORing (footprint doc §6) | **≥ 1.2 A continuous output, rated at Ta 125 °C** (§5). Output within 3.0–3.6 V at all loads (VDD33USB range; VDD maximum 3.6 V) | §5. DS Table 13, p. 116 |

Crystal note: AN5419 §3.1.2 (p. 25) suggests "10 pF ... as a rough estimate for the combined pin and board
capacitance". As Cs in AN2867's formula, that gives 2·(8 − 10) < 0 for the HSE and 2·(7 − 10) < 0 for the
LSE, which is impossible. Read as a per-pin figure (5 pF pin from DS Table 55 + ~5 pF board), it is
consistent with Cs ≈ 5 pF. The range above covers both readings. The final values come from the bench.

## 5. Regulator current budget (Task 2 sizes to this)

**How the MCU loads the 3.3 V rail.** In direct SMPS, VDDLDO is tied to VCAP (B5), so no path from the
3.3 V rail carries the core current one-for-one. The MCU's 3.3 V current is:
- **core power ÷ SMPS efficiency ÷ VDD,**
- plus the loads that run straight off 3.3 V: I/O drive, USB transceiver, VDDA.

DS Table 24 (p. 128) gives only LDO-mode maxima at VOS0. Those equal the *core* current. Two ways to convert
one to the 3.3 V side agree:
- **Physics:** 0.430 A × 1.40 V (VOS0 VCORE maximum, DS Table 13, p. 117) = 0.60 W. Divided by 80 %
  (DS Figure 18, p. 134, VDDSMPS 3.3 V, VOS0, typical at Tj 30 °C: ~86 % at 0.2 A, ~81 % at 0.5 A) and by
  3.3 V, that is **0.23 A** (0.25 A at VDD 3.0 V) **[inferred]**.
- **ST's own typical ratio:** 430 × 125/215 = **0.25 A** (DS Table 24: SMPS typical 125 mA against LDO
  typical 215 mA) **[inferred]**.

The cases below use the ratio. Fixed adders are the same in every case:
- I/O source current: 140 mA (DS Table 11, ΣI(PIN), p. 115).
- USB transceiver: 20 mA (DS Table 23, p. 126, the USB regulator's rated load, used as a bound).
- VDDA: 10 mA (3 ADCs at 1.44 mA each, DS Table 84 p. 197; DACs ~0.5 mA each, Table 90 p. 211; VREFBUF
  ≤ 4 mA, Table 92) **[inferred sum]**.
- 3V3 hole: 500 mA **[user]**, up to Ta 120 °C; derated above, published as 225 mA at 125 °C until the oven soak **[user, 2026-12-06, D1]**.
- Other module loads: ≈ 1 mA (BOOT0 and NRST pull resistors while a button is held, 0.3 mA each; VBAT path,
  µA).

| Operating point | MCU core, 3.3 V side | + I/O, USB, VDDA (170 mA) | + 3V3 hole and others (501 mA) | × 1.3 |
|---|---|---|---|---|
| Room temperature, full speed: Ta 25 °C, VOS0 550 MHz, all peripherals on. Tj ≈ 60 °C, so DS Table 24's Tj 85 °C column: 360 mA LDO × 125/215 | 0.21 A | 0.38 A | **0.88 A** | 1.14 A |
| Hottest point that still allows VOS0: Tj 105 °C column, 430 × 125/215. The ≈ 0.83 W × 44.8 °C/W (DS Table 139) ≈ 37 °C rise means this occurs only at Ta ≲ 68 °C | 0.25 A | 0.42 A | **0.92 A** | **1.20 A** |
| Ta 125 °C, thermal policy obeyed: ≈ 0.33 W (selection doc §4.2) | ≈ 0.10 A | 0.27 A | **0.77 A** | 1.00 A |
| Ta 125 °C, firmware fault at a legal voltage scale: VOS1 400 MHz, all peripherals on. SMPS maximum at Tj 140 °C is 200 mA (DS Table 24) | 0.20 A | 0.37 A | **0.87 A** | 1.13 A |

**Task 2 requirement: ≥ 1.2 A continuous output, rated at Ta 125 °C.** This covers:
- the 0.92 A cool peak with 30 % margin;
- the worst hot-ambient case (0.87 A) with ≥ 38 % margin.

The 125 °C rating is required even though the peak occurs when cool, because a fault can put 0.87 A on the
regulator at Ta 125 °C.

What the cases do not cover:
- **VOS0 above Tj 105 °C.** A firmware fault that never throttles runs outside the datasheet. DS Table 24
  gives no current there ("–"), so it cannot be budgeted. The thermal policy (§7) is what prevents it.
- **No LDO-level fault path.** A wrong PWR_CR3 value (e.g., LDO-only) cannot turn the 3.3 V rail into an
  LDO-level load. With VDDLDO on VCAP, the LDO has no supply of its own. The core browns out; it does not
  draw more current **[inferred]** from the B5 wiring.
- **Headroom for a heavier 3V3 load** belongs in a larger 3V3-hole budget decided by the owner (e.g.,
  800 mA **[user]** if wanted), not in the MCU line.

Other numbers Task 2 needs:
- **Startup inrush:** up to 420 mA on VDDSMPS at power-on, with the SMPS supplying VCORE (DS Table 18,
  p. 121), on top of capacitor charging. With 500 mA already on the 3V3 hole that is 0.92 A, inside 1.2 A.
  The regulator's current limit and soft start must not trip on it.
- **Input side:** 1.2 A at 3.3 V is about 0.93 A at 5 V (85 % efficiency **[inferred]**). The realistic
  0.92 A peak load is about 0.71 A at 5 V. See concern 1 in §8.

## 6. Proposals needing the owner's answer

**Status 2026-12-06:** §6.1, §6.2, §6.3, §6.4 and §6.5 are approved **[user, 2026-12-06]**. §6.6 was decided separately: one ESD diode each on NRST and BOOT0 **[user, 2026-12-06]**. The options below stay as the record.

### 6.1 VBAT default with no battery fitted **[user, 2026-12-06]** (option A)

DS13311 requires VBAT to be connected (Table 10 note 1), but it may be anywhere from 0 V up while VDD is
present (Table 13 note 2). It only matters when VDD is absent. Floating is the case to avoid.

| Option | Behavior | Trade-off |
|---|---|---|
| **A (recommended)**: VDD → low-leakage diode → 10–100 kΩ → VBAT pin and hole | No battery: VBAT ≈ 2.6–2.8 V at VDD 3.3 V, inside 1.2–3.6 V. Battery on the hole with the module unpowered: the diode stops the battery feeding the 3.3 V rail | Battery on the hole with the module powered and VDD − Vf > Vbat: a small reverse current flows into the cell, limited by the resistor to about (3.6 − 0.55 − 2.0) V / R (≈ 10 µA at 100 kΩ, silicon Vf ≈ 0.55 V). A carrier adding a **primary** cell should add its own series diode (the usual two-diode OR). Fully reworkable |
| B: VBAT tied straight to VDD, hole exposed (AN5419 "connect to VDD when not used", MB1364 SB52) | Exact match to ST's wording | A battery wired to the hole without cutting the link sits across the 3.3 V rail, and the regulator forces 3.3 V into it. That is a silent hazard |
| C: Diode-OR on the module, with a separate "battery" hole behind a second diode | Safest for primary cells | The hole is no longer the raw VBAT pin, which departs from the owner's "VBAT broken out" |

### 6.2 VREF+ while it is broken out **[user, 2026-12-06]** (option A, 47 Ω fitted)

| Option | Behavior | Trade-off |
|---|---|---|
| **A (recommended)**: 47 Ω VDDA → VREF+, fitted, plus 1 µF + 100 nF | The ADC works with no firmware setup, referenced to VDDA (3.3 V). The 47 Ω and 1.1 µF also form a ~3 kHz filter **[inferred]** | To use an external reference or the internal VREFBUF, the user removes the 47 Ω. If they don't, an external 2.5 V reference has (3.3 − 2.5)/47 ≈ 17 mA forced into it, and ST says not to enable VREFBUF with VREF+ driven (AN5419 Table 2). Needs a silkscreen note |
| B: no link; capacitors only | VREFBUF (1.5–2.5 V, more accurate than the rail) or a carrier reference can be used without rework | Until firmware enables VREFBUF or a carrier supplies a reference, VREF+ is undriven and the ADC reads garbage. Nothing is damaged, but a breadboard user gets a non-working ADC with no clue why |
| C: A, with a solder jumper in place of the resistor | Like A, but cut instead of desoldered | A jumper is 0 Ω and loses the filter |

In every option the capacitors at VREF+ must total 0.5–1.5 µF effective (DS Table 92).

### 6.3 USB supply pins **[user, 2026-12-06]**: internal regulator unused, both pins on 3.3 V

The alternative is VBUS on VDD50USB, with the internal regulator making VDD33USB. Reasons against it:
- **Heat:** the internal regulator burns (5 − 3.3) V × up to 20 mA inside a package with no thermal headroom
  at 125 °C (selection doc §4.2).
- **Precedent:** AN5419 Table 2 allows tying VDD50USB to VDD33USB when the regulator is unused, and MB1364
  feeds VDD33USB from 3V3.
- **Sequencing, where the sources conflict:** on this module VBUS arrives first and the 3.3 V rail ramps from
  it.
  - DS13311 §3.7.1 (p. 27): while VDD is below its minimum, VDD50USB must stay below VDD + 300 mV. By that
    rule, every USB plug-in would break the limit.
  - AN5419 §2.1.4 (p. 13) with Figure 12: VDD50USB "can rise either before or after the VDD power supply".
  - Tying both pins to 3.3 V avoids the question. Under the other topology it would have to be settled with ST.

### 6.4 Smaller proposals

- **PDR_ON [user, 2026-12-06]:** direct tie to VDD, no resistor (B11). Trade-off: no pad is left for switching the supervisor off later. The Nucleo's 10 kΩ pull-up plus a not-fitted pull-down would keep that option, at the cost of one part.
- **VCAP:** 100 nF on all three VCAP pins, as AN5419 Table 2 words it (B5).
- **VDDSMPS [user, 2026-12-06]:** 10 µF + 10 µF (B3; was 10 µF + 4.7 µF before the passives consolidation; AN5419's option numbering conflicts between Table 2 and Figure 5). 10 µF + 100 nF is the cheaper alternative.
- **VSSA:** joins the plane at the VDDA capacitors (B7).

### 6.5 BOOT0 button series resistor **[user, 2026-12-06]** (1 kΩ)

The BOOT0 hole lets a carrier drive BOOT0. If a carrier drives it low with a push-pull pin while someone
presses the BOOT0 button, the button shorts the 3.3 V rail into that pin. A 1 kΩ resistor in series with the
button limits this to 3.3 mA and still gives 3.0 V on BOOT0 (B13). The cost is one resistor.

### 6.6 ESD on NRST and the buttons **[user, 2026-12-06: one ESD diode each on NRST and BOOT0]**

**Decision:** fit one automotive (AEC-Q101) ESD diode from NRST to GND and one from BOOT0 to GND, each placed at
its button. This follows MB1364 (ESDALC6V1-1U2 on NRST, U20). The buttons are a human-touch point on the module
itself, so decision 1 (no ESD on broken-out pins) does not cover them. Part requirements: stand-off above the pin's
working voltage (NRST 3.6 V; BOOT0 up to 9 V, so stand-off ≥ 9 V on BOOT0 or accept clamping above 3.6 V only if
the owner limits BOOT0 to 3V3), low capacitance not needed (slow nets), Tj ≥ 150 °C, on LCSC. The part is picked in
Task 7.

**Decided [user, 2026-12-06, D7 (b)]: ESDA6V1LY on both pins, D5 on NRST and D6 on BOOT0; the BOOT0 hole is limited to 0–5 V.**
Task 7a (revised in fix round 1) put (a) and (b) below to the owner and recommended (a); the comparison stays as the record.
Both candidates are ST ESDALY arrays: AEC-Q101 qualified (p. 1), Tj −40…+150 °C (Table 1, p. 2), SOT23-3L with leads (p. 7), 300 W peak pulse
(8/20 µs, Table 1), same footprint and the same datasheet, DocID022075 Rev 2.

| | **ESDA6V1LY** (LCSC C2936094, `ESDA6V1LY_C2936094.pdf`) | **ESDA14V2LY** (LCSC C2970078, `ESDA14V2LY_C2970078.pdf` (removed from the repository [user, 2026-12-06, datasheet folder: one copy per BOM part]; in git history at b32450d)) |
|---|---|---|
| VRM; IRM max at VRM, 25 °C (Table 2, p. 3) | 5.25 V; 20 µA | 12 V; 5 µA |
| VBR at 1 mA, 25 °C (Table 2) | 6.1–7.2 V | 14.2–15.8 V |
| Rd typical (square pulse 15 A, 2.5 µs; Table 2 note 1); αT (Table 2) | 350 mΩ; 6 × 10⁻⁴/°C | 650 mΩ; 11 × 10⁻⁴/°C |
| VBR minimum at −40 °C / maximum at 125 °C (Table 2 note 2) **[analysis]** | 5.86 V / 7.63 V | 13.2 V / 17.5 V |
| Clamp at 15 A ≈ VBR max + Rd × 15 A **[analysis, typical Rd]** | **≈ 12.5 V** | **≈ 25.6 V** |
| Ipp (8/20 µs, Table 1); capacitance per line, typical (Table 2) | 18 A; 140 pF | 14 A; 90 pF |

**Against the pin ratings.** NRST is an "any other pins" input with an absolute maximum of **4.0 V**; BOOT0 is rated **9.0 V**
(DS13311 Table 10, p. 114; NRST's I/O structure is "RST", Table 8). ESDA14V2LY on NRST breaks down at 13.2–15.8 V, **3.3–4.0 times NRST's rating**, and clamps at about
25.6 V at 15 A, **6.4 times**. ESDA6V1LY breaks down at 5.9–7.2 V, **1.5–1.8 times**, and clamps at about 12.5 V, **3.1 times**.
On BOOT0, ESDA14V2LY breaks down at 1.5–1.8 times the 9 V rating and clamps at about 2.8 times (25.6 V)
[ratios corrected in Task 7a-2: 13.2 / 9 ≈ 1.5]. No TVS holds an ESD pulse under a 4 V DC
rating (the same point as USB-C doc §4): the external diode diverts most of the current, and the MCU's own pin protection
(HBM 1000 V, class 1C, DS13311 Table 52, p. 157; 2000 V on pins other than VFBSMPS, note 2, p. 158) takes the remainder. A lower clamp leaves less
for the pin, so the 6.1 V part roughly halves what NRST sees. MB1364 also fits a 6.1 V-class part (ESDALC6V1-1U2) on NRST.

**(a) Task 7a's recommendation, not taken: ESDA6V1LY on NRST (D5), ESDA14V2LY on BOOT0 (D6).**
- NRST works at 0–3.6 V, under the 5.25 V stand-off. Leakage: IRM is ≤ 20 µA at 5.25 V and 25 °C (Table 2); at 3.3 V it is lower, and the hot
  value is only a typical curve (p. 4). Even 20 µA through the 10 kΩ pull-up drops only 0.2 V, so NRST still idles at ≥ 3.1 V.
- BOOT0 keeps its full 0–9 V range: ESDA14V2LY does not conduct below 13.2 V at any rated temperature.
- Cost: two different part numbers in one footprint (a BOM line and a placement mix-up risk; the markings differ).

**(b) Decided [user, 2026-12-06]: ESDA6V1LY on both pins.**
- One part number, and the lower clamp on BOOT0 as well.
- **BOOT0 driven at 5 V:** under the stand-off (5.25 V) and under the coldest breakdown (5.86 V); the driver feeds up to the IRM leakage
  (≤ 20 µA at 25 °C). It works.
- **BOOT0 driven at 9 V (inside BOOT0's own rating):** above the breakdown (5.86–7.63 V across temperature), so the diode conducts. If the
  diode sits on the BOOT0 net (hole side of the 1 kΩ), only the source limits the current. A stiff 9 V source dissipates (9 − ~7 V) × I in the
  diode and destroys it, most likely short **[inferred; Table 1 note 1 states short-circuit failure for surges above rating]**, which then holds BOOT0 low. So (b) cuts BOOT0's usable range from 0–9 V to 0–5 V. The decided
  §6.6 text allows a low clamp on BOOT0 only if the owner limits BOOT0, so (b) needs that ruling. **The owner made it: the BOOT0 hole
  is 0–5 V [user, 2026-12-06, D7 (b)].** If a source above about 5.9 V does destroy D6 short, BOOT0 is held low and the board still
  boots from flash.

**Common to both:** each array is dual-line, common-anode ("protect 1 line or 2 lines", p. 1). One line is used per button and the second is
left unconnected. Above breakdown on either pin, a stiff source destroys the diode: these are ESD parts, not DC overvoltage guards.
**Fallback (BOOT0 position):** ST ESDA14WY (SOT323-3L, AEC-Q101, Tj to 175 °C, VRM 12 V, VBR 14.2–16.8 V, IRM ≤ 50 nA; DS14779 Rev 3, p. 1,
Table 2 p. 3, Table 4 p. 5). It was not found at LCSC (DigiKey lists it). It belonged to option (a) and is not needed now. **The BOM
carries option (b) [Task 7c, 2026-12-06]:** one row, ESDA6V1LY, designators D5 and D6. `ESDA14V2LY_C2970078.pdf`, the record of option (a),
was removed from `datasheets/` [user, 2026-12-06, datasheet folder: one copy per BOM part]; it is in git history at b32450d.

Trade-offs the owner weighed before the 2026-12-06 decision above (kept as the record):
- **Cost:** two ESD diodes and their pads.
- **Exposure:** a tactile switch's body and actuator are usually insulated, so a discharge reaches the
  contacts only through the switch.
- **Existing parts:** NRST already has 100 nF at the pin, which absorbs some charge. The proposed 1 kΩ in
  series with the BOOT0 button (§6.5) limits current into BOOT0 from the button side.

## 7. Firmware obligations from this circuit

- **PWR_CR3:** write the direct-SMPS configuration once after power-on reset, before any VOS or clock change
  (§3; RM0468 §6.8.4).
- **LSEDRV = 10 (binary), medium-high** ~~at normal temperature. **When hot: LSEDRV = 11, and enable the LSE clock security system fallback**~~
  (decision D5 [user, 2026-12-06], footprint doc §5). **Ruled [user, 2026-12-11]:** one LSEDRV setting for all temperatures, written before the LSE starts: 10 until the bench measurement passes at 11, cold and hot, and 11 after that. Enable the LSE clock security system fallback. The ruling
  replaces the struck words (footprint doc §5, D5). RM0468 (RCC_BDCR, "10: Medium high drive") and DS Table 38 agree.
  **AN5419 Rev 3 §3.2 (p. 26) has the encoding swapped** ("10: Medium low drive, 01: Medium high drive").
  Follow RM0468.
  **Before firmware uses 11 [analysis, 2026-12-11]:** the crystal's drive level at 11 is not measured yet, and RM0468 Rev 3
  p. 322 says "The driving capability must be set before enabling the LSE oscillator". See the footprint doc §5 (D5) and §9,
  owner to-do 5.
  **[crystal change, 2026-12-11]:** Y2 is now the Micro Crystal CM7V-T1A at 6 pF (B15). The ruling and this obligation are
  unchanged. The pass limit of the measurement is 3.02 V peak to peak at OSC32_IN (footprint doc §9, to-do 5).
- **VREFBUF:** leave it off while the 47 Ω VREF+ resistor is fitted (§6.2).
- **Thermal policy:** VOS0 only below a DTS reading of 98 °C (105 − 7 °C offset **[inferred]** from the
  selection doc's "same 7 °C margin"), throttle at a reading of 133 °C (selection doc §4.3; DS Table 14:
  VOS0 with SMPS is limited to Tj 105 °C).

## 8. Concerns for the owner

1. **USB-only power cannot supply the full budget from a default port.** The 0.92 A peak at 3.3 V is about
   0.71 A at 5 V. A USB 2.0 default port gives 500 mA, and a Type-C "default" source gives 500 mA or 900 mA. Only a
   Type-C source advertising 1.5 A or 3 A covers it. (These port limits come from the USB 2.0 and Type-C
   specifications as generally known. They were not read from a source fetched for this task.) The module's 5.1 kΩ CC resistors make it a sink that
   can read the advertisement, but nothing on the module throttles the load. This is for Tasks 2 and 3 to
   address, or to document.
2. **The SMPS maxima are extrapolated, not measured** (DS Table 24 note 3), and none are given at VOS0. §5
   converts the LDO figures with SMPS efficiency (DS Figure 18) and with ST's typical ratio, which agree.
3. **No public SMPS reference board was checked.** The NUCLEO-H723ZG is wired for the LDO, and the
   STM32H735G-DK schematic was not found. The direct-SMPS circuit rests on AN5419 Figure 5 and DS Figure 17,
   which agree with each other.

## 9. Coverage check (plan Task 1, Step 3)

Every power, strap and oscillator pin in DS13311 Table 8's LQFP144 column has a row in §4:

| Pin group (count) | LQFP144 pins | Row |
|---|---|---|
| VDD (13) | 7, 13, 19, 32, 42, 56, 71, 79, 92, 106, 119, 129, 144 | B1 |
| VSS (13) | 6, 12, 18, 33, 41, 55, 69, 80, 89, 104, 118, 128, 141 | B2 |
| VDDSMPS | 16 | B3 |
| VLXSMPS | 15 | B4 |
| VFBSMPS, VCAP (3), VDDLDO (3) | 17; 68, 103, 140; 70, 105, 143 | B5 |
| VSSSMPS | 14 | B6 |
| VDDA, VSSA | 36, 34 | B7 |
| VREF+ (VREF− not on LQFP144) | 35 | B8 |
| VBAT | 8 | B9 |
| VDD50USB, VDD33USB | 90, 91 | B10 |
| PDR_ON | 142 | B11 |
| NRST | 27 | B12 |
| BOOT0 | 135 | B13 |
| PH0, PH1 | 25, 26 | B14 |
| PC14, PC15 | 10, 11 | B15 |

That is 49 pins. The other 95 are the 93 GPIO left after the four crystal pins, plus the two analog-only pins
PC2_C/PC3_C (30, 31): 49 + 95 = 144, which matches the footprint doc §3 count (97 GPIO − 4 crystal pins).
The check is committed as `mcu-calculations/power_pin_coverage_check.py`: it parses DS13311 Table 8 and Figure 8 from
the committed datasheet and asserts that every power, strap and oscillator pin appears in the §4 table (prints
`RESULT: PASS`) [Final review fix, 2026-12-06: moved from the session record into the repo].
