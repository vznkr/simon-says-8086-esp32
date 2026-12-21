#!/usr/bin/env python3
"""
Generate 4 restrained, muted academic diagrams (300 DPI) matching the classic
KFU CCSIT / LaTeX TikZ aesthetic of the user's reference report.
"""
from __future__ import annotations

from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle
import numpy as np

OUT_DIR = Path(__file__).resolve().parent / "assets"
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "DejaVu Serif"

# Restrained academic TikZ palette (matches reference Traffic Light Controller PDF)
INK = "#1F2937"
MUTED = "#4B5563"
RULE = "#64748B"
STEEL = "#3D5A73"
STEEL_BG = "#EFF3F8"
SAGE = "#356859"
SAGE_BG = "#EEF5F1"
SAND = "#7A5C2E"
SAND_BG = "#FAF5EB"
BRICK = "#963E3E"
BRICK_BG = "#FAF0F0"
GRAY_BG = "#F8FAFC"


def rbox(
    ax, x, y, w, h, title="", lines=(), fc=GRAY_BG, ec=STEEL, tc=INK,
    lw=1.15, rad=0.06, ts=9.2, bs=7.6, ls="-", align="center"
):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle=f"round,pad=0.02,rounding_size={rad}",
            facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=2
        )
    )
    if title and lines:
        ax.text(x + w / 2, y + h - 0.16, title, ha="center", va="top",
                fontsize=ts, fontweight="bold", color=tc, zorder=4)
        top = y + h - 0.42
        step = (h - 0.50) / max(len(lines), 1)
        for i, ln in enumerate(lines):
            tx = (x + 0.12) if align == "left" else (x + w / 2)
            ax.text(tx, top - i * step, ln, ha=align, va="top",
                    fontsize=bs, color=MUTED, zorder=4)
    elif title:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=ts, fontweight="bold", color=tc, zorder=4)


def arr(ax, x1, y1, x2, y2, col=RULE, style="<->", lw=1.25, rad=0.0, ls="-"):
    ax.add_patch(
        FancyArrowPatch(
            (x1, y1), (x2, y2), arrowstyle=style, mutation_scale=11,
            linewidth=lw, color=col, linestyle=ls,
            connectionstyle=f"arc3,rad={rad}", zorder=5
        )
    )


# ------------------------------------------------------------------ FIG 1
def make_fig1_architecture():
    fig, ax = plt.subplots(figsize=(10.5, 5.4), dpi=300)
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 5.4)
    ax.axis("off")

    # Primary Dual-USB domain frame
    ax.add_patch(FancyBboxPatch((0.2, 1.85), 10.1, 3.35, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc="#FFFFFF", ec="#94A3B8", lw=1.0, zorder=1))
    ax.text(0.38, 5.00, "Primary Architecture (Option 1): Dual-USB Windows Laptop Bridge (5 V / ±12 V Isolated from 3.3 V)",
            fontsize=8.1, fontweight="bold", color=INK)

    # Subtle domain subtitles
    ax.text(1.62, 4.68, "Domain A: 5 V TTL / ±12 V RS-232", ha="center", fontsize=7.4, style="italic", color=SAND)
    ax.text(5.25, 4.68, "Windows Laptop Isolation Boundary (USB)", ha="center", fontsize=7.4, style="italic", color=STEEL)
    ax.text(8.88, 4.68, "Domain B: 3.3 V CMOS Logic", ha="center", fontsize=7.4, style="italic", color=SAGE)

    rbox(ax, 0.42, 2.08, 2.40, 2.42, title="ESA 86/88-3 (Intel 8086)",
         lines=["• Authoritative game logic", "• 16-bit Galois LFSR (10 lvls)",
                "• Answer check & 3 lives", "• DUART (FFA2h / FFA6h)",
                "• 8255 PPI → 20×4 LCD"],
         fc=SAND_BG, ec=SAND, tc=INK, align="left", bs=7.4)

    rbox(ax, 3.92, 3.12, 2.66, 1.38, title="Python Bridge (bridge.py)",
         lines=["• Routes 8086 ↔ ESP32 frames", "• Round timer: max(10, 2L+5) s",
                "• 'P'→'Y' sync & HTTP (:8000)"],
         fc=STEEL_BG, ec=STEEL, tc=INK, align="left", bs=7.4)

    rbox(ax, 3.92, 2.08, 2.66, 0.72, title="Local Web Dashboard (index.html)",
         lines=["GET /state (80 ms) · POST /start, /ping"],
         fc=GRAY_BG, ec=RULE, tc=INK, ts=8.4, bs=7.1)

    rbox(ax, 7.68, 2.08, 2.40, 2.42, title="ESP32 DevKit (I/O Node)",
         lines=["• 4 RGBY LEDs (25,26,27,14)", "• 4 Buttons (32,33,18,19)",
                "• 30 ms debounce (PULLUP)", "• Soft PWM buzzer (GPIO 23)",
                "• Non-blocking millis() loop"],
         fc=SAGE_BG, ec=SAGE, tc=INK, align="left", bs=7.4)

    arr(ax, 2.85, 3.78, 3.89, 3.78, col=SAND, lw=1.4)
    ax.text(3.37, 4.10, "USB–RS232\nCOMx · 9600 8N2", ha="center", va="center", fontsize=6.4, fontweight="bold", color=SAND)
    ax.text(3.37, 3.46, "S,P,T,H,0–3\n↔ R,Y,K,W,G,H", ha="center", va="center", fontsize=6.5, color=MUTED, family="monospace")

    arr(ax, 6.61, 3.78, 7.65, 3.78, col=SAGE, lw=1.4)
    ax.text(7.13, 4.10, "USB Serial\nCOMy · 115200", ha="center", va="center", fontsize=6.4, fontweight="bold", color=SAGE)
    ax.text(7.13, 3.46, "SHOW,ARM,FX\n↔ BTN,LED,DONE", ha="center", va="center", fontsize=6.5, color=MUTED, family="monospace")

    arr(ax, 5.25, 3.09, 5.25, 2.83, col=RULE, lw=1.3)

    # Optional Direct MAX3232 strip
    ax.add_patch(FancyBboxPatch((0.2, 0.20), 10.1, 1.42, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=GRAY_BG, ec="#94A3B8", lw=1.0, ls="--", zorder=1))
    ax.text(0.38, 1.44, "Optional Safe Direct Mode (--direct): Single USB via 3.3 V MAX3232 Level Transceiver",
            fontsize=8.1, fontweight="bold", color=MUTED)

    rbox(ax, 0.42, 0.38, 1.95, 0.86, title="ESA DB9 Serial", lines=["RS-232 (±12 V)", "TXD / RXD / GND"],
         fc=SAND_BG, ec=SAND, ts=8.5, bs=7.2)
    rbox(ax, 3.12, 0.38, 2.25, 0.86, title="MAX3232 (3.3 V)", lines=["RS-232 ↔ 3.3 V TTL", "Safe Voltage Shift"],
         fc=SAGE_BG, ec=SAGE, ts=8.5, bs=7.2)
    rbox(ax, 6.12, 0.38, 2.00, 0.86, title="ESP32 UART2", lines=["RX=GPIO16, TX=17", "TX/RX Hex Tunnel"],
         fc=STEEL_BG, ec=STEEL, ts=8.5, bs=7.2)
    rbox(ax, 8.68, 0.38, 1.40, 0.86, title="Windows PC", lines=["Single USB", "Web UI"],
         fc="#FFFFFF", ec=RULE, ts=8.3, bs=7.2)

    arr(ax, 2.40, 0.81, 3.09, 0.81, col=BRICK, lw=1.35)
    ax.text(2.75, 1.03, "±12 V", ha="center", fontsize=7.0, color=BRICK, fontweight="bold")
    arr(ax, 5.40, 0.81, 6.09, 0.81, col=SAGE, lw=1.35)
    ax.text(5.75, 1.03, "3.3 V", ha="center", fontsize=7.0, color=SAGE, fontweight="bold")
    arr(ax, 8.15, 0.81, 8.65, 0.81, col=STEEL, lw=1.35)
    ax.text(8.40, 1.03, "USB", ha="center", fontsize=7.0, color=STEEL, fontweight="bold")

    fig.tight_layout(pad=0.15)
    fig.savefig(OUT_DIR / "fig1_v3_architecture.png", dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


# ------------------------------------------------------------------ FIG 2
def make_fig2_wiring():
    fig, ax = plt.subplots(figsize=(10.5, 5.6), dpi=300)
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 5.6)
    ax.axis("off")

    # Center ESP32 outline (light muted academic style, not solid dark)
    ax.add_patch(FancyBboxPatch((3.90, 1.42), 2.70, 3.70, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=STEEL_BG, ec=STEEL, lw=1.4, zorder=2))
    ax.add_patch(FancyBboxPatch((4.52, 4.30), 1.46, 0.65, boxstyle="round,pad=0.01,rounding_size=0.04",
                                fc="#FFFFFF", ec=RULE, lw=0.9, zorder=3))
    ax.text(5.25, 4.62, "ESP32-WROOM-32", ha="center", va="center", fontsize=7.6, fontweight="bold", color=INK, zorder=4)
    ax.text(5.25, 4.02, "3.3 V CMOS Logic", ha="center", va="center", fontsize=7.3, style="italic", color=STEEL, zorder=4)
    ax.add_patch(Rectangle((4.86, 1.34), 0.78, 0.22, fc="#E2E8F0", ec=RULE, lw=0.9, zorder=4))
    ax.text(5.25, 1.45, "USB", ha="center", va="center", fontsize=6.4, fontweight="bold", color=INK, zorder=5)

    # Left: 4 LEDs + 220R -> GND
    ax.text(2.00, 4.46, "Outputs: 4 LEDs (220–330 Ω to GND)", ha="center", fontsize=8.0, fontweight="bold", color=INK)
    leds = [
        (3.85, "GPIO 25", "Red LED",    "#B94A48"),
        (3.26, "GPIO 26", "Green LED",  "#3B7A57"),
        (2.67, "GPIO 27", "Blue LED",   "#3B6AA0"),
        (2.08, "GPIO 14", "Yellow LED", "#9E7B2F"),
    ]
    for y, gpio, lbl, col in leds:
        ax.add_patch(Rectangle((3.90, y - 0.12), 0.82, 0.24, fc="#FFFFFF", ec=STEEL, lw=0.8, zorder=3))
        ax.text(4.31, y, gpio, ha="center", va="center", fontsize=7.0, family="monospace", fontweight="bold", color=INK, zorder=4)
        ax.plot([3.20, 3.90], [y, y], color=col, lw=1.6, zorder=3)
        ax.add_patch(FancyBboxPatch((2.52, y - 0.11), 0.68, 0.22, boxstyle="round,pad=0.01,rounding_size=0.03",
                                    fc=SAND_BG, ec=SAND, lw=0.9, zorder=4))
        ax.text(2.86, y, "220 Ω", ha="center", va="center", fontsize=6.9, color=SAND, fontweight="bold", zorder=5)
        ax.plot([1.98, 2.52], [y, y], color=col, lw=1.6, zorder=3)
        ax.add_patch(Circle((1.80, y), 0.17, fc=col, ec=INK, lw=0.9, alpha=0.85, zorder=4))
        ax.text(1.80, y, "+", ha="center", va="center", fontsize=7.8, color="#FFFFFF", fontweight="bold", zorder=5)
        ax.text(1.50, y + 0.15, lbl, ha="right", va="center", fontsize=7.8, fontweight="bold", color=col)
        ax.plot([0.38, 1.63], [y - 0.04, y - 0.04], color=RULE, lw=1.2, zorder=2)

    ax.plot([0.38, 0.38], [1.80, 3.85], color=INK, lw=1.8, zorder=3)
    ax.text(0.38, 4.02, "GND", ha="center", fontsize=7.5, fontweight="bold", color=INK)

    # Right: 4 Buttons + Buzzer
    ax.text(8.52, 4.46, "Inputs: 4 Pushbuttons (INPUT_PULLUP) + Buzzer", ha="center", fontsize=8.0, fontweight="bold", color=INK)
    rpins = [
        (3.92, "GPIO 32", "BTN 0 — Red  (NO → GND)",    "#B94A48"),
        (3.42, "GPIO 33", "BTN 1 — Green (NO → GND)",   "#3B7A57"),
        (2.92, "GPIO 18", "BTN 2 — Blue  (NO → GND)",   "#3B6AA0"),
        (2.42, "GPIO 19", "BTN 3 — Yellow (NO → GND)",  "#9E7B2F"),
        (1.88, "GPIO 23", "220 Ω → Passive Piezo → GND", STEEL),
    ]
    for y, gpio, lbl, col in rpins:
        ax.add_patch(Rectangle((5.78, y - 0.12), 0.82, 0.24, fc="#FFFFFF", ec=STEEL, lw=0.8, zorder=3))
        ax.text(6.19, y, gpio, ha="center", va="center", fontsize=7.0, family="monospace", fontweight="bold", color=INK, zorder=4)
        ax.plot([6.60, 7.25], [y, y], color=col, lw=1.6, zorder=3)
        bg = STEEL_BG if "Piezo" in lbl else "#FFFFFF"
        ax.add_patch(FancyBboxPatch((7.25, y - 0.14), 2.40, 0.28, boxstyle="round,pad=0.01,rounding_size=0.04",
                                    fc=bg, ec=col, lw=0.95, zorder=4))
        ax.text(8.45, y, lbl, ha="center", va="center", fontsize=7.1, color=INK, zorder=5)
        ax.plot([9.65, 10.12], [y, y], color=RULE, lw=1.2, zorder=3)

    ax.plot([10.12, 10.12], [1.88, 3.92], color=INK, lw=1.8, zorder=3)
    ax.text(10.12, 4.08, "GND", ha="center", fontsize=7.5, fontweight="bold", color=INK)

    ax.text(5.25, 2.86, "Optional\nUART2:\nRX 16\nTX 17", ha="center", va="center",
            fontsize=6.6, family="monospace", color=MUTED,
            bbox=dict(boxstyle="round,pad=0.22", fc="#FFFFFF", ec="#CBD5E1", lw=0.8), zorder=4)

    # Bottom restrained electrical safety note
    ax.add_patch(FancyBboxPatch((0.35, 0.18), 9.80, 0.96, boxstyle="round,pad=0.02,rounding_size=0.06",
                                fc=BRICK_BG, ec=BRICK, lw=1.15, zorder=2))
    ax.text(0.55, 0.94, "Electrical Isolation Requirement (5 V / ±12 V vs. 3.3 V):",
            fontsize=8.2, fontweight="bold", color=BRICK)
    ax.text(0.55, 0.64, "• Never connect ESA 86/88-3 8255 pins (5 V TTL) or DB9 RS-232 (±12 V) directly to ESP32 GPIOs (3.3 V absolute max).",
            fontsize=7.5, color=INK)
    ax.text(0.55, 0.36, "• Isolate via Dual-USB PC Bridge (recommended) or a 3.3 V-powered MAX3232 module on GPIO 16/17 (never a 5 V MAX232).",
            fontsize=7.5, color=INK)

    fig.tight_layout(pad=0.15)
    fig.savefig(OUT_DIR / "fig2_esp32_wiring_safety.png", dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


# ------------------------------------------------------------------ FIG 3
def make_fig3_sequence():
    fig, ax = plt.subplots(figsize=(10.5, 5.8), dpi=300)
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 5.8)
    ax.axis("off")

    lanes = [
        (1.25, "Web Browser\n(index.html)",     RULE,  GRAY_BG),
        (3.85, "Python Bridge\n(bridge.py)",    STEEL, STEEL_BG),
        (6.65, "Intel 8086\n(ESA 86/88-3)",     SAND,  SAND_BG),
        (9.30, "ESP32 I/O\n(simon_esp32.ino)",  SAGE,  SAGE_BG),
    ]
    for x, lbl, col, bg in lanes:
        rbox(ax, x - 0.95, 5.00, 1.90, 0.58, title=lbl, fc=bg, ec=col, tc=INK, ts=8.4)
        ax.plot([x, x], [0.28, 4.98], color=col, lw=1.0, ls="--", alpha=0.6, zorder=1)

    def step(y, x1, x2, txt, col=INK, hi=False):
        if hi:
            ax.add_patch(FancyBboxPatch((0.30, y - 0.19), 9.90, 0.40, boxstyle="round,pad=0.01,rounding_size=0.04",
                                        fc=SAGE_BG, ec=SAGE, lw=0.95, zorder=1))
        arr(ax, x1, y, x2, y, col=col, style="->", lw=1.35)
        ax.text((x1 + x2) / 2, y + 0.06, txt, ha="center", va="bottom",
                fontsize=7.4, fontweight="bold", color=col, family="monospace",
                bbox=dict(boxstyle="round,pad=0.10", fc=SAGE_BG if hi else "#FFFFFF", ec="none", alpha=0.92),
                zorder=6)

    step(4.60, 1.25, 3.85, "POST /start", RULE)
    step(4.20, 3.85, 6.65, "'S'  (Start New Game)", SAND)
    step(3.78, 6.65, 3.85, "RA3<seq>\\r\\n  [LFSR seq, LCD: WATCH]", SAND)
    step(3.36, 3.85, 9.30, "FX START  +  SHOW <on> <gap> <seq>", SAGE)
    step(2.94, 9.30, 3.85, "LED <c> 1/0 ...  ->  DONE", SAGE)
    step(2.50, 3.85, 6.65, "'P'  (Playback Finished)", STEEL)
    step(2.04, 6.65, 3.85, "YA3\\r\\n  [Handshake: LCD 'YOUR TURN' Ready]", SAGE, hi=True)
    step(1.58, 3.85, 9.30, "ARM 1  (Start max(10, 2L+5) s deadline)", SAGE)
    step(1.16, 9.30, 3.85, "BTN <0..3>  (30 ms debounced press)", SAGE)
    step(0.76, 3.85, 6.65, "'0'..'3'  (or 'T' on timeout)", SAND)
    step(0.38, 6.65, 3.85, "K (partial) | R (next/retry) | W (win) | G (lose)", SAND)

    rbox(ax, 0.30, 0.72, 1.92, 0.96, title="GET /state (80 ms)",
         lines=["Live level, score,", "lives, timer & log"], fc=GRAY_BG, ec=RULE, ts=7.6, bs=6.9)

    fig.tight_layout(pad=0.15)
    fig.savefig(OUT_DIR / "fig3_protocol_sequence.png", dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


# ------------------------------------------------------------------ FIG 4
def make_fig4_fsm_and_curve():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3), dpi=300, gridspec_kw={"width_ratios": [1.18, 1.0]})

    ax1.set_xlim(0, 6.6)
    ax1.set_ylim(0, 4.9)
    ax1.axis("off")
    ax1.set_title("(a) Authoritative 8086 Five-State FSM", fontsize=9.5, fontweight="bold", color=INK, pad=6)

    rbox(ax1, 2.05, 4.02, 2.50, 0.68, title="READY (Idle)", lines=["LCD: PRESS START"], fc=GRAY_BG, ec=RULE, ts=8.6, bs=7.2)
    rbox(ax1, 2.05, 2.74, 2.50, 0.76, title="WATCH (Show Seq)", lines=["Send R<L><V><seq>", "ESP32 flashes LEDs"], fc=STEEL_BG, ec=STEEL, ts=8.6, bs=7.1)
    rbox(ax1, 2.05, 1.40, 2.50, 0.76, title="PLAY (Player Turn)", lines=["'P'→'Y' · ARM 1", "Validate 0..3 / 'T'"], fc=SAGE_BG, ec=SAGE, ts=8.6, bs=7.1)
    rbox(ax1, 0.16, 0.16, 2.65, 0.74, title="VICTORY (W)", lines=["Level 10 cleared (1,000 pts)", "LCD: YOU WIN! · FX WIN"], fc=SAGE_BG, ec=SAGE, ts=8.4, bs=7.0)
    rbox(ax1, 3.78, 0.16, 2.65, 0.74, title="GAME OVER (G)", lines=["Remaining lives == 0", "LCD: GAME OVER · FX LOSE"], fc=BRICK_BG, ec=BRICK, ts=8.4, bs=7.0)

    arr(ax1, 3.30, 4.00, 3.30, 3.52, col=INK, style="->", lw=1.35)
    ax1.text(3.42, 3.76, "'S' (L=1, V=3)", fontsize=7.2, color=INK)

    arr(ax1, 3.30, 2.72, 3.30, 2.18, col=STEEL, style="->", lw=1.35)
    ax1.text(3.42, 2.45, "DONE → 'P' → 'Y'", fontsize=7.2, color=STEEL)

    arr(ax1, 2.02, 1.88, 2.02, 3.06, col=SAGE, style="->", lw=1.35, rad=-0.42)
    ax1.text(0.10, 2.50, "Seq OK &\nL < 10:\nL++, +100", fontsize=7.0, color=SAGE)

    arr(ax1, 4.58, 1.88, 4.58, 3.06, col=SAND, style="->", lw=1.35, rad=0.42)
    ax1.text(5.16, 2.50, "Wrong / 'T'\n& V > 1:\nV--, replay", fontsize=7.0, color=SAND)

    arr(ax1, 2.48, 1.38, 1.55, 0.92, col=SAGE, style="->", lw=1.35)
    ax1.text(0.95, 1.18, "L == 10 OK", fontsize=7.0, color=SAGE)

    arr(ax1, 4.12, 1.38, 5.05, 0.92, col=BRICK, style="->", lw=1.35)
    ax1.text(4.70, 1.18, "Wrong/'T' & V==1", fontsize=7.0, color=BRICK)

    # Right: Progressive timing curve
    levels = np.arange(1, 11)
    timeouts = np.maximum(10, 2 * levels + 5)
    on_ms = np.maximum(250, 520 - (levels - 1) * 30)
    gap_ms = np.maximum(110, 220 - (levels - 1) * 12)

    ax2.set_title("(b) Response Deadline & LED Pacing (Levels 1–10)", fontsize=9.5, fontweight="bold", color=INK, pad=6)
    l1 = ax2.plot(levels, timeouts, marker="o", ms=4.5, lw=1.8, color=STEEL, label="Response Deadline (s)")
    ax2.set_xlabel("Game Level (Sequence Length)", fontsize=8.4, color=INK)
    ax2.set_ylabel("Response Timeout (s)", fontsize=8.4, color=STEEL)
    ax2.set_xticks(levels)
    ax2.set_ylim(0, 29)
    ax2.grid(True, linestyle=":", alpha=0.45, color="#94A3B8")
    ax2.tick_params(axis="y", labelcolor=STEEL, labelsize=7.8)
    ax2.tick_params(axis="x", labelsize=7.8)
    for lvl, t, offs in [(1, 10, (10, -13)), (3, 11, (0, 7)), (5, 15, (0, 7)), (10, 25, (0, 7))]:
        ax2.annotate(f"{t}s", (lvl, t), textcoords="offset points", xytext=offs, ha="center", fontsize=7.2, color=STEEL)

    ax2r = ax2.twinx()
    l2 = ax2r.plot(levels, on_ms, marker="s", ms=4.0, lw=1.6, ls="--", color=SAGE, label="LED Flash ON Time (ms)")
    l3 = ax2r.plot(levels, gap_ms, marker="^", ms=4.0, lw=1.4, ls=":", color=SAND, label="Inter-LED Gap (ms)")
    ax2r.set_ylabel("ESP32 Playback Timing (ms)", fontsize=8.4, color=SAGE)
    ax2r.set_ylim(0, 620)
    ax2r.tick_params(axis="y", labelcolor=SAGE, labelsize=7.8)
    all_l = l1 + l2 + l3
    ax2.legend(all_l, [x.get_label() for x in all_l], loc="upper left", fontsize=7.2, framealpha=0.92)

    fig.tight_layout(pad=0.6)
    fig.savefig(OUT_DIR / "fig4_game_state_machine.png", dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


if __name__ == "__main__":
    make_fig1_architecture()
    make_fig2_wiring()
    make_fig3_sequence()
    make_fig4_fsm_and_curve()
    print("Generated 4 muted academic diagrams in:", OUT_DIR)
