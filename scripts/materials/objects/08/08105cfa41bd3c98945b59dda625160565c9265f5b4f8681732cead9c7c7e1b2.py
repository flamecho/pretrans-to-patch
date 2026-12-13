"""Build GHP's complete-message, font, name and system-text repair candidate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import struct
import zipfile
from prepare_ghp_translation import ghp
from ghp_stcm_rewrite import aligned, layout, render, u
from ghp_repair_probe import literals, raw_commands
from ghp_font_repair import build_font, preview, FONT
from USER_SUPPLIED_GITHUB_TOKEN import nameplate, ui_text, SYSTEM, NAME_ENTRY, OPTION, HELP, GAME, CORE
from ghp_menu_labels import LABEL_REFS, menu_label
from prepare_bws_translation import translation_table, norm
from stcm_typed_rewrite import rewrite as typed_rewrite, verify as typed_verify
from gstl_native import read as gstl_read, rewrite as gstl_rewrite
from build_bws_patch import CPK, repack
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_72681a3b73')
OUT = WORK / 'repair_v0.2.0'
TID = '01002AB02254C000'
PREFIX = f'atmosphere/contents/{TID}/romfs/'
EXEFS_PREFIX = 'atmosphere/exefs_patches/GHP_zh_020/'
MARKER = '~GH~'
FD_MARKER = '~GF~'
MACRO = re.compile('#[A-Za-z_0-9]+\\[[^\\]]*\\]')
JP = re.compile('[\\u3040-\\u30ff]')
FRAGMENTS = _ptp_config.value('fragments_9fad0bf5b5')
for n in (1, 2, 8, 9, 10, 11, 12):
    FRAGMENTS[str(n).translate(str.maketrans('0123456789', '０１２３４５６７８９')) + '月'] = str(n) + '月'
for n in range(1, 5):
    FRAGMENTS[str(n).translate(str.maketrans('0123456789', '０１２３４５６７８９')) + '週'] = '第' + str(n) + '周'

def message_marker(file, fd_layout):
    return FD_MARKER if fd_layout and file.startswith('STORY_02/') else MARKER

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def save(name, value):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def checkpoint(text):
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_fc0cc8ac57')).open('a', encoding='utf-8') as f:
        f.write('\n- ' + stamp + '：' + text + '\n')
    (WORK / 'repair_current_progress.txt').write_text(stamp + '：' + text + '\n', encoding='utf-8')

def choose(exact, normalized, source, fallback):
    hits = exact.get(source, set()) or normalized.get(norm(source), set())
    if len(hits) == 1:
        target = next(iter(hits))
        if not JP.search(target) and sorted(MACRO.findall(source)) == sorted(MACRO.findall(target)):
            return (target, '本作 NS SQLite rengong')
    return (fallback, '结合上下文补译；角色名沿用本作人工正文')

def shifted(original, targets):
    ends, deltas = ([], [])
    total = 0
    for field, target in sorted(targets.items()):
        before = u(original, field + 12)
        after = len(target.encode('utf-8')) + 4 & ~3
        total += after - before
        ends.append(field + 16 + before)
        deltas.append(total)

    def position(p):
        index = bisect_right(ends, p) - 1
        return p + (deltas[index] if index >= 0 else 0)
    return position

def rewrite_script(original, values, noops):
    before, refs = layout(original)
    middle, proof = typed_rewrite(original, values)
    actual, independent = typed_verify(original, middle, values)
    assert actual == values
    position = shifted(original, values)
    output = bytearray(middle)
    for old_at in sorted(noops):
        at = position(old_at)
        op, count, size = before[old_at]
        assert 4096 <= op < 1073741824 and count == 1
        assert u(original, old_at - 4) == 1
        assert u(output, at) == position(op)
        struct.pack_into('<I', output, at, 60)
        struct.pack_into('<I', output, at - 4, 0)
    after, after_refs = layout(output)
    assert len(before) == len(after)
    assert after_refs == [position(p) for p in refs if p not in noops]
    restored = bytearray(output)
    for old_at in noops:
        struct.pack_into('<I', restored, position(old_at), position(u(original, old_at)))
        struct.pack_into('<I', restored, position(old_at - 4), 1)
    assert restored == middle
    typed_verify(original, bytes(restored), values)
    proof.update(noops=len(noops), byte_exact_undo=True, output_references=len(after_refs))
    return (bytes(output), proof, position)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    checkpoint('GHP v0.2.0构建中：完整点击消息保留动态姓名与样式，原生运行时排字；补译姓名和实际系统文字。尚未交付、未启动游戏。')
    exact, normalized = translation_table(next(Path(_ptp_config.value('input_82620605d4')).glob('*Glass Heart Princess*.zip')))
    grouped = aligned(WORK)
    inputs = {}
    for path in (WORK / 'scripts').rglob('*.DAT'):
        key = path.relative_to(WORK / 'scripts').as_posix()
        if '/init/' not in key:
            blob = path.read_bytes()
            inputs[key] = (blob, ghp.scan_nodes(blob))
    kinds = ghp.classify_global([nodes for blob, nodes in inputs.values()])
    values = defaultdict(dict)
    noops = defaultdict(set)
    supplements = []
    messages = []
    events = []
    stats = Counter()
    for (archive, filename), rows in grouped.items():
        key = archive + '/' + filename
        blob, nodes = inputs[key]
        commands, _ = layout(blob)
        starts = list(commands)
        for row in rows:
            parts = render(row, events)
            text = ''.join(parts)
            body = row['records'][0][3] == 'TEXT'
            if body:
                field = row['records'][0][0]
                values[key][field] = MARKER + text
                first_owner = starts[bisect_right(starts, field) - 1]
                for other_field, original, k, role in row['records'][1:]:
                    values[key][other_field] = ''
                    owner = starts[bisect_right(starts, other_field) - 1]
                    if owner != first_owner:
                        assert commands[owner][1] == 1
                        noops[key].add(owner)
                messages.append(dict(file=key, source_field=field, text=text, source_slots=len(parts)))
                stats['body_messages'] += 1
            else:
                for record, target in zip(row['records'], parts):
                    values[key][record[0]] = target
                stats['choices'] += 1
    assert stats['body_messages'] == 35241 and stats['choices'] == 768
    assert len(events) == 2
    ui = json.loads((OUT / 'ui_inventory.json').read_text('utf-8'))
    for row in ui:
        source = row['source']
        fallback = ui_text(source)
        target, origin = choose(exact, normalized, source, fallback)
        if target != source:
            values[row['file']][row['field']] = target
            supplements.append(dict(file=row['file'], field=row['field'], role='omitted_' + row['role'].lower(), source=source, translation=target, origin=origin))
            stats['omitted_' + row['role'].lower()] += 1
    for key, (blob, nodes) in inputs.items():
        for start, span, k, ref, source in nodes:
            if kinds[k, ref] != 'NAME':
                continue
            field = start + (36 if k == 3 else 32 + 12 * k) - 16
            target, origin = choose(exact, normalized, source, nameplate(source))
            stats['nameplates_reviewed'] += 1
            if target != source:
                values[key][field] = target
                stats['nameplates_changed'] += 1
                supplements.append(dict(file=key, field=field, role='nameplate', source=source, translation=target, origin=origin))
    for key, (blob, nodes) in inputs.items():
        for row in literals(blob):
            source = row['text']
            if row['op'] == 80 and source in FRAGMENTS:
                target, origin = choose(exact, normalized, source, FRAGMENTS[source])
                values[key][row['field']] = target
                supplements.append(dict(file=key, field=row['field'], role='month_week_and_training_status', source=source, translation=target, origin=origin))
                stats['status_fragments'] += 1
    captions = set()
    for key, (blob, nodes) in inputs.items():
        for row in literals(blob):
            if row['op'] in LABEL_REFS and (not row['text'].startswith('s_')) and re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', row['text']):
                captions.add(row['text'])
    for key, (blob, nodes) in inputs.items():
        for row in literals(blob):
            if row['text'] not in captions or row['field'] in values[key]:
                continue
            source = row['text']
            target, origin = choose(exact, normalized, source, menu_label(source))
            if target == source:
                continue
            values[key][row['field']] = target
            supplements.append(dict(file=key, field=row['field'], role='menu_caption', source=source, translation=target, origin=origin))
            stats['menu_captions'] += 1
    for archive in ('STORY_01', 'STORY_02'):
        key = archive + '/SCRIPT/init/0-init.DAT'
        blob = (WORK / 'scripts' / key).read_bytes()
        for row in literals(blob):
            source = row['text']
            if source not in CORE and source != 'その他':
                continue
            target, origin = choose(exact, normalized, source, nameplate(source))
            role = 'default_name' if source in ('姫乃', '京子') else 'registered_character'
            stats[role + '_reviewed'] += 1
            if target != source:
                values[key][row['field']] = target
            supplements.append(dict(file=key, field=row['field'], role=role, source=source, translation=target, origin=origin))
    tables = {'strSystem.gstr': SYSTEM, 'strNameEntry.gstr': NAME_ENTRY, 'strOption.gstr': OPTION, 'strKeyHelp.gstr': HELP, 'strGame.gstr': GAME}
    table_changes = {}
    table_proof = {}
    legacy = []
    for filename, manual in tables.items():
        source = (WORK / 'ui_source' / filename).read_bytes()
        targets = {}
        for row in gstl_read(source)['rows']:
            key, jp = (row['key'], row['value'])
            if key not in manual:
                if filename == 'strGame.gstr' and JP.search(jp):
                    legacy.append(dict(key=key, value=jp, reason='其他作品遗留表，非GHP角色/玩法'))
                else:
                    assert not JP.search(jp), (filename, key, jp)
                continue
            target, origin = choose(exact, normalized, jp, manual[key])
            assert sorted(re.findall('%[a-z]', jp)) == sorted(re.findall('%[a-z]', target)), (filename, key)
            assert sorted(MACRO.findall(jp)) == sorted(MACRO.findall(target)), (filename, key)
            targets[key] = target
            if target != jp:
                supplements.append(dict(file='SYSTEM/DATABASE/' + filename, key=key, role='system_table', source=jp, translation=target, origin=origin))
                stats['system_table_values'] += 1
        rebuilt, changed = gstl_rewrite(source, targets)
        table_changes['DATABASE/' + filename] = rebuilt
        table_proof[filename] = dict(values=targets, changed=changed)
    required = set()

    def add(text):
        clean = MACRO.sub('', text.replace(MARKER, '')).replace('#n', '')
        required.update((c for c in clean if ord(c) >= 32 and c != '\u200b'))
    for row in messages:
        add(row['text'].replace('#Name[1]', '姬乃').replace('#Name[2]', '京子').replace('#Name[3]', '京子'))
    for records in grouped.values():
        for row in records:
            add(row['translation'])
    for row in supplements:
        add(row['translation'])
    for table in table_proof.values():
        for text in table['values'].values():
            add(text)
    from USER_SUPPLIED_GITHUB_TOKEN import NATIVE
    for text in NATIVE.values():
        add(text)
    add('0123456789ＡＢＣＤＥＦＧＨＩＪ，。！？「」『』（）《》【】＋－×／')
    font_changes, font_infos, fonts = ({}, {}, {})
    (OUT / 'fonts').mkdir(exist_ok=True)
    for label in ('advfont', 'sysfont'):
        packed, font, info = build_font((WORK / 'fonts' / (label + '.ffu')).read_bytes(), required, label)
        font_changes['WINDOW/FONT/' + label + '.ffu'] = packed
        font_infos[label] = info
        fonts[label] = font
        (OUT / 'fonts' / (label + '.ffu')).write_bytes(packed)
        print('FONT PASS', label, info['glyphs'], info['native'], flush=True)
    preview(fonts, OUT / 'font_preview.png')
    save('font_proof.json', font_infos)
    save('required_characters.json', sorted(required))
    save('supplements.json', supplements)
    save('table_proof.json', table_proof)
    save('legacy_game_table_records.json', legacy)
    save('messages.json', messages)
    save('adaptations.json', events)
    replacements = {name: {} for name in ('STORY_01', 'STORY_02', 'SYSTEM')}
    replacements['SYSTEM'].update(table_changes)
    replacements['SYSTEM'].update(font_changes)
    script_infos = {}
    checkpoint('GHP两份字库及全部补译目标已生成并通过原生UTF8/尺寸读取；继续完整消息脚本回写和最终ZIP独立核验，尚未交付。')
    (OUT / 'scripts').mkdir(exist_ok=True)
    for key, targets in sorted(values.items()):
        source = (WORK / 'scripts' / key).read_bytes()
        patched, proof, position = rewrite_script(source, targets, noops[key])
        archive, filename = key.split('/', 1)
        replacements[archive][filename] = patched
        path = OUT / 'scripts' / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(patched)
        script_infos[key] = dict(proof, source_sha256=sha(source), output_sha256=sha(patched), targets=targets, noops=sorted(noops[key]))
        for row in messages:
            if row['file'] == key:
                row['output_field'] = position(row['source_field'])
        print('SCRIPT PASS', key, len(targets), len(noops[key]), flush=True)
    save('messages.json', messages)
    save('script_proof.json', script_infos)
    (OUT / 'cpk').mkdir(exist_ok=True)
    cpks = {}
    for archive in replacements:
        cpks[archive + '.CPK'] = repack(WORK / 'resources' / (archive + '.CPK'), OUT / 'cpk' / (archive + '.CPK'), replacements[archive])
        print('CPK PASS', archive, cpks[archive + '.CPK'], flush=True)
    native = json.loads((OUT / 'native/build.json').read_text('utf-8'))
    ips = OUT / 'native' / (native['build_id'] + '.ips')
    archive_path = OUT / 'Glass Heart Princess for Nintendo Switch_简体中文修复测试补丁_v0.2.0.zip'
    assert not archive_path.exists(), archive_path
    summary = dict(version='0.2.0', title_id=TID, counts=dict(stats), fonts=font_infos, scripts=len(script_infos), complete_messages=35241, cpk=cpks, native=native, runtime_tested=False)
    payloads = {PREFIX + name: OUT / 'cpk' / name for name in cpks}
    payloads[EXEFS_PREFIX + ips.name] = ips
    with zipfile.ZipFile(archive_path, 'x', zipfile.ZIP_DEFLATED) as z:
        for name, path in payloads.items():
            z.write(path, name)
        z.writestr('校验报告.json', json.dumps(summary, ensure_ascii=False, indent=2))
        z.writestr('补译清单.json', json.dumps(supplements, ensure_ascii=False, indent=2))
        z.writestr('安装说明.txt', f"Glass Heart Princess for Nintendo Switch 简体中文修复测试补丁 v0.2.0\n标题ID：{TID}{_ptp_config.value('text_data_fcb826d3c5')}")
        z.write(FONT.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((sha(path.read_bytes()) + '  ' + name + '\n' for name, path in payloads.items())))
    summary.update(archive=str(archive_path), archive_sha256=sha(archive_path.read_bytes()), archive_bytes=archive_path.stat().st_size)
    save('build_summary.json', summary)
    print('BUILD PASS', summary['archive_sha256'], archive_path, flush=True)
if __name__ == '__main__':
    main()
