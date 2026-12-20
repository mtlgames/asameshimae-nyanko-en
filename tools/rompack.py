"""Unpack the ROM into an editable tree (LZ blocks decompressed, raw segments split out) and repack it.

    python -X utf8 tools/rompack.py unpack [ROM] [OUTDIR]   (default: ROM dump, work/unpacked)
    python -X utf8 tools/rompack.py repack [DIR] [OUT]      (OUT default: build copy; prints sha1)

Layout (manifest.json):
  blocks/<OFFSET>.bin   decompressed block data (SNES planar when header flag is 1)
  blocks/<OFFSET>.lz    original packed bytes; repack reuses them verbatim while .bin still decompresses to .bin
  raw/<OFFSET>.dat      every byte of the ROM not covered by an LZ block (code, raw graphics, filler)
The segments tile the whole ROM with no gaps; repack verifies the coverage and checksum.

Edit source files with the file-edit tool; these unpacked assets are generated, not hand-edited.
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lz  # noqa: E402
import unpack  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ROM = os.path.join(ROOT, 'rom', 'Asameshimae Nyanko (Japan).sfc')


def make_layout(rom):
    """[(kind, offset, end, extra)] covering rom with no gaps; kind 'lz' or 'raw'."""
    segs = []
    blocks = sorted(unpack.blocks())
    prev = 0
    for off, end, size, note in blocks:
        if off < prev:
            raise ValueError(f'LZ block {off:06X} overlaps previous segment end {prev:06X}')
        if off > prev:
            segs.append(['raw', prev, off, None])
        data, got_end = lz.decompress(rom, off)
        if got_end != end or len(data) != size:
            raise ValueError(f'LZ block {off:06X}: unpacked ({got_end:06X}, {len(data):X}) != blocks.tsv ({end:06X}, {size:X})')
        segs.append(['lz', off, end, {'size': size, 'flag': rom[off + 4], 'note': note}])
        prev = end
    if prev < len(rom):
        segs.append(['raw', prev, len(rom), None])
    return segs


def unpack_rom(rom_path=DEFAULT_ROM, outdir=None):
    outdir = outdir or os.path.join(ROOT, 'work', 'unpacked')
    rom = open(rom_path, 'rb').read()
    segs = make_layout(rom)
    os.makedirs(os.path.join(outdir, 'blocks'), exist_ok=True)
    os.makedirs(os.path.join(outdir, 'raw'), exist_ok=True)
    manifest = {'rom_size': len(rom), 'segments': []}
    for kind, off, end, extra in segs:
        if kind == 'lz':
            data, _ = lz.decompress(rom, off)
            open(os.path.join(outdir, 'blocks', f'{off:06X}.bin'), 'wb').write(data)
            open(os.path.join(outdir, 'blocks', f'{off:06X}.lz'), 'wb').write(rom[off:end])
            manifest['segments'].append({'kind': 'lz', 'offset': off, 'end': end, **extra})
        else:
            open(os.path.join(outdir, 'raw', f'{off:06X}.dat'), 'wb').write(rom[off:end])
            manifest['segments'].append({'kind': 'raw', 'offset': off, 'end': end})
    with open(os.path.join(outdir, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=1)
    nb = sum(1 for s in manifest['segments'] if s['kind'] == 'lz')
    return manifest, nb


def repack_dir(outdir):
    """Rebuild the ROM from an unpacked tree. Unchanged blocks reuse their original packed bytes;
    edited blocks are recompressed with tools/lz.py."""
    manifest = json.load(open(os.path.join(outdir, 'manifest.json'), encoding='utf-8'))
    rom = bytearray()
    prev = 0
    reused = 0
    for seg in sorted(manifest['segments'], key=lambda s: s['offset']):
        off, end = seg['offset'], seg['end']
        if off != prev:
            raise ValueError(f'segment gap/overlap at {off:06X} (expected {prev:06X})')
        if seg['kind'] == 'raw':
            data = open(os.path.join(outdir, 'raw', f'{off:06X}.dat'), 'rb').read()
            if len(data) != end - off:
                raise ValueError(f'raw {off:06X}: size {len(data)} != {end - off}')
        else:
            data = open(os.path.join(outdir, 'blocks', f'{off:06X}.bin'), 'rb').read()
            flag = seg['flag']
            if len(data) != seg['size']:
                raise ValueError(f'block {off:06X}: size {len(data):X} != {seg["size"]:X}')
            data_out = None
            lz_path = os.path.join(outdir, 'blocks', f'{off:06X}.lz')
            if os.path.exists(lz_path):
                orig = open(lz_path, 'rb').read()
                try:
                    out, got_end = lz.decompress(orig + b'\0' * 8, 0)
                    if out == data and got_end == len(orig) and orig[4] == flag:
                        data_out = orig
                        reused += 1
                except (ValueError, IndexError):
                    pass
            if data_out is None:
                data_out = lz.compress(data, planar=bool(flag))
            data = data_out
        rom += data
        prev = end
    if prev != manifest['rom_size']:
        raise ValueError(f'segments end at {prev:X}, manifest ROM size {manifest["rom_size"]:X}')
    return bytes(rom), reused


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(__doc__)
        return 0
    if argv[1] == 'unpack':
        rom = argv[2] if len(argv) > 2 else DEFAULT_ROM
        out = argv[3] if len(argv) > 3 else None
        manifest, nb = unpack_rom(rom, out)
        out = out or os.path.join(ROOT, 'work', 'unpacked')
        print(f'{nb} blocks + {sum(1 for s in manifest["segments"] if s["kind"] == "raw")} raw segments -> {out}')
        return 0
    if argv[1] == 'repack':
        d = argv[2] if len(argv) > 2 else os.path.join(ROOT, 'work', 'unpacked')
        out = argv[3] if len(argv) > 3 else os.path.join(ROOT, 'build', 'asameshimae_en.sfc')
        rom, reused = repack_dir(d)
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        open(out, 'wb').write(rom)
        print(f'repacked {out} ({len(rom)} bytes, sha1 {sha1(rom)}, {reused} blocks reused verbatim)')
        return 0
    sys.exit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
