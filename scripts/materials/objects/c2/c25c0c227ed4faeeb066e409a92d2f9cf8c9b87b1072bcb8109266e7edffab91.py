"""Bounded late-surface inspection; all sources remain read-only."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import schemas, tree_for
from inspect_baseline import progress

def main():
    progress('已接续独白补译与末轮核验：64—95项已完成；另外两组正收尾，旧成品和原始资料保持。')
    donors = schemas()
    env = UnityPy.load(str(WORK / 'original/Data/data.unity3d'))
    objects = {(o.assets_file.name, o.path_id): o for o in env.objects}
    failures = json.loads((WORK / 'reports/remaining_parse_failures.json').read_text(encoding='utf-8'))
    result = []
    for row in failures:
        obj = objects[row['file'], row['id']]
        raw = obj.get_raw_data()
        fid, pid = struct.unpack_from('<iq', raw, 16)
        owner = obj.assets_file.name if not fid else Path(obj.assets_file.externals[fid - 1].name).name
        script = objects.get((owner, pid))
        kind = script.read_typetree() if script else {}
        strings = []
        for offset in range(0, len(raw) - 4, 4):
            length = struct.unpack_from('<i', raw, offset)[0]
            if not 1 <= length <= len(raw) - offset - 4:
                continue
            try:
                text = raw[offset + 4:offset + 4 + length].decode('utf-8')
            except UnicodeDecodeError:
                continue
            if all((c.isprintable() or c in '\r\n\t' for c in text)) and any((c.isalpha() for c in text)):
                strings.append({'offset': offset, 'text': text})
        result.append({**row, 'class': {k: kind.get(k) for k in ('m_ClassName', 'm_Namespace', 'm_AssemblyName')}, 'aligned_strings': strings})
    (WORK / 'reports/late_controller_audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    geometry = json.loads((WORK / 'reports/consumer_geometry.json').read_text(encoding='utf-8'))
    print('geometry top type', type(geometry).__name__)
    if isinstance(geometry, dict):
        print(list(geometry)[:10])
    targets = []
    for obj in env.objects:
        if obj.assets_file.name not in ('level8', 'level9') or obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = tree_for(obj, donors)
        except Exception:
            continue
        if any((k in tree for k in ('m_VerticalFit', 'm_ChildControlHeight', 'm_Content', 'm_Text'))):
            if 'm_Text' in tree and obj.path_id not in (556, 395):
                continue
            targets.append({'file': obj.assets_file.name, 'id': obj.path_id, 'tree': tree})
    (WORK / 'reports/late_monologue_components.json').write_text(json.dumps(targets, ensure_ascii=False, indent=2), encoding='utf-8')
    print('monologue layout components', len(targets))
if __name__ == '__main__':
    main()
