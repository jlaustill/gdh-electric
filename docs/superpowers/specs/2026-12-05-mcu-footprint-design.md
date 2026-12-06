# mcu-stm32h725 — footprint and pin-out (2026-12-05)

Companion to `2026-12-03-mcu-selection-design.md` (the part: STM32H725ZGT3, LQFP144).
Provenance: **[user]** = the owner decided it; **[proposed]** = Claude's proposal, not yet confirmed;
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
or both. The silkscreen must name each end ("in line" / "half pitch") so the builder knows which to populate.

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

| | Count |
|---|---|
Checked pin by pin against DS13311 Table 8 (LQFP144 column):

| | Count |
|---|---|
| LQFP144 GPIO (Table 2; Table 8 agrees; includes PH0/PH1, PC14/PC15, PA13/PA14) | 97 |
| − HSE crystal PH0/PH1 | −2 |
| − LSE crystal PC14/PC15 | −2 |
| GPIO broken out (PA11/PA12 included) | 93 |
| + PC2_C, PC3_C (pins 30/31: analog-only ADC inputs, not counted as GPIO) | +2 |
| + NRST, BOOT0, VBAT, VREF+, 3V3 out | +5 |
| **Signal holes** | **100** |

Kept on the module, no hole: PDR_ON (strapped to VDD so the internal reset supervisor stays on), VDDA, the SMPS
pins, the VCAPs, VDDLDO, and the USB supply pins.

At 28 per row (112 holes), 12 holes remain for GND, about one every 9 pins. At 26 per row, only 4 remain.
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

Research and alternates: `2026-12-05-mcu-crystal-research.md`. Datasheets: `datasheets/`.

| Ref | Part | What | Key numbers |
|---|---|---|---|
| HSE | **ECS ECS-400-8-33B2Q-JVY-TR3** | 40 MHz, 3.2 × 2.5 mm, AEC-Q200, −40…+150 °C | CL 8 pF, ESR 35 Ω, C0 2 pF → gm_crit 0.884 mA/V (limit 1.5); ±20 ppm at 25 °C, ±150 ppm over temperature |
| LSE | **Abracon ABS07AIG-32.768kHz-7-T** (LCSC C6277873) | 32.768 kHz, 3.2 × 1.5 mm, AEC-Q200, −40…+125 °C | CL 7 pF, ESR 80 kΩ **guaranteed over −40…+125**, C0 <1.4 pF → gm_crit 0.957 µA/V at LSEDRV = 10 (limit 1.7) |

- **Why 40 MHz:** FDCAN runs straight off hse_ck (RM0468 §8.7.19, the reset default), and 40 MHz divides every
  common CAN/CAN FD rate up to 5 Mbit/s. The USB DFU bootloader uses HSI48 + CRS (AN2606 Table 143), so the HSE
  frequency cannot break USB recovery.
- **Firmware:** set LSEDRV = 10 (medium-high). Load capacitors are CL1 = CL2 = 2·(CL − Cs). Size them once the
  layout gives the stray capacitance Cs, then tune on the bench (AN2867 §3.3, §4.2).
- **CAN FD rates [user]:** 5 Mbit/s is beyond anything the owner has seen in use, so 40 MHz is sufficient;
  no further bitrate decision is needed.
- **Sourcing:** the HSE is not on LCSC (DigiKey stocks it). It ships with the MCU through PCBWay.

## 6. Power input **[user, 2026-12-05]**

- **VIN = 5 V nominal**, from the shared breadboard rail or a carrier. It has reverse-polarity protection and is
  diode-ORed with USB-C VBUS into **one on-module 3.3 V regulator**, which also feeds the 3V3 header pin.
- **Why not 3.3 V straight to the MCU:**
  - The USB-C port needs a 5 V → 3.3 V regulator anyway.
  - MB-102 breadboard power modules have a 3.3 V / 5 V jumper per rail. One wrong jumper would put 5 V on an MCU
    rated 3.6 V max.
  - With 5 V input, the same mistake in reverse (3.3 V on the rail) only browns the board out.
- **Reverse polarity:** the footprint is symmetric about the rail, so a module plugged in turned 180° swaps VIN
  and GND. That makes the protection silently omittable, so it goes on the module.
- **To settle in the schematic:**
  - At 125 °C ambient the MCU's thermal budget is about zero (selection doc §4.2), and a linear 5 → 3.3 V
    regulator would add ~0.25 W beside it. So use a switching regulator, or place a linear one well away from
    the MCU.
  - Pick the ORing and reverse-polarity parts (AEC-Q100/Q200, −40…+125 °C).

## 7. Open

- Pin assignment: which signal goes on which hole. Outer rows get CAN, UART, SPI and SWD. Keep the ROM
  bootloader pins reachable (crystal research doc, "Bootloader pins").
- Power-path parts: the 3.3 V regulator, the VIN/VBUS ORing, and reverse-polarity protection (§6).
- ~~Spec amendments~~ approved by the owner 2026-12-05 and made in `spec/README.md` (Part 1 §3, Part 2 §1, §5).
