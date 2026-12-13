raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import defaultdict, Counter
import json, re, sys
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_4b442a05a0'))
raw = (w / 'scriptDatas_Asset.json').read_bytes()
p = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
vals = defaultdict(list)
notes = []
for sid, (a, b) in p.items():
    for i, l in enumerate(raw[a:b].decode('utf8').splitlines()):
        if l.startswith('@@params'):
            d = json.loads(l[l.index('{'):])
            for k, v in d.get('parameter', {}).items():
                if k in ('DayPrison', 'ActionPrison') or k.lower().startswith('memo_'):
                    vals[k].append((sid, i + 1, v))
                if k.lower().startswith('memo_'):
                    notes.append((sid, i + 1, k, v))
print('memo_count', len(notes), 'with_macro', sum(('${' in str(x[-1]) for x in notes)))
for name in ('DayPrison', 'ActionPrison'):
    print('PARAMETER', name, 'assignments', len(vals[name]))
    for x in vals[name]:
        print(x)
print('note_macros', Counter((m for *_, v in notes for m in re.findall('\\$\\{([^{}]*)\\}', v))))
print('note_roots', Counter((x[0].split('_')[2][:12] for x in notes)))
print('note_examples', [(sid, i, v) for sid, i, k, v in notes[:10]])
