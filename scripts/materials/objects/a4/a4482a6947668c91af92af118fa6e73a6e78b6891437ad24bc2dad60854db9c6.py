"""Pad the existing approved font atlases without changing a single glyph pixel."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
import json
from pathlib import Path
import shutil
import struct
import sys
import zipfile
TASK = Path(__file__).resolve().parent
ROOT = TASK.parent
PREVIOUS = ROOT / _ptp_config.value('input_a65b8cef32')
OUTPUT = Path(_ptp_config.value('input_b7100f24ba'))
REPORT = ROOT / '解析报告/Yamiiro_NS_20261205'
TITLE = '010024F024250000'
BUILD = '9064D95DF5CFAA6F5D38C1C09BF6E369A57DF74D000000000000000000000000'
SOURCE = PREVIOUS / 'repair_black_screen_20261205/final_zip_readback_v1_1_1_notice_fix' / f'atmosphere/contents/{TITLE}/romfs'
STAGE = TASK / 'diagnostic_C_stage'
ROMFS = STAGE / f'atmosphere/contents/{TITLE}/romfs'
IPS_NAME = f'atmosphere/exefs_patches/Yamiiro_diagC_alignedFonts/{BUILD}.ips'
DEST = OUTPUT / '[NS-JP]闇色の魔珠_黑屏对照C_新字体存储对齐_20261206.zip'
sys.path[:0] = [str(PREVIOUS), str(PREVIOUS / 'pydeps'), str(ROOT / 'tools'), str(TASK)]
import yamiiro_cz_font as cz
from yamiiro_repack_proof import repack
from verify_release import verify_scripts, verify_fonts, verify_layout
from build_script_only_diagnostic import file_sha, sha, write_json, load_module, progress, SKILL
from prove_native_texture_stride import native_stride

def member(blob, name):
    directory = cz.pak(blob)
    position, size = directory['entries'][directory['names'].index(name)]
    return blob[position:position + size]

def align_atlas(data):
    prefix, image, old_chunks = cz.read_cz(data)
    old_width, old_height = image.size
    width, height = (old_width + 63 & ~63, old_height + 1 & ~1)
    assert native_stride(width) == width
    if (width, height) == image.size:
        return (data, {'changed': False, 'before_dimensions': list(image.size), 'after_dimensions': list(image.size), 'chunks': len(old_chunks), 'pixels_preserved': True, 'native_stride': width})
    padded = cz.Image.new('L', (width, height), 0)
    padded.paste(image, (0, 0))
    assert prefix[-1021] == 0
    assert padded.crop((0, 0, old_width, old_height)).tobytes() == image.tobytes()
    assert not padded.crop((old_width, 0, width, height)).getbbox()
    assert not padded.crop((0, old_height, width, height)).getbbox()
    assert (width * height + 219999) // 220000 <= 256
    encoded = cz.write_cz(prefix, padded, [width * height])
    actual_prefix, actual, chunks = cz.read_cz(encoded)
    assert actual.tobytes() == padded.tobytes()
    assert actual.crop((0, 0, old_width, old_height)).tobytes() == image.tobytes()
    expected_prefix = bytearray(prefix)
    struct.pack_into('<HH', expected_prefix, 8, width, height)
    assert actual_prefix == expected_prefix
    assert len(chunks) <= 256 and max(chunks) <= 220000
    table = struct.unpack_from('<I', encoded, 4)[0] + 1024
    count = struct.unpack_from('<I', encoded, table)[0]
    payload_start = table + 4 + count * 8
    block_sizes = list(struct.iter_unpack('<II', encoded[table + 4:payload_start]))
    choice = max(range(count), key=lambda index: block_sizes[index][0])
    packed_start = payload_start + sum((row[0] for row in block_sizes[:choice]))
    decoded_start = sum((row[1] for row in block_sizes[:choice]))
    packed_size, decoded_size = block_sizes[choice]
    assert cz.read_lzw(encoded[packed_start:packed_start + packed_size], decoded_size) == actual.tobytes()[decoded_start:decoded_start + decoded_size]
    return (encoded, {'changed': True, 'before_dimensions': [old_width, old_height], 'after_dimensions': [width, height], 'old_chunks': len(old_chunks), 'chunks': len(chunks), 'max_decoded_chunk': max(chunks), 'original_pixels_sha256': sha(image.tobytes()), 'preserved_region_sha256': sha(actual.crop((0, 0, old_width, old_height)).tobytes()), 'padded_pixels_sha256': sha(actual.tobytes()), 'pixels_preserved': True, 'padding_is_transparent': True, 'native_stride': native_stride(width), 'independent_block_decoder': True})

def main():
    assert not STAGE.exists() and (not DEST.exists())
    feedback = json.loads((TASK / 'diagnostic_B_user_feedback.json').read_text('utf-8'))
    assert feedback['title_menu_reached'] and feedback['first_scenario_reached']
    stride_proof = json.loads((TASK / 'native_texture_stride_proof.json').read_text('utf-8'))
    assert stride_proof['v1_1_1_mismatches'] == 45 and stride_proof['old_mismatches'] == 0
    cz.load_codec(PREVIOUS / 'cz2_codec.dll')
    (ROMFS / 'font_switch_1920').mkdir(parents=True)
    for filename in ('SCRIPT.PAK', 'PARAM.PAK'):
        shutil.copyfile(SOURCE / filename, ROMFS / filename)
        assert file_sha(ROMFS / filename) == file_sha(TASK / 'diagnostic_A_readback' / f'atmosphere/contents/{TITLE}/romfs' / filename)
    shutil.copyfile(SOURCE / 'font_switch_1920/FONT__INFO.PAK', ROMFS / 'font_switch_1920/FONT__INFO.PAK')
    b_record = json.loads((TASK / 'diagnostic_B_release_record.json').read_text('utf-8'))
    ips = Path(b_record['ips_path']).read_bytes()
    assert sha(ips) == b_record['ips_sha256']
    (STAGE / IPS_NAME).parent.mkdir(parents=True)
    (STAGE / IPS_NAME).write_bytes(ips)
    progress('B获用户确认可启动；原生ARM64路径证实新字体45张图集的行跨度与紧密存储不匹配。开始仅加右侧/底部透明边缘，保留所有字形像素与元数据。')
    atlas_proof = {}
    for path in sorted((SOURCE / 'font_switch_1920').glob('FONT_*.PAK')):
        if path.name == 'FONT__INFO.PAK':
            continue
        raw = path.read_bytes()
        directory = cz.pak(raw)
        replacements = {}
        for name in directory['names']:
            output, detail = align_atlas(member(raw, name))
            if detail['changed']:
                replacements[name] = output
            atlas_proof[f'{path.name}/{name}'] = detail
            print('ATLAS', path.name, name, detail['before_dimensions'], '->', detail['after_dimensions'], 'chunks', detail['chunks'], flush=True)
        rebuilt = repack(raw, replacements)
        target = ROMFS / 'font_switch_1920' / path.name
        target.write_bytes(rebuilt)
        for name in directory['names']:
            assert member(rebuilt, name) == replacements.get(name, member(raw, name))
        write_json(TASK / 'diagnostic_C_atlas_progress.json', atlas_proof)
        progress(f'对照C已完成{path.name}：仅补透明边缘，逐像素和独立压缩块解码一致。')
    assert len(atlas_proof) == 65
    assert sum((row['changed'] for row in atlas_proof.values())) == 45
    assert max((row['chunks'] for row in atlas_proof.values())) <= 256
    assert file_sha(ROMFS / 'font_switch_1920/FONT__INFO.PAK') == file_sha(SOURCE / 'font_switch_1920/FONT__INFO.PAK')
    required = set((PREVIOUS / 'final_required_chars.txt').read_text('utf-8'))
    rows, scripts = verify_scripts(ROMFS)
    geometry, fonts = verify_fonts(ROMFS, required)
    layout = verify_layout(rows, geometry)
    proof = {'purpose': 'diagnostic_C_change_only_font_storage_alignment_relative_to_failed_no_sampler_combination', 'runtime_tested': False, 'all_original_font_pixels_and_metadata_preserved': True, 'script_and_param_identical_to_user_working_B': True, 'ips_identical_to_user_working_B': True, 'ips_sha256': sha(ips), 'font_info_sha256': file_sha(ROMFS / 'font_switch_1920/FONT__INFO.PAK'), 'atlas_count': 65, 'changed_atlases': 45, 'maximum_chunks': max((row['chunks'] for row in atlas_proof.values())), 'width_alignment': 64, 'height_alignment': 2, 'native_stride_mismatches_after': 0, 'atlases': atlas_proof, 'scripts': scripts, 'fonts': fonts, 'layout': layout, 'known_limitations': ['采样钩子仍关闭，本次先确认启动；新字体可能出现竖向裁切，不能据此验收排版']}
    write_json(TASK / 'diagnostic_C_source_proof.json', proof)
    write_json(STAGE / '静态对照证据.json', proof)
    shutil.copyfile(TASK / 'native_texture_stride_proof.json', STAGE / '原生行跨度证据.json')
    license_source = PREVIOUS / 'repair_black_screen_20261205/release_stage_v1_1_1/说明与许可'
    shutil.copytree(license_source, STAGE / '说明与许可')
    readme = _ptp_config.value('text_data_ca9ead117e')
    (STAGE / '先读我_对照C说明.txt').write_text(readme, encoding='utf-8')
    payloads = [{'path': path.relative_to(STAGE).as_posix(), 'size': path.stat().st_size, 'sha256': file_sha(path)} for path in sorted((STAGE / 'atmosphere').rglob('*')) if path.is_file()]
    assert len(payloads) == 9
    write_json(STAGE / 'patch_manifest.json', {'game': '闇色の魔珠', 'purpose': proof['purpose'], 'title_id': TITLE, 'build_id': BUILD, 'runtime_tested': False, 'status': 'diagnostic_only_runtime_pending', 'payloads': payloads})
    files = sorted((path for path in STAGE.rglob('*') if path.is_file()))
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{file_sha(path)}  {path.relative_to(STAGE).as_posix()}\n' for path in files)), encoding='utf-8')
    progress('对照C的65图集及100个批准样张逐像素核验完成，脚本和排版静态回读通过；开始完整打包。')
    with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((path for path in STAGE.rglob('*') if path.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    generic = load_module('generic_zip_verifier_C', SKILL / 'scripts/verify_patch_zip.py')
    generic_result = generic.verify(str(DEST), 'patch_manifest.json', ['atmosphere/'])
    switch = load_module('switch_zip_verifier_C', SKILL / 'scripts/verify_switch_patch_zip.py')
    switch_result = switch.verify(str(DEST), 'SHA256SUMS.txt', [''])
    with zipfile.ZipFile(DEST) as archive:
        for filename in [f'FONT_{face}.PAK' for face in ('GOTHIC1', 'GOTHIC2', 'GOTHIC3', 'MINCHO', 'MODERN')]:
            packed = archive.read(f'atmosphere/contents/{TITLE}/romfs/font_switch_1920/{filename}')
            source = (SOURCE / 'font_switch_1920' / filename).read_bytes()
            directory = cz.pak(packed)
            for name in directory['names']:
                data = member(packed, name)
                detail = atlas_proof[f'{filename}/{name}']
                prefix, image, chunks = cz.read_cz(data)
                assert list(image.size) == detail['after_dimensions']
                assert native_stride(image.width) == image.width and image.height % 2 == 0
                assert len(chunks) <= 256 and max(chunks) <= 220000
                if detail['changed']:
                    _, original_image, _ = cz.read_cz(member(source, name))
                    assert image.crop((0, 0, original_image.width, original_image.height)).tobytes() == original_image.tobytes()
                else:
                    assert data == member(source, name)
        assert archive.read(IPS_NAME) == ips
        for filename in ('SCRIPT.PAK', 'PARAM.PAK', 'font_switch_1920/FONT__INFO.PAK'):
            assert archive.read(f'atmosphere/contents/{TITLE}/romfs/{filename}') == (SOURCE / filename).read_bytes()
    record = {'path': str(DEST), 'bytes': DEST.stat().st_size, 'sha256': file_sha(DEST), 'runtime_tested': False, 'changed_atlases': 45, 'maximum_chunks': proof['maximum_chunks'], 'approved_samples_exact': fonts['approved_samples_exact'], 'generic_zip_verifier': generic_result, 'switch_zip_verifier': switch_result, 'packaged_font_regions_match_all_source_pixels': True}
    write_json(TASK / 'diagnostic_C_release_record.json', record)
    with (OUTPUT / (DEST.name + '.sha256.txt')).open('x', encoding='utf-8') as target:
        target.write(f"{record['sha256']}  {DEST.name}\n")
    (REPORT / '黑屏对照C_交付记录_20261206.md').write_text(f"{_ptp_config.value('text_data_89af69bc90')}{proof['maximum_chunks']}。{fonts['approved_samples_exact']}个已批准样张、{fonts['native_glyph_checks']}项字形核验、脚本、控制流和排版静态检查通过。最终ZIP逐图解码核对原像素区域一致，清单/CRC/哈希通过。\n\nZIP：`{DEST}`\n\nSHA-256：`{record['sha256']}{_ptp_config.value('text_data_327669acec')}{TASK / 'native_texture_stride_proof.json'}`\n\n字图像素/字体/排版证据：`{TASK / 'diagnostic_C_source_proof.json'}`\n", encoding='utf-8')
    with (REPORT / '黑屏修复台账.md').open('a', encoding='utf-8') as target:
        target.write(f"\n- 2026-12-06：对照C已打包，原生行跨度不匹配已由ARM64路径证明；只补空白边缘并保持原字体像素与INFO，运行待确认。SHA-256：`{record['sha256']}`。\n")
    progress(f"完整对照C最终ZIP回读通过：45张补透明边，全部原字形像素保留；SHA-256={record['sha256']}。运行待确认。")
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
