// crd-mcp2562 bench test, Teensy 4.1 side.
//
// The Teensy is the test master. The module under test sits on CAN2 and its
// STBY pin is driven from Teensy pin 2. A reference node (ESP32-S3 + an
// off-the-shelf SN65HVD230) sends a counter frame every 10 ms and reports how
// many of our frames it heard. The test runs three phases:
//
//   Normal 1  STBY low:  frames must flow both ways, no sequence gaps.
//   Standby   STBY high: the transceiver must go deaf and mute: no frames
//                        received, and our probe frame never gets acknowledged.
//   Normal 2  STBY low:  the module must come back from Standby on its own.
//
// Serial commands: 'r' runs the test again (for example after swapping boards).

#include <Arduino.h>
#include <FlexCAN_T4.h>

namespace {

constexpr uint32_t CAN_BITRATE = 500000;
constexpr uint8_t STANDBY_PIN = 2;  // module STBY: LOW = Normal, HIGH = Standby

// Frame IDs. Both counter frames share one payload layout:
//   bytes 0-1  sequence number (u16, little-endian, increments per frame sent)
//   bytes 2-5  total counter frames heard from the other node (u32)
//   bytes 6-7  total sequence gaps seen in the other node's frames (u16)
constexpr uint32_t TEENSY_FRAME_ID = 0x100;
constexpr uint32_t ESP32_FRAME_ID = 0x200;
constexpr uint32_t STANDBY_PROBE_ID = 0x1FF;

constexpr uint32_t SEND_PERIOD_MS = 10;
constexpr uint32_t NORMAL_PHASE_MS = 3000;
constexpr uint32_t STANDBY_PHASE_MS = 2000;
constexpr uint32_t SETTLE_MS = 300;  // ignored after each mode change

FlexCAN_T4<CAN2, RX_SIZE_256, TX_SIZE_16> can;

// Monotonic counters. A phase's result is the difference between two snapshots.
struct BusCounters {
  uint32_t framesSent = 0;          // our counter frames the controller accepted
  uint32_t framesFromEsp32 = 0;     // valid counter frames received from the ESP32
  uint32_t gapsInEsp32Sequence = 0;
  uint32_t esp32HeardFromUs = 0;    // latest value the ESP32 reported
  uint16_t esp32GapsInOurSequence = 0;
  uint32_t esp32Restarts = 0;       // its reported counters went backwards
};

BusCounters counters;
uint16_t nextSequence = 0;
uint32_t nextSendAt = 0;  // one global schedule, so traffic stays at exactly 100/s
uint16_t lastEsp32Sequence = 0;
bool haveEsp32Sequence = false;
uint32_t testRunNumber = 0;

// Fault confinement state, read straight from the FlexCAN registers.
// (FlexCAN_T4's error() needs interrupts and misreports Error Passive.)
struct ControllerHealth {
  uint8_t transmitErrors;
  uint8_t receiveErrors;
  uint8_t faultConfinement;  // 0 = Error Active, 1 = Error Passive, 2/3 = Bus Off
};

ControllerHealth readControllerHealth() {
  const uint32_t errorCounters = FLEXCANb_ECR(CAN2);
  const uint32_t errorStatus = FLEXCANb_ESR1(CAN2);
  return {static_cast<uint8_t>(errorCounters & 0xFF),
          static_cast<uint8_t>((errorCounters >> 8) & 0xFF),
          static_cast<uint8_t>((errorStatus >> 4) & 0x3)};
}

const char* faultConfinementName(uint8_t state) {
  if (state == 0) return "Error Active";
  if (state == 1) return "Error Passive";
  return "Bus Off";
}

void putU16(uint8_t* bytes, uint16_t value) {
  bytes[0] = value & 0xFF;
  bytes[1] = value >> 8;
}

void putU32(uint8_t* bytes, uint32_t value) {
  for (int i = 0; i < 4; i++) bytes[i] = (value >> (8 * i)) & 0xFF;
}

uint16_t getU16(const uint8_t* bytes) { return bytes[0] | (bytes[1] << 8); }

uint32_t getU32(const uint8_t* bytes) {
  return bytes[0] | (bytes[1] << 8) | (bytes[2] << 16) | (static_cast<uint32_t>(bytes[3]) << 24);
}

void sendCounterFrame() {
  CAN_message_t frame;
  frame.id = TEENSY_FRAME_ID;
  frame.len = 8;
  putU16(&frame.buf[0], nextSequence);
  putU32(&frame.buf[2], counters.framesFromEsp32);
  putU16(&frame.buf[6], static_cast<uint16_t>(counters.gapsInEsp32Sequence));
  // seq = 1: send through one mailbox, oldest first. Otherwise frames that pile
  // up while nobody acknowledges go out in mailbox order (scrambling sequence
  // numbers), and FlexCAN_T4's events() can copy one queued frame into several
  // mailboxes. write() returns 1 (in a mailbox) or -1 (queued); both will be sent.
  frame.seq = 1;
  if (can.write(frame) != 0) {
    nextSequence++;
    counters.framesSent++;
  }
}

void sendStandbyProbe() {
  CAN_message_t frame;
  frame.id = STANDBY_PROBE_ID;
  frame.len = 4;
  memcpy(frame.buf, "STBY", 4);
  can.write(frame);
}

void handleFrame(const CAN_message_t& frame) {
  if (frame.id != ESP32_FRAME_ID || frame.len != 8) return;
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

// Receive everything pending and, in Normal mode, keep our 10 ms traffic going.
void serviceBusFor(uint32_t durationMs, bool sendTraffic) {
  const uint32_t start = millis();
  while (millis() - start < durationMs) {
    CAN_message_t frame;
    while (can.read(frame)) handleFrame(frame);
    const uint32_t now = millis();
    if (sendTraffic && static_cast<int32_t>(now - nextSendAt) >= 0) {
      // After a pause (Standby), restart the schedule instead of bursting to catch up.
      nextSendAt = (now - nextSendAt > SEND_PERIOD_MS) ? now + SEND_PERIOD_MS : nextSendAt + SEND_PERIOD_MS;
      sendCounterFrame();
    }
    can.events();  // moves queued frames into the transmit mailbox
  }
}

struct PhaseResult {
  BusCounters start;
  BusCounters end;
  ControllerHealth health;
  uint32_t durationMs;
};

PhaseResult runPhase(bool standby, uint32_t durationMs) {
  digitalWriteFast(STANDBY_PIN, standby ? HIGH : LOW);
  serviceBusFor(SETTLE_MS, !standby);
  PhaseResult result;
  result.start = counters;
  result.durationMs = durationMs;
  if (standby) sendStandbyProbe();
  serviceBusFor(durationMs, !standby);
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
  if (!receiverOff) Serial.println("            -> receiver still on: STBY is not reaching the MCP2562 (check pin 2 wiring)");
  if (!transmitterOff) Serial.println("            -> probe was acknowledged: transmitter still on in Standby");
  return pass;
}

void runTest() {
  testRunNumber++;
  Serial.printf("\n=== crd-mcp2562 bench test, run %lu ===\n", testRunNumber);
  const bool normal1 = reportNormalPhase("Normal 1", runPhase(false, NORMAL_PHASE_MS));
  const bool standby = reportStandbyPhase(runPhase(true, STANDBY_PHASE_MS));
  const bool normal2 = reportNormalPhase("Normal 2", runPhase(false, NORMAL_PHASE_MS));
  const bool pass = normal1 && standby && normal2;
  Serial.printf("RESULT: %s   (send 'r' to run again)\n", pass ? "PASS" : "FAIL");
}

}  // namespace

void setup() {
  pinMode(STANDBY_PIN, OUTPUT);
  digitalWriteFast(STANDBY_PIN, LOW);
  can.begin();
  can.setBaudRate(CAN_BITRATE);
  can.setMaxMB(16);
  can.enableFIFO();

  while (!Serial) {
    // Keep the bus alive while waiting for the serial monitor, so the ESP32
    // sees a healthy partner rather than a silent one.
    serviceBusFor(SEND_PERIOD_MS, true);
  }
  Serial.println("crd-mcp2562 bench test (Teensy 4.1, CAN2 at 500 kbit/s, STBY on pin 2)");
  runTest();
}

void loop() {
  while (Serial.available()) {
    if (Serial.read() == 'r') runTest();
  }
  serviceBusFor(SEND_PERIOD_MS, true);
}
