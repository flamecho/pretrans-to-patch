# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""OHS 文本段解密：blob 从 0x28 指向处到文件尾，SBOX(0x40..0x140) 递减异或解密"""
import struct

def decrypt_text(d):
    sbox = d[64:320]
    off = struct.unpack_from('<I', d, 40)[0]
    ln = struct.unpack_from('<I', d, 20)[0] & 65535
    if off >= len(d):
        return (b'', off)
    end = min(len(d), off + ln)
    blob = bytearray(d[off:end])
    t = 0
    for i in range(len(blob)):
        blob[i] = sbox[(t ^ blob[i]) & 255]
        t = t - 1 & 255
    return (bytes(blob), off)

def header(d):
    f = struct.unpack_from('<16I', d, 0)
    return {'magic': f[0], 'ver': f[1], 'hdr': f[2], 'size': f[3], 'a_off': f[8], 'b_off': f[9], 't_off': f[10], 't2_off': f[11], 'packed': f[5], 'cntB': f[6], 'cntA': f[5] >> 16}
