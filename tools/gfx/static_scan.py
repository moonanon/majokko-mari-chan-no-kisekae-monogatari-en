"""Find the LZ blocks the code names directly: every `CALL 0x26d2` (bytes cd d2 26) in the ROM.

Two shapes cover almost every site:
  fixed  `21 lo hi` (HL = source) `0e bb` (C = bank) `11 lo hi` (DE = dest) just before the call;
  table  `11 tl th` (DE = table) ... `1a 6f 13 1a 67 13 1a 4f` (HL, C read from 3-byte entries) `11 lo hi` (dest).
A table is walked from entry 0 while entries point into a bank's 0x4000-0x7fff and decompress cleanly; the walk
can overshoot or stop short, so the runtime trace (lztrace.lua) is the check. Sites that take C/HL/DE from RAM
(bank 0 0x2829/0x2847, bank 35 0x60ad) are listed as dynamic.
"""

from lz import decompress

TABLE_READ = bytes.fromhex('1a6f131a67131a4f')


def cpu(off):
    return off % 0x4000 + (0x4000 if off >= 0x4000 else 0)


def file_off(bank, addr):
    return bank * 0x4000 + (addr - 0x4000 if bank else addr)


def plausible(rom, bank, addr, dest):
    """Decompress bank:addr if it looks like a stream for `dest` -> (data, end) or None."""
    if not (0x4000 <= addr < 0x8000) or not (1 <= bank < len(rom) // 0x4000):
        return None
    pos = file_off(bank, addr)
    size = rom[pos] | rom[pos + 1] << 8
    if size == 0 or size > (0x3000 if dest >= 0xc000 else 0x1800):
        return None
    try:
        data, end = decompress(rom, pos)
    except (ValueError, IndexError):
        return None
    if end > (bank + 1) * 0x4000:
        return None
    return data, end


def _imm16(window, op):
    """Last `op lo hi` in window -> value, or None."""
    i = window.rfind(bytes([op]))
    while i >= 0:
        if i + 2 < len(window):
            return window[i + 1] | window[i + 2] << 8
        i = window.rfind(bytes([op]), 0, i)
    return None


def scan(rom):
    """-> (blocks, sites). blocks: {(bank, addr): {dest, sites}}; sites: list of dicts describing each call."""
    blocks, sites = {}, []
    starts = set()
    j = 0
    while (j := rom.find(TABLE_READ, j)) >= 0:  # every table start, so one walk stops where the next table begins
        pre = rom[j - 30:j]
        t = _imm16(pre, 0x11)
        if t is not None:
            starts.add((j // 0x4000, t))
        j += 1
    i = 0
    while (i := rom.find(b'\xcd\xd2\x26', i)) >= 0:
        bank, at = i // 0x4000, cpu(i)
        site = {'site': f'{bank}:{at:04x}', 'shape': 'dynamic', 'entries': []}
        w = rom[i - 12:i]
        d = w.rfind(b'\x11', 0, 10)
        if d >= 0:
            dest = w[d + 1] | w[d + 2] << 8
            site['dest'] = dest
            pre = rom[i - 40:i - 12 + d]
            t = pre.rfind(TABLE_READ)
            if d == 9 and w[-5] == 0x0e and w[-8] == 0x21:  # fixed
                site['shape'] = 'fixed'
                site['entries'] = [(w[-4], w[-7] | w[-6] << 8)]
            elif t >= 0 and len(pre) - t - len(TABLE_READ) <= 6:
                table = _imm16(pre[:t], 0x11)
                if table is not None and 0x4000 <= table < 0x8000:
                    site['shape'] = 'table'
                    site['table'] = f'{bank}:{table:04x}'
                    k = 0
                    while k < 256 and not (k and (bank, table + 3 * k) in starts):
                        e = file_off(bank, table + 3 * k)
                        lo, hi, b = rom[e], rom[e + 1], rom[e + 2]
                        if plausible(rom, b, lo | hi << 8, dest) is None:
                            break
                        site['entries'].append((b, lo | hi << 8))
                        k += 1
            else:
                # branches like `21 lo hi 0e bb 18 xx` (bank 38 0x528e): every fixed load within the window
                pre = rom[i - 24:i - 3]
                for j in range(len(pre) - 4):
                    if pre[j] == 0x21 and pre[j + 3] == 0x0e:
                        site['shape'] = 'fixed'
                        site['entries'].append((pre[j + 4], pre[j + 1] | pre[j + 2] << 8))
        for b, a in site['entries']:
            r = plausible(rom, b, a, site.get('dest', 0x8000))
            if r is None:
                continue
            blk = blocks.setdefault((b, a), {'dests': set(), 'sites': set()})
            blk['dests'].add(site['dest'])
            blk['sites'].add(site['site'])
        sites.append(site)
        i += 3
    return blocks, sites
