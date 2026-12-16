"""Game Boy Color graphics: 2bpp tiles, tilemaps with CGB attributes, palettes, and whole screens from Mesen states.

VRAM as Mesen stores it (state field `videoRam`, 16 KiB): bank 0 at 0x0000, bank 1 at 0x2000, both mapped at CPU
0x8000. A BG map byte at 0x9800/0x9c00 in bank 0 is the tile number; the same address in bank 1 is its attribute
(bits 0-2 palette, 3 tile VRAM bank, 5 x-flip, 6 y-flip, 7 priority). LCDC bit 4 picks the tile addressing:
1 = 0x8000 unsigned, 0 = 0x9000 signed (tiles 0x80-0xff at 0x8800).
"""

from PIL import Image

GRAY = [(255, 255, 255), (170, 170, 170), (85, 85, 85), (0, 0, 0)]


def rgb555(word):
    r, g, b = word & 31, word >> 5 & 31, word >> 10 & 31
    return (r * 255 // 31, g * 255 // 31, b * 255 // 31)


def palettes(raw):
    """64 bytes of CGB palette RAM -> 8 palettes of 4 RGB colours."""
    cols = [rgb555(raw[i] | raw[i + 1] << 8) for i in range(0, 64, 2)]
    return [cols[i:i + 4] for i in range(0, 32, 4)]


def tile_pixels(data, off=0):
    """16 bytes of 2bpp -> 64 colour indices."""
    px = []
    for y in range(8):
        lo, hi = data[off + 2 * y], data[off + 2 * y + 1]
        for x in range(8):
            px.append((lo >> (7 - x) & 1) | (hi >> (7 - x) & 1) << 1)
    return px


def put_tile(img, data, off, x0, y0, pal=GRAY, xflip=False, yflip=False):
    px = tile_pixels(data, off) if off + 16 <= len(data) else [0] * 64
    for y in range(8):
        for x in range(8):
            c = px[y * 8 + x]
            img.putpixel((x0 + (7 - x if xflip else x), y0 + (7 - y if yflip else y)), pal[c])


def sheet(data, cols=16, pal=GRAY, scale=1):
    """Tile data -> a sheet image, `cols` tiles wide (grayscale unless a palette is given)."""
    n = max(1, len(data) // 16)
    rows = (n + cols - 1) // cols
    img = Image.new('RGB', (cols * 8, rows * 8), (255, 0, 255))
    for t in range(n):
        put_tile(img, data, t * 16, t % cols * 8, t // cols * 8, pal)
    return img.resize((img.width * scale, img.height * scale), Image.NEAREST) if scale > 1 else img


def tile_offset(tile, unsigned):
    """VRAM offset (0-0x1fff) of tile number `tile` under LCDC.4 addressing."""
    if unsigned or tile >= 0x80:
        return tile * 16
    return 0x1000 + tile * 16


def render_map(vram, map_off, unsigned, pals=None, width=32, height=32, attrs=True):
    """A 32x32 BG map from VRAM (map_off = 0x1800 or 0x1c00) -> full 256x256 image."""
    img = Image.new('RGB', (width * 8, height * 8))
    for ty in range(height):
        for tx in range(width):
            i = map_off + ty * 32 + tx
            t = vram[i]
            a = vram[0x2000 + i] if attrs and len(vram) > 0x2000 else 0
            bank = 0x2000 if a & 8 else 0
            pal = pals[a & 7] if pals else GRAY
            put_tile(img, vram, bank + tile_offset(t, unsigned), tx * 8, ty * 8, pal, bool(a & 0x20), bool(a & 0x40))
    return img


def render_tilemap_block(tilemap, vram, unsigned, pals=None, width=32, attr_map=None):
    """A decompressed tilemap block (row-major, `width` tiles wide) drawn with the tiles in a VRAM image."""
    height = (len(tilemap) + width - 1) // width
    img = Image.new('RGB', (width * 8, height * 8))
    for i, t in enumerate(tilemap):
        a = attr_map[i] if attr_map and i < len(attr_map) else 0
        bank = 0x2000 if a & 8 else 0
        pal = pals[a & 7] if pals else GRAY
        put_tile(img, vram, bank + tile_offset(t, unsigned), i % width * 8, i // width * 8, pal,
                 bool(a & 0x20), bool(a & 0x40))
    return img


def state_screen(state):
    """A Mesen state dict (tools/emu/mss.load) -> dict(vram, bg_pals, obj_pals, lcdc, scx, scy, wx, wy)."""
    g = lambda k: state[k][0] if k in state else 0
    return {'vram': state['videoRam'], 'bg_pals': palettes(state['ppu.cgbBgPalettes']),
            'obj_pals': palettes(state['ppu.cgbObjPalettes']), 'lcdc': g('ppu.control'), 'scx': g('ppu.scrollX'),
            'scy': g('ppu.scrollY'), 'wx': g('ppu.windowX'), 'wy': g('ppu.windowY'), 'oam': state.get('spriteRam')}


def render_state_maps(st):
    """Both full BG maps of a state with its palettes -> (map 0x9800 image, map 0x9c00 image)."""
    unsigned = bool(st['lcdc'] & 0x10)
    return (render_map(st['vram'], 0x1800, unsigned, st['bg_pals']),
            render_map(st['vram'], 0x1c00, unsigned, st['bg_pals']))


def vram_sheet(vram, pal=GRAY):
    """All 768 tiles of both VRAM banks: bank 0 0x8000-0x97ff on the left, bank 1 on the right (16 tiles wide each)."""
    a, b = sheet(vram[:0x1800], 16, pal), sheet(vram[0x2000:0x3800], 16, pal)
    img = Image.new('RGB', (a.width * 2 + 8, a.height), (255, 0, 255))
    img.paste(a, (0, 0)); img.paste(b, (a.width + 8, 0))
    return img
