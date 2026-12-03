// crd-mcp2562 bench test: frame IDs, commands and the stress-frame generator,
// shared by the Teensy 4.1 (test master) and the ESP32-S3 (reference node).
#pragma once

#include <stdint.h>
#include <string.h>

namespace bench {

// ---- Frame IDs (lower ID = higher priority on the bus) ----
constexpr uint32_t CONTROL_ID = 0x040;         // Teensy -> ESP32 commands
constexpr uint32_t STATUS_COUNTS_ID = 0x050;   // ESP32 -> Teensy, stress receive counts
constexpr uint32_t STATUS_HEALTH_ID = 0x051;   // ESP32 -> Teensy, bus errors and error counters
constexpr uint32_t TEENSY_FRAME_ID = 0x100;    // functional test counter frames
constexpr uint32_t ESP32_FRAME_ID = 0x200;
constexpr uint32_t STANDBY_PROBE_ID = 0x1FF;
constexpr uint32_t STRESS_STANDARD_BASE = 0x600;       // 0x600-0x7FF
constexpr uint32_t STRESS_EXTENDED_BASE = 0x10000000;  // 29-bit IDs

enum Node : uint8_t { NODE_TEENSY = 0, NODE_ESP32 = 1 };

enum Command : uint8_t {
  COMMAND_STRESS_START = 1,
  COMMAND_STRESS_STOP = 2,
  COMMAND_SET_BITRATE = 3,  // byte 1 = BitrateCode
};

enum BitrateCode : uint8_t { BITRATE_500K = 0, BITRATE_1M = 1 };

inline uint32_t bitrateFromCode(uint8_t code) { return code == BITRATE_1M ? 1000000 : 500000; }

// ---- Little-endian packing ----
inline void putU16(uint8_t* bytes, uint16_t value) {
  bytes[0] = value & 0xFF;
  bytes[1] = value >> 8;
}

inline void putU32(uint8_t* bytes, uint32_t value) {
  for (int i = 0; i < 4; i++) bytes[i] = (value >> (8 * i)) & 0xFF;
}

inline uint16_t getU16(const uint8_t* bytes) { return bytes[0] | (bytes[1] << 8); }

inline uint32_t getU32(const uint8_t* bytes) {
  return bytes[0] | (bytes[1] << 8) | (bytes[2] << 16) | (static_cast<uint32_t>(bytes[3]) << 24);
}

inline uint8_t saturateU8(uint32_t value) { return value > 0xFF ? 0xFF : value; }
inline uint16_t saturateU16(uint32_t value) { return value > 0xFFFF ? 0xFFFF : value; }

// ---- Stress frames ----
// Frame number k from a node is fully determined by (node, k), so the receiver
// can check every bit of ID, length and payload. Over 180 consecutive frames
// the generator covers every length 0-8, 11-bit and 29-bit IDs, and the five
// payload patterns:
//   0x00 / 0xFF  long runs of equal bits: the most stuff bits CAN inserts
//   0x55 / 0xAA  the bus level flips every bit: the most edges
//   random       everything else
// The low ID bit is the sender and the next 8 bits are k mod 256, so the two
// nodes never use the same ID and win arbitration in turn.
struct StressFrame {
  uint32_t id;
  bool extended;
  uint8_t length;
  uint8_t data[8];
};

inline StressFrame makeStressFrame(uint8_t node, uint32_t k) {
  StressFrame frame = {};
  const uint32_t idLow = ((k & 0xFF) << 1) | node;
  frame.extended = (k % 4) == 3;
  frame.id = (frame.extended ? STRESS_EXTENDED_BASE : STRESS_STANDARD_BASE) | idLow;
  frame.length = k % 9;
  const uint8_t pattern = (k / 9) % 5;
  uint32_t random = (k * 2654435761u) ^ (node == NODE_ESP32 ? 0xA5A5A5A5u : 0x5A5A5A5Au);
  for (uint8_t i = 0; i < frame.length; i++) {
    static const uint8_t fixedPatterns[4] = {0x00, 0xFF, 0x55, 0xAA};
    if (pattern < 4) {
      frame.data[i] = fixedPatterns[pattern];
    } else {
      random ^= random << 13;
      random ^= random >> 17;
      random ^= random << 5;
      frame.data[i] = random & 0xFF;
    }
  }
  return frame;
}

inline bool isStressFrameFrom(uint8_t node, uint32_t id, bool extended) {
  const uint32_t base = extended ? STRESS_EXTENDED_BASE : STRESS_STANDARD_BASE;
  return (id & ~0x1FFu) == base && (id & 1u) == node;
}

// Bits on the wire, excluding stuff bits: frame + 3-bit interframe space.
inline uint32_t nominalFrameBits(bool extended, uint8_t length) {
  return (extended ? 67u : 47u) + 8u * length;
}

// Checks an incoming stress stream. CAN delivers a sender's frames in order,
// so a jump in k means frames were lost, and any field that differs from the
// generator means a frame arrived corrupted.
struct StressReceiver {
  uint32_t expected = 0;
  uint32_t valid = 0;
  uint32_t gaps = 0;
  uint32_t corrupt = 0;
  uint64_t bits = 0;

  void reset() { *this = StressReceiver(); }

  void accept(uint8_t node, uint32_t id, bool extended, uint8_t length, const uint8_t* data) {
    const uint8_t distance = static_cast<uint8_t>(((id >> 1) & 0xFF) - (expected & 0xFF));
    const uint32_t k = expected + distance;
    gaps += distance;
    expected = k + 1;
    bits += nominalFrameBits(extended, length);
    const StressFrame wanted = makeStressFrame(node, k);
    const bool matches = wanted.id == id && wanted.extended == extended && wanted.length == length &&
                         memcmp(wanted.data, data, length) == 0;
    if (matches) {
      valid++;
    } else {
      corrupt++;
    }
  }
};

}  // namespace bench
