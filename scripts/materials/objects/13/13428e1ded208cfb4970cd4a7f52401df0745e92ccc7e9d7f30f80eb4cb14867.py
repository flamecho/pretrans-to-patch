raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import json, struct
base = Path(_ptp_config.value('input_4fe31459cf'))
magics = {b'UnityFS': 'UnityFS', b'UnityWeb': 'UnityWeb', b'UnityRaw': 'UnityRaw', b'PK\x03\x04': 'ZIP', b'\x7fELF': 'ELF', b'MZ': 'PE', b'\x1f\x8b': 'gzip', b'SQLite format 3': 'SQLite', b'ASET': 'ASSET?', b'PNG\r\n\x1a\n': 'PNG', b'\xff\xd8\xff': 'JPEG', b'OggS': 'Ogg', b'RIFF': 'RIFF', b'ID3': 'MP3ID3', b'\x00asm': 'WASM', b'CSR1.00': 'CSR', b'UTXT': 'UTXT'}
allrows = []
for arc in sorted((p for p in base.iterdir() if p.is_dir() and p.name.startswith('package'))):
    rows = []
    ext = Counter()
    sig = Counter()
    pref = Counter()
    textcandidates = []
    for p in arc.rglob('*'):
        if not p.is_file():
            continue
        n = p.relative_to(arc).as_posix()
        z = p.stat().st_size
        with p.open('rb') as f:
            h = f.read(64)
        typ = 'other'
        for m, t in magics.items():
            if h.startswith(m):
                typ = t
                break
        if h.startswith(b'') and n and (typ == 'other'):
            if h[:2] in (b'\x89P', b'II', b'MM'):
                typ = 'image/container candidate'
        ext[p.suffix.lower() or '<none>'] += 1
        sig[typ] += 1
        stem = p.name.lower()
        if typ == 'other':
            try:
                dec = h.decode('utf-8')
                if sum((1 for c in dec if '\u3040' <= c <= '鿿')) > 0:
                    typ = 'header Japanese UTF-8 candidate'
            except:
                pass
            sig[typ] += 1 if typ != 'other' else 0
        key = n.split('_', 1)[0].split('/', 1)[0]
        pref[key] += 1
        if any((w in stem.lower() for w in ('script', 'scenario', 'story', 'text', 'dialog', 'message', 'novel', 'adv', 'chapter', 'local', 'language', 'config', 'manifest', 'table', 'csv', 'json', 'xml', 'txt', 'dat', 'index', 'catalog'))):
            textcandidates.append({'path': n, 'bytes': z, 'magic': h[:16].hex(), 'type': typ})
        r = {'archive': arc.name, 'path': n, 'bytes': z, 'magic': h[:16].hex(), 'type': typ}
        rows.append(r)
    allrows.extend(rows)
    print(arc.name, 'files=', len(rows), 'bytes=', sum((x['bytes'] for x in rows)), 'extensions=', json.dumps(ext.most_common(12), ensure_ascii=False), 'magic=', json.dumps(sig.most_common(15), ensure_ascii=False))
    print('  frequent top names=', json.dumps(pref.most_common(20), ensure_ascii=False))
    print('  candidates=', json.dumps(textcandidates[:50], ensure_ascii=False))
out = base / 'members_manifest.jsonl'
with out.open('w', encoding='utf-8', newline='\n') as f:
    for row in allrows:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
print('wrote', out, 'records=', len(allrows))
