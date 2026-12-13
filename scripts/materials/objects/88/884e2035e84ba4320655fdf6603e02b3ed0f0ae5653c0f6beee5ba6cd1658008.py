raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from production_common import *
import zipfile
import shutil
import cpk_stream_repack
from verify_patch_zip import verify as verify_zip
from _lib.cri_cpk_reader import CPK
from bws_ffu_font import read_uf, write_uf, utf8key
from _lib.indexed_uf import decode_glyph
intake = json.loads((ROOT / 'intake.json').read_text(encoding='utf-8'))
assert file_digest(intake['input_patch']) == intake['input_patch_sha256']
font_report = json.loads((BUILD / 'font_build_report.json').read_text(encoding='utf-8'))
native_report = json.loads((BUILD / 'native_font_verification.json').read_text(encoding='utf-8'))
layout_report = json.loads((BUILD / 'layout_audit.json').read_text(encoding='utf-8'))
cpk_report = json.loads((BUILD / 'cpk_repack_report.json').read_text(encoding='utf-8'))
assert len(font_report) == len(native_report) == 2
assert all((r['required_missing'] == r['required_blank'] == 0 and r['preview_glyphs_identical'] for r in font_report))
assert layout_report['body_overflow_count'] == 0
stage = BUILD / 'package'
stage.mkdir(exist_ok=True)
runtime = stage / 'app/PCSG00853/data'
runtime.mkdir(parents=True, exist_ok=True)
docs = stage / '说明与验证'
licenses = stage / '许可证'
docs.mkdir(exist_ok=True)
licenses.mkdir(exist_ok=True)
with zipfile.ZipFile(intake['input_patch']) as source_zip:
    story = source_zip.read('app/PCSG00853/data/STORY.cpk')
    (runtime / 'STORY.cpk').write_bytes(story)
    for item in source_zip.infolist():
        if not item.is_dir() and (not item.filename.startswith('app/')):
            destination = licenses / ('原补丁_' + Path(item.filename).name)
            destination.write_bytes(source_zip.read(item.filename))
shutil.copyfile(BUILD / 'SYSTEM.cpk', runtime / 'SYSTEM.cpk')
shutil.copyfile(Path(_ptp_config.value('input_8b38ab1d85')), licenses / '源流明体_OFL-1.1.txt')
shutil.copyfile(Path(_ptp_config.value('input_5dbfd51132')), licenses / '思源宋体_OFL-1.1.txt')
shutil.copyfile(ROOT / 'preview/PeriodCube_字体十字对比_v1.png', docs / '已确认_原版与新字体十字对比.png')
shutil.copyfile(BUILD / '完整字库抽样.png', docs / '完整字库抽样.png')
shutil.copyfile(BUILD / '正文排版回读.png', docs / '正文排版回读.png')
sources = dict(approved_by_user=True, approval_date='2026-12-03', title_id='PCSG00853', source_version='01.00', input_patch_name=Path(intake['input_patch']).name, input_patch_sha256=intake['input_patch_sha256'], source_pkg_sha256=intake['verified_source_pkg_sha256'], fonts=[dict(use='正文', family='源流明体', weight='Bold / 700', version='2.100', filename='GenRyuMin2JP-B.otf', url='https://raw.githubusercontent.com/ButTaiwan/genryu-font/master/otf/JP/GenRyuMin2JP-B.otf', sha256=font_report[0]['font_sha256'], license='SIL Open Font License 1.1', settings=font_report[0]['settings']), dict(use='系统', family='思源宋体', weight='SemiBold / 600', version='2.003', filename='SourceHanSerifSC-SemiBold.otf', url='https://raw.githubusercontent.com/adobe-fonts/source-han-serif/release/OTF/SimplifiedChinese/SourceHanSerifSC-SemiBold.otf', sha256=font_report[1]['font_sha256'], license='SIL Open Font License 1.1', settings=font_report[1]['settings'])], original_special_symbols='Font-unsupported original symbols/control mappings use verified original glyphs, never the previous patch font or .notdef.', runtime_tested=False)
save_json(docs / '字体来源与参数.json', sources)
acceptance = dict(title='ピリオドキューブ～鳥籠のアマデウス～', title_id='PCSG00853', patch_version='1.0.1', status='PASS_STATIC_ONLY', runtime_tested=False, bootability_verified=False, scope='Font-only revision of the supplied v1.0.0 Chinese patch', input_patch_sha256=intake['input_patch_sha256'], unchanged_story_sha256=digest(story), system_cpk_sha256=file_digest(runtime / 'SYSTEM.cpk'), changed_cpk_members=['font/advfont.ffu', 'font/sysfont.ffu'], unchanged_system_members=26, unchanged_story_members=88, translation_wording_control_codes_and_linebreaks_unchanged=True, executable_included=False, images_modified=False, fonts=[{k: v for k, v in r.items() if k not in ('font', 'exceptions_file')} for r in font_report], native_cpu=[{k: v for k, v in r.items() if k != 'body_placement_cases'} for r in native_report], layout=layout_report, cpk=cpk_report, known_limits=['No game, emulator, graphics or hardware was launched; actual loading and display remain untested.', 'Translation content and executable text follow the supplied v1.0.0 package; this revision does not claim new translation coverage.'])
save_json(docs / '静态验证报告.json', acceptance)
readme = f"{_ptp_config.value('text_data_fa64b39f65')}{file_digest(runtime / 'SYSTEM.cpk')}\nSTORY.cpk   {digest(story)}\n"
(stage / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
payloads = []
for path in sorted(stage.rglob('*')):
    if path.is_file() and path.name != 'manifest.json':
        payloads.append(dict(path=path.relative_to(stage).as_posix(), size=path.stat().st_size, sha256=file_digest(path)))
manifest = dict(title_id='PCSG00853', game_version='01.00', patch_version='1.0.1', date='2026-12-03', deployment='Manual overwrite matching the supplied app/PCSG00853/data baseline', runtime_tested=False, bootability_verified=False, input_patch_sha256=intake['input_patch_sha256'], runtime_files=['app/PCSG00853/data/SYSTEM.cpk', 'app/PCSG00853/data/STORY.cpk'], source_original=dict(SYSTEM_cpk_sha256=intake['verified_original_system_sha256'], STORY_cpk_sha256='428275efa1051d5ad1f733834c6847cb058ffecf2e5be32077cf4842bf3b384b'), files=payloads)
save_json(stage / 'manifest.json', manifest)
destination = Path(_ptp_config.value('input_9f3f0d8254')) / '[PSV-JP]ピリオドキューブ～鳥籠のアマデウス～_v1.0.1_简体中文补丁_原版近似字体_20261203.zip'
assert not destination.exists(), destination
with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(stage.rglob('*')):
        if path.is_file():
            archive.write(path, path.relative_to(stage).as_posix())
result = verify_zip(str(destination), 'manifest.json', [])
readback = BUILD / 'package_readback'
readback.mkdir(exist_ok=True)
with zipfile.ZipFile(destination) as archive:
    assert archive.read('app/PCSG00853/data/STORY.cpk') == story
    packed_system = archive.read('app/PCSG00853/data/SYSTEM.cpk')
    (readback / 'SYSTEM.cpk').write_bytes(packed_system)
new = CPK(str(readback / 'SYSTEM.cpk'))
old = CPK(str(ROOT / 'inputs/current_SYSTEM.cpk'))
changed = []
for before, after in zip(old.entries, new.entries):
    assert before['name'] == after['name']
    a, b = (old.raw(before), new.raw(after))
    if a != b:
        changed.append(after['name'])
        name = Path(after['name']).name
        assert b == (BUILD / 'font' / name).read_bytes()
        font = read_uf(b)
        assert write_uf(font) == b
        preview = json.loads((ROOT / 'preview_approval_evidence.json').read_text(encoding='utf-8'))
        selected = next((r for r in preview['selection'] if r['file'] == name))
        sample = read_uf(Path(selected['sample_ffu']).read_bytes())
        for c in preview['sample']:
            assert font.glyphs[font.mapping[utf8key(c)]] == sample.glyphs[sample.mapping[utf8key(c)]]
        for row in json.loads((ROOT / 'required_characters.json').read_text(encoding='utf-8')):
            assert decode_glyph(b, row['char']).getbbox() is not None
    else:
        assert old._read(before['offset'], before['FileSize']) == new._read(after['offset'], after['FileSize'])
new.f.close()
old.f.close()
assert sorted(changed) == ['font/advfont.ffu', 'font/sysfont.ffu']
scratch = BUILD / 'manual_copy_check'
game = scratch / 'app/PCSG00853/data'
backup = scratch / 'backup'
game.mkdir(parents=True, exist_ok=True)
backup.mkdir(exist_ok=True)
for name in ('SYSTEM.cpk', 'STORY.cpk'):
    source = ROOT / f'inputs/current_{name}'
    shutil.copyfile(source, game / name)
    shutil.copyfile(game / name, backup / name)
    shutil.copyfile(runtime / name, game / name)
    assert file_digest(game / name) == file_digest(runtime / name)
for name in ('SYSTEM.cpk', 'STORY.cpk'):
    shutil.copyfile(backup / name, game / name)
    assert file_digest(game / name) == file_digest(ROOT / f'inputs/current_{name}')
assert file_digest(intake['input_patch']) == intake['input_patch_sha256']
summary = dict(archive=str(destination), bytes=destination.stat().st_size, sha256=file_digest(destination), generic_zip_verification=result, independent_packaged_cpk_members=28, changed_members=changed, story_identical=True, all_packaged_required_glyphs_nonblank=True, approved_preview_identical=True, manual_copy_restore_passed=True, input_patch_unchanged=True, runtime_tested=False, status='PASS_STATIC_ONLY')
save_json(ROOT / 'release_v1_0_1.json', summary)
sidecar = destination.with_suffix('.发布记录.json')
assert not sidecar.exists(), sidecar
save_json(sidecar, summary)
record(f"字体修订版已完成并封包复验：{destination.name}，{summary['bytes']}字节，SHA256={summary['sha256']}。ZIP清单/CRC/hash、封包字体回读、28成员两处改动与隔离复制/恢复通过；原补丁未动。runtime_tested=false。")
print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
