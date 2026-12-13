raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import sys
import json
import hashlib
sys.path[:0] = [_ptp_config.value('input_3590631b02'), _ptp_config.value('input_5536be7acb')]
from bws_ffu_font import read_uf
from fontTools.ttLib import TTFont
ROOT = Path(__file__).parent
SHARED = Path(_ptp_config.value('input_15a93fffac'))
font = read_uf((ROOT / 'inputs/current_fonts/advfont.ffu').read_bytes())
chars = [int(k).to_bytes((int(k).bit_length() + 7) // 8, 'big').decode('utf8') for k in font.mapping]
results = []
for path in list((SHARED / 'source-han-serif').glob('*.otf')) + list((SHARED / 'genryu-font').glob('*.otf')):
    ttf = TTFont(path)
    cmap = ttf.getBestCmap()
    missing = [c for c in chars if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
    row = dict(font=str(path), version=ttf['name'].getDebugName(5), weight=ttf['OS/2'].usWeightClass, cmap_count=len(cmap), missing_count=len(missing), missing=''.join(missing), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    results.append(row)
    print(json.dumps(dict(row, missing=''.join(missing[:120])), ensure_ascii=False), flush=True)
    ttf.close()
(ROOT / 'candidate_coverage.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
