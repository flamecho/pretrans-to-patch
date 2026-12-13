raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
for label, path in [('source', _ptp_config.value('input_2b7d4cdbe7')), ('v103', _ptp_config.value('input_5b9fed2c87'))]:
    env = UnityPy.load(path)
    print('\n', label)
    for o in env.objects:
        if o.type.name == 'TextAsset' and o.peek_name() in ('FontInfoData', 'FontInfoData_DEBUG', 'SystemTextData'):
            tr = o.read_typetree()
            raw = tr['m_Script']
            text = raw.decode('utf-8-sig', errors='replace') if isinstance(raw, bytes) else str(raw)
            p = Path(_ptp_config.value('input_b6a15e31a5')) / f'{label}_{o.peek_name()}.json'
            p.write_text(text, encoding='utf-8')
            print(o.peek_name(), 'bytes', len(text), 'path', p)
            if 'FontInfo' in o.peek_name():
                print(text[:4000])
