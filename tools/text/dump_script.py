#!/usr/bin/env python3
"""Dump the Japanese script tables from the original ROM.

    /usr/bin/python3 -I tools/text/dump_script.py [--rom PATH]
    /usr/bin/python3 -I tools/text/dump_script.py --check [--rom PATH]

Writes reference/text/jp-script.json and reference/text/jp-script.tsv (gitignored).
--check reads those files and verifies every string's raw bytes against the ROM,
the text decode/encode round trip, every table pointer slot, and the counts
without rewriting anything. Exits non-zero naming the first failing location.

Locations are `bank:offset` (decimal ROM bank, 4-digit lowercase hex CPU offset in
the bank window; bank 0 is fixed at CPU/file offset). Tables are discovered from
the `3e nn ea 11 ce` (`ld a,NN; ld (0xce11),a`) setups and the pointer load
(`ld de`/`ld hl`) nearby. Strings may overlap (suffix chains) and are stored as an
object keyed by location, one entry per unique location; repeated slot references
are kept in `tables` and counted in `summary.string_references` (table-slot
references only); template/orphan strings outside tables are counted in
`summary.standalone_entries`.

Text format: glyph codes 0x00-0xac, 0xb5-0xe6 (dakuten/handakuten kana),
0xe7-0xeb and 0xf4-0xf8 (runtime variable slots), 0xec (ellipsis), 0xee (UI mark,
escaped), 0xf3 (blank/UI glyph byte inside the messages at bank 4 `0x6c80` and
`0x6cd8`, escaped); controls 0xf9 xx yy, 0xfa, 0xfb, 0xfd (line), 0xfe (page),
0xff (end). Placeholders in `text`: {FD} {FE} {FF} {FA} {FB} {F9:xx:yy}
{ELLIPSIS} {VAR:E7}..{VAR:EB} {VAR:F4}..{VAR:F8}; other glyph codes are `<XX>`
(uppercase hex, e.g. <EE>, <F3>). The encoder is the exact inverse of the
decoder. Sources: engine, bank40-nested, bank40-flat, template, orphan.

Charmap: 0x00-0x09 digits, 0x0a-0x23 A-Z, 0x24-0x51 hiragana, 0x52-0x55 small
hiragana ゃゅょっ, 0x56-0x83 katakana, 0x84-0x87 ャュョッ, 0x88-0x8c ァィゥェォ,
0x8f ？, 0x90-0x96 月火水木金土日, 0x97 、, 0x98 。, 0x99 ・, 0x9b space, 0x9c ー,
0x9d 〜, 0x9e ／, 0x9f ！, 0xa1 ♥, 0xa2 ✧, 0xa3 💧, 0xab Ⓐ, 0xac Ⓑ;
0xb5-0xc8 hiragana dakuten (bases from bank 0 0x238c), 0xc9-0xdc katakana dakuten
(bank 0 0x23a0), 0xdd-0xe1 hiragana handakuten, 0xe2-0xe6 katakana handakuten.

No game files are committed; reference/ is gitignored.
"""

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NAME = 'Majokko Mari-chan no Kisekae Monogatari'
ORIG = REPO / 'roms' / 'Majokko Mari-chan no Kisekae Monogatari (Japan) (Rev 1) (SGB Enhanced) (GB Compatible).gbc'
ORIG_MD5 = 'c9a5171978e3587475bd6ffb17300b75'
ORIG_SIZE = 2097152
OUT_DIR = REPO / 'reference' / 'text'
JSON_OUT = OUT_DIR / 'jp-script.json'
TSV_OUT = OUT_DIR / 'jp-script.tsv'

BANK_SIZE = 0x4000
DEAD_CALL_FILE = 0xd5d2
DEAD_CALL_CPU = 0x55d2
DEAD_POINTER = 0x5617
MAX_STRING = 1500


def md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()


def load_rom(path: Path) -> bytes:
    if not path.exists():
        raise SystemExit(f'put the original dump in roms/: missing {path.name}')
    size = path.stat().st_size
    if size != ORIG_SIZE:
        raise SystemExit(f'{path.name}: {size} bytes, expected {ORIG_SIZE}')
    got = md5(path)
    if got != ORIG_MD5:
        raise SystemExit(f'{path.name}: md5 {got}, expected {ORIG_MD5}')
    return path.read_bytes()


def file_off(bank: int, cpu: int) -> int:
    if bank == 0:
        if not (0 <= cpu < BANK_SIZE):
            raise ValueError(f'bank 0 address outside 0x0000-0x3fff: {cpu:04x}')
        return cpu
    if not (0x4000 <= cpu <= 0x7fff):
        raise ValueError(f'bank {bank} CPU address {cpu:04x} outside 0x4000-0x7fff')
    return bank * BANK_SIZE + (cpu - 0x4000)


def fmt_loc(bank: int, cpu: int) -> str:
    return f'{bank}:{cpu:04x}'


def parse_loc(loc: str) -> tuple[int, int]:
    if not isinstance(loc, str) or ':' not in loc:
        raise ValueError(f'bad location {loc!r}')
    bank_s, off_s = loc.split(':', 1)
    if not bank_s.isdigit() or not re.fullmatch(r'[0-9a-f]{4}', off_s):
        raise ValueError(f'bad location {loc!r} (want bank:4-digit-lowercase-hex)')
    return int(bank_s), int(off_s, 16)


def loc_sort_key(loc: str) -> tuple[int, int]:
    bank, cpu = parse_loc(loc)
    return bank, cpu


# --- codec -----------------------------------------------------------------

HIRAGANA = 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん'
KATAKANA = 'アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン'
EXPECTED_HIRA_BASES = list(range(0x29, 0x2e)) + list(range(0x2e, 0x33)) + list(range(0x33, 0x38)) + list(range(0x3d, 0x42))
EXPECTED_KATA_BASES = list(range(0x5b, 0x60)) + list(range(0x60, 0x65)) + list(range(0x65, 0x6a)) + list(range(0x6f, 0x74))

VAR_TOKENS = {f'{b:02X}': b for b in list(range(0xe7, 0xec)) + list(range(0xf4, 0xf9))}


def build_codec(rom: bytes) -> tuple[dict[int, str], dict[str, int]]:
    decode_map: dict[int, str] = {}
    encode_map: dict[str, int] = {}

    def add(code: int, ch: str) -> None:
        if ch in encode_map:
            raise RuntimeError(f'duplicate charmap character {ch!r} at 0x{code:02x}')
        decode_map[code] = ch
        encode_map[ch] = code

    if len(HIRAGANA) != 46 or len(KATAKANA) != 46:
        raise RuntimeError('kana table length error')
    for i, ch in enumerate('0123456789'):
        add(i, ch)
    for i, ch in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZ'):
        add(0x0a + i, ch)
    for i, ch in enumerate(HIRAGANA):
        add(0x24 + i, ch)
    for i, ch in enumerate('ゃゅょっ'):
        add(0x52 + i, ch)
    for i, ch in enumerate(KATAKANA):
        add(0x56 + i, ch)
    for i, ch in enumerate('ャュョッ'):
        add(0x84 + i, ch)
    for i, ch in enumerate('ァィゥェォ'):
        add(0x88 + i, ch)
    add(0x8f, '？')
    for i, ch in enumerate('月火水木金土日'):
        add(0x90 + i, ch)
    for code, ch in (
        (0x97, '、'), (0x98, '。'), (0x99, '・'), (0x9b, ' '), (0x9c, 'ー'),
        (0x9d, '〜'), (0x9e, '／'), (0x9f, '！'), (0xa1, '♥'), (0xa2, '✧'),
        (0xa3, '💧'), (0xab, 'Ⓐ'), (0xac, 'Ⓑ'),
    ):
        add(code, ch)

    hira_bases = list(rom[0x238c:0x238c + 20])
    kata_bases = list(rom[0x23a0:0x23a0 + 20])
    if hira_bases != EXPECTED_HIRA_BASES:
        raise RuntimeError(f'bank 0 0x238c dakuten table changed: {hira_bases}')
    if kata_bases != EXPECTED_KATA_BASES:
        raise RuntimeError(f'bank 0 0x23a0 dakuten table changed: {kata_bases}')

    def compose(ch: str, mark: str) -> str:
        out = unicodedata.normalize('NFC', ch + mark)
        if len(out) != 1:
            raise RuntimeError(f'could not compose {ch!r} + {mark!r}')
        return out

    for i, base_code in enumerate(hira_bases):
        add(0xb5 + i, compose(decode_map[base_code], '\u3099'))
    for i, base_code in enumerate(kata_bases):
        add(0xc9 + i, compose(decode_map[base_code], '\u3099'))
    for i in range(5):
        add(0xdd + i, compose(decode_map[0x3d + i], '\u309a'))
        add(0xe2 + i, compose(decode_map[0x6f + i], '\u309a'))

    if ''.join(decode_map[0xb5 + i] for i in range(20)) != 'がぎぐげござじずぜぞだぢづでどばびぶべぼ':
        raise RuntimeError('hiragana dakuten mapping error')
    if ''.join(decode_map[0xc9 + i] for i in range(20)) != 'ガギグゲゴザジズゼゾダヂヅデドバビブベボ':
        raise RuntimeError('katakana dakuten mapping error')
    if ''.join(decode_map[0xdd + i] for i in range(5)) != 'ぱぴぷぺぽ':
        raise RuntimeError('hiragana handakuten mapping error')
    if ''.join(decode_map[0xe2 + i] for i in range(5)) != 'パピプペポ':
        raise RuntimeError('katakana handakuten mapping error')
    return decode_map, encode_map


def decode_bytes(data: bytes, decode_map: dict[int, str]) -> str:
    out: list[str] = []
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        if b == 0xfd:
            out.append('{FD}')
            i += 1
        elif b == 0xfe:
            out.append('{FE}')
            i += 1
        elif b == 0xff:
            out.append('{FF}')
            i += 1
        elif b == 0xfa:
            out.append('{FA}')
            i += 1
        elif b == 0xfb:
            out.append('{FB}')
            i += 1
        elif b == 0xf9:
            if i + 2 >= n:
                raise ValueError('truncated F9 control at end of string')
            out.append(f'{{F9:{data[i + 1]:02x}:{data[i + 2]:02x}}}')
            i += 3
        elif 0xe7 <= b <= 0xeb or 0xf4 <= b <= 0xf8:
            out.append(f'{{VAR:{b:02X}}}')
            i += 1
        elif b == 0xec:
            out.append('{ELLIPSIS}')
            i += 1
        elif b in decode_map:
            out.append(decode_map[b])
            i += 1
        else:
            out.append(f'<{b:02X}>')
            i += 1
    return ''.join(out)


HEX = '0123456789abcdefABCDEF'
HEX_UPPER = '0123456789ABCDEF'


def encode_text(text: str, encode_map: dict[str, int]) -> bytes:
    out = bytearray()
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '{':
            j = text.find('}', i + 1)
            if j < 0:
                raise ValueError(f'unterminated placeholder at character {i}')
            token = text[i + 1:j]
            if token == 'FD':
                out.append(0xfd)
            elif token == 'FE':
                out.append(0xfe)
            elif token == 'FF':
                out.append(0xff)
            elif token == 'FA':
                out.append(0xfa)
            elif token == 'FB':
                out.append(0xfb)
            elif token == 'ELLIPSIS':
                out.append(0xec)
            elif token.startswith('F9:'):
                parts = token[3:].split(':')
                if len(parts) != 2 or not all(len(p) == 2 and all(c in HEX for c in p) for p in parts):
                    raise ValueError(f'bad F9 placeholder {{{token}}} at character {i}')
                out.extend((0xf9, int(parts[0], 16), int(parts[1], 16)))
            elif token.startswith('VAR:'):
                var = token[4:]
                if var not in VAR_TOKENS:
                    raise ValueError(f'bad VAR placeholder {{{token}}} at character {i}')
                out.append(VAR_TOKENS[var])
            else:
                raise ValueError(f'unknown placeholder {{{token}}} at character {i}')
            i = j + 1
            continue
        if ch == '<':
            j = text.find('>', i + 1)
            if j != i + 3:
                raise ValueError(f'bad <XX> escape at character {i}')
            hx = text[i + 1:j]
            if len(hx) != 2 or any(c not in HEX_UPPER for c in hx):
                raise ValueError(f'bad <XX> escape {text[i:j + 1]!r} at character {i}')
            out.append(int(hx, 16))
            i = j + 1
            continue
        if ch in encode_map:
            out.append(encode_map[ch])
            i += 1
            continue
        raise ValueError(f'unmapped character {ch!r} at character {i}')
    return bytes(out)


# --- string/table parsing --------------------------------------------------

def is_allowed_glyph(b: int) -> bool:
    return (
        0x00 <= b <= 0xac
        or 0xb5 <= b <= 0xe6
        or 0xe7 <= b <= 0xeb
        or b in (0xec, 0xee, 0xf3)
        or 0xf4 <= b <= 0xf8
    )


def is_kana_code(b: int) -> bool:
    return (0x24 <= b <= 0x8c) or (0xb5 <= b <= 0xe6)


def bank_max_len(bank: int, cpu: int, rom: bytes) -> int:
    end_cpu = BANK_SIZE if bank == 0 else 0x8000
    start = file_off(bank, cpu)
    return min(MAX_STRING, end_cpu - cpu, len(rom) - start)


def parse_engine_string(rom: bytes, bank: int, ptr: int) -> tuple[bytes, int, str] | None:
    start = file_off(bank, ptr)
    limit = bank_max_len(bank, ptr, rom)
    if limit <= 0:
        return None
    kana = False
    last_fd_end: int | None = None
    i = 0
    while i < limit:
        b = rom[start + i]
        if b == 0xff:
            return rom[start:start + i + 1], i + 1, 'ff'
        if b == 0xfd:
            i += 1
            last_fd_end = i
            continue
        if b in (0xfe, 0xfa, 0xfb):
            i += 1
            continue
        if b == 0xf9:
            if i + 2 >= limit:
                break
            i += 3
            continue
        if is_allowed_glyph(b):
            if is_kana_code(b):
                kana = True
            i += 1
            continue
        break
    if last_fd_end is not None and kana:
        return rom[start:start + last_fd_end], last_fd_end, 'backtrack'
    return None


def parse_line_string(rom: bytes, bank: int, ptr: int) -> tuple[bytes, int] | None:
    start = file_off(bank, ptr)
    limit = bank_max_len(bank, ptr, rom)
    if limit <= 0:
        return None
    i = 0
    while i < limit:
        b = rom[start + i]
        if b in (0xfd, 0xff):
            return rom[start:start + i + 1], i + 1
        if is_allowed_glyph(b):
            i += 1
            continue
        return None
    return None


def read_word(rom: bytes, bank: int, cpu: int) -> int:
    fo = file_off(bank, cpu)
    return rom[fo] | (rom[fo + 1] << 8)


def scan_setups(rom: bytes) -> tuple[list[dict], list[dict]]:
    """Find ce11 table setups and resolve their table bank/pointer.

    Returns (resolved_setups_by_table, unresolved).
    """
    resolved: dict[tuple[int, int], list[dict]] = {}
    unresolved: list[dict] = []
    for m in re.finditer(b'\x3e.\xea\x11\xce', rom, re.DOTALL):
        off = m.start()
        bank = off // BANK_SIZE
        cpu = off % BANK_SIZE + (0 if bank == 0 else 0x4000)
        setup = {
            'bank': bank,
            'cpu': cpu,
            'file': off,
            'table_bank': rom[off + 1],
            'location': fmt_loc(bank, cpu),
        }
        candidates: set[int] = set()
        lo = max(0, off - 40)
        hi = min(len(rom) - 3, off + 41)
        for o in range(lo, hi):
            op = rom[o]
            if op not in (0x11, 0x21):
                continue
            if o > 0 and rom[o - 1] == 0xea and op == 0x11 and rom[o + 1] == 0xce:
                continue
            ptr = rom[o + 1] | (rom[o + 2] << 8)
            if not (0x4000 <= ptr <= 0x7fff):
                continue
            if rom[o + 3] not in (0x3e, 0x7a, 0x7b, 0x7c, 0x7d):
                continue
            after = rom[o + 3:o + 3 + 32]
            if b'\xea\x0f\xce' in after and b'\xea\x10\xce' in after:
                candidates.add(ptr)
        if len(candidates) == 1:
            ptr = next(iter(candidates))
            resolved.setdefault((setup['table_bank'], ptr), []).append(setup)
        else:
            setup['candidates'] = sorted(candidates)
            unresolved.append(setup)
    return resolved, unresolved


def slot_obj(bank: int, index: int, slot_cpu: int, raw: str, pointer: str, dynamic: bool = False) -> dict:
    d = {
        'index': index,
        'address': fmt_loc(bank, slot_cpu),
        'raw': raw,
        'pointer': pointer,
    }
    if dynamic:
        d['dynamic'] = True
    return d


def parse_engine_table(rom: bytes, bank: int, ptr: int) -> tuple[list[dict], list[dict]]:
    slots: list[dict] = []
    strings: list[dict] = []
    min_target: int | None = None
    i = 0
    while True:
        slot_cpu = ptr + 2 * i
        if not (0x4000 <= slot_cpu and slot_cpu + 1 <= 0x7fff):
            break
        if min_target is not None and slot_cpu >= min_target:
            break
        fo = file_off(bank, slot_cpu)
        word = rom[fo] | (rom[fo + 1] << 8)
        raw = rom[fo:fo + 2].hex()
        if 0xc000 <= word <= 0xdfff:
            slots.append(slot_obj(bank, i, slot_cpu, raw, f'wram:{word:04x}', dynamic=True))
            i += 1
            continue
        if not (0x4000 <= word <= 0x7fff):
            break
        parsed = parse_engine_string(rom, bank, word)
        if parsed is None:
            break
        data, length, term = parsed
        slots.append(slot_obj(bank, i, slot_cpu, raw, fmt_loc(bank, word)))
        strings.append({'cpu': word, 'data': data, 'length': length, 'terminator': term})
        min_target = word if min_target is None else min(min_target, word)
        i += 1
    return slots, strings


def parse_line_table(rom: bytes, bank: int, ptr: int) -> tuple[list[dict], list[dict]]:
    slots: list[dict] = []
    strings: list[dict] = []
    min_target: int | None = None
    i = 0
    while True:
        slot_cpu = ptr + 2 * i
        if not (0x4000 <= slot_cpu and slot_cpu + 1 <= 0x7fff):
            break
        if min_target is not None and slot_cpu >= min_target:
            break
        fo = file_off(bank, slot_cpu)
        word = rom[fo] | (rom[fo + 1] << 8)
        raw = rom[fo:fo + 2].hex()
        if not (0x4000 <= word <= 0x7fff):
            break
        parsed = parse_line_string(rom, bank, word)
        if parsed is None:
            break
        data, length = parsed
        slots.append(slot_obj(bank, i, slot_cpu, raw, fmt_loc(bank, word)))
        strings.append({'cpu': word, 'data': data, 'length': length, 'terminator': 'line'})
        min_target = word if min_target is None else min(min_target, word)
        i += 1
    return slots, strings


def make_entry(
    bank: int,
    cpu: int,
    data: bytes,
    source: str,
    table: str | None,
    decode_map: dict[int, str],
    extra: dict | None = None,
) -> dict:
    entry = {
        'text': decode_bytes(data, decode_map),
        'bytes': data.hex(),
        'codes': ' '.join(f'{b:02x}' for b in data),
        'end': fmt_loc(bank, cpu + len(data)),
        'source': source,
        'table': table,
    }
    if extra:
        entry.update(extra)
    return entry


def add_string_entry(entries: dict[str, dict], bank: int, cpu: int, entry: dict) -> None:
    loc = fmt_loc(bank, cpu)
    previous = entries.get(loc)
    if previous is None:
        entries[loc] = entry
    elif previous != entry:
        raise RuntimeError(f'conflicting string entries at {loc}')


# --- dump assembly ---------------------------------------------------------

def build_data(rom: bytes) -> tuple[dict, list[str]]:
    decode_map, _ = build_codec(rom)
    warnings: list[str] = []
    notes: list[str] = []

    resolved, unresolved = scan_setups(rom)
    setup_count = sum(len(v) for v in resolved.values()) + len(unresolved)
    for setup in unresolved:
        msg = (
            f'unresolved ce11 setup at {setup["location"]}: '
            f'candidates={[hex(c) for c in setup["candidates"]]}'
        )
        warnings.append(msg)
        notes.append(msg)
    if not unresolved and setup_count != 178:
        warnings.append(f'unexpected ce11 setup count: {setup_count}')

    tables: dict[str, dict] = {}
    string_entries: dict[str, dict] = {}
    engine_table_count = 0
    engine_string_count = 0
    wram_slots = 0
    wram_addresses: set[int] = set()

    for (bank, ptr) in sorted(resolved):
        table_key = fmt_loc(bank, ptr)
        slots, strings = parse_engine_table(rom, bank, ptr)
        setups = sorted(resolved[(bank, ptr)], key=lambda s: (s['bank'], s['cpu']))
        tables[table_key] = {
            'bank': bank,
            'kind': 'flat',
            'source': 'engine',
            'setups': [s['location'] for s in setups],
            'slots': slots,
        }
        engine_table_count += 1
        for slot in slots:
            if slot.get('dynamic'):
                wram_slots += 1
                wram_addresses.add(int(slot['pointer'].split(':')[1], 16))
        for item in strings:
            extra = None
            if item['terminator'] == 'backtrack':
                extra = {'terminated_by': 'backtrack'}
            entry = make_entry(bank, item['cpu'], item['data'], 'engine', table_key, decode_map, extra)
            add_string_entry(string_entries, bank, item['cpu'], entry)
            engine_string_count += 1

    # Bank 40 nested table: 8 top -> 8 mid (4 each) -> 32 leaf (4 each) -> 128 names.
    nested_bank = 40
    top_cpu = 0x4d98
    top_slots: list[dict] = []
    nested_tables_count = 0
    leaf_count = 0
    top_key = fmt_loc(nested_bank, top_cpu)
    for top_i in range(8):
        slot_cpu = top_cpu + 2 * top_i
        fo = file_off(nested_bank, slot_cpu)
        word = rom[fo] | (rom[fo + 1] << 8)
        if not (0x4000 <= word <= 0x7fff):
            raise RuntimeError(f'bank 40 nested top table bad entry {top_i}: {word:04x}')
        top_slots.append(slot_obj(nested_bank, top_i, slot_cpu, rom[fo:fo + 2].hex(), fmt_loc(nested_bank, word)))
        mid_cpu = word
        mid_key = fmt_loc(nested_bank, mid_cpu)
        mid_slots: list[dict] = []
        nested_tables_count += 1
        leaf_tables = []
        for mid_i in range(4):
            mslot_cpu = mid_cpu + 2 * mid_i
            mfo = file_off(nested_bank, mslot_cpu)
            mword = rom[mfo] | (rom[mfo + 1] << 8)
            if not (0x4000 <= mword <= 0x7fff):
                raise RuntimeError(f'bank 40 nested mid table {mid_key} bad entry {mid_i}: {mword:04x}')
            mid_slots.append(
                slot_obj(nested_bank, mid_i, mslot_cpu, rom[mfo:mfo + 2].hex(), fmt_loc(nested_bank, mword))
            )
            leaf_cpu = mword
            leaf_key = fmt_loc(nested_bank, leaf_cpu)
            leaf_slots: list[dict] = []
            nested_tables_count += 1
            leaf_tables.append((leaf_key, leaf_cpu, leaf_slots))
            for leaf_i in range(4):
                lslot_cpu = leaf_cpu + 2 * leaf_i
                lfo = file_off(nested_bank, lslot_cpu)
                lword = rom[lfo] | (rom[lfo + 1] << 8)
                if not (0x4000 <= lword <= 0x7fff):
                    raise RuntimeError(f'bank 40 nested leaf table {leaf_key} bad entry {leaf_i}: {lword:04x}')
                parsed = parse_line_string(rom, nested_bank, lword)
                if parsed is None:
                    raise RuntimeError(f'bank 40 nested leaf string unparseable at {fmt_loc(nested_bank, lword)}')
                data, length = parsed
                leaf_slots.append(
                    slot_obj(nested_bank, leaf_i, lslot_cpu, rom[lfo:lfo + 2].hex(), fmt_loc(nested_bank, lword))
                )
                nested_entry = make_entry(nested_bank, lword, data, 'bank40-nested', leaf_key, decode_map)
                add_string_entry(string_entries, nested_bank, lword, nested_entry)
                leaf_count += 1
            tables[leaf_key] = {
                'bank': nested_bank,
                'kind': 'nested',
                'level': 'leaf',
                'source': 'bank40-nested',
                'path': [top_i, mid_i],
                'slots': leaf_slots,
            }
        tables[mid_key] = {
            'bank': nested_bank,
            'kind': 'nested',
            'level': 'mid',
            'source': 'bank40-nested',
            'path': [top_i],
            'slots': mid_slots,
        }
    tables[top_key] = {
        'bank': nested_bank,
        'kind': 'nested',
        'level': 'top',
        'source': 'bank40-nested',
        'slots': top_slots,
    }

    # Bank 40 flat item/clothing names at 0x53d2 (58 entries).
    flat_bank = 40
    flat_cpu = 0x53d2
    flat_key = fmt_loc(flat_bank, flat_cpu)
    flat_slots, flat_strings = parse_line_table(rom, flat_bank, flat_cpu)
    tables[flat_key] = {
        'bank': flat_bank,
        'kind': 'flat',
        'source': 'bank40-flat',
        'slots': flat_slots,
    }
    flat_entries = []
    for item in flat_strings:
        entry = make_entry(flat_bank, item['cpu'], item['data'], 'bank40-flat', flat_key, decode_map)
        add_string_entry(string_entries, flat_bank, item['cpu'], entry)
        flat_entries.append(entry)

    # Bank 29 UI template at 0x7d39 (55 bytes, copied to WRAM 0xc34e).
    template_bank = 29
    template_cpu = 0x7d39
    template_parsed = parse_engine_string(rom, template_bank, template_cpu)
    if template_parsed is None:
        raise RuntimeError(f'bank 29 template unparseable at {fmt_loc(template_bank, template_cpu)}')
    template_data, template_len, _ = template_parsed
    if template_len != 55 or template_data[-1] != 0xff:
        raise RuntimeError(f'bank 29 template is {template_len} bytes, expected 55 ending in ff')
    template_entry = make_entry(
        template_bank, template_cpu, template_data, 'template', None, decode_map, {'template': True}
    )
    add_string_entry(string_entries, template_bank, template_cpu, template_entry)

    # Bank 81 orphan string at 0x6d86 (9 bytes).
    orphan_bank = 81
    orphan_cpu = 0x6d86
    orphan_parsed = parse_engine_string(rom, orphan_bank, orphan_cpu)
    if orphan_parsed is None:
        raise RuntimeError(f'bank 81 orphan unparseable at {fmt_loc(orphan_bank, orphan_cpu)}')
    orphan_data, orphan_len, _ = orphan_parsed
    if orphan_len != 9 or orphan_data[-1] != 0xff:
        raise RuntimeError(f'bank 81 orphan is {orphan_len} bytes, expected 9 ending in ff')
    orphan_entry = make_entry(
        orphan_bank, orphan_cpu, orphan_data, 'orphan', None, decode_map, {'orphan': True}
    )
    add_string_entry(string_entries, orphan_bank, orphan_cpu, orphan_entry)

    # Dead call at bank 3 file 0xd5d2 (CPU 0x55d2): verify and note, don't fail.
    dead = rom[DEAD_CALL_FILE:DEAD_CALL_FILE + 3]
    if dead != b'\xcd\x3d\x1c':
        raise RuntimeError(f'dead call site at file 0x{DEAD_CALL_FILE:x} changed: {dead.hex()}')
    if b'\x11\x17\x56' not in rom[DEAD_CALL_FILE - 16:DEAD_CALL_FILE]:
        raise RuntimeError('dead call site pointer load 0x5617 not found')
    if (3, DEAD_POINTER) in resolved:
        raise RuntimeError('dead call table pointer 0x5617 unexpectedly has a ce11 setup')
    if b'\x3e\x03\xea\x11\xce' in rom[DEAD_CALL_FILE - 40:DEAD_CALL_FILE + 40]:
        raise RuntimeError('dead call site unexpectedly has a ce11 setup nearby')
    dead_note = (
        f'dead call 0x1c3d at bank 3 CPU 0x{DEAD_CALL_CPU:04x} (file 0x{DEAD_CALL_FILE:x}) skipped: '
        f'table pointer 0x{DEAD_POINTER:04x} has no ce11 setup and is code'
    )
    notes.append(dead_note)
    warnings.append(dead_note)

    unique_string_count = len(string_entries)
    engine_unique_count = sum(1 for e in string_entries.values() if e['source'] == 'engine')
    table_string_references = engine_string_count + leaf_count + len(flat_entries)
    standalone_entries = sum(1 for e in string_entries.values() if e['table'] is None)
    backtrack_count = sum(1 for e in string_entries.values() if e.get('terminated_by') == 'backtrack')

    # Sanity assertions for this ROM (expected counts from recon, re-verified here).
    checks = (
        (setup_count, 178, 'ce11 setups'),
        (len(resolved), 173, 'engine tables'),
        (engine_string_count, 4723, 'engine string references'),
        (engine_unique_count, 3553, 'unique engine strings'),
        (leaf_count, 128, 'nested leaf names'),
        (len(flat_entries), 58, 'flat names'),
        (template_len, 55, 'template bytes'),
        (orphan_len, 9, 'orphan bytes'),
        (wram_slots, 5, 'WRAM slots'),
        (len(wram_addresses), 4, 'distinct WRAM addresses'),
        (unique_string_count, 3741, 'unique strings'),
        (table_string_references, 4909, 'table slot string references'),
        (standalone_entries, 2, 'standalone entries'),
        (backtrack_count, 9, 'backtrack strings'),
    )
    for got, want, label in checks:
        if got != want:
            raise RuntimeError(f'parser sanity check failed: {label} = {got}, expected {want}')

    strings_sorted = {k: string_entries[k] for k in sorted(string_entries, key=loc_sort_key)}
    tables_sorted = {k: tables[k] for k in sorted(tables, key=loc_sort_key)}
    nested_structure = 1 + 8 + 32  # top + mid + leaf tables
    summary = {
        'setups': setup_count,
        'unresolved_setups': len(unresolved),
        'strings': unique_string_count,
        'string_references': table_string_references,
        'standalone_entries': standalone_entries,
        'engine_strings': engine_string_count,
        'unique_engine_strings': engine_unique_count,
        'nested_names': leaf_count,
        'flat_names': len(flat_entries),
        'template_entries': 1,
        'orphan_entries': 1,
        'backtrack_strings': backtrack_count,
        'tables': len(tables_sorted),
        'engine_tables': engine_table_count,
        'nested_tables': nested_structure,
        'flat_tables': 1,
        'wram_slots': wram_slots,
        'wram_addresses': len(wram_addresses),
    }
    data = {
        'strings': strings_sorted,
        'tables': tables_sorted,
        'notes': notes,
        'summary': summary,
    }
    return data, warnings


# --- output / check --------------------------------------------------------

def render_json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + '\n'


def render_tsv(data: dict) -> str:
    lines = ['location\ttable\tsource\tbytes\ttext']
    for loc, entry in sorted(data['strings'].items(), key=lambda kv: loc_sort_key(kv[0])):
        table = entry.get('table') or ''
        lines.append(
            '\t'.join([loc, table, entry['source'], entry['bytes'], entry['text']])
        )
    return '\n'.join(lines) + '\n'


def run_dump(rom: bytes) -> None:
    data, warnings = build_data(rom)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(render_json(data), encoding='utf-8')
    TSV_OUT.write_text(render_tsv(data), encoding='utf-8')
    for msg in warnings:
        print(f'warning: {msg}', file=sys.stderr)
    s = data['summary']
    print(f'wrote {JSON_OUT.relative_to(REPO)} and {TSV_OUT.relative_to(REPO)}')
    print(
        f'strings {s["strings"]} unique (engine {s["unique_engine_strings"]}, nested {s["nested_names"]}, '
        f'flat {s["flat_names"]}, template {s["template_entries"]}, orphan {s["orphan_entries"]}); '
        f'slot references {s["string_references"]} (engine {s["engine_strings"]}), '
        f'standalone entries {s["standalone_entries"]}'
    )
    print(
        f'tables {s["tables"]} (engine {s["engine_tables"]}, nested {s["nested_tables"]}, flat {s["flat_tables"]}); '
        f'setups {s["setups"]}; WRAM slots {s["wram_slots"]} at {s["wram_addresses"]} addresses'
    )


def fail(loc: str, msg: str) -> None:
    raise SystemExit(f'check failed at {loc}: {msg}')


def check_entry_against_rom(
    rom: bytes,
    decode_map: dict[int, str],
    encode_map: dict[str, int],
    loc: str,
    entry: object,
) -> None:
    if not isinstance(entry, dict):
        fail(loc, 'string entry is not an object')
    try:
        bank, cpu = parse_loc(loc)
    except ValueError as e:
        fail(loc, f'bad string key: {e}')
    for field in ('text', 'bytes', 'codes', 'end', 'source', 'table'):
        if field not in entry:
            fail(loc, f'missing field {field!r}')
    if not isinstance(entry['text'], str):
        fail(loc, 'text is not a string')
    if not isinstance(entry['bytes'], str):
        fail(loc, 'bytes is not a string')
    if not isinstance(entry['codes'], str):
        fail(loc, 'codes is not a string')
    if not isinstance(entry['end'], str):
        fail(loc, 'end is not a string')
    if not isinstance(entry['source'], str):
        fail(loc, 'source is not a string')
    if entry['table'] is not None and not isinstance(entry['table'], str):
        fail(loc, 'table is not a string or null')
    for flag in ('template', 'orphan'):
        if flag in entry and type(entry[flag]) is not bool:
            fail(loc, f'{flag} is not a boolean: {entry[flag]!r}')
    if 'terminated_by' in entry and not isinstance(entry['terminated_by'], str):
        fail(loc, f'terminated_by is not a string: {entry["terminated_by"]!r}')
    try:
        data = bytes.fromhex(entry['bytes'])
    except ValueError:
        fail(loc, f'invalid bytes hex {entry["bytes"]!r}')
    try:
        off = file_off(bank, cpu)
    except ValueError as e:
        fail(loc, str(e))
    end_cpu_limit = BANK_SIZE if bank == 0 else 0x8000
    if cpu + len(data) > end_cpu_limit:
        fail(loc, 'bytes cross bank window')
    if off < 0 or off + len(data) > len(rom):
        fail(loc, 'bytes extend past ROM')
    actual = rom[off:off + len(data)]
    if actual != data:
        fail(loc, f'bytes differ from ROM (ROM {actual.hex()}, listed {data.hex()})')
    codes = ' '.join(f'{b:02x}' for b in data)
    if entry['codes'] != codes:
        fail(loc, 'codes differ from raw bytes')
    expected_end = fmt_loc(bank, cpu + len(data))
    if entry['end'] != expected_end:
        fail(loc, f'end {entry["end"]!r} != {expected_end!r}')
    try:
        encoded = encode_text(entry['text'], encode_map)
    except ValueError as e:
        fail(loc, f'cannot encode text: {e}')
    if encoded != data:
        fail(loc, f'decode->encode differs from bytes (got {encoded.hex()}, want {data.hex()})')
    try:
        decoded = decode_bytes(data, decode_map)
    except ValueError as e:
        fail(loc, f'cannot decode bytes: {e}')
    if decoded != entry['text']:
        fail(loc, 'text does not equal decoded bytes')


def check_table_against_rom(rom: bytes, key: str, table: object) -> None:
    if not isinstance(table, dict):
        fail(key, 'table entry is not an object')
    try:
        tbank, _ = parse_loc(key)
    except ValueError as e:
        fail(key, str(e))
    bank = table.get('bank')
    if type(bank) is not int:
        fail(key, f'bank is not an integer: {bank!r}')
    if bank != tbank:
        fail(key, f'bank {bank} != key bank {tbank}')
    for field in ('kind', 'source', 'level'):
        if field in table and not isinstance(table[field], str):
            fail(key, f'{field} is not a string: {table[field]!r}')
    if 'path' in table:
        path = table['path']
        if not isinstance(path, list) or any(type(p) is not int for p in path):
            fail(key, f'path is not a list of integers: {path!r}')
    if 'setups' in table:
        setups = table['setups']
        if not isinstance(setups, list) or any(not isinstance(s, str) for s in setups):
            fail(key, f'setups is not a list of strings: {setups!r}')
    slots = table.get('slots')
    if not isinstance(slots, list):
        fail(key, 'table slots is not a list')
    for pos, slot in enumerate(slots):
        if not isinstance(slot, dict):
            fail(key, f'slot {pos} is not an object')
        index = slot.get('index')
        if type(index) is not int:
            fail(key, f'slot {pos} index is not an integer: {index!r}')
        if 'dynamic' in slot and type(slot['dynamic']) is not bool:
            fail(key, f'slot {pos} dynamic is not a boolean: {slot["dynamic"]!r}')
        addr = slot.get('address')
        if not isinstance(addr, str):
            fail(key, f'slot {pos} address is not a string: {addr!r}')
        try:
            sbank, scpu = parse_loc(addr)
        except ValueError as e:
            fail(addr, str(e))
        if sbank != tbank:
            fail(addr, f'slot bank {sbank} != table bank {tbank}')
        try:
            off = file_off(sbank, scpu)
        except ValueError as e:
            fail(addr, str(e))
        if off + 2 > len(rom):
            fail(addr, 'slot extends past ROM')
        raw_rom = rom[off:off + 2]
        raw = slot.get('raw')
        if not isinstance(raw, str):
            fail(addr, f'raw slot is not a string: {raw!r}')
        if raw != raw_rom.hex():
            fail(addr, f'raw slot {raw!r} != ROM {raw_rom.hex()!r}')
        word = raw_rom[0] | (raw_rom[1] << 8)
        pointer = slot.get('pointer')
        if not isinstance(pointer, str):
            fail(addr, f'pointer is not a string: {pointer!r}')
        if pointer.startswith('wram:'):
            hx = pointer[5:]
            if not re.fullmatch(r'[0-9a-f]{4}', hx):
                fail(addr, f'bad WRAM pointer {pointer!r}')
            waddr = int(hx, 16)
            if not (0xc000 <= waddr <= 0xdfff):
                fail(addr, f'WRAM pointer out of range: {pointer}')
            if word != waddr:
                fail(addr, f'ROM word {word:04x} != WRAM pointer {waddr:04x}')
            if slot.get('dynamic') is not True:
                fail(addr, 'WRAM slot missing dynamic: true')
        else:
            try:
                pbank, pcpu = parse_loc(pointer)
            except ValueError as e:
                fail(addr, f'bad pointer {pointer!r}: {e}')
            if pbank != tbank:
                fail(addr, f'pointer bank {pbank} != table bank {tbank}')
            if not (0x4000 <= pcpu <= 0x7fff):
                fail(addr, f'pointer CPU address out of bank window: {pointer}')
            if word != pcpu:
                fail(addr, f'ROM word {word:04x} != pointer {pcpu:04x} (little-endian check)')
            if raw_rom[0] != (pcpu & 0xff) or raw_rom[1] != (pcpu >> 8):
                fail(addr, 'ROM slot bytes are not the listed pointer little-endian')


def run_check(rom: bytes) -> None:
    expected, _ = build_data(rom)
    decode_map, encode_map = build_codec(rom)
    if not JSON_OUT.exists():
        raise SystemExit(f'check failed: missing {JSON_OUT.relative_to(REPO)} (run tools/text/dump_script.py first)')
    if not TSV_OUT.exists():
        raise SystemExit(f'check failed: missing {TSV_OUT.relative_to(REPO)} (run tools/text/dump_script.py first)')
    try:
        existing = json.loads(JSON_OUT.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        raise SystemExit(f'check failed: {JSON_OUT.name}: {e}')
    if not isinstance(existing, dict):
        raise SystemExit(f'check failed: {JSON_OUT.name}: top level is not an object')
    expected_top = {'strings', 'tables', 'notes', 'summary'}
    missing_top = sorted(expected_top - set(existing))
    if missing_top:
        raise SystemExit(
            f'check failed: {JSON_OUT.name}: missing top-level key(s): '
            f'{", ".join(repr(k) for k in missing_top)}'
        )
    extra_top = sorted(set(existing) - expected_top)
    if extra_top:
        raise SystemExit(
            f'check failed: {JSON_OUT.name}: unexpected top-level key(s): '
            f'{", ".join(repr(k) for k in extra_top)}'
        )

    def table_sort_key(k: str) -> tuple:
        try:
            return (0, loc_sort_key(k))
        except ValueError:
            return (1, k)

    strings = existing['strings']
    if not isinstance(strings, dict):
        raise SystemExit(f'check failed: {JSON_OUT.name}: strings is not an object')
    for key in sorted(strings, key=table_sort_key):
        check_entry_against_rom(rom, decode_map, encode_map, key, strings[key])

    tables = existing['tables']
    if not isinstance(tables, dict):
        raise SystemExit(f'check failed: {JSON_OUT.name}: tables is not an object')
    for key in sorted(tables, key=table_sort_key):
        check_table_against_rom(rom, key, tables[key])

    summary = existing['summary']
    if not isinstance(summary, dict):
        raise SystemExit(f'check failed: {JSON_OUT.name}: summary is not an object')
    expected_summary = expected['summary']
    for k, want in expected_summary.items():
        if k not in summary:
            fail('summary', f'missing key {k!r}')
        if type(summary[k]) is not int:
            fail('summary', f'{k} is not an integer: {summary[k]!r}')
    extra_summary = sorted(set(summary) - set(expected_summary))
    if extra_summary:
        fail('summary', f'unexpected key(s): {", ".join(repr(k) for k in extra_summary)}')

    # Coverage/count/order comparison against a fresh in-memory dump.
    if summary != expected_summary:
        for k in expected_summary:
            if summary[k] != expected_summary[k]:
                fail('summary', f'{k}: {summary[k]!r} != {expected_summary[k]!r}')
        fail('summary', 'summary keys differ from expected counts')
    notes = existing['notes']
    if not isinstance(notes, list) or any(not isinstance(n, str) for n in notes):
        fail('notes', 'notes is not a list of strings')
    if notes != expected['notes']:
        fail('notes', 'notes differ from regenerated dump')

    exp_strings = expected['strings']
    missing_strings = sorted(set(exp_strings) - set(strings), key=loc_sort_key)
    if missing_strings:
        fail(missing_strings[0], 'missing string entry')
    extra_strings = sorted(set(strings) - set(exp_strings), key=loc_sort_key)
    if extra_strings:
        fail(extra_strings[0], 'unexpected string entry')
    for key in sorted(exp_strings, key=loc_sort_key):
        if strings[key] != exp_strings[key]:
            got, want = strings[key], exp_strings[key]
            diffs = [k for k in set(got) | set(want) if got.get(k) != want.get(k)]
            fail(key, f'string entry differs from regenerated dump (fields: {", ".join(sorted(diffs))})')

    exp_tables = expected['tables']
    missing = sorted(set(exp_tables) - set(tables), key=loc_sort_key)
    if missing:
        fail(missing[0], 'missing table')
    extra = sorted(set(tables) - set(exp_tables), key=loc_sort_key)
    if extra:
        fail(extra[0], 'unexpected table')
    for key in sorted(exp_tables, key=loc_sort_key):
        if tables[key] != exp_tables[key]:
            fail(key, 'table differs from regenerated dump')

    # TSV must match the regenerated rows.
    try:
        tsv_text = TSV_OUT.read_text(encoding='utf-8')
    except (OSError, UnicodeError) as e:
        raise SystemExit(f'check failed: {TSV_OUT.name}: {e}')
    exp_tsv = render_tsv(expected)
    got_lines = tsv_text.splitlines()
    exp_lines = exp_tsv.splitlines()
    if got_lines != exp_lines:
        n = min(len(got_lines), len(exp_lines))
        for i in range(n):
            if got_lines[i] != exp_lines[i]:
                if i == 0:
                    fail('tsv header', f'line 1 differs: {got_lines[i]!r} != {exp_lines[i]!r}')
                loc = exp_lines[i].split('\t', 1)[0]
                fail(loc, f'TSV line {i + 1} differs from regenerated dump')
        if len(got_lines) < len(exp_lines):
            loc = exp_lines[len(got_lines)].split('\t', 1)[0]
            fail(loc, f'missing TSV row (line {len(got_lines) + 1})')
        loc = got_lines[len(exp_lines)].split('\t', 1)[0]
        fail(loc, f'unexpected extra TSV row (line {len(exp_lines) + 1})')
    if tsv_text != exp_tsv:
        fail('tsv', 'trailing newline differs from regenerated dump')

    s = expected['summary']
    print(
        f'OK  strings {s["strings"]} unique (engine {s["unique_engine_strings"]}, nested {s["nested_names"]}, '
        f'flat {s["flat_names"]}, template {s["template_entries"]}, orphan {s["orphan_entries"]}); '
        f'slot references {s["string_references"]} (engine {s["engine_strings"]}), '
        f'standalone entries {s["standalone_entries"]}'
    )
    print(
        f'OK  tables {s["tables"]} (engine {s["engine_tables"]}, nested {s["nested_tables"]}, flat {s["flat_tables"]}); '
        f'WRAM slots {s["wram_slots"]} at {s["wram_addresses"]} addresses; '
        f'ROM bytes, decode/encode round trip, and TSV verified'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description='Dump/verify the Japanese script tables.')
    parser.add_argument('--check', action='store_true', help='verify existing JSON+TSV against the ROM')
    parser.add_argument('--rom', type=Path, default=ORIG, help='path to the original ROM')
    args = parser.parse_args()
    rom = load_rom(args.rom)
    if args.check:
        run_check(rom)
    else:
        run_dump(rom)


if __name__ == '__main__':
    main()
