"""Version-locked color-only revision; never replace a running game's files."""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile
from project import WORK, DURABLE, DEPS, FONTS, PATCH_SKILL, log, save, sha
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image, ImageDraw, ImageFont
from build_font_preview import glyph_mask
import preview_continuous_outline_20261205 as outline
from title_psarc import Psarc
ROOT = WORK / 'revision_ui_outline_20261205'
OUT = ROOT / 'outline_gray_v021'
DOC = DURABLE / '辞典与描边修订_20261205'
OLD_STAGE = ROOT / 'release_v020'
STAGE = ROOT / 'release_v021'
TITLE = 'PCSG01048'
APP = Path(_ptp_config.value('input_d46e9a9074'))
RELEASE = Path(_ptp_config.value('input_bbcb97e070')) / 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.1_深灰描边_待复测_20261205.zip'
BASE_RESOURCE = '0db6b8f96dbca6c782eb62f9af02c271cd9f03ad31ee18021fd198690701a84b'
OLD_HASHES = {'archive.psarc': 'fb94a580cb6f04b934d589167446e6081b35af9288bc3a81917c276d197410ee', 'Media/Managed/Assembly-CSharp.dll': 'ad62ce30b9694a9a8e011a87c2d8d7b7f114ec824760bbc2781f1b766f023424', 'Media/Modules/MonoAssembliesPSP2.suprx': '63cd8e469aabf9aab2a085a0f455ddc58f6f9d71f2e6a3bf069e60378b3ee01e'}
EBOOT = 'bc7ddd563813e973ec884209b4a140c1c5d5f521bf651cdb70e62e81df7d0c94'
COLOR = 68

def closed():
    result = subprocess.run(['powershell', '-NoProfile', '-Command', 'if (Get-Process -Name Vita3K -ErrorAction SilentlyContinue) {exit 9} else {exit 0}'], capture_output=True, check=False)
    assert result.returncode in (0, 9), result.stderr
    return result.returncode == 0

def quantize(image):
    return image.point(lambda value: min(15, (value + 8) // 17) * 17)

def bake():
    report_path = OUT / 'build_report.json'
    if report_path.exists():
        report = json.loads(report_path.read_text('utf-8'))
        assert report['status'].startswith('PASS')
        assert sha(OUT / 'Media/resources.assets') == report['resources_sha256']
        assert sha(OUT / 'archive.psarc') == report['archive_sha256']
        return report
    assert not OUT.exists(), 'Inspect partial output before resuming.'
    (OUT / 'Media').mkdir(parents=True)
    source = ROOT / 'complete_outline/Media/resources.assets'
    assert sha(source) == BASE_RESOURCE
    baseline = ROOT / 'complete_outline/archive.psarc'
    assert sha(baseline) == OLD_HASHES['archive.psarc']
    old_env = UnityPy.load(str(source))
    objects = {obj.path_id: obj for obj in old_env.objects}
    before = {pid: hashlib.sha256(obj.get_raw_data()).hexdigest() for pid, obj in objects.items()}
    font = objects[4384].read_typetree()
    old_atlas = objects[10].read().image
    source_fill = WORK / 'repair_crlf_resources_20261205/Media/resources.assets'
    assert sha(source_fill) == 'a2e0769050a96a4bf361afc792fa4a428145a217c128d2a4200509b98163d262'
    fill_env = UnityPy.load(str(source_fill))
    fill_objects = {obj.path_id: obj for obj in fill_env.objects}
    fill_font = fill_objects[4384].read_typetree()
    fill_atlas = fill_objects[10].read().image.getchannel('A')
    fill_records = {g['index']: g for g in fill_font['m_CharacterRects']}
    atlas = Image.new('RGBA', old_atlas.size)
    proof = {}
    last_log = time.monotonic()
    for index, glyph in enumerate(font['m_CharacterRects']):
        cp = glyph['index']
        mask = glyph_mask(fill_atlas, fill_records[cp])
        outline.OUTLINE = 34
        old_expected = quantize(outline.outline_rgba(mask)[0])
        current = outline.glyph_rgba(old_atlas, glyph)
        assert current.tobytes() == old_expected.tobytes(), cp
        outline.OUTLINE = COLOR
        wanted = quantize(outline.outline_rgba(mask)[0])
        assert wanted.getchannel('A').tobytes() == current.getchannel('A').tobytes(), cp
        for old_pixel, new_pixel in zip(current.getdata(), wanted.getdata()):
            assert all((new >= old for old, new in zip(old_pixel[:3], new_pixel[:3]))), cp
            if old_pixel[:3] == (255, 255, 255):
                assert new_pixel == old_pixel, cp
        assert wanted.size == current.size
        uv = glyph['uv']
        x = round(uv['x'] * atlas.width)
        y = round((1 - uv['y']) * atlas.height)
        assert not glyph['flipped']
        atlas.paste(wanted.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        proof[str(cp)] = hashlib.sha256(wanted.tobytes()).hexdigest()
        if index and index % 3000 == 0:
            print(f'Color-only glyph verification: {index}/14613', flush=True)
        if time.monotonic() - last_log >= 140:
            log(f'v0.2.1深灰描边处理{index + 1}/14613字形：原轮廓Alpha及实心白色笔画一致，仅RGB调浅；未写安装目录。')
            last_log = time.monotonic()
    texture = objects[10].read()
    old_tree = objects[10].read_typetree()
    texture.image_data = outline.encode_rgba4444(atlas)
    assert len(texture.image_data) == 33554432
    texture.save()
    target = OUT / 'Media/resources.assets'
    target.write_bytes(objects[10].assets_file.save())
    reopened = UnityPy.load(str(target))
    actual = {obj.path_id: obj for obj in reopened.objects}
    changed = sorted((pid for pid, obj in actual.items() if hashlib.sha256(obj.get_raw_data()).hexdigest() != before[pid]))
    assert set(actual) == set(objects) and changed == [10], changed
    written_tree = actual[10].read_typetree()
    assert {k: v for k, v in old_tree.items() if k != 'image data'} == {k: v for k, v in written_tree.items() if k != 'image data'}
    written_atlas = actual[10].read().image
    assert written_atlas.getchannel('A').tobytes() == old_atlas.getchannel('A').tobytes()
    for glyph in font['m_CharacterRects']:
        got = outline.glyph_rgba(written_atlas, glyph)
        assert hashlib.sha256(got.tobytes()).hexdigest() == proof[str(glyph['index'])]
    corpus = json.loads((WORK / 'script_translation_frozen.json').read_text('utf-8')) + json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    required = {ord(c) for row in corpus for c in row['target'].replace('%name%', '千寻') if c not in '\r\n\t\x00'}
    missing = sorted(required - set(map(int, proof)))
    assert len(proof) == 14613 and len(required) == 3330 and (not missing)
    preview = DOC / 'v0.2.1_深灰描边_实际字库对比.png'
    canvas = Image.new('RGB', (1260, 660), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 24)
    draw.text((24, 18), '描边微调：#222222 → #444444；1px轮廓、透明度与字形位置完全相同', font=label, fill=(35, 38, 42))
    for column, (name, image) in enumerate([('v0.2.0 近黑描边 #222222', old_atlas), ('v0.2.1 深灰描边 #444444', written_atlas)]):
        x = 24 + 625 * column
        draw.text((x, 76), name, font=label, fill=(35, 38, 42))
        for row, text in enumerate([outline.SAMPLE, outline.SENTENCE, outline.SENTENCE2]):
            rendered = outline.render(image, font['m_CharacterRects'], text, True)
            canvas.paste(rendered, (x, 120 + row * 155))
            canvas.paste(rendered.resize((rendered.width * 2, rendered.height * 2), Image.Resampling.NEAREST), (x, 165 + row * 155))
    draw.text((24, 616), '取样自写入后重新解码的实际游戏字库。CPU静态材质模拟，非游戏截图。', font=label, fill=(65, 70, 79))
    canvas.save(preview)
    members = Psarc(baseline).rebuild(OUT / 'archive.psarc', {'Media/resources.assets': target.read_bytes()})
    assert Psarc(OUT / 'archive.psarc').read('Media/resources.assets') == target.read_bytes()
    report = {'status': 'PASS_COLOR_ONLY_NATIVE_GLYPH_AND_PSARC_READBACK', 'baseline_version': '0.2.0', 'version': '0.2.1', 'resources_sha256': sha(target), 'archive_sha256': sha(OUT / 'archive.psarc'), 'changed_objects_against_v020': changed, 'all_other_resource_objects_byte_identical': True, 'font_and_material_objects_byte_identical': True, 'all_1046_crlf_script_objects_byte_identical': True, 'outline_before_rgb': [34, 34, 34], 'outline_after_rgb': [COLOR] * 3, 'radius_native_pixels': 1, 'full_atlas_alpha_byte_identical': True, 'solid_white_fill_pixels_unchanged': True, 'all_color_channels_monotonically_lighter': True, 'family_size_baseline_spacing_advances_and_wraps_unchanged': True, 'glyphs': len(proof), 'required_corpus_codepoints': len(required), 'missing_glyphs': missing, 'texture_bytes': 33554432, 'texture_format': 'RGBA4444', 'all_glyph_pixels_redecoded_and_hashed': True, 'preview': str(preview), 'psarc_members': members, 'runtime_tested': False, 'gpu_appearance_tested': False}
    save(OUT / 'glyph_pixel_hashes.json', proof)
    save(report_path, report)
    save(DOC / 'v0.2.1_深灰描边_独立回读.json', report)
    log(_ptp_config.value('text_data_2538d30a5a'))
    return report

def package(report):
    record_path = DOC / 'v0.2.1_候选封包记录.json'
    if record_path.exists():
        record = json.loads(record_path.read_text('utf-8'))
        assert sha(RELEASE) == record['sha256'] and record['status'].startswith('PASS')
        return record
    assert not STAGE.exists() and (not RELEASE.exists()), 'Inspect partial packaging first.'
    old_manifest = json.loads((OLD_STAGE / 'manifest.json').read_text('utf-8'))
    for rel, digest in OLD_HASHES.items():
        assert sha(OLD_STAGE / 'app' / TITLE / rel) == digest
    shutil.copytree(OLD_STAGE, STAGE)
    runtime = STAGE / 'app' / TITLE
    shutil.copyfile(OUT / 'archive.psarc', runtime / 'archive.psarc')
    docs = STAGE / '说明与许可'
    shutil.copyfile(OUT / 'build_report.json', docs / '完整描边字库_独立回读.json')
    shutil.copyfile(report['preview'], docs / '描边对比_实际字库静态回读.png')
    instructions = (STAGE / '使用说明.txt').read_text('utf-8').replace('v0.2.0', 'v0.2.1')
    instructions = instructions.replace(_ptp_config.value('original_text_1dd3ef4bd2'), _ptp_config.value('replacement_text_3fe177e548'))
    instructions = instructions.replace(_ptp_config.value('original_text_4543f73791'), _ptp_config.value('replacement_text_77f68f442f'))
    (STAGE / '使用说明.txt').write_text(instructions, encoding='utf-8')
    original_entries = {entry['path']: entry for entry in old_manifest['files']}
    manifest = deepcopy(old_manifest)
    manifest.update(version='0.2.1', baseline_version='0.2.0', outline_color_rgb=[COLOR] * 3, outline_radius_native_pixels=1, revision_scope='font_outline_rgb_only', runtime_tested=False, bootability_verified=False)
    manifest['files'] = []
    wanted = dict(OLD_HASHES, **{'archive.psarc': report['archive_sha256']})
    for path in sorted(STAGE.rglob('*')):
        if not path.is_file() or path.name == 'manifest.json':
            continue
        relative = path.relative_to(STAGE).as_posix()
        entry = deepcopy(original_entries[relative])
        entry.update(size=path.stat().st_size, sha256=sha(path))
        if entry.get('runtime_payload'):
            rel = path.relative_to(runtime).as_posix()
            entry['supported_previous_v020_sha256'] = OLD_HASHES[rel]
            assert entry['sha256'] == wanted[rel]
        manifest['files'].append(entry)
    save(STAGE / 'manifest.json', manifest)
    with zipfile.ZipFile(RELEASE, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(STAGE.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(STAGE).as_posix())
    spec = importlib.util.spec_from_file_location('verify_gray_zip', PATCH_SKILL / 'scripts/verify_patch_zip.py')
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    zip_proof = verifier.verify(RELEASE, 'manifest.json', [])
    readback = ROOT / 'release_v021_readback'
    assert not readback.exists()
    with zipfile.ZipFile(RELEASE) as archive:
        assert archive.testzip() is None
        assert set((n for n in archive.namelist() if n.startswith('app/'))) == set(manifest['runtime_whitelist'])
        for rel, digest in wanted.items():
            data = archive.read('app/' + TITLE + '/' + rel)
            assert hashlib.sha256(data).hexdigest() == digest
            path = readback / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    assert hashlib.sha256(Psarc(readback / 'archive.psarc').read('Media/resources.assets')).hexdigest() == report['resources_sha256']
    simulation = ROOT / 'v021_overlay_simulation'
    simulation.mkdir()
    old_archive = OLD_STAGE / 'app' / TITLE / 'archive.psarc'
    shutil.copyfile(old_archive, simulation / 'archive.psarc')
    shutil.copyfile(old_archive, simulation / 'archive.backup.psarc')
    shutil.copyfile(readback / 'archive.psarc', simulation / 'archive.psarc')
    assert sha(simulation / 'archive.psarc') == wanted['archive.psarc']
    shutil.copyfile(simulation / 'archive.backup.psarc', simulation / 'archive.psarc')
    assert sha(simulation / 'archive.psarc') == OLD_HASHES['archive.psarc']
    record = {'status': 'PASS_FINAL_ZIP_READBACK_AND_ISOLATED_ARCHIVE_OVERLAY_RESTORE', 'path': str(RELEASE), 'sha256': sha(RELEASE), 'bytes': RELEASE.stat().st_size, 'runtime_hashes': wanted, 'zip_verification': zip_proof, 'dll_and_native_module_byte_identical_to_v020': True, 'runtime_tested': False, 'game_installed': False}
    save(record_path, record)
    save(RELEASE.with_suffix('.静态核验.json'), record)
    RELEASE.with_suffix('.sha256.txt').write_text(record['sha256'] + '  ' + RELEASE.name + '\n', encoding='utf-8')
    log(f"v0.2.1正式ZIP及隔离覆盖恢复核验通过：{RELEASE.name}，SHA256 {record['sha256']}。DLL/原生模块与v0.2.0逐字节相同，仅archive.psarc描边颜色变化。")
    return record

def install(record):
    wanted = record['runtime_hashes']
    assert sha(APP / 'eboot.bin') == EBOOT
    before = {rel: sha(APP / rel) for rel in OLD_HASHES}
    assert all((before[rel] in {OLD_HASHES[rel], wanted[rel]} for rel in before)), before
    install_record = DOC / 'v0.2.1_安装记录.json'
    if install_record.exists():
        installed = json.loads(install_record.read_text('utf-8'))
        assert before == wanted and installed['after'] == wanted
        return installed
    if not closed():
        pending = dict(record, status='PATCH_READY_INSTALL_PENDING_VITA3K_EXIT', game_directory=str(APP), installed_hashes=before, game_installed=False)
        save(DOC / 'v0.2.1_待安装状态.json', pending)
        log('v0.2.1深灰描边补丁已封包并回读；Vita3K仍在运行，实际安装保持v0.2.0。退出模拟器后可运行本修订脚本续装，仅需替换archive.psarc。')
        return pending
    backup = DOC / 'v0.2.1_安装前备份' / 'archive.psarc'
    if not backup.exists():
        assert before['archive.psarc'] == OLD_HASHES['archive.psarc']
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(APP / 'archive.psarc', backup)
    assert sha(backup) == OLD_HASHES['archive.psarc']
    save(DOC / 'v0.2.1_安装检查点.json', {'before': before, 'expected_new': wanted, 'backup': str(backup)})
    assert closed()
    if sha(APP / 'archive.psarc') != wanted['archive.psarc']:
        pending = APP / 'archive.psarc.tyb_cn_v021.pending'
        if pending.exists():
            assert sha(pending) == wanted['archive.psarc']
        else:
            shutil.copyfile(ROOT / 'release_v021_readback/archive.psarc', pending)
        assert sha(pending) == wanted['archive.psarc'] and closed()
        os.replace(pending, APP / 'archive.psarc')
    after = {rel: sha(APP / rel) for rel in wanted}
    assert after == wanted and sha(APP / 'eboot.bin') == EBOOT
    baseline = json.loads((DURABLE / 'Vita3K启动排查_20261205/原生CRLF资源修复_安装独立复核.json').read_text('utf-8'))
    original = {row['path']: row['source_sha256'] for row in baseline['file_hashes']}
    files = {p.relative_to(APP).as_posix(): p for p in APP.rglob('*') if p.is_file()}
    assert set(files) == set(original)
    differences = {rel: digest for rel, path in files.items() if (digest := sha(path)) != original[rel]}
    assert differences == wanted
    installed = {'status': 'PASS_INSTALLED_V021_ARCHIVE_ONLY_READBACK_PENDING_RUNTIME', 'at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'game_directory': str(APP), 'before': before, 'after': after, 'changed_against_v020': ['archive.psarc'], 'backup': str(backup), 'installed_file_count': len(files), 'unchanged_against_source': len(files) - 3, 'game_installed': True, 'runtime_tested': False, 'bootability_verified': False, 'package': record}
    save(install_record, installed)
    save(RELEASE.with_suffix('.安装回读.json'), installed)
    log(_ptp_config.value('text_data_fb89a3cbc3'))
    return installed

def main():
    report = bake()
    record = package(report)
    result = install(record)
    save(OUT / 'current_state.json', result)
    note = f"{_ptp_config.value('text_data_b65415f759')}{RELEASE}`\n\nSHA256：`{record['sha256']}`\n\n当前状态：`{result['status']}`；实际安装：{result['game_installed']}{_ptp_config.value('text_data_0fcf641d4c')}"
    (DOC / 'v0.2.1_修订说明.md').write_text(note, encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
