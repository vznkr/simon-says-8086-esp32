"""
Automated tests of firmware_8086/simon.asm running in the Unicorn 8086 emulator.
Run:  python tests/test_asm_emulator.py
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from emu8086 import Emu8086Stream

ROOT = os.path.join(os.path.dirname(__file__), "..")
ASM = os.path.join(ROOT, "firmware_8086", "simon.asm")
BIN = os.path.join(ROOT, "firmware_8086", "simon.bin")
NASM = os.path.join(ROOT, "tools", "nasm-2.16.03", "nasm.exe")


def assemble():
    exe = NASM if os.path.exists(NASM) else "nasm"
    subprocess.check_call([exe, "-f", "bin", ASM, "-o", BIN])


def read_line(emu, timeout=3.0):
    buf = bytearray()
    end = time.time() + timeout
    while time.time() < end:
        b = emu.read(1, 0.05)
        if b:
            buf += b
            if buf.endswith(b"\r\n"):
                return bytes(buf[:-2]).decode()
    raise AssertionError("timeout waiting for a line, got %r" % bytes(buf))


def wait_lcd(emu, line_no, text, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if emu.lcd.lines()[line_no] == text:
            time.sleep(0.05)
            return
        time.sleep(0.02)
    raise AssertionError("LCD line %d is %r, expected %r" % (line_no + 1, emu.lcd.lines()[line_no], text))


def settle(emu):
    """wait until the 8086 has finished redrawing the LCD (LCD write counter stable)"""
    last = -1
    while last != emu.lcd.writes:
        last = emu.lcd.writes
        time.sleep(0.15)


def fresh():
    emu = Emu8086Stream(BIN)
    settle(emu)
    return emu


def test_boot_lcd():
    emu = fresh()
    assert emu.lcd.lines() == ["SIMON SAYS - 8086", "PRESS START", "LEVEL: 1", "LIVES: 3"], emu.lcd.lines()
    emu.close()


def test_hello_and_ignored_when_idle():
    emu = fresh()
    emu.write(b"H")
    assert read_line(emu) == "HA3"
    emu.write(b"P0T123")                 # all ignored while no game is active
    time.sleep(0.4)
    assert emu.read(10, 0.2) == b""
    emu.close()


def test_start_round_reply_and_lcd():
    emu = fresh()
    emu.write(b"S")
    msg = read_line(emu)
    assert len(msg) == 4 and msg[:3] == "RA3" and msg[3] in "0123", msg
    settle(emu)
    assert emu.lcd.lines() == ["SIMON SAYS - 8086", "WATCH COLORS", "LEVEL: 1", "LIVES: 3"], emu.lcd.lines()
    emu.write(b"P")
    assert read_line(emu) == "YA3"
    settle(emu)
    assert emu.lcd.lines()[1] == "YOUR TURN"
    emu.close()


def test_level_progress_and_sequence_growth():
    emu = fresh()
    emu.write(b"S")
    seq = read_line(emu)[3:]
    for level in range(1, 10):
        emu.write(b"P")
        assert read_line(emu) == "Y%s3" % chr(ord("A") + level - 1)
        for i, digit in enumerate(seq):
            emu.write(digit.encode())
            reply = read_line(emu)
            if i < len(seq) - 1:
                assert reply == "K%s3" % chr(ord("A") + level - 1), reply
        assert reply.startswith("R%s3" % chr(ord("A") + level)), reply
        new_seq = reply[3:]
        assert len(new_seq) == level + 1 and new_seq[:level] == seq, (seq, new_seq)
        seq = new_seq
    emu.close()


def test_wrong_answer_costs_life_and_replays_same_sequence():
    emu = fresh()
    emu.write(b"S")
    first = read_line(emu)
    seq = first[3:]
    emu.write(b"P"); read_line(emu)
    wrong = str((int(seq[0]) + 1) % 4)
    emu.write(wrong.encode())
    again = read_line(emu)
    assert again == "RA2" + seq, again
    settle(emu)
    assert emu.lcd.lines()[3] == "LIVES: 2"
    emu.close()


def test_timeout_and_game_over():
    emu = fresh()
    emu.write(b"S")
    seq = read_line(emu)[3:]
    emu.write(b"T")
    assert read_line(emu) == "RA2" + seq
    emu.write(b"T")
    assert read_line(emu) == "RA1" + seq
    emu.write(b"T")
    assert read_line(emu) == "GA0"
    settle(emu)
    assert emu.lcd.lines() == ["SIMON SAYS - 8086", "GAME OVER", "LEVEL: 1", "LIVES: 0"], emu.lcd.lines()
    emu.write(b"0123PT")                 # ignored after game over
    time.sleep(0.4)
    assert emu.read(10, 0.2) == b""
    emu.write(b"S")                      # a new game works afterwards
    assert read_line(emu).startswith("RA3")
    emu.close()


def test_full_win_ten_levels():
    emu = fresh()
    emu.write(b"S")
    seq = read_line(emu)[3:]
    for level in range(1, 11):
        for i, digit in enumerate(seq):
            emu.write(digit.encode())
            reply = read_line(emu)
        if level < 10:
            seq = reply[3:]
    assert reply == "WJ3", reply
    settle(emu)
    assert emu.lcd.lines() == ["SIMON SAYS - 8086", "YOU WIN!", "LEVEL: 10", "LIVES: 3"], emu.lcd.lines()
    emu.close()


def test_all_four_colours_are_generated():
    emu = fresh()
    seen = set()
    for _ in range(12):
        emu.write(b"S")
        seen.update(read_line(emu)[3:])
        time.sleep(0.05)
    assert seen == set("0123"), seen
    emu.close()


def test_restart_during_game():
    emu = fresh()
    emu.write(b"S"); read_line(emu)
    emu.write(b"T"); read_line(emu)
    emu.write(b"S")
    assert read_line(emu).startswith("RA3")
    emu.close()


if __name__ == "__main__":
    assemble()
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        t0 = time.time()
        try:
            fn()
            print("PASS  %-55s %.1fs" % (name, time.time() - t0))
        except Exception as exc:          # noqa
            failed += 1
            print("FAIL  %-55s %s" % (name, exc))
    print("\n%d/%d passed" % (len(tests) - failed, len(tests)))
    sys.exit(1 if failed else 0)
