"""Quick baseline check of the ORIGINAL V2 assembly inside the emulator."""
import sys, time, os
sys.path.insert(0, os.path.dirname(__file__))
from emu8086 import Emu8086Stream

BIN = os.path.join(os.path.dirname(__file__), "..", "reference", "simon_original.bin")

def drain(emu, quiet=0.4):
    out = bytearray()
    last = time.time()
    while time.time() - last < quiet:
        b = emu.read(1, 0.05)
        if b:
            out += b
            last = time.time()
    return bytes(out)

emu = Emu8086Stream(BIN)
time.sleep(0.5)
print("boot LCD (after 0.5 s):", emu.lcd.lines(), "writes:", emu.lcd.writes)
t0 = time.time()
emu.write(b"S")
reply = drain(emu, 1.0)
print("S ->", reply, "in %.2fs" % (time.time() - t0))
print("LCD:", emu.lcd.lines())
emu.write(b"P"); time.sleep(1.5)
print("P -> (no reply)", drain(emu, 0.3), "LCD:", emu.lcd.lines())
seq = reply.strip()[3:3 + 1]
emu.write(seq)
print("correct digit ->", drain(emu, 1.0))
emu.write(b"H")
print("H ->", drain(emu, 0.5))
emu.close()
