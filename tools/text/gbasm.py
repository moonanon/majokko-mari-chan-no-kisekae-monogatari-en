"""A small Game Boy assembler for the patch routines: the instructions they use, labels, `jr`/`jp`/`call` targets.

    code = assemble('''
        ld c,8
    loop:
        dec c
        jr nz,loop
        ret
    ''', org=0x4000, symbols={'copy': 0x0070})
"""
import re

R8 = ['b', 'c', 'd', 'e', 'h', 'l', '(hl)', 'a']
R16 = ['bc', 'de', 'hl', 'sp']
STACK = ['bc', 'de', 'hl', 'af']
ALU = ['add', 'adc', 'sub', 'sbc', 'and', 'xor', 'or', 'cp']
CC = ['nz', 'z', 'nc', 'c']
FIXED = {'ret': [0xc9], 'nop': [0], 'di': [0xf3], 'ei': [0xfb], 'jp hl': [0xe9], 'ld (hl+),a': [0x22],
         'ld a,(hl+)': [0x2a], 'ld (de),a': [0x12], 'ld a,(de)': [0x1a], 'ld (bc),a': [0x02], 'ld a,(bc)': [0x0a],
         'ld sp,hl': [0xf9], 'swap a': [0xcb, 0x37], 'rlca': [0x07], 'rrca': [0x0f], 'cpl': [0x2f]}


def _encode(line: str, value) -> list[int]:
    """One instruction; `value` turns an operand expression into a number."""
    if line in FIXED:
        return FIXED[line]
    op, _, rest = line.partition(' ')
    args = [a.strip() for a in rest.split(',')] if rest else []
    word = lambda v: [v & 0xff, v >> 8 & 0xff]
    if op == 'ld':
        d, s = args
        if d == 'hl' and s.startswith('sp+'):
            return [0xf8, value(s[3:]) & 0xff]
        if d in R8 and s in R8:
            return [0x40 + 8 * R8.index(d) + R8.index(s)]
        if d == 'a' and s.startswith('(') and s[1:-1] not in R16:
            return [0xfa] + word(value(s[1:-1]))
        if s == 'a' and d.startswith('(') and d[1:-1] not in R16:
            return [0xea] + word(value(d[1:-1]))
        if d in R16:
            return [0x01 + 0x10 * R16.index(d)] + word(value(s))
        if d in R8:
            return [0x06 + 8 * R8.index(d), value(s) & 0xff]
    if op == 'ldh':
        d, s = args
        return [0xf0, value(s[1:-1]) & 0xff] if d == 'a' else [0xe0, value(d[1:-1]) & 0xff]
    if op in ('inc', 'dec'):
        a = args[0]
        if a in R16:
            return [(0x03 if op == 'inc' else 0x0b) + 0x10 * R16.index(a)]
        return [(0x04 if op == 'inc' else 0x05) + 8 * R8.index(a)]
    if op == 'add' and args[0] == 'hl':
        if args[1] == 'sp':
            return [0x39]
        return [0x09 + 0x10 * R16.index(args[1])]
    if op in ALU:
        a = args[-1]
        base = 0x80 + 8 * ALU.index(op)
        return [base + R8.index(a)] if a in R8 else [base + 0x46, value(a) & 0xff]
    if op in ('push', 'pop'):
        return [(0xc5 if op == 'push' else 0xc1) + 0x10 * STACK.index(args[0])]
    if op in ('sla', 'srl', 'bit'):
        if op == 'bit':
            return [0xcb, 0x40 + 8 * value(args[0]) + R8.index(args[1])]
        return [0xcb, (0x20 if op == 'sla' else 0x38) + R8.index(args[0])]
    if op in ('jp', 'call'):
        if len(args) == 2:
            return [(0xc2 if op == 'jp' else 0xc4) + 8 * CC.index(args[0])] + word(value(args[1]))
        return [0xc3 if op == 'jp' else 0xcd] + word(value(args[0]))
    if op == 'ret' and args:
        return [0xc0 + 8 * CC.index(args[0])]
    raise ValueError(f'cannot assemble {line!r}')


def assemble(source: str, org: int, symbols: dict[str, int] | None = None) -> bytes:
    lines = []
    for raw in source.splitlines():
        line = raw.split(';')[0].strip().lower()
        if not line:
            continue
        lines.append(line if line.endswith(':') else re.sub(r'\s+', ' ', re.sub(r'\s*,\s*', ',', line)))
    labels = {k.lower(): v for k, v in (symbols or {}).items()}
    out = b''
    for final in (False, True):
        out, pc = bytearray(), org

        def value(expr):
            expr = expr.strip()
            total = 0
            for part in expr.split('+'):
                if part in labels:
                    total += labels[part]
                elif part.startswith('$'):
                    total += int(part[1:], 16)
                elif part.isdigit():
                    total += int(part)
                elif final:
                    raise ValueError(f'unknown symbol {part!r}')
            return total

        for line in lines:
            if line.endswith(':'):
                labels[line[:-1]] = pc
                continue
            if line.startswith('db '):
                data = [value(v) & 0xff for v in line[3:].split(',')]
            elif line.startswith('jr '):
                args = line[3:].split(',')
                d = value(args[-1]) - (pc + 2) if final else 0
                assert -128 <= d < 128, line
                data = [0x18 if len(args) == 1 else 0x20 + 8 * CC.index(args[0]), d & 0xff]
            else:
                data = _encode(line, value)
            out += bytes(data)
            pc += len(data)
    return bytes(out)
