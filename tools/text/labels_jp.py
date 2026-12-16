#!/usr/bin/env python3
"""Decode the game's raw tilemap labels (font codes in code banks, not in the script dump) from the original ROM.

    python3 -I tools/text/labels_jp.py          # print every label, with its dakuten composed
"""
import glob, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'text'))
import dump_script as ds  # noqa: E402

DAKU, HANDAKU = 0x8d, 0x8e
RECORDS39 = (39, 0x490f)    # 16 mark cells + 16 text cells each, one per activity/shop row
CATEGORIES = (14, 0x659a, 9)
NAMES = (14, 0x6bb8, 206, 11)


def cells(rom, dec, marks: int | None, text: int, n: int) -> str:
    out = []
    for i in range(n):
        ch = dec.get(rom[text + i], '?')
        if marks is not None and rom[marks + i] in (DAKU, HANDAKU):
            ch = unicodedata.normalize('NFC', ch + ('゙' if rom[marks + i] == DAKU else '゚'))
        out.append(ch)
    return ''.join(out)


def main() -> None:
    rom = ds.load_rom(ds.ORIG)
    dec, _ = ds.build_codec(rom)
    off = ds.file_off
    b, a, n = CATEGORIES
    for i in range(n + 1):
        o = off(b, a) + 32 * i
        print('category', i, repr(cells(rom, dec, o, o + 16, 16)))
    b, a = RECORDS39
    ptrs = [rom[off(39, 0x484f) + 2 * i] | rom[off(39, 0x484f) + 2 * i + 1] << 8 for i in range(128)]
    for i, p in enumerate(ptrs):
        if not a <= p < 0x5600: break
        o = off(39, p)
        print('activity', i, f'{p:04x}', repr(cells(rom, dec, o, o + 16, 16)))


if __name__ == '__main__':
    main()
