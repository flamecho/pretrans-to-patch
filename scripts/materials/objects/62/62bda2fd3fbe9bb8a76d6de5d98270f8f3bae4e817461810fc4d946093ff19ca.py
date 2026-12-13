"""Derive and test the inverse block transform used by this LIBP reader."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import random
import struct
import sys
sys.path.insert(0, _ptp_config.value('input_5d8e53adb5'))
import malie_extract as malie

def f1(value):
    return malie.SBOX2[value & 255] ^ malie.SBOX4[value >> 8 & 255] ^ malie.SBOX3[value >> 16 & 255] ^ malie.SBOX1[value >> 24 & 255]

def f2(value):
    return malie.SBOX1[value & 255] ^ malie.SBOX2[value >> 8 & 255] ^ malie.SBOX4[value >> 16 & 255] ^ malie.SBOX3[value >> 24 & 255]

def f_pair(a, b):
    value = a ^ b
    return (value, value ^ malie._rotr(a, 8))

def camellia_encrypt128(key_index, plaintext, offset):
    assert len(plaintext) == 16 and offset % 16 == 0
    key = malie.KEYS[key_index]
    d = list(struct.unpack('<4I', plaintext))
    d = [malie._mv(value) for value in d]
    ki = 48
    for j in range(4):
        d[j] ^= key[ki + j]
    d[0], d[2] = (d[2], d[0])
    d[1], d[3] = (d[3], d[1])
    for group in range(2, -1, -1):
        if group < 2:
            k = 4 + group * 16 + 12
            d[3] ^= malie._rotl(key[k + 0] & d[2], 1)
            d[2] ^= d[3] | key[k + 1]
            d[0] ^= d[1] | key[k + 3]
            d[1] ^= malie._rotl(key[k + 2] & d[0], 1)
        round_base = 4 + group * 16
        for round_index in range(2, -1, -1):
            k = round_base + round_index * 4
            c3, c4 = f_pair(f1(key[k + 0] ^ d[2]), f2(key[k + 1] ^ d[3]))
            d[0] ^= c3
            d[1] ^= c4
            c1, c2 = f_pair(f1(key[k + 2] ^ d[0]), f2(key[k + 3] ^ d[1]))
            d[2] ^= c1
            d[3] ^= c2
    for j in range(4):
        d[j] ^= key[j]
    rb = (offset >> 4 & 15) + 16
    d = [malie._mv(value) for value in d]
    d[0] = malie._rotr(d[0], rb)
    d[1] = malie._rotl(d[1], rb)
    d[2] = malie._rotr(d[2], rb)
    d[3] = malie._rotl(d[3], rb)
    return struct.pack('<4I', *(value & malie.M32 for value in d))

def main():
    rng = random.Random(306323213645)
    checks = 0
    for key_index in (0, 1, 7, 11, 19):
        for offset in (0, 16, 1024, 1193040, 4898016):
            blocks = [rng.randbytes(16) for _ in range(16)]
            if key_index == 11:
                source = Path(_ptp_config.value('input_ff803ba452'))
                with source.open('rb') as stream:
                    stream.seek(offset)
                    blocks.append(stream.read(16))
            for plain in blocks:
                cipher = camellia_encrypt128(key_index, plain, offset)
                assert malie.camellia_decrypt128(key_index, cipher, offset) == plain, (key_index, offset, plain.hex(), cipher.hex())
                checks += 1
    print(f'PASS: {checks} reverse-block checks across key schedules and block offsets')
if __name__ == '__main__':
    main()
