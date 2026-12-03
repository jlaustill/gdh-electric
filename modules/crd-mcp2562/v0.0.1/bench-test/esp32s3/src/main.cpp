// crd-mcp2562 bench test, ESP32-S3 side (the known-good reference node).
//
// Uses the ESP32-S3's built-in CAN controller (TWAI) through an off-the-shelf
// SN65HVD230 transceiver. The Teensy is the test master and drives this node
// with command frames (bench_protocol.h):
//
//   idle    100 counter frames/s for the functional test; echoes how many of
//           the Teensy's frames it heard and how many sequence gaps it saw.
//   stress  streams stress frames back-to-back, checks every frame the Teensy
//           streams, and reports counts and bus errors on high-priority
//           status frames.
//   bitrate switches between 500 kbit/s and 1 Mbit/s on command, and falls
//           back to 500 kbit/s if it hears nothing for 3 s.
//
// Prints a status line once a second.

#include <Arduino.h>
#include "bench_protocol.h"
#include "driver/twai.h"

using namespace bench;

namespace {

constexpr gpio_num_t CAN_TX_PIN = GPIO_NUM_4;  // -> SN65HVD230 "TX" (its D input)
constexpr gpio_num_t CAN_RX_PIN = GPIO_NUM_5;  // <- SN65HVD230 "RX" (its R output)

constexpr uint32_t SEND_PERIOD_MS = 10;
constexpr uint32_t STATUS_PERIOD_MS = 250;
constexpr uint32_t REPORT_PERIOD_MS = 1000;
constexpr uint32_t HEALTH_PERIOD_MS = 5;
constexpr uint32_t FALLBACK_SILENCE_MS = 3000;
constexpr uint32_t FINAL_STATUS_DELAY_MS = 100;
constexpr uint8_t ERROR_PASSIVE_THRESHOLD = 128;
// A forward jump this large (10 s of frames) can only be a backwards step in disguise.
constexpr uint16_t TEENSY_RESTART_JUMP = 1000;

uint8_t bitrateCode = BITRATE_500K;
uint32_t lastHeardAt = 0;

// ---- Functional test state ----
uint16_t nextSequence = 0;
uint32_t framesHeardFromTeensy = 0;
uint16_t gapsInTeensySequence = 0;
uint16_t lastTeensySequence = 0;
bool haveTeensySequence = false;
uint32_t framesSentThisSecond = 0;
uint32_t framesHeardThisSecond = 0;

// ---- Stress state ----
bool stressActive = false;
uint32_t nextStressFrame = 0;
StressReceiver stressReceiver;
uint32_t stressFramesSent = 0;
uint32_t busErrorsAtStart = 0;
uint32_t missedAtStart = 0;
uint32_t busErrorsNow = 0;
uint32_t missedNow = 0;
uint32_t busOffCount = 0;
uint8_t peakTransmitErrors = 0;
uint8_t peakReceiveErrors = 0;
uint32_t finalStatusAt = 0;  // 0 = none pending

void startDriver(uint8_t code) {
  twai_general_config_t general = TWAI_GENERAL_CONFIG_DEFAULT(CAN_TX_PIN, CAN_RX_PIN, TWAI_MODE_NORMAL);
  general.tx_queue_len = 16;
  general.rx_queue_len = 256;
  twai_timing_config_t timing = (code == BITRATE_1M) ? (twai_timing_config_t)TWAI_TIMING_CONFIG_1MBITS()
                                                     : (twai_timing_config_t)TWAI_TIMING_CONFIG_500KBITS();
  twai_filter_config_t filter = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  if (twai_driver_install(&general, &timing, &filter) != ESP_OK || twai_start() != ESP_OK) {
    Serial.println("TWAI driver failed to start");
    while (true) delay(1000);
  }
  bitrateCode = code;
  lastHeardAt = millis();
}

void switchBitrate(uint8_t code) {
  twai_stop();
  twai_driver_uninstall();
  startDriver(code);
  Serial.printf("  bitrate now %lu kbit/s\n", bitrateFromCode(code) / 1000);
}

bool transmit(uint32_t id, bool extended, uint8_t length, const uint8_t* data, TickType_t wait) {
  twai_message_t frame = {};
  frame.identifier = id;
  frame.extd = extended ? 1 : 0;
  frame.data_length_code = length;
  memcpy(frame.data, data, length);
  return twai_transmit(&frame, wait) == ESP_OK;
}

void sendStatus() {
  uint8_t counts[8];
  putU32(&counts[0], stressReceiver.valid);
  putU16(&counts[4], saturateU16(stressReceiver.gaps));
  counts[6] = saturateU8(stressReceiver.corrupt);
  counts[7] = stressActive ? 1 : 0;
  uint8_t health[8];
  putU16(&health[0], saturateU16(busErrorsNow - busErrorsAtStart));
  putU16(&health[2], saturateU16(missedNow - missedAtStart));
  health[4] = peakTransmitErrors;
  health[5] = peakReceiveErrors;
  health[6] = saturateU8(busOffCount);
  health[7] = 0;
  // Wait for room: during stress the queue is kept full of stress frames.
  transmit(STATUS_COUNTS_ID, false, 8, counts, pdMS_TO_TICKS(5));
  transmit(STATUS_HEALTH_ID, false, 8, health, pdMS_TO_TICKS(5));
}

void startStress() {
  stressReceiver.reset();
  nextStressFrame = 0;
  stressFramesSent = 0;
  twai_status_info_t status;
  twai_get_status_info(&status);
  busErrorsAtStart = busErrorsNow = status.bus_error_count;
  missedAtStart = missedNow = status.rx_missed_count + status.rx_overrun_count;
  busOffCount = 0;
  peakTransmitErrors = status.tx_error_counter;
  peakReceiveErrors = status.rx_error_counter;
  stressActive = true;
  Serial.printf("stress START at %lu kbit/s\n", bitrateFromCode(bitrateCode) / 1000);
}

void stopStress() {
  stressActive = false;
  finalStatusAt = millis() + FINAL_STATUS_DELAY_MS;
  Serial.printf("stress STOP: sent %lu | received %lu valid, %lu gaps, %lu corrupt | bus errors %lu, missed %lu, bus-off %lu\n",
                stressFramesSent, stressReceiver.valid, stressReceiver.gaps, stressReceiver.corrupt,
                busErrorsNow - busErrorsAtStart, missedNow - missedAtStart, busOffCount);
}

void handleCommand(const twai_message_t& frame) {
  if (frame.data_length_code < 1) return;
  switch (frame.data[0]) {
    case COMMAND_STRESS_START:
      startStress();
      break;
    case COMMAND_STRESS_STOP:
      stopStress();
      break;
    case COMMAND_SET_BITRATE:
      if (frame.data_length_code >= 2) switchBitrate(frame.data[1]);
      break;
    default:
      break;
  }
}

void handleFunctionalFrame(const twai_message_t& frame) {
  if (frame.data_length_code != 8) return;
  const uint16_t sequence = getU16(&frame.data[0]);
  if (haveTeensySequence) {
    const uint16_t missed = static_cast<uint16_t>(sequence - lastTeensySequence - 1);
    if (missed > TEENSY_RESTART_JUMP) {
      // The sequence went backwards: the Teensy restarted (a board swap power-cycles it).
      Serial.println("  (Teensy restarted: sequence tracking reset)");
    } else {
      gapsInTeensySequence += missed;
    }
  }
  lastTeensySequence = sequence;
  haveTeensySequence = true;
  framesHeardFromTeensy++;
  framesHeardThisSecond++;
}

void handleFrame(const twai_message_t& frame) {
  lastHeardAt = millis();
  const bool extended = frame.extd;
  if (!extended && frame.identifier == CONTROL_ID) {
    handleCommand(frame);
  } else if (!extended && frame.identifier == TEENSY_FRAME_ID) {
    handleFunctionalFrame(frame);
  } else if (!extended && frame.identifier == STANDBY_PROBE_ID) {
    // Queued by the Teensy while the module was in Standby; it can only go out
    // once the module wakes, so one of these per test run is expected.
    Serial.println("  (standby probe delivered after wake-up: expected once per test run)");
  } else if (isStressFrameFrom(NODE_TEENSY, frame.identifier, extended)) {
    stressReceiver.accept(NODE_TEENSY, frame.identifier, extended, frame.data_length_code, frame.data);
    framesHeardThisSecond++;
  }
}

void sendFunctionalFrame() {
  uint8_t data[8];
  putU16(&data[0], nextSequence);
  putU32(&data[2], framesHeardFromTeensy);
  putU16(&data[6], gapsInTeensySequence);
  // Zero wait: when nobody acknowledges (module in Standby) the queue fills
  // and we skip this slot instead of blocking. The sequence only advances on
  // success, so skipped slots don't show up as gaps on the Teensy.
  if (transmit(ESP32_FRAME_ID, false, 8, data, 0)) {
    nextSequence++;
    framesSentThisSecond++;
  }
}

// Keep the transmit queue full: back-to-back frames, in order.
void fillStressQueue() {
  while (true) {
    const StressFrame stress = makeStressFrame(NODE_ESP32, nextStressFrame);
    if (!transmit(stress.id, stress.extended, stress.length, stress.data, 0)) return;
    nextStressFrame++;
    stressFramesSent++;
    framesSentThisSecond++;
  }
}

void pollHealth() {
  twai_status_info_t status;
  twai_get_status_info(&status);
  busErrorsNow = status.bus_error_count;
  missedNow = status.rx_missed_count + status.rx_overrun_count;
  if (status.tx_error_counter > peakTransmitErrors) peakTransmitErrors = saturateU8(status.tx_error_counter);
  if (status.rx_error_counter > peakReceiveErrors) peakReceiveErrors = saturateU8(status.rx_error_counter);
  if (status.state == TWAI_STATE_BUS_OFF) {
    busOffCount++;
    twai_initiate_recovery();
  } else if (status.state == TWAI_STATE_STOPPED) {
    twai_start();  // recovery finished
  }
}

void report() {
  twai_status_info_t status;
  twai_get_status_info(&status);
  const char* health = "ok";
  if (status.state == TWAI_STATE_BUS_OFF || status.state == TWAI_STATE_RECOVERING) {
    health = "BUS OFF, recovering";
  } else if (status.tx_error_counter >= ERROR_PASSIVE_THRESHOLD) {
    health = "error passive: nobody is acknowledging (normal while the module is in Standby)";
  }
  Serial.printf("%s heard %4lu/s from Teensy (gaps total %u) | sent %4lu/s | TX errors %3lu, RX errors %3lu, bus errors %lu | %s\n",
                stressActive ? "[stress]" : "", framesHeardThisSecond, gapsInTeensySequence, framesSentThisSecond,
                status.tx_error_counter, status.rx_error_counter, status.bus_error_count, health);
  framesSentThisSecond = 0;
  framesHeardThisSecond = 0;
}

}  // namespace

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("crd-mcp2562 bench test reference node (ESP32-S3 TWAI, TX=GPIO4 RX=GPIO5)");
  startDriver(BITRATE_500K);
}

void loop() {
  static uint32_t lastSend = millis();
  static uint32_t lastStatus = millis();
  static uint32_t lastReport = millis();
  static uint32_t lastHealth = millis();

  twai_message_t frame;
  for (int i = 0; i < 64 && twai_receive(&frame, 0) == ESP_OK; i++) handleFrame(frame);

  const uint32_t now = millis();
  if (stressActive) {
    fillStressQueue();
  } else if (now - lastSend >= SEND_PERIOD_MS) {
    lastSend = now;
    sendFunctionalFrame();
  }
  if (now - lastHealth >= HEALTH_PERIOD_MS) {
    lastHealth = now;
    pollHealth();
  }
  if (now - lastStatus >= STATUS_PERIOD_MS) {
    lastStatus = now;
    sendStatus();
  }
  if (finalStatusAt != 0 && static_cast<int32_t>(now - finalStatusAt) >= 0) {
    finalStatusAt = 0;
    pollHealth();
    sendStatus();
  }
  if (now - lastReport >= REPORT_PERIOD_MS) {
    lastReport = now;
    report();
  }
  if (bitrateCode != BITRATE_500K && now - lastHeardAt > FALLBACK_SILENCE_MS) {
    Serial.println("  nothing heard for 3 s: falling back to 500 kbit/s");
    stressActive = false;
    switchBitrate(BITRATE_500K);
  }
  if (!stressActive) delay(1);
}
