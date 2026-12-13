"""Build a new versioned Temptation overlay; preserve all source/prior releases."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_acd9fb83ee as _ptp_config
from collections import Counter, defaultdict
import copy
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import zipfile
from continue_intake import W, ROOT, PATCH, PREFIX, save, sha, progress
import UnityPy
sys.path.insert(0, _ptp_config.value('input_851c96502d'))
from _lib.il2cpp_literals import read as read_literals, rewrite as rewrite_literals
TITLE_ID = '0100E68022BA8000'
NAME = '[NS-JP]魔界王子と魅惑のナイトメア ～誘惑の口づけ～_v1.1.0_简体中文补丁_思源宋黑体_A_20261207'
OUT = W.parents[1] / 'outputs/makai_temptation_ns'
STAGE = W / 'candidate_release_v1_1_0'

def replace_fields(raw, edits):
    bom = raw.startswith(b'\xef\xbb\xbf')
    lines = raw.decode('utf-8-sig').splitlines(keepends=True)
    for e in edits:
        index = e['row'] - 1
        line = lines[index]
        ending = '\r\n' if line.endswith('\r\n') else '\n' if line.endswith('\n') else ''
        cells = (line[:-len(ending)] if ending else line).split(',')
        if 'source' in e:
            assert cells[e['field']] == e['source'], (e, cells[e['field']])
        assert not any((c in e['target'] for c in ',\n\r')), 'Raw CSV delimiter in translated field'
        cells[e['field']] = e['target']
        lines[index] = ','.join(cells) + ending
    result = ''.join(lines).encode('utf8')
    return (b'\xef\xbb\xbf' if bom else b'') + result

def main():
    assert not STAGE.exists(), 'Inspect existing staging directory before retry.'
    archive = OUT / (NAME + '.zip')
    assert not archive.exists()
    approval = json.loads((W / 'font_approval_A.json').read_text('utf8'))
    assert approval['choice'] == 'A'
    layout = W / 'wrapped_text_final.jsonl'
    assert sha(layout.read_bytes()) == json.loads((W / 'wrap_review_decisions.json').read_text('utf8'))['output_sha256']
    frozen = [json.loads(l) for l in layout.read_text('utf8').splitlines()]
    edits = defaultdict(list)
    for r in frozen:
        edits[r['member']].append(dict(row=r['row'], field=r['field'], target=r['target']))
    ledger = json.loads((W / 'supplement_ledger.json').read_text('utf8'))
    for r in ledger['csv']:
        edits[r['member']].append(r)
    fontaudit = json.loads((W / 'full_font_bake_audit.json').read_text('utf8'))
    fonts = {r['label']: Path(r['path']).read_bytes() for r in fontaudit['fonts']}
    assert all((sha(fonts[r['label']]) == r['sha256'] for r in fontaudit['fonts']))
    inventory = json.loads((W / 'original_font_and_ui_inventory.json').read_text('utf8'))
    by_member = defaultdict(list)
    for r in inventory['fonts']:
        by_member[r['member']].append(r)
    native_mapping = {'FOT-NewRodinPro-L': 'Normal350', 'FOT-NewRodinPro-M': 'Regular', 'FOT-NewRodinPro-B': 'ExtraBold', 'FOT-NewRodinPro-EB': 'Heavy900', 'FOT-TsukuMinPro-D': 'Serif600'}
    proof = []
    payload = {}
    bundle_specs = []
    with zipfile.ZipFile(PATCH) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if name.startswith(PREFIX) or name.startswith('atmosphere/exefs_patches/'):
                payload[name] = z.read(name)
        for member, changes in sorted(edits.items()):
            source = payload.get(PREFIX + member, (ROOT / member).read_bytes())
            value = replace_fields(source, changes)
            payload[PREFIX + member] = value
            proof.append(dict(member=member, source_sha256=sha(source), target_sha256=sha(value), field_count=len(changes)))
        member = 'Data/Managed/Metadata/global-metadata.dat'
        source = payload[PREFIX + member]
        changes = {r['index']: (r['source'], r['target']) for r in ledger['metadata']}
        value, meta_proof = rewrite_literals(source, changes, schema='metadata31-pairs')
        payload[PREFIX + member] = value
        save(W / 'metadata_rewrite_proof.json', meta_proof)
        for member, rows in sorted(by_member.items()):
            progress('正在写入原生字体资源：' + member.split('/')[-1] + '；保持组件引用、字号、颜色、行距与原有补丁的其他对象。')
            source = payload.get(PREFIX + member, (ROOT / member).read_bytes())
            env = UnityPy.load(source)
            wanted = {(r['serialized_file'], r['path_id']): r for r in rows}
            found = []
            spec = dict(member=PREFIX + member, baseline_sha256=sha(source), fonts=[])
            for o in env.objects:
                if o.type.name != 'Font':
                    continue
                key = (o.assets_file.name, o.path_id)
                r = wanted[key]
                t = o.read_typetree()
                assert t['m_Name'] == r['name'] and r['bytes'] > 0
                label = native_mapping[r['name']]
                t['m_FontData'] = fonts[label]
                o.save_typetree(t)
                found.append(key)
                spec['fonts'].append(dict(serialized_file=o.assets_file.name, path_id=o.path_id, name=t['m_Name'], font_sha256=sha(fonts[label]), label=label))
            assert set(found) == set(wanted)
            value = env.file.save(packer='lz4')
            payload[PREFIX + member] = value
            spec['candidate_sha256'] = sha(value)
            bundle_specs.append(spec)
    STAGE.mkdir()
    for name, raw in payload.items():
        dest = STAGE / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    notices = STAGE / '说明与许可'
    notices.mkdir()
    shared = Path(_ptp_config.value('input_8cdcd31751'))
    shutil.copyfile(shared / 'LICENSE.txt', notices / '思源黑体_LICENSE.txt')
    shutil.copyfile(W / 'db/LICENSE', notices / '译库_LICENSE.txt')
    shutil.copyfile(W / 'db/说明.txt', notices / '译库_原说明.txt')
    shutil.copyfile(W / 'font_source_provenance.json', notices / '字体来源.json')
    shutil.copyfile(Path(_ptp_config.value('input_31afc26e1b')), notices / '思源宋体_LICENSE.txt')
    readme = f"《魔界王子と魅惑のナイトメア ～誘惑の口づけ～》简体中文补丁 v1.1.0\n日期：2026-12-07\n适用：Nintendo Switch 日文版 1.0.3；Title ID {TITLE_ID}{_ptp_config.value('text_data_f39942fe85')}{TITLE_ID}{_ptp_config.value('text_data_e027757c27')}"
    (STAGE / '使用说明.txt').write_text(readme, 'utf-8-sig')
    entries = [dict(path=p.relative_to(STAGE).as_posix(), bytes=p.stat().st_size, sha256=sha(p.read_bytes())) for p in sorted(STAGE.rglob('*')) if p.is_file()]
    manifest = dict(title_id=TITLE_ID, game_version='1.0.3', patch_version='1.1.0', runtime_tested=False, source_inputs=json.loads((W / 'source_inputs.json').read_text('utf8')), font_approval=approval, wording_frozen_sha256=json.loads((W / 'wording_freeze_summary.json').read_text('utf8'))['frozen_sha256'], final_layout_sha256=sha(layout.read_bytes()), payload_files=sum((r['path'].startswith('atmosphere/') for r in entries)), files=entries)
    save(STAGE / 'manifest.json', manifest)
    save(W / 'embedded_font_manifest.json', dict(schema_version=1, bundles=bundle_specs))
    save(W / 'script_write_audit.json', proof)
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(STAGE.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(STAGE).as_posix())
    save(W / 'candidate_package.json', dict(path=str(archive), bytes=archive.stat().st_size, sha256=sha(archive.read_bytes()), runtime_tested=False, delivered_to_requested_folder=False))
    progress('新版v1.1.0候选补丁封装完成，尚未标记交付成功；接下来从ZIP独立回读全部脚本、31处内嵌字体、界面表和原生补丁。原版、译库及旧ZIP保留。')
    print(archive)
if __name__ == '__main__':
    main()
