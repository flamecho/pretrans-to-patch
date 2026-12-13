from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import json
import sys
from pathlib import Path
from typing import Any
sys.path.insert(0, _ptp_config.value('input_054c286564'))
import UnityPy
ROOT = Path(_ptp_config.value('input_e98fb8418a'))
OUT = Path(_ptp_config.value('input_192df32e7a'))

def find_values(value: Any, prefix: str=''):
    if isinstance(value, dict):
        for key, child in value.items():
            key_path = f'{prefix}.{key}' if prefix else str(key)
            if any((needle in str(key).lower() for needle in ('font', 'outline', 'text', 'glyph', 'face'))):
                yield (key_path, child)
            yield from find_values(child, key_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from find_values(child, f'{prefix}[{index}]')

def short(value: Any) -> str:
    rendered = repr(value)
    return rendered if len(rendered) <= 500 else rendered[:497] + '...'

def main() -> None:
    records: list[dict[str, Any]] = []
    files = sorted((path for path in ROOT.rglob('*') if path.is_file() and (not path.name.endswith(('.manifest', '.resS'))) and (path.name not in {'RuntimeInitializeOnLoads.json', 'ScriptingAssemblies.json'})))
    for path in files:
        try:
            env = UnityPy.load(str(path))
        except Exception:
            continue
        for obj in env.objects:
            try:
                name = obj.peek_name() or ''
            except Exception:
                name = ''
            kind = obj.type.name
            if kind == 'MonoBehaviour':
                try:
                    tree = obj.read_typetree()
                except Exception as exc:
                    records.append({'file': str(path.relative_to(ROOT)), 'path_id': obj.path_id, 'kind': kind, 'name': name, 'error': str(exc)[:180]})
                    continue
                refs = list(find_values(tree))
                if refs:
                    records.append({'file': str(path.relative_to(ROOT)), 'path_id': obj.path_id, 'kind': kind, 'name': name, 'editor_class': tree.get('m_EditorClassIdentifier'), 'font_or_text_fields': [[key, short(value)] for key, value in refs[:40]]})
            elif kind in {'Font', 'TextAsset', 'Material', 'Texture2D'} or 'font' in name.lower():
                records.append({'file': str(path.relative_to(ROOT)), 'path_id': obj.path_id, 'kind': kind, 'name': name})
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'files_scanned': len(files), 'objects_recorded': len(records), 'output': str(OUT)}))
    for record in records:
        name = str(record.get('name', '')).lower()
        if any((word in name for word in ('font', 'info', 'option', 'system'))) or ('font_or_text_fields' in record and any(('font' in str(row[0]).lower() for row in record['font_or_text_fields']))):
            print(record['file'], record['path_id'], record['kind'], record.get('name'), record.get('editor_class', ''))
if __name__ == '__main__':
    main()
