#!/usr/bin/env python3
"""
End-to-end integration tests for Simon Says V3:
  Real 8086 binary (Unicorn 16-bit CPU)
  + Real ESP32 firmware (compiled C++ host harness)
  + Real Python bridge (bridge/bridge.py)
  + Real HTTP API & offline index.html check
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any, Dict, Optional, Tuple
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "bridge"))

from emu8086 import Emu8086Stream
from esp32_proc import Esp32Process
from bridge import (
    DirectEsaOverEspTransport,
    EsaTransport,
    EspTransport,
    SimonBridge,
    make_http_server,
)

BIN_V3 = ROOT / "firmware_8086" / "simon.bin"
BIN_V2 = ROOT / "reference" / "simon_original.bin"


class StreamEsaTransport(EsaTransport):
    def __init__(self, stream: Emu8086Stream) -> None:
        self._s = stream
        self._buf = bytearray()

    def send_byte(self, ch: str) -> None:
        self._s.write(ch.encode("ascii")[:1])

    def read_line(self, timeout: float = 0.05) -> Optional[str]:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            nl = self._buf.find(b"\n")
            if nl >= 0:
                raw = bytes(self._buf[:nl])
                del self._buf[: nl + 1]
                return raw.decode("ascii", errors="replace").strip()
            b = self._s.read(1, timeout=0.01)
            if b:
                self._buf.extend(b)
        return None

    def close(self) -> None:
        self._s.close()


class StreamEspTransport(EspTransport):
    def __init__(self, proc: Esp32Process) -> None:
        self._p = proc
        self._buf = bytearray()

    def send_line(self, line: str) -> None:
        self._p.write((line.rstrip("\r\n") + "\n").encode("ascii"))

    def read_line(self, timeout: float = 0.05) -> Optional[str]:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            nl = self._buf.find(b"\n")
            if nl >= 0:
                raw = bytes(self._buf[:nl])
                del self._buf[: nl + 1]
                return raw.decode("ascii", errors="replace").strip()
            b = self._p.read(1, timeout=0.01)
            if b:
                self._buf.extend(b)
        return None

    def close(self) -> None:
        self._p.close()


def http_req(
    base_url: str, method: str, path: str, body: Optional[Dict[str, Any]] = None
) -> Tuple[int, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(
        base_url + path, data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            if "application/json" in ctype:
                return resp.status, json.loads(raw.decode("utf-8"))
            return resp.status, raw.decode("utf-8")
    except urllib.error.HTTPError as err:
        raw = err.read()
        try:
            return err.code, json.loads(raw.decode("utf-8"))
        except Exception:
            return err.code, raw.decode("utf-8", errors="replace")


def wait_for_state(
    base_url: str, predicate, timeout: float = 8.0, label: str = "state"
) -> Dict[str, Any]:
    end = time.monotonic() + timeout
    last: Dict[str, Any] = {}
    while time.monotonic() < end:
        code, st = http_req(base_url, "GET", "/state")
        assert code == 200
        last = st
        if predicate(st):
            return st
        time.sleep(0.03)
    raise AssertionError(
        f"Timed out waiting for {label}. Last state: "
        f"phase={last.get('phase')} level={last.get('level')} "
        f"lives={last.get('lives')} score={last.get('score')} "
        f"progress={last.get('progress')} msg={last.get('message')}"
    )


def latest_round_seq(state: Dict[str, Any]) -> str:
    for entry in reversed(state["log"]):
        if entry["src"] in ("8086->PC", "SIM-8086"):
            msg = entry["msg"]
            if len(msg) >= 4 and msg[0] == "R":
                return msg[3:]
    raise AssertionError(f"No round R-message found in log: {state['log']}")


def start_stack(
    bridge: SimonBridge,
) -> Tuple[Any, str, threading.Thread]:
    bridge.start_background()
    server = make_http_server(bridge, host="127.0.0.1", port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, f"http://127.0.0.1:{port}", t


def stop_stack(server: Any, bridge: SimonBridge) -> None:
    server.shutdown()
    server.server_close()
    bridge.stop()


def press_sequence(
    esp: Esp32Process, base_url: str, seq: str, expect_final_phase: Optional[str] = None
) -> None:
    for idx, ch in enumerate(seq):
        color = int(ch)
        esp.press(color, hold=0.055)
        time.sleep(0.045)
        if idx < len(seq) - 1:
            wait_for_state(
                base_url,
                lambda s, target=idx + 1: s["progress"] >= target,
                timeout=3.0,
                label=f"progress {idx + 1}/{len(seq)}",
            )


def test_1_pc_bridge_full_10_level_victory() -> None:
    emu = Emu8086Stream(str(BIN_V3))
    esp = Esp32Process(core=3)
    bridge = SimonBridge(
        mode="hardware",
        esa=StreamEsaTransport(emu),
        esp=StreamEspTransport(esp),
        speed_scale=0.06,
    )
    server, url, _ = start_stack(bridge)
    try:
        time.sleep(0.25)
        code, ping = http_req(url, "POST", "/ping")
        assert code == 200 and ping["esa_ok"] and ping["esp_ok"], f"Ping failed: {ping}"

        code, res = http_req(url, "POST", "/start")
        assert code == 200 and res["ok"]

        for expected_lvl in range(1, 11):
            st = wait_for_state(
                url,
                lambda s, lvl=expected_lvl: s["phase"] == "PLAY" and s["level"] == lvl,
                timeout=6.0,
                label=f"PLAY level {expected_lvl}",
            )
            assert st["lives"] == 3
            assert st["score"] == (expected_lvl - 1) * 100
            assert st["seq_len"] == expected_lvl
            seq = latest_round_seq(st)
            assert len(seq) == expected_lvl, f"Expected len {expected_lvl}, got {seq}"

            # Verify 8086 LCD updated to YOUR TURN
            lcd = emu.lcd.lines()
            assert lcd[1] == "YOUR TURN", f"Unexpected LCD row 1: {lcd}"
            assert lcd[2] == f"LEVEL: {expected_lvl}", f"Unexpected LCD row 2: {lcd}"

            press_sequence(esp, url, seq)

        st_win = wait_for_state(
            url, lambda s: s["phase"] == "WIN", timeout=5.0, label="WIN"
        )
        assert st_win["score"] == 1000
        assert st_win["lives"] == 3
        assert st_win["level"] == 10
        time.sleep(0.15)
        lcd = emu.lcd.lines()
        assert lcd[0] == "SIMON SAYS - 8086", lcd
        assert lcd[1] == "YOU WIN!", lcd
        assert lcd[2] == "LEVEL: 10", lcd
        assert lcd[3] == "LIVES: 3", lcd

        # Verify ESP32 physically toggled LEDs & buzzer during gameplay
        pin_events = [e for _, e in esp.events if e.startswith("#PIN")]
        buz_events = [e for _, e in esp.events if e.startswith("#BUZ")]
        assert len(pin_events) > 50, f"Too few LED pin events: {len(pin_events)}"
        assert len(buz_events) > 10, f"Too few buzzer events: {len(buz_events)}"
    finally:
        stop_stack(server, bridge)


def test_2_wrong_button_timeout_and_gameover() -> None:
    emu = Emu8086Stream(str(BIN_V3))
    esp = Esp32Process(core=3)
    bridge = SimonBridge(
        mode="hardware",
        esa=StreamEsaTransport(emu),
        esp=StreamEspTransport(esp),
        speed_scale=0.06,
        timeout_override=0.55,
    )
    server, url, _ = start_stack(bridge)
    try:
        time.sleep(0.25)
        http_req(url, "POST", "/start")
        st1 = wait_for_state(
            url, lambda s: s["phase"] == "PLAY" and s["lives"] == 3, label="L1 3 lives"
        )
        seq = latest_round_seq(st1)
        wrong_color = (int(seq[0]) + 1) % 4

        # Strike 1: Wrong button
        esp.press(wrong_color, hold=0.055)
        st2 = wait_for_state(
            url, lambda s: s["phase"] == "PLAY" and s["lives"] == 2, label="L1 2 lives"
        )
        assert latest_round_seq(st2) == seq, "Sequence should stay identical on retry"

        # Strike 2: Let timer expire naturally -> sends 'T'
        st3 = wait_for_state(
            url, lambda s: s["phase"] == "PLAY" and s["lives"] == 1, timeout=4.0, label="L1 1 life"
        )
        assert latest_round_seq(st3) == seq

        # Strike 3: Wrong button -> GAMEOVER
        esp.press(wrong_color, hold=0.055)
        st_over = wait_for_state(
            url, lambda s: s["phase"] == "GAMEOVER", timeout=4.0, label="GAMEOVER"
        )
        assert st_over["lives"] == 0
        time.sleep(0.15)
        lcd = emu.lcd.lines()
        assert lcd[1] == "GAME OVER", lcd
        assert lcd[3] == "LIVES: 0", lcd

        # Restart cleanly from GAMEOVER
        http_req(url, "POST", "/start")
        st_new = wait_for_state(
            url,
            lambda s: s["phase"] == "PLAY" and s["lives"] == 3 and s["level"] == 1,
            timeout=4.0,
            label="clean restart",
        )
        assert st_new["score"] == 0
    finally:
        stop_stack(server, bridge)


def test_3_direct_max3232_mode() -> None:
    emu = Emu8086Stream(str(BIN_V3))
    esp = Esp32Process(core=3, esa=emu)
    esp_t = StreamEspTransport(esp)
    tunnel = DirectEsaOverEspTransport(esp_t)
    bridge = SimonBridge(
        mode="direct",
        esa=tunnel,
        esp=esp_t,
        direct_tunnel=tunnel,
        speed_scale=0.06,
    )
    server, url, _ = start_stack(bridge)
    try:
        time.sleep(0.25)
        code, ping = http_req(url, "POST", "/ping")
        assert code == 200 and ping["esa_ok"] and ping["esp_ok"], f"Direct ping failed: {ping}"

        # Web /press must be rejected in direct hardware mode
        code_p, _ = http_req(url, "POST", "/press", {"color": 0})
        assert code_p == 409, f"Expected 409 in direct mode, got {code_p}"

        http_req(url, "POST", "/start")
        for lvl in (1, 2):
            st = wait_for_state(
                url,
                lambda s, target=lvl: s["phase"] == "PLAY" and s["level"] == target,
                timeout=6.0,
                label=f"direct PLAY L{lvl}",
            )
            press_sequence(esp, url, latest_round_seq(st))

        st3 = wait_for_state(
            url,
            lambda s: s["phase"] == "PLAY" and s["level"] == 3,
            timeout=6.0,
            label="direct PLAY L3",
        )
        assert st3["score"] == 200
        assert emu.lcd.lines()[2] == "LEVEL: 3"
    finally:
        stop_stack(server, bridge)
        emu.close()


def test_4_demo_mode_http_and_offline_html() -> None:
    bridge = SimonBridge(mode="demo", speed_scale=0.05, rng_seed=42)
    server, url, _ = start_stack(bridge)
    try:
        code, html = http_req(url, "GET", "/")
        assert code == 200
        assert "SIMON SAYS" in html
        assert "GPIO 25" in html
        assert not re.search(r"<(script|link)[^>]+https?://", html, re.I), (
            "index.html must be 100% offline with zero external CDN scripts/styles"
        )

        code, res = http_req(url, "POST", "/start")
        assert code == 200 and res["ok"]

        for lvl in (1, 2):
            st = wait_for_state(
                url,
                lambda s, target=lvl: s["phase"] == "PLAY" and s["level"] == target,
                timeout=4.0,
                label=f"demo PLAY L{lvl}",
            )
            seq = latest_round_seq(st)
            for ch in seq:
                c_code, p_res = http_req(url, "POST", "/press", {"color": int(ch)})
                assert c_code == 200 and p_res["ok"]

        st3 = wait_for_state(
            url,
            lambda s: s["phase"] == "PLAY" and s["level"] == 3,
            timeout=4.0,
            label="demo PLAY L3",
        )
        assert st3["score"] == 200

        code, r_res = http_req(url, "POST", "/reset")
        assert code == 200 and r_res["state"]["phase"] == "READY"
    finally:
        stop_stack(server, bridge)


def test_5_v2_backward_compat_fallback() -> None:
    emu = Emu8086Stream(str(BIN_V2))
    esp = Esp32Process(core=3)
    bridge = SimonBridge(
        mode="hardware",
        esa=StreamEsaTransport(emu),
        esp=StreamEspTransport(esp),
        speed_scale=0.06,
        play_ack_fallback_sec=0.25,
    )
    server, url, _ = start_stack(bridge)
    try:
        time.sleep(0.25)
        http_req(url, "POST", "/start")
        st1 = wait_for_state(
            url,
            lambda s: s["phase"] == "PLAY" and s["level"] == 1,
            timeout=6.0,
            label="V2 compat PLAY L1",
        )
        seq = latest_round_seq(st1)
        press_sequence(esp, url, seq)
        st2 = wait_for_state(
            url,
            lambda s: s["phase"] == "PLAY" and s["level"] == 2,
            timeout=6.0,
            label="V2 compat PLAY L2",
        )
        assert st2["score"] == 100
    finally:
        stop_stack(server, bridge)


TESTS = [
    test_1_pc_bridge_full_10_level_victory,
    test_2_wrong_button_timeout_and_gameover,
    test_3_direct_max3232_mode,
    test_4_demo_mode_http_and_offline_html,
    test_5_v2_backward_compat_fallback,
]


def main() -> int:
    passed = 0
    for fn in TESTS:
        t0 = time.monotonic()
        try:
            fn()
            dt = time.monotonic() - t0
            print(f"PASS  {fn.__name__:44s} {dt:.2f}s")
            passed += 1
        except Exception as exc:
            dt = time.monotonic() - t0
            print(f"FAIL  {fn.__name__:44s} {dt:.2f}s  -> {exc}")
    print(f"\n{passed}/{len(TESTS)} end-to-end tests passed")
    return 0 if passed == len(TESTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
