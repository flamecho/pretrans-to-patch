"""Release only an exact-version delta applicator, documentation and licenses."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from script_native import W
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
DELIVERY = Path(_ptp_config.value('input_4f6f16172f'))
STEM = 'GarnetCradle_PSP_CHS_N2_v1.0_20261206'

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(name):
    return json.loads((W / 'build' / name).read_text('utf8'))

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def main():
    now = datetime.now(timezone(timedelta(hours=8))).isoformat()
    iso, installer, script = map(load, ['iso_delta_proof.json', 'installer_readback_proof.json', 'final_script_readback.json'])
    crypto, elf, layout = map(load, ['crypto_readback_proof.json', 'elf_edit_proof.json', 'layout_summary.json'])
    font = load('native_full_font_verification.json')
    bake = load('font_bake_audit.json')
    assert installer['actual_executable_full_ISO_generation']
    assert installer['output_sha256'] == iso['target_sha256']
    assert installer['source_after_sha256'] == iso['source_sha256']
    assert script['final_CPK_plaintext_sha256'] == crypto['rebuilt']['plaintext_sha256']
    assert font['font_sha256'] == bake['sha256']
    assert layout['phrase_fallback_pages'] == 0 and layout['exact_flattened_wording']
    assert elf['all_unowned_bytes_identical'] and crypto['eboot_native_container_readback_exact']
    assert all((not r['runtime_tested'] for r in (iso, installer, script, crypto, elf, layout, font)))
    root = OUT / 'release_v1.0_N2'
    root.mkdir(exist_ok=False)
    executable = root / 'GarnetCradle_PSP_CHS_N2_v1.0.exe'
    shutil.copyfile(W / 'build' / executable.name, executable)
    assert digest(executable) == installer['installer_sha256']
    fonts = Path(_ptp_config.value('input_f21f3505a7'))
    for original, filename in [(fonts / 'GenRyu_SIL_Open_Font_License_1.1.txt', '字体许可_OFL_1.1.txt'), (fonts / 'GenRyu_README.md', '源流明朝_原作者说明.md'), (W / 'db/LICENSE', '译库原附许可_CC_BY-NC-ND_4.0.txt')]:
        shutil.copyfile(original, root / filename)
    readme = f"{_ptp_config.value('text_data_3045f36fde')}{iso['source_basename']}\n大小：{iso['source_bytes']:,} 字节\nSHA-256：{iso['source_sha256']}\n\n生成的汉化 ISO：\n大小：{iso['target_bytes']:,} 字节\nSHA-256：{iso['target_sha256']}{_ptp_config.value('text_data_711b254203')}"
    (root / '使用说明.txt').write_text(readme.replace('\n', '\r\n'), encoding='utf-8-sig')
    audit = dict(title_id='ULJM05858', app_version='01.00', generated_at=now, translation=dict(groups=script['translated_groups_verified'], objects=67077, native_UI_literals=117, direct_supplement_unique_sources=225, source='User-provided 20261022 unproofread machine-translation database', complete_manual_story_proofreading=False, external_translation_API_used=False, image_text_excluded=True), typography=dict(candidate='N2-v7', family='GenRyuMin2 JP Medium', weight=500, glyphs=3281, missing_required_glyphs=0, font_sha256=bake['sha256'], approved_sample_identical=bake['approved_sample_pixels_and_dimensions_identical'], native_lookup_glyphs=font['native_lookup_keys'], native_cache_glyphs=font['native_cache_glyphs'], native_placement_glyphs=font['native_placement_glyphs'], native_palette_variants=16), scripts=script, layout=layout, executable=elf, encrypted_install_mirror=crypto, ISO=iso, installer_test=installer, runtime_tested=False, game_or_emulator_launched=False, known_limits=['Image text preserved by request', 'Gameplay/rendering not tested', 'Old original saves and mid-script snapshots not verified', 'Database declares unproofread machine translation'])
    write_json(root / '离线验证报告.json', audit)
    manifest = dict(patch=STEM, platform='PSP', title_id='ULJM05858', app_version='01.00', created_at=now, delivery='Exact-version ISO delta, original input preserved', source=dict(bytes=iso['source_bytes'], sha256=iso['source_sha256']), output=dict(bytes=iso['target_bytes'], sha256=iso['target_sha256']), executable=dict(filename=executable.name, bytes=executable.stat().st_size, sha256=digest(executable)), embedded_delta=dict(bytes=iso['delta_bytes'], sha256=iso['delta_sha256'], format='GRCXOR01/GZIP'), font=dict(family='GenRyuMin2 JP Medium', preview_approval='N2-v7', sha256=bake['sha256']), changed_game_members=iso['changed_members'], runtime_tested=False, full_game_included=False, cryptographic_keys_included=False)
    write_json(root / '发布清单.json', manifest)
    sums = ''.join((f'{digest(p)} *{p.name}\n' for p in sorted(root.iterdir())))
    (root / 'SHA256SUMS.txt').write_text(sums, encoding='utf8')
    archive = OUT / (STEM + '.zip')
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(root.iterdir()):
            z.write(p, p.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist()))
        assert set(z.namelist()) == {p.name for p in root.iterdir()}
        for p in root.iterdir():
            assert z.read(p.name) == p.read_bytes()
        for line in z.read('SHA256SUMS.txt').decode('utf8').splitlines():
            fingerprint, name = line.split(' *', 1)
            assert hashlib.sha256(z.read(name)).hexdigest() == fingerprint
        assert hashlib.sha256(z.read(executable.name)).hexdigest() == installer['installer_sha256']
    DELIVERY.mkdir(parents=True, exist_ok=True)
    release_hash = digest(archive)
    delivery = DELIVERY / archive.name
    with archive.open('rb') as src, delivery.open('xb') as dst:
        shutil.copyfileobj(src, dst)
    assert digest(delivery) == release_hash
    for directory in (OUT, DELIVERY):
        note = directory / (STEM + '_使用说明.txt')
        with note.open('xb') as f:
            f.write((root / '使用说明.txt').read_bytes())
        checksum = directory / (STEM + '.sha256.txt')
        checksum.write_text(f'{release_hash} *{archive.name}\n', encoding='utf8')
    result = dict(archive=str(archive.resolve()), delivery_archive=str(delivery), bytes=archive.stat().st_size, sha256=release_hash, package_members=sorted((p.name for p in root.iterdir())), ZIP_CRC_all_passed=True, all_packaged_hashes_verified=True, delivered_copy_verified=True, actual_installer_sha256=installer['installer_sha256'], runtime_tested=False, user_acceptance_pending=True, cleanup_performed=False)
    write_json(W / 'build/release_verification.json', result)
    write_json(OUT / (STEM + '_交付核验.json'), result)
    state_path = W / 'project_state.json'
    state = json.loads(state_path.read_text('utf8'))
    state.update(updated_at=now, phase='released_static_verified', formal_patch_built=True, release=result, remaining=['user gameplay and rendering acceptance'], runtime_tested=False, user_acceptance_pending=True, cleanup_performed=False)
    write_json(state_path, state)
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
