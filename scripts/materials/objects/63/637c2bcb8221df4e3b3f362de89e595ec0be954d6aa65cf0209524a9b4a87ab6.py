"""Backward CRILAYLA encoder, independently checked by the existing reader."""
from collections import defaultdict, deque
import struct

def compress(data):
    if len(data) <= 256:
        return data
    source = data[256:][::-1]
    dictionary = defaultdict(deque)
    stream = bytearray()
    bits = 0
    count = 0

    def write(value, n):
        nonlocal bits, count
        bits = bits << n | value
        count += n
        while count >= 8:
            count -= 8
            stream.append(bits >> count & 255)
        bits &= (1 << count) - 1

    def add(p):
        if p + 3 > len(source):
            return
        key = source[p:p + 3]
        q = dictionary[key]
        while q and p - q[0] > 8194:
            q.popleft()
        q.append(p)
    p = 0
    while p < len(source):
        length = 0
        distance = 0
        if p + 3 <= len(source):
            q = dictionary.get(source[p:p + 3], ())
            for candidate in list(q)[-96:][::-1]:
                dist = p - candidate
                if dist < 3 or dist > 8194:
                    continue
                limit = len(source) - p
                n = 3
                while n < limit and source[p + n] == source[p + n - dist]:
                    n += 1
                if n > length:
                    length, distance = (n, dist)
        if length >= 3:
            write(1, 1)
            write(distance - 3, 13)
            remaining = length - 3
            for n in (2, 3, 5):
                value = min(remaining, (1 << n) - 1)
                write(value, n)
                remaining -= value
                if value != (1 << n) - 1:
                    break
            else:
                while remaining >= 255:
                    write(255, 8)
                    remaining -= 255
                write(remaining, 8)
            for at in range(p, p + length):
                add(at)
            p += length
        else:
            write(0, 1)
            write(source[p], 8)
            add(p)
            p += 1
    if count:
        stream.append(bits << 8 - count & 255)
    packed = b'\x00\x00\x00' + bytes(stream[::-1])
    return b'CRILAYLA' + struct.pack('<2I', len(data) - 256, len(packed)) + packed + data[:256]
