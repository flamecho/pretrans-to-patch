"""Versioned Atmosphere delta release from reviewed exact-title inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_572209b4cf as _ptp_config
from collections import defaultdict
import json
import zipfile
from project import *
from inspect_fonts import adapter
from preview_raster import CONFIG
from audit_preview_inputs import ips_records
VERSION = '1.0.1'
OUTPUT = Path(_ptp_config.value('input_7efa6b0356'))
NAME = '[NS-JP]月影の鎖 -狂爛モラトリアム-_v1.0.1_简体中文补丁_霞鹜文楷_20261206.zip'
PATCH_GROUP = 'Tsukikage_FD_zhCN'

def main():
    assert load(REPORT / '软换行复核摘要.json')['status'] == 'PASS'
    intake = load(WORK / 'intake.json')
    target = OUTPUT / NAME
    candidate = WORK / 'release-candidate' / NAME
    assert not target.exists() and (not candidate.exists())
    candidate.parent.mkdir(exist_ok=True)
    aliases = load(WORK / 'final-encoding.json')
    encoding = {c: bytes.fromhex(row['code']) for c, row in aliases.items()}
    native = (WORK / 'original/main.flat').read_bytes()
    rows = load(WORK / 'supplement-native-frozen.json')
    writes = {}
    for row in rows:
        at = row['offset']
        end = native.index(0, at)
        assert end - at == row['owned_bytes'] and row['fits_owned_slot']
        text = ''.join((aliases[c]['pua'] if c in aliases else c for c in row['translation']))
        raw = adapter.encode_native_bytes(text, {})
        assert len(raw) <= end - at and b'\x00' not in raw
        writes[at] = raw + b'\x00' * (end + 1 - at - len(raw))
    original_ips = ips_records(next((WORK / 'baseline/atmosphere/exefs_patches').rglob('*.ips')).read_bytes())
    assert all((any((at <= off and off + len(raw) <= at + len(data) for at, data in writes.items())) for off, raw in original_ips))
    previous_end = 0
    for at, raw in sorted(writes.items()):
        assert at >= previous_end and at >= adapter.NATIVE_CODE_SIZE
        previous_end = at + len(raw)
    patch = adapter.make_ips(writes)
    script_entries, scripts = adapter.load_scripts(WORK / 'original')
    plans = load(WORK / 'layout-plan-reviewed.json')
    translations = defaultdict(dict)
    for row in plans:
        instruction = scripts[row['script']][2][row['ordinal']]
        assert instruction[0] == row['source_offset'] and instruction[3] == row['id']
        assert row['text'].replace('\\n', '') == row['template'].replace('\\n', '')
        translations[row['script']][row['source_offset'], row['operand']] = row['text']
    blobs, script_stats = adapter.rebuild_scripts(script_entries, scripts, translations, encoding)
    script_index, script_archive = adapter.pack_archive(script_entries, blobs)
    font_entries, _ = adapter.read_index(WORK / 'original/romfs/FONTDATA.BIN')
    font_blobs = {entry['name']: (WORK / 'built/fonts' / (entry['name'] + '.bin')).read_bytes() for entry in font_entries}
    font_index, font_archive = adapter.pack_archive(font_entries, font_blobs)
    root = f'atmosphere/contents/{TITLE.lower()}/romfs/'
    ips_name = f"atmosphere/exefs_patches/{PATCH_GROUP}/{intake['main']['build_id'].upper()}.ips"
    payload = {root + 'FONTDATA.BIN': font_index, root + 'FONTDATA.ARC': font_archive, root + 'SCRDATA.BIN': script_index, root + 'SCRDATA.ARC': script_archive, ips_name: patch}
    hashes = {name: digest(raw) for name, raw in payload.items()}
    manifest = {'game': '月影の鎖 -狂爛モラトリアム-', 'patch_version': VERSION, 'title_id': TITLE.lower(), 'build_id': intake['main']['build_id'], 'source': intake['source'], 'baseline': intake['baseline'], 'database': intake['database'], 'fonts': CONFIG, 'font_sources': load(WORK / 'approved-font-sources.json'), 'font_preview_approval': load(WORK / 'approved-fonts.json')['approval'], 'font_aliases': aliases, 'layout': load(REPORT / '软换行复核摘要.json'), 'script_statistics': dict(script_stats), 'native_text_count': len(rows), 'new_native_text_count': sum((r['new_translation'] for r in rows)), 'script_supplements': load(WORK / 'supplement-script-frozen.json'), 'native_text': rows, 'payload_sha256': hashes, 'native_code_modified': False, 'images_modified': False, 'runtime_tested': False, 'database_notice': 'Supplied archive declares unproofread machine translation; rengong is a field name, not evidence of human proofreading.', 'external_translation_api_used': False, 'excluded_scope': ['image-contained text', 'self-identified CERO rating-review excerpt; no external script/native literal entry reference found', 'Japanese name-entry selectable character catalogue, binary tables and developer diagnostics']}
    text = f"月影の鎖 -狂爛モラトリアム- 简体中文补丁 v1.0.1\n\n适用：Nintendo Switch 日版游戏v1.0.0，Title ID {TITLE}，\nBuild ID {intake['main']['build_id'].upper()}{_ptp_config.value('text_data_4228e04e2e')}"
    docs = {'provenance.json': (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'), 'SHA256SUMS.txt': ''.join((f'{hashes[name]}  {name}\n' for name in sorted(hashes))).encode('ascii'), '使用说明.txt': text.encode('utf-8'), '译库授权/LICENSE': (WORK / 'database/LICENSE').read_bytes(), '译库授权/原始说明.txt': (WORK / 'database/说明.txt').read_bytes()}
    for source in load(WORK / 'approved-font-sources.json'):
        docs['字体授权/' + source['license_file']] = Path(source['license_path']).read_bytes()
    docs['字体授权/字体来源与参数.json'] = (json.dumps(load(WORK / 'approved-font-sources.json'), ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    with zipfile.ZipFile(candidate, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in {**payload, **docs}.items():
            archive.writestr(name, raw)
    save(WORK / 'build-release.json', {'candidate': str(candidate), 'target': str(target), 'bytes': candidate.stat().st_size, 'sha256': file_sha(candidate), 'payload_sha256': hashes, 'runtime_tested': False})
    progress('v1.0.1差分候选已打包；开始独立重开压缩包，核对300份脚本、851条原生文字及三套成品字库，通过后发布到NS成品目录。')
    print(candidate)
if __name__ == '__main__':
    main()
