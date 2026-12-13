"""Supplement missed Flower & Snow dialogue variants and auxiliary displays."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import shutil
import sys
import zipfile
from audit_mouju import E
from build_bws_patch import CPK
from build_mouju_snow_repair import ARCHIVE as PREVIOUS_ARCHIVE, PATCH as PREVIOUS_PATCH, verify_fonts
from build_mouju_window_repair import deliver
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from mouju_dialogue_reflow import CLOSE, PIECES, measure_factory, reflow
from mouju_display_translations import speaker
from mouju_full_inventory import AUDIT, BASE, KANA, key
from mouju_full_text import DUAL, DUAL_FILES, FESTIVAL, MAP_LABELS, TUTORIAL
from mouju_snow_coverage import LIMIT
from mouju_targets import HERO_CN, MARK, NAME
from prepare_bws_translation import norm
from repair_mouju_display import DATABASE, NAMES, PREFIX, TITLE, WORK, progress, readjson, save, translation_table
from stcm_typed_rewrite import rewrite, verify
VERSION = '0.2.5'
OUT = WORK / f'repair_v{VERSION}'
ARCHIVE = OUT / PREVIOUS_ARCHIVE.name.replace('v0.2.4', 'v' + VERSION)
PATCH = PREVIOUS_PATCH.replace('_024/', '_025/')
EXEFS_PREFIX = PATCH.rsplit('/', 1)[0] + '/'
FONTS = WORK / 'repair_v0.2.1/fonts'
FLOWER, SNOW = NAMES[:2]
SOURCE_RANGES = {(FLOWER, 'script/102'): TUTORIAL, (SNOW, 'SCRIPT/801'): FESTIVAL}
BODY = {1210: (0,), 1223: (1, 2, 3)}
BRANCHES = ((1, 2, 3), (5, 6, 7))
DUAL_CALLS = {115448, 116176}
MAP_CALLS = {FLOWER: {81940: 2, 82212: 2}, SNOW: {113812: 2, 116904: 0}}
SPEAKER_CALLS = {FLOWER: set(), SNOW: {92532}}

def contextual_dual():
    lines = iter(DUAL.strip().splitlines())
    result = {}
    for script, count in DUAL_FILES:
        for _ in range(count):
            address, text = next(lines).split(' ', 1)
            variants = text.split('|') if '|' in text else [text, text]
            assert len(variants) == 2
            result[f'SCRIPT/{script}', int(address, 16)] = variants
    assert next(lines, None) is None
    return result

def translated(source, databases):
    plain = E.join_lines(source)
    names = NAME.findall(''.join(source))
    name_count = plain.count('ティアナ')
    assert len(set(names)) <= 1
    for label, exact, normalized in databases:
        candidates = exact.get(plain) or normalized.get(norm(plain), ())
        if len(candidates) != 1:
            continue
        value, = candidates
        if MARK.search(value) or KANA.search(value) or value.count(HERO_CN) != name_count or any((ord(char) < 32 for char in value)):
            continue
        if names:
            assert name_count == len(names)
            value = value.replace(HERO_CN, f'#Name[{names[0]}]')
        return (value, label)
    return None

def plans(coverage, databases, measure):
    manual_dual = contextual_dual()
    sequences = {where: iter(values) for where, values in SOURCE_RANGES.items()}
    expected, seen, results = (defaultdict(dict), set(), [])

    def change(row, indexes, value, origin, role):
        before = [slots[index][1] for index in indexes]
        current = [slots[index][3] for index in indexes]
        assert all((all((mark == '#Color[0]' or NAME.fullmatch(mark) for mark in MARK.findall(part))) for part in before))
        assert NAME.findall(''.join(before)) == NAME.findall(value)
        start = ['#Color[0]' if part.startswith('#Color[0]') else '' for part in before]
        assert all((part.count('#Color[0]') == bool(prefix) for part, prefix in zip(before, start, strict=True)))
        rendered = start[:]
        rendered[0] += value
        if role in ('正文', '姓名分支', '教程', '分支设置'):
            fitted, status = reflow(rendered, measure, LIMIT, CLOSE + '—')
            assert status in ('已按窗口排字', '单槽'), (where, row['address'], rendered, status)
            assert all((sum((measure(token) for token in PIECES.findall(part))) <= LIMIT + 1e-06 for part in fitted)), (where, value, fitted)
            rendered = fitted
        assert not KANA.search(MARK.sub('', ''.join(rendered)))
        assert Counter(MARK.findall(''.join(before))) == Counter(MARK.findall(''.join(rendered)))
        assert rendered != current, (where, row['address'], value)
        for index, old, new in zip(indexes, current, rendered, strict=True):
            if old != new:
                offset = slots[index][2]
                assert expected[where].setdefault(offset, new) == new
        results.append(dict(archive=where[0], script=where[1], command=row['address'], role=role, source=before, previously_displayed=current, translation=rendered, origin=origin, parameter_indexes=list(indexes)))
    for row in coverage:
        where = (row['archive'], row['file'])
        address, opcode = (int(row['address'], 16), int(row['opcode'], 16))
        slots = {index: (old, source, new, value) for index, old, source, new, value in row['slots']}
        japanese = {index for index in row['remaining'] if KANA.search(MARK.sub('', slots[index][3]))}
        if row['count'] == 8 and opcode in DUAL_CALLS and (where[0] == SNOW):
            for variant, indexes in enumerate(BRANCHES):
                if not japanese.intersection(indexes):
                    continue
                source = [slots[index][1] for index in indexes]
                lookup = translated(source, databases)
                if (where[1], address) in manual_dual:
                    seen.add((where[1], address))
                if lookup:
                    value, origin = lookup
                else:
                    value = manual_dual[where[1], address][variant]
                    names = NAME.findall(''.join(source))
                    assert value.count('$') == len(names) + ''.join(source).count('ティアナ'), (where, address, variant)
                    value = value.replace('$', f'#Name[{names[0]}]' if names else HERO_CN)
                    origin = '补译：FD 剧情上下文及对应姓名分支'
                change(row, indexes, value, origin, '姓名分支')
        elif opcode in BODY and japanese.intersection(BODY[opcode]):
            indexes = BODY[opcode]
            fallback = next(sequences[where]) if where in sequences else None
            if where == (FLOWER, 'script/106') and address == 133908:
                value, origin, role = ('「哼……哼……哼……！」', '修正原人工译文残留假名', '正文')
            elif where == (FLOWER, 'script/111') and address == 85820:
                value, origin, role = ('【分支设置】第３章要和谁一起攒钱？', '补译：原生分支菜单', '分支设置')
            else:
                assert fallback is not None, (where, address)
                role = '教程' if where[0] == FLOWER else '正文'
                source = [slots[index][1] for index in indexes]
                value, origin = translated(source, databases) or (fallback, '补译：原文与相邻剧情')
            change(row, indexes, value, origin, role)
        elif opcode == 1223 and slots[1][1] == '「魔道具……？」':
            change(row, BODY[opcode], '「魔法道具……？」', '补译：纯汉字日文', '正文')
        elif opcode in MAP_CALLS[where[0]] and row['count'] == 3:
            index = MAP_CALLS[where[0]][opcode]
            text = slots[index][1]
            if index in row['remaining'] and text in MAP_LABELS:
                change(row, (index,), MAP_LABELS[text], '补译：地图选择项，保留地点键', '地图选项')
        elif opcode in SPEAKER_CALLS[where[0]] and row['count'] == 2 and (0 in japanese):
            assert where == (SNOW, 'SCRIPT/901')
            change(row, (0,), speaker(slots[0][1]), '本作同一人物已校对名札', '名札')
    assert seen == set(manual_dual), set(manual_dual) - seen
    assert all((next(sequence, None) is None for sequence in sequences.values()))
    return (expected, results)

def members(path):
    cpk = CPK(str(path))
    return (cpk, {key(entry): entry for entry in cpk.entries})

def prepare(base_files, plan):
    replacements = defaultdict(dict)
    for archive in (FLOWER, SNOW):
        cpk, entries = members(base_files[archive])
        try:
            for (which, file), fields in plan.items():
                if which != archive:
                    continue
                rebuilt, _ = rewrite(cpk.raw(entries[file]), fields)
                path = OUT / 'edits' / archive / file
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(rebuilt)
                replacements[archive][file] = path
        finally:
            cpk.f.close()
    return replacements

def verify_archive(base_files, replacements, plan, manifest, ips):
    checked = Counter()
    folder = OUT / 'readback'
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as package:
        assert {name for name in package.namelist() if name.startswith('atmosphere/')} == set(manifest)
        assert dict((line.split('  ', 1)[::-1] for line in package.read('SHA256SUMS.txt').decode('ascii').splitlines())) == manifest
        assert package.read(PATCH) == ips and file_sha(base_files['SYSTEM.cpk']) == manifest[PREFIX + 'SYSTEM.cpk']
        for name in NAMES:
            with package.open(PREFIX + name) as source, (folder / name).open('wb') as destination:
                shutil.copyfileobj(source, destination, 8 * 1024 * 1024)
            assert file_sha(folder / name) == manifest[PREFIX + name]
    for archive in (FLOWER, SNOW):
        verify_cpk(base_files[archive], folder / archive, replacements[archive])
        source, originals = members(base_files[archive])
        patched, outputs = members(folder / archive)
        try:
            for file in replacements[archive]:
                before, after = (source.raw(originals[file]), patched.raw(outputs[file]))
                values, counts = verify(before, after, plan[archive, file])
                assert values == plan[archive, file]
                checked.update(scripts=1, fields=len(values), references=counts['references'])
        finally:
            source.f.close()
            patched.f.close()
    return dict(checked)

def main():
    OUT.mkdir(exist_ok=True)
    baseline = readjson(BASE.parent / 'independent_verification.json')
    assert baseline['title_id'] == TITLE and file_sha(PREVIOUS_ARCHIVE) == baseline['archive_sha256']
    base_files = {name: BASE / name for name in NAMES}
    assert all((file_sha(path) == baseline['payloads'][PREFIX + name] for name, path in base_files.items()))
    inventory = readjson(AUDIT / 'source_to_v024.json')
    coverage = readjson(AUDIT / 'cjk_candidates.json')
    db_paths = sorted(DATABASE.glob('*猛獣使い*.zip'), key=lambda path: ('校对' not in path.name, path.name))
    assert len(db_paths) == 2
    databases = [(path.name + ' / SQLite rengong', *translation_table(path)) for path in db_paths]
    measure = measure_factory([FONTS / name for name in ('advfont1.ffu', 'msgfont.ffu')])
    plan, rows = plans(coverage, databases, measure)
    saved = OUT / '全文补译记录.json'
    save(saved, rows)
    glyphs = verify_fonts(FONTS, ''.join((part for targets in plan.values() for part in targets.values())))
    replacements = prepare(base_files, plan)
    progress(f'已补译 {len(rows)} 项可显示文本，覆盖 {len(plan)} 个脚本；开始封包与独立回读。')
    with zipfile.ZipFile(PREVIOUS_ARCHIVE) as previous:
        ips = previous.read(PREVIOUS_PATCH)
        inherited = {name: previous.read(name) for name in previous.namelist() if '/' not in name and name not in ('安装说明.txt', 'SHA256SUMS.txt')}
    manifest = {PATCH: baseline['payloads'][PREVIOUS_PATCH]}
    paths = dict(base_files)
    for name, edits in replacements.items():
        path = OUT / 'cpk' / name
        path.parent.mkdir(exist_ok=True)
        action = verify_cpk if path.exists() else repack
        action(base_files[name], path, edits)
        paths[name] = path
    manifest.update({PREFIX + name: file_sha(path) for name, path in paths.items()})
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as package:
        for name, path in paths.items():
            package.write(path, PREFIX + name)
        package.writestr(PATCH, ips)
        for name, data in inherited.items():
            package.writestr(name, data)
        package.write(saved, saved.name)
        package.write(AUDIT / 'source_to_v024.json', '原生文本覆盖盘点.json')
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ v{VERSION}\n适用日文版 1.0.0，标题 ID：{TITLE}{_ptp_config.value('text_data_19bd5db1ec')}")
    checked = verify_archive(base_files, replacements, plan, manifest, ips)
    capture_fix = [row for row in rows if row['script'] == 'SCRIPT/100' and row['command'] == '0x21d20']
    assert len(capture_fix) == 2
    save(OUT / 'independent_verification.json', dict(status='independent_readback_pass', archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), title_id=TITLE, version=VERSION, payloads=manifest, checked=checked, scan=inventory, counts=Counter((row['role'] for row in rows)), glyphs_per_font=glyphs, eden_capture='.screenshots/Mouju_20261123_213804_coverage.png', eden_capture_fix=capture_fix, runtime_tested=False))
if __name__ == '__main__':
    if sys.argv[1:] != ['--deliver']:
        main()
    deliver(output=OUT, version=VERSION, archive=ARCHIVE, exefs_prefix=EXEFS_PREFIX, report_label='MoujuFullText')
