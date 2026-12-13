"""Avoid the runtime-failed packed-color path while freezing v0.2.1 text."""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile
from project import WORK, DURABLE, DEPS, FONTS, PATCH_SKILL, log, save, sha
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image, ImageDraw, ImageFont
from title_psarc import Psarc
from preview_continuous_outline_20261205 import glyph_rgba, render
from revise_outline_gray_v021_20261205 import closed, APP, TITLE, EBOOT
ROOT = WORK / 'revision_ui_outline_20261205'
OUT = ROOT / 'outline_rgba32_v022'
DOC = DURABLE / '辞典与描边修订_20261205'
STAGE = ROOT / 'release_v022'
PREVIOUS_STAGE = ROOT / 'release_v021'
RELEASE = Path(_ptp_config.value('input_a315bf1a40')) / 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.2_字库偏色修正_待复测_20261205.zip'
PREVIOUS_HASHES = {'archive.psarc': 'af52223238d17515e7503156f7dc037b104fa3bbf8dd944acf9b3144a0c5ed84', 'Media/Managed/Assembly-CSharp.dll': 'ad62ce30b9694a9a8e011a87c2d8d7b7f114ec824760bbc2781f1b766f023424', 'Media/Modules/MonoAssembliesPSP2.suprx': '63cd8e469aabf9aab2a085a0f455ddc58f6f9d71f2e6a3bf069e60378b3ee01e'}

def build():
    report_path = OUT / 'build_report.json'
    if report_path.exists():
        result = json.loads(report_path.read_text('utf-8'))
        assert result['status'].startswith('PASS')
        assert sha(OUT / 'archive.psarc') == result['archive_sha256']
        assert sha(OUT / 'Media/resources.assets') == result['resources_sha256']
        return result
    assert not OUT.exists(), 'Inspect partial build before retrying.'
    (OUT / 'Media').mkdir(parents=True)
    source = ROOT / 'outline_gray_v021/Media/resources.assets'
    assert sha(source) == '37bfccb451230d6850f4a860dafaa23d508c4515547dedd8b99d8620dc296682'
    source_archive = PREVIOUS_STAGE / 'app' / TITLE / 'archive.psarc'
    assert sha(source_archive) == PREVIOUS_HASHES['archive.psarc']
    environment = UnityPy.load(str(source))
    objects = {obj.path_id: obj for obj in environment.objects}
    hashes = {pid: hashlib.sha256(obj.get_raw_data()).hexdigest() for pid, obj in objects.items()}
    font = objects[4384].read_typetree()
    old_texture = objects[10].read_typetree()
    intended = objects[10].read().image.convert('RGBA')
    r, g, b, a = intended.split()
    assert r.tobytes() == g.tobytes() == b.tobytes()
    texture = objects[10].read()
    texture.m_TextureFormat = 4
    texture.image_data = intended.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    texture.m_CompleteImageSize = len(texture.image_data)
    assert len(texture.image_data) == 67108864
    assert bytes((68, 68, 68, 255)) in texture.image_data
    texture.save()
    target = OUT / 'Media/resources.assets'
    target.write_bytes(objects[10].assets_file.save())
    reopened = UnityPy.load(str(target))
    actual = {obj.path_id: obj for obj in reopened.objects}
    changed = sorted((pid for pid, obj in actual.items() if hashlib.sha256(obj.get_raw_data()).hexdigest() != hashes[pid]))
    assert set(actual) == set(objects) and changed == [10]
    new_texture = actual[10].read_typetree()
    allowed_keys = {'m_TextureFormat', 'm_CompleteImageSize', 'image data'}
    assert {k: v for k, v in old_texture.items() if k not in allowed_keys} == {k: v for k, v in new_texture.items() if k not in allowed_keys}
    decoded = actual[10].read().image
    assert decoded.mode == 'RGBA' and decoded.tobytes() == intended.tobytes()
    raw = bytes(new_texture['image data'])
    independent = Image.frombytes('RGBA', intended.size, raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    assert independent.tobytes() == intended.tobytes()
    proof = json.loads((ROOT / 'outline_gray_v021/glyph_pixel_hashes.json').read_text('utf-8'))
    assert len(proof) == len(font['m_CharacterRects']) == 14613
    for glyph in font['m_CharacterRects']:
        pixels = glyph_rgba(independent, glyph)
        assert hashlib.sha256(pixels.tobytes()).hexdigest() == proof[str(glyph['index'])]
    preview = DOC / 'v0.2.2_颜色通道检查与修正预览.png'
    canvas = Image.new('RGB', (1280, 735), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 23)
    draw.text((20, 17), '字库偏色修正候选：白色填充、#444444连续描边；字形与排版保持', font=label, fill=(35, 38, 42))
    wrong = Image.merge('RGBA', (a, b, g, r))
    samples = ['春夏秋冬花月山水天地', '喂，把腿借我枕着。啊？', '不就是膝枕，有什么好害羞的。', '……呵呵，哦。']
    for column, (caption, atlas) in enumerate([('颜色/透明度错读的解释模拟', wrong), ('修正候选：RGBA32独立通道', independent)]):
        x = 20 + column * 635
        draw.text((x, 70), caption, font=label, fill=(35, 38, 42))
        for row, text in enumerate(samples):
            picture = render(atlas, font['m_CharacterRects'], text, True)
            canvas.paste(picture, (x, 114 + row * 140))
            canvas.paste(picture.resize((picture.width * 2, picture.height * 2), Image.Resampling.NEAREST), (x, 158 + row * 140))
    draw.text((20, 697), '实际写入字库回读；左为排查模拟、右为CPU材质模拟。均不是游戏运行截图。', font=label, fill=(65, 70, 79))
    canvas.save(preview)
    members = Psarc(source_archive).rebuild(OUT / 'archive.psarc', {'Media/resources.assets': target.read_bytes()})
    assert Psarc(OUT / 'archive.psarc').read('Media/resources.assets') == target.read_bytes()
    result = {'status': 'PASS_RGBA32_RAW_CHANNEL_GLYPH_AND_PSARC_READBACK', 'version': '0.2.2', 'baseline_version': '0.2.1', 'resources_sha256': sha(target), 'archive_sha256': sha(OUT / 'archive.psarc'), 'changed_objects': changed, 'texture_format': 'RGBA32 / 4', 'source_eboot_native_format': '0x0c000000', 'texture_bytes': 67108864, 'previous_texture_bytes': 33554432, 'all_intended_rgba_pixels_identical_to_v021': True, 'all_other_resource_objects_byte_identical': True, 'glyphs': len(proof), 'required_corpus_codepoints': 3330, 'missing_glyphs': [], 'font_metrics_material_shader_all_scripts_text_and_wraps_unchanged': True, 'raw_separate_byte_reader_and_unity_decoder_agree': True, 'outline_color_rgb': [68, 68, 68], 'outline_radius_native_pixels': 1, 'preview': str(preview), 'psarc_members': members, 'runtime_tested': False, 'gpu_appearance_verified': False, 'precise_packed_format_failure_boundary_proven': False, 'limitation': 'RGBA32 bypasses the failed packed-color path; peak memory and GPU appearance need user testing. Texture allocation rises from 32MiB to 64MiB.'}
    save(report_path, result)
    save(DOC / 'v0.2.2_独立通道字库回读.json', result)
    log(_ptp_config.value('text_data_d92ce24903'))
    return result

def package(result):
    record_path = DOC / 'v0.2.2_候选封包记录.json'
    if record_path.exists():
        record = json.loads(record_path.read_text('utf-8'))
        assert sha(RELEASE) == record['sha256'] and record['status'].startswith('PASS')
        return record
    assert not RELEASE.exists() and (not STAGE.exists()), 'Inspect partial package first.'
    for rel, digest in PREVIOUS_HASHES.items():
        assert sha(PREVIOUS_STAGE / 'app' / TITLE / rel) == digest
    shutil.copytree(PREVIOUS_STAGE, STAGE)
    shutil.copyfile(OUT / 'archive.psarc', STAGE / 'app' / TITLE / 'archive.psarc')
    shutil.copyfile(OUT / 'build_report.json', STAGE / '说明与许可/完整描边字库_独立回读.json')
    shutil.copyfile(result['preview'], STAGE / '说明与许可/描边对比_实际字库静态回读.png')
    instructions = (STAGE / '使用说明.txt').read_text('utf-8').replace(_ptp_config.value('original_text_be426cbf14'), _ptp_config.value('replacement_text_1b588b8f5f'))
    instructions = instructions.replace(_ptp_config.value('original_text_5394a9c284'), _ptp_config.value('replacement_text_41d5d4740f'))
    instructions = _ptp_config.value('text_data_b66fca4a73') + instructions
    (STAGE / '使用说明.txt').write_text(instructions, encoding='utf-8')
    manifest = json.loads((PREVIOUS_STAGE / 'manifest.json').read_text('utf-8'))
    old_entries = {entry['path']: entry for entry in manifest['files']}
    manifest.update(version='0.2.2', baseline_version='0.2.1', revision_scope='packed_color_runtime_regression_bypass', font_texture_format='RGBA32', font_texture_bytes=67108864, runtime_tested=False, bootability_verified=False, gpu_appearance_verified=False)
    manifest['files'] = []
    wanted = dict(PREVIOUS_HASHES)
    wanted['archive.psarc'] = result['archive_sha256']
    for path in sorted(STAGE.rglob('*')):
        if not path.is_file() or path.name == 'manifest.json':
            continue
        relative = path.relative_to(STAGE).as_posix()
        entry = deepcopy(old_entries[relative])
        entry.update(size=path.stat().st_size, sha256=sha(path))
        if entry.get('runtime_payload'):
            rel = path.relative_to(STAGE / 'app' / TITLE).as_posix()
            assert sha(path) == wanted[rel]
            entry['supported_previous_v021_sha256'] = PREVIOUS_HASHES[rel]
        manifest['files'].append(entry)
    save(STAGE / 'manifest.json', manifest)
    with zipfile.ZipFile(RELEASE, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(STAGE.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(STAGE).as_posix())
    spec = importlib.util.spec_from_file_location('verify_v022_zip', PATCH_SKILL / 'scripts/verify_patch_zip.py')
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    zipproof = verifier.verify(RELEASE, 'manifest.json', [])
    readback = ROOT / 'release_v022_readback'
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
    assert hashlib.sha256(Psarc(readback / 'archive.psarc').read('Media/resources.assets')).hexdigest() == result['resources_sha256']
    simulation = ROOT / 'v022_overlay_simulation'
    simulation.mkdir()
    previous = PREVIOUS_STAGE / 'app' / TITLE / 'archive.psarc'
    shutil.copyfile(previous, simulation / 'backup.psarc')
    shutil.copyfile(readback / 'archive.psarc', simulation / 'archive.psarc')
    assert sha(simulation / 'archive.psarc') == wanted['archive.psarc']
    shutil.copyfile(simulation / 'backup.psarc', simulation / 'archive.psarc')
    assert sha(simulation / 'archive.psarc') == PREVIOUS_HASHES['archive.psarc']
    record = {'status': 'PASS_ZIP_PSARC_AND_ISOLATED_UPDATE_RESTORE', 'path': str(RELEASE), 'sha256': sha(RELEASE), 'bytes': RELEASE.stat().st_size, 'runtime_hashes': wanted, 'zip_verification': zipproof, 'changed_against_v021': ['archive.psarc'], 'runtime_tested': False, 'game_installed': False}
    save(record_path, record)
    save(RELEASE.with_suffix('.静态核验.json'), record)
    RELEASE.with_suffix('.sha256.txt').write_text(record['sha256'] + '  ' + RELEASE.name + '\n', encoding='utf-8')
    log(f"v0.2.2已封包并独立回读：{RELEASE.name}，SHA256 {record['sha256']}。只改变资源中的纹理存储格式，游戏DLL与原生模块沿用原已安装组合；开始检查能否安全安装。")
    return record

def install(record):
    wanted = record['runtime_hashes']
    before = {rel: sha(APP / rel) for rel in wanted}
    assert all((before[rel] in {PREVIOUS_HASHES[rel], wanted[rel]} for rel in wanted)), before
    assert sha(APP / 'eboot.bin') == EBOOT
    record_path = DOC / 'v0.2.2_安装记录.json'
    if record_path.exists():
        installed = json.loads(record_path.read_text('utf-8'))
        assert before == wanted and installed['after'] == wanted
        return installed
    if not closed():
        pending = dict(record, status='PATCH_READY_INSTALL_PENDING_VITA3K_EXIT', game_directory=str(APP))
        save(DOC / 'v0.2.2_待安装状态.json', pending)
        log('v0.2.2颜色修正候选已完成，Vita3K正在运行，未安装，须退出后续装。')
        return pending
    backup = DOC / 'v0.2.2_安装前备份/archive.psarc'
    if not backup.exists():
        assert before['archive.psarc'] == PREVIOUS_HASHES['archive.psarc']
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(APP / 'archive.psarc', backup)
    assert sha(backup) == PREVIOUS_HASHES['archive.psarc']
    save(DOC / 'v0.2.2_安装检查点.json', {'before': before, 'expected_new': wanted, 'backup': str(backup)})
    if before['archive.psarc'] != wanted['archive.psarc']:
        pending = APP / 'archive.psarc.tyb_cn_v022.pending'
        if pending.exists():
            assert sha(pending) == wanted['archive.psarc']
        else:
            shutil.copyfile(ROOT / 'release_v022_readback/archive.psarc', pending)
        assert sha(pending) == wanted['archive.psarc'] and closed()
        os.replace(pending, APP / 'archive.psarc')
    after = {rel: sha(APP / rel) for rel in wanted}
    assert after == wanted and sha(APP / 'eboot.bin') == EBOOT
    baseline = json.loads((DURABLE / 'Vita3K启动排查_20261205/原生CRLF资源修复_安装独立复核.json').read_text('utf-8'))
    original = {row['path']: row['source_sha256'] for row in baseline['file_hashes']}
    files = {path.relative_to(APP).as_posix(): path for path in APP.rglob('*') if path.is_file()}
    assert set(files) == set(original)
    differences = {rel: digest for rel, path in files.items() if (digest := sha(path)) != original[rel]}
    assert differences == wanted
    installed = {'status': 'PASS_INSTALLED_V022_READBACK_PENDING_GPU_AND_MEMORY_RETEST', 'at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'game_directory': str(APP), 'before': before, 'after': after, 'backup': str(backup), 'changed_against_v021': ['archive.psarc'], 'installed_file_count': len(files), 'unchanged_against_source': len(files) - 3, 'game_installed': True, 'runtime_tested': False, 'gpu_appearance_verified': False, 'package': record}
    save(record_path, installed)
    save(RELEASE.with_suffix('.安装回读.json'), installed)
    log(_ptp_config.value('text_data_9cc5f94d6c'))
    return installed

def main():
    result = build()
    packaged = package(result)
    state = install(packaged)
    save(OUT / 'current_state.json', state)
    note = f"{_ptp_config.value('text_data_a5d90238c7')}{RELEASE}`\n\nSHA256：`{packaged['sha256']}`\n\n状态：`{state['status']}`，已安装：{state['game_installed']}。\n\n旧版ZIP与每次安装前备份均保留，无清理或回滚译文。\n"
    (DOC / 'v0.2.2_修订说明.md').write_text(note, encoding='utf-8')
    print(json.dumps(state, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
