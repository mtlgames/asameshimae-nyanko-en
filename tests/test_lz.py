import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import lz  # noqa: E402
import unpack  # noqa: E402

ROM = os.path.join(ROOT, 'rom/Asameshimae Nyanko (Japan).sfc')


def test_selftest():
    lz.selftest()


@pytest.mark.skipif(not os.path.exists(ROM), reason='no ROM dump')
def test_blocks_decompress_and_recompress():
    d = open(ROM, 'rb').read()
    for off, end, size, _ in unpack.blocks():
        data, e = lz.decompress(d, off)
        assert (e, len(data)) == (end, size), f'{off:06X}'
    # recompression round trip on one real block (the slow greedy compressor: one is enough here)
    data, _ = lz.decompress(d, 0x053583)
    c = lz.compress(data)
    assert lz.decompress(c + b'\0' * 4, 0)[0] == data
