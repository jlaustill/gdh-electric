# USB CDC and software DFU bench test

Firmware for the one-cable path the mcu-stm32h725 module depends on. The STM32's ROM
bootloader takes new firmware over USB DFU, the application comes up as a USB serial port
on the same connector, and the application can send the chip back into the ROM bootloader
when the host asks. A firmware update needs no BOOT0 button and no debug probe.

It runs on a NUCLEO-H723ZG today. The H723 and the module's H725 share the H72x/73x ROM
bootloader and the USB pins (PA11/PA12, full speed).

## Nucleo setup

Power the board through CN1, the ST-LINK connector. CN13, the user USB connector, cannot
power it, and UM2407 §7.6.6 warns that a cable in CN13 on an unpowered board can inject
current into the STM32's pins, so power comes first. A plain USB charger on CN1 is enough,
and then the PC sees only the STM32's own USB, as it would on the module. With a charger,
set JP2 to [7-8] CHGR (UM2407 §7.4.4).

Connect CN13 (Micro-AB) to the PC for data. BOOT0 is a jumper on CN11 [5-7], needed once,
for the first flash.

## Flashing

First time, or after a crash before USB comes up: put the BOOT0 jumper on, press RESET,
take the jumper off, then

```sh
pio run -t upload
```

After that, with the application running, the same command runs the whole update:

1. `scripts/enter_dfu.py` opens the application's serial port at 1200 baud and closes it.
   The firmware takes that as a request, resets and jumps into the ROM bootloader.
2. dfu-util writes the image and sends the leave request.
3. The script waits for the application's serial port. The upload fails if it does not
   come back within 15 s.

`scripts/dfu_upload.py` wraps dfu-util. After `:leave` the bootloader jumps away before
dfu-util can read its final status, so dfu-util exits with 74 even when the download
worked. The wrapper passes only if dfu-util reported the download complete and the sole
error came after the leave request.

## Talking to it

```sh
pio device monitor
```

The firmware sends nothing until asked. It answers `info`, `bootloader` and `help`, and
echoes any other line back. `info` reports:

| Line | What it shows |
|---|---|
| ROM bootloader ID | The byte at 0x1FF1E7FE: 0x92 is V9.2, 0x93 is V9.3 (AN2606 Table 144) |
| PWR_CR3 at SystemClock_Config | The register when the clock setup starts, after the startup code's ExitRun0Mode has run |
| supply config | Whether the application's supply setting reads back as requested |
| since power-on | Application starts and jumps to the ROM bootloader, counted in backup registers |
| reset cause | RCC_RSR at this start, cleared after reading |

## How the jump works

A 1200-baud touch, or the `bootloader` command, writes a request value into RTC backup
register 7 and resets the chip. A function in `.preinit_array` runs before any C++
constructor, so before the Arduino core touches the caches, SysTick or the clocks. It sees
the request, clears it, reads the register back, and jumps to 0x1FF09800, the bootloader
start address in AN2606 §62.

If the clear does not read back, the firmware cancels the jump. A request that stays set would
send every start of the application back into the bootloader, including the bootloader's
own jump to the new firmware. On a board with a VBAT cell a power cycle would not end that
loop.

The application clocks the core from HSI and USB from HSI48, trimmed by the clock recovery
system against the host's start-of-frame packets. The Nucleo variant's default clock comes
from the ST-LINK's MCO output, and with the ST-LINK on a charger nothing guarantees that
output.

## Results, 2026-12-19

Board: NUCLEO-H723ZG, ROM bootloader ID 0x92 (V9.2), ST-LINK on a USB charger.

- ROM DFU enumerates on CN13 as 0483:df11 with BOOT0 high.
- The application enumerates as 0483:5740 after flashing, after a power cycle and after a
  RESET press, all with BOOT0 low. The RESET press read RCC_RSR 0x420000 (PINRSTF and
  CPURSTF). A power cycle clears the backup registers, so the counters start over. A
  power cycle with no button press reads 2 starts, and the second has the same pin-reset
  cause: something on the Nucleo pulls NRST after power-up. We suspect the ST-LINK, which
  drives NRST. The module has no ST-LINK.
- Two `pio run -t upload` runs in a row, started from the running application with no
  jumper and no button, each ended with the application's serial port back. Each needed
  one extra leave request (see below).
- The `bootloader` command also reaches the ROM, with the same two-leave behavior.

## Findings

### The first leave after a software entry restarts the ROM

After the application jumps into ROM bootloader V9.2, the first DFU leave request makes
the ROM re-enumerate as DFU instead of starting the application. The second leave starts
it. A bare leave with no download does the same. RCC_RSR reads 0 at the next application
start, and a RESET press shows the register does record resets, so either the ROM starts
the application without a reset or it clears the flags itself. Moving the jump ahead of
all Arduino start-up code changed nothing. The ROM entered with BOOT0 at reset leaves on
the first request. The upload script sends up to two extra leave requests to cover this.
We have not tested V9.3.

### STM32duino's startup code sets the supply before the application runs

PWR_CR3's supply bits take one write per power-on. AN2606 Table 144 says ROM bootloader
V9.2 writes the register itself, and this board has V9.2. STM32duino's `ExitRun0Mode` also
writes it, first thing after every reset, using the supply that a `USE_PWR_*` macro names.
The Nucleo-H723ZG variant defines `USE_PWR_LDO_SUPPLY`, so PWR_CR3's supply bits read 0x42
(LDO, locked) by the time the clock setup starts. A ROM write of any other value would
show here, so the ROM either wrote the LDO setting too or wrote nothing, and the reading
cannot tell which. The Nucleo runs on its LDO either way.

On an SMPS part like the module's H725, `USE_PWR_LDO_SUPPLY` makes `ExitRun0Mode` clear
SMPSEN and lock the LDO setting, the wrong supply for the module's direct-SMPS wiring. A
V9.2 ROM may also lock its own value before the application starts. To check that, build
for the module once with no `USE_PWR_*` macro, then run `info` right after a DFU upload,
before any power cycle.

### The firmware sends nothing unasked

After the port enumerates, the Linux tty echoes received bytes until the terminal program
switches it to raw mode. A banner that the firmware sent as soon as the host raised DTR
came back to it as input.

## Porting to the module

- Do not build the module against the Nucleo-H723ZG variant: it defines
  `USE_PWR_LDO_SUPPLY`. Use the generic H725 variant with `-D USE_PWR_DIRECT_SMPS_SUPPLY`,
  so `ExitRun0Mode` writes the right supply before any other code runs.
- Set `requestedSupplyConfig` to `PWR_DIRECT_SMPS_SUPPLY`.
- Replace the clock setup with one for the module's 40 MHz crystal, or keep the HSI setup.
- Add a PlatformIO environment for the H725 with the same build flags and scripts.
