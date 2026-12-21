"""
emu8086.py - run the real 8086 flat binary inside a Unicorn CPU emulator.

It emulates only what simon.asm touches:
  * DUART channel A  (status 0FFA2h, data 0FFA6h)  -> exposed as a byte "stream"
  * 8255 + HD44780 LCD (0FFD8h / 0FFDCh / 0FFDEh)  -> exposed as 4 text lines

The object offers the same read()/write()/close() interface as a serial port, so the
bridge software can be connected to it exactly as if it were the ESA 86/88-3.
"""
import queue
import threading
import time

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INSN
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_CS, UC_X86_REG_DS,
                               UC_X86_REG_ES, UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_DX,
                               UC_X86_REG_AL, UC_X86_REG_EAX)

DUART_SR, DUART_DATA = 0xFFA2, 0xFFA6
PPI_A, PPI_C, PPI_CTL = 0xFFD8, 0xFFDC, 0xFFDE


class VirtualLcd:
    """Very small HD44780 model (20x4, DDRAM line starts 00/40/14/54)."""
    LINE_START = (0x00, 0x40, 0x14, 0x54)

    def __init__(self, cols=20, rows=4):
        self.cols, self.rows = cols, rows
        self.clear()
        self.writes = 0

    def clear(self):
        self.ddram = {}
        self.addr = 0

    def command(self, value):
        if value == 0x01:
            self.clear()
        elif value & 0x80:
            self.addr = value & 0x7F

    def data(self, value):
        self.ddram[self.addr] = chr(value)
        self.addr += 1
        self.writes += 1

    def lines(self):
        out = []
        for r in range(self.rows):
            base = self.LINE_START[r]
            out.append("".join(self.ddram.get(base + c, " ") for c in range(self.cols)).rstrip())
        return out


class Emu8086Stream:
    def __init__(self, binfile, org=0x2500):
        self.org = org
        self.rx = queue.Queue()          # bytes the PC sends  -> 8086
        self.tx = queue.Queue()          # bytes the 8086 sends -> PC
        self.tx_log = bytearray()
        self.lcd = VirtualLcd()
        self.port_a = 0
        self.insn_in = 0
        self._stop = False
        self.uc = Uc(UC_ARCH_X86, UC_MODE_16)
        self.uc.mem_map(0, 0x10000)
        with open(binfile, "rb") as f:
            self.uc.mem_write(org, f.read())
        for reg in (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
            self.uc.reg_write(reg, 0)
        self.uc.reg_write(UC_X86_REG_SP, 0xF000)
        self.uc.hook_add(UC_HOOK_INSN, self._hook_in, None, 1, 0, UC_X86_INS_IN)
        self.uc.hook_add(UC_HOOK_INSN, self._hook_out, None, 1, 0, UC_X86_INS_OUT)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    # ----------------------------------------------------------------- CPU thread
    def _run(self):
        try:
            self.uc.emu_start(self.org, 0xFFFF)
        except Exception as exc:                      # pragma: no cover
            self.error = exc

    def _hook_in(self, uc, port, size, user):
        self.insn_in += 1
        if self._stop:
            uc.emu_stop()
            return 0
        if port == DUART_SR:
            status = 0x04                              # TxRDY always ready
            if not self.rx.empty():
                status |= 0x01                         # RxRDY
            else:
                time.sleep(0.0003)                     # idle polling: do not burn the host CPU
            return status
        if port == DUART_DATA:
            try:
                return self.rx.get_nowait()
            except queue.Empty:
                return 0
        return 0

    def _hook_out(self, uc, port, size, value, user):
        if port == DUART_DATA:
            self.tx.put(value & 0xFF)
            self.tx_log.append(value & 0xFF)
        elif port == PPI_A:
            self.port_a = value & 0xFF
        elif port == PPI_C:
            if value == 0x06:                          # command strobe sequence 06h/08h/00h
                self.lcd.command(self.port_a)
            elif value == 0xF4:                        # data strobe sequence F4h/F2h/FAh/F2h
                self.lcd.data(self.port_a)

    # ----------------------------------------------------------------- stream API
    def write(self, data):
        for b in data:
            self.rx.put(b)
        return len(data)

    def read(self, size=1, timeout=0.05):
        out = bytearray()
        deadline = time.time() + timeout
        while len(out) < size:
            remaining = deadline - time.time()
            if remaining <= 0 and out:
                break
            try:
                out.append(self.tx.get(timeout=max(remaining, 0.001)))
            except queue.Empty:
                break
        return bytes(out)

    def close(self):
        self._stop = True
        self.thread.join(timeout=1)
