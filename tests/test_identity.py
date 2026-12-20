"""Phase 3 done-when: unpack the ROM (every LZ block + every raw segment), repack with no edits,
rebuilt ROM is byte-identical to the original dump."""
import os
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import lz  # noqa: E402
import rompack  # noqa: E402
import unpack  # noqa: E402

ROM = os.path.join(ROOT, 'rom', 'Asameshimae Nyanko (Japan).sfc')


@pytest.mark.skipif(not os.path.exists(ROM), reason='no ROM dump')
def test_unpack_repack_identical():
    orig = open(ROM, 'rb').read()
    with tempfile.TemporaryDirectory() as d:
        manifest, nblocks = rompack.unpack_rom(ROM, d)
        assert nblocks == len(unpack.blocks()) == 20
        segs = manifest['segments']
        assert segs[0]['offset'] == 0 and segs[-1]['end'] == len(orig)
        for a, b in zip(segs, segs[1:]):
            assert a['end'] == b['offset']
        raw_bytes = sum(s['end'] - s['offset'] for s in segs if s['kind'] == 'raw')
        blk_bytes = sum(s['size'] for s in segs if s['kind'] == 'lz')
        assert raw_bytes + blk_bytes > len(orig)  # LZ blocks expand
        rebuilt, reused = rompack.repack_dir(d)
        assert reused == nblocks
        assert rebuilt == orig
        assert rompack.sha1(rebuilt) == rompack.sha1(orig)


@pytest.mark.skipif(not os.path.exists(ROM), reason='no ROM dump')
def test_edited_block_repacked_with_compressor():
    orig = open(ROM, 'rb').read()
    with tempfile.TemporaryDirectory() as d:
        manifest, nblocks = rompack.unpack_rom(ROM, d)
        segs = sorted(manifest['segments'], key=lambda s: s['offset'])
        seg = next(s for s in segs if s['kind'] == 'lz' and s['size'] == 0x1400)  # 021D46
        path = os.path.join(d, 'blocks', f'{seg["offset"]:06X}.bin')
        data = bytearray(open(path, 'rb').read())
        data[:512] = b'\0' * 512  # more repetitive, so the repacked block fits easily
        edited = bytes(data)
        open(path, 'wb').write(edited)
        out, reused = rompack.repack_dir(d)
        assert reused == nblocks - 1
        assert out != orig
        pos = sum(s['end'] - s['offset'] for s in segs if s['offset'] < seg['offset'])
        assert out[:pos] == orig[:pos]
        got, end = lz.decompress(out, pos)
        assert got == edited
        assert end - pos != seg['end'] - seg['offset']
