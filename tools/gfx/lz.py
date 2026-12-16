"""The game's LZ decompressor (bank 0 0x26d2), ported to Python.

Stream: u16 little-endian output length, then groups of 8 tokens led by a flag byte read from bit 0 up.
Flag bit 1 = one literal byte. Flag bit 0 = two bytes b1 b2: copy length (b1 & 15) + 3 from `distance` bytes back,
distance = (b2 << 8 | b1) >> 4. A reference before the start of the output reads zeros.
"""


def decompress(rom: bytes, pos: int):
    """-> (data, end): the output and the file offset just past the stream's last byte; ValueError if malformed."""
    size = rom[pos] | rom[pos + 1] << 8
    p, out = pos + 2, bytearray()
    while len(out) < size:
        flags = rom[p]; p += 1
        for _ in range(8):
            if len(out) >= size: break
            if flags & 1:
                out.append(rom[p]); p += 1
            else:
                b1, b2 = rom[p], rom[p + 1]; p += 2
                n, dist = (b1 & 15) + 3, (b2 << 8 | b1) >> 4
                if dist == 0: raise ValueError('zero distance')
                for _ in range(n):
                    out.append(out[-dist] if len(out) >= dist else 0)
            flags >>= 1
    return bytes(out[:size]), p


def compress(data: bytes) -> bytes:
    """An optimal parse of the same stream (copies of 3-18 bytes up to 4095 back; a literal costs 9 bits, a copy 17)."""
    n = len(data)
    longest = [(0, 0)] * n
    for i in range(n):
        best, dist = 0, 0
        for d in range(1, min(i, 4095) + 1):
            k = 0
            while k < 18 and i + k < n and data[i + k - d] == data[i + k]:
                k += 1
            if k > best:
                best, dist = k, d
                if k == 18:
                    break
        longest[i] = (best, dist)
    cost, take = [0] * (n + 1), [1] * n
    for i in range(n - 1, -1, -1):
        cost[i], take[i] = cost[i + 1] + 9, 1
        for k in range(3, longest[i][0] + 1):
            if cost[i + k] + 17 < cost[i]:
                cost[i], take[i] = cost[i + k] + 17, k
    out = bytearray((n & 0xff, n >> 8))
    i = 0
    while i < n:
        flags, group = 0, bytearray()
        for bit in range(8):
            if i >= n:
                break
            if take[i] >= 3:
                v = longest[i][1] << 4 | (take[i] - 3)
                group += bytes((v & 0xff, v >> 8))
            else:
                flags |= 1 << bit
                group.append(data[i])
            i += take[i]
        out.append(flags)
        out += group
    assert decompress(bytes(out), 0)[0] == data
    return bytes(out)
