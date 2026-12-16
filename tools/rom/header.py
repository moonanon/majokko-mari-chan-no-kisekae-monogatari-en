#!/usr/bin/env python3
"""Print a Game Boy / Game Boy Color cartridge header and check its checksums.

    python3 -I tools/rom/header.py [rom]      # rom defaults to the original in roms/
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROM = REPO / 'roms' / 'Majokko Mari-chan no Kisekae Monogatari (Japan) (Rev 1) (SGB Enhanced) (GB Compatible).gbc'
CART = {0x00: 'ROM', 0x01: 'MBC1', 0x02: 'MBC1+RAM', 0x03: 'MBC1+RAM+BATTERY', 0x13: 'MBC3+RAM+BATTERY',
        0x19: 'MBC5', 0x1A: 'MBC5+RAM', 0x1B: 'MBC5+RAM+BATTERY', 0x1C: 'MBC5+RUMBLE', 0xFC: 'POCKET CAMERA'}


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROM
    d = path.read_bytes()
    title = d[0x134:0x143].split(b'\0')[0].decode('latin1')
    x = 0
    for b in d[0x134:0x14D]:
        x = (x - b - 1) & 0xFF
    glob = (sum(d) - d[0x14E] - d[0x14F]) & 0xFFFF
    print(f'title      {title!r}')
    print(f'CGB flag   {d[0x143]:#04x}   SGB flag {d[0x146]:#04x}   licensee old {d[0x14B]:#04x}')
    print(f'cart type  {d[0x147]:#04x} {CART.get(d[0x147], "?")}')
    print(f'ROM size   {32 << d[0x148]} KiB   RAM code {d[0x149]}   dest {d[0x14A]}   version {d[0x14C]}')
    print(f'header sum {d[0x14D]:#04x} (computed {x:#04x}) {"OK" if x == d[0x14D] else "BAD"}')
    print(f'global sum {d[0x14E] << 8 | d[0x14F]:#06x} (computed {glob:#06x}) {"OK" if glob == d[0x14E] << 8 | d[0x14F] else "BAD"}')


if __name__ == '__main__':
    main()
