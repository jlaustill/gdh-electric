# mcu-stm32h725 v0.0.1

This is an STM32H725 microcontroller module designed for −40 to +125 °C ambient. It plugs into two breadboards or
solders flat onto a carrier board. The holes bring out 93 GPIO, three CAN FD controllers and USB, and the module
has its own power protection.

> **Status, 2026-12-11: designed, not built.** The schematic and the layout pass their checks in KiCad. No board
> exists yet, so there are no bench results. Every rating on this page is a design figure until the tests under
> [Test status](#test-status) pass.

![Top view of the module, rendered from the KiCad board](Picture.png)

The picture is a render from the KiCad board. `PCB-Top.svg` shows the top layer, and `Schematic.svg` is the
schematic.

## Specifications

| Item | Value |
|---|---|
| Microcontroller | STMicroelectronics STM32H725ZGT3, LQFP144: Arm Cortex-M7 with a double-precision FPU, up to 550 MHz, 1 MB flash, 564 KB RAM, three CAN FD controllers |
| Holes | 112 in four rows of 28 on a 0.1" grid: 105 signals and 7 grounds. A VIN and RAIL GND group at each end |
| Signals | 93 GPIO and the two analog inputs PC2_C and PC3_C. NRST, BOOT0, VBAT, VREF+ and the 3.3 V output. Five status and control signals of the power chips |
| Clocks | A 40 MHz crystal and a 32.768 kHz crystal, both on the module. Their pins (PH0, PH1, PC14, PC15) have no holes |
| Power in | 5 V from the breadboard rail (VIN) or from USB-C. The higher of the two feeds one 3.3 V switching regulator |
| Protection | Reverse polarity on the rail, an over-voltage switch on USB, TVS diodes on VIN and VBUS, ESD parts on D+, D−, NRST and BOOT0 |
| USB | One USB-C receptacle. USB 2.0 full-speed device, 12 Mbit/s |
| Buttons | RESET and BOOT0 |
| Board | 55.88 × 71.12 mm, 4 layers, 1.6 mm. All parts are on the top. The bottom is flat |
| Temperature | Designed for −40 to +125 °C ambient, with the exceptions under [Ratings and exceptions](#ratings-and-exceptions) |

## Fit it to a breadboard or a carrier

The module straddles one power rail strip between two breadboards of the common 830-point pattern, and takes VIN
and ground from that rail. If both breadboards keep their rail strips, the rows land on the wrong holes. The
assembler fits no pins. You fit them to suit your breadboard.

- In the outer rows, fit male pins that point down. They enter the first column past the centre channel on each
  breadboard, which leaves four holes free at each position.
- In the inner rows, fit female sockets that point up, for jumper wires, and trim their tails flush. These rows
  sit over the channel.
- At the rail, fit pins at one end only. Each end of the module has three VIN holes and three RAIL GND holes,
  because breadboards differ. On some, the rail holes line up with the terminal columns. On others they sit half
  a pitch off. Use the end marked "in line" (opposite the USB-C) for rail holes that line up. Use the end marked
  "half pitch" (the USB-C end) for holes that sit half a pitch off. Pins at the other end would land on plastic
  and stop the module from seating.
- Copper links the two rail ends, and the link has resistance: about 39 mΩ on VIN and 36 mΩ on rail ground at
  20 °C. The power parts sit at the half-pitch end. Fed from the in-line end at full load, the two legs of the
  link drop about 0.10 V.
- On a carrier, solder the module flat onto plain round pads, through the holes, with no pins. A carrier can
  solder to either rail end or to both, and the module comes off again on a hot plate.

## Power

| Hole or port | Rating |
|---|---|
| VIN (rail holes) | 5 V nominal. Keep it at or below 5.8 V, the stand-off voltage of the TVS across VIN. A 9 to 12 V mistake makes that TVS fail short. A supply that limits its current below about 0.13 A leaves the TVS intact at 25 °C. 3.3 V on the rail does no damage: the module browns out |
| USB-C VBUS | 5 V. The over-voltage switch opens between 6.03 and 6.36 V. The port survives up to 18 V on VBUS and CC. The protection does not cover a 20 V (USB PD) source |
| 3V3 hole (R outer 17) | The regulator's output. 500 mA for your parts up to 120 °C ambient. Above that the rating falls: 225 mA at 125 °C until the oven test gives a measured figure |

- Either input works alone. With both present, the higher one feeds the regulator, and the module blocks the
  other input. Microamperes of leakage flow back into the blocked input.
- A module turned 180° is safe. The holes are symmetric about the rail, so a module plugged in backwards swaps
  VIN and rail ground. It survives that for any length of time, and it runs from USB if USB is present.
- **USB-only: use the GND holes.** With USB power alone and nothing driving the + rail row, the RAIL GND row is
  not a return path. If the TVS across VIN leaks at its datasheet maximum for 85 °C, the row can carry up to
  about 8 mA at 125 °C. Ground your parts at the GND holes in the rows. The same sentence is on the bottom of the
  board. The RAIL GND row becomes a return when the + row carries about 3 V or more, for example with the 3V3
  hole jumpered to it. Keep a 5 V supply off a + row that a jumper ties to the 3V3 hole.
- The module does not limit its USB current to 500 or 900 mA. At its own peak, with 500 mA taken from the 3V3
  hole, it draws up to about 0.74 A from VBUS, which is more than a default USB 2.0 port supplies. The switch on
  VBUS is fault protection that limits at 1.88 to 2.29 A.
- **3V3 is an output: do not connect another supply.** The same sentence is on the bottom of the board, under
  the USB-only one. The regulator pushes up to its current limit, 4 to 5.5 A, into a supply that sits below its
  3.322 V set point, and only thermal shutdown ends that. A nominal 3.3 V supply is below that set point about
  half the time. The module is designed to survive a supply that holds the hole at up to 3.6 V. By inference
  from the regulator's datasheet, the regulator then stops switching, and two bench tests check that.
- A rail-ground MOSFET that fails open goes unnoticed. Two MOSFETs in parallel carry the rail ground, and the
  module has no circuit that detects the loss of one. The other MOSFET carries all of it. At 125 °C ambient,
  with 1.2 A from the regulator and VIN at 4.4 V, it reaches about 149 °C against its 150 °C rating.

## Pin map

Read the table like the picture, with the USB-C end at the top and L on the left. Positions count from the
"in line" end. (TT) marks a hole that takes 4.0 V at most. The bottom of the board names all 112 holes, and the
top names 40 of them, where the parts leave room.

| Position | L outer | L inner | R inner | R outer |
|---|---|---|---|---|
| 28 | PB6 | USB_LOW_CURRENT_MODE | USB_CURRENT_MONITOR | PD1 |
| 27 | PB7 | PG11 | PG10 | PD0 |
| 26 | BOOT0 | PG12 | PG9 | **GND** |
| 25 | PB8 | PG13 | PD7 | PC12 |
| 24 | PB9 | PG14 | PD6 | PC11 |
| 23 | PE0 | PB4 | PD5 | PC10 |
| 22 | PE1 | PB5 | PD4 | PA15 |
| 21 | PE2 | PE3 | PD3 | PB3 |
| 20 | **GND** | PE4 | PD2 | NRST |
| 19 | PE5 | 3V3_POWER_GOOD | USB_FAULT | PA14 |
| 18 | VBAT | PE6 | PC8 | PA13 |
| 17 | PF6 | PC13 | PC7 | 3V3 |
| 16 | PF7 | PF8 | PC6 | **GND** |
| 15 | PF9 | PF10 | PG8 | PA12 |
| 14 | **GND** | PC0 | PG7 | PA11 |
| 13 | PA0 | PC1 | PG6 | PA10 |
| 12 | PA1 | PC2_C (TT) | PD15 | PA9 |
| 11 | PA2 | PC3_C (TT) | PD14 | PA8 |
| 10 | PA3 | **GND** | USB_POWER_GOOD | PC9 |
| 9 | PA4 (TT) | VREF+ | PD13 | **GND** |
| 8 | PA5 (TT) | PB2 | PD12 | PB13 |
| 7 | PA6 | PF11 | PD11 | PB12 |
| 6 | PA7 (TT) | PF14 | PD10 | PB11 |
| 5 | **GND** | PF15 | PD9 | PB10 |
| 4 | PC4 (TT) | PE7 (TT) | PD8 | PE14 |
| 3 | PC5 (TT) | PE8 (TT) | PB15 | PE13 |
| 2 | PB0 (TT) | PE9 (TT) | PB14 | PE12 |
| 1 | PB1 | PE10 | PE15 | PE11 |

The outer rows carry the signals that a breadboard reaches without a jumper:

| Group | Holes |
|---|---|
| CAN 1 | PD0 (RX), PD1 (TX): R outer 27, 28 |
| CAN 2 | PB12 (RX), PB13 (TX): R outer 7, 8 |
| CAN 3 | PF6 (RX), PF7 (TX): L outer 17, 16 |
| Debug | GND, 3V3, SWDIO (PA13), SWCLK (PA14), NRST, SWO (PB3): R outer 16 to 21, six holes in a row |
| USB D−, D+ | PA11, PA12: R outer 14, 15 |
| UART | USART1 on PA9, PA10. USART2 on PA2, PA3. USART3 on PB10, PB11 |
| SPI | SPI1 on PA4 to PA7. SPI3 on PA15, PC10, PC11, PC12. SPI4 on PE11 to PE14 |
| I2C | I2C1 on PB6 to PB9. I2C3 on PA8, PC9 |
| Analog | ADC inputs on L outer 1 to 13 and L inner 11 to 16. VREF+ is on L inner 9 |

Each pin has more functions than these. Section 8 of the
[footprint document](../../../docs/superpowers/specs/2026-12-05-mcu-footprint-design.md) has the full table, with
the LQFP144 pin numbers and the alternate functions.

USART2 and SPI1 use pins inside the analog group, and CAN 3 sits beside it. For precise analog work, keep SPI1
and CAN 3 quiet, or use SPI3, SPI4, CAN 1 and CAN 2.

### Voltage limits on the holes

- Outputs are 3.3 V levels.
- GPIO holes without a mark take 5 V while the module has power, and 4.0 V without power. To hold more than 4 V
  on a pin, switch its internal pull-up and pull-down off.
- (TT) holes take 4.0 V at most, with or without power. Three of the four SPI1 pins are (TT), so use SPI3 or
  SPI4 for a 5 V SPI part.
- NRST, VREF+ and VBAT take 4.0 V at most.
- BOOT0 takes 0 to 5 V. Its ESD diode conducts above about 5.9 V, and a stiff source above that destroys the
  diode.

### Holes with a condition

| Hole | Condition |
|---|---|
| PA11, PA12 | Also wired to the USB-C. Keep their breadboard strips empty when you use the USB-C port |
| NRST | Also wired to the RESET button. Drive it with an open-drain output only |
| BOOT0 | Also wired to the BOOT0 button, through 1 kΩ. A carrier may drive it |
| VREF+ | R1 (47 Ω) ties it to the 3.3 V analog supply, so the ADC works with no setup. Remove R1 before you drive an external reference. Do not load this hole |
| VBAT | Backup supply. With no battery, the module feeds it from 3.3 V through a diode and a resistor. A battery on the hole does not feed the 3.3 V rail. A carrier that adds a primary cell needs its own series diode |
| PC13 | Low drive, ±3 mA: it suits a button input but not an LED |
| PC2_C, PC3_C | Direct ADC3 inputs. Digital functions reach these holes through an analog switch, 1 mA at most |
| PA13, PA14, PA15, PB3, PB4 | Debug pins after reset. Firmware must reassign PA15, PB3 and PB4 before it uses them as GPIO |

### The five holes of the power chips

These are pins of the power chips, with no ESD protection. A carrier that uses inner-row signals takes its ground
from the nearest outer-row GND hole.

| Hole | Type | Meaning | You fit |
|---|---|---|---|
| 3V3_POWER_GOOD (L inner 19) | Open drain | High when the 3.3 V rail is in regulation | A pull-up of 4.7 kΩ or more to 3.3 V. The microcontroller's internal pull-up works |
| USB_POWER_GOOD (R inner 10) | Open drain | High when USB power passes the switch | A pull-up of 1 kΩ or more to 3.3 V. The internal pull-up works |
| USB_FAULT (R inner 19) | Open drain | Low on a USB fault: VBUS too low or too high, reverse current, over-temperature | A pull-up of 1 kΩ or more to 3.3 V. The internal pull-up works |
| USB_CURRENT_MONITOR (R inner 28) | Current output | About 52 µA per ampere of VBUS current (47.8 to 57.2) | A resistor to GND of 1 kΩ or more, for example 15.8 kΩ for 0.83 V per ampere. Fit no capacitor. Fit the resistor before you wire the hole to a microcontroller pin |
| USB_LOW_CURRENT_MODE (L inner 28) | Input, 10 kΩ pull-down on the module | High cuts the USB current limit to 0.55 to 0.8 A | A push-pull output. A pull-up alone cannot lift it |

- Absolute maximum on these holes: 7 V on USB_CURRENT_MONITOR, 19.5 V on 3V3_POWER_GOOD, 20 V on the other
  three.
- With no USB power, USB_FAULT reads high, and USB_POWER_GOOD probably reads high too. Neither tells you that a
  cable is in the port.
- Below 1 A the current monitor is a rough guide, and the module draws less than that.
- In the low-current mode about 260 mA remain for the 3V3 hole at the microcontroller's peak. A heavier load
  browns the module out.

## Load firmware

With no programmer, hold BOOT0, press and release RESET, then release BOOT0. The ROM bootloader starts and
listens for USB DFU on the USB-C port. It also listens on USART1, USART2, USART3, CAN 1, I2C1, I2C3, SPI1, SPI3
and SPI4, all on outer-row holes.

With a debug probe, use the six debug holes, R outer 16 to 21.

## Firmware requirements

1. For the core supply, write the direct-SMPS configuration to PWR_CR3 once after power-on reset, before any
   change of voltage scaling or clock.
2. Scale the clock with temperature, because the module does not promise a fixed clock at 125 °C. Read the
   on-chip temperature sensor. Run at the highest voltage-scaling level (VOS0, up to 550 MHz) while the reading
   is below 98 °C. Step the clock down as the reading rises, and hold the reading at or below 133 °C. At 125 °C
   ambient, worst-case silicon manages about 170 MHz with no margin.
3. Write LSEDRV, the drive setting of the 32.768 kHz oscillator (LSE), before you enable the LSE. The reference
   manual requires that order (RM0468 Rev 3, p. 322). Then enable the LSE clock security system. Use one LSEDRV
   setting at every temperature: 10 (medium high). Do not use 11 until the drive-level check under
   [Test status](#test-status) passes at 11. ST's application note AN5419 Rev 3 has the LSEDRV encoding swapped,
   so follow RM0468.
4. Leave the voltage reference buffer (VREFBUF) off while R1 is on the board.

## Ratings and exceptions

Every GDH module must meet −40 to +125 °C ambient. This module's own rule adds an AEC-Q qualification on each
part's exact order code. The module departs from those two rules in the places below. Section 9 of the
[footprint document](../../../docs/superpowers/specs/2026-12-05-mcu-footprint-design.md) has the evidence for
each line.

| Part | Departure | What it means for you |
|---|---|---|
| Microcontroller, STM32H725ZGT3 | Rated −40 to +125 °C ambient. It is not AEC-Q100 qualified | You get the temperature range without the AEC-Q100 qualification |
| USB-C receptacle, Molex 201267-0005 | The search found no USB-C receptacle rated to +125 °C. Molex's part sheet says +105 °C and its family datasheet says +85 °C for this part. Treat it as a +85 °C part until Molex settles it | The USB-C port is a service port. In a hot, sealed installation, use the PA11 and PA12 holes for USB |
| 32.768 kHz crystal, Micro Crystal CM7V-T1A | Rated to +125 °C. The board beside the microcontroller reaches an estimated 133 to 143 °C at 125 °C ambient. The search for an AEC-qualified crystal or oscillator rated to +150 °C found none | Firmware enables the LSE clock security system. It detects a stopped crystal in Run, Stop and Standby, but not in VBAT mode |
| Buttons, C&K KSC623J LFG | The search found no tactile switch with an AEC-Q200 qualification. C&K rates this one for −40 to +125 °C, and it has gold contacts | Nothing changes in use |
| 3V3 hole | 500 mA up to 120 °C ambient, 225 mA at 125 °C | Derate your load when hot. The oven test can relax the 225 mA figure or tighten it |
| USB VBUS | The over-voltage switch covers 18 V. Its absolute maximum is 20 V | Do not connect a source that can put out 20 V |

The design also has exceptions that concern part series and sourcing: a second capacitor series, a wider
tolerance on the load capacitors of the 40 MHz crystal, one X8L capacitor, three resistor series, and parts
bought outside LCSC. They leave the ratings above as they are. Section 9 lists them.

## Test status

These tests are mandatory on the first boards:

- ESD to IEC 61000-4-2 at the USB-C shell, VBUS, D+ and D−.
- A 125 °C oven soak at 1.2 A from the regulator, with the 3V3 hole loaded. It decides the 3V3 hole's rating
  above 120 °C.
- USB hot-plug and re-enable after an over-voltage trip.
- Soft start and the gate-enable window of the regulator.

Other open checks:

- The swing at the 32.768 kHz oscillator pin OSC32_IN, at LSEDRV 10 and 11, at 25 °C and hot. It gives the
  crystal's drive level.
  Pass: at most 3.02 V peak to peak ([calculation](../../../docs/superpowers/specs/mcu-calculations/lse_crystal_drive_level.py)).
  The limit is for an estimated series resistance of 100 kΩ in the hot crystal. Micro Crystal publishes a maximum of
  70 kΩ at 25 °C and no figure for a hot crystal.
- The saturation current of the 3.3 V regulator's inductor at 125 °C, from Coilcraft's data or a measurement.
  The core supply's inductor passes on TDK's published reference curves, which TDK does not guarantee: 2.46 A at
  150 °C against the 1.7 A it needs ([calculation](../../../docs/superpowers/specs/mcu-calculations/smps_inductor_hot_saturation.py)).
- USB_POWER_GOOD and USB_FAULT with no USB power.
- Molex's temperature rating for the receptacle.
- 3.6 V from another supply on the 3V3 hole, with and without an input, and the module turned 180° with a shared
  ground (power-path document, section 7).
- USB errors while the rail load steps. On the bottom layer, D− (PA11) runs 0.185 mm from the rail ground track
  for 7.05 mm and 0.225 mm from it for 10.5 mm (`kicad/fabrication-notes.md`).
- The load capacitors of the 40 MHz crystal. They start at 8 pF, which assumes a stray capacitance of about 4
  to 4.5 pF. A bench measurement sets the final value (circuit blocks document, B14).

[Issue 1](https://github.com/jlaustill/gdh-electric/issues/1) tracks the open items.

## Build one

| File | Content |
|---|---|
| `Gerber.zip` | Fabrication files |
| `BOM.csv` | 43 rows, 93 placements. UTF-8, tab-delimited |
| `PickAndPlace.csv` | Part positions |
| `Schematic.svg`, `Schematic.pdf` | The schematic |
| `datasheets/` | A datasheet for each BOM row, plus three supporting files: two for the USB-C receptacle and the TDK capacitor catalog that the design documents cite |
| `kicad/` | The KiCad 9 project, the tables that the scripts build the board from, and `fabrication-notes.md` |

The board has 4 layers and is 1.6 mm thick, with 1 oz copper on all four layers, an ENIG finish, and vias covered
by solder mask. All parts go on the top. The assembler solders the four shell legs of the USB-C receptacle as
through-hole legs and trims them flush with the bottom. The receptacle's face stands 0.18 mm past the board edge,
so that edge takes no panel rail. The section "Notes for the order" in `kicad/fabrication-notes.md` has the full
list.

LCSC does not stock every part. Section 9 of the footprint document lists each BOM row with no LCSC code or no
LCSC stock, as seen on 2026-12-06, so check stock again before an order. For the microcontroller, LCSC lists only
the STM32H725ZGT6, which is the 85 °C part. Reject any code that ends in 6.

Python scripts in `docs/superpowers/specs/mcu-kicad/` build the board from the tables in `kicad/` and check it.
Their tests are in the same folder.

## Design record

| Document | Content |
|---|---|
| [Footprint and pin-out](../../../docs/superpowers/specs/2026-12-05-mcu-footprint-design.md) | Form factor, pin map, ratings and exceptions |
| [Microcontroller selection](../../../docs/superpowers/specs/2026-12-03-mcu-selection-design.md) | Why this part, and its thermal limits |
| [Circuit blocks](../../../docs/superpowers/specs/2026-12-05-mcu-circuit-blocks.md) | The circuit around the microcontroller |
| [Power path](../../../docs/superpowers/specs/2026-12-05-mcu-power-path-parts.md) | Regulator, input ORing, reverse polarity |
| [USB-C port](../../../docs/superpowers/specs/2026-12-05-mcu-usb-c-parts.md) | Receptacle, ESD, over-voltage |
| [Passives](../../../docs/superpowers/specs/2026-12-05-mcu-passives.md) | Capacitors, inductor, resistors |
| [Crystals](../../../docs/superpowers/specs/2026-12-05-mcu-crystal-research.md) | Crystal choice and margins |
| [Fabrication notes](kicad/fabrication-notes.md) | Layout decisions, as-built figures, order notes |

## License

GDH Electric dedicates the design files to the public domain under CC0 1.0 (`LICENSE` at the repository root).
The two KiCad library files hold items copied from the KiCad libraries, which stay CC-BY-SA 4.0, and
`kicad/NOTICE.md` lists them. The datasheets belong to their makers.
