// RLGL traffic-light controller firmware (Arduino-ESP32 / PlatformIO), Wokwi-compatible.
//
// Serial JSON-lines protocol (docs/hardware.md): DeviceCommand in, DeviceAck out. All protocol
// semantics live in protocol.cpp (portable, host-tested); this file only maps them to pins.
//
//   GPIO26 red LED   GPIO27 green LED   GPIO25 buzzer
//
// This is a functionally equivalent stand-in for the HUB75 matrix / ES8311 speaker of the target
// board. It does not run CSI and says nothing about physical compatibility of the final hardware.
#include <Arduino.h>

#include "protocol.h"

namespace {

constexpr uint8_t kPinRed = 26;
constexpr uint8_t kPinGreen = 27;
constexpr uint8_t kPinBuzzer = 25;
constexpr size_t kMaxLine = 512;
constexpr unsigned long kTtlMs = 15000UL;  // commands expire into the safe indication

rlgl::DeviceCore core(kTtlMs);
String lineBuffer;
bool discardLine = false;

// Non-blocking buzzer patterns: {frequency Hz (0 = pause), duration ms}.
struct Step {
  uint16_t freq;
  uint16_t ms;
};
const Step kGreen[] = {{880, 150}};
const Step kRed[] = {{440, 120}, {0, 80}, {440, 120}};
const Step kViolation[] = {{220, 100}, {0, 50}, {220, 100}, {0, 50}, {220, 300}};
const Step kFinish[] = {{523, 120}, {659, 120}, {784, 240}};

const Step* pattern = nullptr;
size_t patternLength = 0;
size_t patternIndex = 0;
unsigned long stepStartedAt = 0;

void startStep(unsigned long now) {
  stepStartedAt = now;
  if (pattern[patternIndex].freq > 0) {
    tone(kPinBuzzer, pattern[patternIndex].freq);
  } else {
    noTone(kPinBuzzer);
  }
}

void startPattern(rlgl::Cue cue, unsigned long now) {
  switch (cue) {
    case rlgl::Cue::Green: pattern = kGreen; patternLength = sizeof(kGreen) / sizeof(Step); break;
    case rlgl::Cue::Red: pattern = kRed; patternLength = sizeof(kRed) / sizeof(Step); break;
    case rlgl::Cue::Violation:
      pattern = kViolation;
      patternLength = sizeof(kViolation) / sizeof(Step);
      break;
    case rlgl::Cue::Finish: pattern = kFinish; patternLength = sizeof(kFinish) / sizeof(Step); break;
    default: return;
  }
  patternIndex = 0;
  startStep(now);
}

void stopAudio() {
  pattern = nullptr;
  noTone(kPinBuzzer);
}

void updateAudio(unsigned long now) {
  if (pattern == nullptr) return;
  if (now - stepStartedAt < pattern[patternIndex].ms) return;
  if (++patternIndex >= patternLength) {
    stopAudio();
  } else {
    startStep(now);
  }
}

void updateLights() {
  const rlgl::Light light = core.hasDisplay() ? core.display().light : rlgl::Light::Off;
  digitalWrite(kPinRed, light == rlgl::Light::Red ? HIGH : LOW);
  digitalWrite(kPinGreen, light == rlgl::Light::Green ? HIGH : LOW);
}

void handleLine(const String& line, unsigned long now) {
  const std::string ack = core.handleLine(std::string(line.c_str()), now);
  if (!ack.empty()) Serial.println(ack.c_str());
  const rlgl::Cue cue = core.takeCue();
  if (cue != rlgl::Cue::None) startPattern(cue, now);
  // A reset or a safe state must silence the speaker immediately.
  if (!core.hasDisplay() || core.display().light == rlgl::Light::Off) {
    if (cue == rlgl::Cue::None) stopAudio();
  }
}

void readSerial(unsigned long now) {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\n') {
      if (!discardLine && lineBuffer.length() > 0) handleLine(lineBuffer, now);
      lineBuffer = "";
      discardLine = false;
    } else if (c != '\r' && !discardLine) {
      if (lineBuffer.length() < kMaxLine) {
        lineBuffer += c;
      } else {
        lineBuffer = "";
        discardLine = true;  // overlong line: drop it up to the next newline
      }
    }
  }
}

}  // namespace

void setup() {
  pinMode(kPinRed, OUTPUT);
  pinMode(kPinGreen, OUTPUT);
  pinMode(kPinBuzzer, OUTPUT);
  Serial.begin(115200);
  updateLights();
  Serial.println("{\"event\":\"boot\",\"firmware\":\"rlgl-0.1\",\"ttlMs\":15000}");
}

void loop() {
  const unsigned long now = millis();
  readSerial(now);
  const bool wasLit = core.hasDisplay() && core.display().light != rlgl::Light::Off;
  core.tick(now);
  if (wasLit && core.display().light == rlgl::Light::Off) {
    stopAudio();
    Serial.println("{\"event\":\"safe\",\"errorCode\":\"COMMAND_EXPIRED\"}");
  }
  updateLights();
  updateAudio(now);
}
