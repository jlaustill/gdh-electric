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
| PWR_CR3 before supply config | The register before the application wrote it, and on the H723 whether it was already locked |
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
- The application enumerates as 0483:5740 after flashing, and after a reset with BOOT0 low.
- Two `pio run -t upload` runs in a row, started from the running application with no
  jumper and no button, each ended with the application's serial port back.

## Findings

### The first leave after a software entry restarts the ROM

After the application jumps into ROM bootloader V9.2, the first DFU leave request makes
the ROM re-enumerate as DFU instead of starting the application. The second leave starts
it. A bare leave with no download does the same. No reset happens in between: RCC_RSR
reads 0 at the next application start. Moving the jump ahead of all Arduino start-up code
changed nothing. The ROM entered with BOOT0 at reset leaves on the first request. The
upload script sends up to two extra leave requests to cover this. V9.3 is untested.

### V9.2 locks PWR_CR3 before the application writes it

On this board PWR_CR3 read 0x42 before the application wrote it: already written, so
locked until a power cycle. The H723 has no SMPS, so LDO is its only setting, the locked
value matches, and nothing goes wrong. The H725 on the module needs the direct-SMPS
setting. If its ROM is V9.2 and it locks PWR_CR3 at another value, the application cannot
apply its setting until a power cycle. This board cannot show what V9.2 writes on an SMPS
part. Run `info` on the first module after a DFU upload, before any power cycle.

### The firmware sends nothing unasked

After the port enumerates, the Linux tty echoes received bytes until the terminal program
switches it to raw mode. A banner that the firmware sent as soon as the host raised DTR
came back to it as input.

## Porting to the module

- Set `requestedSupplyConfig` to `PWR_DIRECT_SMPS_SUPPLY`.
- Replace the clock setup with one for the module's 40 MHz crystal, or keep the HSI setup.
- Add a PlatformIO environment for the H725 with the same build flags and scripts.
