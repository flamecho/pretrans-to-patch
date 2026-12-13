"""Build the second full-text pass for fixed display tables and native literals."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import hashlib
import shutil
import struct
import sys
import zipfile
from build_mouju_full_repair import ARCHIVE as PREVIOUS_ARCHIVE, OUT as PREVIOUS_OUT, PATCH as PREVIOUS_PATCH, members
from build_mouju_snow_repair import verify_fonts
from build_mouju_window_repair import deliver
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from mouju_display_translations import ACTORS
from mouju_full_inventory import KANA
from mouju_memo import value, verify_table, wrap_body
from mouju_memo_layout import MemoLayout, layouts
from mouju_prompt_center import ips_records
from mouju_table_text import AFTER, CHAPTERS, DAILY, FRANZ, INVITES, MUSIC
from repair_mouju_display import DATABASE, NAMES, PREFIX, TITLE, WORK, progress, readjson, save, translation_table
VERSION = '0.2.6'
OUT = WORK / f'repair_v{VERSION}'
ARCHIVE = OUT / PREVIOUS_ARCHIVE.name.replace('v0.2.5', 'v' + VERSION)
PATCH = PREVIOUS_PATCH.replace('_025/', '_026/')
EXEFS_PREFIX = PATCH.rsplit('/', 1)[0] + '/'
FLOWER, SNOW = NAMES[:2]
FONTS = WORK / 'repair_v0.2.1/fonts'
DIARY_WINDOW = 350
NATIVE = {2530910: ('二人、共に─', '两人相伴——'), 2547998: ('新しいセーブデータ', '新建存档')}

def positions(blob, stride):
    count, start = struct.unpack_from('<II', blob)
    assert start == 8 and len(blob) == start + stride * count
    return range(start, len(blob), stride)

def names(source):
    for name, target in ACTORS.items():
        if name in source:
            return source.replace(name, target)
    return source

def dossier(archive, cpk, entries, exact, advance):
    rows, changed, assemblies = ([], {}, [])
    root = 'script/' if archive == FLOWER else 'SCRIPT/'

    def select(number):
        file = root + str(number)
        blob = cpk.raw(entries[file])
        changed[file] = (blob, bytearray(blob))
        return (file, blob)

    def write(file, at, size, target, role, origin='补译：原生文本表及剧情上下文'):
        original, result = changed[file]
        source = value(original, at, size)
        assert not KANA.search(target) and '\x00' not in target
        assert source.count('**') == target.count('**') or role in ('回顾正文', '故事简介')
        if target == source:
            return
        payload = target.encode('utf-8') + b'\x00'
        assert len(payload) <= size, (file, at, target, size)
        result[at:at + size] = payload.ljust(size, b'\xff')
        rows.append(dict(archive=archive, file=file, field=at, capacity=size, source=source, target=target, role=role, origin=origin))

    def labels(number, stride, offset, capacity, targets, role):
        file, blob = select(number)
        for at, target in zip(positions(blob, stride), targets, strict=True):
            write(file, at + offset, capacity, target, role)

    def prose(number, stride, offset, targets, role, width, consecutive=0):
        file, blob = select(number)
        groups = defaultdict(list)
        for index, at in enumerate(positions(blob, stride)):
            group, = struct.unpack_from('<H', blob, at)
            if consecutive:
                group, line = divmod(index, consecutive)
                assert struct.unpack_from('<H', blob, at)[0] == line
            groups[group].append(at + offset)
        assert list(groups) == list(range(len(targets)))
        for index, target in enumerate(targets):
            group = groups[index]
            source = ''.join((value(blob, at, 72) for at in group))
            candidates = exact.get(source, ())
            if len(candidates) == 1:
                candidate, = candidates
                if not KANA.search(candidate) and candidate.count('**') == source.count('**'):
                    target = candidate
                    origin = '本作人工校对 SQLite rengong'
                else:
                    origin = '补译：原文及相邻剧情'
            else:
                origin = '补译：原文及相邻剧情'
            assert source.count('**') == target.count('**'), (file, index, source, target)
            wrapped = wrap_body(target, len(group), MemoLayout(width, len(group), advance))
            assert ''.join(wrapped) == target and all((advance(line) <= width + 1e-06 for line in wrapped))
            for at, line in zip(group, wrapped, strict=True):
                write(file, at, 72, line, role, origin)
            assemblies.append(dict(archive=archive, file=file, index=index, source=source, target=target, rows=wrapped, origin=origin, width_budget=width, max_width=max(map(advance, wrapped))))
    if archive == FLOWER:
        cast = [ACTORS[name] for name in ('マティアス', 'アルフレート', 'ルシア', 'エリク', 'クラウス', 'シルビオ')]
        labels(14, 50, 0, 40, ['共通', *cast], '回顾分类')
        file, blob = select(15)
        for at in positions(blob, 112):
            chapter = value(blob, at + 2, 16)
            heading = value(blob, at + 18, 56)
            write(file, at + 2, 16, '第' + chapter, '回顾章节')
            write(file, at + 18, 56, names(heading).replace(chapter, '第' + chapter), '回顾标题')
        prose(16, 76, 4, CHAPTERS, '回顾正文', DIARY_WINDOW)
        labels(18, 74, 0, 36, MUSIC, '音乐鉴赏')
        animals = ('狮子', '狼', '鸭子', '兔子', '老鼠', '猫')
        labels(19, 168, 4, 68, [f'通关{name}路线' for name in cast] * 2 + [f'成功抚摸{animal}' for animal in animals], '解锁条件')
    else:
        prose(18, 80, 4, FRANZ, '回顾正文', DIARY_WINDOW)
        labels(21, 74, 0, 36, MUSIC, '音乐鉴赏')
        for number, stride, offset, size, jp, zh in ((22, 74, 2, 68, 'ＳＳ', '支线'), (27, 410, 6, 48, '後日談', '后日谈')):
            file, blob = select(number)
            for at in positions(blob, stride):
                write(file, at + offset, size, names(value(blob, at + offset, size)).replace(jp, zh), '故事标题')
        labels(25, 246, 6, 48, ('【舞会请柬】', '【光夜祭请柬】'), '故事标题')
        prose(26, 74, 2, INVITES, '故事简介', DIARY_WINDOW, consecutive=5)
        prose(28, 80, 4, AFTER, '故事简介', DIARY_WINDOW)
        file, blob = select(29)
        for at in positions(blob, 218):
            heading = value(blob, at + 10, 64)
            title = value(blob, at + 74, 76)
            target = names(heading).replace('との思い出', '的回忆').replace('ExSideStory2', '额外支线２')
            write(file, at + 10, 64, target, '回忆标题')
            target = names(title).replace('デート', '约会').replace('日記', '日记').replace('イベント', '事件').replace('女の子', '女孩')
            write(file, at + 74, 76, target, '回忆章节')
        file, blob = select(31)
        for at, target in zip(positions(blob, 260), DAILY, strict=True):
            original = value(blob, at + 2, 256)
            used = target.replace('|', '\n')
            assert used.count('\n') == original.count('\n') and max(map(advance, used.splitlines())) <= DIARY_WINDOW
            write(file, at + 2, 256, used, '日常语音字幕')
    for file, (before, after) in changed.items():
        verify_table(before, after, [row for row in rows if row['file'] == file])
    return ({file: bytes(after) for file, (before, after) in changed.items() if before != after}, rows, assemblies)

def native_literals(ips):
    image = (WORK / 'main.flat').read_bytes()
    records = ips_records(ips)
    before = dict(records)
    for address, (source, text) in NATIVE.items():
        original = source.encode('utf-8') + b'\x00'
        assert image[address:address + len(original)] == original
        payload = text.encode('utf-8') + b'\x00'
        assert len(payload) <= len(original)
        records[address] = payload.ljust(len(original), b'\x00')
    assert all((records[address] == payload for address, payload in before.items()))
    assert set(records) - set(before) == set(NATIVE)
    patched = bytearray(b'PATCH')
    last = 0
    for address, payload in sorted(records.items()):
        assert last <= address
        patched.extend((address + 256).to_bytes(3, 'big') + len(payload).to_bytes(2, 'big') + payload)
        last = address + len(payload)
    patched.extend(b'EOF')
    assert ips_records(patched) == records
    return bytes(patched)

def main():
    OUT.mkdir(exist_ok=True)
    baseline = readjson(PREVIOUS_OUT / 'independent_verification.json')
    assert baseline['title_id'] == TITLE and file_sha(PREVIOUS_ARCHIVE) == baseline['archive_sha256']
    paths = {name: PREVIOUS_OUT / 'readback' / name for name in NAMES}
    assert all((file_sha(path) == baseline['payloads'][PREFIX + name] for name, path in paths.items()))
    original_paths = dict(paths)
    book, = DATABASE.glob('*猛獣使い*校对*.zip')
    exact, _ = translation_table(book)
    measure = layouts(FONTS)[FLOWER].advance
    replacements, rows, groups = ({}, [], [])
    for archive in (FLOWER, SNOW):
        cpk, entries = members(paths[archive])
        try:
            output, events, assembled = dossier(archive, cpk, entries, exact, measure)
        finally:
            cpk.f.close()
        edits = {}
        for file, payload in output.items():
            path = OUT / 'edits' / archive / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
            edits[file] = path
        replacements[archive] = edits
        rows.extend(events)
        groups.extend(assembled)
    assert len(groups) == 56
    glyphs = verify_fonts(FONTS, ''.join((row['target'].replace('\n', '') for row in rows)) + ''.join((target for _, target in NATIVE.values())))
    save(OUT / '独立文本补译记录.json', dict(fields=rows, groups=groups, native_literals={hex(address): texts for address, texts in NATIVE.items()}))
    progress(f'独立文本表已补译 {len(rows)} 个字段、{len(groups)} 段章回及故事简介和 2 条原生字符串；开始封包回读。')
    for archive, edits in replacements.items():
        path = OUT / 'cpk' / archive
        path.parent.mkdir(exist_ok=True)
        action = verify_cpk if path.exists() else repack
        action(paths[archive], path, edits)
        paths[archive] = path
    with zipfile.ZipFile(PREVIOUS_ARCHIVE) as previous:
        ips = native_literals(previous.read(PREVIOUS_PATCH))
        inherited = {name: previous.read(name) for name in previous.namelist() if '/' not in name and name not in ('安装说明.txt', 'SHA256SUMS.txt')}
    manifest = {PREFIX + name: file_sha(path) for name, path in paths.items()}
    manifest[PATCH] = hashlib.sha256(ips).hexdigest()
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as package:
        for name, path in paths.items():
            package.write(path, PREFIX + name)
        for name, data in inherited.items():
            package.writestr(name, data)
        package.write(OUT / '独立文本补译记录.json', '独立文本补译记录.json')
        package.writestr(PATCH, ips)
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ v{VERSION}\n适用日文版 1.0.0，标题 ID：{TITLE}{_ptp_config.value('text_data_b9c3867d36')}")
    folder = OUT / 'readback'
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as package:
        assert {name for name in package.namelist() if name.startswith('atmosphere/')} == set(manifest)
        assert package.read(PATCH) == ips
        assert dict((line.split('  ', 1)[::-1] for line in package.read('SHA256SUMS.txt').decode('ascii').splitlines())) == manifest
        for archive in NAMES:
            with package.open(PREFIX + archive) as source, (folder / archive).open('wb') as target:
                shutil.copyfileobj(source, target, 8 * 1024 * 1024)
            assert file_sha(folder / archive) == manifest[PREFIX + archive]
    for archive, edits in replacements.items():
        verify_cpk(original_paths[archive], folder / archive, edits)
        source, before = members(original_paths[archive])
        patched, after = members(folder / archive)
        try:
            for file in edits:
                verify_table(source.raw(before[file]), patched.raw(after[file]), [row for row in rows if row['archive'] == archive and row['file'] == file])
        finally:
            source.f.close()
            patched.f.close()
    save(OUT / 'independent_verification.json', dict(status='independent_readback_pass', title_id=TITLE, version=VERSION, archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), payloads=manifest, baseline_version=baseline['version'], previous_story_validation=baseline['checked'], counts=Counter((row['role'] for row in rows)), tables=sum(map(len, replacements.values())), dialogue_counts=baseline['counts'], glyphs_per_font=glyphs, eden_capture=baseline['eden_capture'], eden_capture_fix=baseline['eden_capture_fix'], runtime_tested=False))
if __name__ == '__main__':
    if sys.argv[1:] != ['--deliver']:
        main()
    deliver(output=OUT, version=VERSION, archive=ARCHIVE, exefs_prefix=EXEFS_PREFIX, report_label='MoujuTableFullText')
