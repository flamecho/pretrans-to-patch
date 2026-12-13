"""从 .tik 里恢复 title key：用 titlekek_XX 解密 0x180 处的 16 字节，
再用 hactool --listromfs 验证哪一个能解开 NCA。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, subprocess, sys, os
from Crypto.Cipher import AES
HERE = os.path.dirname(os.path.abspath(__file__))
TIK = os.path.join(HERE, 'nsp_out', '01005e5023a0a0000000000000000016.tik')
NCA = os.path.join(HERE, 'nsp_out', '79ff8af54e50f8d359e7abedf6e6559d.nca')
KEYS = os.path.join(HERE, '..', '_sw', 'keys.txt')
HACT = os.path.join(HERE, '..', '_sw', 'hactool.exe')
kek = {}
for line in open(KEYS, encoding='utf-8'):
    m = re.match('titlekek_([0-9a-fA-F]{2})\\s*=\\s*([0-9a-fA-F]+)', line)
    if m:
        kek[int(m.group(1), 16)] = bytes.fromhex(m.group(2))
tik = open(TIK, 'rb').read()
enc = tik[384:400]
print('enc title key =', enc.hex())
for idx in sorted(kek):
    k = kek[idx]
    tk = AES.new(k, AES.MODE_ECB).decrypt(enc)
    r = subprocess.run([HACT, '-t', 'nca', '-k', KEYS, '--titlekey=' + tk.hex(), '--listromfs', NCA], capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = (r.stdout or '') + (r.stderr or '')
    if 'Failed to decrypt' in out or 'Unable to' in out or 'File:' not in out:
        print('kek_%02x -> %s  NO' % (idx, tk.hex()))
        continue
    print('kek_%02x -> %s  *** HIT ***' % (idx, tk.hex()))
    print(out.split('RomFS:')[-1][:400])
    open(os.path.join(HERE, 'titlekey.txt'), 'w').write(tk.hex())
    break
