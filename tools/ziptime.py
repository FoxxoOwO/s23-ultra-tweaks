#!/usr/bin/env python3
"""Set every entry's time in a zip or jar to 1980-01-01 00:00, in place. Only the time and date fields of the
local and central headers are overwritten, so the entries' bytes, order and CRCs stay exactly as they are.
apktool stamps the build time into each entry, which made the same input give a different jar every run.
Usage: ziptime.py file.jar"""
import struct, sys

DOS_TIME, DOS_DATE, UNIX = 0, 0x21, 315532800      # 00:00:00, 1980-01-01, and the same day in Unix time

def extras(z, at, size):
    """Fix the times in a header's extra fields: the extended timestamp (UT) is rewritten, others refused."""
    end = at + size
    while at + 4 <= end:
        tag, n = struct.unpack_from('<HH', z, at); at += 4
        assert at + n <= end, 'bad extra field'
        if tag == 0x5455:                              # flags byte, then 4-byte times
            for o in range(at + 1, at + n - 3, 4): struct.pack_into('<I', z, o, UNIX)
        else: assert tag not in (0x000a, 0x5855), 'extra field 0x%04x holds times this tool does not rewrite' % tag
        at += n

def fix(path):
    z = bytearray(open(path, 'rb').read())
    e = z.rfind(b'PK\x05\x06'); assert e >= 0, 'no end-of-central-directory record: not a zip'
    nent, _, cd = struct.unpack_from('<HII', z, e + 10)
    assert nent != 0xffff and cd != 0xffffffff, 'zip64 archives are not handled'
    q = cd
    for _ in range(nent):
        assert z[q:q + 4] == b'PK\x01\x02', 'bad central directory entry'
        nl, xl, cl = struct.unpack_from('<HHH', z, q + 28); lh, = struct.unpack_from('<I', z, q + 42)
        assert z[lh:lh + 4] == b'PK\x03\x04', 'bad local header'
        struct.pack_into('<HH', z, q + 12, DOS_TIME, DOS_DATE); extras(z, q + 46 + nl, xl)
        lnl, lxl = struct.unpack_from('<HH', z, lh + 26)
        struct.pack_into('<HH', z, lh + 10, DOS_TIME, DOS_DATE); extras(z, lh + 30 + lnl, lxl)
        q += 46 + nl + xl + cl
    open(path, 'wb').write(z)
    return nent

if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    print('set the time of %d entries' % fix(sys.argv[1]))
