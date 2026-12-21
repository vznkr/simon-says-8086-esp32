// Host harness for simon_esp32.ino  (see Arduino.h in this folder)
//
//   stdin  : normal lines  -> bytes received on USB "Serial"
//            #BTN <i> <0|1>-> button i pressed(1)/released(0)   (GPIO pulled LOW when pressed)
//            #U2 <hex>     -> bytes arriving on UART2 (from the trainer)
//            #QUIT
//   stdout : everything the sketch prints on USB "Serial"
//            #U2TX <hex>   -> bytes the sketch wrote to UART2
//            #BUZ <freq>   -> buzzer frequency change / duty switched on
//            #BUZ OFF
#ifdef _WIN32
#include <windows.h>   // must come before Arduino.h (which defines INPUT)
#endif
#include "Arduino.h"
#include <chrono>
#include <cstdio>

#ifdef _WIN32
static void sleepMs(unsigned long ms) { Sleep((DWORD)ms); }
#else
#include <sys/select.h>
#include <unistd.h>
static void sleepMs(unsigned long ms) { usleep(ms * 1000UL); }
#endif

#ifndef SKETCH_FILE
#define SKETCH_FILE "../../firmware_esp32/simon_esp32/simon_esp32.ino"
#endif
#include SKETCH_FILE

MockSerial Serial  = {false, {}};
MockSerial Serial2 = {true, {}};

static int pinState[64];
static unsigned long startMs = 0;
static uint32_t curFreq = 0, curDuty = 0;

static unsigned long nowMs() {
  using namespace std::chrono;
  return (unsigned long)duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
}

void pinMode(uint8_t pin, uint8_t mode) { pinState[pin] = (mode == INPUT_PULLUP) ? 1 : 0; }
int  digitalRead(uint8_t pin) { return pinState[pin]; }
void digitalWrite(uint8_t pin, uint8_t v) {
  if (pinState[pin] != v) {
    pinState[pin] = v;
    printf("#PIN %u %u\n", pin, v); fflush(stdout);
  }
}
unsigned long millis() { return nowMs() - startMs; }
void delay(unsigned long ms) { sleepMs(ms); }

static void buzzTrace() {
  static bool on = false;
  bool now_on = curDuty > 0;
  if (now_on && !on) { printf("#BUZ %u\n", (unsigned)curFreq); fflush(stdout); }
  if (!now_on && on) { printf("#BUZ OFF\n"); fflush(stdout); }
  on = now_on;
}
#if ESP_ARDUINO_VERSION_MAJOR >= 3
bool ledcAttach(uint8_t, uint32_t f, uint8_t) { curFreq = f; return true; }
uint32_t ledcChangeFrequency(uint8_t, uint32_t f, uint8_t) { curFreq = f; return f; }
void ledcWrite(uint8_t, uint32_t d) { curDuty = d; buzzTrace(); }
#else
double ledcSetup(uint8_t, double f, uint8_t) { curFreq = (uint32_t)f; return f; }
void ledcAttachPin(uint8_t, uint8_t) {}
void ledcWrite(uint8_t, uint32_t d) { curDuty = d; buzzTrace(); }
#endif

size_t MockSerial::write(uint8_t b) {
  if (isUart2) { printf("#U2TX %02X\n", b); fflush(stdout); }
  return 1;
}
size_t MockSerial::print(const char *s) { if (!isUart2) { fputs(s, stdout); fflush(stdout); } return strlen(s); }
size_t MockSerial::print(char c)        { if (!isUart2) { fputc(c, stdout); fflush(stdout); } return 1; }

static void harnessCommand(const std::string &l) {
  if (l.rfind("#BTN", 0) == 0) {
    int i = 0, v = 0;
    if (sscanf(l.c_str(), "#BTN %d %d", &i, &v) == 2) {
      static const uint8_t pins[4] = {32, 33, 18, 19};
      pinState[pins[i]] = v ? 0 : 1;
    }
  } else if (l.rfind("#U2 ", 0) == 0) {
    for (size_t p = 4; p + 1 < l.size(); p += 2) {
      unsigned v; if (sscanf(l.c_str() + p, "%2x", &v) == 1) Serial2.rx.push_back((uint8_t)v);
    }
  } else if (l.rfind("#QUIT", 0) == 0) {
    exit(0);
  }
}

static std::string inbuf;
static bool pollStdin() {
  char tmp[256];
  int n = 0;
#ifdef _WIN32
  HANDLE h = GetStdHandle(STD_INPUT_HANDLE);
  DWORD avail = 0;
  if (!PeekNamedPipe(h, NULL, 0, NULL, &avail, NULL)) return false;     // pipe closed
  if (avail == 0) return true;
  DWORD got = 0;
  if (!ReadFile(h, tmp, sizeof(tmp), &got, NULL) || got == 0) return false;
  n = (int)got;
#else
  fd_set fds; FD_ZERO(&fds); FD_SET(0, &fds);
  struct timeval tv = {0, 0};
  if (select(1, &fds, NULL, NULL, &tv) <= 0) return true;
  n = (int)read(0, tmp, sizeof(tmp));
  if (n <= 0) return false;
#endif
  for (int i = 0; i < n; i++) {
    char c = tmp[i];
    if (c == '\n') {
      if (!inbuf.empty() && inbuf[0] == '#') harnessCommand(inbuf);
      else { for (char ch : inbuf) Serial.rx.push_back((uint8_t)ch); Serial.rx.push_back('\n'); }
      inbuf.clear();
    } else if (c != '\r') inbuf.push_back(c);
  }
  return true;
}

int main() {
  startMs = nowMs();
  setup();
  while (pollStdin()) {
    loop();
    sleepMs(1);
  }
  return 0;
}
