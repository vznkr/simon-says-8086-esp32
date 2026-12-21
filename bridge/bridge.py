#!/usr/bin/env python3
"""Simon Says - ESA 86/88-3 <-> ESP32 Python Bridge & Local Web Server (Python 3.9+)."""
from __future__ import annotations

import argparse
from collections import deque
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import queue
import random
import sys
import threading
import time
from typing import Any, Deque, Dict, List, Optional, Tuple

try:
    import serial  # type: ignore
    import serial.tools.list_ports  # type: ignore
except ImportError:
    serial = None

MAX_LEVEL, START_LIVES, POINTS_PER_LEVEL = 10, 3, 100
COLORS = ("RED", "GREEN", "BLUE", "YELLOW")


def round_timeout_sec(level: int) -> float:
    return float(max(10, 2 * max(1, level) + 5))


def playback_timing_ms(level: int, scale: float = 1.0) -> Tuple[int, int]:
    step = max(0, min(level - 1, MAX_LEVEL - 1))
    on_ms, gap_ms = max(250, 520 - step * 30), max(110, 220 - step * 12)
    return (max(15, int(round(on_ms * scale))), max(10, int(round(gap_ms * scale)))) if scale != 1.0 else (on_ms, gap_ms)


# --- Transports (Hardware Dual-USB, Direct MAX3232 Tunnel, & Protocol-Level Demo Stubs)

class EsaTransport:
    def send_byte(self, ch: str) -> None: raise NotImplementedError
    def read_line(self, timeout: float = 0.05) -> Optional[str]: raise NotImplementedError
    def close(self) -> None: pass


class EspTransport:
    def send_line(self, line: str) -> None: raise NotImplementedError
    def read_line(self, timeout: float = 0.05) -> Optional[str]: raise NotImplementedError
    def close(self) -> None: pass


class LineSerial(EsaTransport, EspTransport):
    """Unified buffered ASCII-line serial transport for both ESA (8N2) and ESP32 (8N1)."""
    def __init__(self, port: str, baud: int, stopbits: int = 1) -> None:
        if serial is None:
            raise RuntimeError("pyserial not installed. Run: python -m pip install pyserial")
        self._lock, self._buf = threading.Lock(), bytearray()
        self._ser = serial.Serial(port, baudrate=baud, stopbits=stopbits, timeout=0.05)
        self._ser.reset_input_buffer()

    def send_byte(self, ch: str) -> None:
        with self._lock:
            self._ser.write(ch.encode("ascii")[:1]); self._ser.flush()

    def send_line(self, line: str) -> None:
        with self._lock:
            self._ser.write((line.rstrip("\r\n") + "\n").encode("ascii")); self._ser.flush()

    def read_line(self, timeout: float = 0.05) -> Optional[str]:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            nl = self._buf.find(b"\n")
            if nl >= 0:
                raw = bytes(self._buf[:nl]); del self._buf[: nl + 1]
                return raw.decode("ascii", errors="replace").strip()
            chunk = self._ser.read(self._ser.in_waiting or 1)
            if chunk: self._buf.extend(chunk)
        return None

    def close(self) -> None:
        try: self._ser.close()
        except Exception: pass


class DirectEsaOverEspTransport(EsaTransport):
    """Tunnels 8086 DUART traffic over ESP32 UART2 (GPIO16/17 + 3.3V MAX3232)."""
    def __init__(self, esp: EspTransport) -> None:
        self._esp, self._buf, self._q = esp, bytearray(), queue.Queue()

    def send_byte(self, ch: str) -> None:
        self._esp.send_line(f"TX {ord(ch):02X}")

    def feed_rx_hex(self, hex_str: str) -> None:
        s = hex_str.replace(" ", "").strip()
        if not s or len(s) % 2: return
        try: self._buf.extend(bytes.fromhex(s))
        except ValueError: return
        while (nl := self._buf.find(b"\n")) >= 0:
            line = bytes(self._buf[:nl]).decode("ascii", errors="replace").strip()
            del self._buf[: nl + 1]
            if line: self._q.put(line)

    def read_line(self, timeout: float = 0.05) -> Optional[str]:
        try: return self._q.get(timeout=timeout)
        except queue.Empty: return None


class DemoEsa(EsaTransport):
    """In-memory 8086 protocol simulator (speaks identical R/Y/K/W/G/H frames)."""
    def __init__(self, seed: Optional[int] = None) -> None:
        self._rng, self._q = random.Random(seed), queue.Queue()
        self.lvl, self.lives, self.pos, self.active, self.seq = 1, START_LIVES, 0, False, []

    def _emit(self, code: str, extra: str = "") -> None:
        self._q.put(f"{code}{chr(ord('A') + self.lvl - 1)}{self.lives}{extra}")

    def send_byte(self, ch: str) -> None:
        if ch == "H": self._emit("H")
        elif ch == "S":
            self.lvl, self.lives, self.pos, self.active = 1, START_LIVES, 0, True
            self.seq = [str(self._rng.randint(0, 3))]
            self._emit("R", "".join(self.seq))
        elif not self.active: return
        elif ch == "P": self._emit("Y")
        elif ch == "T" or (ch in "0123" and ch != self.seq[self.pos]):
            self.lives -= 1; self.pos = 0
            if self.lives <= 0: self.active = False; self._emit("G")
            else: self._emit("R", "".join(self.seq))
        elif ch in "0123":
            self.pos += 1
            if self.pos < self.lvl: self._emit("K")
            elif self.lvl >= MAX_LEVEL: self.active = False; self._emit("W")
            else:
                self.lvl += 1; self.pos = 0
                self.seq.append(str(self._rng.randint(0, 3)))
                self._emit("R", "".join(self.seq))

    def read_line(self, timeout: float = 0.05) -> Optional[str]:
        try: return self._q.get(timeout=timeout)
        except queue.Empty: return None


class DemoEsp(EspTransport):
    """In-memory ESP32 protocol simulator (speaks identical PONG/LED/DONE/BTN lines)."""
    def __init__(self) -> None:
        self._q: "queue.Queue[str]" = queue.Queue()
        self._tok = 0
        self._q.put("READY SIM-3.0")

    def send_line(self, line: str) -> None:
        if line == "PING": self._q.put("PONG SIM-3.0")
        elif line == "OFF": self._tok += 1
        elif line.startswith("SHOW "):
            parts = line.split()
            if len(parts) == 4:
                self._tok += 1; tok = self._tok
                on_s, gap_s, seq = int(parts[1]) / 1000.0, int(parts[2]) / 1000.0, parts[3]
                threading.Thread(target=self._play, args=(tok, on_s, gap_s, seq), daemon=True).start()

    def _play(self, tok: int, on_s: float, gap_s: float, seq: str) -> None:
        for ch in seq:
            if tok != self._tok: return
            self._q.put(f"LED {ch} 1"); time.sleep(on_s)
            if tok != self._tok: return
            self._q.put(f"LED {ch} 0"); time.sleep(gap_s)
        if tok == self._tok: self._q.put("DONE")

    def inject_press(self, color: int) -> None:
        self._q.put(f"LED {color} 1"); self._q.put(f"BTN {color}")
        threading.Timer(0.12, lambda: self._q.put(f"LED {color} 0")).start()

    def read_line(self, timeout: float = 0.05) -> Optional[str]:
        try: return self._q.get(timeout=timeout)
        except queue.Empty: return None


# --- Core Bridge State Machine (identical path for Hardware, Direct, and Demo modes)

class SimonBridge:
    def __init__(
        self, mode: str = "demo", esa: Optional[EsaTransport] = None,
        esp: Optional[EspTransport] = None, direct_tunnel: Optional[DirectEsaOverEspTransport] = None,
        speed_scale: float = 1.0, timeout_override: Optional[float] = None,
        play_ack_fallback_sec: float = 0.8, rng_seed: Optional[int] = None,
    ) -> None:
        self.mode, self._scale, self._t_override = mode, max(0.02, float(speed_scale)), timeout_override
        self._ack_fallback, self._direct = play_ack_fallback_sec, direct_tunnel
        self._demo_esp = DemoEsp() if (mode == "demo" and esp is None) else None
        self._esa = esa or (DemoEsa(rng_seed) if mode == "demo" else None)
        self._esp = esp or self._demo_esp

        self._lock, self._stop = threading.RLock(), threading.Event()
        self._threads: List[threading.Thread] = []
        self._ping_esa, self._ping_esp = threading.Event(), threading.Event()
        self.phase, self.level, self.lives, self.score = "READY", 1, START_LIVES, 0
        self.active_led: Optional[int] = None
        self.progress, self.seq_len, self.time_total = 0, 0, round_timeout_sec(1)
        self._deadline: Optional[float] = None
        self._ack_deadline: Optional[float] = None
        self._active, self._tok = False, 0
        self.esa_connected, self.esp_connected = (mode == "demo"), (mode == "demo")
        self.esp_version = "SIM-3.0" if mode == "demo" else "Waiting..."
        self.message, self.last_event, self.event_seq = "Press START to begin.", "", 0
        self._log: Deque[Dict[str, str]] = deque(maxlen=40)
        self._add_log("SYS", f"Bridge ready ({mode.upper()} mode)")

    def _add_log(self, src: str, msg: str) -> None:
        with self._lock: self._log.append({"t": time.strftime("%H:%M:%S"), "src": src, "msg": msg})

    def _ev(self, name: str) -> None:
        self.last_event, self.event_seq = name, self.event_seq + 1

    def _timeout_for(self, lvl: int) -> float:
        return float(self._t_override) if self._t_override is not None else round_timeout_sec(lvl)

    def get_state(self) -> Dict[str, Any]:
        with self._lock:
            tl = max(0.0, self._deadline - time.monotonic()) if (self.phase == "PLAY" and self._deadline) else (self.time_total if self.phase == "WATCH" else 0.0)
            return {
                "mode": self.mode, "phase": self.phase, "level": self.level, "max_level": MAX_LEVEL,
                "lives": self.lives, "max_lives": START_LIVES, "score": self.score,
                "max_score": MAX_LEVEL * POINTS_PER_LEVEL, "active_led": self.active_led,
                "progress": self.progress, "seq_len": self.seq_len, "time_left": round(tl, 2),
                "time_total": round(self.time_total, 2), "esa_connected": self.esa_connected,
                "esp_connected": self.esp_connected, "esp_version": self.esp_version,
                "message": self.message, "last_event": self.last_event, "event_seq": self.event_seq,
                "log": list(self._log),
            }

    def start_background(self) -> None:
        for fn in (self._esp_loop, self._esa_loop, self._timer_loop):
            t = threading.Thread(target=fn, daemon=True); t.start(); self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()
        if self._esp:
            try: self._esp.send_line("ARM 0"); self._esp.send_line("OFF")
            except Exception: pass
        for t in self._threads: t.join(timeout=0.5)
        if self._esa: self._esa.close()
        if self._esp: self._esp.close()

    def ping_links(self, timeout: float = 1.5) -> Dict[str, Any]:
        self._ping_esa.clear(); self._ping_esp.clear()
        if self._esp: self._add_log("PC->ESP", "PING"); self._esp.send_line("PING")
        if self._esa: self._add_log("PC->8086", "H"); self._esa.send_byte("H")
        end = time.monotonic() + timeout
        while time.monotonic() < end and not (self._ping_esa.is_set() and self._ping_esp.is_set()):
            time.sleep(0.02)
        esa_ok, esp_ok = self._ping_esa.is_set(), self._ping_esp.is_set()
        with self._lock:
            self.esa_connected, self.esp_connected = esa_ok, esp_ok
            self.message = "Both 8086 and ESP32 verified." if (esa_ok and esp_ok) else "Link check failed — verify cables."
        return {"esa_ok": esa_ok, "esp_ok": esp_ok, "state": self.get_state()}

    def start_game(self) -> Dict[str, Any]:
        with self._lock:
            self._tok += 1; self._active = False; self._deadline = self._ack_deadline = None
            self.active_led = None; self.level, self.lives, self.score = 1, START_LIVES, 0
            self.progress, self.seq_len, self.phase = 0, 1, "WATCH"
            self.time_total = self._timeout_for(1); self.message = "Starting on 8086..."
            self._ev("START")
        if self._esp: self._esp.send_line("ARM 0"); self._esp.send_line("OFF")
        if self._esa: self._add_log("PC->8086", "S"); self._esa.send_byte("S")
        return self.get_state()

    def reset_game(self) -> Dict[str, Any]:
        with self._lock:
            self._tok += 1; self._active = False; self._deadline = self._ack_deadline = None
            self.active_led = None; self.phase, self.progress, self.seq_len = "READY", 0, 0
            self.message = "Reset. Press START to play."
        if self._esp: self._esp.send_line("ARM 0"); self._esp.send_line("OFF")
        return self.get_state()

    def demo_press(self, color: int) -> Tuple[bool, str, Dict[str, Any]]:
        if self.mode != "demo" or self._demo_esp is None:
            return False, "Use physical ESP32 buttons in hardware mode.", self.get_state()
        if color not in (0, 1, 2, 3): return False, "Color must be 0..3", self.get_state()
        self._demo_esp.inject_press(color)
        return True, "OK", self.get_state()

    def _esp_loop(self) -> None:
        while not self._stop.is_set() and self._esp:
            try: line = self._esp.read_line(0.05)
            except Exception as e: self._add_log("ERR", f"ESP: {e}"); time.sleep(0.2); continue
            if line: self._on_esp(line)

    def _esa_loop(self) -> None:
        while not self._stop.is_set() and self._esa:
            try: line = self._esa.read_line(0.05)
            except Exception as e: self._add_log("ERR", f"8086: {e}"); time.sleep(0.2); continue
            if line: self._on_esa(line)

    def _timer_loop(self) -> None:
        while not self._stop.is_set():
            time.sleep(0.025)
            do_ack = do_timeout = False
            with self._lock:
                now = time.monotonic()
                if self._ack_deadline and now >= self._ack_deadline:
                    self._ack_deadline = None; do_ack = True
                elif self.phase == "PLAY" and self._deadline and now >= self._deadline:
                    self._deadline = None; self.phase = "WATCH"; self._ev("TIMEOUT")
                    self.message = "Time expired! Notifying 8086..."; do_timeout = True
            if do_ack:
                self._add_log("SYS", "Sync guard -> ARM 1"); self._enter_play()
            if do_timeout:
                if self._esp: self._esp.send_line("ARM 0")
                if self._esa: self._add_log("PC->8086", "T"); self._esa.send_byte("T")

    def _on_esp(self, line: str) -> None:
        if line.startswith("RX "):
            if self._direct: self._direct.feed_rx_hex(line[3:])
            return
        if line.startswith("LED "):
            p = line.split()
            if len(p) == 3 and p[1].isdigit():
                with self._lock:
                    idx = int(p[1])
                    self.active_led = idx if p[2] == "1" else (None if self.active_led == idx else self.active_led)
            return
        self._add_log("ESP->PC", line)
        if line.startswith(("READY ", "PONG")):
            with self._lock:
                self.esp_connected = True
                ver = line.split(" ", 1)[1].strip() if " " in line else ""
                if ver: self.esp_version = ver
            if line.startswith("PONG"): self._ping_esp.set()
        elif line == "DONE":
            with self._lock:
                if self.phase != "WATCH" or not self._active: return
                self.active_led = None; self._ack_deadline = time.monotonic() + self._ack_fallback
            if self._esa: self._add_log("PC->8086", "P"); self._esa.send_byte("P")
        elif line.startswith("BTN "):
            c = line.split()[1] if len(line.split()) == 2 else ""
            with self._lock: ok = (self.phase == "PLAY" and c in "0123")
            if ok and self._esa:
                self._add_log("PC->8086", f"{c} ({COLORS[int(c)]})"); self._esa.send_byte(c)

    def _on_esa(self, line: str) -> None:
        self._add_log("8086->PC", line)
        if len(line) < 3 or not ("A" <= line[1] <= "J") or not line[2].isdigit(): return
        code, lvl, lives, seq = line[0], ord(line[1]) - ord("A") + 1, int(line[2]), "".join(c for c in line[3:] if c in "0123")
        with self._lock: self.esa_connected = True

        if code == "H": self._ping_esa.set()
        elif code == "R" and seq:
            with self._lock:
                was_active, old_lvl, old_lives = self._active, self.level, self.lives
                self._tok += 1; tok = self._tok; self._active = True
                self._deadline = self._ack_deadline = None; self.active_led = None
                self.phase, self.level, self.lives, self.progress, self.seq_len = "WATCH", lvl, lives, 0, len(seq)
                self.time_total = self._timeout_for(lvl)
                if not was_active: fx, lead, self.score, self.message = "START", 0.30, 0, f"Level {lvl}: Watch!"
                elif lives < old_lives: fx, lead, self.message = "BAD", 0.50, f"Wrong! {lives} left — watch again."; self._ev("BAD")
                elif lvl > old_lvl: fx, lead, self.score, self.message = "OK", 0.30, (lvl - 1) * POINTS_PER_LEVEL, f"Level {lvl}: Watch!"; self._ev("LEVELUP")
                else: fx, lead, self.message = "START", 0.25, f"Level {lvl}: Watch!"
            if self._esp: self._esp.send_line("ARM 0"); self._esp.send_line(f"FX {fx}")
            threading.Timer(lead * self._scale, self._send_show, args=(tok, lvl, seq)).start()
        elif code == "Y":
            with self._lock:
                if not self._ack_deadline: return
                self._ack_deadline = None; self.level, self.lives = lvl, lives
            self._enter_play()
        elif code == "K":
            with self._lock:
                self.progress = min(self.seq_len, self.progress + 1)
                self.message = f"Matched {self.progress}/{self.seq_len}."; self._ev("OK")
        elif code in ("W", "G"):
            with self._lock:
                self._tok += 1; self._active = False; self._deadline = self._ack_deadline = None; self.active_led = None
                self.level, self.lives = (MAX_LEVEL if code == "W" else lvl), (lives if code == "W" else 0)
                if code == "W": self.score, self.progress, self.phase, self.message = MAX_LEVEL * POINTS_PER_LEVEL, self.seq_len, "WIN", "VICTORY! All 10 levels cleared!"
                else: self.phase, self.message = "GAMEOVER", f"GAME OVER at Level {lvl}."
                self._ev("WIN" if code == "W" else "LOSE")
            if self._esp: self._esp.send_line("ARM 0"); self._esp.send_line("FX WIN" if code == "W" else "FX LOSE")

    def _send_show(self, tok: int, lvl: int, seq: str) -> None:
        with self._lock:
            if self._stop.is_set() or tok != self._tok or self.phase != "WATCH": return
        on_ms, gap_ms = playback_timing_ms(lvl, self._scale)
        cmd = f"SHOW {on_ms} {gap_ms} {seq}"
        if self._esp: self._add_log("PC->ESP", cmd); self._esp.send_line(cmd)

    def _enter_play(self) -> None:
        with self._lock:
            if not self._active: return
            self.phase, self.time_total = "PLAY", self._timeout_for(self.level)
            self._deadline = time.monotonic() + self.time_total
            self.message = f"YOUR TURN! Enter {self.seq_len} color(s)."
        if self._esp: self._add_log("PC->ESP", "ARM 1"); self._esp.send_line("ARM 1")


# --- Local HTTP Server & CLI

def make_http_server(bridge: SimonBridge, host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    html_file = Path(__file__).resolve().parent / "index.html"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_: Any) -> None: pass
        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code); self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def _json(self, code: int, obj: Any) -> None:
            self._send(code, json.dumps(obj).encode(), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            p = self.path.split("?", 1)[0]
            if p in ("/", "/index.html"): self._send(200, html_file.read_bytes(), "text/html; charset=utf-8")
            elif p == "/state": self._json(200, bridge.get_state())
            else: self._json(404, {"error": "not found"})

        def do_POST(self) -> None:
            p = self.path.split("?", 1)[0]
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0") or 0))
            body = json.loads(raw.decode()) if raw.strip() else {}
            if p == "/start": self._json(200, {"ok": True, "state": bridge.start_game()})
            elif p == "/reset": self._json(200, {"ok": True, "state": bridge.reset_game()})
            elif p == "/ping": self._json(200, bridge.ping_links())
            elif p == "/press":
                c = body.get("color")
                if not isinstance(c, int): self._json(400, {"ok": False}); return
                ok, msg, st = bridge.demo_press(c)
                self._json(200 if ok else HTTPStatus.CONFLICT, {"ok": ok, "message": msg, "state": st})
            else: self._json(404, {"error": "not found"})

    class Server(ThreadingHTTPServer): allow_reuse_address = True
    return Server((host, port), Handler)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Simon Says Bridge & Web UI")
    ap.add_argument("--esa"); ap.add_argument("--esp")
    ap.add_argument("--direct", action="store_true"); ap.add_argument("--demo", action="store_true")
    ap.add_argument("--esa-baud", type=int, default=9600); ap.add_argument("--esp-baud", type=int, default=115200)
    ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--list-ports", action="store_true"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)

    if a.list_ports:
        if serial is None: print("Run: python -m pip install pyserial")
        else:
            for p in serial.tools.list_ports.comports(): print(f"{p.device:30s} {p.description}")
        return 0

    esa = esp = tunnel = None
    if a.demo: mode = "demo"
    elif a.direct and a.esp:
        mode = "direct"; esp = LineSerial(a.esp, a.esp_baud, 1)
        tunnel = DirectEsaOverEspTransport(esp); esa = tunnel
    elif a.esa and a.esp:
        mode = "hardware"; esa, esp = LineSerial(a.esa, a.esa_baud, 2), LineSerial(a.esp, a.esp_baud, 1)
    else:
        print("Use --esa PORT --esp PORT, --esp PORT --direct, or --demo", file=sys.stderr); return 2

    bridge = SimonBridge(mode, esa, esp, tunnel); bridge.start_background()
    if mode != "demo":
        time.sleep(0.35); r = bridge.ping_links()
        print(f"[CHECK] 8086={'OK' if r['esa_ok'] else 'FAIL'} ESP32={'OK' if r['esp_ok'] else 'FAIL'}")
        if a.check: bridge.stop(); return 0 if (r["esa_ok"] and r["esp_ok"]) else 1
    elif a.check: bridge.stop(); return 0

    srv = make_http_server(bridge, a.host, a.port)
    print(f"Simon Says ({mode.upper()}) -> http://{a.host}:{a.port}")
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally: srv.server_close(); bridge.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
