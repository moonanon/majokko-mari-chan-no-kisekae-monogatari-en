"""Variable-width text for the bank 0 text engine (dialogue/system boxes).

The engine gives every cell of the 3x18 box its own tile (slots 0xCA-0xFF, VRAM 0x8CA0 + 16*cell; the cell's VRAM
offset is kept big-endian in ce03:ce04) and copied one font tile per glyph at 0x1f07. The patch jumps from 0x1f07 to
a routine that ORs the glyph into the current tile and the next one at a pixel offset, then advances by the glyph's
width. The pixel offset (0-7) lives in the low nibble of ce04, which the engine always leaves 0: every line start,
page break and box reset writes ce04 whole, so the offset resets with it.

Free space used: bank 0 0x3dc5-0x3fff (font slots 0xf4-0xff are never drawn, then the 0xff tail).
  0x3dc5  routine
  0x3f00  width table, one byte per glyph code
"""

HOOK = 0x1f07          # start of the original glyph copy (E = glyph code)
CODE = 0x3dc5
WIDTHS = 0x3f00
ROW_RESET = 0x1c8d     # `ld (ce07),a` in the engine's box-opening step
FONT = 0x2e85
CE03, CE04, CE05, CE06, CE08 = 0xce03, 0xce04, 0xce05, 0xce06, 0xce08


def _asm(org: int) -> bytes:
    out, labels, fix = bytearray(), {}, []

    def emit(*b):
        out.extend(b)

    def w(n):
        return (n & 0xff, n >> 8)

    def label(name):
        labels[name] = org + len(out)

    def jr(op, name):
        emit(op, 0); fix.append((len(out) - 1, name))

    def wait_vram(name):
        emit(0xf3); label(name); emit(0xf0, 0x41, 0xcb, 0x4f); jr(0x20, name)   # di; ldh a,(STAT); bit 1,a; jr nz

    emit(0x7b, 0x6f, 0x26, WIDTHS >> 8, 0x7e, 0x4f)        # ld a,e; ld l,a; ld h,hi(W); ld a,(hl); ld c,a  (c = width)
    emit(0xfa, *w(CE04), 0xe6, 0x0f, 0x47)                 # ld a,(ce04); and 0f; ld b,a                 (b = shift)
    emit(0xc5)                                             # push bc
    emit(0x6b, 0x26, 0x00, 0x29, 0x29, 0x29, 0x29)         # ld l,e; ld h,0; add hl,hl x4
    emit(0x11, *w(FONT), 0x19, 0xe5)                       # ld de,FONT; add hl,de; push hl              (font row ptr)
    emit(0xfa, *w(CE04), 0xe6, 0xf0, 0x5f)                 # ld a,(ce04); and f0; ld e,a
    emit(0xfa, *w(CE03), 0x57, 0x21, *w(0x8ca0), 0x19)     # ld a,(ce03); ld d,a; ld hl,8ca0; add hl,de  (tile)
    emit(0x0e, 8)                                          # ld c,8
    label('row')
    emit(0xd1, 0x1a, 0x13, 0x13, 0xd5)                     # pop de; ld a,(de); inc de; inc de; push de
    emit(0x57, 0x1e, 0x00, 0x78, 0xa7); jr(0x28, 'nosh')   # ld d,a; ld e,0; ld a,b; and a; jr z
    label('sh')
    emit(0xcb, 0x3a, 0xcb, 0x1b, 0x3d); jr(0x20, 'sh')     # srl d; rr e; dec a; jr nz
    label('nosh')
    wait_vram('w1')
    emit(0x7e, 0xb2, 0x22, 0x7e, 0xb2, 0x22, 0xfb)         # (hl)|=d twice (both planes), hl+=2; ei
    emit(0x7b, 0xa7); jr(0x28, 'skip')                     # ld a,e; and a; jr z
    emit(0xe5, 0x7d, 0xc6, 14, 0x6f, 0x7c, 0xce, 0, 0x67)  # push hl; hl += 14 (same row, next tile)
    wait_vram('w2')
    emit(0x7e, 0xb3, 0x22, 0x7e, 0xb3, 0x77, 0xfb, 0xe1)   # (hl)|=e twice; ei; pop hl
    label('skip')
    emit(0x0d); jr(0x20, 'row')                            # dec c; jr nz
    emit(0xd1, 0xc1)                                       # pop de; pop bc
    emit(0x78, 0x81, 0x47, 0xfe, 8); jr(0x38, 'same')      # a = shift + width; cp 8; jr c
    emit(0xd6, 8, 0x47)                                    # sub 8; ld b,a
    emit(0xfa, *w(CE04), 0xe6, 0xf0, 0xc6, 0x10, 0xea, *w(CE04))   # next cell
    emit(0xfa, *w(CE03), 0xce, 0x00, 0xea, *w(CE03))
    emit(0xfa, *w(CE08), 0x3c, 0xea, *w(CE08))
    label('same')
    emit(0xfa, *w(CE04), 0xe6, 0xf0, 0xb0, 0xea, *w(CE04)) # ce04 = cell | shift
    emit(0xfa, *w(CE06), 0xc6, 1, 0xea, *w(CE06))          # string offset += 1
    emit(0xfa, *w(CE05), 0xce, 0, 0xea, *w(CE05))
    emit(0xc9)
    for at, name in fix:
        d = labels[name] - (org + at + 1)
        assert -128 <= d < 128, name
        out[at] = d & 0xff
    return bytes(out)


def patch(rom: bytearray, widths: list[int]) -> None:
    code = _asm(CODE)
    assert CODE + len(code) <= WIDTHS, len(code)
    assert all(b in (0x00, 0xff) for b in rom[CODE:0x4000]), 'VWF space in bank 0 is not free'
    rom[CODE:CODE + len(code)] = code
    rom[WIDTHS:WIDTHS + 256] = bytes(widths)
    assert rom[HOOK:HOOK + 3] == bytes((0x7b, 0xe6, 0xf0)), 'unexpected code at the glyph hook'
    rom[HOOK:HOOK + 3] = bytes((0xc3, CODE & 0xff, CODE >> 8))   # jp CODE
    # Opening a box resets everything but the row counter ce01: a prompt that is left without being closed ("Now, which
    # one should / I pick?", one row in Japanese) made the next box end before its Yes / No row. The reset of ce07 (high
    # byte of the cell index, always 0 with this patch) gives its place.
    assert rom[ROW_RESET:ROW_RESET + 3] == bytes((0xea, 0x07, 0xce)), 'unexpected code at the box reset'
    rom[ROW_RESET + 1] = 0x01
