raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, struct, sys
SRC = open(_ptp_config.value('input_2676768bd8'), encoding='utf-8', errors='replace').read()

def grab_array(name):
    m = re.search(re.escape(name) + '\\s*\\[\\]\\s*=\\s*\\{(.*?)\\}\\s*;', SRC, re.S)
    body = m.group(1)
    vals = [int(x, 16) for x in re.findall('0x[0-9A-Fa-f]+', body)]
    return vals
S1 = grab_array('SBOX_TABLE1')
S2 = grab_array('SBOX_TABLE2')
S3 = grab_array('SBOX_TABLE3')
S4 = grab_array('SBOX_TABLE4')
assert len(S1) == 256 and len(S2) == 256 and (len(S3) == 256) and (len(S4) == 256), (len(S1), len(S2), len(S3), len(S4))
m = re.search('KEYS\\s*\\[KEY_COUNT\\]\\s*\\[56\\]\\s*=\\s*\\{(.*?)\\n\\};', SRC, re.S)
kb = m.group(1)
groups = re.findall('\\{([^{}]*)\\}', kb)
KEYS = []
for g in groups:
    vals = [int(x, 16) for x in re.findall('0x[0-9A-Fa-f]{8}', g)]
    if len(vals) != 56:
        print('WARN group len', len(vals))
    KEYS.append(vals)
print('keys parsed:', len(KEYS), [len(k) for k in KEYS][:3])
M32 = 4294967295

def rotl(x, n):
    x &= M32
    n &= 31
    return (x << n | x >> 32 - n) & M32 if n else x

def rotr(x, n):
    x &= M32
    n &= 31
    return (x >> n | x << 32 - n) & M32 if n else x

def mutate_value(x):
    return rotl(x, 8) & 16711935 | rotr(x, 8) & 4278255360

def camellia_decrypt128(key_index, buff, offset, blen=16):
    key = KEYS[key_index]
    ki = 0
    iterations = 3
    roll_bits = (offset >> 4 & 15) + 16
    sb = list(struct.unpack_from('<4I', buff, 0))
    db = [rotl(sb[0], roll_bits), rotr(sb[1], roll_bits), rotl(sb[2], roll_bits), rotr(sb[3], roll_bits)]
    db = [mutate_value(db[0]), mutate_value(db[1]), mutate_value(db[2]), mutate_value(db[3])]
    db[0] ^= key[ki + 0]
    db[1] ^= key[ki + 1]
    db[2] ^= key[ki + 2]
    db[3] ^= key[ki + 3]
    ki += 4
    for i in range(iterations):
        for j in range(iterations):
            temp = key[ki + 2] ^ db[0]
            sc1 = S2[temp & 255] ^ S4[temp >> 8 & 255] ^ S3[temp >> 16 & 255] ^ S1[temp >> 24 & 255]
            temp = key[ki + 3] ^ db[1]
            sc2 = S1[temp & 255] ^ S2[temp >> 8 & 255] ^ S4[temp >> 16 & 255] ^ S3[temp >> 24 & 255]
            db[2] ^= sc1 ^ sc2
            db[3] ^= sc1 ^ sc2 ^ rotr(sc1, 8)
            temp = key[ki + 0] ^ db[2]
            sc3 = S2[temp & 255] ^ S4[temp >> 8 & 255] ^ S3[temp >> 16 & 255] ^ S1[temp >> 24 & 255]
            temp = key[ki + 1] ^ db[3]
            sc4 = S1[temp & 255] ^ S2[temp >> 8 & 255] ^ S4[temp >> 16 & 255] ^ S3[temp >> 24 & 255]
            db[0] ^= sc3 ^ sc4
            db[1] ^= sc3 ^ sc4 ^ rotr(sc3, 8)
            ki += 4
        if i < iterations - 1:
            db[1] ^= rotl(key[ki + 2] & db[0], 1)
            db[0] ^= db[1] | key[ki + 3]
            db[2] ^= db[3] | key[ki + 1]
            db[3] ^= rotl(key[ki + 0] & db[2], 1)
            ki += 4
    db[0], db[2] = (db[2], db[0])
    db[1], db[3] = (db[3], db[1])
    db[0] ^= key[ki + 0]
    db[1] ^= key[ki + 1]
    db[2] ^= key[ki + 2]
    db[3] ^= key[ki + 3]
    out = [mutate_value(db[0]), mutate_value(db[1]), mutate_value(db[2]), mutate_value(db[3])]
    return struct.pack('<4I', *out)

def read_decrypt(data, key_index, offset, length):
    if key_index == -1:
        return data[offset:offset + length]
    pad = offset % 16
    aligned = length + pad + 15 & ~15
    start = offset - pad
    buf = bytearray(data[start:start + aligned])
    nblocks = aligned // 16
    for b in range(nblocks):
        off = offset - pad + b * 16
        seg = camellia_decrypt128(key_index, buf[b * 16:b * 16 + 16], off)
        buf[b * 16:b * 16 + 16] = seg
    return bytes(buf[pad:pad + length])
if __name__ == '__main__':
    import os
    base = _ptp_config.value('input_57f24be590')
    for fn in ['data\\game.dat', 'system\\exec.dat']:
        p = os.path.join(base, fn)
        d = open(p, 'rb').read(64)
        print('====', fn, d[:16].hex())
        for k in range(len(KEYS)):
            try:
                h = read_decrypt(d, k, 0, 16)
            except Exception as e:
                h = b'ERR'
            sig = h[:4]
            mark = ''
            if sig in (b'LIBP', b'LIBU', b'LIB\x00') or sig[:3] == b'LIB':
                mark = '  <<<< MATCH'
            if mark or k in (11,):
                print(f'  key {k:2d}: {h.hex()}  {h[:16]!r}{mark}')
