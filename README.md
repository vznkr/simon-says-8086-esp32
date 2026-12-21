

https://github.com/user-attachments/assets/76a26bdd-9abe-4264-bf35-4a1f4c2e7e32

# Simon Says — Intel 8086 (ESA 86/88-3) × ESP32 Interactive Memory Game

**King Faisal University · College of Computer Sciences & Information Technology (CCSIT)**  
**Course:** Computer Peripherals and Interfacing (`0923-412`, CRN `68488`, Term `144810`)  
**Team:** Abdulelah Adel Alhinity (`223023047`), Bashar Ibrahem Farhat (`223039656`), Meshal Mohamed Alzwadi (`223048650`)  
**Supervised by:** Dr. Mohammed Faisal Siddiqe  
**Repository:** [https://github.com/vznkr/simon-says-8086-esp32](https://github.com/vznkr/simon-says-8086-esp32)

---

## Overview

An interactive **10-level Simon Says memory game** centered on the legacy **Intel 8086** microprocessor (**ESA 86/88-3** laboratory trainer), paired with a **38-pin ESP32** peripheral breadboard (4 RGBY LEDs, 4 debounced pushbuttons, and a soft-PWM piezo buzzer) and an offline local web dashboard.

- **Authoritative 8086 Game Controller:** Sequence generation (16-bit Galois LFSR), 10-byte RAM storage at `0000:2500h`, answer validation, level/lives logic, and the onboard 20×4 HD44780 LCD driver all execute natively in 16-bit 8086 assembly (`firmware_8086/simon.asm`, `624 B` binary).
- **Safe Voltage-Domain Isolation (5 V / ±12 V vs. 3.3 V):** Eliminates direct electrical contact between the ESA 86/88-3 trainer (`5 V TTL` / `±12 V RS-232`) and the `3.3 V` ESP32 via an isolated **Dual-USB Windows Laptop Bridge** (Option 1 bench handoff, `$0` extra hardware), plus optional single-cable Direct Mode via a `3.3 V MAX3232`.
- **Verified End-to-End:** **26/26 automated tests passed** (9/9 Unicorn 8086 CPU emulation, 12/12 ESP32 Core 2 & Core 3 firmware, 5/5 full-stack integration) and **5/5 live laboratory bench checks passed** on physical hardware (`COM3` ESA 86/88-3 + `COM4` ESP32).

<p align="center">
  <img src="report/assets/fig1_v3_architecture.png" alt="Dual-USB Isolated System Architecture" width="90%" />
</p>

---

## Demo Video

Watch the live laboratory hardware demonstration (**ESA 86/88-3** on `COM3`, **38-pin ESP32 breadboard** on `COM4`, and the synchronized local web dashboard):

<p align="center">
  <a href="demo/simon_says_lab_demo.mp4">
    <img src="demo/demo_thumbnail.png" alt="Watch Live Hardware Demo Video (720p HD)" width="85%" />
  </a>
</p>

- **Direct Video File (`720p HD`, `22.9 s`):** [demo/simon_says_lab_demo.mp4](demo/simon_says_lab_demo.mp4)

---

## Hardware Bench & Assembled Breadboard

| Integrated Laboratory Bench (ESA 86/88-3 + Laptop + ESP32) | Assembled 38-Pin ESP32 Breadboard (4 LEDs, 4 Buttons, Piezo) |
| :---: | :---: |
| <img src="report/assets/lab_bench_live.jpg" alt="Integrated Laboratory Bench Setup" width="100%" /> | <img src="report/assets/lab_breadboard_top.jpg" alt="Assembled ESP32 Breadboard" width="100%" /> |

---

## 1. Electrical Safety First (5 V / RS-232 vs. 3.3 V)

> **CRITICAL WARNING:** **NEVER** wire the ESA 86/88-3 8255 PPI pins (**5 V TTL**) or DB9 RS-232 port (**±12 V**) directly to ESP32 GPIO pins (**3.3 V maximum**). Doing so will permanently damage the ESP32.

This project solves the voltage mismatch in two safe ways:
1. **Primary Mode (Option 1 — Recommended, $0 Extra Parts):** Load `simon.hex` once from the lab desktop and start it (`G 0000:2500` → LCD shows `PRESS START`). **Without turning off or resetting the ESA**, unplug its USB-to-RS232 cable from the lab PC and connect it to your **Windows laptop** alongside your ESP32 USB cable. Zero direct wires exist between the 5 V trainer and the 3.3 V ESP32.
2. **Optional Direct Mode (`--direct`):** Connect the ESA DB9 port through a **3.3 V-powered MAX3232** transceiver module (never a 5 V MAX232) to ESP32 UART2 (`RX=GPIO16`, `TX=GPIO17`), then plug only the ESP32 USB cable into your Windows laptop.

---

## 2. Repository Structure

```text
├── firmware_8086/
│   ├── simon.asm          # 16-bit 8086 assembly game engine (315 lines, NASM, ORG 2500h)
│   ├── simon.bin          # Assembled flat binary (624 bytes)
│   ├── simon.hex          # Checksum-verified Intel HEX (40 records at 0000:2500h)
│   ├── simon.lst          # NASM assembly listing
│   └── bin2hex.py         # Flat binary -> Intel HEX generator & verifier (51 lines)
├── firmware_esp32/
│   └── simon_esp32/
│       └── simon_esp32.ino # Non-blocking ESP32 firmware (221 lines, Core 2.x & 3.x)
├── bridge/
│   ├── bridge.py          # Unified Python 3.9+ bridge, timer & HTTP server (473 lines)
│   └── index.html         # Offline Neon web dashboard (176 lines, zero CDN)
├── demo/
│   ├── simon_says_lab_demo.mp4  # Edited 720p HD live hardware demonstration video (22.9 s)
│   └── demo_thumbnail.png       # Video poster thumbnail
├── report/
│   ├── Simon_Says_8086_V3_Report.docx  # KFU CCSIT academic report + Appendices A–D
│   ├── Simon_Says_8086_V3_Report.pdf   # Print-ready PDF matching the Word report
│   └── assets/                         # Architecture, wiring, protocol diagrams & lab photos
├── tests/
│   ├── test_asm_emulator.py     # 9/9 Unicorn 8086 CPU emulation tests
│   ├── test_esp32_firmware.py   # 12/12 host-compiled ESP32 Core 2 & Core 3 tests
│   └── test_end_to_end.py       # 5/5 full-stack (8086 + ESP32 + bridge + HTTP) tests
├── requirements.txt
└── README.md
```

---

## 3. ESP32 Breadboard Wiring

<p align="center">
  <img src="report/assets/fig2_esp32_wiring_safety.png" alt="ESP32 Breadboard Wiring Diagram" width="90%" />
</p>

| Function | ESP32 GPIO | Bank | Connection |
| :--- | :---: | :---: | :--- |
| **Red LED** (Color 0) | `GPIO 25` | Port 0 | `GPIO 25` → `220–330 Ω` → LED anode (+) → cathode (−) to `GND` |
| **Green LED** (Color 1) | `GPIO 26` | Port 0 | `GPIO 26` → `220–330 Ω` → LED anode (+) → cathode (−) to `GND` |
| **Blue LED** (Color 2) | `GPIO 27` | Port 0 | `GPIO 27` → `220–330 Ω` → LED anode (+) → cathode (−) to `GND` |
| **Yellow LED** (Color 3) | `GPIO 14` | Port 0 | `GPIO 14` → `220–330 Ω` → LED anode (+) → cathode (−) to `GND` |
| **Button 0** (Red) | `GPIO 32` | Port 1 | Normally open switch between `GPIO 32` and `GND` (`INPUT_PULLUP`) |
| **Button 1** (Green) | `GPIO 33` | Port 1 | Normally open switch between `GPIO 33` and `GND` (`INPUT_PULLUP`) |
| **Button 2** (Blue) | `GPIO 18` | Port 0 | Normally open switch between `GPIO 18` and `GND` (`INPUT_PULLUP`) |
| **Button 3** (Yellow) | `GPIO 19` | Port 0 | Normally open switch between `GPIO 19` and `GND` (`INPUT_PULLUP`) |
| **Buzzer** | `GPIO 23` | Port 0 | `GPIO 23` → `220 Ω` → low-current passive piezo → `GND` |
| *Optional ESA RX / TX* | `GPIO 16 / 17` | Port 0 | *3.3 V MAX3232 module ONLY (leave open in Dual-USB Bridge mode)* |

*(If your buzzer is a fixed-pitch **active** buzzer instead of a passive piezo, set `#define ACTIVE_BUZZER 1` at the top of `simon_esp32.ino`.)*

---

## 4. Quick Start & Laboratory Deployment (Windows, Python 3.9+)

### Preview Offline Without Hardware (Demo Simulator)
```powershell
cd bridge
python bridge.py --demo
# Open http://127.0.0.1:8000 (click pads or press keys 1-4; Ctrl+C to stop)
```

### Live Hardware Setup (Option 1 — Dual-USB Bench Handoff)

1. **Install Serial Dependency & Drivers:**
   ```powershell
   python -m pip install -r requirements.txt
   ```
   Ensure the **Silicon Labs CP210x** driver (ESP32, e.g. `COM4`) and **FTDI USB–RS232** driver (ESA 86/88-3, e.g. `COM3`) are installed.

2. **Flash the ESP32:** Open `firmware_esp32/simon_esp32/simon_esp32.ino` in Arduino IDE (`ESP32 Dev Module`), upload to your ESP32 `COM` port, verify the startup LED sweep, and **close Serial Monitor**. *(On 38-pin DevKitC boards, if `esptool` reports `Wrong boot mode detected (0x13)`, jumper `IO0 ↔ GND` or hold `BOOT` and tap `EN` during upload, then remove the jumper and tap `EN`.)*

3. **Load & Start the 8086 on ESA 86/88-3:** Download `firmware_8086/simon.hex` at **9600 baud, 8N2** (`0000:2500h`) and execute `G 0000:2500` until the onboard 20×4 LCD reads `SIMON SAYS - 8086 / PRESS START`.

4. **Transfer ESA Cable & Launch Bridge:** Without turning off or resetting the ESA trainer, connect both the ESA USB–RS232 cable and ESP32 USB cable to your Windows laptop:
   ```powershell
   cd bridge
   python bridge.py --list-ports                    # Confirm ESA (COM3) & ESP32 (COM4)
   python bridge.py --esa COM3 --esp COM4 --check   # Output: [CHECK] 8086=OK ESP32=OK
   python bridge.py --esa COM3 --esp COM4           # Launch Dual-USB Bridge -> :8000
   ```
   Open **http://127.0.0.1:8000** in Edge or Chrome, verify green `8086: Online` and `ESP32: v3.0` pills, and play using the physical breadboard buttons!

---

## 5. Verification Summary

| Stage | Verification Scope | Result |
| :--- | :--- | :---: |
| **8086 CPU Emulation** | Real `simon.bin` (`624 B`) on Unicorn 8086 + virtual DUART & 20×4 LCD | **9/9 PASS** |
| **ESP32 Firmware** | Real `simon_esp32.ino` compiled for Arduino-ESP32 Core 2.x & Core 3.x | **12/12 PASS** |
| **Full-Stack E2E** | 8086 + ESP32 + `bridge.py` + HTTP (10-level win, timeout, Direct MAX3232, Demo) | **5/5 PASS** |
| **Physical Lab Bench** | Live ESA 86/88-3 (`COM3`) + 38-pin ESP32 breadboard (`COM4`) + Web UI | **5/5 PASS** |

---

## 6. Technical Report

- **PDF Report:** [report/Simon_Says_8086_V3_Report.pdf](report/Simon_Says_8086_V3_Report.pdf)
- **Word Report:** [report/Simon_Says_8086_V3_Report.docx](report/Simon_Says_8086_V3_Report.docx)
