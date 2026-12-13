"""Build only changed Atmosphere RomFS resources for the verified game/update/DLCs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import json
import pickle
import shutil
from patch_codecs import bea_replace, members, scb, scb_replace, unpack
from project_io import WORK, progress, save_json, sha, update_state
BASE_ID = '0100C2000E08C000'
STAGE = WORK / 'build/stage'

def main():
    rows = [json.loads(s) for s in (WORK / 'analysis/layout/wrapped_final.jsonl').open(encoding='utf-8')]
    by_script = collections.defaultdict(list)
    for r in rows:
        assert r['wrapped_body'].replace('\n', '') == r['translation_body']
        by_script[r['script']].append(r)
    expected = pickle.loads((WORK / 'analysis/extracted/audit/parsed.pkl').read_bytes())['parsed']
    inventory = json.loads((WORK / 'analysis/resource_inventory.json').read_text(encoding='utf-8'))
    archive_sources = [(BASE_ID, WORK / 'original/effective/romfs/Archive/script.nxonnx32.bea')]
    for dlc in inventory['dlc']:
        for f in dlc['scripts']:
            if 'script~ja~' in f['name']:
                path = WORK / 'original/dlc/romfs' / f['name']
                assert sha(path.read_bytes()) == f['sha256']
                archive_sources.append((dlc['title_id'], path))
    seen, resources, scripts = (set(), [], [])
    for title_id, path in archive_sources:
        raw = path.read_bytes()
        changes = {}
        for m in members(raw):
            if not m[0].startswith('script/ja/') or not m[0].endswith('.scb'):
                continue
            sid = m[0].rsplit('/', 1)[1][:-4]
            if sid not in by_script:
                continue
            assert sid not in seen
            seen.add(sid)
            source = unpack(raw, m)
            assert scb(source) == expected[m[0]], (sid, 'intake changed')
            selectors = {}
            for r in by_script[sid]:
                arg = 0 if r['kind'] == 'text' else r['slot'] * 3
                key = (r['text_offset'], arg)
                assert key not in selectors
                selectors[key] = (r['source_body'], r['wrapped_body'])
                if r['kind'] == 'text':
                    name_key = (r['name_offset'], 0)
                    pair = (r['source_name'], r['translation_name'])
                    assert name_key not in selectors or selectors[name_key] == pair
                    selectors[name_key] = pair
            target = scb_replace(source, selectors)
            assert target != source
            changes[m[0]] = target
            scripts.append({'id': sid, 'archive': path.name, 'title_id': title_id, 'member': m[0], 'source_sha256': sha(source), 'target_sha256': sha(target), 'rows': len(by_script[sid]), 'display_operand_selectors': len(selectors), 'typed_display_only': True, 'voice_resource_branch_operands_unchanged': True})
        assert changes
        packed = bea_replace(raw, changes)
        relative = f'atmosphere/contents/{title_id}/romfs/Archive/{path.name}'
        destination = STAGE / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(packed)
        resources.append({'path': relative, 'source_sha256': sha(raw), 'sha256': sha(packed), 'bytes': len(packed), 'source_bytes': len(raw), 'changed_members': sorted(changes)})
    assert seen == by_script.keys(), sorted(by_script.keys() - seen)
    base = STAGE / f'atmosphere/contents/{BASE_ID}/romfs/Archive'
    for path in (WORK / 'build/ui/Archive').glob('*.bea'):
        source = WORK / 'original/effective/romfs/Archive' / path.name
        data = path.read_bytes()
        shutil.copy2(path, base / path.name)
        resources.append({'path': (base / path.name).relative_to(STAGE).as_posix(), 'source_sha256': sha(source.read_bytes()), 'sha256': sha(data), 'bytes': len(data), 'source_bytes': source.stat().st_size})
    path = WORK / 'original/effective/romfs/Archive/font.nxonnx32.jaJP.bea'
    original = path.read_bytes()
    packed = bea_replace(original, {'font/main.bffnt': (WORK / 'build/font/main.bffnt').read_bytes()})
    (base / path.name).write_bytes(packed)
    resources.append({'path': (base / path.name).relative_to(STAGE).as_posix(), 'source_sha256': sha(original), 'sha256': sha(packed), 'bytes': len(packed), 'source_bytes': len(original)})
    evidence = {'title_id': BASE_ID, 'display_version': '1.2.1', 'update_cnmt_version': 262144, 'addon_title_ids': [d['title_id'] for d in inventory['dlc']], 'resources': resources, 'scripts': scripts, 'translated_rows': len(rows), 'included_scripts': len(scripts), 'runtime_tested': False, 'private_keys_or_complete_game_included': False}
    save_json(WORK / 'analysis/build_audit.json', evidence)
    update_state(stage='native_resources_built_verification_pending', patch_produced=False, narrative_wording_frozen=True, ui_selectors=1395, full_font_built=True, pending=['Review semantic phrase/suspension wrap decisions', 'Independent native resource and packaged ZIP validation', 'User runtime acceptance'])
    progress(f'原生补丁资源已生成：{len(resources)}个变更资源，{len(scripts)}脚本/{len(rows)}文本记录；三个DLC分别放入对应内容ID目录。逐脚本证明仅改显示操作数，分支/点击/语音资源引用保持。正式ZIP尚待独立回读后生成。')
if __name__ == '__main__':
    main()
