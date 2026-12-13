"""Versioned native Switch LayeredFS release: exact seven deltas and evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
import hashlib
import json
from pathlib import Path
import sys
import zipfile
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from inspect_baseline import OUTPUT, progress
from audit_consumers import RELS
VERSION = '1.1.2'
NAME = f'神々の悪戯_Unite_Edition_NS_v{VERSION}_补译排版_霞鹜新致宋加粗_20261206.zip'
PREFIX = 'atmosphere/contents/01006530151F0000/romfs/'
PAYLOADS = (*RELS, 'Data/StreamingAssets/scenario/scenario00', 'Data/StreamingAssets/scenario/scenario01', 'Data/Managed/Metadata/global-metadata.dat')

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    package = OUTPUT / NAME
    if package.exists():
        raise FileExistsError(package)
    identities = json.loads((WORK / 'reports/source_identity.json').read_text(encoding='utf-8'))
    ledger = json.loads((WORK / 'reports/supplement_applied_release_v2.json').read_text(encoding='utf-8'))
    fonts = json.loads((WORK / 'reports/font_production.json').read_text(encoding='utf-8'))
    tables = json.loads((WORK / 'reports/final_sdf_tables.json').read_text(encoding='utf-8'))
    cmap = {chr(r['m_Unicode']) for r in tables['characters']}
    required = {c for r in ledger if isinstance(r['target'], str) for c in r['target'] if ord(c) >= 32 and c not in '㌣㌫㍊'}
    assert not required - cmap, sorted(required - cmap)
    assert not json.loads((WORK / 'reports/late_layout_review.json').read_text(encoding='utf-8'))
    assert not json.loads((WORK / 'reports/supplement_missing_final.json').read_text(encoding='utf-8'))
    manifest = {'game': '神々の悪戯 Unite Edition', 'platform': 'Nintendo Switch', 'version': VERSION, 'title_id': '01006530151F0000', 'source_main_build_id': '162F5438F3B6904BA9819B49EB4CCAAD00000000000000000000000000000000', 'date': '2026-12-06', 'runtime_tested': False, 'source_identities': identities, 'deployment': 'Native Atmosphere romfs LayeredFS; no ExeFS/NSO/IPS/DLL or emulator-specific files', 'resource_field_edits': len(ledger), 'native_literal_supplements': 25, 'scenarios': 4440, 'source_pages_and_options': 73047, 'narrative_groups_reflowed': 41354, 'main_monologue_entries': 96, 'ending_credit_assets': 52, 'sdf_characters': fonts['sdf_characters'], 'font_sha256': fonts['font_sha256'], 'scope_exceptions': ['图片与视频内文字按用户范围不处理', '保留官方人员/公司署名与作为题目内容的日语读音/字形选项及姓名输入假名键'], 'translation_provenance': '沿用用户译库rengong字段；其归档自述为未校对机翻。缺项由本模型直接补译，未调用外部翻译API。未对整部剧本宣称人工逐句校对。', 'payloads': []}
    readme = _ptp_config.value('text_data_e69494b89c').replace('{SDF_CHARACTERS}', str(fonts['sdf_characters'])).replace('v1.1.1', 'v' + VERSION)
    proof_names = ('source_identity.json', 'database_archive.json', 'program_identity.json', 'exefs_identity.json', 'text_preflight.json', 'translation_corrections.jsonl', 'late_translation_merge.json', 'supplement_applied_release_v2.json', 'native_supplements_applied_final.json', 'wrap_stats_final.json', 'wrap_unresolved_final.json', 'late_layout_ledger.json', 'late_phrase_overrides.json', 'late_wording_corrections.json', 'han_only_supplements.json', 'han_same_form_preserved.json', 'default_font_bindings.json', 'font_production.json', 'final_font_repertoire_audit.json', 'font_stream_contracts.json', 'final_visible_surface_audit.json', 'late_controller_audit.json', 'late_monologue_components.json', 'font_user_neo_zhisong_bold_20261206.json', 'latin_title_supplements.json', 'latin_symbols_preserved.json', 'dynamic_font_readback_diagnosis.json', 'v1.1.1_package_verification.json')
    with zipfile.ZipFile(package, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        sums = []
        for rel in PAYLOADS:
            raw = (WORK / 'release_payload_v3' / rel).read_bytes()
            member = PREFIX + rel
            digest = sha(raw)
            archive.writestr(member, raw)
            sums.append(f'{digest}  {member}')
            original = WORK / 'original' / rel
            manifest['payloads'].append({'path': rel, 'bytes': len(raw), 'sha256': digest, 'original_sha256': sha(original.read_bytes())})
        archive.writestr('SHA256SUMS.txt', '\n'.join(sums) + '\n')
        archive.writestr('使用说明.md', readme)
        archive.writestr('发布清单.json', json.dumps(manifest, ensure_ascii=False, indent=2))
        for name in proof_names:
            path = WORK / 'reports' / name
            assert path.exists(), path
            archive.write(path, '审计/' + name)
        for name in ('说明.txt', 'LICENSE'):
            archive.write(WORK / 'database' / name, '译库来源/' + name)
        font_root = WORK / 'preview/user_neo_zhisong_bold_20261206_v2/font'
        for path in sorted(font_root.iterdir()):
            if path.is_file():
                archive.write(path, '字体许可/' + path.name)
        preview = next((WORK / 'preview/user_neo_zhisong_bold_20261206_v2').glob('*.png'))
        archive.write(preview, '字体预览/' + preview.name)
        for path in sorted((WORK / 'scripts').glob('*.py')):
            archive.write(path, '重建源码/' + path.name)
    digest = sha(package.read_bytes())
    output = {'path': str(package), 'bytes': package.stat().st_size, 'sha256': digest, 'runtime_tested': False, 'verification': 'pending exact archive readback'}
    (WORK / 'reports/release_identity.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f"新版本ZIP已生成，尚待精确包回读验收：{package.name}；大小{output['bytes']}，SHA256 {digest}。")
    print(json.dumps(output, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
