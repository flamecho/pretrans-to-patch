raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json, collections, re
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_39ade45057'))
r = (w / 'scriptDatas_Asset.json').read_bytes()
p = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
for k, (a, b) in sorted(p.items()):
    ls = r[a:b].decode('utf8').split('\n')
    for i, l in enumerate(ls):
        if l.startswith('@@if'):
            j = i + 1
            n = 1
            while j < len(ls):
                if ls[j].startswith('@@if'):
                    n += 1
                if ls[j].startswith('@@endif'):
                    n -= 1
                    if n == 0:
                        break
                j += 1
            block = '\n'.join(ls[i:j + 1])
            if '\t' in block:
                print('CONDITION WITH TEXT', k, i, 'lines', j - i + 1, 'runstarts', sum((1 for x in ls[i:j + 1] if x.startswith('\t'))), 'head', repr(block[:300]))
print('Non-comment directive counts with no JSON:', collections.Counter((l for l in r.decode('utf8').splitlines() if l.startswith('@@') and '{' not in l)))
