# crd-mcp2562 bench test

Functional test for an assembled crd-mcp2562 board. A Teensy 4.1 drives the board under
test. An ESP32-S3 with an off-the-shelf SN65HVD230 transceiver is the known-good node
on the other end of the bus.

## Wiring

| Teensy 4.1 | Board under test | | ESP32-S3 | SN65HVD230 |
|---|---|---|---|---|
| Pin 1 (CTX2) | TX | | GPIO4 | TX (its D input) |
| Pin 0 (CRX2) | RX | | GPIO5 | RX (its R output) |
| Pin 2 | ENABLE / STBY | | 3V3 | 3V3 |
| 5V (VIN) | +5V | | GND | GND |
| 3.3V | MCUV | | | |
| GND | DGND | | | |

- CANH to CANH and CANL to CANL between the board and the SN65HVD230. Join the two GNDs.
- The board has no termination resistor; the carrier is meant to supply it. Put 120 Ω across
  CANH/CANL at the board end. Most SN65HVD230 breakouts already have a 120 Ω at their end.
  With power off, CANH to CANL should measure about 60 Ω.
- Wire TX to TX and RX to RX. Transceiver pins are named from the microcontroller's side,
  so they are not crossed the way UART lines are.

## Running

```sh
cd esp32s3  && pio run -t upload && pio device monitor   # reference node, leave running
cd teensy41 && pio run -t upload && pio device monitor   # test master, prints PASS/FAIL
```

Use the ESP32 board's **UART** port (the log is printed there) and plug both boards
straight into the computer: KVM-switch USB ports often pass only keyboards and mice.
If the Teensy upload says `error writing to Teensy`, run it again; the first attempt
sometimes races the Teensy's reboot into its bootloader.

The test runs when the Teensy's serial monitor connects. Send `r` to run it again.
To swap boards, unplug the Teensy's USB (that powers down the board), swap, plug it
back in, and reopen the monitor.

| Phase | STBY | Passes when |
|---|---|---|
| Normal 1 | low | ~300 frames each way in 3 s, zero sequence gaps, Teensy controller Error Active |
| Standby | high | zero frames received, and the Teensy's probe frame goes unacknowledged |
| Normal 2 | low | same as Normal 1: the board recovers from Standby on its own |

While the board is in Standby, the ESP32's log shows `heard 0/s` and "error passive:
nobody is acknowledging". Its log also prints one "standby probe delivered" line per run,
which is expected: the probe waits in the Teensy's mailbox until the board wakes.
