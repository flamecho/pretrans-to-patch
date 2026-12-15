"""Independently verify preview byte records and record the font-approval gate."""
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import sys
import struct
import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timezone, timedelta
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from PIL import Image
from yamiiro_cz_font import read_lzw
PREVIEW = WORK / 'font_preview_v2'
SHARED = WORK.parent / 'resources/fonts'
REPORT = WORK.parent / '解析报告/Yamiiro_NS_20261205'
DEST = REPORT / '字体预览_v2'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_native_sample(row):
    size = row['size']
    raw = Path(row['sample_path']).read_bytes()
    assert sha(raw) == row['sample_sha256'] and raw[:4] == b'CZ2\x00'
    header = struct.unpack_from('<I', raw, 4)[0]
    width, height, depth = struct.unpack_from('<HHB', raw, 8)
    assert depth == 8
    prefix = header + 1024
    count = struct.unpack_from('<I', raw, prefix)[0]
    cursor = prefix + 4 + count * 8
    decoded = bytearray()
    for packed, expected in struct.iter_unpack('<II', raw[prefix + 4:cursor]):
        decoded.extend(read_lzw(raw[cursor:cursor + packed], expected))
        cursor += packed
    assert cursor == len(raw) and len(decoded) == width * height
    info_raw = (PREVIEW / f'native_samples/info{size}').read_bytes()
    nominal, cell, columns, glyphs = struct.unpack_from('<4H', info_raw)
    assert (nominal, cell, columns) == (size, size + 1, 100)
    assert len(info_raw) == 8 + glyphs * 3 + 4 * 65536
    assert sha(info_raw) == row['source_info_sha256']
    palette = [raw[header + c * 4 + 3] for c in range(256)]
    assert palette == row['palette_alpha']
    image = Image.frombytes('L', (width, height), bytes(decoded))
    pen = 0
    expected_run = Image.new('L', (size * 10, size + 2))
    for record in row['candidate_records']:
        code = ord(record['char'])
        index = struct.unpack_from('<H', info_raw, 8 + glyphs * 3 + code * 2)[0]
        draw = list(info_raw[8 + index * 3:11 + index * 3])
        assert draw == record['draw'] == [0, size, 0]
        assert index == record['index'] and record['pen'] == [pen, 0]
        x, y = (index % columns * cell, index // columns * cell)
        full_tile = image.crop((x, y, x + cell, y + cell))
        assert sha(full_tile.tobytes()) == record['full_tile_sha256']
        mask = image.crop((x + 1, y + 1, x + 1 + size, y + 1 + size)).point(palette)
        assert mask.getbbox() and sha(mask.tobytes()) == record['alpha_sha256']
        expected_run.paste(mask, (pen, 0))
        pen += size
    saved = Image.open(PREVIEW / f"native_samples/{row['face']}/candidate_{size}_alpha.png")
    assert saved.size == expected_run.size and saved.tobytes() == expected_run.tobytes()
    return {'face': row['face'], 'size': size, 'glyphs': len(row['candidate_records']), 'independent_decoder': 'Python LZW versus native compiled encoder/decoder', 'sample_sha256': sha(raw), 'decoded_bytes': len(decoded)}

def verify_font_sources():
    rows = []
    for key, path, license_path in (('source_han_sans_light_2005R', SHARED / 'source-han-sans/SourceHanSansSC-Light.otf', SHARED / 'source-han-sans/LICENSE.txt'), ('source_han_serif_regular_2003R', SHARED / 'source-han-serif/SourceHanSerifSC-Regular.otf', SHARED / 'source-han-serif/LICENSE.txt')):
        metadata = json.loads((WORK / f'font_research/{key}.json').read_text('utf-8'))
        data = path.read_bytes()
        git_blob = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\x00' + data).hexdigest()
        assert metadata['sha'] == git_blob and metadata['size'] == len(data)
        assert license_path.is_file()
        rows.append({'font': str(path), 'sha256': sha(data), 'official_git_blob': git_blob, 'source_url': metadata['html_url'], 'license': str(license_path), 'license_sha256': sha(license_path.read_bytes()), 'verification': 'official Git blob match'})
    cache = SHARED / 'TYB_MAIN_ChillRound_official_20261204/ChillRoundF_v3.200.zip'
    release = json.loads((WORK / 'font_research/chill_round_release_3200.json').read_text('utf-8'))
    asset, = [a for a in release['assets'] if a['name'] == cache.name]
    assert cache.stat().st_size == asset['size']
    with zipfile.ZipFile(cache) as archive:
        assert archive.testzip() is None
        for name in ('ChillRoundFRegular.otf', 'ChillRoundFBold.otf'):
            member, = [n for n in archive.namelist() if n.endswith('/' + name) and (not n.startswith('__MACOSX/'))]
            path = SHARED / 'chill-round-v3.200' / name
            data = path.read_bytes()
            assert data == archive.read(member)
            license_path = path.with_name('LICENSE.txt')
            lic_member, = [n for n in archive.namelist() if n.endswith('/LICENSE.txt') and (not n.startswith('__MACOSX/'))]
            assert license_path.read_bytes() == archive.read(lic_member)
            rows.append({'font': str(path), 'sha256': sha(data), 'source_url': asset['browser_download_url'], 'archive_sha256': sha(cache.read_bytes()), 'license': str(license_path), 'license_sha256': sha(license_path.read_bytes()), 'verification': 'official release metadata and cached download member equality; no published digest supplied'})
    return rows
if __name__ == '__main__':
    manifest = json.loads((PREVIEW / 'font_preview_manifest.json').read_text('utf-8'))
    proof = [verify_native_sample(row) for row in manifest['native_samples']]
    sources = verify_font_sources()
    coverage = json.loads((WORK / 'text_audit/font_coverage_preflight.json').read_text('utf-8'))
    for key in ('Sans-Light', 'Round-Regular', 'Round-Bold', 'Serif-Regular'):
        assert coverage['fonts'][key]['planned_corpus_missing'] == ''
    verification = {'status': 'font_preview_ready_for_user_approval', 'runtime_tested': False, 'font_approval_pending': True, 'patch_built': False, 'sample_count': 10, 'faces': 5, 'nominal_sizes': [24, 48], 'verified_native_glyph_records': sum((row['glyphs'] for row in proof)), 'normal_characters_in_preflight': coverage['planned_corpus_chars'], 'full_final_corpus_and_written_font_verification_pending': True, 'native_samples': proof, 'font_sources': sources}
    (PREVIEW / 'preview_verification.json').write_text(json.dumps(verification, ensure_ascii=False, indent=2), encoding='utf-8')
    shared_record = SHARED / 'Yamiiro_NS_candidates_20261205/拟用字体来源.json'
    shared_record.write_text(json.dumps({'selected_existing_shared_fonts': sources, 'downloaded_halfround_not_selected': 'ChillRoundM.ttf; lacks existing U+2015 and U+FF5E symbols', 'font_approval_pending': True}, ensure_ascii=False, indent=2), encoding='utf-8')
    REPORT.mkdir(exist_ok=True)
    assert not DEST.exists(), 'Do not overwrite a published preview revision'
    shutil.copytree(PREVIEW, DEST)
    for filename, source in (('source_identity.json', WORK / 'source_identity.json'), ('intake.json', WORK / 'intake.json'), ('font_coverage_preflight.json', WORK / 'text_audit/font_coverage_preflight.json'), ('planned_text_corrections.json', WORK / 'text_audit/planned_text_corrections.json'), ('native_strings_intake.json', WORK / 'text_audit/native_strings.json'), ('font_consumer_refs.txt', WORK / 'font_consumer_refs.txt'), ('font_info_load_disasm.txt', WORK / 'font_info_load_disasm.txt'), ('font_object_disasm.txt', WORK / 'font_object_disasm.txt'), ('translation_audit.json', WORK / 'translation_audit.json')):
        shutil.copy2(source, REPORT / filename)
    shutil.copytree(WORK / 'font_research', REPORT / 'font_research', dirs_exist_ok=True)
    assert all((sha(source.read_bytes()) == sha((DEST / source.relative_to(PREVIEW)).read_bytes()) for source in PREVIEW.rglob('*') if source.is_file()))
    intake = json.loads((WORK / 'intake.json').read_text('utf-8'))
    baseline = Path(intake['baseline_zip'])
    assert sha(baseline.read_bytes()) == intake['baseline_zip_sha256']
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S +08:00')
    report = f"# 闇色の魔珠 NS 字体预览与补译检查点\n\n时间：{stamp}。状态：等待用户确认字体预览，尚未制作新补丁，未启动游戏。\n\n## 输入和既有成品\n\n- 原版 Title ID：010024F024250000；Build ID：9064D95DF5CFAA6F5D38C1C09BF6E369A57DF74D000000000000000000000000。\n- 原版 main NSO SHA-256：0a3bf8414401fc2799797f2a5d643b26d9a62d19e00ecc916d33b90747d10b1a。\n- 既有补丁：`{intake['baseline_zip']}`。\n- 既有补丁 SHA-256：`{intake['baseline_zip_sha256']}{_ptp_config.value('input_5bd4858b97')}{SHARED}{_ptp_config.value('text_data_fd7fdb4a47')}"
    (REPORT / '阶段报告_字体待确认.md').write_text(report, encoding='utf-8')
    progress = f"\n- {stamp}{_ptp_config.value('text_data_53e280c4d7')}"
    for path in (WORK / '进度.md', Path(_ptp_config.value('input_4de2b759e5'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(progress)
    print(json.dumps({'status': verification['status'], 'report': str(REPORT), 'preview': str(DEST), 'verified_glyph_records': verification['verified_native_glyph_records'], 'normal_characters_in_preflight': coverage['planned_corpus_chars']}, ensure_ascii=False, indent=2))
