// RLGL device protocol core: portable C++17, no Arduino/ESP-IDF dependencies.
//
// One JSON object per line in (DeviceCommand), one per line out (DeviceAck); see docs/hardware.md
// and docs/schemas/DeviceCommand|DeviceAck.schema.json. The same core runs on the ESP32 and in the
// host tests (firmware/esp32/test), so the command semantics are verified without hardware.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace rlgl {

enum class Light { Off, Green, Red };
enum class Cue { None, Green, Red, Violation, Finish };

struct Display {
  Light light = Light::Off;
  std::string phase = "idle";
  long remainingMs = -1;  // -1: not provided
  std::string message;
  std::string winnerId;
};

const char* lightName(Light light);
const char* cueName(Cue cue);

class DeviceCore {
 public:
  // Time is a 32-bit millisecond counter like Arduino's millis() (wraps every ~49.7 days),
  // on every platform: `unsigned long` is 64-bit on 64-bit Linux and would not wrap.
  // After `ttlMs` without any command a lit display falls back to the safe indication.
  explicit DeviceCore(uint32_t ttlMs = 15000U);

  // Handles one command line. Returns the acknowledgement line (no trailing newline), or an empty
  // string when the line is not a command that can be acknowledged (no commandId/sequence).
  std::string handleLine(const std::string& line, uint32_t nowMs);

  // Call regularly: command expiry -> safe indication (everything off, no audio).
  void tick(uint32_t nowMs);

  // Link lost (serial closed / host silent by other means): same safe indication.
  void enterSafeState(const char* errorCode, const char* message);

  const Display& display() const { return display_; }
  bool hasDisplay() const { return hasDisplay_; }
  const std::string& errorCode() const { return errorCode_; }

  // One-shot sound cue of the last applied command; returns Cue::None once consumed. A
  // retransmitted (duplicate) command never produces a second cue.
  Cue takeCue();

 private:
  struct CachedAck {
    std::string commandId;
    std::string line;
  };

  std::string cached(const std::string& commandId) const;
  std::string remember(const std::string& commandId, long sequence, const char* status,
                       const char* errorCode);

  uint32_t ttlMs_;
  uint32_t lastCommandAt_ = 0;
  long lastSequence_ = -1;
  Display display_;
  bool hasDisplay_ = false;
  Cue pendingCue_ = Cue::None;
  std::string errorCode_;
  std::vector<CachedAck> acks_;
};

}  // namespace rlgl
