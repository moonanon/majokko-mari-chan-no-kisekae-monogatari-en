#!/usr/bin/env python3
"""List every run of bytes the build changed outside the translated strings, their pointers and the banks' free tails.

    python3 -I tools/text/romdiff.py [--all]

Every run must be explained: a table setup (4 bytes), a menu or graphics patch, a hook. An unexplained run is a bug: a
repoint that matched bytes by coincidence inside a graphic corrupted the ending close-up this way. Prints the runs of
3 bytes or more than 4 by default (setups are 1, 2 or 4 bytes); --all prints everything.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'text'))
import dump_script as ds  # noqa: E402

d = json.loads((ROOT / 'reference/text/jp-script.json').read_text())
a = ds.load_rom(ds.ORIG)
b = (ROOT / 'build/Majokko Mari-chan no Kisekae Monogatari (English).gbc').read_bytes()
allowed = bytearray(len(a))
for loc, s in d['strings'].items():
    bk, c = ds.parse_loc(loc)
    e = ds.parse_loc(s['end'])[1]
    o = ds.file_off(bk, c)
    allowed[o:o + e - c] = b'\1' * (e - c)
for t in d['tables'].values():
    for sl in t.get('slots', []):
        o = ds.file_off(*ds.parse_loc(sl['address']))
        allowed[o:o + 2] = b'\1\1'
for bk in range(1, 128):
    blk = a[bk * 0x4000:(bk + 1) * 0x4000]
    n = len(blk) - len(blk.rstrip(b'\xff'))
    if n:
        allowed[(bk + 1) * 0x4000 - n:(bk + 1) * 0x4000] = b'\1' * n
runs = []
for i in range(0x4000, len(a)):
    if a[i] != b[i] and not allowed[i]:
        if runs and i - runs[-1][1] <= 4:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1])
show = [(s, e) for s, e in runs if '--all' in sys.argv or (e - s) not in (1, 2, 4)]
print(f'{len(runs)} runs; {len(show)} shown')
for s, e in show:
    print(f'{s // 0x4000}:{s % 0x4000 + 0x4000:04x}+{e - s}', end='  ')
print()
