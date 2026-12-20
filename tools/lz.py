"""Asameshimae Nyanko LZ (decompressor at $00:86F8). Format in docs/re/compression.md.

    python -X utf8 tools/lz.py ROM OFFSET [OUT]     # decompress one block (file offset), print sizes
    python -X utf8 tools/lz.py --selftest
"""
import sys


class Bits:
    def __init__(self, d, pos):
        self.d, self.pos, self.n, self.cur = d, pos - 1, 1, 0

    def bit(self):
        self.n -= 1
        if self.n == 0:
            self.n = 8
            self.pos += 1
            self.cur = self.d[self.pos]
        b = self.cur >> 7 & 1
        self.cur = self.cur << 1 & 0xFF
        return b

    def val(self):  # $87D0: 0 -> 1; 10x -> 2+x; 110xx -> 4+xx; 111 1..10 -> leading 1 then (3+ones) bits
        if not self.bit():
            return 1
        if not self.bit():
            return 2 | self.bit()
        if not self.bit():
            return (2 | self.bit()) << 1 | self.bit()
        nb = 3
        while self.bit():
            nb += 1
        v = 1
        for _ in range(nb):
            v = v << 1 | self.bit()
        return v


def to_planar(buf):
    """Header flag: packed 4bpp (high nibble = left pixel) -> SNES 4bpp planar, 32 bytes per tile."""
    out = bytearray(len(buf))
    for t in range(0, len(buf) - len(buf) % 32, 32):
        for r in range(8):
            row = int.from_bytes(buf[t + r * 4:t + r * 4 + 4], 'big')
            p = [0, 0, 0, 0]
            for x in range(8):
                pix = row >> (28 - 4 * x) & 15
                for k in range(4):
                    p[k] = p[k] << 1 | (pix >> k & 1)
            out[t + 2 * r], out[t + 2 * r + 1], out[t + 16 + 2 * r], out[t + 17 + 2 * r] = p
    return out


def from_planar(buf):
    out = bytearray(len(buf))
    for t in range(0, len(buf) - len(buf) % 32, 32):
        for r in range(8):
            p = (buf[t + 2 * r], buf[t + 2 * r + 1], buf[t + 16 + 2 * r], buf[t + 17 + 2 * r])
            row = 0
            for x in range(8):
                pix = sum((p[k] >> (7 - x) & 1) << k for k in range(4))
                row = row << 4 | pix
            out[t + r * 4:t + r * 4 + 4] = row.to_bytes(4, 'big')
    return out


def decompress(d, off, limit=0x10000):
    """Returns (data, end offset of the block). Raises ValueError on a block that can't be valid."""
    size = d[off] | d[off + 1] << 8
    lit_len = d[off + 2] | d[off + 3] << 8
    flag = d[off + 4]
    if size == 0 or size > limit:
        raise ValueError('size')
    lit = off + 5
    bits = Bits(d, lit + lit_len)
    out = bytearray()
    while True:
        n = bits.val()
        if lit + n > off + 5 + lit_len or len(out) + n > size:
            raise ValueError('literal overrun')
        out += d[lit:lit + n]
        lit += n
        if len(out) >= size:
            break
        for _ in range(bits.val()):
            dist, ln = bits.val(), bits.val()
            if dist > len(out) or len(out) + ln > size:
                raise ValueError('distance or overrun')
            for _ in range(ln):
                out.append(out[-dist])
        if len(out) >= size:
            break
    if len(out) != size or lit != off + 5 + lit_len:
        raise ValueError('size mismatch')
    if flag:
        out = to_planar(out)
    return bytes(out), bits.pos + 1


class BitW:
    def __init__(self):
        self.out, self.n = bytearray(), 8

    def bit(self, b):
        if self.n == 8:
            self.out.append(0)
            self.n = 0
        self.out[-1] |= b << (7 - self.n)
        self.n += 1

    def val(self, v):
        assert v >= 1
        if v == 1:
            self.bit(0)
        elif v < 4:
            self.bit(1), self.bit(0), self.bit(v & 1)
        elif v < 8:
            for b in (1, 1, 0, v >> 1 & 1, v & 1):
                self.bit(b)
        else:
            nb = v.bit_length() - 1  # >= 3
            for b in [1, 1, 1] + [1] * (nb - 3) + [0]:
                self.bit(b)
            for i in range(nb - 1, -1, -1):
                self.bit(v >> i & 1)


def compress(data, planar=False):
    """Greedy LZ in the game's format. planar=True stores 4bpp planar tiles packed (header flag 1)."""
    raw = from_planar(data) if planar else bytes(data)
    n = len(raw)
    assert 0 < n <= 0xFFFF
    lits, bw = bytearray(), BitW()
    pos, run = 0, []  # run: literal bytes pending

    def best(p):
        bl, bd = 0, 0
        lo = max(0, p - 0x2000)
        for s in range(p - 1, lo - 1, -1):
            if raw[s] != raw[p]:
                continue
            ln = 0
            while p + ln < n and raw[s + ln] == raw[p + ln]:
                ln += 1
            if ln > bl:
                bl, bd = ln, p - s
                if ln >= 64:
                    break
        return bl, bd

    matches = []
    while pos < n:
        # literal run: at least one byte, then until a match of >= 3 (or end)
        start = pos
        pos += 1
        while pos < n:
            ln, _ = best(pos)
            if ln >= 3:
                break
            pos += 1
        bw.val(pos - start)
        lits += raw[start:pos]
        if pos >= n:
            break
        matches = []
        while pos < n:
            ln, dist = best(pos)
            if ln < 3:
                break
            matches.append((dist, ln))
            pos += ln
        if pos >= n and not matches:
            break
        bw.val(len(matches))
        for dist, ln in matches:
            bw.val(dist), bw.val(ln)
        if pos >= n:
            break
    hdr = bytes([n & 0xFF, n >> 8, len(lits) & 0xFF, len(lits) >> 8, 1 if planar else 0])
    return hdr + bytes(lits) + bytes(bw.out)


def selftest():
    import random
    rnd = random.Random(1)
    for k in range(30):
        data = bytes(rnd.choice(b'\x00\x00\x00\x11\x22\xff') for _ in range(rnd.randint(1, 3000)))
        for planar in (False, True):
            if planar and len(data) % 32:
                continue
            c = compress(data, planar)
            out, end = decompress(c + b'\0' * 4, 0)
            assert out == data and end == len(c), (k, planar)
    print('lz selftest ok')


if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']:
        selftest()
    else:
        d = open(sys.argv[1], 'rb').read()
        off = int(sys.argv[2], 16)
        data, end = decompress(d, off)
        print(f'{off:06X}: {len(data):#x} bytes out, block ends {end:06X} ({end - off:#x} packed), flag {d[off + 4]}')
        if len(sys.argv) > 3:
            open(sys.argv[3], 'wb').write(data)
