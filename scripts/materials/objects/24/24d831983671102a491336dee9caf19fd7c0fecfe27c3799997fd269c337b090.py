"""Rebuild the Beasts display repair while retaining existing story layout and branches."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import shutil
import zipfile
from PIL import ImageFont
from fontTools.ttLib import TTFont
from audit_beasts import NAMES, PROFILE, text_record
from beasts_display_translations import ACTORS, TABLES, nameplate
from beasts_variants import FULL, NICK
from build_bws_patch import CPK
from build_ghp_repair import sha
from bws_ffu_font import UF, glyph, read_uf, utf8key, write_uf
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from ghp_stcm_rewrite import layout
from gstl_native import read as read_table, rewrite as rewrite_table
from package_beasts_patch import NAMES as PAYLOADS, PREFIX, ROOT, TITLE, readjson
from prepare_bws_translation import norm, translation_table
from stcm_typed_rewrite import rewrite_soft, verify_soft
WORK = ROOT / _ptp_config.value('input_38184874f9')
OUT = WORK / 'repair_v0.2.0'
VERSION = '0.2.0'
ARCHIVE = OUT / f'猛獣たちとお姫様 for Nintendo Switch_简体中文修复测试补丁_v{VERSION}.zip'
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
FONT_NAMES = ('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu')
DEFAULT_OPS = {'STORY_01': 82696, 'STORY_02': 86016}
CHOICE_OPS = {'STORY_01': 213364, 'STORY_02': 210128}
DEFAULTS = {NAMES[1]: FULL, NAMES[2]: NICK}
KANA = re.compile('[ぁ-ゖァ-ヺー]')
CONTROLS = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|#n|%[sd]')

def progress(message):
    from datetime import datetime
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_62ec000574')).open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {stamp}：{message}\n')
    (WORK / 'repair_current_progress.txt').write_text(f'{stamp}：{message}\n', encoding='utf-8')

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def get_translation(source, fallback, exact, normalized):
    candidates = exact.get(source, set()) or normalized.get(norm(source), set())
    if len(candidates) == 1:
        candidate = next(iter(candidates))
        if candidate and (not KANA.search(candidate)) and (not any((ord(char) < 32 for char in candidate))):
            if CONTROLS.findall(source) == CONTROLS.findall(candidate):
                return (candidate, '本作 NS SQLite rengong')
    if fallback == source:
        return (source, '原显示值保留')
    return (fallback, '按本作人工译文用语补译')

def visual_literal(source):
    if source in ACTORS:
        return ACTORS[source]
    if source.endswith('のこと') and source[:-3] in ACTORS:
        return ACTORS[source[:-3]] + '的事'
    return _ptp_config.value('text_mapping_2ac0dc5f87').get(source, source)

def add_script_fields(archive, file, source, targets, exact, normalized, supplements, seen):
    operations, _ = layout(source, 2)
    for address, (opcode, count, size) in operations.items():
        if opcode == PROFILE[archive]['name'] and count == 2:
            role, index = ('名札', 0)
        elif opcode == CHOICE_OPS[archive] and count == 4:
            role, index = ('附加选项', 1)
        elif file == 'SCRIPT/init/0_init.DAT' and opcode == DEFAULT_OPS[archive] and (count == 2):
            role, index = ('默认姓名或昵称', 1)
        else:
            continue
        record = text_record(source, address, count, index)
        if record is None:
            continue
        field, label = record[:2]
        seen[role] += 1
        if role == '默认姓名或昵称':
            target, origin = (DEFAULTS[label], '本作人工译文姓名与昵称')
        elif role == '名札':
            target, origin = get_translation(label, nameplate(label), exact, normalized)
        else:
            target, origin = get_translation(label, visual_literal(label), exact, normalized)
        assert not KANA.search(target), (archive, file, role, label, target)
        if target == label or field in targets:
            continue
        targets[field] = target
        supplements.append(dict(archive=archive, file=file, field=field, role=role, source=label, target=target, origin=origin))

def build_scripts(exact, normalized, supplements):
    proof = readjson(WORK / 'targets/proof.json')
    additions = defaultdict(list)
    for row in proof['additions']:
        additions[row['archive'], row['file']].append(row)
    replacements, plans = (defaultdict(dict), {})
    seen = Counter()
    for archive in PROFILE:
        for path in sorted((WORK / 'scripts' / archive).rglob('*.DAT')):
            file = path.relative_to(WORK / 'scripts' / archive).as_posix()
            source = path.read_bytes()
            baseline = WORK / 'targets' / archive / (file + '.json')
            targets = {int(field): value for field, value in readjson(baseline).items()} if baseline.is_file() else {}
            add_script_fields(archive, file, source, targets, exact, normalized, supplements, seen)
            if not targets:
                continue
            extra = additions[archive, file]
            packed, stats = rewrite_soft(source, targets, extra)
            text, checked = verify_soft(source, packed, targets, extra)
            assert text == targets and stats['commands'] == checked['commands']
            destination = OUT / 'scripts' / archive / file
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(packed)
            replacements[archive + '.CPK'][file] = destination
            plans[archive, file] = (targets, extra)
    assert seen['默认姓名或昵称'] == 4
    assert seen['名札'] > 32000
    return (replacements, plans, seen)

def system_tables(exact, normalized, supplements):
    archive = CPK(str(WORK / 'resources/SYSTEM.CPK'))
    paths, values = ({}, {})
    try:
        for entry in archive.entries:
            name = entry['name']
            if not name.startswith('DATABASE/') or entry['file'] not in TABLES:
                continue
            raw = archive.raw(entry)
            changes = {}
            for row in read_table(raw)['rows']:
                key, source = (row['key'], row['value'])
                if not source.strip():
                    continue
                fallback = TABLES[entry['file']].get(key, ACTORS.get(source, source))
                target, origin = get_translation(source, fallback, exact, normalized)
                assert not KANA.search(target), (name, key, source, target)
                assert CONTROLS.findall(source) == CONTROLS.findall(target), (name, key, source, target)
                if target != source:
                    changes[key] = target
                    supplements.append(dict(archive='SYSTEM', file=name, field=key, role='系统显示', source=source, target=target, origin=origin))
            packed, changed = rewrite_table(raw, changes)
            assert set(changed) == set(changes)
            path = OUT / 'system' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(packed)
            paths[name], values[name] = (path, changes)
    finally:
        archive.f.close()
    assert len(paths) == len(TABLES)
    return (paths, values)

def font_payloads(required, system_required):
    with TTFont(FONT) as face:
        cmap = face.getBestCmap()
    result, proof = ({}, {})
    for name in FONT_NAMES:
        raw = (WORK / 'fonts/SYSTEM/WINDOW/FONT' / name).read_bytes()
        old = read_uf(raw)
        chars = system_required if name == 'sysfont.ffu' else required
        font = UF(old.header, old.prefix, old.footer, list(old.glyphs), dict(old.mapping))
        height, size, baseline = (33, 29, 27) if name == 'sysfont.ffu' else (48, 46, 40)
        face = ImageFont.truetype(str(FONT), size)
        for char in sorted(chars):
            code = utf8key(char)
            if char.isspace() and code in font.mapping:
                continue
            assert ord(char) in cmap, (name, char)
            tile = glyph(face, char, height, baseline, palette=font.prefix)
            if code in font.mapping:
                font.glyphs[font.mapping[code]] = tile
            else:
                font.mapping[code] = len(font.glyphs)
                font.glyphs.append(tile)
        relative = 'WINDOW/FONT/' + name
        path = OUT / 'system' / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(write_uf(font))
        result[relative] = path
        proof[relative] = dict(height=height, size=size, baseline=baseline, glyphs=len(font.glyphs), added=len(font.glyphs) - len(old.glyphs), sha256=file_sha(path))
    return (result, proof)

def verify_final(replacements, plans, table_values, fonts, story_chars, system_chars):
    output = OUT / 'readback'
    output.mkdir(exist_ok=True)
    counts = Counter()
    manifest = {}
    with zipfile.ZipFile(ARCHIVE) as package:
        checks = {name: checksum for checksum, name in (line.split('  ', 1) for line in package.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert set(checks) == {PREFIX + name for name in PAYLOADS}
        for name in PAYLOADS:
            original = WORK / 'resources' / name
            path = output / name
            with package.open(PREFIX + name) as source, path.open('wb') as target:
                shutil.copyfileobj(source, target, 4 * 1024 * 1024)
            manifest[PREFIX + name] = file_sha(path)
            assert manifest[PREFIX + name] == checks[PREFIX + name]
            verify_cpk(original, path, replacements[name])
            before, after = (CPK(str(original)), CPK(str(path)))
            try:
                for old, new in zip(before.entries, after.entries, strict=True):
                    file = new['name']
                    if file not in replacements[name]:
                        continue
                    src, dest = (before.raw(old), after.raw(new))
                    if name != 'SYSTEM.CPK':
                        expected, extras = plans[Path(name).stem, file]
                        actual, _ = verify_soft(src, dest, expected, extras)
                        assert actual == expected
                        counts['verified_script_fields'] += len(actual)
                        counts['verified_script_files'] += 1
                    elif file in table_values:
                        updates = table_values[file]
                        for old_row, new_row in zip(read_table(src)['rows'], read_table(dest)['rows'], strict=True):
                            assert old_row['id'] == new_row['id'] and old_row['key'] == new_row['key']
                            assert new_row['value'] == updates.get(old_row['key'], old_row['value'])
                            counts['verified_table_rows'] += 1
                    else:
                        info = fonts[file]
                        chars = system_chars if file.endswith('sysfont.ffu') else story_chars
                        counts['verified_rendered_cells'] += verify_font(src, dest, info, chars)
            finally:
                before.f.close()
                after.f.close()
        assert package.testzip() is None
    return (manifest, dict(counts))

def verify_font(src, dest, info, chars):
    from PIL import Image, ImageDraw
    source, font = (read_uf(src), read_uf(dest))
    assert font.prefix == source.prefix and font.footer == source.footer
    assert sha(dest) == info['sha256'] and len(font.glyphs) == info['glyphs']
    for code, index in source.mapping.items():
        assert font.mapping[code] == index
    colors = [font.prefix[8 + 4 * index:12 + 4 * index] for index in range(16)]
    face = ImageFont.truetype(str(FONT), info['size'])
    checked = 0
    for char in chars:
        code = utf8key(char)
        width, height, pixels = font.glyphs[font.mapping[code]]
        if char.isspace():
            continue
        mask = Image.new('L', ((width + 7) // 8 * 8, height))
        left, _, _, _ = face.getbbox(char, anchor='ls')
        ImageDraw.Draw(mask).text((max(0, -left), info['baseline']), char, font=face, fill=255, anchor='ls')
        covered = mask.tobytes()
        indices = (index for pixel in pixels for index in (pixel >> 4, pixel & 15))
        assert all(((value != 0 or colors[index][3] == 0) and (value != 255 or colors[index] == b'\xff' * 4) for value, index in zip(covered, indices, strict=True))), (info, char)
        checked += 1
    return checked

def main():
    OUT.mkdir(exist_ok=True)
    assert not ARCHIVE.exists(), ARCHIVE
    database, = Path(_ptp_config.value('input_2c10bd9014')).glob('*猛獣たち*.zip')
    exact, normalized = translation_table(database)
    supplements = []
    system, table_values = system_tables(exact, normalized, supplements)
    replacements, plans, seen = build_scripts(exact, normalized, supplements)
    supplementary = set(''.join((CONTROLS.sub('', row['target']) for row in supplements)))
    story_chars = set(readjson(WORK / 'targets/proof.json')['required_characters']) | supplementary
    system_chars = supplementary | set(FULL + NICK + 'ＡＢＣＤＥＦＧＨＩＪ0123456789')
    fonts, font_proof = font_payloads(story_chars, system_chars)
    replacements['SYSTEM.CPK'] = {**system, **fonts}
    progress('《猛獣たちとお姫様》默认名、名札、系统文字及三套文楷字库已回填，正在打包和独立回读；未启动游戏。')
    cpk_dir = OUT / 'cpk'
    cpk_dir.mkdir(exist_ok=True)
    manifest = {}
    for name in PAYLOADS:
        result = repack(WORK / 'resources' / name, cpk_dir / name, replacements[name])
        manifest[PREFIX + name] = result['output_sha256']
    roles = dict(Counter((row['role'] for row in supplements)))
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED) as package:
        for name in PAYLOADS:
            package.write(cpk_dir / name, PREFIX + name)
        package.write(ROOT / 'resources/fonts/OFL.txt', '霞鹜文楷_OFL.txt')
        package.writestr('补译记录.json', json.dumps(supplements, ensure_ascii=False, indent=2))
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣たちとお姫様 v{VERSION}\n标题ID：{TITLE}{_ptp_config.value('text_data_e5cb7301a6')}")
    checked, counts = verify_final(replacements, plans, table_values, font_proof, story_chars, system_chars)
    assert checked == manifest
    report = dict(status='independent_readback_pass', archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), title_id=TITLE, version=VERSION, payloads=manifest, coverage=roles, scanned=dict(seen), counts=counts, fonts=font_proof, layout_changed=False, runtime_tested=False)
    save(OUT / 'independent_verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
