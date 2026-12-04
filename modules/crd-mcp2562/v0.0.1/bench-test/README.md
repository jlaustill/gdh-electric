# crd-mcp2562 bench test

Functional and stress test for an assembled crd-mcp2562 board. A Teensy (4.1 or MicroMod)
drives the board under test. An ESP32-S3 with an off-the-shelf SN65HVD230 transceiver is
the known-good node on the other end of the bus.

## Wiring

**Test master, either one:**

| Board under test | Teensy 4.1 (`-e teensy41`) | MicroMod Teensy on the SparkFun ATP carrier (`-e teensymm`) |
|---|---|---|
| TX | Pin 1 (CTX2) | `CAN TX`: header J25 pin 3 |
| RX | Pin 0 (CRX2) | `CAN RX`: header J25 pin 2 (**not** pin 1, RX1) |
| ENABLE / STBY | Pin 2 | `D0`: header J25 pin 6 |
| +5V | 5V (VIN) | `VIN` on the power header (USB 5 V out when USB-powered) |
| MCUV | 3.3V | `3.3V` on the power header (next to VIN) |
| DGND | GND | `GND` (J25 pin 8, or the power header) |

ATP header J25 order: RX1, CAN RX, CAN TX, TX2, RX2, D0, D1, GND. Power header order:
VIN, 3.3V, RESET, GND. Leave RESET unconnected. Never let MCUV touch VIN: 5 V on the
MCP2562's VIO makes its RX pin drive 5 V into the Teensy's 3.3 V-only input.

**Reference node:** ESP32-S3 GPIO4 → SN65HVD230 TX (its D input), GPIO5 → SN65HVD230 RX
(its R output), 3V3 and GND.

- CANH to CANH and CANL to CANL between the board and the SN65HVD230. Join the GNDs.
- The board has no termination resistor; the carrier is meant to supply it. Put 120 Ω across
  CANH/CANL at the board end. Most SN65HVD230 breakouts already have a 120 Ω at their end.
  With power off, CANH to CANL should measure about 60 Ω.
- Wire TX to TX and RX to RX. Transceiver pins are named from the microcontroller's side,
  so they are not crossed the way UART lines are.
- Before connecting a board, measure it with power off: +5V→MCUV, +5V→DGND and MCUV→DGND
  should all read hundreds of kΩ or more.

## Running

```sh
cd esp32s3  && pio run -t upload && pio device monitor                 # reference node, leave running
cd teensy41 && pio run -e teensymm -t upload && pio device monitor     # or -e teensy41
```

Use the ESP32 board's **UART** port (the log is printed there) and plug both boards
straight into the computer: KVM-switch USB ports often pass only keyboards and mice.
Use data cables: a charge-only cable gives no USB activity at all.
If the Teensy upload says `error writing to Teensy`, run it again; the first attempt
sometimes races the Teensy's reboot into its bootloader.

The functional test runs when the Teensy's serial monitor connects. Commands:

| Key | What it does | Time |
|---|---|---|
| `p` | Wiring probe: checks TX, RX, STBY and power by driving the CAN pins directly | 1 s |
| `r` | Functional test: Normal / Standby / Normal | 9 s |
| `s` | Stress test: back-to-back self-checking traffic at 500 kbit/s and 1 Mbit/s, then stuck TX | 35 s |
| `k` | Soak (burn-in): the 1 Mbit/s stress run for 24 h, a progress line each minute, first error time-stamped; any key ends it early with a verdict | 24 h |
| `w` | Watch mode: steady traffic with outage detection, for pulling and shorting wires | until a key |

To swap boards, unplug the Teensy's USB (that powers down the board), swap, plug it
back in, reopen the monitor, and run `p` before anything else.

### Functional test

| Phase | STBY | Passes when |
|---|---|---|
| Normal 1 | low | ~300 frames each way in 3 s, zero sequence gaps, Teensy controller Error Active |
| Standby | high | zero frames received, and the Teensy's probe frame goes unacknowledged |
| Normal 2 | low | same as Normal 1: the board recovers from Standby on its own |

While the board is in Standby, the ESP32's log shows `heard 0/s` and "error passive:
nobody is acknowledging". Its log also prints one "standby probe delivered" line per run,
which is expected: the probe waits in the Teensy's mailbox until the board wakes.

### Stress test

Each stress frame is fully determined by its sender and sequence number
(`common/bench_protocol.h`), so every received frame is checked bit for bit. Over 180
frames the stream covers every length 0–8, 11- and 29-bit IDs, and 0x00 / 0xFF / 0x55 /
0xAA / random payloads.

| Phase | Passes when |
|---|---|
| Stress 500k, Stress 1M | 10 s each at ~94% bus load: zero lost, zero corrupt, zero bus errors, no bus-off |
| Stuck TX | holding TX low drives the bus dominant, the MCP2562 releases it within 0.5–5 ms (datasheet tPDT typ 1.25 ms), the other node keeps talking, and both directions recover |

Receive overruns on either microcontroller make a phase INCONCLUSIVE rather than FAIL:
they are a test-harness limit, not the board.

## Results

| Board | Date | Tester | Functional | Stress 500k | Stress 1M | Stuck TX release | 24 h soak (1M) |
|---|---|---|---|---|---|---|---|
| #1 | 2026-12-03 | Teensy 4.1 | PASS ×3 | (not run) | (not run) | (not run) | (not run) |
| #1 | 2026-12-03 | MicroMod Teensy | PASS | PASS ×2, 0 errors | PASS ×2, 0 errors | 1.036 ms | PASS (judged)¹ |

¹ Board #1 soak, 2026-12-03 14:13 to 2026-12-04 14:13: 968,388,382 frames, 0 lost, 0 corrupt.
The firmware reported FAIL because of 2 bus errors, at 18 h 08 m and 19 h 06 m. Both were single,
automatically retransmitted errors, and both happened when the breadboard was moved by hand, so they
are counted against the bench, not the board. Leave the bench untouched during a soak.
