"""The menu screens that are not script strings: font tilemaps (LZ and raw), name entry, item and activity names,
and the save-slot / status date lines. Run by insert.py on the expanded ROM; English in src/text/labels.json and
src/text/menus.json.

The game prints these one font tile per 8-pixel cell. English labels are pre-rendered into tile strips instead
(menu labels and headings in the dialogue font, proportionally; item and activity names in a narrow font) and copied
into spare font tiles when the screen is drawn: a tilemap's strips as its LZ block starts to decompress.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools' / 'text'), str(ROOT / 'tools' / 'gfx')]
import dump_script as ds  # noqa: E402
import lz  # noqa: E402
import narrow  # noqa: E402
from gbasm import assemble  # noqa: E402

CODE_BANK, TILE_BANK, NAME_BANK, ACT_BANK, MAP_BANK = 224, 225, 230, 240, 244
DATE_BANK, DATE_AT = 247, 0x4001     # the status screen's condensed date strips: 7 weekdays, 13 weeks, 4 seasons
BANK0, BANK0_END = 0x0061, 0x0100           # free bytes between the interrupt vectors and the header
BLANK = 0x9b

CHARS = {**{str(i): i for i in range(10)}, **{chr(65 + i): 0x0a + i for i in range(26)},
         **{chr(97 + i): 0x24 + i for i in range(26)},
         "'": 0x3e, '-': 0x3f, ':': 0x41, '&': 0x44, ',': 0x97, '.': 0x98, '?': 0x8f, '!': 0x9f, ' ': BLANK,
         '♥': 0xa1, '✧': 0xa2, '💧': 0xa3, 'Ⓐ': 0xab, 'Ⓑ': 0xac}


def codes(text: str) -> bytes:
    return bytes(CHARS[c] for c in text)


def field(text: str, n: int, centre: bool = False) -> bytes:
    b = codes(text)
    assert len(b) <= n, f'{text!r} does not fit {n} cells'
    left = (n - len(b)) // 2 if centre else 0
    return bytes([BLANK]) * left + b + bytes([BLANK]) * (n - len(b) - left)


def off(bank: int, addr: int) -> int:
    return ds.file_off(bank, addr)


def put(rom: bytearray, at: int, data: bytes, expect: bytes | None = None) -> None:
    if expect is not None:
        assert rom[at:at + len(expect)] == expect, f'unexpected bytes at {at:#x}: {rom[at:at + len(expect)].hex()}'
    rom[at:at + len(data)] = data


# --- far routines ------------------------------------------------------------------------------------------------

HOOKS = ('items', 'wear', 'act', 'date29', 'date87', 'status', 'banner', 'mari', 'maps', 'cat', 'cathdr', 'time')
DATA = 0x6000                               # strip data in CODE_BANK


def bank0_code() -> tuple[bytes, dict[str, int]]:
    src = ''.join(f't_{h}:\n push hl\n ld hl,far_{h}\n jr common\n' for h in HOOKS) + '''
    common:
        ld a,($4000)
        push af
        ld a,224
        ld ($2000),a
        call jumphl
        pop af
        ld ($2000),a
        pop hl
        ret
    jumphl:
        jp hl
    copy:               ; A = bank, HL = source, DE = VRAM, B = tiles
        ld c,a
        ld a,($4000)
        push af
        ld a,c
        ld ($2000),a
    tile:
        ld c,16
    byte:
        di
    wait:
        ldh a,($41)
        and 2
        jr nz,wait
        ld a,(hl+)
        ld (de),a
        ei
        inc de
        dec c
        jr nz,byte
        dec b
        jr nz,tile
        pop af
        ld ($2000),a
        ret
    decompress:         ; hooked entry of the LZ decompressor: load a rewritten tilemap's label tiles first
        ld a,c
        cp 244
        jr nz,original
        ldh a,($c2)
        and a
        jr nz,original
        call t_maps
    original:
        ld a,($4000)
        jp $26d5
    direct:             ; hooked entry of the straight-to-VRAM decompressor (name entry, one save screen)
        ld a,c
        cp 244
        jr nz,unhooked
        call t_maps
    unhooked:
        ld a,($4000)
        jp $28b3
    '''
    code = assemble(src, BANK0, {f'far_{h}': CODE_ADDR[h] for h in HOOKS})
    labels = {f't_{h}': BANK0 + 6 * i for i, h in enumerate(HOOKS)}
    labels['copy'] = BANK0 + code.index(assemble('ld c,a\n ld a,($4000)', 0))
    labels['decompress'] = BANK0 + code.index(assemble('ld a,c\n cp 244', 0))
    labels['direct'] = BANK0 + code.rindex(assemble('ld a,c\n cp 244', 0))
    return code, labels


CODE_ADDR = {h: 0x4100 + 0x200 * i for i, h in enumerate(HOOKS + ('pick',))}      # one slot per routine in CODE_BANK
assert max(CODE_ADDR.values()) + 0x200 <= DATA

# Item list (bank 14): six names from c309, into the row buffer at c312 (15 bytes a row).
ITEMS = '''
    ld c,0
row:
    push bc
    ld a,($c309)
    add a,c
    ld e,a              ; E = name index
    ld a,c
    add a,a
    ld c,a
    ld b,0
    ld hl,vram
    add hl,bc
    ld a,(hl+)
    ld d,(hl)
    push de             ; E = name, D = VRAM high (swapped below)
    ld c,a              ; C = VRAM low
    ld a,e
    swap a
    rrca
    and 7
    add a,230
    ld b,a              ; B = bank
    ld a,e
    and 31
    add a,$50
    ld h,a
    ld l,0
    ld a,b
    ld e,c
    ld b,11
    call copy
    pop de
    pop bc
    push bc
    ld a,c
    add a,a
    ld e,a
    ld d,0
    ld hl,cells
    add hl,de
    ld e,(hl)
    inc hl
    ld d,(hl)
    ld a,c
    ld hl,first
    add a,l
    ld l,a
    ld a,0
    adc a,h
    ld h,a
    ld a,(hl)
    ld b,11
code:
    ld (de),a
    inc de
    inc a
    dec b
    jr nz,code
    pop bc
    inc c
    ld a,c
    cp 6
    jr c,row
    ret
vram:
    db $90,$94, $40,$95, $f0,$95, $a0,$96, $50,$97, $00,$88
cells:
    db $12,$c3, $21,$c3, $30,$c3, $3f,$c3, $4e,$c3, $5d,$c3
first:
    db $49,$54,$5f,$6a,$75,$80
'''

# "Currently wearing" (bank 37): the game copies the item's 32-byte record (icon cells, blank marks) to its row in the c314
# buffer, then this draws the name. HL (on the stack) and DE = the ends of the record and of the row. The copy must run in
# bank 37: this routine cannot see the record.
WEAR = '''
    ld hl,sp+4
    ld a,(hl+)
    ld h,(hl)
    ld l,a
    ld a,l
    sub $8e
    ld l,a
    ld a,h
    sbc a,$4f
    ld h,a
    add hl,hl
    add hl,hl
    add hl,hl           ; H = item index
    ld c,h
    ld a,e
    sub $34
    swap a
    rrca
    and 7
    ld b,a              ; B = row on screen
    ld hl,first
    add a,l
    ld l,a
    ld a,0
    adc a,h
    ld h,a
    ld a,(hl)           ; first tile code of the row
    push af
    push bc
    ld hl,$fff4         ; the row's text cells: 12 bytes before its end
    add hl,de
    ld b,11
code:
    ld (hl+),a
    inc a
    dec b
    jr nz,code
    ld (hl),$9b
    pop bc
    ld a,b
    add a,a
    ld e,a
    ld d,0
    ld hl,vram
    add hl,de
    ld e,(hl)
    inc hl
    ld d,(hl)
    pop af
    ld a,c
    and 31
    add a,$50
    ld h,a
    ld l,0
    ld a,c
    swap a
    rrca
    and 7
    add a,230
    ld b,11
    call copy
    ret
vram:
    db $a0,$90, $50,$91, $00,$92, $b0,$92, $60,$93, $10,$94, $c0,$94, $70,$95
first:
    db $0a,$15,$20,$2b,$36,$41,$4c,$57
'''

# "Which one should I pick?" (bank 74: about 36 scenes, the jobs and the contest among them, have her choose from a short
# list): (DE) = outfit number from 1, CD85 = row, CD9F = the row's text cells. Codes 0a-61 are free on this screen.
PICK = '''
    ld a,(de)
    dec a
    ld c,a              ; C = name index
    ld a,($cd85)
    and 7
    ld b,a              ; B = row
    ld hl,first
    add a,l
    ld l,a
    ld a,0
    adc a,h
    ld h,a
    ld a,(hl)
    ld hl,$cd9f
    ld e,11
code:
    ld (hl+),a
    inc a
    dec e
    jr nz,code
    ld a,b
    add a,a
    ld e,a
    ld d,0
    ld hl,vram
    add hl,de
    ld e,(hl)
    inc hl
    ld d,(hl)
    ld a,c
    and 31
    add a,$50
    ld h,a
    ld l,0
    ld a,c
    swap a
    rrca
    and 7
    add a,230
    ld b,11
    call copy
    ret
vram:
    db $a0,$90, $50,$91, $00,$92, $b0,$92, $60,$93, $10,$94, $c0,$94, $70,$95
first:
    db $0a,$15,$20,$2b,$36,$41,$4c,$57
'''

# Activity and shop rows (bank 39): HL (on the stack) = the 32-byte record, DE = its mark row on the BG map.
ACT = '''
    ld hl,sp+4
    ld a,(hl+)
    ld h,(hl)
    ld l,a
    ld a,l
    sub $0f
    ld l,a
    ld a,h
    sbc a,$49
    ld h,a
    add hl,hl
    add hl,hl
    add hl,hl
    ld c,h              ; C = record index
    ld h,d
    ld l,e
    ld b,16
marks:
    push bc
    ld b,$9b
    ld d,h
    ld e,l
    call $1bb8
    pop bc
    inc hl
    dec b
    jr nz,marks
    ld de,16
    add hl,de           ; the text row
    ld a,($ce5b)
    cp 6
    jr c,inrange
    ld a,5
inrange:
    ld e,a
    ld d,0
    push hl
    ld hl,first
    add hl,de
    ld a,(hl)
    pop hl
    push af
    ld b,15
code:
    push bc
    ld b,a
    ld d,h
    ld e,l
    call $1bb8
    ld a,b
    pop bc
    inc a
    inc hl
    dec b
    jr nz,code
    ld b,$9b
    ld d,h
    ld e,l
    call $1bb8
    pop af              ; first tile code
    ld l,a
    ld h,0
    cp $80
    jr c,low
    ld h,$ff            ; codes 80..ff sit at 8800: 9000 + (code - 256) * 16
low:
    add hl,hl
    add hl,hl
    add hl,hl
    add hl,hl
    ld de,$9000
    add hl,de
    ld d,h
    ld e,l
    ld a,c
    and 31
    add a,$50
    ld h,a
    ld l,0
    ld a,c
    swap a
    rrca
    and 7
    add a,240
    ld b,15
    call copy
    ret
first:
    db $0a,$19,$28,$37,$46,$55
'''

# The save-slot lines: the game fills a 55-byte Japanese template (numbers, season, weekday, names at fixed
# places); rewrite it in English in place: "Sun, Wk 1, Spring, Year 1", then the two names.
DATE = '''
    xor a
    ld ($1fff),a        ; the hooked instruction: close cartridge RAM
    ld a,(buf+34)       ; the name is overwritten before it moves: keep it on the stack
    push af
    ld a,(buf+32)
    ld b,a
    ld a,(buf+33)
    ld c,a
    push bc
    ld a,(buf+30)
    ld b,a
    ld a,(buf+31)
    ld c,a
    push bc
    ld a,(buf+0)
    ld b,a
    ld a,(buf+1)
    ld c,a
    push bc             ; year digits
    ld a,(buf+6)        ; first kana of the season
    push af
    ld a,(buf+8)
    ld b,a
    ld a,(buf+9)
    ld c,a
    push bc             ; week digits
    ld a,(buf+14)       ; weekday kanji 90..96
    sub $90
    cp 7
    jr c,dayok
    ld a,6
dayok:
    ld e,a
    add a,a
    add a,e
    ld e,a
    ld d,0
    ld hl,days
    add hl,de
    ld d,h
    ld e,l
    ld hl,buf
    ld c,3
    call words
    call comma
    ld de,week
    ld c,2
    call words
    pop bc
    ld (hl),b
    inc hl
    ld (hl),c
    inc hl
    call comma
    pop af              ; season
    ld c,a
    ld de,seasons
    ld b,3
find:
    ld a,(de)
    cp c
    jr z,found
    ld a,e
    add a,7
    ld e,a
    ld a,0
    adc a,d
    ld d,a
    dec b
    jr nz,find
found:
    inc de
    ld c,6
    call words
    call comma
    ld de,year
    ld c,4
    call words
    pop bc
    ld (hl),b
    inc hl
    ld (hl),c
    inc hl
    ld (hl),$fd
    inc hl
    ld de,name
    ld c,6
    call words
    pop bc
    ld (hl),b
    inc hl
    ld (hl),c
    inc hl
    pop bc
    ld (hl),b
    inc hl
    ld (hl),c
    inc hl
    pop af
    ld (hl+),a
    ld (hl),$fd
    inc hl
    ld de,cat
    ld c,5
    call words
    ld de,buf+48
    ld c,5
    call words
    ld (hl),$ff
    ret
comma:
    ld (hl),$97
    inc hl
    ld (hl),$9b
    inc hl
    ret
words:                  ; copy C bytes DE -> HL
    ld a,(de)
    inc de
    ld (hl+),a
    dec c
    jr nz,words
    ret
'''

# The status screen's date row: weekday, week number and season, written straight to the BG map.
STATUS = '''
    ld a,($d40e)
    ld l,a
    ld h,0
    ld a,7
    call $074f          ; L = weeks (0-12), A = weekday (0 = Sunday)
    push hl
    ld hl,DAYS
    ld de,32
    call index
    ld de,$8800
    ld b,2
    ld a,247
    call copy           ; the weekday strip: tiles 80-81
    pop hl
    ld a,l
    ld hl,WEEKS
    ld de,48
    call index
    ld de,$8820
    ld b,3
    ld a,247
    call copy           ; "Wk 1".."Wk 13": tiles 82-84
    ld a,($d40d)
    and 3
    ld hl,SEASONS
    ld de,64
    call index
    ld de,$8850
    ld b,4
    ld a,247
    call copy           ; the season: tiles 85-88
    ld de,$9825
    ld b,$80
    ld c,2
    call put
    ld de,$9828
    ld b,$82
    ld c,3
    call put
    ld de,$982c
    ld b,$85
    ld c,4
put:
    push bc
    call $1bb8
    pop bc
    inc de
    inc b
    dec c
    jr nz,put
    ret
index:                  ; HL += A * DE
    and a
    ret z
again:
    add hl,de
    dec a
    jr nz,again
    ret
'''


# The status screen's time-of-day row: one condensed strip (tiles 8a-8f) between the icons, instead of a tile a letter.
TIME = '''
    ld a,($d40f)
    cp 6
    jr c,known
    ld a,5
known:
    ld hl,TIMES
    ld de,96
    call index
    ld de,$88a0
    ld b,6
    ld a,247
    call copy
    ld de,$9843
    ld c,16
blank:
    ld b,$9b
    push bc
    call $1bb8
    pop bc
    inc de
    dec c
    jr nz,blank
    ld de,$9863
    ld hl,cells
    ld c,16
row:
    ld a,(hl+)
    ld b,a
    push bc
    call $1bb8
    pop bc
    inc de
    dec c
    jr nz,row
    ret
index:                  ; HL += A * DE
    and a
    ret z
again:
    add hl,de
    dec a
    jr nz,again
    ret
cells:
    db $ed,$9b,$ed,$9b,$8a,$8b,$8c,$8d,$8e,$8f,$9b,$9b,$9b,$ed,$9b,$ed
'''

# The morning/evening banner's first line: "Sunday, Wk 1, Spring", built in the buffer at ced7. No leading blank:
# "Wednesday, Wk 4, Summer" fills the 144 px row.
BANNER = '''
    ld hl,$ced7
    ld (hl),$fd
    inc hl
    ld a,($d40e)
    push hl
    ld l,a
    ld h,0
    ld a,7
    call $074f          ; L = weeks, A = weekday
    ld c,a
    ld a,l
    pop hl
    push af             ; weeks
    ld a,c
    ld e,a
    add a,a
    add a,a
    add a,e
    add a,a             ; weekday * 10
    ld e,a
    ld d,0
    push hl
    ld hl,days
    add hl,de
    ld d,h
    ld e,l
    pop hl
name:
    ld a,(de)
    inc de
    cp $ff
    jr z,named
    ld (hl+),a
    jr name
named:
    ld de,week
    ld c,5
    call words
    pop af
    inc a
    cp 10
    jr c,oneweek
    sub 10
    ld c,a
    ld a,1
    ld (hl+),a          ; weeks 10-13: two digits
    ld a,c
oneweek:
    ld (hl+),a          ; digit codes are the digits
    ld (hl),$97
    inc hl
    ld (hl),$9b
    inc hl
    ld a,($d40d)
    and 3
    ld e,a
    add a,a
    add a,e
    add a,a
    ld e,a
    ld d,0
    push hl
    ld hl,seasons
    add hl,de
    ld d,h
    ld e,l
    pop hl
    ld c,6
    call words
    ld (hl),$ff
    ret
words:
    ld a,(de)
    inc de
    ld (hl+),a
    dec c
    jr nz,words
    ret
'''

# The default name under "Your name?" (four tiles).
MARI = '''
    ld de,$984d
    ld hl,name
    ld c,4
next:
    ld a,(hl+)
    ld b,a
    call $1bb8
    inc de
    dec c
    jr nz,next
    ret
'''

# A rewritten tilemap starts to decompress (its stream address is on the stack): copy its label tiles to code 49.
MAPS = '''
    ld hl,sp+4
    ld a,(hl+)
    ld h,(hl)
    ld l,a
    push de
    push bc
    ld de,table
entry:
    ld a,(de)
    ld c,a
    inc de
    ld a,(de)
    ld b,a
    inc de
    or c
    jr z,done
    ld a,c
    cp l
    jr nz,skip
    ld a,b
    cp h
    jr nz,skip
    ld a,(de)
    ld l,a
    inc de
    ld a,(de)
    ld h,a
    inc de
    ld a,(de)
    ld b,a
    ld de,$9490
    ld a,225
    call copy
done:
    pop bc
    pop de
    ret
skip:
    inc de
    inc de
    inc de
    jr entry
'''

# Category screen (bank 14): HL (on the stack) = the category's rows. Draw its name and the prompt, centred.
CAT = '''
    ld hl,sp+4
    ld a,(hl+)
    ld h,(hl)
    ld l,a
    ld a,l
    sub $9a
    ld l,a
    ld a,h
    sbc a,$65
    ld h,a
    add hl,hl
    add hl,hl
    add hl,hl           ; H = category
    ld a,h
    push af
    add a,$60
    ld h,a
    ld l,0
    ld de,$88b0
    ld b,12
    ld a,224
    call copy
    ld hl,$6900
    ld de,$9490
    ld b,14
    ld a,224
    call copy
    ld hl,$9982
    ld c,0
    call line
    pop af
    ld e,a
    ld d,0
    ld hl,starts
    add hl,de
    ld a,(hl)
    push af
    ld hl,counts
    add hl,de
    ld c,(hl)
    pop af
    ld d,a
    ld e,$8b
    ld hl,$99a2
    call line
    ld hl,$99e2
    ld c,0
    call line
    ld a,(starts+9)
    ld d,a
    ld a,(counts+9)
    ld c,a
    ld e,$49
    ld hl,$9a02
    call line
    ret
line:                   ; 16 cells at HL: C codes from E starting at column D, the rest blank
    ld b,0
cell:
    ld a,b
    sub d
    jr c,empty
    cp c
    jr nc,empty
    add a,e
    jr write
empty:
    ld a,$9b
write:
    push bc
    push de
    ld b,a
    ld d,h
    ld e,l
    call $1bb8
    pop de
    pop bc
    inc hl
    inc b
    ld a,b
    cp 16
    jr c,cell
    ret
'''

# The item list's header (bank 14): HL (on the stack) = the category's text row; build it in the c30e buffer.
CATHDR = '''
    ld hl,sp+4
    ld a,(hl+)
    ld h,(hl)
    ld l,a
    ld a,l
    sub $aa
    ld l,a
    ld a,h
    sbc a,$65
    ld h,a
    add hl,hl
    add hl,hl
    add hl,hl
    ld c,h              ; C = category
    ld hl,$c30e
    ld b,16
    ld a,$9b
clear:
    ld (hl+),a
    dec b
    jr nz,clear
    ld b,0
    ld hl,counts
    add hl,bc
    ld a,(hl)
    ld b,a
    ld hl,$c313
    ld a,$8b
codes:
    ld (hl+),a
    inc a
    dec b
    jr nz,codes
    ld a,c
    add a,$60
    ld h,a
    ld l,0
    ld de,$88b0
    ld b,12
    ld a,224
    call copy
    ret
'''


def vstrip(rom: bytes, widths: list[int], text: str) -> tuple[bytes, int]:
    '''(tiles, cells): `text` drawn proportionally with the ROM's (patched) dialogue font.'''
    chars = [CHARS[c] for c in text]
    cells = (sum(widths[c] for c in chars) - (0 if text.endswith(' ') else 1) + 7) // 8
    canvas = [0] * 8
    x = 0
    for code in chars:
        if code != BLANK:
            for y in range(8):
                canvas[y] |= rom[FONT + 16 * code + 2 * y] << (8 * cells) >> (8 + x)
        x += widths[code]
    out = bytearray()
    for t in range(cells):
        for y in range(8):
            b = canvas[y] >> (8 * (cells - 1 - t)) & 0xff
            out += bytes((b, b))
    return bytes(out), cells


def build_far(menus: dict, widths: list[int]) -> dict[str, bytes]:
    _, labels = bank0_code()
    sym = {'copy': labels['copy']}
    out = {'items': assemble(ITEMS, CODE_ADDR['items'], sym), 'wear': assemble(WEAR, CODE_ADDR['wear'], sym),
           'act': assemble(ACT, CODE_ADDR['act'], sym), 'pick': assemble(PICK, CODE_ADDR['pick'], sym)}
    seasons = menus['seasons']
    assert all(len(s) == 6 for s in seasons) and all(len(d) == 3 for d in menus['days'])
    slot = menus['slot']
    db = lambda b: ' db ' + ','.join(str(v) for v in b) + '\n'
    days = db(b''.join(codes(d) for d in menus['days']))
    data = ''
    for label, text, n in (('year', slot['year'], 4), ('week', slot['week'], 2),
                           ('name', slot['name'] + ' ', 6), ('cat', slot['cat'] + ' ', 5)):
        assert len(text) == n, text
        data += f'{label}:\n' + db(codes(text))
    data += 'seasons:\n' + ''.join(db(bytes((jp,)) + codes(s))
                                   for jp, s in zip((0x3d, 0x38, 0x24, 0x3f), seasons))
    data += 'days:\n' + days
    for which, buf in (('date29', 0xc34e), ('date87', 0xc30d)):
        out[which] = assemble(DATE + data, CODE_ADDR[which], {'buf': buf})
    # status and banner count days from Sunday
    short = menus['days'][-1:] + menus['days'][:-1]
    long = menus['days_long'][-1:] + menus['days_long'][:-1]
    season_data = 'seasons:\n' + db(b''.join(codes(t) for t in seasons))
    out['time'] = assemble(TIME, CODE_ADDR['time'], {**sym, 'TIMES': DATE_AT + 7 * 32 + 13 * 48 + 4 * 64})
    out['status'] = assemble(STATUS, CODE_ADDR['status'], {**sym, 'DAYS': DATE_AT, 'WEEKS': DATE_AT + 7 * 32,
                                                           'SEASONS': DATE_AT + 7 * 32 + 13 * 48})
    assert all(len(d) <= 9 for d in long)
    for d in long:
        for season in seasons:
            for week in range(1, 5):                # a season is 28 days
                line = codes(f"{d}, {slot['week']} ") + bytes((week,)) + codes(', ' + season)
                assert sum(widths[c] for c in line) <= 144, f'date line too wide: {d}, week {week}, {season}'
    out['banner'] = assemble(BANNER + season_data + 'week:\n' + db(codes(f", {slot['week']} ")) + 'days:\n'
                             + db(b''.join(codes(d) + bytes([0xff] * (10 - len(d))) for d in long)),
                             CODE_ADDR['banner'])
    out['mari'] = assemble(MARI + 'name:\n' + db(field(menus['names']['default'], 4)), CODE_ADDR['mari'])
    for h, code in out.items():
        assert len(code) <= 0x200, (h, len(code))
    return out


def patch_categories(rom: bytearray, widths: list[int], categories: list[str]) -> None:
    '''The ten category strips (nine names and the prompt) and the routines that draw them.'''
    counts, starts = [], []
    for i, name in enumerate(categories):
        tiles, n = vstrip(rom, widths, name)
        assert n <= (14 if i == 9 else 12), name
        counts.append(n)
        starts.append((16 - n) // 2)
        put(rom, off(CODE_BANK, DATA + 256 * i), tiles + bytes(16 * 16 - len(tiles)))
        put(rom, off(14, 0x659a) + 32 * i, bytes([BLANK]) * 16)     # the voicing-mark row above the name
    _, labels = bank0_code()
    db = lambda b: ' db ' + ','.join(str(v) for v in b) + '\n'
    tables = 'starts:\n' + db(starts) + 'counts:\n' + db(counts)
    for h, src in (('cat', CAT), ('cathdr', CATHDR)):
        code = assemble(src + tables, CODE_ADDR[h], {'copy': labels['copy']})
        assert len(code) <= 0x200
        put(rom, off(CODE_BANK, CODE_ADDR[h]), code)
    for h, at, end, first in (('cat', 0x5125, 0x514d, (0xe5, 0x11, 0x82, 0x99)),
                              ('cathdr', 0x4d78, 0x4d86, (0x11, 0x0e, 0xc3, 0x0e))):
        t = labels[f't_{h}']
        body = bytes((0xcd, t & 0xff, t >> 8, 0x18, end - at - 5))
        put(rom, off(14, at), body + bytes(end - at - len(body)), bytes(first))


def patch_routines(rom: bytearray, widths: list[int], menus: dict, labels_times: list[str]) -> None:
    strips = bytearray()
    short = menus['days'][-1:] + menus['days'][:-1]                      # Sunday first
    for text in short:
        strips += narrow.strip(2, [(text, 0)])
    for n in range(1, 14):
        strips += narrow.strip(3, [(f"{menus['status']['week']} {n}", 0)])
    for text in menus['seasons']:
        strips += narrow.strip(4, [(text, 0)])
    for text in labels_times:
        strips += narrow.strip(6, [(text, (48 - narrow.width(text)) // 2)])
    put(rom, off(DATE_BANK, DATE_AT), bytes(strips))
    code0, labels = bank0_code()
    assert BANK0 + len(code0) <= BANK0_END and set(rom[BANK0:BANK0_END]) == {0xff}
    put(rom, BANK0, code0)
    for h, code in build_far(menus, widths).items():
        put(rom, off(CODE_BANK, CODE_ADDR[h]), code)
    d = labels['decompress']
    put(rom, 0x26d2, bytes((0xc3, d & 0xff, d >> 8)), bytes((0xfa, 0x00, 0x40)))
    d = labels['direct']
    put(rom, 0x28b0, bytes((0xc3, d & 0xff, d >> 8)), bytes((0xfa, 0x00, 0x40)))

    def call(h):
        t = labels[f't_{h}']
        return bytes((0xcd, t & 0xff, t >> 8))

    # item list: replace the whole name-copy loop
    at, end = off(14, 0x5511), off(14, 0x5537)
    body = call('items') + bytes((0x18, end - at - 5))
    put(rom, at, body + bytes(end - at - len(body)), bytes((0xfa, 0x09, 0xc3, 0x0e, 0x0b)))
    # wearing: the 32-byte record copy (ld c,32; ld a,(hl+); ld (de),a; inc de; dec c; jr nz), then the name
    put(rom, off(37, 0x4d89), bytes((0x0e, 0x20, 0x2a, 0x12, 0x13, 0x0d, 0x20, 0xfa)) + call('wear') + bytes((0xc3, 0xc0, 0x4d)),
        bytes((0x0e, 0x00, 0x7e, 0x12, 0x23, 0x13, 0x0c, 0x79, 0xfe, 0x20, 0x38, 0xf6, 0xc3, 0xc0)))
    # picking an outfit for a scene: replace the copies of the row's marks (now blank) and kana name
    a = CODE_ADDR['pick']           # through the game's own far call: bank 0 has no room for another stub
    pick = bytes((0x2e, a & 0xff, 0x26, a >> 8, 0x3e, CODE_BANK, 0xcd, 0xb6, 0x09))
    put(rom, off(74, 0x5e00), pick + bytes((0xc3, 0x70, 0x5e)), bytes((0xd5, 0x1a, 0x3d, 0x6f, 0x5f, 0x26)))
    # activities: replace the two row copies
    put(rom, off(39, 0x4724), call('act') + bytes((0x18, 0x09)) + bytes(9),
        bytes((0xcd, 0x66, 0x1b, 0x3e, 0x10, 0x83, 0x5f, 0x3e, 0x00, 0x8a, 0x57, 0xcd, 0x66, 0x1b)))
    put(rom, off(29, 0x7d22), call('date29'), bytes((0xea, 0xff, 0x1f)))
    put(rom, off(87, 0x6652), call('date87'), bytes((0xea, 0xff, 0x1f)))
    put(rom, off(1, 0x4933), call('banner') + bytes((0xc3, 0xb3, 0x49)), bytes((0x11, 0xd7, 0xce, 0x3e, 0xfd)))
    put(rom, off(1, 0x4f36), call('status') + b'\xc9', bytes((0xfa, 0x0d, 0xd4, 0xcb)))
    # the time-of-day row (4fe1-5007: two raw-row copies) and the money field (five digits, now two cells to the right)
    orig_time = bytes.fromhex('fa 0f d4 cb 27 cb 37 21 08 50 85 6f 3e 00 8c 67 e5 11 43 98 cd 66 1b e1 3e 10 85 6f 3e 00 8c 67 11 63 98 cd 66 1b c9'.replace(' ', ''))
    put(rom, off(1, 0x4fe1), call('time') + b'\xc9' + bytes(0x5008 - 0x4fe1 - 4), orig_time)
    put(rom, off(1, 0x4fdc), bytes((0xac,)), bytes((0xaa,)))


# --- names -------------------------------------------------------------------------------------------------------

def patch_names(rom: bytearray, labels: dict) -> None:
    for i, name in enumerate(labels['names']):
        at = off(NAME_BANK + (i >> 5), 0x5000 + (i & 31) * 256)
        put(rom, at, narrow.strip(11, [(name, 0)]))
    for i, row in enumerate(labels['activities']):
        name, _, price = row.partition('=')
        parts = [(name, 0)]
        if price:
            x = 118 - narrow.width(price)     # keep the price off the screen edge
            assert narrow.width(name) + 4 <= x, f'activity {row!r} runs into its price'
            parts.append((price, x))
        at = off(ACT_BANK + (i >> 5), 0x5000 + (i & 31) * 256)
        put(rom, at, narrow.strip(15, parts))
    # the dakuten rows: under the item names, the category names, the time of day and the wearing records
    put(rom, off(14, 0x7492), bytes([BLANK]) * (206 * 11))
    for i in range(194):
        put(rom, off(37, 0x4f6e) + 32 * i + 4, bytes([BLANK]) * 12)


# --- raw rows ----------------------------------------------------------------------------------------------------

def patch_rows(rom: bytearray, labels: dict) -> None:
    for i, name in enumerate(labels['times']):
        at = off(1, 0x5008) + 32 * i
        row = bytearray([BLANK]) * 16
        for k in (0, 2, 13, 15):
            row[k] = 0xed
        row[3:13] = field(name, 10, centre=True)
        put(rom, at, bytes([BLANK]) * 16 + bytes(row))


# --- tilemaps ----------------------------------------------------------------------------------------------------

def write_row(m: bytearray, row: int, col: int, data: bytes) -> None:
    m[32 * row + col:32 * row + col + len(data)] = data


def blank(m: bytearray, rows, first: int, last: int) -> None:
    for r in rows:
        m[32 * r + first:32 * r + last + 1] = bytes([BLANK]) * (last - first + 1)


def grid(page: int) -> list[list[str]]:
    """Name entry pages: 9 columns x 7 rows. '>' is the page switch (2 cells), '#' END (2 cells)."""
    if page == 0:
        rows = ['ABCDEFGHI', 'JKLMNOPQR', 'STUVWXYZ-', 'abcdefghi', 'jklmnopqr', "stuvwxyz'", '♥✧💧.!>>##']
    else:
        rows = ['012345678', '9,.!?:&-\'', '♥✧💧      ', '         ', '         ', '         ', '     >>##']
    return [list(r) for r in rows]


class Map:
    '''A tilemap being rewritten and the label tiles it uses, from code 49 up.'''
    def __init__(self, rom: bytes, widths: list[int], data: bytes):
        self.rom, self.widths, self.m, self.tiles = rom, widths, bytearray(data), bytearray()

    def label(self, row: int, col: int, text: str, room: int, centre: bool = False) -> None:
        tiles, n = vstrip(self.rom, self.widths, text)
        assert n <= room, f'{text!r}: {n} cells, {room} free'
        first = 0x49 + len(self.tiles) // 16
        assert first + n <= 0x8d, 'too many label tiles on one screen'
        self.tiles += tiles
        left = (room - n) // 2 if centre else 0
        write_row(self.m, row, col, bytes([BLANK]) * left + bytes(range(first, first + n))
                  + bytes([BLANK]) * (room - left - n))

    def blank(self, rows, first: int, last: int) -> None:
        blank(self.m, rows, first, last)


def name_map(m: Map, prompt: str, page: int, menus: dict) -> None:
    m.blank([2, 4, 6, 8, 10, 12, 14, 16], 1, 18)
    m.label(2, 2, prompt, 10)
    write_row(m.m, 2, 13, bytes([0xf2]) * 5)
    for y, row in enumerate(grid(page)):
        for x, ch in enumerate(row):
            if ch not in '># ':
                m.m[32 * (4 + 2 * y) + 2 + 2 * x] = CHARS[ch]
    write_row(m.m, 16, 12, codes('123' if page == 0 else 'ABC'))
    write_row(m.m, 16, 16, codes(menus['names']['end']))


def patch_name_entry(rom: bytearray, menus: dict) -> None:
    for page in range(2):
        table = off(30, rom[off(30, 0x4955) + 2 * page] | rom[off(30, 0x4955) + 2 * page + 1] << 8)
        data = bytearray()
        for row in grid(page):
            data += bytes(0xfe if c == '>' else 0xff if c == '#' else CHARS[c] for c in row)
        put(rom, table, bytes(data))
    mari, mimi = field(menus['names']['default'], 5), field(menus['names']['default_cat'], 5)
    # the default names are immediates: ld a,n; ld (buffer+i),a
    for base, name in ((0x408a, mari), (0x40a3, mimi), (0x40bc, mari), (0x40d5, mimi)):
        for i, c in enumerate(name):
            at = off(30, base) + 5 * i
            assert rom[at] == 0x3e and rom[at + 2] == 0xea, hex(at)
            rom[at + 1] = c
    # the default name written on the screen, and its length
    t = bank0_code()[1]['t_mari']
    put(rom, off(30, 0x4120), bytes((0xcd, t & 0xff, t >> 8)) + bytes(13),
        bytes((0x06, 0x74, 0x11, 0x4d, 0x98, 0xcd, 0xb8, 0x1b)))
    put(rom, off(30, 0x4130), bytes((0x3e, len(menus['names']['default']))), bytes((0x3e, 0x02)))


def tilemaps(rom: bytearray, widths: list[int], menus: dict) -> dict[tuple[int, int], Map]:
    '''(bank, addr) of each rewritten LZ tilemap -> the English map.'''
    out = {}

    def take(bank, addr):
        m = out[bank, addr] = Map(rom, widths, lz.decompress(rom, off(bank, addr))[0])
        return m

    names = menus['names']
    name_map(take(2, 0x75ba), names['player'], 0, menus)
    name_map(take(2, 0x76d0), names['player'], 1, menus)
    name_map(take(2, 0x77e8), names['cat'], 0, menus)
    name_map(take(2, 0x78ff), names['cat'], 1, menus)

    title = menus['title']
    for addr, panel in ((0x5c7d, False), (0x5cf1, True)):
        m = take(87, addr)
        m.blank([1, 3, 5, 7], 2, 9)                 # column 10 is the save panel's border
        for row, text in zip((2, 4, 6), title[:3]):
            m.label(row, 3, text, 7)
        if panel:
            m.blank([5, 6, 7, 8], 11, 18)
            m.label(6, 13, title[3], 6)
            m.label(8, 13, title[4], 6)

    m = take(19, 0x7bc6)
    st = menus['status']
    m.blank([0, 1, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16], 2, 17)
    m.label(5, 3, st['money'], 9)
    write_row(m.m, 5, 17, codes('G'))
    m.label(7, 3, st['designs'], 13)
    m.label(9, 3, st['clothes'], 13)
    m.label(12, 4, st['levels'], 14)
    m.label(14, 4, st['book'], 14)
    m.label(16, 4, st['save'], 14)

    m = take(19, 0x7c97)
    m.blank([1, 2, 6, 7, 11, 12], 1, 18)
    m.label(2, 1, menus['save'][0], 18, centre=True)
    m.label(7, 4, menus['save'][1], 14)
    m.label(12, 4, menus['save'][2], 14)

    m = take(19, 0x7d49)
    m.blank([1, 2, 6, 8, 10, 12, 14, 16], 1, 13)
    for row, text in zip((2, 6, 8, 10, 12, 14, 16), menus['stats']):
        m.label(row, 2, text, 12)

    m = take(19, 0x7dfb)
    for i, text in enumerate(menus['levels']):
        row = 2 + 2 * i
        m.blank([row - 1], 5, 17)
        m.label(row, 5, text, 8)

    m = take(29, 0x7d97)
    m.blank([1, 2], 1, 18)
    m.label(2, 1, menus['save'][0], 18, centre=True)
    m.blank([5, 6, 7, 8], 6, 13)
    m.label(6, 6, title[3], 8, centre=True)
    m.label(8, 6, title[4], 8, centre=True)
    return out


def patch_tilemaps(rom: bytearray, widths: list[int], menus: dict) -> None:
    '''Compress the English maps into MAP_BANK, repoint every reference, and list each map's label tiles for the
    decompressor hook.'''
    refs = {(2, 0x75ba): ['30:49f1', '30:4068!'], (2, 0x76d0): ['30:49f4'], (2, 0x77e8): ['30:49f7'],
            (2, 0x78ff): ['30:49fa'], (19, 0x7bc6): ['17:59c0@', '38:4ecf@'],
            (19, 0x7c97): ['17:78a4', '17:78a7', '2:5d1c!', '11:5da8!', '38:527c!', '38:54f0!'],
            (19, 0x7d49): ['17:78a1', '17:5d5b!', '38:5376!'], (19, 0x7dfb): ['17:789e', '38:5283!'],
            (29, 0x7d97): ['2:5c1b!', '38:5407!'], (87, 0x5c7d): ['87:6414!', '87:66ef!'],
            (87, 0x5cf1): ['87:6480!']}
    at, tiles_at, table = 0x4001, 0x4001, bytearray()
    for (bank, addr), m in tilemaps(rom, widths, menus).items():
        data = lz.compress(bytes(m.m))
        assert at + len(data) <= 0x8000 and tiles_at + len(m.tiles) <= 0x8000
        put(rom, off(MAP_BANK, at), data)
        if m.tiles:
            put(rom, off(TILE_BANK, tiles_at), bytes(m.tiles))
            table += bytes((at & 0xff, at >> 8, tiles_at & 0xff, tiles_at >> 8, len(m.tiles) // 16))
            tiles_at += len(m.tiles)
        new = bytes((at & 0xff, at >> 8))
        for ref in refs[bank, addr]:
            if ref.endswith('@'):               # ld bc,addr; font bank in ce22; ld a,bank; ld (ce23),a
                p = off(*ds.parse_loc(ref[:-1]))
                put(rom, p, bytes((0x01,)) + new, bytes((0x01, addr & 0xff, addr >> 8)))
                put(rom, p + 8, bytes((0x3e, MAP_BANK)), bytes((0x3e, bank)))
                continue
            fixed = ref.endswith('!')            # ld hl,addr; ld c,bank  (else a 3-byte table entry)
            rb, ra = ds.parse_loc(ref.rstrip('!'))
            p = off(rb, ra)
            if fixed:
                old = bytes((0x21, addr & 0xff, addr >> 8, 0x0e, bank))
                put(rom, p, bytes((0x21,)) + new + bytes((0x0e, MAP_BANK)), old)
            else:
                put(rom, p, new + bytes((MAP_BANK,)), bytes((addr & 0xff, addr >> 8, bank)))
        at += len(data)
    _, labels = bank0_code()
    table += bytes(2)
    src = MAPS + 'table:\n db ' + ','.join(str(v) for v in table) + '\n'
    code = assemble(src, CODE_ADDR['maps'], {'copy': labels['copy']})
    assert len(code) <= 0x200
    put(rom, off(CODE_BANK, CODE_ADDR['maps']), code)


FONT = 0x2e85
FONT_COPIES = ((0x5ebe, 0x00), (0x63ce, 0x80))      # bank 2 LZ blocks the tilemap screens load: codes 00-7f, 80-ff


def centred(glyph: bytes) -> bytes:
    '''A left-aligned glyph moved to the middle of its cell: these screens give every letter 8 px.'''
    ink = 0
    for row in glyph:
        ink |= row
    spare = next((i for i in range(8) if ink >> i & 1), 0)
    return bytes(row >> (spare // 2) for row in glyph)


def patch_font_copies(rom: bytearray) -> None:
    """Give the screens' own copies of the font the English glyphs already drawn into the ROM font."""
    original = ds.load_rom(ds.ORIG)
    for addr, first in FONT_COPIES:
        at = off(2, addr)
        data, end = lz.decompress(rom, at)
        out = bytearray(data)
        for c in set(CHARS.values()) & set(range(first, first + 128)):
            old, new = original[FONT + 16 * c:FONT + 16 * c + 16], rom[FONT + 16 * c:FONT + 16 * c + 16]
            if old != new and data[16 * (c - first):16 * (c - first) + 16] == old:
                out[16 * (c - first):16 * (c - first) + 16] = centred(new) if c <= 0x3d else new
        packed = lz.compress(bytes(out))
        assert len(packed) <= end - at, f'font copy 2:{addr:04x} grew: {len(packed)} > {end - at}'
        put(rom, at, packed)


# --- the closing word of the ending ------------------------------------------------------------------------------

# Bank 127, the last screen before the save prompt, shared by every ending. The original spells its word with four scene steps
# (`c301`), 64 frames each, every step writing one letter code given as an immediate. One step types the English instead and
# then skips the other three. A row of `letters` = frame, code, low byte of the BG map cell (0x99xx); the list ends on `last`.
CLOSING_AT, CLOSING_END, CLOSING_FRAMES = 0x6b49, 0x6bc1, 256
CLOSING_JP = ((0x6b57, 0x28, 0x46), (0x6b75, 0x2f, 0x48), (0x6b93, 0x42, 0x4a), (0x6bb1, 0x25, 0x4c))
CLOSING = '''
    ld hl,$c303         ; frames in this step
    inc (hl)
    ld a,(hl)
    ld hl,letters
find:
    cp (hl)
    jr z,draw
    ret c               ; the next letter is not due yet
    inc hl
    inc hl
    inc hl
    jr find
draw:
    inc hl
    ld b,(hl)
    inc hl
    ld e,(hl)
    ld d,$99
    call $1bb8          ; tile B to map cell DE
    ld a,($c303)
    cp last
    ret nz
    xor a
    ld ($c303),a
    ld a,($c301)
    add a,4
    ld ($c301),a
    ret
letters:
'''


def patch_closing(rom: bytearray, menus: dict) -> None:
    for at, code, cell in CLOSING_JP:
        put(rom, off(127, at), b'', bytes((0x06, code, 0x11, cell, 0x99, 0xcd, 0xb8, 0x1b)))
    text = menus['closing']
    assert len(text) <= 18, f'{text!r} does not fit the screen'
    left = (20 - len(text)) // 2
    letters = [(left + i, CHARS[c]) for i, c in enumerate(text) if c != ' ']
    pace = CLOSING_FRAMES // len(letters)
    if pace * len(letters) > 255:                                   # c303 is one byte
        pace -= 1
    rows = ''.join(f' db {pace * (k + 1)},{code},{0x40 + col}\n' for k, (col, code) in enumerate(letters))
    code = assemble(CLOSING + rows, CLOSING_AT, {'last': pace * len(letters)})
    room = CLOSING_END - CLOSING_AT
    assert len(code) <= room, 'closing word routine too long'
    put(rom, off(127, CLOSING_AT), code + bytes(room - len(code)))


def patch(rom: bytearray, widths: list[int]) -> None:
    patch_font_copies(rom)
    labels = json.loads((ROOT / 'src/text/labels.json').read_text())
    menus = json.loads((ROOT / 'src/text/menus.json').read_text())
    patch_routines(rom, widths, menus, labels['times'])
    patch_names(rom, labels)
    patch_rows(rom, labels)
    patch_name_entry(rom, menus)
    patch_categories(rom, widths, labels['categories'])
    patch_tilemaps(rom, widths, menus)
    patch_closing(rom, menus)
