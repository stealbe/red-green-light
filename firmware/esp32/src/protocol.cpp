#include "protocol.h"

#include <cstdlib>
#include <utility>

namespace rlgl {
namespace {

constexpr size_t kAckCacheSize = 16;

// Flattened view of a JSON object: every "key": value pair at any depth (keys are unique in the
// command schema). Strings keep their unescaped text; numbers and literals keep their raw text.
struct Field {
  std::string key;
  std::string value;
  bool isString = false;
};

bool parseString(const std::string& s, size_t& i, std::string& out) {
  if (i >= s.size() || s[i] != '"') return false;
  ++i;
  out.clear();
  while (i < s.size()) {
    char c = s[i++];
    if (c == '"') return true;
    if (c == '\\') {
      if (i >= s.size()) return false;
      char e = s[i++];
      switch (e) {
        case 'n': out += '\n'; break;
        case 't': out += '\t'; break;
        case 'r': out += '\r'; break;
        case 'b': out += '\b'; break;
        case 'f': out += '\f'; break;
        case 'u':  // keep ASCII range only; the protocol messages are ASCII
          if (i + 4 > s.size()) return false;
          out += '?';
          i += 4;
          break;
        default: out += e; break;  // \" \\ \/
      }
    } else {
      out += c;
    }
  }
  return false;  // unterminated
}

void skipSpace(const std::string& s, size_t& i) {
  while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n')) ++i;
}

bool parseObject(const std::string& s, size_t& i, std::vector<Field>& fields, int depth);

bool parseValue(const std::string& s, size_t& i, Field& f, std::vector<Field>& fields, int depth) {
  skipSpace(s, i);
  if (i >= s.size()) return false;
  if (s[i] == '"') {
    f.isString = true;
    return parseString(s, i, f.value);
  }
  if (s[i] == '{') {
    f.value = "{}";
    return parseObject(s, i, fields, depth + 1);
  }
  if (s[i] == '[') {  // arrays are not part of the schema: skip them
    int nesting = 0;
    bool inString = false;
    for (; i < s.size(); ++i) {
      char c = s[i];
      if (inString) {
        if (c == '\\') ++i;
        else if (c == '"') inString = false;
      } else if (c == '"') inString = true;
      else if (c == '[') ++nesting;
      else if (c == ']' && --nesting == 0) { ++i; return true; }
    }
    return false;
  }
  size_t start = i;
  while (i < s.size() && s[i] != ',' && s[i] != '}' && s[i] != ' ' && s[i] != '\t' &&
         s[i] != '\r' && s[i] != '\n') {
    ++i;
  }
  f.value = s.substr(start, i - start);
  return !f.value.empty();
}

bool parseObject(const std::string& s, size_t& i, std::vector<Field>& fields, int depth) {
  if (depth > 4) return false;
  skipSpace(s, i);
  if (i >= s.size() || s[i] != '{') return false;
  ++i;
  skipSpace(s, i);
  if (i < s.size() && s[i] == '}') { ++i; return true; }
  while (i < s.size()) {
    skipSpace(s, i);
    Field f;
    if (!parseString(s, i, f.key)) return false;
    skipSpace(s, i);
    if (i >= s.size() || s[i] != ':') return false;
    ++i;
    if (!parseValue(s, i, f, fields, depth)) return false;
    if (f.value != "{}" || f.isString) fields.push_back(std::move(f));
    skipSpace(s, i);
    if (i < s.size() && s[i] == ',') { ++i; continue; }
    if (i < s.size() && s[i] == '}') { ++i; return true; }
    return false;
  }
  return false;
}

const Field* find(const std::vector<Field>& fields, const char* key) {
  for (const Field& f : fields)
    if (f.key == key) return &f;
  return nullptr;
}

bool getString(const std::vector<Field>& fields, const char* key, std::string& out) {
  const Field* f = find(fields, key);
  if (f == nullptr || !f->isString) return false;
  out = f->value;
  return true;
}

bool getLong(const std::vector<Field>& fields, const char* key, long& out) {
  const Field* f = find(fields, key);
  if (f == nullptr || f->isString || f->value == "null") return false;
  char* end = nullptr;
  long v = std::strtol(f->value.c_str(), &end, 10);
  if (end == f->value.c_str() || *end != '\0') return false;
  out = v;
  return true;
}

std::string escape(const std::string& s) {
  std::string out;
  for (char c : s) {
    if (c == '"' || c == '\\') { out += '\\'; out += c; }
    else if (static_cast<unsigned char>(c) < 0x20) out += ' ';
    else out += c;
  }
  return out;
}

bool parseLight(const std::string& name, Light& out) {
  if (name == "off") { out = Light::Off; return true; }
  if (name == "green") { out = Light::Green; return true; }
  if (name == "red") { out = Light::Red; return true; }
  return false;
}

bool parseCue(const std::string& name, Cue& out) {
  if (name == "none") { out = Cue::None; return true; }
  if (name == "green") { out = Cue::Green; return true; }
  if (name == "red") { out = Cue::Red; return true; }
  if (name == "violation") { out = Cue::Violation; return true; }
  if (name == "finish") { out = Cue::Finish; return true; }
  return false;
}

}  // namespace

const char* lightName(Light light) {
  switch (light) {
    case Light::Green: return "green";
    case Light::Red: return "red";
    default: return "off";
  }
}

const char* cueName(Cue cue) {
  switch (cue) {
    case Cue::Green: return "green";
    case Cue::Red: return "red";
    case Cue::Violation: return "violation";
    case Cue::Finish: return "finish";
    default: return "none";
  }
}

DeviceCore::DeviceCore(unsigned long ttlMs) : ttlMs_(ttlMs) {}

std::string DeviceCore::cached(const std::string& commandId) const {
  for (const CachedAck& a : acks_)
    if (a.commandId == commandId) return a.line;
  return std::string();
}

std::string DeviceCore::remember(const std::string& commandId, long sequence, const char* status,
                                 const char* errorCode) {
  std::string line = "{\"schemaVersion\":1,\"commandId\":\"" + escape(commandId) +
                     "\",\"sequence\":" + std::to_string(sequence) + ",\"status\":\"" + status +
                     "\",\"errorCode\":" +
                     (errorCode != nullptr ? "\"" + std::string(errorCode) + "\"" : "null") + "}";
  acks_.push_back({commandId, line});
  if (acks_.size() > kAckCacheSize) acks_.erase(acks_.begin());
  return line;
}

std::string DeviceCore::handleLine(const std::string& line, unsigned long nowMs) {
  std::vector<Field> fields;
  size_t i = 0;
  if (!parseObject(line, i, fields, 0)) return std::string();

  std::string commandId;
  long sequence = 0;
  if (!getString(fields, "commandId", commandId) || commandId.empty() ||
      !getLong(fields, "sequence", sequence) || sequence < 0) {
    return std::string();  // cannot be acknowledged
  }

  std::string again = cached(commandId);
  if (!again.empty()) return again;  // retry: same answer, nothing re-executed (no second sound)

  std::string type;
  if (!getString(fields, "type", type) || (type != "display.set" && type != "device.reset"))
    return remember(commandId, sequence, "rejected", "INVALID_COMMAND");
  if (sequence <= lastSequence_) return remember(commandId, sequence, "rejected", "STALE_SEQUENCE");

  if (type == "device.reset") {
    display_ = Display();
    hasDisplay_ = false;
    pendingCue_ = Cue::None;
  } else {
    std::string lightText, phase, cueText = "none", message, winner;
    Light light = Light::Off;
    Cue cue = Cue::None;
    long remaining = -1;
    if (!getString(fields, "light", lightText) || !parseLight(lightText, light) ||
        !getString(fields, "phase", phase))
      return remember(commandId, sequence, "rejected", "INVALID_COMMAND");
    getString(fields, "soundCue", cueText);
    if (!parseCue(cueText, cue)) return remember(commandId, sequence, "rejected", "INVALID_COMMAND");
    getLong(fields, "remainingMs", remaining);
    getString(fields, "message", message);
    getString(fields, "winnerId", winner);

    display_.light = light;
    display_.phase = phase;
    display_.remainingMs = remaining;
    display_.message = message;
    display_.winnerId = winner;
    hasDisplay_ = true;
    pendingCue_ = cue;
  }
  errorCode_.clear();
  lastSequence_ = sequence;
  lastCommandAt_ = nowMs;
  return remember(commandId, sequence, "applied", nullptr);
}

void DeviceCore::enterSafeState(const char* errorCode, const char* message) {
  std::string phase = hasDisplay_ ? display_.phase : "idle";
  display_ = Display();
  display_.phase = phase;
  display_.message = message;
  hasDisplay_ = true;
  pendingCue_ = Cue::None;
  errorCode_ = errorCode;
}

void DeviceCore::tick(unsigned long nowMs) {
  bool lit = hasDisplay_ && display_.light != Light::Off;
  // Unsigned subtraction stays correct across the millis() wrap-around.
  if (lit && static_cast<unsigned long>(nowMs - lastCommandAt_) > ttlMs_)
    enterSafeState("COMMAND_EXPIRED", "SIGNAL LOST");
}

Cue DeviceCore::takeCue() {
  Cue cue = pendingCue_;
  pendingCue_ = Cue::None;
  return cue;
}

}  // namespace rlgl
