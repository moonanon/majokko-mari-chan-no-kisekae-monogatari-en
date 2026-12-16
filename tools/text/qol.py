#!/usr/bin/env python3
"""Optional quality-of-life patches, applied to a finished English ROM (never part of the main build).

    /usr/bin/python3 -I tools/build.py --qol keep-outfit     # build/... (English, keep outfit).gbc

keep-outfit: going to bed no longer puts Mari in pyjamas, so the morning does not start with the cat refusing to
let her out until she changes. Bank 91 `0x5066` is the routine that picks a random pyjama code (AF, 8A or 8B) and
stores it in D477, the worn-outfit code; bank 17 `0x56a5` is the door check that blocks AF/8A/8B. The routine is now
a bare `ret`, so D477 keeps the outfit she went to bed in.

map-paths: the town map gives no sign of which buildings can be entered. In front of every such building the road
now runs through the strip of ground up to the doorway: as wide as the drawn door, straight-sided, flaring by one pixel
where it leaves the road. The road cells there get new tiles, made from the road tiles as the map loads; only ground
pixels change to the road's colour, so day and night apply as usual. The LZ tile maps of the four districts (bank
46, 2-3 copies each) point at the new tiles, and hooks on the town loaders (bank 38) build the tiles in tile
numbers the town leaves unused. The doors come from the collision grids in bank 9: a group of cells with value 1..0x3f is a
building, the open row next to it (below, else above; 0 or an event value 0x40-0xfe) is the front.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools' / 'gfx')]
import lz  # noqa: E402

GRID = 9 * 0x4000 - 0x4000
MAP_BANK = 0x2e


@dataclass(frozen=True)
class District:
    grid: int                  # collision grid address in bank 9
    streams: tuple[int, ...]   # tile map copies in bank 46
    tiles: int                 # the district's 2048-byte tile block (tile numbers 0-127) in bank 47
    free: tuple[int, ...]      # tile numbers >= 128 nothing in the town uses (173-180 belong to the dialog box)
    # building value -> drawn doorway as (first, past-last) pixel, counted from the left of the first front cell.
    # Every building that answers A is listed; the groups that never answer a press are left out.
    doors: dict[int, tuple[int, int]]


FREE = (166, 167, 168, 169, 170, 171, 172, 181, 182, 183, 184, 185, 186, 187, 188, 189)
DISTRICTS = {
    0: District(0x61a6, (0x5105, 0x5a87, 0x5cdf), 0x4cb4, FREE, {
        18: (1, 15), 2: (3, 13), 29: (3, 13), 15: (2, 14), 24: (2, 14), 4: (2, 14), 19: (5, 15), 22: (2, 14),
        14: (2, 14), 16: (2, 14), 20: (3, 13)}),
    1: District(0x65e6, (0x55f1, 0x645f), 0x5b24, FREE, {
        26: (2, 14), 35: (4, 14), 21: (2, 14), 13: (1, 13), 23: (1, 9), 17: (1, 13), 3: (2, 14), 33: (9, 19)}),
    2: District(0x6a26, (0x535d, 0x5f37, 0x61cb), 0x541e, FREE[4:], {
        25: (6, 18), 28: (6, 16), 10: (10, 22), 6: (7, 19)}),
    3: District(0x6e66, (0x5865, 0x66d3), 0x6248, FREE, {9: (3, 13), 11: (2, 14), 27: (1, 11)}),
}
# D3 buildings (grid value) that only answer A on the day of an appointment there: building id -> (value, doorway)
APPOINTMENTS = {7: (8, (3, 13)), 29: (30, (5, 15))}


def door_cells(grid: bytes, enterable: set[int]) -> list[tuple[int, int]]:
    """(row, col) of the road cells in front of each enterable building, two cells wide."""
    out, seen = [], set()
    for r in range(32):
        for c in range(32):
            v = grid[r * 32 + c]
            if v not in enterable or (r, c) in seen:
                continue
            cells, todo = [], [(r, c)]
            while todo:
                y, x = todo.pop()
                if (y, x) in seen or not (0 <= y < 32 and 0 <= x < 32) or grid[y * 32 + x] != v:
                    continue
                seen.add((y, x)); cells.append((y, x))
                todo += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
            r0, r1 = min(y for y, _ in cells), max(y for y, _ in cells)
            c0, c1 = min(x for _, x in cells), max(x for _, x in cells)
            first = c0 + (c1 - c0 - 1) // 2 if c1 > c0 else c0
            cols = [first, first + 1] if c1 > c0 else [c0]
            for row in (r1 + 1, r0 - 1):
                if 0 <= row < 32 and all(grid[row * 32 + x] == 0 or grid[row * 32 + x] >= 0x40 and grid[row * 32 + x] != 0xff for x in cols):
                    out += [(row, x) for x in cols]
                    break
    return out


def front(grid: bytes, value: int) -> tuple[int, int, int] | None:
    """(road row, first column, side) in front of the building with this grid value; side is +1 when the road is below."""
    cells = door_cells(grid, {value})
    if not cells:
        return None
    row, col = cells[0]
    above = row > 0 and grid[(row - 1) * 32 + col] == value
    return row, col, 1 if above else -1


def pixels(tile: bytes) -> list[list[int]]:
    return [[(tile[2 * y] >> (7 - x) & 1) | (tile[2 * y + 1] >> (7 - x) & 1) << 1 for x in range(8)] for y in range(8)]


def path_masks(block: bytes, tiles: list[int], side: int, door: tuple[int, int]) -> dict[int, bytes]:
    """Which pixels of a run of road cells (numbers `tiles`) become road: index in the run -> one bit mask per row, for
    the cells that change. Within the doorway the ground
    between the building and the road turns into road; where the ground is the road's usual 2 px kerb, the row next to
    the road is one pixel wider on each side, as at the corners of the game's own junctions."""
    cells = [pixels(block[t * 16:t * 16 + 16]) if t < 128 else None for t in tiles]
    rows = range(8) if side > 0 else range(7, -1, -1)   # from the building's side towards the road
    road_row = rows[-1]

    def column(x):
        c = cells[x // 8] if 0 <= x // 8 < len(cells) else None
        return c, x % 8

    def depth(x, ground):
        c, i = column(x)
        n = 0
        while c and n < 8 and c[rows[n]][i] == ground:
            n += 1
        return n

    first = cells[(door[0] + door[1]) // 2 // 8]
    ground = first[rows[0]][0]
    road = first[road_row][4]
    assert ground != road, (tiles, side, door)
    fill = [(x, rows[n]) for x in range(*door) for n in range(depth(x, ground))]
    for x, edge in ((door[0] - 1, door[0]), (door[1], door[1] - 1)):
        if depth(x, ground) == depth(edge, ground) == 2:
            fill.append((x, rows[1]))
    masks: dict[int, bytearray] = {}
    for x, y in fill:
        masks.setdefault(x // 8, bytearray(8))[y] |= 0x80 >> x % 8
    return {k: bytes(masks[k]) for k in sorted(masks)}


def map_paths(rom: bytearray) -> None:
    plans = []     # per district: (road tile, mask) -> new tile number, and the appointment cells
    for number, d in DISTRICTS.items():
        g = GRID + d.grid
        grid = bytes(rom[g:g + 1024])
        block, _ = lz.decompress(bytes(rom), 0x2f * 0x4000 - 0x4000 + d.tiles)
        assert len(block) == 2048
        slots: dict[tuple[int, bytes], int] = {}    # (road tile, mask) -> new tile number; shared by the copies
        appointments = None
        for addr in d.streams:
            at = MAP_BANK * 0x4000 - 0x4000 + addr
            data, end = lz.decompress(bytes(rom), at)
            assert len(data) == 1024
            new = bytearray(data)

            def paint(value: int, door: tuple[int, int]) -> list[tuple[int, int]]:
                """(map offset, tile number) for the cells in front of one building."""
                row, col, side = front(grid, value)
                left = col + door[0] // 8
                width = (door[1] + 8) // 8 - door[0] // 8 + 1
                left -= 1
                run = [data[row * 32 + left + k] for k in range(width + 1)]
                out = []
                shift = 8 * (col - left)
                for k, mask in path_masks(block, run, side, (door[0] + shift, door[1] + shift)).items():
                    tile = run[k], mask
                    if tile not in slots:
                        assert len(slots) < len(d.free), f'district {number}: out of free tiles'
                        slots[tile] = d.free[len(slots)]
                    out.append((row * 32 + left + k, slots[tile]))
                return out

            for value, door in d.doors.items():
                for offset, n in paint(value, door):
                    new[offset] = n
            found = {i: paint(v, door) for i, (v, door) in APPOINTMENTS.items()} if number == 3 else {}
            assert appointments in (None, found), f'district {number}: map copies differ at an appointment door'
            appointments = found

            packed = lz.compress(bytes(new))
            assert lz.decompress(packed + b'\0' * 4, 0)[0] == bytes(new)
            if len(packed) <= end - at:
                rom[at:at + len(packed)] = packed
            else:
                moved = free_gfx(rom, len(packed))
                rom[moved:moved + len(packed)] = packed
                repoint(rom, addr, 0x4000 + moved % 0x4000)
        plans.append((slots, appointments))
    map_hook(rom, plans)


GFX_BANK = 246


def free_gfx(rom: bytearray, size: int) -> int:
    """File offset of `size` unused bytes at the end of the graphics bank (all 0xff there)."""
    lo, hi = GFX_BANK * 0x4000 - 0x4000 + 0x4000, GFX_BANK * 0x4000 + 0x4000
    end = hi
    while end > lo and rom[end - 1] == 0xff:
        end -= 1
    assert end + size <= hi, 'graphics bank is full'
    return end


def repoint(rom: bytearray, old: int, new: int) -> None:
    """The district tables in bank 38 hold (lo, hi, bank) triples at 0x43f0-0x4650: move those to GFX_BANK."""
    base = 0x26 * 0x4000 - 0x4000
    hits = 0
    for at in range(base + 0x43f0, base + 0x4650):
        if rom[at:at + 3] == bytes((old & 0xff, old >> 8, 0x2e)):
            rom[at:at + 3] = bytes((new & 0xff, new >> 8, GFX_BANK)); hits += 1
    assert hits, f'no table entry for {old:#x}'
PAJAMA_PICK = 91 * 0x4000 - 0x4000 + 0x5066


def keep_outfit(rom: bytearray) -> None:
    assert rom[PAJAMA_PICK:PAJAMA_PICK + 3] == bytes((0xcd, 0x36, 0x08)), 'pyjama routine not where expected'
    rom[PAJAMA_PICK] = 0xc9


# --- the map loader hooks ---------------------------------------------------------------------------------------------
# Bank 38 loads the town two ways. On a fresh entry the last step is the map (VRAM decompressor 0x28b0, calls at 0x4130
# and 0x4198, district in D48E). On walking into another district or coming back from a menu, the last step is the
# 0x8800 tile block (decompressor 0x26d2, calls at 0x4c7f and 0x5158, district in C304; A = ff when it is finished),
# which also clears the tile numbers used here. Both kinds of call now go through a stub that builds the district's path
# tiles afterwards. In district 3 the stub also repeats the A-press appointment check (same date bytes, same area table
# at 38:7886) for both records (D478, D480) and draws the path for building id 7 / 29 on its day.
FRESH_CALLS = (0x4130, 0x4198)
RELOAD_CALLS = (0x4c7f, 0x5158)
HOOK = 0x78d0


class Asm:
    def __init__(self, org: int):
        self.org, self.b, self.labels, self.fix = org, bytearray(), {}, []

    def label(self, n): self.labels[n] = self.org + len(self.b)
    def emit(self, *x): self.b += bytes(x)
    def jr(self, op, n): self.emit(op, 0); self.fix.append((len(self.b) - 1, n))
    def jp(self, op, n): self.emit(op, 0, 0); self.fix.append((len(self.b) - 2, n, True))

    def done(self) -> bytes:
        for f in self.fix:
            at, n = f[0], f[1]
            t = self.labels[n] if isinstance(n, str) else n
            if len(f) == 3:
                self.b[at], self.b[at + 1] = t & 0xff, t >> 8
            else:
                d = t - (self.org + at + 1)
                assert -128 <= d <= 127, n
                self.b[at] = d & 0xff
        return bytes(self.b)


def map_hook(rom: bytearray, plans: list) -> None:
    bank = 38 * 0x4000 - 0x4000
    assert set(rom[bank + HOOK:bank + 0x8000]) == {0xff}, 'bank 38 tail is not free'

    def script(slots, appointments) -> bytes:
        out = bytearray([len(slots)])
        for (road, mask), n in slots.items():
            v, src = 0x8800 + (n - 128) * 16, 0x9000 + road * 16
            out += bytes((v & 0xff, v >> 8, src & 0xff, src >> 8)) + mask
        out.append(bool(appointments))
        if appointments:
            for i, cells in appointments.items():
                out += bytes((i, len(cells)))
                for offset, n in cells:
                    v = 0x9800 + offset
                    out += bytes((v & 0xff, v >> 8, n))
            out.append(0xff)
        return bytes(out)

    def code(table: int) -> tuple[bytes, dict[str, int]]:
        a = Asm(HOOK)
        push, pop = (0xc5, 0xd5, 0xe5), (0xe1, 0xd1, 0xc1)
        a.label('fresh'); a.emit(0xcd, 0xb0, 0x28, 0xf5, *push)        # call $28b0
        a.emit(0xfa, 0x8e, 0xd4); a.jp(0xcd, 'draw'); a.emit(*pop, 0xf1, 0xc9)
        a.label('reload'); a.emit(0xcd, 0xd2, 0x26, 0xf5, 0xfe, 0xff); a.jr(0x20, 'busy')   # call $26d2 / cp $ff
        a.emit(*push, 0xfa, 0x04, 0xc3); a.jp(0xcd, 'draw'); a.emit(*pop)
        a.label('busy'); a.emit(0xf1, 0xc9)
        a.label('draw')                                                 # a = district
        a.emit(0x87, 0x5f, 0x16, 0x00, 0x21, table & 0xff, table >> 8, 0x19, 0x2a, 0x66, 0x6f)
        a.emit(0x2a, 0x4f)                                              # c = tile count
        # each new tile is a road tile already in VRAM with the masked pixels set to colour 1 (the road), so it follows
        # whichever tile block (day or night) the town loaded
        a.label('tile'); a.emit(0xc5, 0x2a, 0x5f, 0x2a, 0x57, 0x2a, 0x4f, 0x2a, 0x47)   # push bc / de = new, bc = road
        a.label('row')
        a.jp(0xcd, 'wait'); a.emit(0x0a, 0xb6, 0x12, 0x13, 0x03)                # low plane: ld a,(bc) / or (hl)
        a.jp(0xcd, 'wait'); a.emit(0x0a, 0xb6, 0xae, 0x12, 0x13, 0x03, 0x23)    # high plane: or (hl) / xor (hl)
        a.emit(0x7b, 0xe6, 0x0f); a.jr(0x20, 'row')                             # until e reaches the next tile
        a.emit(0xc1, 0x0d); a.jr(0x20, 'tile')
        a.emit(0x2a, 0xa7, 0xc8)                                                # ret unless there are appointments
        for record in (0xd478, 0xd480):
            a.emit(0xe5, 0x21, record & 0xff, record >> 8); a.jp(0xcd, 'id'); a.emit(0xe1, 0xe5); a.jp(0xcd, 'paint')
            a.emit(0xe1)
        a.emit(0xc9)
        a.label('wait'); a.emit(0xf0, 0x41, 0xe6, 0x02); a.jr(0x20, 'wait'); a.emit(0xc9)
        # building id of the appointment record at hl, 0xfe if there is none today
        a.label('id')
        a.emit(0x7e, 0xa7); a.jr(0x28, 'none'); a.emit(0x23, 0x23)              # ld a,(hl) / and a / inc hl x2
        a.emit(0xfa, 0x0d, 0xd4, 0xbe); a.jr(0x20, 'none'); a.emit(0x23)        # month
        a.emit(0xfa, 0x0e, 0xd4, 0xbe); a.jr(0x20, 'none'); a.emit(0x23, 0x23)  # day
        a.emit(0x7e, 0x23, 0x4e, 0x87, 0x5f, 0x16, 0x00)            # ld a,(hl) / inc hl / ld c,(hl) / add a,a / de = a
        a.emit(0x21, 0x86, 0x78, 0x19, 0x2a, 0x66, 0x6f, 0x06, 0x00, 0x09, 0x7e, 0xc9)   # table word + byte6 -> id
        a.label('none'); a.emit(0x3e, 0xfe, 0xc9)
        # draw the cells listed for building id a
        a.label('paint'); a.emit(0x47)
        a.label('entry'); a.emit(0x2a, 0xfe, 0xff, 0xc8, 0xb8, 0x2a, 0x4f); a.jr(0x20, 'skip')
        a.label('cell'); a.emit(0x2a, 0x5f, 0x2a, 0x57); a.jp(0xcd, 'wait'); a.emit(0x2a, 0x12, 0x0d)
        a.jr(0x20, 'cell'); a.jr(0x18, 'entry')
        a.label('skip'); a.emit(0x23, 0x23, 0x23, 0x0d); a.jr(0x20, 'skip'); a.jr(0x18, 'entry')
        return a.done(), a.labels

    size = len(code(0)[0])
    scripts = [script(*p) for p in plans]
    at = HOOK + size + 2 * len(scripts)
    table = bytearray()
    for part in scripts:
        table += bytes((at & 0xff, at >> 8))
        at += len(part)
    assert at <= 0x8000, 'bank 38 tail is too small'
    blob, labels = code(HOOK + size)
    blob += table + b''.join(scripts)
    rom[bank + HOOK:bank + HOOK + len(blob)] = blob
    for calls, old, name in ((FRESH_CALLS, 0x28b0, 'fresh'), (RELOAD_CALLS, 0x26d2, 'reload')):
        for at in calls:
            assert bytes(rom[bank + at:bank + at + 3]) == bytes((0xcd, old & 0xff, old >> 8)), hex(at)
            rom[bank + at + 1], rom[bank + at + 2] = labels[name] & 0xff, labels[name] >> 8


def fix_checksums(rom: bytearray) -> None:
    x = 0
    for v in rom[0x134:0x14d]:
        x = (x - v - 1) & 0xff
    rom[0x14d] = x
    g = (sum(rom) - rom[0x14e] - rom[0x14f]) & 0xffff
    rom[0x14e:0x150] = g.to_bytes(2, 'big')


PATCHES = {'keep-outfit': keep_outfit, 'map-paths': map_paths}


def apply(rom_path: Path, out_path: Path, names: list[str]) -> None:
    rom = bytearray(rom_path.read_bytes())
    for n in names:
        PATCHES[n](rom)
    fix_checksums(rom)
    out_path.write_bytes(rom)


if __name__ == '__main__':
    src = Path(sys.argv[1]); dst = Path(sys.argv[2])
    apply(src, dst, sys.argv[3:])
