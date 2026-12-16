#!/usr/bin/env python3
"""Step 3: dump every LZ graphics block of the ORIGINAL ROM, render it, and catalog it (all output gitignored).

    /usr/bin/python3 -I tools/gfx/routes.py          # first, optional: play the routes with the LZ log on
    /usr/bin/python3 -I tools/gfx/dump_graphics.py   # -> reference/gfx/

Sources of blocks:
  static   every `CALL 0x26d2` with fixed or table parameters (static_scan.py);
  runtime  build/drive/g_<route>/lz.log from routes.py (one line per decompressor call; the chunked decompressor is
           called once per frame with the same parameters until done, so lines repeat);
  raw      uncompressed sources found by hand: the font (bank 0 0x2e85) and faces 0-1 (bank 40 0x5b08).
Screens: every state in reference/emu/states/ saved on the original ROM is rendered (its own screenshot, both BG
maps with the state's CGB palettes) and its maps are read against the font: a BG cell whose tile is a font glyph
(tiles 0x00-0xff are the font, loaded by blocks 2:5ebe -> 0x9000 and 2:63ce -> 0x8800) is text drawn from the font
("type b"), so screens.tsv lists the text, the map address and the cells of each such row.

Outputs in reference/gfx/: blocks/<bank>_<addr>.bin and .png, catalog.tsv, catalog.json, screens/<state>*.png,
screens.tsv, sheets/ (contact sheets for reading by eye). `what_it_says` in the catalog is filled from
notes.tsv (tools/gfx/notes.tsv, readings by eye, committed: it holds no game art) or, for tilemaps that index the
font, decoded automatically.
"""

import glob
import json
import re
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(REPO / 'tools/emu'), str(REPO / 'tools/text')]

from PIL import Image  # noqa: E402

import gbgfx  # noqa: E402
import mss  # noqa: E402
import static_scan  # noqa: E402
from dump_script import build_codec  # noqa: E402
from lz import decompress  # noqa: E402

OUT = REPO / 'reference/gfx'
ROM_PATH = Path(glob.glob(str(REPO / 'roms/*(Japan)*.gbc'))[0])
FONT = 0x2e85
FONT_BLOCKS = {(2, 0x5ebe), (2, 0x63ce)}  # font copies: codes 0x00-0x7f at 0x9000, 0x80-0xff at 0x8800
FRAME = set(range(0xad, 0xb5)) | {0x9b}  # box border tiles and the blank: not text, not graphics
DAKU, HANDAKU = 0x8d, 0x8e


def kind_of(dest):
    if 0x8000 <= dest < 0x9800:
        return 'tiles'
    if 0x9800 <= dest < 0xa000:
        return 'tilemap'
    return 'wram'


def font_glyphs(rom):
    return {bytes(rom[FONT + 16 * c + 2 * r] for r in range(8)): c for c in range(256)}


def tile_key(data, off):
    return bytes(data[off + 2 * r] | data[off + 2 * r + 1] for r in range(8))


def decode_rows(cells, width, dmap):
    """Map cells (charmap codes) -> list of (row, col, text) for rows holding kana/letters.

    A dakuten (0x8d) or handakuten (0x8e) cell sits in the row above its letter, as in the text engine."""
    rows = []
    height = len(cells) // width
    for y in range(height):
        row = cells[y * width:(y + 1) * width]
        above = cells[(y - 1) * width:y * width] if y else [0x9b] * width
        txt, start, letters = [], None, 0
        for x, c in enumerate(row):
            ch = dmap.get(c)
            if c in FRAME or c in (DAKU, HANDAKU) or ch is None:
                ch = ' ' if c == 0x9b else ('|' if c in FRAME else ('゙' if c == DAKU else '゚' if c == HANDAKU else '·'))
                if ch == '·' or ch == '|':
                    ch = ' '
            else:
                letters += 1
                if start is None:
                    start = x
                mark = above[x] if x < len(above) else 0
                if mark == DAKU:
                    ch = _compose(ch, '゙')
                elif mark == HANDAKU:
                    ch = _compose(ch, '゚')
            txt.append(ch)
        s = ''.join(txt).replace('゙', ' ').replace('゚', ' ').strip()
        letters_set = {c for c in row if c not in FRAME and c not in (DAKU, HANDAKU) and c in dmap}
        if letters >= 2 and len(letters_set) >= 2:
            rows.append((y, start, re.sub(r' {2,}', '  ', s)))
    return rows


def _compose(ch, mark):
    import unicodedata
    out = unicodedata.normalize('NFC', ch + mark)
    return out if len(out) == 1 else ch


def wram_kind(d, dest):
    if 0xc000 <= dest < 0xd000:
        return 'tilemap'
    words = [d[i] | d[i + 1] << 8 for i in range(0, len(d) - 1, 2)]
    if d[:2] == b'\xff\x7f' and all(w < 0x8000 for w in words):
        return 'palettes'
    if all((b & 0x10) == 0 and (b & 7) <= 7 and b < 0x80 for b in d) and max(d) < 0x70 and len(set(d)) <= 24:
        return 'attrs'
    return 'tiles'


def runtime_loads():
    """-> list of (route, frame, bank, addr, dest, vbk, svbk, caller) in order, one per decompressed block."""
    loads = []
    for log in sorted(glob.glob(str(REPO / 'build/drive/g_*/lz.log'))):
        route = Path(log).parent.name[2:]
        prev = None
        for line in Path(log).read_text().split('\n'):
            p = line.split()
            if len(p) < 8:
                continue
            key = (int(p[1], 16), int(p[2], 16), int(p[3], 16), int(p[6]), int(p[7]))
            if key == prev:
                continue
            prev = key
            loads.append((route, int(p[0]), *key[:3], key[3], key[4], f'{int(p[4], 16)}:{p[5]}'))
    return loads


def screenshot(path):
    d = Path(path).read_bytes()
    raw = zlib.decompressobj().decompress(d[35:])
    w, h = 160, 144
    img = Image.new('RGB', (w, h))
    bpp = len(raw) // (w * h)
    px = []
    for i in range(w * h):
        if bpp == 2:
            v = raw[2 * i] | raw[2 * i + 1] << 8
            px.append(((v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3))
        else:
            px.append((raw[4 * i + 2], raw[4 * i + 1], raw[4 * i]))
    img.putdata(px)
    return img


def load_notes():
    notes = {}
    p = HERE / 'notes.tsv'
    if p.exists():
        for line in p.read_text().split('\n')[1:]:
            if line.strip() and not line.startswith('#'):
                k, *rest = line.split('\t')
                notes[k] = rest
    return notes


def contact_sheets(rows, per=48, cols=8, thumb=160):
    """sheets/<kind>_NN.png: thumbnails of every tiles/tilemap PNG with its id, for reading lettering by eye."""
    from PIL import ImageDraw
    for kind in ('tiles', 'tilemap'):
        items = [r for r in rows if r['kind'] == kind and not r.get('font_copy') and (OUT / r['png']).exists()]
        for page in range(0, len(items), per):
            chunk = items[page:page + per]
            rws = (len(chunk) + cols - 1) // cols
            img = Image.new('RGB', (cols * thumb, rws * (thumb + 12)), (255, 0, 255))
            dr = ImageDraw.Draw(img)
            for i, r in enumerate(chunk):
                t = Image.open(OUT / r['png'])
                sc = min(thumb / t.width, thumb / t.height, 2)
                t = t.resize((max(1, int(t.width * sc)), max(1, int(t.height * sc))), Image.NEAREST)
                x, y = i % cols * thumb, i // cols * (thumb + 12)
                img.paste(t, (x, y + 12))
                dr.text((x + 2, y), r['id'], fill=(0, 0, 0))
            img.save(OUT / 'sheets' / f'{kind}_{page // per:02d}.png')


def main():
    rom = ROM_PATH.read_bytes()
    dmap, _ = build_codec(rom)
    glyphs = font_glyphs(rom)
    notes = load_notes()
    (OUT / 'blocks').mkdir(parents=True, exist_ok=True)
    (OUT / 'screens').mkdir(parents=True, exist_ok=True)
    (OUT / 'sheets').mkdir(parents=True, exist_ok=True)

    blocks, sites = static_scan.scan(rom)
    cat = {}

    def entry(bank, addr):
        k = f'{bank}:{addr:04x}'
        if k not in cat:
            pos = static_scan.file_off(bank, addr)
            data, end = decompress(rom, pos)
            cat[k] = {'id': k, 'bank': bank, 'addr': addr, 'file_offset': pos, 'compressed': end - pos,
                      'size': len(data), 'dests': set(), 'sites': set(), 'routes': set(), 'source': set(),
                      'vbk': set(), 'data': data}
        return cat[k]

    for (b, a), v in blocks.items():
        e = entry(b, a)
        e['dests'] |= v['dests']; e['sites'] |= v['sites']; e['source'].add('static')
    loads = runtime_loads()
    for route, frame, b, a, dest, vbk, svbk, caller in loads:
        e = entry(b, a)
        e['dests'].add(dest); e['routes'].add(route); e['source'].add('runtime'); e['vbk'].add(vbk)
        e['sites'].add(caller)

    # Table pairing for static tilemaps: same calling bank, same entry count -> index i of a tile table
    # goes with index i of a map table.
    pair = {}
    by_shape = {}
    for s in sites:
        if s['shape'] == 'table' and s['entries']:
            by_shape.setdefault(len(s['entries']), []).append(s)
    for group in by_shape.values():
        tiles = [s for s in group if kind_of(s.get('dest', 0)) == 'tiles']
        maps = [s for s in group if kind_of(s.get('dest', 0)) != 'tiles']
        for m in maps:
            for i, (b, a) in enumerate(m['entries']):
                for t in tiles:
                    tb, ta = t['entries'][i]
                    lst = pair.setdefault(f'{b}:{a:04x}', [])
                    if (f'{tb}:{ta:04x}', t['dest']) not in lst:
                        lst.append((f'{tb}:{ta:04x}', t['dest']))

    # Runtime pairing: replay each route's loads into a VRAM image; a map is drawn with the VRAM at its load.
    vram_at = {}
    vrams = {}
    for route, frame, b, a, dest, vbk, svbk, caller in loads:
        v = vrams.setdefault(route, bytearray(0x4000))
        k = f'{b}:{a:04x}'
        d = cat[k]['data']
        if 0x8000 <= dest < 0xa000:
            o = dest - 0x8000 + (0x2000 if vbk else 0)
            v[o:o + len(d)] = d[:0x4000 - o]
        if kind_of(dest) != 'tiles' and k not in vram_at:
            vram_at[k] = bytes(v)

    font_vram = bytearray(0x4000)
    for (fb, fa), fo in (((2, 0x5ebe), 0x1000), ((2, 0x63ce), 0x0800)):
        fd = cat[f'{fb}:{fa:04x}']['data']
        font_vram[fo:fo + len(fd)] = fd
    rows = []
    for k, e in sorted(cat.items(), key=lambda kv: (kv[1]['bank'], kv[1]['addr'])):
        d = e['data']
        dests = sorted(e['dests'])
        kind = kind_of(dests[0]) if dests else 'unknown'
        if kind == 'wram' and any(0x9800 <= x for x in dests if x < 0xa000):
            kind = 'tilemap'
        # WRAM blocks (d000 in WRAM bank 2/3, c3bb, c700) are copied on later: CGB palettes (RGB555 words, bit 15
        # clear, white 0x7fff first), BG attribute maps (small bytes: palette 0-7 plus flag bits), else tile data.
        if kind == 'wram':
            kind = wram_kind(d, dests[0])
        name = f'{e["bank"]:03d}_{e["addr"]:04x}'
        (OUT / 'blocks' / f'{name}.bin').write_bytes(d)
        font_tiles = 0
        says = ''
        if kind == 'tiles' and len(d) % 16 == 0:
            font_tiles = sum(tile_key(d, o) in glyphs for o in range(0, len(d), 16))
            gbgfx.sheet(d, 16).save(OUT / 'blocks' / f'{name}.png')
        text_rows = []
        if kind == 'tilemap' or (kind == 'wram' and 0xc000 <= dests[0] < 0xd000):
            width = 32 if len(d) % 32 == 0 else 20
            # A map drawn from the font has the blank glyph 0x9b as its background.
            text_rows = decode_rows(list(d), width, dmap) if d.count(0x9b) >= len(d) // 4 else []
            vr = vram_at.get(k)
            if vr is None and k in pair:
                vr = bytearray(0x4000)
                for tk, tdest in pair[k]:
                    tb, ta = tk.split(':')
                    td = entry(int(tb), int(ta, 16))['data']
                    o = tdest - 0x8000
                    vr[o:o + len(td)] = td[:0x2000 - o]
            if vr is not None:
                # Tile addressing: maps in this game use 0x9000-signed when a 0x9000 tile block was loaded.
                unsigned = not any(vr[0x1000:0x1800])
                gbgfx.render_tilemap_block(d, vr, unsigned, None, width).save(OUT / 'blocks' / f'{name}.png')
            else:  # unpaired: draw with the font (0x9000 signed), so font text shows and pictures show as noise
                gbgfx.render_tilemap_block(d, font_vram, False, None, width).save(OUT / 'blocks' / f'{name}.png')
            if text_rows:
                says = ' / '.join(t for _, _, t in text_rows)
        n = notes.get(k)
        if n:
            says = n[0] + (f' [{says}]' if says and not n[0].startswith(says) else '')
        row = {'id': k, 'source_bank': e['bank'], 'source_addr': f'{e["addr"]:04x}',
               'file_offset': f'{e["file_offset"]:06x}', 'compressed': e['compressed'], 'size': e['size'],
               'dest': ','.join(f'{x:04x}' for x in dests), 'vram_bank': ','.join(map(str, sorted(e['vbk']))),
               'kind': kind, 'tiles': e['size'] // 16 if kind == 'tiles' else '',
               'font_tiles': font_tiles, 'font_copy': k in [f'{b}:{a:04x}' for b, a in FONT_BLOCKS],
               'text_type': ('font-map' if text_rows else '') if kind == 'tilemap' else (n[1] if n and len(n) > 1 else ''),
               'what_it_says': says or ('no text' if n is None and kind == 'tiles' and False else says),
               'found_by': '+'.join(sorted(e['source'])), 'routes': ','.join(sorted(e['routes'])),
               'sites': ','.join(sorted(e['sites'])), 'png': f'blocks/{name}.png'}
        if text_rows:
            row['font_cells'] = [{'row': y, 'col': x, 'text': t} for y, x, t in text_rows]
        rows.append(row)

    # raw (uncompressed) sources
    font = bytes(b for c in range(256) for r in range(8) for b in (rom[FONT + 16 * c + 2 * r],) * 2)
    gbgfx.sheet(font, 16).save(OUT / 'blocks/raw_font_2e85.png')
    (OUT / 'blocks/raw_font_2e85.bin').write_bytes(rom[FONT:FONT + 0x1000])
    rows.append({'id': 'raw:0:2e85', 'source_bank': 0, 'source_addr': '2e85', 'file_offset': '002e85',
                 'compressed': 0, 'size': 4096, 'dest': 'per glyph', 'kind': 'font (1bpp, rows doubled)',
                 'tiles': 256, 'what_it_says': 'the text font: digits, A-Z, kana, marks (charmap in dump_script.py)',
                 'found_by': 'raw', 'png': 'blocks/raw_font_2e85.png'})
    fo = static_scan.file_off(40, 0x5b08)
    faces = rom[fo:fo + 128]
    gbgfx.sheet(faces, 4).save(OUT / 'blocks/raw_faces_40_5b08.png')
    rows.append({'id': 'raw:40:5b08', 'source_bank': 40, 'source_addr': '5b08', 'file_offset': f'{fo:06x}',
                 'compressed': 0, 'size': 128, 'dest': '8500', 'kind': 'sprites', 'tiles': 8,
                 'what_it_says': 'no text (faces 00 Mari, 01 Mimi)', 'found_by': 'raw', 'png': 'blocks/raw_faces_40_5b08.png'})

    # screens
    srows = []
    for p in sorted(glob.glob(str(REPO / 'reference/emu/states/*.mss'))):
        if '(Japan)' not in mss.rom_name(p):
            continue
        n = Path(p).stem
        st = gbgfx.state_screen(mss.load(p))
        screenshot(p).save(OUT / 'screens' / f'{n}.png')
        a, b = gbgfx.render_state_maps(st)
        a.save(OUT / 'screens' / f'{n}_map9800.png'); b.save(OUT / 'screens' / f'{n}_map9c00.png')
        v = st['vram']
        unsigned = bool(st['lcdc'] & 0x10)
        for base, which in ((0x1800, '9800'), (0x1c00, '9c00')):
            cells = []
            for i in range(32 * 32):
                t = v[base + i]
                attr = v[0x2000 + base + i]
                off = (0x2000 if attr & 8 else 0) + gbgfx.tile_offset(t, unsigned)
                g = glyphs.get(tile_key(v, off))
                cells.append(t if g == t else (0x9b if g == 0x9b else -1))
            for y, x, t in decode_rows(cells, 32, dmap):
                srows.append({'state': n, 'map': which, 'row': y, 'col': x, 'text': t,
                              'font_slots': ' '.join(f'{c:02x}' for c in cells[y * 32:(y + 1) * 32]
                                                     if c >= 0 and c != 0x9b and c not in FRAME)})
    (OUT / 'screens.tsv').write_text('state\tmap\trow\tcol\ttext\tfont_slots\n' + ''.join(
        f'{r["state"]}\t{r["map"]}\t{r["row"]}\t{r["col"]}\t{r["text"]}\t{r["font_slots"]}\n' for r in srows))

    cols = ['id', 'source_bank', 'source_addr', 'file_offset', 'compressed', 'size', 'dest', 'vram_bank', 'kind',
            'tiles', 'font_tiles', 'font_copy', 'text_type', 'what_it_says', 'found_by', 'routes', 'sites', 'png']
    with open(OUT / 'catalog.tsv', 'w') as f:
        f.write('\t'.join(cols) + '\n')
        for r in rows:
            f.write('\t'.join(str(r.get(c, '')) for c in cols) + '\n')
    (OUT / 'catalog.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    contact_sheets(rows)
    kinds = {}
    for r in rows:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
    print(f'{len(rows)} entries {kinds}; runtime loads {len(loads)}; '
          f'{sum(1 for r in rows if r.get("text_type") == "font-map")} font-text maps; screens rows {len(srows)}')


if __name__ == '__main__':
    main()
