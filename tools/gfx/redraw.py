#!/usr/bin/env python3
"""Step 5: the pictures with Japanese lettering, redrawn in English. Run by tools/text/insert.py on the expanded ROM
(after screens.py); nothing here is game art: the title lettering is drawn from src/font/Fredoka.ttf and the narrow
label font, over the original picture read from the player's ROM at build time.

    /usr/bin/python3 -I tools/gfx/redraw.py --preview DIR    # original and English title logo, 3x, as PNGs

- Drawing (omake) menu: its eight labels are font glyphs copied one by one into tiles by bank 36 (`ld hl,glyph;
  ld de,vram; call 1b66` at 36:40cd-41c8), shown by the raw 32x21 map at 36:424f. The copies become far copies of
  narrow-font strips (bank GFX_BANK) into the same tile codes, and the map rows get the new codes.
- Title logo: rows 1-7 of the title map 87:50fd use tiles 02-73 of block 87:45b6 (to 0x9000) only. The new logo is
  drawn over the original picture, cut into tiles, and the tiles, map and CGB attribute map (block 47:411b, the title
  is its second half, d400) are recompressed into GFX_BANK and repointed.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools' / 'gfx'), str(ROOT / 'tools' / 'text')]
import lz  # noqa: E402
import narrow  # noqa: E402

GFX_BANK = 246
FONT = ROOT / 'src' / 'font' / 'Fredoka.ttf'


def off(bank: int, addr: int) -> int:
    return bank * 0x4000 + addr - 0x4000 if bank else addr


def put(rom: bytearray, at: int, data: bytes, expect: bytes | None = None) -> None:
    if expect is not None:
        assert rom[at:at + len(expect)] == expect, f'unexpected bytes at {at:#x}: {rom[at:at + len(expect)].hex()}'
    rom[at:at + len(data)] = data


class Space:
    '''Free space in GFX_BANK, from 0x4001 (byte 0 holds the bank number).'''
    def __init__(self, rom: bytearray):
        self.rom, self.at = rom, 0x4001
        assert rom[off(GFX_BANK, 0x4000)] == GFX_BANK and set(rom[off(GFX_BANK, 0x4001):off(GFX_BANK + 1, 0x4000)]) == {0xff}

    def add(self, data: bytes) -> int:
        at = self.at
        assert at + len(data) <= 0x8000, 'GFX_BANK is full'
        put(self.rom, off(GFX_BANK, at), data)
        self.at += len(data)
        return at


# --- Drawing menu ------------------------------------------------------------------------------------------------

OMAKE_LABELS = ('Erase', 'Zoom', 'Copy', 'Import', 'Save', 'Load', 'Print', 'Back')   # rows 1, 3, .. 15
OMAKE_MAP = 0x424f                  # 36: raw, 32 bytes a row
OMAKE_COPIES = (0x40cd, 0x41c9)     # 36: the glyph copies, 28 x (ld hl; ld de; call 1b66)
OMAKE_CODES = [*range(0x44, 0x4d), *range(0x52, 0x5c), *range(0x30, 0x34), *range(0x08, 0x0b), 0x5c, 0x5d]
OMAKE_BLANK = 0x40


def omake(rom: bytearray, space: Space, copy: int) -> None:
    a, b = off(36, OMAKE_COPIES[0]), off(36, OMAKE_COPIES[1])
    assert rom[a:a + 9] == bytes.fromhex('21 15 31 11 40 94 cd 66 1b') and rom[b:b + 2] == b'\x3e\x34'
    pool, code = list(OMAKE_CODES), bytearray()
    for i, text in enumerate(OMAKE_LABELS):
        cells = (narrow.width(text) + 1 + 7) // 8
        assert cells <= 4, text
        tiles = narrow.strip(cells, [(text, 1)])
        row = 1 + 2 * i
        m = off(36, OMAKE_MAP) + 32 * row
        above = bytes(rom[m - 31:m - 27])                                # voicing marks only: row 0 is a stripe
        put(rom, m - 31, bytes(OMAKE_BLANK if c in (0x5c, 0x5d) else c for c in above))
        mine = [pool.pop(0) for _ in range(cells)]
        put(rom, m + 1, bytes(mine) + bytes([OMAKE_BLANK]) * (4 - cells))
        src = space.add(tiles)
        # one far copy per run of consecutive codes
        j = 0
        while j < cells:
            k = j
            while k + 1 < cells and mine[k + 1] == mine[k] + 1:
                k += 1
            vram, at, n = 0x9000 + 16 * mine[j], src + 16 * j, k - j + 1
            code += bytes((0x3e, GFX_BANK, 0x21, at & 0xff, at >> 8, 0x11, vram & 0xff, vram >> 8, 0x06, n,
                           0xcd, copy & 0xff, copy >> 8))
            j = k + 1
    assert len(code) <= b - a, len(code)
    put(rom, a, bytes(code) + bytes(b - a - len(code)))


# --- Title logo --------------------------------------------------------------------------------------------------

TITLE_TILES, TITLE_MAP, ATTRS = (87, 0x45b6), (87, 0x50fd), (47, 0x411b)
TITLE_CODES = range(0x02, 0x74)
PINK_TILE = 0x01
# the title's CGB background palettes (from a state): colour ids are (palette, index) pairs mapped to names
PALS = {0: ('W', 'LG', 'DG', 'K'), 1: ('W', 'OR', 'OL', 'K'), 2: ('W', 'PK', 'PU', 'K'), 3: ('W', 'BE', 'RD', 'K')}
RGB = {'W': (255, 255, 255), 'LG': (172, 172, 172), 'DG': (90, 90, 90), 'K': (0, 0, 0), 'OR': (255, 156, 82),
       'OL': (189, 197, 90), 'PK': (238, 164, 230), 'PU': (98, 82, 131), 'BE': (197, 172, 164), 'RD': (222, 57, 49)}


def tile_px(t: bytes) -> list[list[int]]:
    return [[(t[2 * y] >> (7 - x) & 1) | (t[2 * y + 1] >> (7 - x) & 1) << 1 for x in range(8)] for y in range(8)]


def px_tile(p: list[list[int]]) -> bytes:
    out = bytearray()
    for row in p:
        out += bytes((sum((v & 1) << (7 - x) for x, v in enumerate(row)), sum((v >> 1) << (7 - x) for x, v in enumerate(row))))
    return bytes(out)


def original_title(rom: bytes):
    tiles = lz.decompress(rom, off(*TITLE_TILES))[0]
    tmap = lz.decompress(rom, off(*TITLE_MAP))[0]
    attrs = lz.decompress(rom, off(*ATTRS))[0]
    return bytearray(tiles), bytearray(tmap), bytearray(attrs)


def render(tiles: bytes, tmap: bytes, attrs: bytes, rows: int = 18, hi: bytes = b'') -> list[list[str]]:
    '''Colour names of the top `rows` map rows (20 wide); codes 80-ff come from `hi` (block 87:4bdd) if given.'''
    img = [[''] * 160 for _ in range(8 * rows)]
    for r in range(rows):
        for c in range(20):
            code, a = tmap[32 * r + c], attrs[0x400 + 32 * r + c]
            t = tiles[16 * code:16 * code + 16] if code < 0x80 else hi[16 * (code - 0x80):16 * (code - 0x80) + 16]
            px = tile_px(t if len(t) == 16 else bytes(16))
            for y in range(8):
                for x in range(8):
                    img[8 * r + y][8 * c + x] = PALS[a & 7][px[y][x]]
    return img


def mask_text(text: str, size: int, weight: str = 'Bold', spacing: int = 0):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_name(weight)
    w = int(f.getlength(text)) + 4 + spacing * len(text)
    im = Image.new('1', (w, size * 2), 0)
    d = ImageDraw.Draw(im)
    x = 2
    for ch in text:
        d.text((x, 0), ch, font=f, fill=1)
        x += f.getlength(ch) + spacing
    box = im.getbbox()
    im = im.crop(box)
    return [[im.getpixel((x, y)) for x in range(im.width)] for y in range(im.height)]


def dilate(m: set) -> set:
    return {(x + dx, y + dy) for x, y in m for dx in (-1, 0, 1) for dy in (-1, 0, 1)}


def title_logo(img: list[list[str]]) -> list[list[str]]:
    '''Draw the English logo over rows 1-7 of the original title picture (colour names, 160 px wide).'''
    out = [row[:] for row in img]
    # clear the old logo: pink sky, and in row 7 continue the heart from the first row below it
    for y in range(8, 64):
        for x in range(160):
            out[y][x] = img[64][x] if y >= 56 and img[64][x] in ('W', 'PK') else 'PK'
    # the cloud plaque
    cloud = set()
    for y in range(22, 58):
        for x in range(11, 149):
            cloud.add((x, y))
    import math
    bumps = [(x, 22, 4) for x in range(16, 146, 10)] + [(x, 57, 4) for x in range(18, 146, 14)] + \
            [(11, y, 5) for y in range(25, 55, 9)] + [(148, y, 5) for y in range(25, 55, 9)]
    for cx, cy, r in bumps:
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if math.hypot(x - cx, y - cy) <= r + 0.3:
                    cloud.add((x, y))
    cloud = {(x, y) for x, y in cloud if 1 <= x < 159 and 13 <= y < 63}
    ring = dilate(cloud) - cloud
    for x, y in cloud:
        out[y][x] = 'W'
    for x, y in ring:
        if 0 <= x < 160 and 8 <= y < 64:
            out[y][x] = 'PU'
    # soft pink shadow inside the bottom of the plaque (rows 5-7 are palette 2)
    for x, y in cloud:
        if y >= 40 and (x, y + 2) not in cloud and (x + y) % 2 == 0:
            out[y][x] = 'PK'
        if y >= 40 and (x, y + 1) not in cloud:
            out[y][x] = 'PK'

    def stamp(mask, x0, y0, fill, edge, shadow=None):
        pts = {(x0 + x, y0 + y) for y, row in enumerate(mask) for x, v in enumerate(row) if v}
        if shadow:
            for x, y in dilate(pts):
                out[y + 1][x + 1] = shadow
        for x, y in dilate(pts) if edge else ():
            out[y][x] = edge
        for x, y in pts:
            out[y][x] = fill(x, y)
        return pts

    big = mask_text('Dress-Up', 24, spacing=1)
    x0 = (160 - len(big[0])) // 2
    stamp(big, x0, 21, lambda x, y: 'OR' if 24 <= y < 40 else 'PK', 'K')
    story = mask_text('Story', 19, spacing=1)
    sx = (160 - len(story[0]) - 12) // 2
    stamp(story, sx, 42, lambda x, y: 'K', None, shadow='PK')
    heart = ['.##.##.', '#######', '#######', '.#####.', '..###..', '...#...']
    hm = [[c == '#' for c in r] for r in heart]
    stamp(hm, sx + len(story[0]) + 4, 47, lambda x, y: 'PK', 'K')
    # the small line over the plaque, white with a black edge
    small = 'Little Witch Mari\'s'
    w = narrow.width(small)
    canvas = [[0] * (w + 2) for _ in range(8)]
    narrow.draw(canvas, small, 0)
    sm = [row[:w] for row in canvas[:7]]
    stamp(sm, (160 - w) // 2, 9, lambda x, y: 'W', 'K')
    return out


def cut_title(rom: bytes, new: list[list[str]], tiles: bytearray, tmap: bytearray, attrs: bytearray) -> None:
    '''Turn rows 1-7 of `new` into tiles 02-73, the map and the attributes (in place).'''
    order = (2, 1, 0, 3)
    made, pool = {}, list(TITLE_CODES)
    pink = tile_px(tiles[16 * PINK_TILE:16 * PINK_TILE + 16])
    for r in range(1, 8):
        for c in range(20):
            cell = [new[8 * r + y][8 * c:8 * c + 8] for y in range(8)]
            colours = {v for row in cell for v in row}
            pal = next((p for p in order if colours <= set(PALS[p])), None)
            assert pal is not None, f'title cell {r},{c} mixes {colours}'
            px = [[PALS[pal].index(v) for v in row] for row in cell]
            if pal == 2 and px == pink:
                code = PINK_TILE
            else:
                t = px_tile(px)
                if t not in made:
                    assert pool, 'title logo needs more than 114 tiles'
                    made[t] = pool.pop(0)
                    tiles[16 * made[t]:16 * made[t] + 16] = t
                code = made[t]
            tmap[32 * r + c] = code
            attrs[0x400 + 32 * r + c] = attrs[0x400 + 32 * r + c] & ~7 | pal
    for code in pool:
        tiles[16 * code:16 * code + 16] = bytes(16)


def title(rom: bytearray, space: Space) -> None:
    tiles, tmap, attrs = original_title(rom)
    new = title_logo(render(tiles, tmap, attrs, 9))
    cut_title(rom, new, tiles, tmap, attrs)
    t = space.add(lz.compress(bytes(tiles)))
    m = space.add(lz.compress(bytes(tmap)))
    a = space.add(lz.compress(bytes(attrs)))
    for (bank, addr), site, at in ((TITLE_TILES, 0x6250, t), (TITLE_MAP, 0x627c, m)):
        put(rom, off(87, site), bytes((0x21, at & 0xff, at >> 8, 0x0e, GFX_BANK)),
            bytes((0x21, addr & 0xff, addr >> 8, 0x0e, bank)))
    table = off(47, 0x4049)
    n = 0
    for i in range(0, 0x30, 3):
        if rom[table + i:table + i + 3] == bytes((ATTRS[1] & 0xff, ATTRS[1] >> 8, ATTRS[0])):
            put(rom, table + i, bytes((a & 0xff, a >> 8, GFX_BANK)))
            n += 1
    assert n >= 1


# --- Movie poster (picture 0xe1, Sakuragi's movie date, scene 103:6902) ------------------------------------------

# Picture 0xe1 exists twice: CGB tiles 106:6654 + map 75:6f15 (tables 48:402c and 49:402c, entry 0xe1; the scene's
# own call at 103:6910 passes the same pointers), DMG tiles 115:770c + map 114:4ebe (bank 125 tables 402c and 434b).
# CGB attributes: picture n is quarter n % 4 (0x200 bytes each) of the block at table 51:4049 entry n // 4.
POSTER = 0xe1
POSTER_ROWS = range(6, 9)            # map rows under the old katakana: the banner fills them edge to edge
POSTER_PAL = 7                       # CGB: white, orange, purple, yellow
POSTER_CGB = {'edge': 0, 'fill': 2, 'shadow': 1, 'text': 3}
POSTER_DMG = {'edge': 0, 'fill': 3, 'shadow': 2, 'text': 0}
POSTER_SETS = (  # (tile table, map table): bank, table address, tile/map load address
    ((48, 0x402c), (49, 0x402c)),
    ((125, 0x402c), (125, 0x434b)),
)
POSTER_SCENE = (103, 0x6910)         # ld hl,tiles; ld b,bank; ld de,map; ld c,bank; call 1beb
POSTER_ATTRS = (51, 0x4049)


def entry(rom: bytes, bank: int, table: int, n: int) -> tuple[int, int, int]:
    '''-> (file offset of the 3-byte entry, bank, address).'''
    at = off(bank, table) + 3 * n
    return at, rom[at + 2], rom[at] | rom[at + 1] << 8


def poster_banner(colours: dict) -> list[list[int]]:
    '''The 160x24 banner (colour indices) that replaces map rows 6-8.'''
    img = [[colours['fill']] * 160 for _ in range(24)]
    img[0] = [colours['edge']] * 160
    img[23] = [colours['edge']] * 160
    m = mask_text('VERSAILLES', 20, spacing=2)
    x0, y0 = (160 - len(m[0])) // 2, (24 - len(m)) // 2
    x0 = 8 * round(x0 / 8)          # start on a tile edge: one column fewer to cut (the tile budget is tight)
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                img[y0 + y + 1][x0 + x + 1] = colours['shadow']
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                img[y0 + y][x0 + x] = colours['text']
    return img


def poster_cut(tiles: bytearray, tmap: bytearray, colours: dict) -> None:
    '''Draw the banner into map rows 6-8, reusing tile codes no other row of the picture uses (in place).'''
    rows = [r for r in range(16) if r not in POSTER_ROWS]
    keep = {tmap[32 * r + c] for r in rows for c in range(32)}
    pool = [c for c in range(0x80) if c not in keep]
    img, made = poster_banner(colours), {}
    for i, r in enumerate(POSTER_ROWS):
        for c in range(20):
            t = px_tile([img[8 * i + y][8 * c:8 * c + 8] for y in range(8)])
            if t not in made:
                assert pool, 'poster banner needs more tiles than the picture frees'
                made[t] = pool.pop(0)
                tiles[16 * made[t]:16 * made[t] + 16] = t
            tmap[32 * r + c] = made[t]


def poster_blocks(rom: bytes):
    '''-> [(tiles, map, colours, tile entry, map entry)] for the CGB and DMG copies, and the attribute block.'''
    out = []
    for ((tb, tt), (mb, mt)), colours in zip(POSTER_SETS, (POSTER_CGB, POSTER_DMG)):
        te, me = entry(rom, tb, tt, POSTER), entry(rom, mb, mt, POSTER)
        tiles = bytearray(lz.decompress(rom, off(te[1], te[2]))[0])
        tmap = bytearray(lz.decompress(rom, off(me[1], me[2]))[0])
        out.append((tiles, tmap, colours, te, me))
    ae = entry(rom, *POSTER_ATTRS, POSTER // 4)
    attrs = bytearray(lz.decompress(rom, off(ae[1], ae[2]))[0])
    return out, attrs, ae


def poster_attrs(attrs: bytearray) -> None:
    base = 0x200 * (POSTER % 4)
    for r in POSTER_ROWS:
        for c in range(20):
            attrs[base + 32 * r + c] = attrs[base + 32 * r + c] & ~7 | POSTER_PAL


def poster(rom: bytearray, space: Space) -> None:
    sets, attrs, ae = poster_blocks(rom)
    for k, (tiles, tmap, colours, te, me) in enumerate(sets):
        old_tiles, old_map = (te[1], te[2]), (me[1], me[2])
        poster_cut(tiles, tmap, colours)
        t = space.add(lz.compress(bytes(tiles)))
        m = space.add(lz.compress(bytes(tmap)))
        for (at, _, _), a in ((te, t), (me, m)):
            put(rom, at, bytes((a & 0xff, a >> 8, GFX_BANK)))
        if k == 0:
            hl, b, de, c = old_tiles[1], old_tiles[0], old_map[1], old_map[0]
            put(rom, off(*POSTER_SCENE), bytes((0x21, t & 0xff, t >> 8, 0x06, GFX_BANK, 0x11, m & 0xff, m >> 8, 0x0e,
                                                GFX_BANK)),
                bytes((0x21, hl & 0xff, hl >> 8, 0x06, b, 0x11, de & 0xff, de >> 8, 0x0e, c)))
    poster_attrs(attrs)
    a = space.add(lz.compress(bytes(attrs)))
    put(rom, ae[0], bytes((a & 0xff, a >> 8, GFX_BANK)))


# --- Town map: the sweets shop sign ----------------------------------------------------------------------------
# The shop's sign on the town map (甘味, "sweets") is eight tiles, 84-87 and 91-94 of the 2048-byte tile block that
# the town maps load at 9000: two copies, CGB 47:6248 (table entries at 38:43cf x3 and 38:458f x2) and a second one at
# file 0x4f3dc. The English sign is "SWEET" in 3x5 letters, light on the sign's dark band (W is 5 px wide). The recompressed
# streams are no longer than the originals, so they are written over them and nothing is repointed.
SIGN_BLOCKS = (0x2f * 0x4000 - 0x4000 + 0x6248, 0x4f3dc)
SIGN_TILES = (84, 85, 86, 87, 91, 92, 93, 94)
SIGN_BAND = (5, 28, 4, 10)  # x0, x1, y0, y1 of the dark band inside the 32x16 sign area (inclusive)
LETTERS = {'S': ('XXX', 'X..', 'XXX', '..X', 'XXX'), 'W': ('X...X', 'X...X', 'X.X.X', 'X.X.X', '.X.X.'),
           'E': ('XXX', 'X..', 'XXX', 'X..', 'XXX'), 'T': ('XXX', '.X.', '.X.', '.X.', '.X.')}


def town_sign_tiles(data: bytearray, word: str = 'SWEET') -> None:
    def put_px(x: int, y: int, v: int) -> None:
        t = SIGN_TILES[(y // 8) * 4 + x // 8]
        r, b = t * 16 + (y % 8) * 2, 7 - x % 8
        data[r] = data[r] & ~(1 << b) | (v & 1) << b
        data[r + 1] = data[r + 1] & ~(1 << b) | (v >> 1) << b
    x0, x1, y0, y1 = SIGN_BAND
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            put_px(x, y, 3)
    width = sum(len(LETTERS[ch][0]) + 1 for ch in word) - 1
    at = x0 + (x1 - x0 + 1 - width) // 2
    top = y0 + (y1 - y0 + 1 - 5) // 2
    for ch in word:
        for dy, row in enumerate(LETTERS[ch]):
            for dx, c in enumerate(row):
                if c == 'X':
                    put_px(at + dx, top + dy, 0)
        at += len(LETTERS[ch][0]) + 1


def town_sign(rom: bytearray) -> None:
    for at in SIGN_BLOCKS:
        old = lz.decompress(bytes(rom), at)
        data = bytearray(old[0])
        town_sign_tiles(data)
        new = lz.compress(bytes(data))
        assert len(new) <= old[1] - at, f'sign stream at {at:#x} grew: {len(new)} > {old[1] - at}'
        put(rom, at, new)


# The 大王 ("great king", a ramen shop's name) sign on the downtown block with the teddy-bear building: tiles 78-80 over
# 91-93 of the town block at 47:5b24 (CGB) and its second copy at file 0x4ea64 (tiles 78-92 and the sign's column of
# 93 are the same there). The letters sit on the dark band of rows 8-12 (tiles 91-93), x 2-16 of the 24 px sign; the
# dotted frame's two side columns become band so "KING" (14 px, 4 px N) fits. RAMEN (21 px at 3x5 with a 5 px M) does not.
KING_BLOCKS = (0x2f * 0x4000 - 0x4000 + 0x5b24, 0x4ea64)
KING_TILES = (91, 92, 93)
KING_LETTERS = {'K': ('X.X', 'X.X', 'XX.', 'X.X', 'X.X'), 'I': ('X',) * 5,
                'N': ('X..X', 'XX.X', 'X.XX', 'X..X', 'X..X'), 'G': ('XXX', 'X..', 'X.X', 'X.X', 'XXX')}


def king_sign_tiles(data: bytearray, word: str = 'KING') -> None:
    def put_px(x: int, y: int, v: int) -> None:
        t = KING_TILES[x // 8]
        r, b = t * 16 + y * 2, 7 - x % 8
        data[r] = data[r] & ~(1 << b) | (v & 1) << b
        data[r + 1] = data[r + 1] & ~(1 << b) | (v >> 1) << b
    for y in range(5):
        for x in range(2, 17):
            put_px(x, y, 2)
    width = sum(len(KING_LETTERS[ch][0]) + 1 for ch in word) - 1
    at = 2 + (15 - width) // 2
    for ch in word:
        for dy, row in enumerate(KING_LETTERS[ch]):
            for dx, c in enumerate(row):
                if c == 'X':
                    put_px(at + dx, dy, 0)
        at += len(KING_LETTERS[ch][0]) + 1


def king_sign(rom: bytearray) -> None:
    for at in KING_BLOCKS:
        old = lz.decompress(bytes(rom), at)
        data = bytearray(old[0])
        king_sign_tiles(data)
        new = lz.compress(bytes(data))
        assert len(new) <= old[1] - at, f'sign stream at {at:#x} grew: {len(new)} > {old[1] - at}'
        put(rom, at, new)


def patch(rom: bytearray, copy: int) -> None:
    space = Space(rom)
    omake(rom, space, copy)
    title(rom, space)
    poster(rom, space)
    town_sign(rom)
    king_sign(rom)


def preview(rom: bytes, out: Path) -> None:
    from PIL import Image
    tiles, tmap, attrs = original_title(rom)
    hi = lz.decompress(rom, off(87, 0x4bdd))[0]
    jp = render(tiles, tmap, attrs, 18, hi)
    en = title_logo(render(tiles, tmap, attrs, 9))
    t2, m2, a2 = bytearray(tiles), bytearray(tmap), bytearray(attrs)
    cut_title(rom, en, t2, m2, a2)
    en = render(t2, m2, a2, 18, hi)
    out.mkdir(parents=True, exist_ok=True)
    for name, img in (('title_jp', jp), ('title_en', en)):
        im = Image.new('RGB', (160, len(img)))
        im.putdata([RGB[v] for row in img for v in row])
        im.resize((480, 3 * len(img)), Image.NEAREST).save(out / f'{name}.png')
    # poster: CGB with the scene's palettes (read from a state), DMG in four greys
    cgb = {3: ((255, 255, 255), (255, 123, 82), (106, 41, 123), (156, 32, 74)),
           4: ((255, 255, 255), (98, 230, 98), (106, 41, 123), (255, 123, 82)),
           5: ((255, 255, 255), (98, 230, 98), (106, 41, 123), (255, 255, 0)),
           6: ((255, 255, 255), (255, 123, 82), (82, 41, 164), (255, 255, 0)),
           7: ((255, 255, 255), (255, 123, 82), (106, 41, 123), (255, 255, 0))}
    grey = ((255, 255, 255), (172, 172, 172), (90, 90, 90), (0, 0, 0))
    sets, attrs, _ = poster_blocks(rom)
    for k, (tiles, tmap, colours, _, _) in enumerate(sets):
        for side in ('jp', 'en'):
            t, m, a = bytearray(tiles), bytearray(tmap), bytearray(attrs)
            if side == 'en':
                poster_cut(t, m, colours)
                poster_attrs(a)
            im = Image.new('RGB', (160, 80))
            for r in range(10):
                for c in range(20):
                    pal = cgb.get(a[0x200 * (POSTER % 4) + 32 * r + c] & 7, grey) if k == 0 else grey
                    px = tile_px(t[16 * m[32 * r + c]:16 * m[32 * r + c] + 16])
                    for y in range(8):
                        for x in range(8):
                            im.putpixel((8 * c + x, 8 * r + y), pal[px[y][x]])
            im.resize((480, 240), Image.NEAREST).save(out / f'poster_{"cgb" if k == 0 else "dmg"}_{side}.png')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--preview', type=Path, required=True)
    a = ap.parse_args()
    import dump_script as ds
    preview(ds.load_rom(ds.ORIG), a.preview)
