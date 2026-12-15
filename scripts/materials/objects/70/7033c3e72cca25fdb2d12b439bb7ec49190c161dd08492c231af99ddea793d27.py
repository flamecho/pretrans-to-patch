"""Versioned title-native LayeredFS build from frozen, reviewed inputs."""
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
import argparse
import collections
import csv
import gc
import hashlib
import io
import json
import shutil
import struct
import zipfile
import UnityPy
from fontTools.ttLib import TTFont
from audit_surfaces import metadata_literals, dump, progress
from csr_native import WORK, parse, rewrite
TITLE = '0100DA201E0DA000'
VERSION = '0.2.1'
STAGE = WORK / f'release_v{VERSION}_finalproof'
BASE = WORK / 'romfs'
FONT_DIR = WORK.parent / 'resources/fonts/Akuyaku-SourceHanSans-2.005R-20261205'
OUT = Path(_ptp_config.value('input_011e29dbbf'))
ZIP = OUT / f'[NS-JP]悪役令嬢は隣国の王太子に溺愛される_v1.0.0_简体中文补丁_v{VERSION}_20261205.zip'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(name):
    return json.loads((WORK / name).read_text(encoding='utf-8'))

def write(rel, raw):
    path = STAGE / rel
    assert path.resolve().is_relative_to(STAGE.resolve())
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        path.write_bytes(raw)

def patch_metadata(raw, rows):
    original = metadata_literals(raw)
    table, table_size, pool, pool_size = struct.unpack_from('<IIII', raw, 8)
    payload = bytearray(raw[pool:pool + pool_size])
    out = bytearray(raw)
    for row in rows:
        idx = row['index']
        assert original[idx]['text'] == row['source']
        data = row['target'].encode('utf-8')
        struct.pack_into('<II', out, table + idx * 8, len(data), len(payload))
        payload.extend(data)
    new_pool = len(out) + 3 & ~3
    out.extend(bytes(new_pool - len(out)))
    out.extend(payload)
    struct.pack_into('<II', out, 16, new_pool, len(payload))
    after = metadata_literals(out)
    edits = {r['index']: r['target'] for r in rows}
    assert len(after) == len(original)
    for a, b in zip(original, after):
        assert b['text'] == edits.get(a['index'], a['text'])
    restored = bytearray(out[:len(raw)])
    restored[16:24] = raw[16:24]
    for row in rows:
        pos = table + row['index'] * 8
        restored[pos:pos + 8] = raw[pos:pos + 8]
    assert bytes(restored) == raw
    return bytes(out)

def patch_bundle(path, font_data, face_map, ui):
    env = UnityPy.load(str(path))
    changes = {}
    fonts = []
    allowed_ui = {r['path_id']: r for r in ui if Path(r['file']).name == path.name}
    for obj in env.objects:
        if obj.type.name == 'Font':
            tree = obj.read_typetree()
            identity = sha(bytes(tree['m_FontData']))
            weight = face_map[identity]
            tree['m_FontData'] = font_data[weight]
            obj.save_typetree(tree)
            fonts.append({'serialized_file': obj.assets_file.name, 'path_id': obj.path_id, 'weight': weight, 'approved_font_sha256': sha(font_data[weight])})
        elif obj.path_id in allowed_ui:
            row = allowed_ui[obj.path_id]
            tree = obj.read_typetree()
            assert row['field'] == ['m_Text'] and tree['m_Text'] == row['source']
            tree['m_Text'] = row['target']
            obj.save_typetree(tree)
            changes[str(obj.path_id)] = {'field': 'm_Text', 'source': row['source'], 'target': row['target']}
    raw = env.file.save(packer='lz4')
    del env
    gc.collect()
    return (raw, {'fonts': fonts, 'text_changes': changes})

def main(reuse_bundles=None):
    assert not ZIP.exists(), 'Preserve existing releases; choose a new version'
    approval = read('font_approval.json')
    for fn, digest in read('frozen_text_hashes.json').items():
        assert sha((WORK / fn).read_bytes()) == digest
    font_data = {w: (FONT_DIR / f'SourceHanSansSC-{w}.otf').read_bytes() for w in approval['mapping'].values()}
    for weight, data in font_data.items():
        assert sha(data) == approval['font_sha256'][weight]
    inv = read('font_inventory.json')
    face_map = {}
    for identity, face in inv['faces'].items():
        ps = face['names']['6'][0]
        code = ps.rsplit('-', 1)[1]
        face_map[identity] = approval['mapping'][code]
    prefix = Path('atmosphere/contents') / TITLE / 'romfs'
    layout = read('story_layout.json')
    by_file = collections.defaultdict(dict)
    for r in layout:
        assert r['payload'].replace('\x01', '') == r['target']
        by_file[r['file']][r['index']] = r['payload']
    csr_reports = []
    for path in sorted((BASE / 'Data/StreamingAssets/csr').glob('*.CSR')):
        raw = path.read_bytes()
        target = rewrite(raw, by_file[path.name])
        if target != raw:
            write(prefix / path.relative_to(BASE), target)
        csr_reports.append({'file': path.name, 'source_sha256': sha(raw), 'target_sha256': sha(target), 'text_records': len(by_file[path.name]), 'changed': target != raw})
    tables = read('frozen_tables.json')
    for filename, decisions in tables.items():
        path = BASE / 'Data/StreamingAssets' / filename
        rows = list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
        assert len(rows) == len(decisions)
        for row, d in zip(rows, decisions):
            assert row['Jp'] == d['source']
            row['Jp'] = d['target']
        stream = io.StringIO(newline='')
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        write(prefix / path.relative_to(BASE), stream.getvalue().encode('utf-8'))
    ui = read('frozen_ui.json')
    bundle_reports = {}
    reuse_manifest = None
    reused = {}
    if reuse_bundles is not None:
        reuse_bundles = Path(reuse_bundles).resolve()
        assert reuse_bundles.is_relative_to(WORK.resolve()) and reuse_bundles != STAGE.resolve()
        reuse_manifest = json.loads((reuse_bundles / 'patch-manifest.json').read_text(encoding='utf-8'))
        assert reuse_manifest['title_id'] == TITLE
        assert reuse_manifest['source_nsp_sha256'] == read('source_identity.json')['source']['sha256']
        assert reuse_manifest['font_approval'] == approval
    for path in sorted((BASE / 'Data/StreamingAssets/prefab').glob('*.jp')):
        if path.name not in {r['bundle'] for r in inv['copies']} and path.name not in {Path(r['file']).name for r in ui}:
            continue
        if reuse_manifest is None:
            raw, proof = patch_bundle(path, font_data, face_map, ui)
        else:
            proof = reuse_manifest['bundles'][path.name]
            expected_changes = {str(r['path_id']): {'field': 'm_Text', 'source': r['source'], 'target': r['target']} for r in ui if Path(r['file']).name == path.name}
            assert proof['text_changes'] == expected_changes
            for font in proof['fonts']:
                assert font['approved_font_sha256'] == approval['font_sha256'][font['weight']]
            cached = reuse_bundles / prefix / path.relative_to(BASE)
            raw = cached.read_bytes()
            reused[path.name] = {'candidate': str(cached), 'sha256': sha(raw), 'independent_readback_required': True}
        write(prefix / path.relative_to(BASE), raw)
        bundle_reports[path.name] = proof
        print(f"字体/界面资源完成: {path.name}; 字体{len(proof['fonts'])}", flush=True)
        progress(f"制作阶段：{path.name}已写入隔离候选，按批准方案替换{len(proof['fonts'])}份字体；原字号、行距、效果及其他对象等待独立回读。未安装，runtime_tested:false。")
    native = read('frozen_native.json')
    meta_path = BASE / 'Data/Managed/Metadata/global-metadata.dat'
    write(prefix / meta_path.relative_to(BASE), patch_metadata(meta_path.read_bytes(), native))
    required = set()
    for r in read('frozen_story.json'):
        required.update(r['target'])
    for rows in tables.values():
        for r in rows:
            required.update(r['target'].replace('\\n', ''))
    for r in ui + native:
        required.update(r['target'])
    required.update('「」（）\u3000')
    required = {c for c in required if not c.isspace() and ord(c) >= 32}
    coverage = {}
    for weight, raw in font_data.items():
        cmap = TTFont(io.BytesIO(raw)).getBestCmap()
        missing = sorted((c for c in required if ord(c) not in cmap or cmap[ord(c)] == '.notdef'))
        assert not missing, (weight, missing)
        coverage[weight] = {'required_characters': len(required), 'missing': missing, 'font_sha256': sha(raw), 'full_font_retained': True}
    ident = read('source_identity.json')
    manifest = {'schema_version': 1, 'game': '悪役令嬢は隣国の王太子に溺愛される', 'platform': 'Nintendo Switch', 'patch_version': VERSION, 'supported_game_version': 'Japanese base v1.0.0, exact provided NSP/Build ID only', 'title_id': TITLE, 'build_id': ident['build_id'], 'source_nsp_sha256': ident['source']['sha256'], 'source_main_sha256': ident['exefs'][0]['sha256'], 'story_records': len(layout), 'tables': {k: len(v) for k, v in tables.items()}, 'prefab_text_updates': len(ui), 'native_literal_updates': len(native), 'font_objects': sum((len(v['fonts']) for v in bundle_reports.values())), 'font_mapping': approval['mapping'], 'glyph_coverage': coverage, 'proofreading': read('translation_proofreading.json'), 'csr': csr_reports, 'bundles': bundle_reports, 'layout': read('layout_summary.json'), 'font_approval': approval, 'translation_provenance': 'Supplied SQLite, rengong field; archive declares unproofread DeepSeek-V4.1-Flash machine translation. Missing UI/names/fallback labels supplemented directly; no translation APIs.', 'runtime_tested': False, 'images_modified': 0, 'exe_modified': False, 'source_inputs_preserved': True, 'limitations': ['Image-contained text excluded by user scope.', 'Static parsing, font, width and archive checks; no game/emulator/hardware launch.', 'Donor story wording is not represented as complete human proofreading.', 'Updates/DLC or other source revisions are not verified.']}
    write('patch-manifest.json', (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    readme = f"# 《悪役令嬢は隣国の王太子に溺愛される》简体中文补丁 v{VERSION}\n\n适用平台：Nintendo Switch / Atmosphère LayeredFS。\n适用输入：日版基础游戏 v1.0.0，Title ID `{TITLE}`。\nBuild ID：`{ident['build_id']}{_ptp_config.value('text_data_6562ecb2e7')}{TITLE}{_ptp_config.value('text_data_ca93206a6e')}{len(native)}{_ptp_config.value('text_data_537ace3904')}{len(required)}{_ptp_config.value('text_data_83c3d4fd37')}"
    write('使用说明.md', readme.encode('utf-8'))
    for name in ('LICENSE.txt', 'README.md', '来源与校验.json'):
        source = FONT_DIR / name
        if source.exists():
            write(Path('LICENSES/SourceHanSans') / name, source.read_bytes())
    for path in sorted((WORK / 'donor_notices').iterdir()):
        write(Path('LICENSES/TranslationDatabase') / path.name, path.read_bytes())
    assert (STAGE / 'LICENSES/SourceHanSans/LICENSE.txt').read_bytes() == (FONT_DIR / 'LICENSE.txt').read_bytes()
    dump('build_summary.json', {'stage': str(STAGE), 'eventual_zip': str(ZIP), 'story_records': len(layout), 'bundle_count': len(bundle_reports), 'glyph_coverage': coverage, 'font_objects': manifest['font_objects'], 'proofreading_records': 7, 'reused_bundle_candidates': reused, 'runtime_tested': False})
    print('STAGE READY', str(STAGE), flush=True)
if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--reuse-bundles', type=Path)
    main(cli.parse_args().reuse_bundles)
