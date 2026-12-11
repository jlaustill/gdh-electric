# mcu-stm32h725: crystal research (2026-12-05)

Research record. **Chosen 2026-12-05 by the owner:** HSE = ECS ECS-400-8-33B2Q-JVY-TR3 (40 MHz),
LSE = Abracon ABS07AIG-32.768kHz-7-T; see `2026-12-05-mcu-footprint-design.md` §5. The rest are alternates. Stock figures were read 2026-12-05 (DigiKey and the LCSC/JLCPCB API;
Mouser blocked automated reads). Each datasheet was downloaded and checked to start with `%PDF`. The values
are datasheet maximums unless marked typ.

## The rules any crystal must meet

| Source | Rule |
|---|---|
| DS13311 Table 37 | HSE 4–50 MHz; gm_crit ≤ **1.5 mA/V** |
| DS13311 Table 38 / AN2867 Rev 25 Table 5 | LSE gm_crit ≤ 0.5 / 0.75 / **1.7** / 2.7 µA/V at LSEDRV = 00 / 01 / 10 / 11 |
| AN2867 Rev 25 §3.4 | gm_crit = 4 × ESR × (2πf)² × (C0 + CL)², which must be below Gm_crit_max (ST's safety factor is already in it) |
| AN2867 Rev 25 §3.3 | CL = CL1·CL2/(CL1+CL2) + Cs, so with equal capacitors CL1 = CL2 = 2·(CL − Cs) |
| AN2606 Rev 71 §62, Table 143 | The H72x/H73x USB DFU bootloader runs on HSI48 + CRS, so **it needs no HSE at any frequency** |
| RM0468 Rev 3 §8.7.19 | FDCANSEL: 00 = hse_ck (reset default), 01 = pll1_q_ck, 10 = pll2_q_ck, so FDCAN can run straight off the crystal |

Bootloader pins on LQFP144 to keep reachable: every pin DS13311 Table 8 marks "(boot)" (pp. 68–91; AN2606
Table 143 agrees). USART1 PA9/PA10; USART2 PA2/PA3; USART3 PB10/PB11 or PD8/PD9; FDCAN1 PD0/PD1; USB PA11/PA12;
I2C1 PB6/PB9; I2C3 PA8/PC9; SPI1 PA4–PA7; SPI3 PC10–PC12 + PA15; SPI4 PE11–PE14. Table 8 also marks I2C2 on
PF0/PF1 (pp. 64–65) and FDCAN1 on PH13/PH14 (p. 84); LQFP144 has neither pair.

## HSE frequency

CAN bit time is a whole number of kernel-clock ticks, so the clock should divide every bitrate in use.

| Bitrate | 40 MHz | 25 MHz |
|---|---|---|
| 250 k / 500 k / 1 M | 160 / 80 / 40 | 100 / 50 / 25 |
| 2 M | 20 | 12.5 ✗ |
| 4 M | 10 | 6.25 ✗ |
| 5 M | 8 | 5 |

At 40 MHz every common rate divides straight off the crystal; at 25 MHz the FD rates need a PLL. CiA recommends
20/40/80 MHz for CAN FD. The catch is that at 40 MHz **only CL = 8 pF parts pass** 1.5 mA/V. Every 10–12 pF
40 MHz part fails (1.53–3.06 mA/V).

## HSE candidates (all AEC-Q200, all 3.2 × 2.5 mm)

| Part | f | Temp | CL / ESR / C0 | Tol / stability | gm_crit mA/V | Stock |
|---|---|---|---|---|---|---|
| **ECS ECS-400-8-33B2Q-JVY-TR3** | 40 MHz | −40…+150 | 8 pF / 35 Ω / 2 pF | ±20 / ±150 ppm | 0.884 | DigiKey 5,595; not LCSC |
| Abracon ABM8AAIG-40.000MHZ-V2R-T3 | 40 MHz | −40…+150 | 8 / 50 / 2 | ±15 / ±150 | 1.263 | DigiKey 1,386 |
| Abracon ABM8AIG-40.000MHZ-8-7Z-T | 40 MHz | −40…+125 | 8 / 35 / 2 | ±15 / ±50 | 0.884 | DigiKey 718; not LCSC |
| Fox FC3BAEBDI40.0-T1 | 40 MHz | −40…+125 | 8 / 40 / 3 | ±20 / ±50 | 1.223 | DigiKey 684 |
| Abracon ABM8AIG-25.000MHZ-12-2Z-T3 | 25 MHz | −40…+125 | 12 / 50 / 2 | ±20 / ±50 | 0.967 | **LCSC C1985412, 6,398** |
| ECS ECS-250-8-33B2Q-JVY-TR3 | 25 MHz | −40…+150 | 8 / 50 / 2 | ±20 / ±150 | 0.493 | DigiKey 440 |
| NDK NX3225GB STD-CRA-2 (20 MHz) | 20 MHz | −40…+150 | 8 / 100 / n.s. | ±50 / ±150 | 0.764 (C0 3 pF assumed) | LCSC C528997, 5,080 |

- **Previous project's pick, ECS-250-20-33-DU-TR (C435188): fails.** It has no AEC-Q200 statement, and with
  CL 20 pF / 40 Ω / C0 5 pF its gm_crit is 2.467 mA/V.
- **Every orderable +150 °C part trades accuracy for range:** each is ±150 ppm over temperature. The best
  stocked stability over −40…+125 is ±50 ppm.
- **ECS 33B2Q, checked by Claude in the datasheet:** "AEC-Q200 Qualified"; VY option −40…+150 °C and ±150 ppm;
  C0 2 pF; ESR 35 Ω max at 26–54 MHz; 200 µW.

## LSE candidates (all AEC-Q200, −40…+125; none rated to +150)

| Part | Pkg | CL | ESR max (condition) | C0 | gm_crit µA/V → LSEDRV | Stock |
|---|---|---|---|---|---|---|
| **Abracon ABS07AIG-32.768kHz-7-T** | 3215 | 7 pF | **80 kΩ over −40…+125** | <1.4 | 0.957 → 10 (fails above 142 kΩ) | LCSC C6277873 3,006; DigiKey 339 |
| **Micro Crystal CM7V-T1A-32.768KHZ-7PF-20PPM-TB-QA** | 3215 | 7 pF | 70 kΩ (25 °C) | 1.2 typ | 0.798 → 10 (fails above 149 kΩ) | LCSC C5366537 8,756; DigiKey 31,916 |
| ECS ECS-.327-7-34QS-TR | 3215 | 7 pF | 70 kΩ (unstated) | 1.1 typ | 0.779 → 10 | LCSC C2449812 549; DigiKey 16,812 |
| SII SC-32A (−55…+125) | 3215 | 12.5 pF stocked | 70 kΩ (25 °C) | 1.0 | 2.163 → 11 | LCSC C5158041 2,910 |
| Epson FC-13A 9.0 pF (X1A0000910005) | 3215 | 9 pF | 70 kΩ | 0.9 | 1.163 → 10 | LCSC C255869 968 |

- **Decision D5 [user, 2026-12-06]:** the ABS07AIG stays as a documented exception (+125 °C in a ≈ 133–143 °C zone). Firmware enables the LSE clock
  security fallback ~~and sets LSEDRV = 11 when hot~~. The search for a 150 °C 32.768 kHz crystal or an AEC-Q100 MEMS 32 kHz oscillator is finished: none found, so the ABS07AIG
  stays (section "LSE above +125 °C: search result (2026-12-06)" below; footprint doc §5, §9) [Final review fix, 2026-12-06].
  **Ruled [user, 2026-12-11]:** one LSEDRV setting for all temperatures, written before the LSE starts: 10 until the bench measurement passes at 11, cold and hot, and 11 after that (footprint doc §5, D5, which quotes the owner's answer). This
  replaces the struck words.
- **CL 7 pF at LSEDRV = 10 gives about 2× ESR headroom on every part.** That is the rugged default. 6 pF at
  LSEDRV = 01 passes, but with 1–30 % headroom, mostly against 25 °C ESR figures.
- **ESR maximums are stated under different conditions.** Abracon states its maximum over the full −40…+125;
  Micro Crystal and SII state it at 25 °C. ESR rises when hot.
- ST's AN2867 Table 7 tested list includes CM7V-T1A, ECS 34QS and Epson FC-13A.
- **Checked by Claude in the datasheets:** ABS07AIG says "AEC-Q200 Qualified", "Automotive Grade 1: -40°C to
  +125°C", ESR 60/70/80 kΩ over −40…+85/105/125, C0 <1.4 pF. CM7V-T1A gives "QA = Automotive Grade AEC-Q200",
  TB = −40…+125, C0 1.2 pF typ.
- **Timekeeping over temperature:** tuning-fork crystals follow a parabola (B ≈ −0.035 ppm/°C², turnover
  ≈ 25 °C). Worst case is about −210 ppm at −40 °C (−18 s/day) and about −450 ppm at +125 °C (−39 s/day).
  Near room temperature the error is ±20 ppm (~2 s/day). Firmware can correct with the parabola and the DTS.
  Even uncorrected, this is roughly 100× better than the LSI.

Full agent reports, datasheets and the gm/stock scripts were kept only in a session folder that is not durable and is not
part of this record [Final review fix, 2026-12-06: the folder path was removed].

## LSE above +125 °C: search result (2026-12-06)

Follow-up to owner decision D5 (footprint doc §5, §9). **Result: none found.** No 32.768 kHz crystal or oscillator
has both an AEC qualification and a ≥ +150 °C rating. **ABS07AIG stays.**

- **AEC-qualified parts top out at +125 °C:**
  - crystals: Abracon ABS07AIG, Micro Crystal CM7V/CC7V-T1A, Epson FC-13A/FC2012AA, SII SC-32A, ECS, CTS, Jauch,
    TXC, KDS;
  - oscillators: Kyocera MC3225K, Microchip DSA6000;
  - SiTime SiT1881 (MEMS) is AEC-Q100 Grade 2, +105 °C.
  No AEC-Q100 Grade 0 32 kHz oscillator was found in any catalog searched.
- **Parts rated ≥ +150 °C are downhole or MIL parts, with no AEC qualification:**
  - Statek CXOXULPHT (oscillator, 55 µA typ): stability specified only from +25 °C;
  - Statek CX4VHT/CX9VHT crystals: ESR typical only;
  - FMI FMOCHTSW: no orderable code.
  None is on DigiKey.
- **ABS07AIG margin when hot:** gm_crit is 0.957 µA/V at its guaranteed 80 kΩ. Oscillation stops only above
  142 kΩ at LSEDRV = 10, or above 226 kΩ at LSEDRV = 11. Statek's typical data shows ESR rising 1.25–1.43× from
  25 to 150 °C. Extrapolated, that puts ABS07AIG at about 92 kΩ at 150 °C (1.11 µA/V) [inferred]. The unknown is
  ageing above the rating, not start-up.
- **Firmware notes:**
  - The LSE clock security system detects a dead LSE in Run, Stop and Standby, but not in VBAT mode (RM0468 §8.5.3).
  - **Open check:** does LSEDRV = 11 stay within ABS07AIG's 0.5 µW drive-level maximum? Verify before the firmware
    uses drive level 11 ~~when hot~~.
  - **The open check, analysed [analysis, 2026-12-11]** (`mcu-calculations/lse_crystal_drive_level.py`, with tests). It
    stays open as a bench measurement:
    - ST gives no oscillation amplitude for the LSE. DS13311 Table 38 gives Gm_crit_max and a typical supply current only.
    - With the crystal at its rated load, drive level = gm_crit × Vpp² / 8, where Vpp is the peak-to-peak voltage at
      OSC32_IN. That is 0.5 µW at **2.04 V** for the guaranteed 80 kΩ and at 1.91 V for the 92 kΩ estimate above. The
      0.1 µW typical figure is at 0.91 V.
    - AN2867 Rev 25 §3.5.2 as ST prints it counts CL1 + Cs/2 = 7.25 pF at the pin, where the rated load puts
      2 × CL = 14 pF there. By ST's formula a swing as large as the 3.6 V supply gives 0.42 µW (0.48 µW at 92 kΩ), so no
      setting could exceed 0.5 µW. The two figures differ 3.7 times. The pass limit uses the stricter one. The script's
      docstring gives the reason.
    - An estimate from ST's typical LSE current (290 / 390 / 550 / 900 nA) keeps the drive level inside 0.5 µW at
      LSEDRV = 00 and 01. At 10 and 11 it does not exclude a swing above 2.04 V [inferred: typical current, ideal
      amplifier].
    - **Bench check:** measure the swing at OSC32_IN at LSEDRV = 10 and at 11, at 25 °C and hot, with a probe of at most
      1 pF. ST recommends 0.1 pF for the LSE (AN2867 §3.5.2). Pass: at most 2.04 V peak to peak. Until it passes,
      firmware stays at LSEDRV = 10.
    - The board has no pad for a series resistor (AN2867 §3.5.3), so the LSEDRV setting is the only control.
  - **Setting LSEDRV [analysis, 2026-12-11]:** RM0468 Rev 3 p. 322 says "The driving capability must be set before
    enabling the LSE oscillator." AN2867 Rev 25 Table 5 lists the H7's LSE as "modifiable on the fly (dynamically)". The
    two disagree. With the LSE clock security system on, firmware cannot stop the LSE to change the setting (RM0468
    §8.5.3, p. 325: LSECSSON clears only after a backup-domain reset or an LSE failure). ~~The proposal, one setting
    written before the LSE starts, is in the footprint doc §5 (D5) **[proposed, 2026-12-11]**.~~
    **Ruled [user, 2026-12-11]:** the owner took the proposal. Firmware uses one setting for all temperatures and
    writes it before the LSE starts: 10 until the bench measurement passes at 11, cold and hot, and 11 after that
    (footprint doc §5, D5).
- **Fallback, not recommended:** clock the RTC from the HSE (ECS crystal, −40…+150 °C, AEC-Q200) at 40 MHz / 50
  = 800 kHz through RTCPRE. It loses timekeeping in VBAT, Stop and Standby.
