"""Versioned manual-copy Switch patch; no game image, executable, keys or installer."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
import sys, json, hashlib, zipfile, struct, re
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_49ccad5ce8'), _ptp_config.value('input_72b106d904')]
from prepare_revision import dump
TID = '01002AB02254C000'
VERSION = '0.3.0'
PREFIX = f'atmosphere/contents/{TID}/romfs/'
EXEFS = 'atmosphere/exefs_patches/GHP_zh_030/'
OUTPUT = Path(_ptp_config.value('input_20f0296f57'))

def sha(b):
    return hashlib.sha256(b).hexdigest()

def load(name):
    return json.loads((WORK / name).read_text('utf-8'))

def make_ips(before, after):
    assert len(before) == len(after)
    runs = []
    at = 0
    while at < len(before):
        if before[at] == after[at]:
            at += 1
            continue
        start = at
        last = at
        while at < len(before) and at - start < 65535:
            if before[at] != after[at]:
                last = at
            elif at - last > 5:
                break
            at += 1
        end = last + 1
        runs.append((start, after[start:end]))
        at = end
    out = bytearray(b'PATCH')
    for at, data in runs:
        assert at + 256 != 4542278
        out.extend((at + 256).to_bytes(3, 'big'))
        out.extend(len(data).to_bytes(2, 'big'))
        out.extend(data)
    out.extend(b'EOF')
    return (bytes(out), len(runs))

def main():
    layout = load('native_layout_verification.json')
    assert layout['failures'] == 0
    assert layout['layout_fields_sha256'] == sha((WORK / 'layout_fields.jsonl').read_bytes())
    target = OUTPUT / f'Glass Heart Princess for Nintendo Switch_v{VERSION}_简体中文补丁_20261204.zip'
    assert not target.exists(), target
    identity = load('source_identity.json')
    build = identity['main']['build_id']
    original = (WORK / 'main.flat').read_bytes()
    image = (WORK / 'main.revision.flat').read_bytes()
    ips, records = make_ips(original, image)
    (WORK / 'revision.ips').write_bytes(ips)
    cpks = load('revision_cpk_proofs.json')
    fonts = load('font_build_report.json')
    plan = load('layout_plan.json')
    ui = load('ui_native_metrics.json')
    expected_fonts = {k: v['sha256'] for k, v in fonts.items()}
    assert layout['font_sha256'] == ui['font_sha256'] == expected_fonts
    assert ui['main_sha256'] == sha(image)
    for name, proof in cpks.items():
        assert sha((WORK / 'cpk_revision' / name).read_bytes()) == proof['output_sha256']
    ledger = load('reviewed_gbnl_translations.json')
    native = load('reviewed_native_translations.json')
    scripts = load('reviewed_script_overrides.json')
    base = load('baseline_audit_summary.json')
    donor_path = Path(_ptp_config.value('input_b588995737'))
    with zipfile.ZipFile(donor_path) as donor:
        donor_notice = donor.read('说明.txt')
        donor_license = donor.read('LICENSE')
    provenance = {'archive': str(donor_path), 'sha256': sha(donor_path.read_bytes()), 'notice': donor_notice.decode('utf-8-sig'), 'license': 'CC BY-NC-ND 4.0', 'preferred_field': 'artificialtrans.machineTrans.rengong', 'declared_source': 'DeepSeek-V4.1-Flash machine translation, unproofread; supplied archive, no translation API used in this task'}
    dump('translation_provenance.json', provenance)
    summary = {'title': 'Glass Heart Princess for Nintendo Switch', 'patch_version': VERSION, 'title_id': TID, 'game_version': 'Application CNMT version 0 / v1.0.0', 'build_id': build, 'date': '2026-12-04', 'runtime_tested': False, 'validation': 'Static resource readback and isolated actual ARM64 text/font consumers; game/emulator not launched', 'baseline_zip_sha256': base['baseline_sha256'], 'source_nso_sha256': identity['main']['sha256'], 'source_flat_sha256': sha(original), 'patched_flat_sha256': sha(image), 'ips_sha256': sha(ips), 'ips_records': records, 'source_cpks': {p.name: sha(p.read_bytes()) for p in (WORK / 'resources').glob('*.CPK')}, 'translation': {'story_groups': 36009, 'complete_story_pages': 35241, 'choices': 768, 'additional_gbnl_display_fields': len(ledger), 'gbnl_changed_fields': sum((len(r['changed']) for r in load('revision_table_proofs.json').values())), 'script_wording_repairs_and_omissions': len(scripts), 'native_display_strings': len(native), 'database': 'Supplied NS SQLite artificialtrans.machineTrans.rengong; field name does not establish human provenance', 'missing': 'Direct translation by current assistant; no translation services or translation APIs'}, 'font_faces': {k: {'family': 'Source Han Sans SC', 'weight': 'Heavy' if k == 'advfont' else 'Bold', 'glyphs': v['glyphs'], 'required': v['required'], 'sha256': v['sha256'], 'raster_size': v['font']['raster_size'], 'baseline': v['font']['baseline'], 'outline': v['font']['outline_native_pixels'], 'approved_ten_glyphs_identical': True, 'native': v['native'], 'punctuation_padding_refinement': v.get('punctuation_padding_refinement', [])} for k, v in fonts.items()}, 'cpk': cpks, 'layout_plan': plan, 'native_layout': layout, 'ui_native_metrics': ui, 'translation_provenance': provenance, 'known_limits': ['Image-contained text excluded by request.', 'Unused relic databases from other titles and developer diagnostics/internal keys preserved; their Japanese pool bytes are not active missing translation evidence.', 'Name-entry kana characters remain available as input characters.', 'Three anomalous garbled descriptions already present in the original date database retain their anomalous appearance; their runtime use is unconfirmed.', 'Default names and a five-character expansion for each name macro were measured; longer custom names were not exhaustively checked.', 'No hardware/GPU visual or end-to-end gameplay test has been run.']}
    fontroot = Path(_ptp_config.value('input_8059413b4b'))
    readme = f"Glass Heart Princess for Nintendo Switch 简体中文补丁 v{VERSION}\n制作日期：2026年12月4日\n\n适用：Nintendo Switch；Title ID：{TID}\n原版 Application CNMT version 0（v1.0.0）。\nBuild ID：{build}{_ptp_config.value('text_data_cef6c13424')}{TID}{_ptp_config.value('text_data_eb74c6826a')}"
    docs = {'安装说明.txt': readme.encode('utf-8-sig'), '校验报告.json': json.dumps(summary, ensure_ascii=False, indent=2).encode('utf-8'), '补译清单.json': json.dumps({'tables': ledger, 'scripts': scripts, 'native': native}, ensure_ascii=False, indent=2).encode('utf-8'), 'translation_source/原说明.txt': donor_notice, 'translation_source/LICENSE': donor_license, 'translation_source/来源.json': json.dumps(provenance, ensure_ascii=False, indent=2).encode('utf-8'), 'fonts/来源.json': json.dumps({'family': 'Adobe Source Han Sans', 'version': '2.005R', 'official_repository': 'https://github.com/adobe-fonts/source-han-sans', 'commit': '6c709ca72d3d7c46ab42ebecc1a26e7d69595a37', 'font_files': [{k: v['font'][k] for k in ('font_path', 'font_sha256', 'label')} for v in fonts.values()]}, ensure_ascii=False, indent=2).encode('utf-8')}
    license_files = [p for p in fontroot.iterdir() if 'LICENSE' in p.name.upper() or 'OFL' in p.name.upper()]
    assert license_files, 'font license missing'
    for p in license_files:
        docs['fonts/' + p.name] = p.read_bytes()
    payloads = {PREFIX + name: (WORK / 'cpk_revision' / name).read_bytes() for name in cpks}
    payloads[EXEFS + build + '.ips'] = ips
    hashes = {n: sha(b) for n, b in payloads.items()}
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n, b in {**payloads, **docs}.items():
            z.writestr(n, b)
        z.writestr('SHA256SUMS.txt', ''.join((h + '  ' + n + '\n' for n, h in sorted(hashes.items()))))
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set((n.casefold() for n in z.namelist())))
        for n, b in {**payloads, **docs}.items():
            assert z.read(n) == b
    record = {'archive': str(target), 'sha256': sha(target.read_bytes()), 'bytes': target.stat().st_size, 'summary': summary}
    dump('release_record.json', record)
    print('ZIP BUILT', target, record['bytes'], record['sha256'], flush=True)
if __name__ == '__main__':
    main()
