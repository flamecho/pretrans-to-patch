"""验证补丁 romfs 是否与基座逐字节一致：重算 IVFC 哈希链，比对补丁 superblock 的 master hash。

IVFC 布局（本 NCA）: L0 0x0/0x4000, L1 0x4000/0x4000, L2 0x8000/0x4000, L3 0xc000/0x4000,
                    L4 0x10000/0x334000, L5 0x344000/0x663b6d88   block=0x4000, sha256
master_hash（补丁 superblock 0xC8）= 68a5fb69...
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib, sys
IMG = _ptp_config.value('input_e03856239f')
LEVELS = [(16384, 16384), (16384, 16384), (16384, 16384), (16384, 16384), (3358720, 1715170696)]
BS = 16384
MASTER = bytes.fromhex('68a5fb691403c08e045a0c1f17f4fecccd8b246b9d64ae68ec67ada5b201fd78')

def hashes_of(data, nblocks):
    out = b''
    for i in range(nblocks):
        out += hashlib.sha256(data[i * BS:(i + 1) * BS]).digest()
    return out
f = open(IMG, 'rb')
data5 = f.read()
assert len(data5) == LEVELS[4][1], (len(data5), LEVELS[4][1])
n5 = (len(data5) + BS - 1) // BS
l4 = hashes_of(data5, n5).ljust(LEVELS[3][0], b'\x00')
print('L4 size', hex(len(l4)))
n4 = LEVELS[3][0] // BS
l3 = hashes_of(l4, n4).ljust(BS, b'\x00')
l2 = hashlib.sha256(l3[0:BS]).digest().ljust(BS, b'\x00')
l1 = hashlib.sha256(l2[0:BS]).digest().ljust(BS, b'\x00')
l0 = hashlib.sha256(l1[0:BS]).digest().ljust(BS, b'\x00')
master = hashlib.sha256(l0[0:BS]).digest()
print('computed master', master.hex())
print('patch  master   ', MASTER.hex())
print('MATCH' if master == MASTER else 'MISMATCH')
