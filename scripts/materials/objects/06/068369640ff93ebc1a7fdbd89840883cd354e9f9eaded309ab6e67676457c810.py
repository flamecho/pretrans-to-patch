"""Translate Latin-script titles and adopt the corrected pause wrap stage."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
import json
from pathlib import Path
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import RELS
from prepare_release_text import path_get, path_set
from inspect_baseline import progress
TERMS = dict((line.split('|', 1) for line in _ptp_config.value('text_data_95255e0998').strip().splitlines()))

def main():
    rows = json.loads((WORK / 'reports/final_latin_only_fields.json').read_text(encoding='utf-8'))
    plan = json.loads((WORK / 'reports/supplement_applied_release.json').read_text(encoding='utf-8'))
    edits, retained = ([], [])
    for asset, pid, path, text in rows:
        if text in ('B', 'X'):
            retained.append({'asset': asset, 'id': pid, 'path': path, 'text': text, 'reason': '章节字母/错误符号的原生标记，非词句，不改变标记身份'})
            continue
        target = TERMS[text.strip()]
        row = {'bundle': RELS[0], 'file': 'resources.assets', 'id': pid, 'asset': asset, 'kind': 'json', 'path': path, 'source': text, 'current': text, 'target': target, 'provenance': '本模型直接补译英语/拉丁语曲名与主题曲标签；用户译库无同源条目，已与片尾曲名统一'}
        edits.append(row)
        plan.append(row)
    for rel in RELS:
        old = WORK / 'release_payload' / rel
        out = WORK / 'release_payload_v2' / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        assert not out.exists(), out
        if rel != RELS[0]:
            out.write_bytes(old.read_bytes())
            continue
        env = UnityPy.load(str(old))
        for obj in env.objects:
            chosen = [r for r in edits if (r['file'], r['id']) == (obj.assets_file.name, obj.path_id)]
            if not chosen:
                continue
            asset = obj.read()
            tree = json.loads(asset.m_Script, strict=False)
            for row in chosen:
                assert path_get(tree, row['path']) == row['current']
                path_set(tree, row['path'], row['target'])
            asset.m_Script = json.dumps(tree, ensure_ascii=False, separators=(',', ':'))
            asset.save()
        out.write_bytes(next(iter(env.files.values())).save(packer='lz4'))
    for name in ('scenario00', 'scenario01'):
        rel = 'Data/StreamingAssets/scenario/' + name
        out = WORK / 'release_payload_v2' / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        assert not out.exists()
        out.write_bytes((WORK / 'reflowed_v5' / rel).read_bytes())
    rel = 'Data/Managed/Metadata/global-metadata.dat'
    out = WORK / 'release_payload_v2' / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    assert not out.exists()
    out.write_bytes((WORK / 'release_payload' / rel).read_bytes())
    for name, value in (('supplement_applied_release_v2.json', plan), ('latin_title_supplements.json', edits), ('latin_symbols_preserved.json', retained)):
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f'独立回读发现的句末感叹号孤行已修复，并补齐{len(edits)}项英/拉丁语曲名和主题标签；重新生成独立v1.1.1候选，旧候选不覆盖。')
if __name__ == '__main__':
    main()
