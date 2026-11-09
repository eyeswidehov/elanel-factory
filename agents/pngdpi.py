#!/usr/bin/env python3
# pngdpi-rev1-2026-11-08.py
# Created 2026-11-08 23:58 PST (Hov: "Yes, fix DPI"). Writes the print resolution into a PNG's pHYs chunk.
# Only that chunk changes: the image data is left byte for byte as it was, so the pixels cannot change. Running it twice changes nothing.
import struct, zlib
SIG = b"\x89PNG\r\n\x1a\n"


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def stamp(b: bytes, dpi: int = 300) -> bytes:
    """PNG bytes with pHYs set to dpi. Replaces a pHYs that is already there; otherwise it goes straight after IHDR."""
    if b[:8] != SIG or b[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    ppm = round(dpi / 0.0254)
    new = _chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1))
    pos = 33                                                                 # 8 signature + 25 IHDR
    while pos < len(b):
        n = struct.unpack(">I", b[pos:pos + 4])[0]; kind = b[pos + 4:pos + 8]
        if kind == b"IDAT":
            break
        if kind == b"pHYs":
            return b[:pos] + new + b[pos + 12 + n:]
        pos += 12 + n
    return b[:33] + new + b[33:]
