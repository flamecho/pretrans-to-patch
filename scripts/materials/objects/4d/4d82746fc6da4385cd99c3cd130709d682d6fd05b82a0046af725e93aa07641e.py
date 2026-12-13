from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
import UnityPy
ROOT = Path(_ptp_config.value('input_1b1b41a260'))

def main() -> None:
    env = UnityPy.load(str(ROOT))
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        tree = obj.read()
        name = tree.m_Name
        script = tree.m_Script
        text = script.decode('utf-8-sig') if isinstance(script, bytes) else str(script).lstrip('\ufeff')
        print(f'TEXTASSET {name} path_id={obj.path_id} chars={len(text)}')
        if name != 'ScenarioData':
            if name == '01_01':
                line = 3038
                lines = text.splitlines()
                print('01_01 around target line:')
                for i in range(line - 2, line + 8):
                    if 0 <= i < len(lines):
                        print(f'{i}: {lines[i]}')
            continue
        data = json.loads(text)
        print(f"ScenarioData targets={len(data.get('target', []))}")
        for target in data.get('target', []):
            if target.get('scenarioID') not in (2, 9):
                continue
            print('target', target.get('scenarioID'), 'keys', sorted(target.keys()), 'texts', len(target.get('text', [])), 'scriptLines', len(target.get('scriptText_Line', [])))
            for i, load_line in enumerate(target.get('loadLine', [])):
                if load_line not in range(3036, 3045):
                    continue
                if i < len(target.get('text', [])):
                    print('row', i, 'load', load_line, 'talkName', target.get('talkName', [''])[i], 'text', repr(target['text'][i]))
            if target.get('scenarioID') == 2:
                for i, load_line in enumerate(target.get('loadLine', [])):
                    if load_line not in range(1875, 1881):
                        continue
                    if i < len(target.get('text', [])):
                        print('row', i, 'load', load_line, 'text', repr(target['text'][i]))
if __name__ == '__main__':
    main()
