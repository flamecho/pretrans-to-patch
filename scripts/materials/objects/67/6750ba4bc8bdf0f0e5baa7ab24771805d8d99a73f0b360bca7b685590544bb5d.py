raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import struct
import json
from build_bws_patch import CPK
from bws_ffu_font import read_uf
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_51c8f90843')
a = CPK(str(w / 'resources/SYSTEM.CPK'))
out = w / 'ui_source'
out.mkdir(exist_ok=True)
for e in a.entries:
    if not e['name'].startswith('DATABASE/'):
        continue
    b = a.raw(e)
    p = out / Path(e['name']).name
    p.write_bytes(b)
    print('TABLE', e['name'], len(b), repr(b[:80]), 'FOOTER', repr(b[-64:]))
    if e['name'].endswith('.gstr'):
        texts = []
        start = 0
        while start < len(b):
            end = b.find(b'\x00', start)
            if end < 0:
                break
            try:
                s = b[start:end].decode('utf-8')
            except UnicodeError:
                s = ''
            if s:
                texts.append((start, s))
                print(hex(start), repr(s))
            start = end + 1
        (out / (p.name + '.json')).write_text(json.dumps(texts, ensure_ascii=False, indent=2), encoding='utf-8')
for p in (w / 'fonts').glob('*.ffu'):
    if '_zh' in p.name:
        continue
    f = read_uf(p.read_bytes())
    print('FONT', p.name, 'height', f.glyphs[0][1], 'codes', len(f.mapping))
a.f.close()
