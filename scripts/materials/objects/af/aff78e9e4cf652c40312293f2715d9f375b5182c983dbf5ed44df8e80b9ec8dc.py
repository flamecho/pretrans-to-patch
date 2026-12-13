raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, re, collections
sys.path.insert(0, _ptp_config.value('input_5bbdbb9a7b'))
import stcm2
w = Path(sys.argv[1])
JP = re.compile('[\\u3040-\\u30ff]')
ZH = re.compile('[\\u4e00-\\u9fff]')
for key in ('base_story', 'patched_story'):
    root = w / 'unpacked' / key / 'SCRIPT'
    print('\n====', key)
    for path in (root / '050.DAT', root / '051.DAT', root / 'init' / '0_init.DAT'):
        print('--', path.name)
        recs = stcm2.scan(str(path))
        shown = 0
        for off, L, t, cls, kind, seq, node in recs:
            isdialog = cls == 'head' and kind == 313 or cls in ('node', 'cont')
            if isdialog and (ZH.search(t) and (not JP.search(t)) or 480000 <= off <= 491700):
                print(off, cls, kind, seq, node, 'kana', bool(JP.search(t)), 'cjk', bool(ZH.search(t)), repr(t[:220]))
                shown += 1
                if shown >= 50:
                    break
