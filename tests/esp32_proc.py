"""
esp32_proc.py - runs the REAL simon_esp32.ino (compiled on the PC with tests/mock_arduino)
as a child process and exposes it with the same read()/write() "stream" interface as a
serial port.  Optionally the sketch's UART2 is wired to another stream (the emulated 8086),
which reproduces the physical "Direct mode" connection ESA <-> MAX3232 <-> ESP32.
"""
import os
import queue
import subprocess
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = {3: os.path.join(HERE, "mock_arduino", "fw_v3.exe"), 2: os.path.join(HERE, "mock_arduino", "fw_v2.exe")}


def exe_path(core=3):
    p = EXE[core]
    if os.name != "nt":
        p = p[:-4]
    return p


class Esp32Process:
    def __init__(self, core=3, esa=None):
        self.proc = subprocess.Popen([exe_path(core)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     bufsize=0)
        self.usb = queue.Queue()              # bytes the sketch printed on USB serial
        self.events = []                      # (time, text) for #PIN / #BUZ trace lines
        self.pin_state = {}
        self.esa = esa
        self._closed = False
        self._t0 = time.time()
        threading.Thread(target=self._read_stdout, daemon=True).start()
        if esa is not None:
            threading.Thread(target=self._pump_esa_to_uart2, daemon=True).start()

    # --------------------------------------------------------------- background threads
    def _read_stdout(self):
        buf = b""
        while True:
            chunk = self.proc.stdout.read(1)
            if not chunk:
                return
            buf += chunk
            if chunk != b"\n":
                continue
            line, buf = buf.rstrip(b"\r\n"), b""
            if line.startswith(b"#U2TX"):
                self.events.append((time.time() - self._t0, line.decode()))
                if self.esa is not None:
                    self.esa.write(bytes([int(line.split()[1], 16)]))
            elif line.startswith(b"#"):
                text = line.decode()
                self.events.append((time.time() - self._t0, text))
                if text.startswith("#PIN"):
                    _, pin, val = text.split()
                    self.pin_state[int(pin)] = int(val)
            else:
                for b in line + b"\n":
                    self.usb.put(b)

    def _pump_esa_to_uart2(self):
        while not self._closed:
            data = self.esa.read(16, 0.05)
            if data:
                self._send_raw(("#U2 " + data.hex() + "\n").encode())

    def _send_raw(self, data):
        try:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
        except (OSError, ValueError):
            pass

    # --------------------------------------------------------------- stream API
    def write(self, data):
        self._send_raw(data)
        return len(data)

    def read(self, size=1, timeout=0.05):
        out = bytearray()
        end = time.time() + timeout
        while len(out) < size:
            try:
                out.append(self.usb.get(timeout=max(end - time.time(), 0.001)))
            except queue.Empty:
                break
            if time.time() > end and out:
                break
        return bytes(out)

    def close(self):
        self._closed = True
        self._send_raw(b"#QUIT\n")
        try:
            self.proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.proc.kill()

    # --------------------------------------------------------------- test helpers
    def press(self, i, hold=0.12):
        self._send_raw(("#BTN %d 1\n" % i).encode())
        time.sleep(hold)
        self._send_raw(("#BTN %d 0\n" % i).encode())

    def led_pins(self):
        return {p: v for p, v in self.pin_state.items() if p in (25, 26, 27, 14)}
