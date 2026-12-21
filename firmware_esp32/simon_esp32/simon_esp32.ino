/* Simon Says - ESP32 I/O Co-Processor (Core 2.x & 3.x Compatible)
 * LEDs: GPIO 25,26,27,14 (R,G,B,Y) | Buttons: GPIO 32,33,18,19 (INPUT_PULLUP)
 * Buzzer: GPIO 23 (soft PWM) | Optional Direct MAX3232 UART2: RX=16, TX=17
 * Protocol (115200 8N1): PING, SHOW <on> <gap> <seq>, ARM 0|1, FX <name>, OFF, TX <hex>
 */
#include <Arduino.h>
#include <stdio.h>
#include <string.h>

struct ToneNote { uint16_t f, ms; };
struct LedFrame { uint8_t mask; uint16_t ms; };
#define FX_CNT(a) ((uint8_t)(sizeof(a) / sizeof((a)[0])))

#define FW_VERSION        "3.0"
#define LED_ACTIVE_LOW    0
#define ACTIVE_BUZZER     0       // 0 = passive piezo PWM, 1 = active fixed-pitch
#define BUZZER_ACTIVE_LOW 0
#define SOUND_DUTY        40      // Soft loudness (0..255)
#define DEBOUNCE_MS       30

static const uint8_t  LED_PIN[4]    = {25, 26, 27, 14};
static const uint8_t  BTN_PIN[4]    = {32, 33, 18, 19};
static const uint8_t  BUZZER_PIN    = 23;
static const uint16_t COLOR_FREQ[4] = {440, 523, 659, 784}; // A4, C5, E5, G5

static inline void emit(const char *s) { Serial.print(s); Serial.print('\n'); }
static char hexChar(uint8_t v) { return "0123456789ABCDEF"[v & 15]; }
static int  hexVal(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return (c >= 'A' && c <= 'F') ? (c - 'A' + 10) : -1;
}

// --- LEDs
static void ledSet(uint8_t i, bool on) {
  digitalWrite(LED_PIN[i], (on != (bool)LED_ACTIVE_LOW) ? HIGH : LOW);
}
static void ledsOff() { for (uint8_t i = 0; i < 4; i++) ledSet(i, false); }
static void ledReport(uint8_t i, bool on) {
  ledSet(i, on);
  char b[12]; snprintf(b, sizeof(b), "LED %u %u", i, on ? 1 : 0); emit(b);
}

// --- Soft-envelope buzzer (supports Core 2.x, Core 3.x, and active buzzers)
#if ACTIVE_BUZZER
static void buzInit()          { pinMode(BUZZER_PIN, OUTPUT); digitalWrite(BUZZER_PIN, BUZZER_ACTIVE_LOW ? HIGH : LOW); }
static void buzFreq(uint16_t)  {}
static void buzDuty(uint8_t d) { digitalWrite(BUZZER_PIN, ((d > 0) != (bool)BUZZER_ACTIVE_LOW) ? HIGH : LOW); }
#elif defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
static void buzInit()          { ledcAttach(BUZZER_PIN, 1000, 8); ledcWrite(BUZZER_PIN, 0); }
static void buzFreq(uint16_t f){ ledcChangeFrequency(BUZZER_PIN, f, 8); }
static void buzDuty(uint8_t d) { ledcWrite(BUZZER_PIN, d); }
#else
static void buzInit()          { ledcSetup(0, 1000, 8); ledcAttachPin(BUZZER_PIN, 0); ledcWrite(0, 0); }
static void buzFreq(uint16_t f){ ledcSetup(0, f, 8); }
static void buzDuty(uint8_t d) { ledcWrite(0, d); }
#endif

static struct { bool on; uint16_t dur; uint32_t t0; } tn = {false, 0, 0};
static void toneStart(uint16_t f, uint16_t ms) { buzFreq(f); tn = {true, ms, (uint32_t)millis()}; }
static void toneStop() { tn.on = false; buzDuty(0); }
static void toneService() {
  if (!tn.on) return;
  uint32_t t = (uint32_t)millis() - tn.t0;
  if (t >= tn.dur) { toneStop(); return; }
  uint32_t d = SOUND_DUTY;
  if (t < 8) d = d * t / 8;                                   // 8 ms soft attack
  else if ((uint32_t)tn.dur - t < 25) d = d * ((uint32_t)tn.dur - t) / 25; // release
  buzDuty((uint8_t)d);
}

// --- Non-blocking audio/visual effects
static const ToneNote FXN_OK[]    = {{523,70},{659,70},{784,110}};
static const ToneNote FXN_BAD[]   = {{233,140},{175,220}};
static const ToneNote FXN_WIN[]   = {{523,90},{659,90},{784,90},{1047,220}};
static const ToneNote FXN_LOSE[]  = {{392,150},{330,150},{262,150},{196,320}};
static const ToneNote FXN_START[] = {{440,80},{659,120}};
static const LedFrame FXF_OK[]    = {{0x0F,150},{0,0}};
static const LedFrame FXF_BAD[]   = {{0x01,120},{0,100},{0x01,120},{0,0}};
static const LedFrame FXF_WIN[]   = {{1,90},{2,90},{4,90},{8,90},{0x0F,120},{0,90},{0x0F,120},{0,0}};
static const LedFrame FXF_LOSE[]  = {{0x0F,150},{0,120},{0x0F,150},{0,120},{0x0F,150},{0,0}};
static const LedFrame FXF_START[] = {{1,70},{2,70},{4,70},{8,70},{0,0}};

static struct {
  const ToneNote *n; uint8_t nl, ni; uint32_t nt; bool na;
  const LedFrame *f; uint8_t fl, fi; uint32_t ft; bool fa;
} fx = {0,0,0,0,false, 0,0,0,0,false};

static void fxStart(const struct ToneNote *n, uint8_t nl, const struct LedFrame *f, uint8_t fl) {
  uint32_t now = (uint32_t)millis();
  fx = {n, nl, 0, now, true, f, fl, 0, now, true};
}
static void fxService() {
  uint32_t now = (uint32_t)millis();
  if (fx.na && (int32_t)(now - fx.nt) >= 0) {
    if (fx.ni >= fx.nl) fx.na = false;
    else { ToneNote n = fx.n[fx.ni++]; toneStart(n.f, n.ms); fx.nt = now + n.ms + 30; }
  }
  if (fx.fa && (int32_t)(now - fx.ft) >= 0) {
    if (fx.fi >= fx.fl) { fx.fa = false; ledsOff(); }
    else {
      LedFrame f = fx.f[fx.fi++];
      for (uint8_t i = 0; i < 4; i++) ledSet(i, (f.mask >> i) & 1);
      fx.ft = now + f.ms;
      if (f.ms == 0) fx.fa = false;
    }
  }
}

// --- Non-blocking sequence playback (SHOW)
static struct { bool on, lit; uint8_t seq[16], len, idx; uint32_t nxt; uint16_t onMs, gapMs; }
  sh = {false, false, {0}, 0, 0, 0, 0, 0};

static void showStart(uint16_t onMs, uint16_t gapMs, const char *s) {
  fx.na = fx.fa = false; ledsOff(); sh.len = 0;
  for (; *s && sh.len < 16; s++) if (*s >= '0' && *s <= '3') sh.seq[sh.len++] = *s - '0';
  sh.onMs = onMs; sh.gapMs = gapMs; sh.idx = 0; sh.lit = false;
  sh.nxt = millis() + 300; sh.on = true;
}
static void showService() {
  if (!sh.on || (int32_t)(millis() - sh.nxt) < 0) return;
  if (!sh.lit) {
    if (sh.idx >= sh.len) { sh.on = false; emit("DONE"); return; }
    uint8_t c = sh.seq[sh.idx];
    ledReport(c, true); toneStart(COLOR_FREQ[c], sh.onMs);
    sh.lit = true; sh.nxt = millis() + sh.onMs;
  } else {
    ledReport(sh.seq[sh.idx++], false); sh.lit = false; sh.nxt = millis() + sh.gapMs;
  }
}

// --- Debounced buttons & command parser
static bool armed = false;
static struct { bool raw, stable; uint32_t t; } btn[4];

static void buttonService() {
  uint32_t now = millis();
  for (uint8_t i = 0; i < 4; i++) {
    bool raw = (digitalRead(BTN_PIN[i]) == LOW);
    if (raw != btn[i].raw) { btn[i].raw = raw; btn[i].t = now; }
    if ((now - btn[i].t) >= DEBOUNCE_MS && raw != btn[i].stable) {
      btn[i].stable = raw;
      if (!armed) continue;
      if (raw) {
        char b[8]; snprintf(b, sizeof(b), "BTN %u", i); emit(b);
        ledReport(i, true); toneStart(COLOR_FREQ[i], 150);
      } else ledReport(i, false);
    }
  }
}

static void handleLine(char *s) {
  while (*s == ' ' || *s == '\r') s++;
  size_t n = strlen(s);
  while (n > 0 && (s[n - 1] == '\r' || s[n - 1] == ' ')) s[--n] = 0;
  if (!*s) return;

  if (!strcmp(s, "PING")) { emit("PONG " FW_VERSION); }
  else if (!strncmp(s, "SHOW", 4) && (!s[4] || s[4] == ' ')) {
    unsigned on = 0, gap = 0; char seq[24] = {0};
    if (sscanf(s + 4, "%u %u %23s", &on, &gap, seq) == 3 && on > 0 && on < 5000 && gap < 5000)
      showStart((uint16_t)on, (uint16_t)gap, seq);
    else emit("ERR bad SHOW");
  } else if (!strncmp(s, "ARM ", 4)) {
    armed = (s[4] == '1');
    if (!armed && !sh.on && !fx.fa) ledsOff();
  } else if (!strncmp(s, "FX ", 3)) {
    const char *k = s + 3;
    if      (!strcmp(k, "OK"))    fxStart(FXN_OK,    FX_CNT(FXN_OK),    FXF_OK,    FX_CNT(FXF_OK));
    else if (!strcmp(k, "BAD"))   fxStart(FXN_BAD,   FX_CNT(FXN_BAD),   FXF_BAD,   FX_CNT(FXF_BAD));
    else if (!strcmp(k, "WIN"))   fxStart(FXN_WIN,   FX_CNT(FXN_WIN),   FXF_WIN,   FX_CNT(FXF_WIN));
    else if (!strcmp(k, "LOSE"))  fxStart(FXN_LOSE,  FX_CNT(FXN_LOSE),  FXF_LOSE,  FX_CNT(FXF_LOSE));
    else if (!strcmp(k, "START")) fxStart(FXN_START, FX_CNT(FXN_START), FXF_START, FX_CNT(FXF_START));
    else emit("ERR unknown effect");
  } else if (!strcmp(s, "OFF")) {
    sh.on = fx.na = fx.fa = false; toneStop(); ledsOff();
  } else if (!strncmp(s, "TX ", 3)) {
    for (const char *p = s + 3; *p; ) {
      while (*p == ' ') p++;
      int hi = hexVal(p[0]), lo = (hi >= 0) ? hexVal(p[1]) : -1;
      if (hi < 0 || lo < 0) break;
      Serial2.write((uint8_t)((hi << 4) | lo)); p += 2;
    }
  } else emit("ERR unknown command");
}

static char rxBuf[96]; static uint8_t rxLen = 0;
static void usbService() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') { rxBuf[rxLen] = 0; handleLine(rxBuf); rxLen = 0; }
    else if (rxLen < sizeof(rxBuf) - 1) rxBuf[rxLen++] = c;
    else rxLen = 0;
  }
}
static void esaService() {
  if (Serial2.available() <= 0) return;
  char out[68] = "RX "; uint8_t pos = 3;
  while (Serial2.available() > 0 && pos < 67) {
    uint8_t b = (uint8_t)Serial2.read();
    out[pos++] = hexChar(b >> 4); out[pos++] = hexChar(b);
  }
  out[pos] = 0; emit(out);
}

void setup() {
  for (uint8_t i = 0; i < 4; i++) {
    pinMode(LED_PIN[i], OUTPUT); ledSet(i, false);
    pinMode(BTN_PIN[i], INPUT_PULLUP); btn[i] = {false, false, 0};
  }
  buzInit();
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N2, 16, 17);  // Optional MAX3232 Direct Mode
  delay(50);
  emit("READY " FW_VERSION);
  fxStart(FXN_START, FX_CNT(FXN_START), FXF_START, FX_CNT(FXF_START));
}
void loop() {
  usbService(); esaService(); buttonService();
  showService(); fxService(); toneService();
}
