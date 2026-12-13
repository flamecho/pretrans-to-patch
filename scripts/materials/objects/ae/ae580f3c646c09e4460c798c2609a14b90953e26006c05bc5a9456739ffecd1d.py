"""Title-scoped LTE writer: frozen wording, retained commands, physical soft breaks."""
from collections import defaultdict, Counter
import re
from project import *
from extract_visible_records import TAG, ATTR, parse, trim_comment
SPECIAL_CUTS = {'1198:157': 41, '1825:153': 1, '1624:364': 3}

def apply_edits(raw, edits):
    result = raw
    last = len(raw) + 1
    for a, b, value in sorted(edits, reverse=True):
        assert 0 <= a <= b <= len(raw) and b <= last, (a, b, last)
        result = result[:a] + value + result[b:]
        last = a
    return result

def control_signature(raw):
    result = []
    for line in raw.splitlines():
        clean = trim_comment(line)
        for tag in TAG.finditer(clean):
            name = tag.group(1).lower()
            visible = {'case': {'value'}, 'place': {'name'}, 'mobilephone': {'title', 'from'}, 'ruby': {'value'}}.get(name, set())
            token = tag.group(0)
            for attr in reversed(list(ATTR.finditer(token))):
                if attr.group(1) in visible:
                    token = token[:attr.start(2)] + '{VISIBLE}' + token[attr.end(2):]
            result.append(token)
    return result

def main():
    records = json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))
    plans = {r['record']: r for r in json.loads((WORK / 'script_layout_plan.json').read_text('utf8'))}
    inline = {r['record']: r for r in json.loads((WORK / 'inline_alignment.json').read_text('utf8'))}
    assert not json.loads((WORK / 'inline_alignment_pending.json').read_text('utf8'))
    assert not json.loads((WORK / 'script_layout_overflow.json').read_text('utf8'))
    inventory = {r['path_id']: r for r in json.loads((WORK / 'textasset_inventory.json').read_text('utf8'))}
    groups = defaultdict(list)
    for r in records:
        groups[r['path_id']].append(r)
    output_dir = WORK / 'scripts_translated_by_id'
    output_dir.mkdir(exist_ok=True)
    ledger = []
    for pid, rr in groups.items():
        row = inventory[pid]
        raw = Path(row['path']).read_text('utf8')
        fields = [(s['start'], s['end'], r['target']) for r in rr if r['role'] != 'body' for s in r['spans']]
        consumed = set()
        edits = []
        for r in rr:
            if r['role'] != 'body':
                continue
            text = r['target']
            plan = plans[r['id']]
            assert ''.join(plan['lines']) == text, r['id']
            breaks = set()
            position = 0
            for line in plan['lines'][:-1]:
                position += len(line)
                breaks.add(position)
            spans = r['spans']
            a, b = (spans[0]['start'], spans[-1]['end'])
            assert ''.join((raw[s['start']:s['end']] for s in spans)) == r['source']
            if r['id'] in SPECIAL_CUTS:
                cut = SPECIAL_CUTS[r['id']]
                assert len(spans) >= 2 and len(spans[0]['text']) == cut, r['id']
                assert text[:cut] == r['source'][:cut], r['id']
                suffix = {'start': spans[1]['start'], 'end': spans[-1]['end']}
                for left, right in zip(spans[1:], spans[2:]):
                    assert not raw[left['end']:right['start']].strip(), r['id']
                for s, low, high in [(spans[0], 0, cut), (suffix, cut, len(text))]:
                    value = ''.join((('\n' if k in breaks and k > low else '') + text[k] for k in range(low, high)))
                    edits.append((s['start'], s['end'], value))
                continue
            events = []
            comments = []
            source_position = 0
            for s, n in zip(spans, spans[1:]):
                source_position += len(s['text'])
                gap = raw[s['end']:n['start']]
                cleaned = []
                for line in gap.splitlines(keepends=True):
                    plain = trim_comment(line.rstrip('\r\n'))
                    if len(plain) < len(line.rstrip('\r\n')):
                        comments.append(line.rstrip('\r\n')[len(plain):])
                    cleaned.append(plain.ljust(len(line.rstrip('\r\n'))) + line[len(line.rstrip('\r\n')):])
                clean_gap = ''.join(cleaned)
                assert not TAG.sub('', clean_gap).strip(), (r['id'], gap)
                for tag in TAG.finditer(clean_gap):
                    start, end = (s['end'] + tag.start(), s['end'] + tag.end())
                    local = []
                    for fi, (fa, fb, target) in enumerate(fields):
                        if start <= fa <= fb <= end:
                            local.append((fa - start, fb - start, target))
                            consumed.add(fi)
                    events.append({'source_pos': source_position, 'tag': apply_edits(raw[start:end], local)})
            mapped = {}
            if events:
                aligned = inline[r['id']]
                assert len(events) == len(aligned['events']), r['id']
                if r['id'] == '129:146':
                    colour_positions = {2: 1, 4: 2, 5: 3, 6: 3, 7: 3, 8: 4}
                    mapped = {i: colour_positions[e['source_pos']] for i, e in enumerate(events)}
                elif r['id'] == '911:271':
                    cut = text.index('（', 1)
                    mapped = {i: cut for i in range(len(events))}
                else:
                    for pair in aligned['pairs']:
                        if pair['start_event'] is not None:
                            mapped[pair['start_event']] = pair['target_start']
                        if pair['end_event'] is not None:
                            mapped[pair['end_event']] = pair['target_end']
                assert set(mapped) == set(range(len(events))), r['id']
                assert list((mapped[i] for i in range(len(events)))) == sorted(mapped.values()), r['id']
            by_position = defaultdict(list)
            for i, e in enumerate(events):
                by_position[mapped[i]].append(e['tag'])
            out = []
            for k in range(len(text) + 1):
                out.extend(by_position[k])
                if k in breaks:
                    out.append('\n')
                if k < len(text):
                    out.append(text[k])
            edits.append((a, b, ''.join((comment + '\n' for comment in comments)) + ''.join(out)))
        edits.extend((e for i, e in enumerate(fields) if i not in consumed))
        translated = apply_edits(raw, edits)
        assert control_signature(raw) == control_signature(translated), row['name']
        assert [line[line.index('//'):] for line in raw.splitlines() if '//' in line] == [line[line.index('//'):] for line in translated.splitlines() if '//' in line], row['name']
        path = output_dir / f'{pid}.txt'
        path.write_text(translated, encoding='utf8', newline='')
        reread = parse({**row, 'path': str(path)})
        assert len(reread) == len(rr), (pid, len(reread), len(rr))
        for original, final in zip(rr, reread):
            assert (original['id'], original['role']) == (final['id'], final['role']), (pid, original['id'], final['id'])
            assert original['target'] == final['source'], (original['id'], original['target'], final['source'])
            assert original['source'].count('%name%') == final['source'].count('%name%'), original['id']
        ledger.append({'path_id': pid, 'script': row['name'], 'path': str(path), 'fields': len(rr), 'sha256': sha(path), 'control_sequence_identical': True, 'frozen_wording_identical': True})
    save(WORK / 'script_build_ledger.json', ledger)
    log(f'重建{len(ledger)}份剧情脚本：{len(records)}条显示字段独立重新提取，与冻结译文逐字一致；控制标签顺序、分支、语音和姓名宏均核对通过。3处跨控制区保留分段；行高累计验证继续进行。')
if __name__ == '__main__':
    main()
