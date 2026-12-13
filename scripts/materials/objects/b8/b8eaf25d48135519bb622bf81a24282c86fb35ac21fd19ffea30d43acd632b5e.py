"""Report exact dynamic-font field differences without dumping font binaries."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from prepare_font_preview import obj_find

def summary(value):
    if isinstance(value, (bytes, bytearray, list)) and len(value) > 100:
        try:
            raw = bytes(value)
            return {'type': type(value).__name__, 'length': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        except (ValueError, TypeError):
            return {'type': type(value).__name__, 'length': len(value)}
    return value

def main():
    release = json.loads((WORK / 'reports/release_identity.json').read_text(encoding='utf-8'))
    production = json.loads((WORK / 'reports/font_production.json').read_text(encoding='utf-8'))
    payload = (WORK / 'preview/user_neo_zhisong_bold_20261206_v2/font/KamigamiSerif-Medium.ttf').read_bytes()
    result = []
    with zipfile.ZipFile(release['path']) as archive:
        for row in production['copies']:
            if row['kind'] != 'dynamic':
                continue
            source = UnityPy.load(str(WORK / 'original' / row['bundle']))
            packaged = UnityPy.load(archive.read('atmosphere/contents/01006530151F0000/romfs/' + row['bundle']))
            expected = obj_find(source, row['file'], row['id']).read_typetree()
            expected['m_FontData'] = payload
            expected['m_FontNames'] = ['Kamigami Serif', 'KamigamiSerif-Medium']
            actual = obj_find(packaged, row['file'], row['id']).read_typetree()
            diffs = {key: {'expected': summary(expected.get(key)), 'actual': summary(actual.get(key))} for key in set(expected) | set(actual) if expected.get(key) != actual.get(key)}
            normalized = dict(actual)
            normalized['m_FontData'] = bytes(normalized['m_FontData'])
            result.append({**row, 'differences': diffs, 'equal_after_byte_normalization': normalized == expected})
    (WORK / 'reports/dynamic_font_readback_diagnosis.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
