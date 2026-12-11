# Packs the branding PNGs into one .ico (PNG entries, Vista and later).
import struct, sys, os
brand, out = sys.argv[1], sys.argv[2]
sizes = [16, 24, 32, 48, 64, 128, 256]
pngs = [open(os.path.join(brand, 'cherrystone-%d.png' % s), 'rb').read() for s in sizes]
head = struct.pack('<HHH', 0, 1, len(sizes))
off = 6 + 16 * len(sizes)
dirs = b''
for s, p in zip(sizes, pngs):
    dirs += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(p), off)
    off += len(p)
open(out, 'wb').write(head + dirs + b''.join(pngs))
