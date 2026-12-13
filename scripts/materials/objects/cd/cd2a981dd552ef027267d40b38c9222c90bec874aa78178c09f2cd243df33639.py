raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, json
w = Path(_ptp_config.value('input_6594d4ae9f'))
sys.path[:0] = [str(w), _ptp_config.value('input_0c06cc0550')]
from fontTools.ttLib import TTFont
from garnet_font import Font
rs = json.loads((w / 'intake/database_rows.json').read_text(encoding='utf8'))
sets = {'db': {c for r in rs for c in r['target'] or '' if c.isprintable() and (not c.isspace())}, 'native': {k.to_bytes(1 if k < 256 else 2, 'big').decode('cp932') for k in Font((w / 'font_original.uf').read_bytes()).mapping}}
for p in [Path(_ptp_config.value('input_673a6f2c9b')), Path(_ptp_config.value('input_c8f77f4634')), Path(_ptp_config.value('input_8b50737851'))]:
    f = TTFont(p)
    cm = f.getBestCmap()
    print(p.name, f['name'].getDebugName(5), 'weight', f['OS/2'].usWeightClass)
    print({n: ''.join(sorted((c for c in chars if ord(c) not in cm or cm[ord(c)] == '.notdef'))) for n, chars in sets.items()}, flush=True)
