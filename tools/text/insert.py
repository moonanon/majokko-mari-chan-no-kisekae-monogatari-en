#!/usr/bin/env python3
"""Insert the English script into the built ROM: fill in the blanks.

    python3 -I tools/text/insert.py [--en FILE ...] [--rom build/...gbc] [--report build/insert-report.tsv]

Every string the dump found (engine dialogue/menus/shops, bank 36 engine, bank 40 nested/flat item names) is
rewritten when all of its boxes have English; a string with any box missing stays Japanese. So the only thing left
to do as the script is translated is to rerun the build.

English sources (later files win): src/text/*.json, then any --en file. Accepted shapes, keyed by unit id
`bank:offset#box` (box = the {FE}-separated page of the Japanese string):
    {"2:5ba7#0": "There is no save data."}   or   {"2:5ba7#0": {"en": "..."}}

Placement: new strings never touch bytes another unreplaced string still uses. Free space is the bank's 0xff tail
plus the old bytes of replaced strings whose range holds no other surviving string start. Pointers in every table
slot that points at a replaced string are rewritten. A string that does not fit stays Japanese (in the report).

Font: lowercase and English punctuation are drawn over hiragana codes 0x24.. (see FONT below), so leftover
Japanese hiragana reads as garbage in a mixed build. Text is variable width (tools/text/vwf.py): 144 px a line,
3 lines a box.
"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'text'))
import dump_script as ds  # noqa: E402
import vwf  # noqa: E402
import screens  # noqa: E402
sys.path.insert(0, str(ROOT / 'tools' / 'gfx'))
import redraw  # noqa: E402

FONT_BASE = 0x2e85
LINE, LINES = 18, 3
LINE_PX = 8 * LINE           # 144 px a line with the variable-width font
SPACE, PAD = 0x9b, 0x48      # 4 px space; 1 px blank used to place text on an exact pixel
NAME_PX = 40                 # a typed name: up to 5 glyphs of 8 px
WIDTH = [8] * 256
# banks of the expanded ROM that screens.py, redraw.py and qol.py fill
GFX_BANKS = {screens.CODE_BANK, screens.TILE_BANK, *range(screens.NAME_BANK, screens.NAME_BANK + 7),
             *range(screens.ACT_BANK, screens.ACT_BANK + 3), screens.MAP_BANK, redraw.GFX_BANK, screens.DATE_BANK}
TEXT_SOURCES = ('engine', 'bank40-nested', 'bank40-flat')
NAME_RE = re.compile(r'(\{VAR:E[789AB]\}){5}')
CAT_RE = re.compile(r'(\{VAR:F[4-8]\}){5}')

# English glyph -> code. Digits and A-Z are the game's own (0x00-0x23).
ENGLISH = {**{str(i): i for i in range(10)}, **{chr(65 + i): 0x0a + i for i in range(26)},
           **{chr(97 + i): 0x24 + i for i in range(26)},
           "'": 0x3e, '-': 0x3f, '"': 0x40, ':': 0x41, '(': 0x42, ')': 0x43, '&': 0x44, ';': 0x45, '%': 0x46,
           '+': 0x47, ',': 0x97, '.': 0x98, '?': 0x8f, '!': 0x9f, ' ': 0x9b, '/': 0x9e,
           '♥': 0xa1, '…': 0xec}

# 8x8 glyphs, '#' = ink, one-pixel strokes. Baseline on row 6, row 7 empty except descenders.
FONT = {
    'a': '........ ........ ..####.. ......#. ..#####. .#....#. ..#####. ........',
    'b': '.#...... .#...... .#.###.. .##...#. .#....#. .#....#. .#####.. ........',
    'c': '........ ........ ..####.. .#....#. .#...... .#....#. ..####.. ........',
    'd': '......#. ......#. ..###.#. .#...##. .#....#. .#....#. ..#####. ........',
    'e': '........ ........ ..####.. .#....#. .######. .#...... ..####.. ........',
    'f': '....##.. ...#.... ..####.. ...#.... ...#.... ...#.... ...#.... ........',
    'g': '........ ........ ..#####. .#....#. .#....#. ..#####. ......#. ..####..',
    'h': '.#...... .#...... .#.###.. .##...#. .#....#. .#....#. .#....#. ........',
    'i': '...#.... ........ ..##.... ...#.... ...#.... ...#.... ..###... ........',
    'j': '.....#.. ........ ....##.. .....#.. .....#.. .....#.. .#...#.. ..###...',
    'k': '.#...... .#...... .#...#.. .#..#... .###.... .#..#... .#...#.. ........',
    'l': '..##.... ...#.... ...#.... ...#.... ...#.... ...#.... ..###... ........',
    'm': '........ ........ .##.##.. .#.#..#. .#.#..#. .#.#..#. .#.#..#. ........',
    'n': '........ ........ .#.###.. .##...#. .#....#. .#....#. .#....#. ........',
    'o': '........ ........ ..####.. .#....#. .#....#. .#....#. ..####.. ........',
    'p': '........ ........ .#####.. .#....#. .#....#. .#####.. .#...... .#......',
    'q': '........ ........ ..#####. .#....#. .#....#. ..#####. ......#. ......#.',
    'r': '........ ........ .#.###.. .##...#. .#...... .#...... .#...... ........',
    's': '........ ........ ..#####. .#...... ..####.. ......#. .#####.. ........',
    't': '...#.... ...#.... ..####.. ...#.... ...#.... ...#.... ....##.. ........',
    'u': '........ ........ .#....#. .#....#. .#....#. .#...##. ..###.#. ........',
    'v': '........ ........ .#....#. .#....#. ..#..#.. ..#..#.. ...##... ........',
    'w': '........ ........ .#....#. .#.#..#. .#.#..#. .#.#..#. ..#.##.. ........',
    'x': '........ ........ .#....#. ..#..#.. ...##... ..#..#.. .#....#. ........',
    'y': '........ ........ .#....#. .#....#. .#....#. ..#####. ......#. ..####..',
    'z': '........ ........ .######. .....#.. ...##... ..#..... .######. ........',
    "'": '...##... ...##... ....#... ........ ........ ........ ........ ........',
    '-': '........ ........ ........ .#####.. ........ ........ ........ ........',
    '"': '.##.##.. .##.##.. ..#..#.. ........ ........ ........ ........ ........',
    ':': '........ ...##... ...##... ........ ...##... ...##... ........ ........',
    '(': '....#... ...#.... ..#..... ..#..... ..#..... ...#.... ....#... ........',
    ')': '..#..... ...#.... ....#... ....#... ....#... ...#.... ..#..... ........',
    '&': '..##.... .#..#... ..##.... .#.#..#. .#..##.. .#..#... ..##.##. ........',
    ';': '........ ...##... ...##... ........ ...##... ...##... ....#... ...#....',
    '%': '.##...#. .##..#.. ....#... ...#.... ..#..... .#..##.. #...##.. ........',
    '+': '........ ...#.... ...#.... .#####.. ...#.... ...#.... ........ ........',
    ',': '........ ........ ........ ........ ........ ...##... ...##... ....#...',
    '.': '........ ........ ........ ........ ........ ...##... ...##... ........',
    # capitals, digits and marks replace the game's two-pixel-thick ones
    'A': '...##... ..#..#.. .#....#. .#....#. .######. .#....#. .#....#. ........',
    'B': '.#####.. .#....#. .#....#. .#####.. .#....#. .#....#. .#####.. ........',
    'C': '..####.. .#....#. .#...... .#...... .#...... .#....#. ..####.. ........',
    'D': '.####... .#...#.. .#....#. .#....#. .#....#. .#...#.. .####... ........',
    'E': '.######. .#...... .#...... .#####.. .#...... .#...... .######. ........',
    'F': '.######. .#...... .#...... .#####.. .#...... .#...... .#...... ........',
    'G': '..####.. .#....#. .#...... .#..###. .#....#. .#....#. ..####.. ........',
    'H': '.#....#. .#....#. .#....#. .######. .#....#. .#....#. .#....#. ........',
    'I': '.###.... ..#..... ..#..... ..#..... ..#..... ..#..... .###.... ........',
    'J': '....###. .....#.. .....#.. .....#.. .....#.. .#...#.. ..###... ........',
    'K': '.#....#. .#...#.. .#..#... .###.... .#..#... .#...#.. .#....#. ........',
    'L': '.#...... .#...... .#...... .#...... .#...... .#...... .######. ........',
    'M': '.#.....# .##...## .#.#.#.# .#..#..# .#.....# .#.....# .#.....# ........',
    'N': '.#....#. .##...#. .#.#..#. .#.#..#. .#..#.#. .#...##. .#....#. ........',
    'O': '..####.. .#....#. .#....#. .#....#. .#....#. .#....#. ..####.. ........',
    'P': '.#####.. .#....#. .#....#. .#####.. .#...... .#...... .#...... ........',
    'Q': '..####.. .#....#. .#....#. .#....#. .#..#.#. .#...#.. ..###.#. ........',
    'R': '.#####.. .#....#. .#....#. .#####.. .#..#... .#...#.. .#....#. ........',
    'S': '..####.. .#....#. .#...... ..####.. ......#. .#....#. ..####.. ........',
    'T': '.#####.. ...#.... ...#.... ...#.... ...#.... ...#.... ...#.... ........',
    'U': '.#....#. .#....#. .#....#. .#....#. .#....#. .#....#. ..####.. ........',
    'V': '.#.....# .#.....# .#.....# ..#...#. ..#...#. ...#.#.. ....#... ........',
    'W': '.#.....# .#.....# .#..#..# .#..#..# .#.#.#.# .#.#.#.# ..#...#. ........',
    'X': '.#....#. .#....#. ..#..#.. ...##... ..#..#.. .#....#. .#....#. ........',
    'Y': '.#.....# ..#...#. ...#.#.. ....#... ....#... ....#... ....#... ........',
    'Z': '.######. ......#. .....#.. ...##... ..#..... .#...... .######. ........',
    '0': '..###... .#...#.. .#..##.. .#.#.#.. .##..#.. .#...#.. ..###... ........',
    '1': '...#.... ..##.... ...#.... ...#.... ...#.... ...#.... ..###... ........',
    '2': '..###... .#...#.. .....#.. ....#... ...#.... ..#..... .#####.. ........',
    '3': '..###... .#...#.. .....#.. ...##... .....#.. .#...#.. ..###... ........',
    '4': '....#... ...##... ..#.#... .#..#... .#####.. ....#... ....#... ........',
    '5': '.#####.. .#...... .####... .....#.. .....#.. .#...#.. ..###... ........',
    '6': '..###... .#...... .#...... .####... .#...#.. .#...#.. ..###... ........',
    '7': '.#####.. .....#.. ....#... ...#.... ..#..... ..#..... ..#..... ........',
    '8': '..###... .#...#.. .#...#.. ..###... .#...#.. .#...#.. ..###... ........',
    '9': '..###... .#...#.. .#...#.. ..####.. .....#.. .....#.. ..###... ........',
    '!': '.#...... .#...... .#...... .#...... .#...... ........ .#...... ........',
    '?': '..###... .#...#.. .....#.. ....#... ...#.... ........ ...#.... ........',
    '…': '........ ........ ........ ........ ........ ........ .#..#..# ........',
}


def patch_font(rom: bytearray) -> None:
    """Draw the English glyphs, push every English glyph to the left edge, and set its width (ink + 1 px)."""
    for ch, rows in FONT.items():
        rows = rows.split()
        assert len(rows) == 8 and all(len(r) == 8 for r in rows), ch
        at = FONT_BASE + 16 * ENGLISH[ch]
        rom[at:at + 16] = b''.join(bytes((int(r.replace('#', '1').replace('.', '0'), 2),) * 2) for r in rows)
    for ch, code in ENGLISH.items():
        if ch in (' ', '♥'):
            continue
        at = FONT_BASE + 16 * code
        rows = [rom[at + 2 * r] for r in range(8)]
        ink = 0
        for r in rows: ink |= r
        left = next(i for i in range(8) if ink & (0x80 >> i))
        right = max(i for i in range(8) if ink & (0x80 >> i))
        rom[at:at + 16] = b''.join(bytes(((r << left) & 0xff,) * 2) for r in rows)
        WIDTH[code] = right - left + 2
    WIDTH[SPACE] = 4
    WIDTH[PAD] = 1
    rom[FONT_BASE + 16 * PAD:FONT_BASE + 16 * PAD + 16] = bytes(16)
    vwf.patch(rom, WIDTH)


FAR = 0x3e70                                  # free bank 0 space after the VWF routine
TABLE_READS = (0x1db6, 0x209a, 0x212c)        # add hl,de; ld e,(hl); ld d,(hl+1) in the text engine
FAR_STUB = bytes((
    0x19, 0x2a, 0x5f, 0x7e, 0x57,             # add hl,de; ld a,(hl+); ld e,a; ld a,(hl); ld d,a
    0xe6, 0xc0, 0xfe, 0x80, 0xc0,             # and c0; cp 80; ret nz
    0x79, 0x3c, 0xea, 0x00, 0x20,             # ld a,c; inc a; ld (2000),a       (the next bank)
    0x7a, 0xee, 0xc0, 0x57, 0xc9))            # ld a,d; xor c0; ld d,a; ret


def expand(rom: bytearray) -> None:
    """2 MiB -> 4 MiB (MBC5). Every bank keeps its own number in its first byte: the game saves it from 0x4000."""
    assert len(rom) == 0x200000
    for b in range(128, 256):
        rom += bytes([b]) + b'\xff' * 0x3fff
    rom[0x148] = 0x07


def patch_far(rom: bytearray) -> None:
    """Let a table word of 0x8000-0xbfff point into the bank after the table's."""
    assert all(v == 0 for v in rom[FAR:FAR + len(FAR_STUB)]) or all(v == 0xff for v in rom[FAR:FAR + len(FAR_STUB)])
    rom[FAR:FAR + len(FAR_STUB)] = FAR_STUB
    for at in TABLE_READS:
        assert rom[at:at + 6] == bytes((0x19, 0x7e, 0x5f, 0x23, 0x7e, 0x57)), hex(at)
        rom[at:at + 6] = bytes((0xcd, FAR & 0xff, FAR >> 8, 0, 0, 0))


def load_english(paths: list[Path]) -> dict[str, str]:
    en: dict[str, str] = {}
    for p in paths:
        for k, v in json.loads(p.read_text()).items():
            v = v.get('en') if isinstance(v, dict) else v
            if isinstance(v, str) and v.strip():
                en[k] = v
    return en


def norm(s: str) -> str:
    s = ' '.join(s.split())
    for a, b in (('’', "'"), ('‘', "'"), ('“', '"'), ('”', '"'), ('—', '-'), ('–', '-'), ('...', '…'),
                 ('！', '!'), ('？', '?')):
        s = s.replace(a, b)
    return s


def tokens(s: str) -> list[tuple[str, int, bytes]]:
    """English line -> [(word, pixel width, bytes)] split on spaces; {NAME}/{CAT} count NAME_PX."""
    out = []
    for w in s.split(' '):
        b, width, i = bytearray(), 0, 0
        while i < len(w):
            if w.startswith('{NAME}', i):
                b += bytes(range(0xe7, 0xec)); width += NAME_PX; i += 6
            elif w.startswith('{CAT}', i):
                b += bytes(range(0xf4, 0xf9)); width += NAME_PX; i += 5
            else:
                ch = w[i]
                code = ENGLISH.get(ch, ENC.get(ch) if ch in SYMBOLS else None)
                if code is None:
                    raise ValueError(f'no glyph for {ch!r}')
                b.append(code); width += WIDTH[code]; i += 1
        if width:
            out.append((w, width, bytes(b)))
    return out


# words a line should not end on: they belong with what follows
BINDS = {'a', 'an', 'the', 'to', 'of', 'and', 'or', 'but', 'so', 'as', 'at', 'in', 'on', 'for', 'with', 'from',
         'my', 'your', 'her', 'his', 'our', 'their', 'i', "i'm", "i'll", "i've", 'be', 'is', 'am', 'are', 'very',
         'so', 'too', 'no', 'not', 'mr', 'mrs', 'miss'}


def balance(words: list[tuple[str, int, bytes]], rows: int, width: int) -> list[list[int]]:
    """Split words into exactly `rows` lines, choosing the breaks that read best."""
    space = WIDTH[SPACE]
    memo = {}

    def best(i, left):
        if (i, left) in memo:
            return memo[i, left]
        out = (float('inf'), [])
        w = -space
        for j in range(i, len(words)):
            w += space + words[j][1]
            if w > width:
                break
            if left == 1:
                if j < len(words) - 1:
                    continue
                cost, rest = 0, []
                if rows > 1:
                    if i == j:
                        cost += 40000                     # one word alone on the last row
                    cost += max(0, width // 3 - w) ** 2
            else:
                if j == len(words) - 1:
                    break
                tail, rest = best(j + 1, left - 1)
                word = words[j][0].lower()
                cost = (width - w) ** 2 + tail
                if word[-1:] in '.!?\u2026\u2665' or word[-1:] == ',':
                    cost -= 900 if word[-1:] == ',' else 2500
                elif word in BINDS:
                    cost += 5000
            if cost < out[0]:
                out = (cost, [list(range(i, j + 1))] + rest)
        memo[i, left] = out
        return out

    return best(0, rows)[1]


def wrap(s: str, width: int = LINE_PX) -> list[bytes]:
    """Wrap to width pixels in as few lines as a greedy fill needs; returns lines (bytes). A word longer than a line
    is split."""
    words = tokens(s)
    lines, cur, w, split = [], bytearray(), 0, False
    for _, n, b in words:
        if n > width:  # a word wider than the line: split it glyph by glyph
            split = True
            if cur: lines.append(bytes(cur)); cur, w = bytearray(), 0
            for c in b:
                if w + WIDTH[c] > width: lines.append(bytes(cur)); cur, w = bytearray(), 0
                cur.append(c); w += WIDTH[c]
            continue
        if w and w + WIDTH[SPACE] + n > width:
            lines.append(bytes(cur)); cur, w = bytearray(), 0
        if w:
            cur.append(SPACE); w += WIDTH[SPACE]
        cur += b; w += n
    if cur: lines.append(bytes(cur))
    if split or len(lines) < 2:
        return lines
    return [bytes([SPACE]).join(words[i][2] for i in row) for row in balance(words, len(lines), width)]


def paginate(s: str, width: int = LINE_PX, first: int = LINES) -> list[list[bytes]]:
    """Wrap into boxes of LINES rows (`first` rows for the first one). A box ends after a whole sentence where the
    sentences allow it; a sentence longer than a box flows on row by row."""
    pages, cur, room = [], '', first
    for part in re.split(r'(?:(?<=[.!?…♥])|(?<=[.!?…♥]["\'])) +', s):
        both = f'{cur} {part}' if cur else part
        if len(wrap(both, width)) <= room:
            cur = both
            continue
        if cur:
            pages.append(wrap(cur, width)); room = LINES
        lines = wrap(part, width)
        while len(lines) > room:
            pages.append(lines[:room]); lines = lines[room:]; room = LINES
        if any(n > width for _, n, _ in tokens(part)):   # a word split across rows: nothing can be added after it
            pages.append(lines); cur, room = '', LINES
        else:
            cur = ' '.join(part.split(' ')[-sum(len(ln.split(bytes([SPACE]))) for ln in lines):])
    if cur:
        pages.append(wrap(cur, width))
    return pages


def pad_to(px: int, target: int) -> bytes:
    """Blanks that move the pen from px to exactly target pixels."""
    n = max(0, target - px)
    return bytes([SPACE] * (n // WIDTH[SPACE]) + [PAD] * (n % WIDTH[SPACE]))


def box_prefix(jp_box: str) -> bytes:
    """Control codes of a Japanese box (speaker portrait F9, FA), kept in order at the box start."""
    codes = re.findall(r'\{F9:[0-9a-f]{2}:[0-9a-f]{2}\}|\{FA\}', jp_box)
    return ds.encode_text(''.join(codes), {})


CREDITS = {f'32:{a}' for a in ('427c 4290 42b7 42de 4305 432c 4365 439e 43c5 43fe 4412 444b 4484 44aa 44e3'.split())}


def credits_box(loc: str, jp_box: str, text: str) -> list[list[bytes]] | None:
    """A card of the staff roll, its English lines written "heading / name / name": one page, each line centred on the row of
    its Japanese line. The card is printed while it is still hidden, so a second page would wait there for a button and
    the roll would stop on an empty screen."""
    if loc not in CREDITS:
        return None
    rows = [r.strip() for r in jp_box.split('{FD}')]
    lines = text.split(' / ')
    if len(lines) != sum(map(bool, rows)) or len(rows) > LINES:
        raise ValueError(f'credits card: {len(lines)} English lines for {rows}')
    out = []
    for row in rows:
        line = wrap(lines.pop(0)) if row else [b'']
        if len(line) != 1:
            raise ValueError(f'credits line too long: {text!r}')
        px = sum(WIDTH[c] for c in line[0])
        out.append(pad_to(0, (LINE_PX - px) // 2) + line[0] if px else b'')
    return [out]


def build_string(jp_text: str, loc: str, en: dict[str, str], one_line: bool) -> tuple[bytes | None, str]:
    body = jp_text[:-4] if jp_text.endswith('{FF}') else jp_text
    boxes = body.split('{FE}')
    out = bytearray()
    for k, jb in enumerate(boxes):
        key = f'{loc}#{k}'
        stripped = re.sub(r'\{F9:\w\w:\w\w\}|\{FA\}|\{FD\}', '', jb).strip()
        if not stripped:                       # box of codes only: keep it as is
            out += ds.encode_text(jb, ENC);
            if k < len(boxes) - 1: out.append(0xfe)
            continue
        if key not in en:
            return None, f'missing {key}'
        try:
            text = norm(en[key])
            if one_line:
                lines = [b''.join(t[2] if i == 0 else b'\x9b' + t[2] for i, t in enumerate(tokens(text)))]
                if '{FD}' in jb:  # a list of names: keep the Japanese line count, English split on " / "
                    lines = [b'\x9b'.join(t[2] for t in tokens(part)) for part in text.split(' / ')]
            else:
                pages = credits_box(loc, jb, text) or choice_box(jb, text) or reply_box(jb, text) or label_box(jb, text)
                if pages is None:
                    # a Japanese line that opens with 2+ spaces leaves room for an icon: keep the indent
                    first = re.sub(r'\{F9:\w\w:\w\w\}|\{FA\}|^(\{FD\})+', '', jb)
                    ind = len(first) - len(first.lstrip(' '))
                    ind = ind if ind >= 2 else 0
                    lead = len(re.match(r'(\{FD\})*', re.sub(r'\{F9:\w\w:\w\w\}|\{FA\}', '', jb))[0]) // 4
                    pages = [[pad_to(0, 8 * ind) + ln for ln in page]
                             for page in paginate(text, LINE_PX - 8 * ind, LINES - lead)] or [[b'']]
                    if lead:                   # blank top rows the game fills itself (e.g. the date)
                        pages[0] = [b''] * lead + pages[0]
        except ValueError as e:
            return None, f'{key}: {e}'
        out += box_prefix(jb)
        if one_line:
            pages = [lines[i:i + LINES] for i in range(0, len(lines), LINES)] or [[b'']]
        for p, page in enumerate(pages):
            out += b'\xfd'.join(page)
            if p < len(pages) - 1: out.append(0xfe)
        if k < len(boxes) - 1: out.append(0xfe)
    out.append(0xff)
    return bytes(out), 'ok'


# Bank 40 code copies two strings by address (`ld hl,imm`), not through a table: 4d8a "あがった！" after a stat's
# name and number, and 4d90 "をひらめいた！" after a design's name. The dump sees them as one string (a suffix chain
# of two FD-ended lines), so the English is split back into its two sentences, each ended by FD, and the five code
# immediates are pointed at them.
STAT_SUFFIX = '40:4d8a'
STAT_SITES = ((0xa073a, 0x4d8a, 0), (0xa09d0, 0x4d90, 1), (0xa0a28, 0x4d90, 1), (0xa0b7a, 0x4d90, 1))


def stat_suffix(text: str) -> bytes:
    """"went up!" follows a stat's name and number on one line (a leading blank); "popped into her head!" starts its own
    line (the code is patched to copy it up to FF), because a design name can fill the whole row (126 px of 144)."""
    parts = re.split(r'(?<=[.!?]) ', norm(text))
    assert len(parts) == 2, f'stat suffix must be two sentences: {text!r}'
    words = [b'\x9b'.join(t[2] for t in tokens(part)) for part in parts]
    return b'\x9b' + words[0] + b'\xfd' + b'\xfd' + words[1] + b'\xff'


def patch_stat_suffix(rom: bytearray, orig: bytes, where: tuple[int, int], data: bytes) -> None:
    bank, at = where
    assert bank == 40
    second = at + data.index(0xfd) + 1   # the second sentence starts with its own FD
    for site, old, which in STAT_SITES:
        assert orig[site] == 0x21 and orig[site + 1] | orig[site + 2] << 8 == old, f'unexpected code at {site:#x}'
        rom[site + 1:site + 3] = (second if which else at).to_bytes(2, 'little')
        if which:                       # copy up to FF (not FD), so the string's leading FD is copied as a line break
            assert orig[site + 3:site + 6] == bytes((0x7e, 0xfe, 0xfd))
            rom[site + 5] = 0xff


# The same code builds its messages in 60 bytes of RAM (CE60): the saved style levels (CE9C), the list of raised stats or
# levels (CEA4) and the loop counters (CEB4, CEB5) follow at once. Three English lines run over them: endless text, or
# "Relaxed Ethnic 0 went up!" (stat number 255). So a page holds two stats, two levels or one design.
MESSAGE_ROOM = 60
MESSAGE_PAGES = (                             # file offset, original bytes, new bytes
    (0xa06ad, 'a728083e03856f', 'cb27000000856f'),   # list entry of a stat page: page * 2 (was page 2 = entry 3)
    (0xa0751, 'fe03', 'fe02'),                # stats on a page
    (0xa0797, 'fe02', 'fe03'),                # stat pages
    (0xa08bf, 'fe03', 'fe02'),                # levels on a page
    (0xa09eb, 'fe03', 'fe01'),                # designs on a page: learned by a level
    (0xa0ba3, 'fe03', 'fe01'),                # designs on a page: learned by a purchase
)


def patch_message_pages(rom: bytearray, orig: bytes, new: dict[str, bytes], strings: dict) -> None:
    for at, old, now in MESSAGE_PAGES:
        assert orig[at:at + len(old) // 2] == bytes.fromhex(old), f'unexpected code at {at:#x}'
        rom[at:at + len(now) // 2] = bytes.fromhex(now)
    if STAT_SUFFIX not in new:
        return
    stat, design = new[STAT_SUFFIX].split(b'\xfd', 1)

    def text(loc):
        return re.split(b'[\xfd\xff]', new[loc])[0] if loc in new else b''
    stats = sorted((len(text(f'40:{a}')) for a in ('4cdd', '4ce4', '4cea', '4cef', '4cf4', '4cfa')), reverse=True)
    levels = sorted((len(text(f'40:{a}')) for a in ('4d00', '4d11', '4d22', '4d34', '4d44', '4d55', '4d68', '4d79')), reverse=True)
    names = [len(text(k)) for k, v in strings.items() if v['source'] in ('bank40-nested', 'bank40-flat')]
    for what, size in (('stats', sum(stats[:2]) + 2 * (3 + len(stat) + 1)), ('levels', sum(levels[:2]) + 2),
                       ('a design', max(names) + len(design) + 1)):
        assert size <= MESSAGE_ROOM, f'message with {what}: {size} bytes, the buffer holds {MESSAGE_ROOM}'


ENC: dict[str, int] = {}
SYMBOLS = '✧💧ⒶⒷ♪★☆'  # the game's own icon glyphs, taken from the dump's charmap

# Choice lines: the cursor is drawn at fixed columns, so each label keeps its Japanese start column.
CHOICES = {'はい': 'Yes', 'いいえ': 'No', '／': '/', 'ファイル1': 'File 1', 'ファイル2': 'File 2'}
CHOICE_TAIL = re.compile(r'(\s*/?\s*\b(Yes|No|File ?[12])\b[.!]?)+\s*$')


def choice_box(jp_box: str, text: str) -> list[list[bytes]] | None:
    """A box whose last row is a row of choices: question rows, blank rows, then the labels in place. A question too
    long for the rows above the labels starts on earlier boxes."""
    lines = re.sub(r'\{F9:\w\w:\w\w\}|\{FA\}', '', jp_box).split('{FD}')
    last = lines[-1]
    fields = [(m.start(), m.group()) for m in re.finditer(r'[^ ]+', last)]
    if len(lines) < 2 or len(fields) < 2 or not all(f in CHOICES for _, f in fields):
        return None
    row, px = bytearray(), 0
    for col, f in fields:
        lab = bytes(ENGLISH[c] for c in CHOICES[f])
        t = max(8 * col, px + WIDTH[SPACE] if px else 0)
        row += pad_to(px, t); px = t
        row += lab; px += sum(WIDTH[c] for c in lab)
    pages = paginate(CHOICE_TAIL.sub('', text))
    room = len(lines) - 1
    tail = pages.pop() if pages else []
    if len(tail) > room:
        pages.append(tail[:-room]); tail = tail[-room:]
    return pages + [tail + [b''] * (room - len(tail)) + [bytes(row)]]


def label_box(jp_box: str, text: str) -> list[list[bytes]] | None:
    """A box with an empty row and then a label the game prints a value after (the shop's money): the English's last
    sentence, written without punctuation, stays on that row."""
    rows = re.sub(r'\{F9:\w\w:\w\w\}|\{FA\}', '', jp_box).split('{FD}')
    head, sep, label = text.rpartition('! ')
    if len(rows) != 3 or rows[1] or not rows[0] or not rows[2] or not sep or label[-1:] in '.!?…':
        return None
    top = wrap(head + '!')
    if len(top) > 2:
        return None
    return [top + [b''] * (2 - len(top)) + wrap(label)[:1]]


def reply_box(jp_box: str, text: str) -> list[list[bytes]] | None:
    """Two indented reply options, written "first / second": one row each, at the cursor's column."""
    rows = re.sub(r'\{F9:\w\w:\w\w\}|\{FA\}', '', jp_box).split('{FD}')
    options = text.split(' / ')
    if len(rows) != 2 or len(options) != 2 or not all(r.startswith(' ') for r in rows):
        return None
    out = []
    for option in options:
        wrapped = wrap(option, LINE_PX - 8)
        if len(wrapped) != 1:
            raise ValueError(f'reply option too long for one row: {option!r}')
        out.append(pad_to(0, 8) + wrapped[0])
    return [out]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--rom', type=Path, default=ROOT / 'build' / 'Majokko Mari-chan no Kisekae Monogatari (English).gbc')
    ap.add_argument('--dump', type=Path, default=ROOT / 'reference' / 'text' / 'jp-script.json')
    ap.add_argument('--en', type=Path, action='append', default=[])
    ap.add_argument('--report', type=Path, default=ROOT / 'build' / 'insert-report.tsv')
    a = ap.parse_args()

    global ENC
    orig = ds.load_rom(ds.ORIG)
    _, ENC = ds.build_codec(orig)
    rom = bytearray(a.rom.read_bytes())
    patch_font(rom)
    dump = json.loads(a.dump.read_text())
    en = load_english(sorted((ROOT / 'src' / 'text').glob('*.json')) + a.en)

    strings = {loc: s for loc, s in dump['strings'].items() if s.get('source') in TEXT_SOURCES}
    tables = dump['tables']
    refs: dict[str, list[tuple[str, int]]] = {}   # string loc -> (table, file offset of its pointer word)
    for tk, t in tables.items():
        for slot in t.get('slots', []):
            if slot.get('dynamic') or slot.get('pointer') not in strings:
                continue
            refs.setdefault(slot['pointer'], []).append((tk, ds.file_off(*ds.parse_loc(slot['address']))))

    report, new = [], {}
    for loc, s in strings.items():
        data, why = build_string(s['text'], loc, en, s['source'] != 'engine')
        if data is None:
            report.append((loc, 'japanese', why)); continue
        if loc not in refs:
            report.append((loc, 'japanese', 'no pointer to repoint')); continue
        if s['source'] == 'bank40-nested' and s['text'].endswith('{FD}'):
            data = data[:-1] + b'\xfd'       # FD = another design of this level follows; FF = the level's last
        new[loc] = data
    if STAT_SUFFIX in new:
        new[STAT_SUFFIX] = stat_suffix(en[STAT_SUFFIX + '#0'])

    def setup_sites(tk):
        """File offsets of (bank byte, pointer immediate) for each setup, or None if any is ambiguous."""
        t = tables[tk]; tb, tc = ds.parse_loc(tk)
        if t['kind'] != 'flat' or t['source'] != 'engine' or not t.get('setups'):
            return None
        sites = []
        for su in t['setups']:
            off = ds.file_off(*ds.parse_loc(su))
            if orig[off] != 0x3e or orig[off + 1] != tb:
                return None
            imm = [o + 1 for o in range(off - 40, off + 41)
                   if orig[o] in (0x11, 0x21) and orig[o + 1] | orig[o + 2] << 8 == tc
                   and orig[o + 3] in (0x3e, 0x7a, 0x7b, 0x7c, 0x7d)]
            if len(imm) != 1:
                return None
            sites.append((off + 1, imm[0]))
        return sites

    starts: dict[int, list[tuple[int, str]]] = {}
    for loc in dump['strings']:
        b, c = ds.parse_loc(loc); starts.setdefault(b, []).append((c, loc))
    tails = {}
    for b in range(1, 128):
        blk = orig[b * 0x4000:(b + 1) * 0x4000]
        tails[b] = len(blk) - len(blk.rstrip(b'\xff'))

    def plan(new, moved):
        """Place replaced strings still pointed at by an unmoved table, in their own bank."""
        home = {l: d for l, d in new.items() if any(tk not in moved for tk, _ in refs[l])}
        free: dict[int, list[list[int]]] = {}
        for loc in new:                       # old bytes are free once nothing unmoved still reads them
            b, c = ds.parse_loc(loc)
            end = ds.parse_loc(strings[loc]['end'])[1]          # exclusive
            if all(l in new for cc, l in starts[b] if c <= cc < end):
                free.setdefault(b, []).append([c, end])
        for b in {ds.parse_loc(l)[0] for l in new}:
            if tails[b] > 1:
                free.setdefault(b, []).append([0x8000 - tails[b] + 1, 0x8000])
        for b, iv in free.items():
            iv.sort(); m = []
            for s0, e0 in iv:
                if m and s0 <= m[-1][1]: m[-1][1] = max(m[-1][1], e0)
                else: m.append([s0, e0])
            free[b] = m
        out, fail = {}, []
        for loc in sorted(home, key=lambda l: (-len(home[l]), l)):
            b = ds.parse_loc(loc)[0]
            hole = next((h for h in free.get(b, []) if h[1] - h[0] >= len(home[loc])), None)
            if hole is None: fail.append(loc); continue
            out[loc] = (b, hole[0]); hole[0] += len(home[loc])
        return out, fail

    def moved_blob(tk):
        """A moved table's words (('rel', n) for a string of its own) and its strings (English, else the original
        bytes) as [(n, data)]."""
        slots = tables[tk]['slots']
        n = max(sl['index'] for sl in slots) + 1
        words = [None] * n; body = []; at = {}
        for sl in slots:
            loc = sl['pointer']
            if sl.get('dynamic') or loc not in strings:
                words[sl['index']] = int.from_bytes(bytes.fromhex(sl['raw']), 'little'); continue
            if loc not in at:
                if loc in new: data = new[loc]
                else:
                    b, c = ds.parse_loc(loc); e = ds.parse_loc(strings[loc]['end'])[1]
                    data = bytes(orig[ds.file_off(b, c):ds.file_off(b, c) + e - c])
                at[loc] = len(body); body.append((len(body), data))
            words[sl['index']] = ('rel', at[loc])
        return words, None, body

    def layout(tk, at0=0x4001):
        """A moved table as bank images, the first at address `at0` (offset 0 of a bank holds its number). Strings
        that do not fit the first bank go to the next one; their pointers are written as 0x8000-0xbfff, which the
        patched engine reads as "next bank" (see patch_far)."""
        words, body, at = moved_blob(tk)
        n = len(words)
        banks = [bytearray(), bytearray()]
        place = {}
        for pos, data in at:
            k = 0 if not banks[1] and at0 + 2 * n + len(banks[0]) + len(data) <= 0x8000 else 1
            base = at0 + 2 * n if k == 0 else 0x4001
            place[pos] = (base + len(banks[k])) ^ (0xc000 if k else 0)
            banks[k] += data
        assert len(banks[1]) <= 0x3fff, f'{tk}: too big for two banks'
        table = b''.join((place[w[1]] if isinstance(w, tuple) else w).to_bytes(2, 'little') for w in words)
        return [table + banks[0]] + ([banks[1]] if banks[1] else [])

    def allocate(moved):
        """table -> [(bank, address, image)] in the expanded ROM. Tables share a bank where they fit whole; the banks
        that the menu and graphics patches write (GFX_BANKS) are never used."""
        out, free = {}, {b: 0x4001 for b in range(128, 256) if b not in GFX_BANKS}
        images = {tk: layout(tk) for tk in moved}
        for tk in sorted(moved, key=lambda t: (-sum(map(len, images[t])), t)):
            if len(images[tk]) == 2:
                b = next(b for b, at in free.items() if at == 0x4001 and free.get(b + 1) == 0x4001)
                out[tk] = [(b + k, 0x4001, im) for k, im in enumerate(images[tk])]
            else:
                b = next((b for b, at in free.items() if at + len(images[tk][0]) <= 0x8000), None)
                assert b is not None, 'out of banks'
                out[tk] = [(b, free[b], layout(tk, free[b])[0])]
            for b, at, im in out[tk]:
                free[b] = at + len(im)
        return out

    moved: set[str] = set()
    while True:
        where, fail = plan(new, moved)
        if not fail: break
        grow = {tk for l in fail for tk, _ in refs[l] if tk not in moved and setup_sites(tk)}
        if grow:
            moved |= grow
            continue
        for loc in fail:
            report.append((loc, 'japanese', f'no room in bank {ds.parse_loc(loc)[0]} for {len(new[loc])} bytes'))
            del new[loc]

    # moved tables go to the new banks of the expanded ROM
    expand(rom)
    placed_text = allocate(moved)
    for tk, images in placed_text.items():
        for b, at, image in images:
            off = ds.file_off(b, at)
            assert set(rom[off:off + len(image)]) == {0xff}, f'{tk}: bank {b} is not free'
            rom[off:off + len(image)] = image
        dest, at = images[0][:2]
        for bank_at, imm_at in setup_sites(tk):
            rom[bank_at] = dest; rom[imm_at:imm_at + 2] = at.to_bytes(2, 'little')
        for sl in tables[tk]['slots']:
            if sl['pointer'] in new:
                report.append((sl['pointer'], 'english', f'moved with table {tk} to {dest}:{at:04x}'))
    patch_far(rom)
    screens.patch(rom, WIDTH)
    redraw.patch(rom, screens.bank0_code()[1]['copy'])

    for loc, (b, at) in where.items():
        data = new[loc]; off = ds.file_off(b, at)
        rom[off:off + len(data)] = data
        for tk, p in refs[loc]:
            if tk not in moved:
                rom[p:p + 2] = at.to_bytes(2, 'little')
        report.append((loc, 'english', f'{len(data)} bytes at {b}:{at:04x}'))
    if STAT_SUFFIX in where:
        patch_stat_suffix(rom, orig, where[STAT_SUFFIX], new[STAT_SUFFIX])
    patch_message_pages(rom, orig, new, strings)
    for tk, images in placed_text.items():
        for b, at, image in images:
            off = ds.file_off(b, at)
            assert rom[off:off + len(image)] == image, f'{tk}: a later patch wrote over its text in bank {b}'
    report = list({(r[0], r[1]): r for r in report}.values())
    placed = len(new)
    print(f'    {len(moved)} tables moved to free banks')

    # header checksum then global checksum
    x = 0
    for v in rom[0x134:0x14d]: x = (x - v - 1) & 0xff
    rom[0x14d] = x
    g = (sum(rom) - rom[0x14e] - rom[0x14f]) & 0xffff
    rom[0x14e:0x150] = g.to_bytes(2, 'big')
    a.rom.write_bytes(rom)
    a.report.parent.mkdir(exist_ok=True)
    a.report.write_text('loc\tstate\tnote\n' + ''.join('\t'.join(r) + '\n' for r in sorted(report, key=lambda r: ds.loc_sort_key(r[0]))))
    kept = sum(r[1] == 'japanese' for r in report)
    print(f'OK  {placed} strings in English, {kept} still Japanese ({len(en)} English boxes) -> {a.report.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
