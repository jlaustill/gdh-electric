// crd-mcp2562 bench test, ESP32-S3 side (the known-good reference node).
//
// Uses the ESP32-S3's built-in CAN controller (TWAI) through an off-the-shelf
// SN65HVD230 transceiver. Sends a counter frame every 10 ms and echoes back, in
// every frame, how many of the Teensy's frames it has heard and how many
// sequence gaps it saw. Prints a status line once a second.
//
// Payload layout, shared with the Teensy:
//   bytes 0-1  sequence number (u16, little-endian)
//   bytes 2-5  total counter frames heard from the other node (u32)
//   bytes 6-7  total sequence gaps seen in the other node's frames (u16)

#include <Arduino.h>
#include "driver/twai.h"

namespace {

constexpr gpio_num_t CAN_TX_PIN = GPIO_NUM_4;  // -> SN65HVD230 "TX" (its D input)
constexpr gpio_num_t CAN_RX_PIN = GPIO_NUM_5;  // <- SN65HVD230 "RX" (its R output)

constexpr uint32_t TEENSY_FRAME_ID = 0x100;
constexpr uint32_t ESP32_FRAME_ID = 0x200;
constexpr uint32_t STANDBY_PROBE_ID = 0x1FF;

constexpr uint32_t SEND_PERIOD_MS = 10;
constexpr uint32_t REPORT_PERIOD_MS = 1000;
constexpr uint8_t ERROR_PASSIVE_THRESHOLD = 128;
// A forward jump this large (10 s of frames) can only be a backwards step in disguise.
constexpr uint16_t TEENSY_RESTART_JUMP = 1000;

uint16_t nextSequence = 0;
uint32_t framesHeardFromTeensy = 0;
uint16_t gapsInTeensySequence = 0;
uint16_t lastTeensySequence = 0;
bool haveTeensySequence = false;

uint32_t framesSentThisSecond = 0;
uint32_t framesHeardThisSecond = 0;

void putU16(uint8_t* bytes, uint16_t value) {
  bytes[0] = value & 0xFF;
  bytes[1] = value >> 8;
}

void putU32(uint8_t* bytes, uint32_t value) {
  for (int i = 0; i < 4; i++) bytes[i] = (value >> (8 * i)) & 0xFF;
}

uint16_t getU16(const uint8_t* bytes) { return bytes[0] | (bytes[1] << 8); }

void startDriver() {
  twai_general_config_t general = TWAI_GENERAL_CONFIG_DEFAULT(CAN_TX_PIN, CAN_RX_PIN, TWAI_MODE_NORMAL);
  general.tx_queue_len = 5;
  general.rx_queue_len = 32;
  twai_timing_config_t timing = TWAI_TIMING_CONFIG_500KBITS();
  twai_filter_config_t filter = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  if (twai_driver_install(&general, &timing, &filter) != ESP_OK || twai_start() != ESP_OK) {
    Serial.println("TWAI driver failed to start");
    while (true) delay(1000);
  }
}

void handleFrame(const twai_message_t& frame) {
  if (frame.identifier == STANDBY_PROBE_ID) {
    // Queued by the Teensy while the module was in Standby; it can only go out
    // once the module wakes, so one of these per test run is expected.
    Serial.println("  (standby probe delivered after wake-up: expected once per test run)");
    return;
  }
  if (frame.identifier != TEENSY_FRAME_ID || frame.data_length_code != 8) return;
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

void sendCounterFrame() {
  twai_message_t frame = {};
  frame.identifier = ESP32_FRAME_ID;
  frame.data_length_code = 8;
  putU16(&frame.data[0], nextSequence);
  putU32(&frame.data[2], framesHeardFromTeensy);
  putU16(&frame.data[6], gapsInTeensySequence);
  // Zero timeout: when nobody acknowledges (module in Standby) the queue fills
  // and we skip this slot instead of blocking. The sequence only advances on
  // success, so skipped slots don't show up as gaps on the Teensy.
  if (twai_transmit(&frame, 0) == ESP_OK) {
    nextSequence++;
    framesSentThisSecond++;
  }
}

void reportAndRecover() {
  twai_status_info_t status;
  twai_get_status_info(&status);
  const char* health = "ok";
  if (status.state == TWAI_STATE_BUS_OFF) {
    health = "BUS OFF, recovering";
    twai_initiate_recovery();
  } else if (status.state == TWAI_STATE_STOPPED) {
    health = "stopped, restarting";
    twai_start();
  } else if (status.tx_error_counter >= ERROR_PASSIVE_THRESHOLD) {
    health = "error passive: nobody is acknowledging (normal while the module is in Standby)";
  }
  Serial.printf("heard %3lu/s from Teensy (gaps total %u) | sent %3lu/s | TX errors %3lu, RX errors %3lu | %s\n",
                framesHeardThisSecond, gapsInTeensySequence, framesSentThisSecond,
                status.tx_error_counter, status.rx_error_counter, health);
  framesSentThisSecond = 0;
  framesHeardThisSecond = 0;
}

}  // namespace

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("crd-mcp2562 bench test reference node (ESP32-S3 TWAI, 500 kbit/s, TX=GPIO4 RX=GPIO5)");
  startDriver();
}

void loop() {
  static uint32_t lastSend = millis();
  static uint32_t lastReport = millis();

  twai_message_t frame;
  while (twai_receive(&frame, 0) == ESP_OK) handleFrame(frame);

  const uint32_t now = millis();
  if (now - lastSend >= SEND_PERIOD_MS) {
    lastSend += SEND_PERIOD_MS;
    sendCounterFrame();
  }
  if (now - lastReport >= REPORT_PERIOD_MS) {
    lastReport += REPORT_PERIOD_MS;
    reportAndRecover();
  }
  delay(1);
}
