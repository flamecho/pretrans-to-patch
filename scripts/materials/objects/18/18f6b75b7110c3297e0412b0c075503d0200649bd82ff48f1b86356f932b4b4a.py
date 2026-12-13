raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json, hashlib, zlib
from Crypto.Cipher import Blowfish, ARC4
ROOT = Path(__file__).resolve().parent
indices = json.loads((ROOT / 'runtime_archive_indices.json').read_text(encoding='utf8'))
rec = next((r for r in indices if r['path'].endswith('\\scr')))
src = Path(rec['path'] + '.dat').read_bytes()
key = bytes((-x & 255 for x in bytes.fromhex(rec['key'])))

def flip32(b):
    return b''.join((b[i:i + 4][::-1] for i in range(0, len(b), 4)))
bf = Blowfish.new(key, Blowfish.MODE_ECB)
out = ROOT / 'scripts'
out.mkdir(exist_ok=True)
audit = []
for e in rec['entries']:
    channel, size, offset, offset_hi, mode, packed, aligned = e['fields']
    assert channel == offset_hi == 0
    outer = flip32(bf.decrypt(flip32(src[offset:offset + aligned])))[:packed]
    if mode & 65535:
        assert mode & 65535 == 1
        outer = zlib.decompress(outer)
    assert len(outer) == size
    k = f"{e['name']} {size:08X} AOeicjid".encode('cp932')
    clear = ARC4.new(k).decrypt(outer)
    (out / e['name']).write_bytes(clear)
    audit.append(dict(name=e['name'], size=size, offset=offset, sha256=hashlib.sha256(clear).hexdigest(), head=clear[:80].hex()))
    if e['name'] in ('startup.sc', 'scenario.sc', 'az_ed_a.sc'):
        print(e['name'], repr(clear[:220]))
(ROOT / 'decryption_audit.json').write_text(json.dumps(audit, indent=2), encoding='utf8')
print('decrypted', len(audit), 'files', sum((a['size'] for a in audit)), 'bytes')
