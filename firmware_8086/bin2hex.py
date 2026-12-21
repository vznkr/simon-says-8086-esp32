#!/usr/bin/env python3
"""Convert a flat 8086 binary (.bin) to verified Intel HEX (.hex) at 0000:2500h."""
from __future__ import annotations

import argparse
from pathlib import Path


def record(addr: int, rtype: int, payload: bytes) -> str:
    raw = bytes([len(payload), (addr >> 8) & 0xFF, addr & 0xFF, rtype]) + payload
    return ":" + (raw + bytes([(-sum(raw)) & 0xFF])).hex().upper()


def bin_to_ihex(data: bytes, origin: int = 0x2500) -> str:
    if not (0 <= origin and origin + len(data) <= 0x10000):
        raise ValueError("Binary exceeds 64 KiB 8086 segment")
    lines = [record(origin + i, 0, data[i : i + 16]) for i in range(0, len(data), 16)]
    return "\n".join(lines + [":00000001FF"]) + "\n"


def verify_ihex(text: str, expected: bytes, origin: int = 0x2500) -> None:
    out, addr, eof = bytearray(), origin, False
    for n, line in enumerate(text.splitlines(), 1):
        blob = bytes.fromhex(line.strip()[1:])
        if sum(blob) & 0xFF:
            raise ValueError(f"Line {n}: bad checksum")
        if blob[3] == 0:
            assert ((blob[1] << 8) | blob[2]) == addr, f"Line {n}: address mismatch"
            out.extend(blob[4:-1])
            addr += blob[0]
        elif blob[3] == 1:
            eof = True
    assert eof and bytes(out) == expected, "Intel HEX verification failed"


def main() -> int:
    ap = argparse.ArgumentParser(description="Flat 8086 binary -> Intel HEX converter.")
    ap.add_argument("input_bin", type=Path)
    ap.add_argument("output_hex", type=Path)
    ap.add_argument("--origin", default="0x2500")
    args = ap.parse_args()
    origin, data = int(args.origin, 0), args.input_bin.read_bytes()
    text = bin_to_ihex(data, origin)
    verify_ihex(text, data, origin)
    args.output_hex.write_text(text, encoding="ascii")
    print(f"Wrote {args.output_hex} ({len(data)} B @ 0000:{origin:04X}h, {len(text.splitlines())} records)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
