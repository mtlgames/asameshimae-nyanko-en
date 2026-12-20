"""Decompress every LZ block listed in docs/re/blocks.tsv into work/blocks/<OFFSET>.bin.

    python -X utf8 tools/unpack.py [ROM] [OUTDIR]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lz import decompress  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blocks():
    """[(file offset, packed end, out size, note)] from docs/re/blocks.tsv."""
    out = []
    for line in open(os.path.join(ROOT, 'docs/re/blocks.tsv'), encoding='utf-8'):
        f = line.rstrip('\n').split('\t')
        if f[0] == 'offset' or not f[0]:
            continue
        out.append((int(f[0], 16), int(f[1], 16), int(f[2], 16), f[3] if len(f) > 3 else ''))
    return out


def main():
    rom = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'rom/Asameshimae Nyanko (Japan).sfc')
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'work/blocks')
    d = open(rom, 'rb').read()
    os.makedirs(dst, exist_ok=True)
    for off, end, size, _ in blocks():
        data, e = decompress(d, off)
        assert (e, len(data)) == (end, size), f'{off:06X}: got end {e:06X} size {len(data):X}'
        open(os.path.join(dst, f'{off:06X}.bin'), 'wb').write(data)
    print(f'{len(blocks())} blocks -> {dst}')


if __name__ == '__main__':
    main()
