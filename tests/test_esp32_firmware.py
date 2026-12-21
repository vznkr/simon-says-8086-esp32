"""
Tests of firmware_esp32/simon_esp32/simon_esp32.ino (compiled for the PC with a tiny Arduino mock).
Run:  python tests/test_esp32_firmware.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from esp32_proc import Esp32Process

LEDS = {0: 25, 1: 26, 2: 27, 3: 14}


def lines(esp, duration=0.5):
    """collect text lines printed by the sketch for `duration` seconds"""
    out, buf = [], bytearray()
    end = time.time() + duration
    while time.time() < end:
        b = esp.read(1, 0.02)
        if b:
            if b == b"\n":
                out.append(buf.decode())
                buf = bytearray()
            else:
                buf += b
    return out


def wait_for(esp, prefix, timeout=3.0):
    got, buf = [], bytearray()
    end = time.time() + timeout
    while time.time() < end:
        b = esp.read(1, 0.02)
        if not b:
            continue
        if b == b"\n":
            got.append(buf.decode())
            if got[-1].startswith(prefix):
                return got
            buf = bytearray()
        else:
            buf += b
    raise AssertionError("did not see %r, got %r" % (prefix, got))


def send(esp, text):
    esp.write((text + "\n").encode())


def test_boot_and_ping(core):
    esp = Esp32Process(core)
    got = lines(esp, 0.4)
    assert got[0] == "READY 3.0", got
    send(esp, "PING")
    assert wait_for(esp, "PONG")[-1] == "PONG 3.0"
    send(esp, "FOO")
    assert wait_for(esp, "ERR")[-1].startswith("ERR")
    esp.close()


def test_show_sequence(core):
    esp = Esp32Process(core)
    lines(esp, 0.8)                                   # let the power-on chirp finish
    esp.events.clear()
    send(esp, "SHOW 60 40 0132")
    got = wait_for(esp, "DONE", 4)
    seq = [(l.split()[1], l.split()[2]) for l in got if l.startswith("LED")]
    assert seq == [("0", "1"), ("0", "0"), ("1", "1"), ("1", "0"),
                   ("3", "1"), ("3", "0"), ("2", "1"), ("2", "0")], seq
    freqs = [int(e[1].split()[1]) for e in esp.events if e[1].startswith("#BUZ") and "OFF" not in e[1]]
    assert freqs == [440, 523, 784, 659], freqs
    assert all(v == 0 for v in esp.led_pins().values()), esp.led_pins()
    esp.close()


def test_buttons_armed_and_debounced(core):
    esp = Esp32Process(core)
    lines(esp, 0.8)
    esp.press(1)                                       # not armed -> ignored
    assert [l for l in lines(esp, 0.3) if l.startswith("BTN")] == []
    send(esp, "ARM 1")
    time.sleep(0.05)
    esp.press(2, 0.15)
    got = lines(esp, 0.4)
    assert "BTN 2" in got and "LED 2 1" in got and "LED 2 0" in got, got
    assert got.index("BTN 2") < got.index("LED 2 1") < got.index("LED 2 0")
    # contact bounce shorter than the 30 ms debounce time must not produce an event
    esp.write(b"#BTN 3 1\n"); time.sleep(0.01); esp.write(b"#BTN 3 0\n")
    assert [l for l in lines(esp, 0.3) if l.startswith("BTN")] == []
    # all four buttons
    for i in range(4):
        esp.press(i, 0.12)
    got = [l for l in lines(esp, 0.5) if l.startswith("BTN")]
    assert got == ["BTN 0", "BTN 1", "BTN 2", "BTN 3"], got
    send(esp, "ARM 0")
    esp.press(0)
    assert [l for l in lines(esp, 0.3) if l.startswith("BTN")] == []
    esp.close()


def test_effects_and_off(core):
    esp = Esp32Process(core)
    lines(esp, 0.8)
    for name, first, count in (("OK", 523, 3), ("BAD", 233, 2), ("WIN", 523, 4), ("LOSE", 392, 4), ("START", 440, 2)):
        esp.events.clear()
        send(esp, "FX " + name)
        time.sleep(1.8)
        freqs = [int(e[1].split()[1]) for e in esp.events if e[1].startswith("#BUZ") and "OFF" not in e[1]]
        assert len(freqs) == count and freqs[0] == first, (name, freqs)
        assert all(v == 0 for v in esp.led_pins().values()), (name, esp.led_pins())
    send(esp, "FX NOPE")
    assert wait_for(esp, "ERR")[-1].startswith("ERR")
    send(esp, "SHOW 400 400 0123")
    time.sleep(0.6)
    send(esp, "OFF")
    time.sleep(0.2)
    assert all(v == 0 for v in esp.led_pins().values())
    assert [l for l in lines(esp, 1.0) if l == "DONE"] == []
    esp.close()


def test_uart2_tunnel(core):
    esp = Esp32Process(core)
    lines(esp, 0.5)
    send(esp, "TX 53 48")                              # 'S','H' towards the trainer
    time.sleep(0.3)
    sent = [e[1] for e in esp.events if e[1].startswith("#U2TX")]
    assert sent == ["#U2TX 53", "#U2TX 48"], sent
    esp.write(b"#U2 524133300D0A\n")                   # trainer answers "RA30\r\n"
    got = wait_for(esp, "RX", 2)[-1]
    assert got == "RX 524133300D0A", got
    esp.close()


def test_bad_show_arguments(core):
    esp = Esp32Process(core)
    lines(esp, 0.5)
    for bad in ("SHOW", "SHOW 0 10 01", "SHOW abc", "SHOW 10"):
        send(esp, bad)
        assert wait_for(esp, "ERR")[-1] == "ERR bad SHOW", bad
    esp.close()


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for core in (3, 2):
        for name, fn in tests:
            t0 = time.time()
            try:
                fn(core)
                print("PASS  core%d  %-40s %.1fs" % (core, name, time.time() - t0))
            except Exception as exc:                      # noqa
                failed += 1
                print("FAIL  core%d  %-40s %s" % (core, name, exc))
    print("\n%d/%d passed" % (len(tests) * 2 - failed, len(tests) * 2))
    sys.exit(1 if failed else 0)
