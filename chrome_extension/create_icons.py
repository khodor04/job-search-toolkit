"""Run once to generate the PNG icons required by Chrome."""
import struct, zlib, os

def create_png(size, r, g, b):
    def chunk(name, data):
        c = zlib.crc32(name + data) & 0xffffffff
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", c)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    row = b"\x00" + bytes([r, g, b] * size)
    raw = row * size
    idat = zlib.compress(raw)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")

os.chdir(os.path.dirname(__file__))
for size, name in [(16, "icon16.png"), (48, "icon48.png"), (128, "icon128.png")]:
    with open(name, "wb") as f:
        f.write(create_png(size, 31, 78, 121))   # #1F4E79 dark blue
    print(f"  Created {name}")
