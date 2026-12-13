"""Reflow shipped Chinese fixed-table prose; never retranslate frozen wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import struct
from collections import defaultdict
from plan_layout import WORK, REPORT, split_text, measure, measure_ink
from mouju_memo import TABLES, records, value, verify_table

def main():
    edits = []
    assemblies = []
    unresolved = []

    def apply_group(archive, member, blob, result, group, *, width, scale, rows, role, capacity=72):
        parts = [value(blob, at, capacity) for at in group]
        text = ''.join(parts)
        if not text:
            return
        new, cuts = split_text(text, width / scale, min(rows, len(group)), byte_capacity=capacity)
        ident = {'archive': archive, 'member': member, 'role': role, 'fields': group, 'before': parts, 'width': width, 'scale': scale, 'rows': rows}
        if new is None:
            unresolved.append({**ident, 'text': text})
            return
        new += [''] * (len(group) - len(new))
        assert ''.join(parts) == ''.join(new)
        for at, old, target in zip(group, parts, new, strict=True):
            if old == target:
                continue
            payload = target.encode('utf-8') + b'\x00'
            assert len(payload) <= capacity
            result[at:at + capacity] = payload.ljust(capacity, b'\xff')
            edits.append({'archive': archive, 'file': member, 'field': at, 'capacity': capacity, 'source': old, 'target': target, 'role': role})
        assemblies.append({**ident, 'after': new, 'cuts': cuts, 'max_advance': max(map(measure, new)) * scale, 'max_visible_width': max(map(measure_ink, new)) * scale})
    changed = {}
    for archive, (name_member, member, name_stride, stride, _) in TABLES.items():
        blob = (WORK / 'baseline/members' / archive / member).read_bytes()
        result = bytearray(blob)
        groups = defaultdict(list)
        for at in records(blob, stride, 487 if archive == 'GAME_01.cpk' else 145):
            term, = struct.unpack_from('<H', blob, at)
            groups[term].append(at + 6)
        for term, group in groups.items():
            end = next((i for i, at in enumerate(group) if value(blob, at, 72) == '弗兰茨的手记'), len(group))
            width = 478.08 if archive == 'GAME_01.cpk' else 418.08
            apply_group(archive, member, blob, result, group[:end], width=width, scale=0.86 if archive == 'GAME_01.cpk' else 0.82, rows=min(8, end), role='备忘录释义')
        if result != blob:
            changed[archive, member] = (blob, bytes(result))

    def fixed(archive, number, stride, offset, role, scale=0.82, consecutive=0):
        root = 'script/' if archive == 'GAME_01.cpk' else 'SCRIPT/'
        member = root + str(number)
        blob = (WORK / 'baseline/members' / archive / member).read_bytes()
        result = bytearray(blob)
        count, start = struct.unpack_from('<II', blob)
        assert start == 8 and len(blob) == 8 + count * stride
        groups = defaultdict(list)
        for index, at in enumerate(range(8, len(blob), stride)):
            key = struct.unpack_from('<H', blob, at)[0]
            if consecutive:
                key = index // consecutive
            groups[key].append(at + offset)
        for group in groups.values():
            apply_group(archive, member, blob, result, group, width=525, scale=scale, rows=len(group), role=role)
        if result != blob:
            changed[archive, member] = (blob, bytes(result))
    fixed('GAME_01.cpk', 16, 76, 4, '章节回顾', scale=0.82)
    fixed('GAME_02.cpk', 18, 80, 4, '弗兰茨手记', scale=0.86)
    fixed('GAME_02.cpk', 26, 74, 2, '故事简介', scale=0.85, consecutive=5)
    fixed('GAME_02.cpk', 28, 80, 4, '后日谈简介')
    archive = 'GAME_02.cpk'
    member = 'SCRIPT/31'
    blob = (WORK / 'baseline/members' / archive / member).read_bytes()
    result = bytearray(blob)
    count, start = struct.unpack_from('<II', blob)
    assert len(blob) == 8 + 260 * count
    for at in range(8, len(blob), 260):
        old = value(blob, at + 2, 256)
        text = old.replace('\n', '')
        lines, cuts = split_text(text, 350 / 0.82, 3)
        if lines is None:
            unresolved.append({'archive': archive, 'member': member, 'field': at + 2, 'text': text})
            continue
        target = '\n'.join(lines)
        if old != target:
            payload = target.encode() + b'\x00'
            assert len(payload) <= 256
            result[at + 2:at + 258] = payload.ljust(256, b'\xff')
            edits.append({'archive': archive, 'file': member, 'field': at + 2, 'capacity': 256, 'source': old, 'target': target, 'role': '日常语音字幕'})
    if result != blob:
        changed[archive, member] = (blob, bytes(result))
    for (archive, member), (before, after) in changed.items():
        verify_table(before, after, [r for r in edits if (r['archive'], r['file']) == (archive, member)])
        path = WORK / 'final/members' / archive / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(after)
    for name, rows in (('table_layout_edits.json', edits), ('table_layout_groups.json', assemblies), ('table_layout_unresolved.json', unresolved)):
        (WORK / 'final' / name).write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('table_changed_members', len(changed), 'fields', len(edits), 'groups', len(assemblies), 'unresolved', len(unresolved), flush=True)
if __name__ == '__main__':
    main()
