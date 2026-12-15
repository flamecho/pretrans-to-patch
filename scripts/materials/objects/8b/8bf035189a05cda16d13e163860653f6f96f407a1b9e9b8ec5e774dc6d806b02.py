"""Append only missing B glyphs; preserve all old pixels and CZ2 partitions."""
import _ptp_source_config_943f422ec3 as _ptp_config
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import sys
import zipfile
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
PREVIOUS = ROOT / _ptp_config.value('input_6498a7b878')
DIAG = ROOT / _ptp_config.value('input_dee9241d41')
REPORT = ROOT / '解析报告/Yamiiro_NS_20261205'
SKILL = Path(_ptp_config.value('input_d9565ccfde'))
TITLE = '010024F024250000'
BUILD = '9064D95DF5CFAA6F5D38C1C09BF6E369A57DF74D000000000000000000000000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
IPS_MEMBER = f'atmosphere/exefs_patches/Yamiiro_B_glyphfill/{BUILD}.ips'
BASE = DIAG / 'diagnostic_A_readback' / PREFIX
B_IPS = DIAG / 'diagnostic_B_stage/atmosphere/exefs_patches/Yamiiro_diagB_nativeOnly' / (BUILD + '.ips')
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
STAGE = WORK / 'release_stage'
ROMFS = STAGE / PREFIX
ZIP_PATH = Path(_ptp_config.value('input_c25689e8e2')) / '[NS-JP]闇色の魔珠_B版补译与旧字体补字_20261206.zip'
FACES = ('GOTHIC1', 'GOTHIC2', 'GOTHIC3', 'MINCHO', 'MODERN')
SAMPLE = '春夏秋冬绮－宋憩杆月'
sys.path[:0] = [str(PREVIOUS / 'pydeps'), str(ROOT / 'tools'), str(PREVIOUS)]
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from audit_yamiiro import pak
import yamiiro_cz_font as cz
from yamiiro_repack_proof import repack
from verify_release import verify_scripts

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    entry = f'\n- {stamp} NS《闇色の魔珠》B旧字体补字：{message}\n'
    for path in (WORK / '进度.md', Path(_ptp_config.value('input_5e1ed7fbb2'))):
        with path.open('a', encoding='utf-8') as target:
            target.write(entry)
    print(message, flush=True)

def members(raw):
    layout = pak(raw)
    return {name: raw[p:p + n] for name, (p, n) in zip(layout['names'], layout['entries'])}

def chunk_table(raw):
    table = struct.unpack_from('<I', raw, 4)[0] + 1024
    count = struct.unpack_from('<I', raw, table)[0]
    at = table + 4 + count * 8
    entries = []
    for packed, decoded in struct.iter_unpack('<II', raw[table + 4:at]):
        entries.append((raw[at:at + packed], decoded))
        at += packed
    assert at == len(raw) and 0 < count <= 256
    return (raw[:table], entries)

def encode_changed_chunks(raw, pixels):
    prefix, entries = chunk_table(raw)
    before = cz.read_cz(raw)[1].tobytes()
    assert len(pixels) == len(before)
    packed = []
    changed = []
    position = 0
    for index, (original, count) in enumerate(entries):
        segment = pixels[position:position + count]
        if segment == before[position:position + count]:
            output = original
        else:
            assert count <= 220000
            output = cz.write_lzw(segment)
            assert cz.read_lzw(output, count) == segment
            changed.append(index)
        packed.append((output, count))
        position += count
    assert position == len(pixels)
    result = prefix + struct.pack('<I', len(packed)) + b''.join((struct.pack('<II', len(blob), count) for blob, count in packed)) + b''.join((blob for blob, _ in packed))
    assert cz.read_cz(result)[1].tobytes() == pixels
    assert cz.read_cz(result)[2] == [count for _, count in entries]
    assert result[:len(prefix)] == raw[:len(prefix)]
    return (result, changed)

def quantizer(prefix):
    alpha = list(prefix[-1021::4])
    assert len(alpha) == 256 and alpha == sorted(alpha) and (alpha[0] == 0) and (alpha[-1] == 255)
    lut = []
    for value in range(256):
        right = min(bisect_left(alpha, value), 255)
        left = max(0, right - 1)
        lut.append(left if value - alpha[left] < alpha[right] - value else right)
    return (lut, alpha)

def add_info_glyphs(source, required):
    nominal, cell, count, shape, draw, lookup, metrics = cz.read_info(source)
    assert shape == 8 and cell == nominal + 1
    additions = sorted((c for c in required if not c.isspace() and lookup[ord(c)] == 0))
    assert set(additions) == (set('宋憩杆绮－') if nominal in (37, 38, 56) else set('绮－'))
    assert count + len(additions) < 32768
    new_draw, new_lookup, new_metrics = (bytearray(draw), list(lookup), bytearray(metrics))
    font = cz.load_font(FONT, nominal)
    records = []
    for index, char in enumerate(additions, count):
        tile, record, advance = cz.glyph(font, char, cell)
        x, top, right, bottom = font.getbbox(char, anchor='ls')
        assert right - x <= cell and bottom - top <= cell
        assert advance == nominal, (nominal, char, advance)
        new_lookup[ord(char)] = index
        new_draw.extend(record)
        new_metrics[ord(char) * 2 + 1] = advance
        records.append({'char': char, 'codepoint': f'U+{ord(char):04X}', 'index': index, 'draw': list(record), 'advance': advance, 'alpha_sha256': sha(tile.tobytes())})
    header = bytearray(source[:shape])
    struct.pack_into('<H', header, shape - 2, count + len(additions))
    result = bytes(header) + bytes(new_draw) + struct.pack('<65536H', *new_lookup) + bytes(new_metrics)
    assert new_draw[:len(draw)] == draw
    assert [i for i, (a, b) in enumerate(zip(lookup, new_lookup)) if a != b] == sorted(map(ord, additions))
    assert all((new_lookup[ord(c)] for c in required if not c.isspace()))
    return (result, {'nominal': nominal, 'cell': cell, 'old_count': count, 'new_count': count + len(additions), 'added_characters': ''.join(additions), 'records': records, 'existing_draw_and_lookup_preserved': True})

def verify_pair(before_info, after_info, before_atlas, after_atlas, required):
    size, cell, count, shape, draw, lookup, metrics = cz.read_info(before_info)
    size2, cell2, count2, shape2, draw2, lookup2, metrics2 = cz.read_info(after_info)
    assert (size, cell, shape) == (size2, cell2, shape2)
    assert draw2[:len(draw)] == draw
    old_prefix, old_image, old_chunks = cz.read_cz(before_atlas)
    new_prefix, new_image, new_chunks = cz.read_cz(after_atlas)
    assert old_prefix == new_prefix and old_image.size == new_image.size and (old_chunks == new_chunks)
    assert old_image.width % 64 == 0 and old_image.height % 2 == 0
    assert len(new_chunks) <= 256
    additions = [c for c in required if not c.isspace() and (not lookup[ord(c)])]
    assert count2 - count == len(additions)
    erased = new_image.copy()
    lut, alpha = quantizer(new_prefix)
    for index in range(65536):
        if chr(index) not in additions:
            assert lookup[index] == lookup2[index]
            assert metrics[index * 2:index * 2 + 2] == metrics2[index * 2:index * 2 + 2]
        else:
            assert metrics[index * 2] == metrics2[index * 2]
    for char in additions:
        index = lookup2[ord(char)]
        assert count <= index < count2
        x, y = (index % 100 * cell, index // 100 * cell)
        assert x + cell <= new_image.width and y + cell <= new_image.height
        assert old_image.crop((x, y, x + cell, y + cell)).getbbox() is None
        expected_tile, expected_draw, _ = cz.glyph(cz.load_font(FONT, size), char, cell)
        assert new_image.crop((x, y, x + cell, y + cell)).tobytes() == expected_tile.point(lut).tobytes()
        assert draw2[index * 3:index * 3 + 3] == expected_draw
        native_sample = new_image.crop((x + 1, y + 1, x + 1 + size, y + 1 + size)).point(alpha)
        assert native_sample.getbbox() is not None, (size, char)
        erased.paste(0, (x, y, x + cell, y + cell))
    assert erased.tobytes() == old_image.tobytes(), (size, 'Existing pixels changed')
    before_prefix, before_blocks = chunk_table(before_atlas)
    after_prefix, after_blocks = chunk_table(after_atlas)
    assert before_prefix == after_prefix
    assert [n for _, n in before_blocks] == [n for _, n in after_blocks]
    changed_blocks = []
    offset = 0
    pixels = new_image.tobytes()
    for index, ((a, n), (b, _)) in enumerate(zip(before_blocks, after_blocks)):
        if a != b:
            assert cz.read_lzw(b, n) == pixels[offset:offset + n]
            changed_blocks.append(index)
        offset += n
    assert changed_blocks
    return {'size': size, 'dimensions': list(new_image.size), 'chunks': len(new_chunks), 'changed_compressed_blocks': changed_blocks, 'unchanged_blocks_byte_identical': True, 'all_existing_glyph_pixels_preserved': True, 'native_added_samples_nonblank': True, 'required_lookup_count': sum((not c.isspace() for c in required)), 'missing_required': ''}

def sample_image(info, atlas, chars):
    size, cell, count, shape, draw, lookup, metrics = cz.read_info(info)
    prefix, image, _ = cz.read_cz(atlas)
    alpha = list(prefix[-1021::4])
    result = Image.new('L', (sum((draw[lookup[ord(c)] * 3 + 1] or size for c in chars)) + 8, size * 2 + 6))
    pen = 4
    for char in chars:
        index = lookup[ord(char)]
        dx, advance, dy = draw[index * 3:index * 3 + 3]
        dx = dx if dx < 128 else dx - 256
        x, y = (index % 100 * cell + 1, index // 100 * cell + 1)
        tile = image.crop((x, y, x + advance, y + size)).point(alpha)
        result.paste(tile, (pen + dx, dy))
        pen += advance
    return result.crop((0, 0, result.width, max(size + 8, result.getbbox()[3] + 4)))

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded

def verify_romfs(root, required):
    old_infos = members((BASE / 'font_switch_1920/FONT__INFO.PAK').read_bytes())
    new_infos = members((root / 'font_switch_1920/FONT__INFO.PAK').read_bytes())
    assert old_infos.keys() == new_infos.keys()
    results = {}
    for face in FACES:
        filename = f'FONT_{face}.PAK'
        before = members((BASE / 'font_switch_1920' / filename).read_bytes())
        after = members((root / 'font_switch_1920' / filename).read_bytes())
        assert before.keys() == after.keys()
        for info_name in old_infos:
            size = int(info_name.removeprefix('info'))
            name = next((n for n in before if n.endswith(str(size))))
            results[f'{filename}/{name}'] = verify_pair(old_infos[info_name], new_infos[info_name], before[name], after[name], required)
        progress(f'{face}的13档补字已回读；旧像素、图集尺寸和分块数量保持一致。')
    assert len(results) == 65
    return results

def main():
    assert not STAGE.exists() and (not ZIP_PATH.exists())
    cz.load_codec(PREVIOUS / 'cz2_codec.dll')
    required = set((PREVIOUS / 'final_required_chars.txt').read_text('utf-8'))
    preflight = json.loads((WORK / 'preflight.json').read_text('utf-8'))
    assert file_sha(FONT) == preflight['font_sha256']
    with TTFont(FONT) as font:
        cmap = font.getBestCmap()
        assert all((ord(c) in cmap for c in '宋憩杆绮－'))
        font_names = sorted({record.toUnicode() for record in font['name'].names if record.nameID in (1, 2, 16, 17)})
    b_install = json.loads((DIAG / 'eden_diagnostic_B_installation.json').read_text('utf-8'))
    for source in (path for path in BASE.rglob('*') if path.is_file()):
        assert file_sha(source) == b_install['installed_payloads']['新建文件夹/romfs/' + source.relative_to(BASE).as_posix()]
    assert file_sha(B_IPS) == b_install['installed_payloads']['新建文件夹/exefs/' + B_IPS.name]
    shutil.copytree(BASE, ROMFS)
    (STAGE / IPS_MEMBER).parent.mkdir(parents=True)
    shutil.copy2(B_IPS, STAGE / IPS_MEMBER)
    source_info = (BASE / 'font_switch_1920/FONT__INFO.PAK').read_bytes()
    info_members = members(source_info)
    new_infos = {}
    info_proof = {}
    for name, blob in info_members.items():
        new_infos[name], info_proof[name] = add_info_glyphs(blob, required)
    font_dir = ROMFS / 'font_switch_1920'
    (font_dir / 'FONT__INFO.PAK').write_bytes(repack(source_info, new_infos))
    atlas_proof = {}
    for face in FACES:
        filename = f'FONT_{face}.PAK'
        source = (BASE / 'font_switch_1920' / filename).read_bytes()
        atlas_members = members(source)
        replacements = {}
        for info_name, details in info_proof.items():
            size, cell = (details['nominal'], details['cell'])
            atlas_name = next((name for name in atlas_members if name.endswith(str(size))))
            raw = atlas_members[atlas_name]
            prefix, image, chunks = cz.read_cz(raw)
            lut, alpha = quantizer(prefix)
            old_draw = cz.read_info(info_members[info_name])[4]
            lookup = cz.read_info(info_members[info_name])[5]
            for char in '春夏秋冬天地山日月':
                idx = lookup[ord(char)]
                tile, record, advance = cz.glyph(cz.load_font(FONT, size), char, cell)
                x, y = (idx % 100 * cell, idx // 100 * cell)
                assert image.crop((x, y, x + cell, y + cell)).tobytes() == tile.point(lut).tobytes()
                assert old_draw[idx * 3:idx * 3 + 3] == record
            for record in details['records']:
                index, char = (record['index'], record['char'])
                x, y = (index % 100 * cell, index // 100 * cell)
                assert image.crop((x, y, x + cell, y + cell)).getbbox() is None
                tile, _, _ = cz.glyph(cz.load_font(FONT, size), char, cell)
                image.paste(tile.point(lut), (x, y))
            updated, changed = encode_changed_chunks(raw, image.tobytes())
            replacements[atlas_name] = updated
            atlas_proof[f'{filename}/{atlas_name}'] = {'changed_blocks': changed, 'dimensions_unchanged': True, 'block_partitions_unchanged': True}
        (font_dir / filename).write_bytes(repack(source, replacements))
        progress(f'已只追加{face}缺字；未重绘旧字形，未扩大图集，未增加分块。')
        write_json(WORK / 'build_progress.json', atlas_proof)
    progress('全部补字完成，开始独立回读65张图集和原补译脚本。')
    verification = verify_romfs(ROMFS, required)
    rows, script_proof = verify_scripts(ROMFS)
    for filename in ('SCRIPT.PAK', 'PARAM.PAK'):
        assert (ROMFS / filename).read_bytes() == (BASE / filename).read_bytes()
    assert (STAGE / IPS_MEMBER).read_bytes() == B_IPS.read_bytes()
    labels = ImageFont.truetype(_ptp_config.value('input_297865162b'), 20)
    sheet = Image.new('RGB', (1450, 2200), '#18212d')
    canvas = ImageDraw.Draw(sheet)
    canvas.text((24, 16), 'B版旧字体补字：实际写入字库解码，原尺寸（CPU预览，非游戏截图）', font=labels, fill='white')
    canvas.text((24, 48), '十字样本：' + SAMPLE + '；只添加原来缺少的格位，已有字形保持原样', font=labels, fill='white')
    y = 90
    new_info_readback = members((font_dir / 'FONT__INFO.PAK').read_bytes())
    for size in (16, 24, 37, 38, 48, 52, 56):
        face = 'GOTHIC1'
        atlas_members = members((font_dir / f'FONT_{face}.PAK').read_bytes())
        atlas = next((blob for name, blob in atlas_members.items() if name.endswith(str(size))))
        run = sample_image(new_info_readback[f'info{size}'], atlas, SAMPLE)
        canvas.text((24, y + 2), f'{size}px / 原尺寸', font=labels, fill='#d7e8fa')
        sheet.paste('white', (240, y, 240 + run.width, y + run.height), run)
        y += run.height + 18
    canvas.text((24, y), '52px / 2倍最近邻放大，取自上方同一字库记录', font=labels, fill='#d7e8fa')
    y += 34
    atlas_members = members((font_dir / 'FONT_GOTHIC1.PAK').read_bytes())
    atlas = next((blob for name, blob in atlas_members.items() if name.endswith('52')))
    run = sample_image(new_info_readback['info52'], atlas, SAMPLE)
    enlarged = run.resize((run.width * 2, run.height * 2), Image.Resampling.NEAREST)
    sheet.paste('white', (24, y, 24 + enlarged.width, y + enlarged.height), enlarged)
    preview = WORK / 'B版旧字体补字_实际字库回读预览.png'
    sheet.crop((0, 0, sheet.width, y + enlarged.height + 24)).save(preview)
    provenance = {'font_path': str(FONT), 'font_sha256': file_sha(FONT), 'font_names': font_names, 'font_family_requested': '霞鹜文楷', 'scope': 'append_missing_only', 'existing_samples_verified': 9 * 65, 'retained_native_noncorpus_glyphs_unchanged': True}
    proof = {'base': 'user-confirmed B', 'runtime_tested': False, 'script_parameter_ips_byte_identical_to_B': True, 'required_characters': len(required), 'info_records_added': sum((len(row['records']) for row in info_proof.values())), 'atlas_glyph_instances_added': sum((len(row['records']) for row in info_proof.values())) * 5, 'font': provenance, 'info': info_proof, 'atlases': verification, 'script': script_proof, 'texture_dimensions_palette_and_chunk_count_unchanged': True, 'all_existing_glyph_pixels_preserved': True, 'known_limitations': ['本版本尚未在游戏/模拟器/实机运行验证；B的用户启动反馈不等于补字版本验收。', '仅核验当前补译文本所需3009字符；不宣称所有Unicode自定义姓名输入均有字形。', '继承旧字库非必需字符的原生回退，不进行全字库风格替换。']}
    write_json(WORK / 'source_proof.json', proof)
    write_json(STAGE / '说明与许可/补字验证与保留范围.json', proof)
    write_json(STAGE / '说明与许可/字体来源.json', provenance)
    (STAGE / '说明与许可/旧字体补字预览.png').write_bytes(preview.read_bytes())
    shutil.copy2(ROOT / 'resources/fonts/OFL.txt', STAGE / '说明与许可/霞鹜文楷_OFL.txt')
    old_licenses = DIAG / 'diagnostic_A_stage/旧版字体许可'
    if old_licenses.exists():
        shutil.copytree(old_licenses, STAGE / '说明与许可/继承旧版许可')
    donor_docs = PREVIOUS / 'repair_black_screen_20261205/release_stage_v1_1_1/说明与许可'
    for source in donor_docs.glob('译库原始*'):
        if source.is_file():
            shutil.copy2(source, STAGE / '说明与许可' / source.name)
    readme = f"《闇色の魔珠》NS B版补译与旧字体补字（2026-12-06）\nTitle ID：{TITLE}\nBuild ID：{BUILD}{_ptp_config.value('text_data_1572b7a612')}{TITLE}{_ptp_config.value('text_data_091047a39a')}"
    (STAGE / '先读我_安装与保留范围.txt').write_text(readme, encoding='utf-8')
    payloads = [{'path': p.relative_to(STAGE).as_posix(), 'size': p.stat().st_size, 'sha256': file_sha(p)} for p in sorted((STAGE / 'atmosphere').rglob('*')) if p.is_file()]
    assert len(payloads) == 9
    manifest = {'game': '闇色の魔珠', 'title_id': TITLE, 'build_id': BUILD, 'purpose': 'B_old_font_missing_glyphs_only', 'runtime_tested': False, 'payloads': payloads}
    write_json(STAGE / 'patch_manifest.json', manifest)
    all_files = sorted((p for p in STAGE.rglob('*') if p.is_file()))
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{file_sha(p)}  {p.relative_to(STAGE).as_posix()}\n' for p in all_files)), encoding='utf-8')
    progress('65张旧图集像素保留及35条缺字映射通过；正在打包完整补丁并从最终ZIP重新解析。')
    with zipfile.ZipFile(ZIP_PATH, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((p for p in STAGE.rglob('*') if p.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    generic = module('glyphfill_zip_verifier', SKILL / 'scripts/verify_patch_zip.py')
    switch = module('glyphfill_switch_verifier', SKILL / 'scripts/verify_switch_patch_zip.py')
    generic_result = generic.verify(str(ZIP_PATH), 'patch_manifest.json', ['atmosphere/'])
    switch_result = switch.verify(str(ZIP_PATH), 'SHA256SUMS.txt', [''])
    readback = WORK / 'final_zip_readback'
    assert not readback.exists()
    with zipfile.ZipFile(ZIP_PATH) as archive:
        for row in payloads:
            target = readback / row['path']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(row['path']))
            assert file_sha(target) == row['sha256']
    final_fonts = verify_romfs(readback / PREFIX, required)
    _, final_scripts = verify_scripts(readback / PREFIX)
    assert final_fonts == verification and final_scripts == script_proof
    assert (readback / IPS_MEMBER).read_bytes() == B_IPS.read_bytes()
    scratch = WORK / 'manual_overlay_restore_test'
    shutil.copytree(BASE, scratch / 'romfs')
    (scratch / 'exefs').mkdir()
    shutil.copy2(B_IPS, scratch / 'exefs' / B_IPS.name)
    initial = {p.relative_to(scratch).as_posix(): file_sha(p) for p in scratch.rglob('*') if p.is_file()}
    for row in payloads:
        relative = 'romfs/' + row['path'][len(PREFIX):] if row['path'].startswith(PREFIX) else 'exefs/' + BUILD + '.ips'
        shutil.copy2(readback / row['path'], scratch / relative)
        assert file_sha(scratch / relative) == row['sha256']
    for path in (p for p in BASE.rglob('*') if p.is_file()):
        shutil.copy2(path, scratch / 'romfs' / path.relative_to(BASE))
    shutil.copy2(B_IPS, scratch / 'exefs' / B_IPS.name)
    assert {p.relative_to(scratch).as_posix(): file_sha(p) for p in scratch.rglob('*') if p.is_file()} == initial
    record = {'path': str(ZIP_PATH), 'bytes': ZIP_PATH.stat().st_size, 'sha256': file_sha(ZIP_PATH), 'runtime_tested': False, 'info_records_added': proof['info_records_added'], 'atlas_glyph_instances_added': proof['atlas_glyph_instances_added'], 'required_characters': len(required), 'missing_required': '', 'atlas_count': 65, 'all_existing_glyph_pixels_preserved': True, 'all_original_texture_dimensions_and_chunk_counts_preserved': True, 'B_script_parameter_ips_byte_identical': True, 'manual_overlay_and_restore_verified': True, 'generic_zip_verifier': generic_result, 'switch_zip_verifier': switch_result, 'preview': str(preview)}
    write_json(WORK / 'release_record.json', record)
    (ZIP_PATH.parent / (ZIP_PATH.name + '.sha256.txt')).write_text(f"{record['sha256']}  {ZIP_PATH.name}\n", encoding='utf-8')
    report_path = REPORT / 'B版旧字体补字_交付记录_20261206.md'
    report_path.write_text('# B版旧字体补字\n\n用户要求保留B字体，仅使用霞鹜文楷补齐缺字。\n\n' + json.dumps(record, ensure_ascii=False, indent=2) + '\n\n本次未改写已有字形、脚本、PARAM、原生补译IPS；未启动游戏/模拟器/实机。' + '已有B用户反馈不外推到补字候选。\n', encoding='utf-8')
    with (REPORT / '黑屏修复台账.md').open('a', encoding='utf-8') as target:
        target.write(f"\n- {datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')}{_ptp_config.value('text_data_512a6dd87b')}{report_path}`。\n")
    progress(f"B旧字体补字完整ZIP核验通过；SHA-256={record['sha256']}；尚未安装或启动。")
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
