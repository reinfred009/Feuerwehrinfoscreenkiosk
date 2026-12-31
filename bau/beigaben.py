#!/usr/bin/env python3
"""Erzeugt die Ersatz-EDID (1920x1080 bei 60 Hz) und ein leeres Mauszeigerthema."""
import os
import struct
import sys


def ersatz_edid() -> bytes:
    """Ein Block nach EDID 1.3: digitaler Eingang, einziger Modus 1920x1080 bei 60,00 Hz."""
    e = bytearray(128)
    e[0:8] = bytes([0, 255, 255, 255, 255, 255, 255, 0])
    a, b, c = (ord(x) - 64 for x in "LEA")
    e[8:10] = struct.pack(">H", a << 10 | b << 5 | c)
    e[10:12] = struct.pack("<H", 0x1080)
    e[16], e[17] = 1, 2026 - 1990
    e[18], e[19] = 1, 3
    e[20] = 0x80                      # digital
    e[21], e[22] = 70, 39             # Bildflaeche in cm (32 Zoll)
    e[23] = 120                       # Gamma 2,2
    e[24] = 0x0A                      # RGB, bevorzugter Modus im ersten Block
    e[25:35] = bytes([0xEE, 0x91, 0xA3, 0x54, 0x4C, 0x99, 0x26, 0x0F, 0x50, 0x54])  # sRGB
    e[38:54] = b"\x01" * 16           # keine Standardmodi
    takt = 14850                      # 148,5 MHz in 10-kHz-Schritten
    ha, hb, va, vb = 1920, 280, 1080, 45
    hfp, hs, vfp, vs = 88, 44, 4, 5
    mmb, mmh = 698, 393
    e[54:72] = bytes([
        takt & 255, takt >> 8, ha & 255, hb & 255, (ha >> 8) << 4 | hb >> 8,
        va & 255, vb & 255, (va >> 8) << 4 | vb >> 8, hfp & 255, hs & 255,
        (vfp & 15) << 4 | (vs & 15), (hfp >> 8) << 6 | (hs >> 8) << 4 | (vfp >> 4) << 2 | vs >> 4,
        mmb & 255, mmh & 255, (mmb >> 8) << 4 | mmh >> 8, 0, 0, 0x1E])
    e[72:90] = b"\0\0\0\xfc\0" + b"LEA 1080p60\n ".ljust(13)[:13]
    e[90:108] = b"\0\0\0\xfd\0" + bytes([59, 61, 66, 69, 15, 0, 10, 32, 32, 32, 32, 32, 32])
    e[108:126] = b"\0\0\0\x10\0" + b"\0" * 13
    e[127] = -sum(e[:127]) & 255
    return bytes(e)


def leerer_zeiger() -> bytes:
    kopf = struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1)
    verzeichnis = struct.pack("<III", 0xFFFD0002, 24, 28)
    bild = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, 24, 1, 1, 1, 0, 0, 0)
    return kopf + verzeichnis + bild + struct.pack("<I", 0)


NAMEN = """default pointer text wait progress help cell crosshair move grab grabbing none
not-allowed no-drop alias copy context-menu vertical-text all-scroll zoom-in zoom-out
col-resize row-resize n-resize s-resize e-resize w-resize ne-resize nw-resize se-resize
sw-resize ew-resize ns-resize nesw-resize nwse-resize hand1 hand2 xterm watch arrow
top_left_arrow""".split()


def main(wurzel: str) -> None:
    with open(os.path.join(wurzel, "usr/share/lea/ersatz-edid.bin"), "wb") as f:
        f.write(ersatz_edid())
    thema = os.path.join(wurzel, "usr/share/icons/lea-leer")
    os.makedirs(os.path.join(thema, "cursors"), exist_ok=True)
    with open(os.path.join(thema, "index.theme"), "w", encoding="ascii") as f:
        f.write("[Icon Theme]\nName=lea-leer\nComment=ohne sichtbaren Mauszeiger\n")
    with open(os.path.join(thema, "cursors/left_ptr"), "wb") as f:
        f.write(leerer_zeiger())
    for n in NAMEN:
        ziel = os.path.join(thema, "cursors", n)
        if not os.path.lexists(ziel):
            os.symlink("left_ptr", ziel)
    # cage und Chromium suchen zuerst das Thema "default"
    vorgabe = os.path.join(wurzel, "usr/share/icons/default")
    os.makedirs(vorgabe, exist_ok=True)
    with open(os.path.join(vorgabe, "index.theme"), "w", encoding="ascii") as f:
        f.write("[Icon Theme]\nInherits=lea-leer\n")
    if not os.path.lexists(os.path.join(vorgabe, "cursors")):
        os.symlink("../lea-leer/cursors", os.path.join(vorgabe, "cursors"))


if __name__ == "__main__":
    main(sys.argv[1])
