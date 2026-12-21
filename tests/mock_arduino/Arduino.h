// Minimal Arduino-ESP32 mock so the REAL .ino file can be compiled and executed on a PC.
// Used only by tests/test_esp32_firmware.py - not part of the product.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <deque>

#ifndef ESP_ARDUINO_VERSION_MAJOR
#define ESP_ARDUINO_VERSION_MAJOR 3
#endif

#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define HIGH 1
#define LOW 0
#define SERIAL_8N1 0x800001c
#define SERIAL_8N2 0x800001d

void pinMode(uint8_t pin, uint8_t mode);
int  digitalRead(uint8_t pin);
void digitalWrite(uint8_t pin, uint8_t val);
unsigned long millis();
void delay(unsigned long ms);

#if ESP_ARDUINO_VERSION_MAJOR >= 3
bool ledcAttach(uint8_t pin, uint32_t freq, uint8_t res);
uint32_t ledcChangeFrequency(uint8_t pin, uint32_t freq, uint8_t res);
void ledcWrite(uint8_t pin, uint32_t duty);
#else
double ledcSetup(uint8_t ch, double freq, uint8_t res);
void ledcAttachPin(uint8_t pin, uint8_t ch);
void ledcWrite(uint8_t ch, uint32_t duty);
#endif

struct MockSerial {
  bool isUart2;
  std::deque<uint8_t> rx;
  void begin(unsigned long) {}
  void begin(unsigned long, uint32_t, int8_t, int8_t) {}
  int available() { return (int)rx.size(); }
  int read() { if (rx.empty()) return -1; int v = rx.front(); rx.pop_front(); return v; }
  size_t write(uint8_t b);
  size_t print(const char *s);
  size_t print(char c);
};
extern MockSerial Serial;
extern MockSerial Serial2;

void setup();
void loop();
