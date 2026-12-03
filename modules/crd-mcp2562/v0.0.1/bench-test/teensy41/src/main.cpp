// crd-mcp2562 bench test, Teensy side (the test master).
//
// Teensy 4.1:      board under test on CAN2 (pin 1 = TX, pin 0 = RX), STBY on pin 2.
// MicroMod Teensy: board under test on the carrier's CAN_TX / CAN_RX (CAN3,
//                  Teensy pins 31 / 30), STBY on the carrier's D0 (Teensy pin 4).
// A reference node (ESP32-S3 + SN65HVD230) is the other end of the bus and
// follows our commands (see bench_protocol.h).
//
// Serial commands:
//   r  functional test: Normal / Standby / Normal, about 9 s (also runs on connect)
//   s  stress suite: back-to-back self-checking traffic at 500 kbit/s and
//      1 Mbit/s, then the stuck-TX test, about 30 s
//   w  watch mode: steady traffic with outage detection, for pulling and
//      shorting wires by hand; any key exits

#include <Arduino.h>
#include <FlexCAN_T4.h>
#include "bench_protocol.h"

using namespace bench;

namespace {

// Pin numbers and the processor pads behind them (the stuck-TX test takes the
// pads away from FlexCAN, so it needs the pad registers, not just pin numbers).
#if defined(ARDUINO_TEENSY_MICROMOD)
#define BENCH_CAN CAN3
#define BENCH_BOARD_NAME "MicroMod Teensy, CAN3 on CAN_TX/CAN_RX, STBY on D0"
#define CAN_TX_MUX IOMUXC_SW_MUX_CTL_PAD_GPIO_EMC_36
#define CAN_TX_PAD IOMUXC_SW_PAD_CTL_PAD_GPIO_EMC_36
#define CAN_RX_MUX IOMUXC_SW_MUX_CTL_PAD_GPIO_EMC_37
#define CAN_RX_PAD IOMUXC_SW_PAD_CTL_PAD_GPIO_EMC_37
constexpr uint8_t CAN_RX_PIN = 30;  // carrier CAN_RX, pad GPIO_EMC_37
constexpr uint8_t CAN_TX_PIN = 31;  // carrier CAN_TX, pad GPIO_EMC_36
constexpr uint8_t STANDBY_PIN = 4;  // carrier D0; module STBY: LOW = Normal, HIGH = Standby
#else
#define BENCH_CAN CAN2
#define BENCH_BOARD_NAME "Teensy 4.1, CAN2 on pins 0/1, STBY on pin 2"
#define CAN_TX_MUX IOMUXC_SW_MUX_CTL_PAD_GPIO_AD_B0_02
#define CAN_TX_PAD IOMUXC_SW_PAD_CTL_PAD_GPIO_AD_B0_02
#define CAN_RX_MUX IOMUXC_SW_MUX_CTL_PAD_GPIO_AD_B0_03
#define CAN_RX_PAD IOMUXC_SW_PAD_CTL_PAD_GPIO_AD_B0_03
constexpr uint8_t CAN_RX_PIN = 0;   // CRX2, pad GPIO_AD_B0_03
constexpr uint8_t CAN_TX_PIN = 1;   // CTX2, pad GPIO_AD_B0_02
constexpr uint8_t STANDBY_PIN = 2;  // module STBY: LOW = Normal, HIGH = Standby
#endif

constexpr uint32_t SEND_PERIOD_MS = 10;
constexpr uint32_t NORMAL_PHASE_MS = 3000;
constexpr uint32_t STANDBY_PHASE_MS = 2000;
constexpr uint32_t SETTLE_MS = 300;  // ignored after each mode change
constexpr uint32_t STRESS_SECONDS = 10;
constexpr uint32_t SOAK_SECONDS = 24 * 3600;
constexpr uint32_t SOAK_REPORT_SECONDS = 60;
constexpr uint8_t STRESS_QUEUE_DEPTH = 4;  // frames waiting behind the transmit mailbox
constexpr uint32_t STUCK_HOLD_MS = 300;
constexpr uint32_t OUTAGE_MS = 100;

FlexCAN_T4<BENCH_CAN, RX_SIZE_256, TX_SIZE_16> can;

enum class Traffic { None, Functional, Stress };

// ---------------------------------------------------------------------------
// Bus state
// ---------------------------------------------------------------------------

// Monotonic counters for the functional test. A phase's result is the
// difference between two snapshots.
struct BusCounters {
  uint32_t framesSent = 0;          // our counter frames the controller accepted
  uint32_t framesFromEsp32 = 0;     // valid counter frames received from the ESP32
  uint32_t gapsInEsp32Sequence = 0;
  uint32_t esp32HeardFromUs = 0;    // latest value the ESP32 reported
  uint16_t esp32GapsInOurSequence = 0;
  uint32_t esp32Restarts = 0;       // its reported counters went backwards
};

// What the ESP32 last reported on its status frames.
struct Esp32Status {
  uint32_t stressValid = 0;
  uint16_t stressGaps = 0;
  uint8_t stressCorrupt = 0;
  uint16_t busErrors = 0;
  uint16_t missedFrames = 0;  // its receive queue overflowed: a test-harness limit
  uint8_t peakTransmitErrors = 0;
  uint8_t peakReceiveErrors = 0;
  uint8_t busOffCount = 0;
  uint32_t receivedAt = 0;
};

BusCounters counters;
Esp32Status esp32Status;
uint8_t currentBitrateCode = BITRATE_500K;
uint16_t nextSequence = 0;
uint32_t nextSendAt = 0;  // one global schedule, so functional traffic stays at 100/s
uint16_t lastEsp32Sequence = 0;
bool haveEsp32Sequence = false;
uint32_t esp32FramesSeen = 0;  // any frame from the ESP32
uint32_t lastEsp32FrameAt = 0;
uint32_t testRunNumber = 0;

// Stress traffic
StressReceiver stressReceiver;
uint32_t nextStressFrame = 0;
uint32_t stressFramesSent = 0;
uint64_t stressBitsSent = 0;
uint32_t fifoOverruns = 0;  // our receive FIFO overflowed: a test-harness limit
uint8_t peakTransmitErrors = 0;
uint8_t peakReceiveErrors = 0;

// Fault confinement state, read straight from the FlexCAN registers.
// (FlexCAN_T4's error() misreports Error Passive, and its interrupt handler
// clears ESR1's error flags, so the error counters are the reliable signal.)
struct ControllerHealth {
  uint8_t transmitErrors;
  uint8_t receiveErrors;
  uint8_t faultConfinement;  // 0 = Error Active, 1 = Error Passive, 2/3 = Bus Off
};

ControllerHealth readControllerHealth() {
  const uint32_t errorCounters = FLEXCANb_ECR(BENCH_CAN);
  const uint32_t errorStatus = FLEXCANb_ESR1(BENCH_CAN);
  return {static_cast<uint8_t>(errorCounters & 0xFF),
          static_cast<uint8_t>((errorCounters >> 8) & 0xFF),
          static_cast<uint8_t>((errorStatus >> 4) & 0x3)};
}

const char* faultConfinementName(uint8_t state) {
  if (state == 0) return "Error Active";
  if (state == 1) return "Error Passive";
  return "Bus Off";
}

// ---------------------------------------------------------------------------
// Sending
// ---------------------------------------------------------------------------

// seq = 1: send through one mailbox, oldest first. Otherwise frames that pile
// up while nobody acknowledges go out in mailbox/ID order (scrambling the
// stream), and FlexCAN_T4's events() can copy one queued frame into several
// mailboxes. write() returns 1 (in the mailbox) or -1 (queued); both get sent.
bool writeInOrder(CAN_message_t& frame) {
  frame.seq = 1;
  return can.write(frame) != 0;
}

void sendCounterFrame() {
  CAN_message_t frame;
  frame.id = TEENSY_FRAME_ID;
  frame.len = 8;
  putU16(&frame.buf[0], nextSequence);
  putU32(&frame.buf[2], counters.framesFromEsp32);
  putU16(&frame.buf[6], static_cast<uint16_t>(counters.gapsInEsp32Sequence));
  if (writeInOrder(frame)) {
    nextSequence++;
    counters.framesSent++;
  }
}

void sendStressFrame() {
  const StressFrame stress = makeStressFrame(NODE_TEENSY, nextStressFrame);
  CAN_message_t frame;
  frame.id = stress.id;
  frame.flags.extended = stress.extended;
  frame.len = stress.length;
  memcpy(frame.buf, stress.data, stress.length);
  if (writeInOrder(frame)) {
    nextStressFrame++;
    stressFramesSent++;
    stressBitsSent += nominalFrameBits(stress.extended, stress.length);
  }
}

void sendControl(uint8_t command, uint8_t parameter = 0) {
  CAN_message_t frame;
  frame.id = CONTROL_ID;
  frame.len = 2;
  frame.buf[0] = command;
  frame.buf[1] = parameter;
  writeInOrder(frame);
}

void sendStandbyProbe() {
  CAN_message_t frame;
  frame.id = STANDBY_PROBE_ID;
  frame.len = 4;
  memcpy(frame.buf, "STBY", 4);
  can.write(frame);
}

// ---------------------------------------------------------------------------
// Receiving
// ---------------------------------------------------------------------------

void handleCounterFrame(const CAN_message_t& frame) {
  const uint16_t sequence = getU16(&frame.buf[0]);
  if (haveEsp32Sequence) {
    const uint16_t missed = static_cast<uint16_t>(sequence - lastEsp32Sequence - 1);
    counters.gapsInEsp32Sequence += missed;
  }
  lastEsp32Sequence = sequence;
  haveEsp32Sequence = true;
  counters.framesFromEsp32++;
  const uint32_t esp32Heard = getU32(&frame.buf[2]);
  if (esp32Heard < counters.esp32HeardFromUs) counters.esp32Restarts++;
  counters.esp32HeardFromUs = esp32Heard;
  counters.esp32GapsInOurSequence = getU16(&frame.buf[6]);
}

void handleFrame(const CAN_message_t& frame) {
  const bool extended = frame.flags.extended;
  if (isStressFrameFrom(NODE_ESP32, frame.id, extended)) {
    stressReceiver.accept(NODE_ESP32, frame.id, extended, frame.len, frame.buf);
  } else if (extended || frame.len != 8) {
    return;
  } else if (frame.id == ESP32_FRAME_ID) {
    handleCounterFrame(frame);
  } else if (frame.id == STATUS_COUNTS_ID) {
    esp32Status.stressValid = getU32(&frame.buf[0]);
    esp32Status.stressGaps = getU16(&frame.buf[4]);
    esp32Status.stressCorrupt = frame.buf[6];
    esp32Status.receivedAt = millis();
  } else if (frame.id == STATUS_HEALTH_ID) {
    esp32Status.busErrors = getU16(&frame.buf[0]);
    esp32Status.missedFrames = getU16(&frame.buf[2]);
    esp32Status.peakTransmitErrors = frame.buf[4];
    esp32Status.peakReceiveErrors = frame.buf[5];
    esp32Status.busOffCount = frame.buf[6];
  } else {
    return;
  }
  esp32FramesSeen++;
  lastEsp32FrameAt = millis();
}

// One pass: drain the receive FIFO, track errors, keep traffic going.
void pumpOnce(Traffic traffic) {
  CAN_message_t frame;
  while (can.readFIFO(frame)) handleFrame(frame);
  if (FLEXCANb_IFLAG1(BENCH_CAN) & FLEXCAN_IFLAG1_BUF7I) {
    fifoOverruns++;
    FLEXCANb_IFLAG1(BENCH_CAN) = FLEXCAN_IFLAG1_BUF7I;  // write 1 to clear
  }
  const ControllerHealth health = readControllerHealth();
  if (health.transmitErrors > peakTransmitErrors) peakTransmitErrors = health.transmitErrors;
  if (health.receiveErrors > peakReceiveErrors) peakReceiveErrors = health.receiveErrors;

  if (traffic == Traffic::Functional) {
    const uint32_t now = millis();
    if (static_cast<int32_t>(now - nextSendAt) >= 0) {
      // After a pause (Standby), restart the schedule instead of bursting to catch up.
      nextSendAt = (now - nextSendAt > SEND_PERIOD_MS) ? now + SEND_PERIOD_MS : nextSendAt + SEND_PERIOD_MS;
      sendCounterFrame();
    }
  } else if (traffic == Traffic::Stress) {
    while (can.getTXQueueCount() < STRESS_QUEUE_DEPTH) sendStressFrame();
  }
  can.events();  // moves queued frames into the transmit mailbox
}

void serviceBusFor(uint32_t durationMs, Traffic traffic) {
  const uint32_t start = millis();
  while (millis() - start < durationMs) pumpOnce(traffic);
}

// Waits for the ESP32 to be heard at the current bitrate.
bool waitForEsp32(uint32_t timeoutMs) {
  const uint32_t before = esp32FramesSeen;
  const uint32_t start = millis();
  while (millis() - start < timeoutMs) {
    pumpOnce(Traffic::Functional);
    if (esp32FramesSeen - before >= 5) return true;
  }
  return false;
}

// Both nodes must change bitrate together: tell the ESP32 at the old rate,
// then switch ourselves. If the ESP32 doesn't answer, go back to 500 kbit/s
// (the ESP32 falls back on its own after 3 s of silence).
// Our frames not yet on the wire: in the library's queue, or in a transmit
// mailbox (code TX_ONCE). The receive FIFO and its filter table occupy the
// first mailboxes: 6 + 2 * (RFFN + 1) of them.
uint32_t framesWaitingToTransmit() {
  const uint32_t filterSetting = (FLEXCANb_CTRL2(BENCH_CAN) >> 24) & 0xF;
  const uint8_t firstTransmitMailbox = static_cast<uint8_t>(6 + 2 * (filterSetting + 1));
  uint32_t waiting = can.getTXQueueCount();
  for (uint8_t mailbox = firstTransmitMailbox; mailbox < FLEXCANb_MAXMB_SIZE(BENCH_CAN); mailbox++) {
    if (FLEXCAN_get_code(FLEXCANb_MBn_CS(BENCH_CAN, mailbox)) == FLEXCAN_MB_CODE_TX_ONCE) waiting++;
  }
  return waiting;
}

bool waitUntilTransmitted(uint32_t timeoutMs) {
  const uint32_t start = millis();
  while (framesWaitingToTransmit() != 0) {
    if (millis() - start >= timeoutMs) return false;
    pumpOnce(Traffic::None);
  }
  return true;
}

bool switchBitrate(uint8_t code) {
  if (code == currentBitrateCode) return true;
  // setBaudRate enters freeze mode, which the controller grants only between
  // frames, and FlexCAN_T4 waits for it with no timeout. A frame of ours still
  // retrying at the old rate after the ESP32 has switched meets error frames
  // on every try, so the bus never goes quiet and setBaudRate hangs until the
  // ESP32 gives up (3 s). So: empty our mailboxes, send the command, and
  // switch the moment it has gone, while the ESP32 is still reinstalling.
  waitUntilTransmitted(200);
  sendControl(COMMAND_SET_BITRATE, code);
  waitUntilTransmitted(50);
  can.setBaudRate(bitrateFromCode(code));
  currentBitrateCode = code;
  const uint32_t sentBeforeWait = counters.framesSent;
  const uint32_t heardBeforeWait = esp32FramesSeen;
  if (waitForEsp32(1500)) return true;
  // Diagnostics for a failed switch: what our own controller was doing.
  const ControllerHealth health = readControllerHealth();
  Serial.printf("  switch to %lu kbit/s failed: sent %lu, heard %lu from the ESP32 | %s, TX errors %u, RX errors %u\n",
                bitrateFromCode(code) / 1000, counters.framesSent - sentBeforeWait, esp32FramesSeen - heardBeforeWait,
                faultConfinementName(health.faultConfinement), health.transmitErrors, health.receiveErrors);
  Serial.printf("  MCR %08lX CTRL1 %08lX CBT %08lX ESR1 %08lX ECR %08lX, TX queue %u\n",
                FLEXCANb_MCR(BENCH_CAN), FLEXCANb_CTRL1(BENCH_CAN), FLEXCANb_CBT(BENCH_CAN),
                FLEXCANb_ESR1(BENCH_CAN), FLEXCANb_ECR(BENCH_CAN), can.getTXQueueCount());
  can.setBaudRate(bitrateFromCode(BITRATE_500K));
  currentBitrateCode = BITRATE_500K;
  serviceBusFor(3500, Traffic::Functional);
  return false;
}

// ---------------------------------------------------------------------------
// Functional test: Normal / Standby / Normal
// ---------------------------------------------------------------------------

struct PhaseResult {
  BusCounters start;
  BusCounters end;
  ControllerHealth health;
  uint32_t durationMs;
};

PhaseResult runPhase(bool standby, uint32_t durationMs) {
  digitalWriteFast(STANDBY_PIN, standby ? HIGH : LOW);
  const Traffic traffic = standby ? Traffic::None : Traffic::Functional;
  serviceBusFor(SETTLE_MS, traffic);
  PhaseResult result;
  result.start = counters;
  result.durationMs = durationMs;
  if (standby) sendStandbyProbe();
  serviceBusFor(durationMs, traffic);
  result.end = counters;
  result.health = readControllerHealth();
  return result;
}

// Pass/fail rules for a Normal phase. Allow 10% slack on frame counts for
// frames in flight at the phase edges; sequence gaps must be exactly zero.
bool normalPhasePasses(const PhaseResult& phase) {
  const uint32_t expected = phase.durationMs / SEND_PERIOD_MS;
  const uint32_t sent = phase.end.framesSent - phase.start.framesSent;
  const uint32_t received = phase.end.framesFromEsp32 - phase.start.framesFromEsp32;
  const uint32_t heardByEsp32 = phase.end.esp32HeardFromUs - phase.start.esp32HeardFromUs;
  const uint32_t ourGaps = phase.end.gapsInEsp32Sequence - phase.start.gapsInEsp32Sequence;
  const uint16_t esp32Gaps = phase.end.esp32GapsInOurSequence - phase.start.esp32GapsInOurSequence;
  return sent >= expected * 9 / 10 && received >= expected * 9 / 10 &&
         heardByEsp32 >= sent * 9 / 10 && ourGaps == 0 && esp32Gaps == 0 &&
         phase.health.faultConfinement == 0;
}

bool reportNormalPhase(const char* name, const PhaseResult& phase) {
  const bool pass = normalPhasePasses(phase);
  Serial.printf("[%-9s] %s  sent %lu, ESP32 heard %lu (%u gaps) | received %lu from ESP32 (%lu gaps) | %s, TX errors %u, RX errors %u\n",
                name, pass ? "PASS" : "FAIL",
                phase.end.framesSent - phase.start.framesSent,
                phase.end.esp32HeardFromUs - phase.start.esp32HeardFromUs,
                static_cast<uint16_t>(phase.end.esp32GapsInOurSequence - phase.start.esp32GapsInOurSequence),
                phase.end.framesFromEsp32 - phase.start.framesFromEsp32,
                phase.end.gapsInEsp32Sequence - phase.start.gapsInEsp32Sequence,
                faultConfinementName(phase.health.faultConfinement),
                phase.health.transmitErrors, phase.health.receiveErrors);
  if (phase.end.esp32Restarts != phase.start.esp32Restarts) {
    Serial.println("            -> the ESP32 restarted during this phase, so its counts are meaningless: send 'r' to rerun");
  }
  if (phase.end.framesFromEsp32 == phase.start.framesFromEsp32) {
    Serial.println("            -> nothing heard from the ESP32: is it running, and are CANH/CANL and RX/TX wired?");
  }
  return pass;
}

bool reportStandbyPhase(const PhaseResult& phase) {
  const uint32_t received = phase.end.framesFromEsp32 - phase.start.framesFromEsp32;
  const bool receiverOff = received == 0;
  // Our probe can only be acknowledged if the transmitter is still driving the bus.
  const bool transmitterOff = phase.health.faultConfinement != 0 || phase.health.transmitErrors > 0;
  const bool pass = receiverOff && transmitterOff;
  Serial.printf("[%-9s] %s  received %lu from ESP32 (expect 0) | probe frame: %s, TX errors %u\n",
                "Standby", pass ? "PASS" : "FAIL", received,
                faultConfinementName(phase.health.faultConfinement), phase.health.transmitErrors);
  if (!receiverOff) Serial.println("            -> receiver still on: STBY is not reaching the MCP2562 (check the STBY wiring)");
  if (!transmitterOff) Serial.println("            -> probe was acknowledged: transmitter still on in Standby");
  return pass;
}

void runFunctionalTest() {
  testRunNumber++;
  Serial.printf("\n=== crd-mcp2562 functional test, run %lu ===\n", testRunNumber);
  switchBitrate(BITRATE_500K);
  const bool normal1 = reportNormalPhase("Normal 1", runPhase(false, NORMAL_PHASE_MS));
  const bool standby = reportStandbyPhase(runPhase(true, STANDBY_PHASE_MS));
  const bool normal2 = reportNormalPhase("Normal 2", runPhase(false, NORMAL_PHASE_MS));
  const bool pass = normal1 && standby && normal2;
  Serial.printf("RESULT: %s\n", pass ? "PASS" : "FAIL");
}

// ---------------------------------------------------------------------------
// Stress: back-to-back self-checking traffic in both directions
// ---------------------------------------------------------------------------

enum class Verdict { Pass, Fail, Inconclusive };

const char* verdictName(Verdict verdict) {
  if (verdict == Verdict::Pass) return "PASS";
  if (verdict == Verdict::Fail) return "FAIL";
  return "INCONCLUSIVE";
}

// Every error either side has seen so far in this stress run. The ESP32's part
// arrives in its status frames, so it lags by up to 250 ms.
uint32_t stressErrorsSoFar() {
  return stressReceiver.corrupt + stressReceiver.gaps + esp32Status.stressCorrupt + esp32Status.stressGaps +
         esp32Status.busErrors + esp32Status.busOffCount;
}

void printElapsed(uint32_t ms) {
  const uint32_t seconds = ms / 1000;
  Serial.printf("%2luh%02lum%02lus", seconds / 3600, (seconds / 60) % 60, seconds % 60);
}

// One stress run: self-checking back-to-back traffic both ways for `seconds`,
// a progress line every `reportEverySeconds`. Any key ends it early; the
// verdict then covers the time that ran.
Verdict runStressPhase(uint8_t bitrateCode, uint32_t seconds, uint32_t reportEverySeconds, const char* label) {
  const uint32_t bitrate = bitrateFromCode(bitrateCode);
  if (!switchBitrate(bitrateCode)) {
    Serial.printf("[%-11s] FAIL  the ESP32 did not answer at %lu kbit/s\n", label, bitrate / 1000);
    return Verdict::Fail;
  }
  // The bitrate switch leaves both error counters raised (for ~30 ms the nodes
  // disagree on bitrate). Each good frame lowers them by one, so 1.5 s of
  // traffic brings them back to zero before we start measuring peaks.
  serviceBusFor(1500, Traffic::Functional);

  stressReceiver.reset();
  nextStressFrame = 0;
  stressFramesSent = 0;
  stressBitsSent = 0;
  const uint32_t overrunsAtStart = fifoOverruns;
  const ControllerHealth healthAtStart = readControllerHealth();
  peakTransmitErrors = healthAtStart.transmitErrors;
  peakReceiveErrors = healthAtStart.receiveErrors;

  Serial.printf("  %s: ", label);
  printElapsed(seconds * 1000);
  Serial.printf(" of back-to-back traffic both ways at %lu kbit/s (any key stops early)\n", bitrate / 1000);
  sendControl(COMMAND_STRESS_START);
  const uint32_t start = millis();
  const uint32_t reportEveryMs = reportEverySeconds * 1000;
  uint32_t lastPrint = start;
  uint64_t bitsAtLastPrint = 0;
  uint32_t sentAtLastPrint = 0;
  uint32_t receivedAtLastPrint = 0;
  uint32_t firstErrorAtMs = 0;
  bool stoppedEarly = false;
  while (millis() - start < seconds * 1000) {
    pumpOnce(Traffic::Stress);
    const uint32_t elapsed = millis() - start;
    // Skip the first second: the ESP32's status can still carry the last run's counts.
    if (firstErrorAtMs == 0 && elapsed > 1000 && stressErrorsSoFar() != 0) {
      firstErrorAtMs = elapsed;
      Serial.print("    !! first error at ");
      printElapsed(elapsed);
      Serial.println();
    }
    if (millis() - lastPrint >= reportEveryMs) {
      lastPrint += reportEveryMs;
      const uint64_t bits = stressBitsSent + stressReceiver.bits;
      Serial.print("    ");
      printElapsed(elapsed);
      Serial.printf("  sent %5lu/s, received %5lu/s, bus load %3lu%% | errors so far %lu\n",
                    (stressFramesSent - sentAtLastPrint) / reportEverySeconds,
                    (stressReceiver.valid - receivedAtLastPrint) / reportEverySeconds,
                    static_cast<uint32_t>((bits - bitsAtLastPrint) * 100 / (static_cast<uint64_t>(bitrate) * reportEverySeconds)),
                    stressErrorsSoFar());
      bitsAtLastPrint = bits;
      sentAtLastPrint = stressFramesSent;
      receivedAtLastPrint = stressReceiver.valid;
    }
    if (Serial.available()) {
      while (Serial.available()) Serial.read();
      stoppedEarly = true;
      break;
    }
  }
  sendControl(COMMAND_STRESS_STOP);
  const uint32_t stoppedAt = millis();
  const uint32_t ranMs = stoppedAt - start;
  serviceBusFor(500, Traffic::None);  // let the tail drain and the final status arrive

  const uint32_t load = static_cast<uint32_t>((stressBitsSent + stressReceiver.bits) * 100000 / (static_cast<uint64_t>(bitrate) * ranMs));
  const bool statusFresh = esp32Status.receivedAt != 0 && static_cast<int32_t>(esp32Status.receivedAt - stoppedAt) > 50;
  const uint32_t lostToEsp32 = stressFramesSent - (esp32Status.stressValid + esp32Status.stressCorrupt);
  const uint32_t overruns = fifoOverruns - overrunsAtStart;

  Verdict verdict = Verdict::Pass;
  const bool moduleFault = stressReceiver.corrupt != 0 || stressReceiver.gaps != 0 ||
                           esp32Status.stressCorrupt != 0 || esp32Status.stressGaps != 0 || lostToEsp32 != 0 ||
                           esp32Status.busErrors != 0 || esp32Status.busOffCount != 0 || stressReceiver.valid == 0;
  if (!statusFresh) {
    verdict = Verdict::Inconclusive;
  } else if (overruns != 0 || esp32Status.missedFrames != 0) {
    // A receiver that couldn't keep up loses frames regardless of the module.
    verdict = moduleFault && esp32Status.busErrors != 0 ? Verdict::Fail : Verdict::Inconclusive;
  } else if (moduleFault) {
    verdict = Verdict::Fail;
  }

  Serial.printf("[%-11s] %s  ran ", label, verdictName(verdict));
  printElapsed(ranMs);
  Serial.printf("%s, bus load %lu%% (excluding stuff bits)\n", stoppedEarly ? " (stopped early)" : "", load);
  if (firstErrorAtMs != 0) {
    Serial.print("      first error at ");
    printElapsed(firstErrorAtMs);
    Serial.println();
  }
  Serial.printf("      Teensy -> ESP32: %lu sent, %lu received OK, %lu lost, %u corrupt\n",
                stressFramesSent, esp32Status.stressValid, lostToEsp32, esp32Status.stressCorrupt);
  Serial.printf("      ESP32 -> Teensy: %lu received OK, %lu lost, %lu corrupt\n",
                stressReceiver.valid, stressReceiver.gaps, stressReceiver.corrupt);
  Serial.printf("      bus errors %u, ESP32 bus-off %u | peak error counters: Teensy TX %u RX %u, ESP32 TX %u RX %u\n",
                esp32Status.busErrors, esp32Status.busOffCount, peakTransmitErrors, peakReceiveErrors,
                esp32Status.peakTransmitErrors, esp32Status.peakReceiveErrors);
  if (!statusFresh) Serial.println("      -> no final status from the ESP32: cannot judge");
  if (overruns != 0 || esp32Status.missedFrames != 0) {
    Serial.printf("      -> receive overruns (Teensy %lu, ESP32 %u): a test-harness limit, not the module\n",
                  overruns, esp32Status.missedFrames);
  }
  if (load < 80) Serial.println("      -> bus load under 80%: the test was gentler than intended");
  return verdict;
}

// ---------------------------------------------------------------------------
// Stuck TX: the MCP2562 must release the bus if TXD is held dominant
// ---------------------------------------------------------------------------

constexpr uint32_t cyclesFromMicros(uint32_t micros) { return micros * (F_CPU / 1000000); }

bool runStuckTransmitTest() {
  Serial.printf("  Stuck TX: holding the board's TX pin low for %lu ms (a crashed microcontroller)\n", STUCK_HOLD_MS);
  if (!switchBitrate(BITRATE_500K)) {
    Serial.println("[Stuck TX   ] FAIL  the ESP32 did not answer at 500 kbit/s");
    return false;
  }
  serviceBusFor(500, Traffic::Functional);
  const uint8_t busOffBefore = esp32Status.busOffCount;
  serviceBusFor(20, Traffic::None);  // let our last frame finish

  // Take both pins away from FlexCAN so we can drive TX and watch RX directly.
  const uint32_t transmitMux = CAN_TX_MUX;
  const uint32_t transmitPad = CAN_TX_PAD;
  const uint32_t receiveMux = CAN_RX_MUX;
  const uint32_t receivePad = CAN_RX_PAD;
  pinMode(CAN_RX_PIN, INPUT);
  digitalWriteFast(CAN_TX_PIN, HIGH);
  pinMode(CAN_TX_PIN, OUTPUT);
  digitalWriteFast(CAN_TX_PIN, HIGH);

  // Start between frames, so the ESP32 is listening rather than transmitting.
  const uint32_t idleWaitStart = millis();
  uint32_t recessiveSince = ARM_DWT_CYCCNT;
  while (millis() - idleWaitStart < 100) {
    if (!digitalReadFast(CAN_RX_PIN)) recessiveSince = ARM_DWT_CYCCNT;
    if (ARM_DWT_CYCCNT - recessiveSince > cyclesFromMicros(30)) break;
  }

  uint32_t dominantAfter = 0;
  uint32_t releasedAfter = 0;
  noInterrupts();
  const uint32_t heldAt = ARM_DWT_CYCCNT;
  digitalWriteFast(CAN_TX_PIN, LOW);
  while (ARM_DWT_CYCCNT - heldAt < cyclesFromMicros(10)) {
    if (!digitalReadFast(CAN_RX_PIN)) {
      dominantAfter = ARM_DWT_CYCCNT - heldAt;
      break;
    }
  }
  if (dominantAfter != 0) {
    while (ARM_DWT_CYCCNT - heldAt < cyclesFromMicros(10000)) {
      if (digitalReadFast(CAN_RX_PIN)) {
        releasedAfter = ARM_DWT_CYCCNT - heldAt;
        break;
      }
    }
  }
  interrupts();

  // For the rest of the hold, count edges: the ESP32 should keep using the bus.
  uint32_t edges = 0;
  bool level = digitalReadFast(CAN_RX_PIN);
  while (millis() - idleWaitStart < STUCK_HOLD_MS) {
    const bool now = digitalReadFast(CAN_RX_PIN);
    if (now != level) {
      edges++;
      level = now;
    }
  }
  digitalWriteFast(CAN_TX_PIN, HIGH);
  CAN_TX_MUX = transmitMux;
  CAN_TX_PAD = transmitPad;
  CAN_RX_MUX = receiveMux;
  CAN_RX_PAD = receivePad;

  // Back to normal: both directions must work again.
  const BusCounters before = counters;
  serviceBusFor(1500, Traffic::Functional);
  const bool recovered = counters.framesFromEsp32 - before.framesFromEsp32 >= 50 &&
                         counters.esp32HeardFromUs - before.esp32HeardFromUs >= 50;
  const uint8_t esp32BusOffs = esp32Status.busOffCount - busOffBefore;

  const float dominantNanoseconds = dominantAfter * (1e9f / F_CPU);
  const float releasedMilliseconds = releasedAfter * (1e3f / F_CPU);
  const bool wentDominant = dominantAfter != 0;
  const bool released = releasedAfter != 0 && releasedMilliseconds >= 0.5f && releasedMilliseconds <= 5.0f;
  const bool busUsable = edges >= 20;
  const bool pass = wentDominant && released && busUsable && recovered;

  Serial.printf("[%-11s] %s  bus dominant after %.0f ns | released after %.3f ms (datasheet tPDT typ 1.25 ms)\n",
                "Stuck TX", pass ? "PASS" : "FAIL", dominantNanoseconds, releasedMilliseconds);
  Serial.printf("      %lu bus edges while stuck (other nodes kept talking) | recovered afterwards: %s | ESP32 bus-off events %u\n",
                edges, recovered ? "yes" : "NO", esp32BusOffs);
  if (!wentDominant) Serial.println("      -> TX low never reached the bus: check the TX wiring");
  if (wentDominant && releasedAfter == 0) Serial.println("      -> bus still dominant after 10 ms: the permanent-dominant timeout did not trip");
  return pass;
}

void runStressSuite() {
  testRunNumber++;
  Serial.printf("\n=== crd-mcp2562 stress test, run %lu ===\n", testRunNumber);
  const Verdict slow = runStressPhase(BITRATE_500K, STRESS_SECONDS, 1, "Stress 500k");
  const Verdict fast = runStressPhase(BITRATE_1M, STRESS_SECONDS, 1, "Stress 1M");
  const bool stuck = runStuckTransmitTest();
  switchBitrate(BITRATE_500K);
  Verdict overall = Verdict::Pass;
  if (slow == Verdict::Inconclusive || fast == Verdict::Inconclusive) overall = Verdict::Inconclusive;
  if (slow == Verdict::Fail || fast == Verdict::Fail || !stuck) overall = Verdict::Fail;
  Serial.printf("RESULT: %s\n", verdictName(overall));
}

// Soak (burn-in): the 1 Mbit/s stress run for a day. Marginal solder joints and
// weak parts tend to fail early in life, mostly within the first day of use.
void runSoak() {
  testRunNumber++;
  Serial.printf("\n=== crd-mcp2562 soak test, run %lu ===\n", testRunNumber);
  const Verdict verdict = runStressPhase(BITRATE_1M, SOAK_SECONDS, SOAK_REPORT_SECONDS, "Soak 1M");
  switchBitrate(BITRATE_500K);
  Serial.printf("RESULT: %s\n", verdictName(verdict));
}

// ---------------------------------------------------------------------------
// Watch mode: pull and short wires by hand
// ---------------------------------------------------------------------------

void runWatch() {
  Serial.println("\n=== watch mode: pull CANH or CANL, or short them, then reconnect. Any key exits. ===");
  switchBitrate(BITRATE_500K);
  bool inOutage = false;
  uint32_t outageStart = 0;
  uint32_t lastPrint = millis();
  BusCounters atLastPrint = counters;
  while (!Serial.available()) {
    serviceBusFor(5, Traffic::Functional);
    const uint32_t now = millis();
    if (!inOutage && now - lastEsp32FrameAt > OUTAGE_MS) {
      inOutage = true;
      outageStart = lastEsp32FrameAt;
      Serial.println("  BUS DOWN: no frames from the ESP32");
    } else if (inOutage && now - lastEsp32FrameAt < OUTAGE_MS) {
      inOutage = false;
      Serial.printf("  RECOVERED: bus was down for %lu ms\n", lastEsp32FrameAt - outageStart);
    }
    if (now - lastPrint >= 1000) {
      lastPrint += 1000;
      const ControllerHealth health = readControllerHealth();
      Serial.printf("  received %3lu/s, ESP32 heard %3lu/s | %s, TX errors %3u, RX errors %3u\n",
                    counters.framesFromEsp32 - atLastPrint.framesFromEsp32,
                    counters.esp32HeardFromUs - atLastPrint.esp32HeardFromUs,
                    faultConfinementName(health.faultConfinement), health.transmitErrors, health.receiveErrors);
      atLastPrint = counters;
    }
  }
  while (Serial.available()) Serial.read();
  Serial.println("watch mode ended");
}

// ---------------------------------------------------------------------------
// Wiring probe: check each wire to the board under test by driving the CAN
// pins directly. The MCP2562 echoes TXD onto RXD through the bus in Normal
// mode, but not in Standby, so the echo tells TX, RX and STBY apart.
// ---------------------------------------------------------------------------

struct PadState {
  uint32_t transmitMux, transmitPad, receiveMux, receivePad;
};

PadState takeCanPins() {
  PadState saved = {CAN_TX_MUX, CAN_TX_PAD, CAN_RX_MUX, CAN_RX_PAD};
  pinMode(CAN_RX_PIN, INPUT_PULLDOWN);  // a disconnected RX wire reads low
  digitalWriteFast(CAN_TX_PIN, HIGH);
  pinMode(CAN_TX_PIN, OUTPUT);
  digitalWriteFast(CAN_TX_PIN, HIGH);
  return saved;
}

void giveBackCanPins(const PadState& saved) {
  digitalWriteFast(CAN_TX_PIN, HIGH);
  CAN_TX_MUX = saved.transmitMux;
  CAN_TX_PAD = saved.transmitPad;
  CAN_RX_MUX = saved.receiveMux;
  CAN_RX_PAD = saved.receivePad;
}

// Pulls TX low for a moment and reports whether RX followed. The pulse is only
// sent while the bus is idle: other nodes' frames also reach RX (even in
// Standby, through the wake-up receiver) and would look like an echo.
bool echoSeen() {
  bool seen = false;
  noInterrupts();
  // Idle = RX recessive for 12 us, longer than any recessive run inside a
  // frame at 500 kbit/s (bit stuffing caps it at 5 bits = 10 us).
  const uint32_t waitStart = ARM_DWT_CYCCNT;
  uint32_t recessiveSince = ARM_DWT_CYCCNT;
  while (ARM_DWT_CYCCNT - recessiveSince < cyclesFromMicros(12) &&
         ARM_DWT_CYCCNT - waitStart < cyclesFromMicros(5000)) {
    if (!digitalReadFast(CAN_RX_PIN)) recessiveSince = ARM_DWT_CYCCNT;
  }
  const uint32_t start = ARM_DWT_CYCCNT;
  digitalWriteFast(CAN_TX_PIN, LOW);
  while (ARM_DWT_CYCCNT - start < cyclesFromMicros(2)) {
    if (!digitalReadFast(CAN_RX_PIN)) {
      seen = true;
      break;
    }
  }
  digitalWriteFast(CAN_TX_PIN, HIGH);
  interrupts();
  delayMicroseconds(200);  // let the bus settle before the next try
  return seen;
}

uint32_t countEchoes(uint32_t tries) {
  uint32_t echoes = 0;
  for (uint32_t i = 0; i < tries; i++) echoes += echoSeen() ? 1 : 0;
  return echoes;
}

void runWiringProbe() {
  Serial.println("\n=== wiring probe ===");
  const PadState saved = takeCanPins();
  digitalWriteFast(STANDBY_PIN, LOW);  // Normal mode
  delay(5);

  // RX level and activity over 50 ms. The ESP32 keeps transmitting, so a
  // working receiver shows edges.
  uint32_t highSamples = 0;
  uint32_t samples = 0;
  uint32_t edges = 0;
  bool level = digitalReadFast(CAN_RX_PIN);
  const uint32_t sampleStart = millis();
  while (millis() - sampleStart < 50) {
    const bool now = digitalReadFast(CAN_RX_PIN);
    if (now != level) edges++;
    level = now;
    highSamples += now ? 1 : 0;
    samples++;
  }
  const uint32_t highPercent = highSamples * 100 / samples;

  const uint32_t tries = 20;
  const uint32_t echoesNormal = countEchoes(tries);
  digitalWriteFast(STANDBY_PIN, HIGH);  // Standby: the transmitter must go quiet
  delay(5);
  const uint32_t echoesStandby = countEchoes(tries);
  digitalWriteFast(STANDBY_PIN, LOW);
  giveBackCanPins(saved);

  Serial.printf("  RX: high %lu%% of the time, %lu edges in 50 ms (ESP32 traffic)\n", highPercent, edges);
  Serial.printf("  TX -> bus -> RX echo: Normal %lu/%lu, Standby %lu/%lu\n", echoesNormal, tries, echoesStandby, tries);

  if (highPercent < 5) {
    Serial.println("  -> RX is stuck low: the RX wire is not connected, or MCUV (3.3 V) is missing on the board");
  } else if (echoesNormal >= tries - 2 && echoesStandby <= 2) {
    Serial.println("  -> TX, RX, STBY and power look right.");
    if (edges == 0) Serial.println("  -> but no ESP32 traffic on RX: check CANH/CANL to the SN65HVD230, and that the ESP32 is running");
  } else if (echoesNormal >= tries - 2) {
    Serial.println("  -> the echo does not stop in Standby: STBY is held low by something other than our pin (check the D0 wire)");
  } else if (edges > 0) {
    Serial.println("  -> the board receives but does not transmit: check the TX wire (carrier CAN TX -> board TX) and the STBY wire (D0)");
  } else {
    Serial.println("  -> no echo and no traffic: +5V missing (the MCP2562 holds its driver off without VDD), or CAN TX/RX swapped");
  }
}

void printMenu() {
  Serial.println("commands: r = functional test, s = stress test, w = watch mode (pull wires), p = wiring probe, k = 24 h soak");
}

}  // namespace

void setup() {
  pinMode(STANDBY_PIN, OUTPUT);
  digitalWriteFast(STANDBY_PIN, LOW);
  can.begin();
  can.setBaudRate(bitrateFromCode(BITRATE_500K));
  can.setMaxMB(16);
  can.enableFIFO();

  while (!Serial) {
    // Keep the bus alive while waiting for the serial monitor, so the ESP32
    // sees a healthy partner rather than a silent one.
    serviceBusFor(SEND_PERIOD_MS, Traffic::Functional);
  }
  Serial.println("crd-mcp2562 bench test (" BENCH_BOARD_NAME ")");
  printMenu();
  runFunctionalTest();
  printMenu();
}

void loop() {
  while (Serial.available()) {
    const char command = Serial.read();
    if (command == 'r') runFunctionalTest();
    if (command == 's') runStressSuite();
    if (command == 'w') runWatch();
    if (command == 'p') runWiringProbe();
    if (command == 'k') runSoak();
    if (command == 'r' || command == 's' || command == 'w' || command == 'p' || command == 'k') printMenu();
  }
  serviceBusFor(SEND_PERIOD_MS, Traffic::Functional);
}
