// Host harness for DeviceCore, driven over stdin/stdout by apps/backend/tests/test_firmware_core.py.
//
//   CMD <nowMs> <json>   -> ack line, or NOACK
//   TICK <nowMs>         -> (nothing)
//   LINKDOWN             -> (nothing)   safe state, like losing the serial link
//   STATE                -> {"hasDisplay":..,"light":..,"phase":..,"remainingMs":..,"message":..,
//                            "winnerId":..,"error":..}
//   CUE                  -> cue name; the one-shot cue is consumed
#include <cstdint>
#include <iostream>
#include <string>

#include "../src/protocol.h"

static std::string esc(const std::string& s) {
  std::string out;
  for (char c : s) {
    if (c == '"' || c == '\\') out += '\\';
    out += c;
  }
  return out;
}

int main() {
  rlgl::DeviceCore core(1000);  // short TTL so tests stay fast
  std::string line;
  while (std::getline(std::cin, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line.rfind("CMD ", 0) == 0) {
      size_t space = line.find(' ', 4);
      uint32_t now = static_cast<uint32_t>(std::stoull(line.substr(4, space - 4)));
      std::string ack = core.handleLine(line.substr(space + 1), now);
      std::cout << (ack.empty() ? "NOACK" : ack) << "\n";
    } else if (line.rfind("TICK ", 0) == 0) {
      core.tick(static_cast<uint32_t>(std::stoull(line.substr(5))));
    } else if (line == "LINKDOWN") {
      core.enterSafeState("LINK_DOWN", "SIGNAL LOST");
    } else if (line == "STATE") {
      const rlgl::Display& d = core.display();
      std::cout << "{\"hasDisplay\":" << (core.hasDisplay() ? "true" : "false")
                << ",\"light\":\"" << rlgl::lightName(d.light) << "\",\"phase\":\"" << esc(d.phase)
                << "\",\"remainingMs\":" << d.remainingMs << ",\"message\":\"" << esc(d.message)
                << "\",\"winnerId\":\"" << esc(d.winnerId) << "\",\"error\":\"" << core.errorCode()
                << "\"}\n";
    } else if (line == "CUE") {
      std::cout << rlgl::cueName(core.takeCue()) << "\n";
    }
    std::cout.flush();
  }
  return 0;
}
