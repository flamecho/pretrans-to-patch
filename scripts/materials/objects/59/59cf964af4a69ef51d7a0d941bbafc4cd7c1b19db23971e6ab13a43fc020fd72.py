"""Repair Flower & Snow display strings and fonts without changing the delivered story pages."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import struct
import zipfile
from fontTools.ttLib import TTFont
from PIL import ImageFont
from a64_refs import refs
from audit_mouju import E
from build_bws_patch import CPK
from bws_ffu_font import byte_order, glyph, read_uf, utf8key, write_uf
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from mouju_display_translations import MENU, NATIVE_UI, chapter, speaker, unlock_notice
from mouju_targets import HERO_CN, MARK
from package_mouju_patch import NAMES, PREFIX, ROOT, TITLE, readjson
from prepare_bws_translation import translation_table
from stcm_typed_rewrite import rewrite, u, verify as verify_script
WORK = ROOT / _ptp_config.value('input_be8b7c0602')
OUT = WORK / 'repair_v0.2.0'
VERSION = '0.2.0'
BUILD_ID = 'E83B0905A8E9D80082186F2C2C5611BB00000000000000000000000000000000'
EXEFS = 'atmosphere/exefs_patches/Mouju_zh_020/'
IPS_NAME = EXEFS + BUILD_ID + '.ips'
ARCHIVE = OUT / f'猛獣使いと王子様 ～Flower ＆ Snow～_简体中文修复测试补丁_v{VERSION}.zip'
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
FONT_SPECS = {'advfont1.ffu': (58, 52), 'msgfont.ffu': (84, 86), 'sysfont.ffu': (28, 26)}
SOURCES = WORK / 'resources/CONTENTS'
LEGACY = WORK / 'legacy'
LEGACY_SHA = '83dd152dee90844cf31e09bafd1c015098de29baf70b991b54f6227bfed19912'
DATABASE = Path(_ptp_config.value('input_7ca85d95a2'))
DELIVERY = Path(_ptp_config.value('input_6bbf9197c8'))
OLD_ARCHIVE = '猛獣使いと王子様 ～Flower ＆ Snow～_简体中文剧情测试补丁_v0.1.0.zip'
KANA = re.compile('[ぁ-ゖァ-ヺー]')
SYSTEM_TOKENS = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|#n|%[ds]|\\n')

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    line = f"{datetime.now().astimezone().isoformat(timespec='seconds')}：《猛獣使いと王子様 ～Flower ＆ Snow～》{message}"
    with Path(_ptp_config.value('input_500d2f581c')).open('a', encoding='utf-8') as stream:
        stream.write('\n- ' + line + '\n')
    (WORK / 'repair_current_progress.txt').write_text(line + '\n', encoding='utf-8')
    print(line, flush=True)

def prepare_legacy():
    archive = DELIVERY / OLD_ARCHIVE
    assert file_sha(archive) == LEGACY_SHA
    LEGACY.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as package:
        manifest = package.read('SHA256SUMS.txt')
        checks = dict((line.split('  ', 1)[::-1] for line in manifest.decode('ascii').splitlines()))
        assert set(checks) == {PREFIX + name for name in NAMES}
        for label in ('校验报告.json', '文本与姓名适配来源.json'):
            (LEGACY / label).write_bytes(package.read(label))
        for name in NAMES:
            path = LEGACY / name
            if not path.exists():
                with package.open(PREFIX + name) as stream, path.open('xb') as output:
                    shutil.copyfileobj(stream, output, 8 * 1024 * 1024)
            assert file_sha(path) == checks[PREFIX + name]
            if name == 'SYSTEM.cpk':
                continue
            cpk = CPK(str(path))
            try:
                for entry in cpk.entries:
                    if entry['dir'].lower() != 'script':
                        continue
                    destination = LEGACY / 'scripts' / path.stem / entry['name']
                    if not destination.exists():
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        destination.write_bytes(cpk.raw(entry))
            finally:
                cpk.f.close()

def native_strings():
    nso = (WORK / 'main').read_bytes()
    image = (WORK / 'main.flat').read_bytes()
    assert nso[64:96].hex().upper() == BUILD_ID
    text_size, ro_base, ro_size = struct.unpack_from('<I8xII', nso, 24)
    references = defaultdict(list)
    for at, target in refs(image, text_size).items():
        references[target].append(at)
    patch = bytearray(b'PATCH')
    rows = []
    last = ro_base
    for at, translation in sorted(NATIVE_UI.items()):
        end = image.index(0, at)
        assert last <= at < end < ro_base + ro_size
        source = image[at:end].decode('utf-8')
        assert references[at] and (not any((references.get(pos) for pos in range(at + 1, end + 1)))), hex(at)
        assert SYSTEM_TOKENS.findall(source) == SYSTEM_TOKENS.findall(translation), (source, translation)
        payload = translation.encode('utf-8') + b'\x00'
        assert len(payload) <= end + 1 - at, (hex(at), source, translation)
        patch.extend((at + 256).to_bytes(3, 'big') + len(payload).to_bytes(2, 'big') + payload)
        rows.append(dict(address=hex(at), callers=[hex(site) for site in references[at]], source=source, target=translation, role='原生系统显示'))
        last = end + 1
    patch.extend(b'EOF')
    path = OUT / (BUILD_ID + '.ips')
    path.write_bytes(patch)
    return (path, rows)

def script_targets(path, exact):
    source = path.read_bytes()
    archive, *parts = path.relative_to(LEGACY / 'scripts').parts
    file = '/'.join(parts)
    if not source.startswith(b'STCM2L'):
        return ([], Counter())
    records = E.walk(path)
    _, name_op, _ = E.classify(records)
    edits, seen = ([], Counter())

    def add(field, value, replacement, role, origin):
        assert MARK.findall(value) == MARK.findall(replacement), (file, value, replacement)
        seen[role] += 1
        if replacement != value:
            assert not KANA.search(replacement), (file, role, value, replacement)
            edits.append(dict(archive=archive, file=file, field=field, source=value, target=replacement, role=role, origin=origin))
    for address, opcode, count, size, strings in records:
        if not strings:
            continue
        strings = {field - 4: value for field, value in strings}
        if opcode == name_op and opcode >= 4096 and (count == 2):
            field = u(source, address + 12)
            if field in strings:
                value = strings[field]
                target = speaker(value)
                cleaned = MARK.sub('', value)
                direct = exact.get(cleaned, set())
                origin = '本作 SQLite rengong' if MARK.sub('', target) in direct else '本作人物称呼及上下文'
                add(field, value, target, '名札', origin)
        elif opcode == 1471 and count == 2 and (file.lower() == 'script/0'):
            field = u(source, address + 24)
            if field in strings:
                value = strings[field]
                assert value == 'ティアナ'
                add(field, value, HERO_CN, '默认姓名', '本作人工译文女主名')
        elif opcode in (1216, 1231) and count == 2:
            for field, value in strings.items():
                target = chapter(value) if opcode == 1216 else MENU.get(value, value)
                if target != value:
                    add(field, value, target, '章节标题' if opcode == 1216 else '附加选项', '本作人物称呼及上下文')
        elif opcode == 1223 and count == 4:
            visible = {u(source, address + 12 + 12 * index) for index in (1, 2, 3)}
            body = {field: value for field, value in strings.items() if field in visible}
            if any(('開放されました。' in value for value in body.values())):
                for field, value in body.items():
                    add(field, value, unlock_notice(value), '解锁提示', '本作人物称呼及上下文')
    return (edits, seen)

def build_scripts(exact):
    replacements, plans, seen, changes = (defaultdict(dict), {}, Counter(), [])
    for path in sorted((LEGACY / 'scripts').rglob('*')):
        if not path.is_file():
            continue
        rows, counts = script_targets(path, exact)
        seen.update(counts)
        if not rows:
            continue
        archive, file = (rows[0]['archive'], rows[0]['file'])
        source = path.read_bytes()
        targets = {row['field']: row['target'] for row in rows}
        assert len(targets) == len(rows)
        patched, proof = rewrite(source, targets)
        actual, checked = verify_script(source, patched, targets)
        assert actual == targets and proof['commands'] == checked['commands']
        destination = OUT / 'scripts' / archive / file
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(patched)
        replacements[archive + '.cpk'][file] = destination
        plans[archive + '.cpk', file] = targets
        changes.extend(rows)
    assert seen['默认姓名'] == 4 and seen['名札'] == 29859, seen
    return (replacements, plans, changes, dict(seen))

def build_fonts(required, output_root=OUT):
    output, proof = ({}, {})
    source = CPK(str(SOURCES / 'SYSTEM.cpk'))
    legacy = CPK(str(LEGACY / 'SYSTEM.cpk'))
    try:
        with TTFont(FONT) as face:
            cmap = face.getBestCmap()
        assert all((ord(char) in cmap for char in required)), ''.join(sorted((c for c in required if ord(c) not in cmap)))
        for name, (size, baseline) in FONT_SPECS.items():
            member = 'window/font/' + name
            source_blob = source.raw(next((entry for entry in source.entries if entry['name'] == member)))
            old_payload = legacy.raw(next((entry for entry in legacy.entries if entry['name'] == member)))
            font = read_uf(source_blob)
            assert write_uf(font) == source_blob
            original_count = len(font.glyphs)
            height = min((row[1] for row in font.glyphs))
            face = ImageFont.truetype(str(FONT), size)
            for char in sorted(required):
                code = utf8key(char)
                index = font.mapping.get(code)
                if char.isspace() and index is not None:
                    continue
                cell = glyph(face, char, height if index is None else font.glyphs[index][1], baseline, palette=font.prefix)
                if index is None:
                    font.mapping[code] = len(font.glyphs)
                    font.glyphs.append(cell)
                else:
                    font.glyphs[index] = cell
            payload = write_uf(font)
            check = read_uf(payload)
            assert check.mapping == font.mapping and check.glyphs == font.glyphs
            endian = byte_order(old_payload)
            old_ranges, = struct.unpack_from(endian + 'H', old_payload, 2)
            start, end = struct.unpack_from(endian + '2I', old_payload, 20)
            path = output_root / 'fonts' / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(payload)
            output[member] = path
            proof[member] = dict(sha256=file_sha(path), glyphs=len(check.glyphs), original_glyphs=original_count, new_ranges=struct.unpack_from(byte_order(payload) + 'H', payload, 2)[0], old_header_ranges=old_ranges, old_actual_ranges=(end - start) // 12, height=height, size=size, baseline=baseline)
    finally:
        source.f.close()
        legacy.f.close()
    return (output, proof)

def verify_package(replacements, plans, fonts, required, manifest, native_rows):
    from verify_mouju_display import check_fonts, check_native_strings
    readback = OUT / 'readback'
    readback.mkdir(exist_ok=True)
    checked = Counter()
    with zipfile.ZipFile(ARCHIVE) as package:
        assert {name for name in package.namelist() if name.startswith('atmosphere/')} == set(manifest)
        for name in NAMES:
            path = readback / name
            with package.open(PREFIX + name) as stream, path.open('wb') as output:
                shutil.copyfileobj(stream, output, 8 * 1024 * 1024)
            assert file_sha(path) == manifest[PREFIX + name]
            base = SOURCES / name if name == 'SYSTEM.cpk' else LEGACY / name
            verify_cpk(base, path, replacements[name])
            if name == 'SYSTEM.cpk':
                font_proof = check_fonts(base, LEGACY / name, path, fonts, required)
                continue
            source, result = (CPK(str(base)), CPK(str(path)))
            try:
                for old, new in zip(source.entries, result.entries, strict=True):
                    member = old['name']
                    if (name, member) in plans:
                        changes = plans[name, member]
                        actual, proof = verify_script(source.raw(old), result.raw(new), changes)
                        assert actual == changes
                        checked.update(scripts=1, fields=len(changes), typed_references=proof['references'])
            finally:
                source.f.close()
                result.f.close()
        payload = package.read(IPS_NAME)
        native_proof = check_native_strings(payload, native_rows)
        assert package.testzip() is None
        assert dict((line.split('  ', 1)[::-1] for line in package.read('SHA256SUMS.txt').decode('ascii').splitlines())) == manifest
    return dict(scripts=dict(checked), fonts=font_proof, native=native_proof)

def main():
    OUT.mkdir(exist_ok=True)
    assert not ARCHIVE.exists(), ARCHIVE
    assert readjson(WORK / 'source_verification.json')['title_id'] == TITLE
    prepare_legacy()
    database, = DATABASE.glob('*猛獣使い*校对*.zip')
    exact, _ = translation_table(database)
    ips, native_rows = native_strings()
    replacements, plans, changes, seen = build_scripts(exact)
    supplements = changes + native_rows
    required = set(readjson(LEGACY / '校验报告.json')['targets']['required_characters'])
    required.update(''.join((SYSTEM_TOKENS.sub('', row['target']) for row in supplements)))
    required.update('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789')
    required.difference_update('\r\n\t')
    replacements['SYSTEM.cpk'], fonts = build_fonts(required)
    progress('三套文楷字库、默认名、名札、章节和系统显示已构建；正在封包及验证。原对白换行尚未纳入此版。')
    cpk_dir = OUT / 'cpk'
    cpk_dir.mkdir(exist_ok=True)
    manifest = {IPS_NAME: file_sha(ips)}
    for name in NAMES:
        source = SOURCES / name if name == 'SYSTEM.cpk' else LEGACY / name
        dest = cpk_dir / name
        verify_or_repack = verify_cpk if dest.exists() else repack
        manifest[PREFIX + name] = verify_or_repack(source, dest, replacements[name])['output_sha256']
        print('CPK verified', name, flush=True)
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as package:
        package.write(ips, IPS_NAME)
        for name in NAMES:
            package.write(cpk_dir / name, PREFIX + name)
        package.write(ROOT / 'resources/fonts/OFL.txt', '霞鹜文楷_OFL.txt')
        package.write(LEGACY / '文本与姓名适配来源.json', '文本与姓名适配来源.json')
        package.writestr('补译记录.json', json.dumps(supplements, ensure_ascii=False, indent=2) + '\n')
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ v{VERSION}\n适用日文本体，标题ID：{TITLE}。将 atmosphere 合并到 SD 卡根目录。\n修正扩字读取与调色板，补译名札、默认名{HERO_CN}{_ptp_config.value('text_data_e0a89475ef')}")
    checked = verify_package(replacements, plans, fonts, required, manifest, native_rows)
    report = dict(status='independent_readback_pass', archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), title_id=TITLE, version=VERSION, payloads=manifest, script_seen=seen, display_changes=dict(Counter((row['role'] for row in supplements))), checked=checked, source_font_proof=fonts, line_reflow_completed=False, runtime_tested=False)
    save(OUT / 'independent_verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
