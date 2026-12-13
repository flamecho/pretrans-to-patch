# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import struct, sys
XOR = bytes([139, 229, 93, 195, 161, 224, 48, 68, 0, 133, 192, 116, 9, 95, 94, 51, 192, 91, 139, 229, 93, 195, 139, 69, 12, 133, 192, 117, 20, 139, 85, 236, 131, 194, 32, 82, 106, 0, 232, 245, 40, 1, 0, 131, 196, 8, 137, 69, 12, 139, 69, 228, 106, 0, 106, 0, 80, 83, 255, 21, 52, 177, 67, 0, 139, 69, 16, 133, 192, 116, 5, 139, 77, 236, 137, 8, 138, 69, 240, 132, 192, 117, 120, 161, 224, 48, 68, 0, 139, 125, 232, 139, 117, 12, 133, 192, 117, 68, 139, 29, 208, 176, 67, 0, 133, 255, 118, 55, 129, 255, 0, 0, 4, 0, 106, 0, 118, 67, 139, 69, 248, 141, 85, 252, 82, 104, 0, 0, 4, 0, 86, 80, 255, 21, 44, 177, 67, 0, 106, 5, 255, 211, 161, 224, 48, 68, 0, 129, 239, 0, 0, 4, 0, 129, 198, 0, 0, 4, 0, 133, 192, 116, 197, 139, 93, 248, 83, 232, 244, 251, 255, 255, 139, 69, 12, 131, 196, 4, 95, 94, 91, 139, 229, 93, 195, 139, 85, 248, 141, 77, 252, 81, 87, 86, 82, 255, 21, 44, 177, 67, 0, 235, 216, 139, 69, 232, 131, 192, 32, 80, 106, 0, 232, 71, 40, 1, 0, 139, 125, 232, 137, 69, 244, 139, 240, 161, 224, 48, 68, 0, 131, 196, 8, 133, 192, 117, 86, 139, 29, 208, 176, 67, 0, 133, 255, 118, 73, 129, 255, 0, 0, 4, 0, 106, 0, 118])

def decompress(src, dst_len):
    dst = bytearray()
    pos = 8
    mask = 8
    bit = 1
    flag = src[pos] ^ XOR[mask & 255]
    pos += 1
    mask += 1
    while pos < len(src) and len(dst) < dst_len:
        if bit == 256:
            bit = 1
            flag = src[pos] ^ XOR[mask & 255]
            pos += 1
            mask += 1
        if flag & bit:
            dst.append(src[pos] ^ XOR[mask & 255])
            pos += 1
            mask += 1
        else:
            count = src[pos] ^ XOR[mask & 255]
            pos += 1
            mask += 1
            count += (src[pos] ^ XOR[mask & 255]) << 8
            pos += 1
            mask += 1
            repeat = len(dst) - ((count >> 4) - 1) - 1
            count = (count & 15) + 2
            if repeat < 0 or repeat >= len(dst):
                raise ValueError(f'corrupt at src {pos} dst {len(dst)}')
            for i in range(count):
                dst.append(dst[repeat + i])
        bit <<= 1
    return bytes(dst)

def read_toc(d):
    toc = {}
    for i in range(10000):
        off, ln = struct.unpack_from('<II', d, i * 8)
        if off:
            toc[i] = (off, ln)
    return toc

def scenario(d, off, ln):
    s = d[off:off + ln]
    hdr_len = struct.unpack_from('<I', s, 0)[0]
    ver = struct.unpack_from('<I', s, 4)[0]
    comp_off = struct.unpack_from('<I', s, 32)[0]
    dlen = struct.unpack_from('<I', s, 36)[0]
    clen = struct.unpack_from('<I', s, 40)[0]
    return (hdr_len, ver, comp_off, dlen, clen, s)
if __name__ == '__main__':
    d = open('game/Seen.txt', 'rb').read()
    toc = read_toc(d)
    print('scenarios:', len(toc), sorted(toc)[:20], '...', sorted(toc)[-10:])
    off, ln = toc[1]
    hdr_len, ver, comp_off, dlen, clen, s = scenario(d, off, ln)
    print('SEEN0001: hdr', hdr_len, 'ver', ver, 'comp_off', hex(comp_off), 'dlen', dlen, 'clen', clen)
    out = decompress(s[comp_off:comp_off + clen], dlen)
    print('decompressed', len(out), 'expected', dlen)
    open('seen0001.bin', 'wb').write(out)
    print(out[:200])
