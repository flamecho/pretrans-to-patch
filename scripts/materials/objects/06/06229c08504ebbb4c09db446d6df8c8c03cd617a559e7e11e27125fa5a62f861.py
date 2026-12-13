"""Lossless dialogue-body-only replacements in this title's native script bundle."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import re
import UnityPy
from plan_layout import Metrics, MAXIMUM, MAX_ROWS
from project import *
STAGE = WORK / 'stage/atmosphere/contents' / TITLE / 'romfs'
BASE = WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs'

def slots(text):
    lines = text.splitlines(keepends=True)
    offsets, cursor = ([], 0)
    for line in lines:
        offsets.append(cursor)
        cursor += len(line)
    result, i, ordinal = ([], 0, 0)
    while i < len(lines):
        line = lines[i]
        i += 1
        if re.match('\\s*@talk\\b', line):
            ids = []
            while i < len(lines) and (not lines[i].strip().startswith('@')):
                value = lines[i].strip()
                if value and (not value.startswith((';', '*'))):
                    ids.append(i)
                i += 1
            if ids:
                assert ids == list(range(ids[0], ids[-1] + 1)), ('interleaved non-body line', ids)
                body = [lines[j].rstrip('\r\n') for j in ids]
                last = lines[ids[-1]]
                newline = last[len(last.rstrip('\r\n')):]
                result.append({'kind': 'dialogue', 'ordinal': ordinal, 'lines': body, 'start': offsets[ids[0]], 'end': offsets[ids[-1]] + len(last), 'newline': newline})
                ordinal += 1
        elif re.match('\\s*@choice\\b', line):
            match = re.search('\\btext=(.*?)(?=\\s+file=|;|$)', line.rstrip('\r\n'))
            assert match
            result.append({'kind': 'choice', 'ordinal': ordinal, 'lines': [match[1]]})
            ordinal += 1
    return result

def masked(text):
    """Byte-exact outside each dialogue body's replaceable interval."""
    result, end = ([], 0)
    for row in slots(text):
        if row['kind'] != 'dialogue':
            continue
        result.extend((text[end:row['start']], '\x00BODY\x00'))
        end = row['end']
    result.append(text[end:])
    return ''.join(result).encode('utf-8')

def rebuild(text, script, plans, metrics):
    records = slots(text)
    replacements, audit = ([], [])
    for row in records:
        if row['kind'] != 'dialogue':
            continue
        key = (script, row['ordinal'])
        expected = plans[key]
        flat = ''.join(row['lines'])
        assert flat == expected['text'], key
        lines = expected['lines']
        assert ''.join(lines) == flat and len(lines) <= MAX_ROWS
        assert all((metrics.fits(s) for s in lines))
        for token in re.findall('<[^>]+>|\\[[^\\]]+\\]', flat):
            assert sum((s.count(token) for s in lines)) == flat.count(token), (key, token)
        newline = row['newline']
        assert newline in ('\r\n', '\n')
        value = newline.join(lines) + newline
        replacements.append((row['start'], row['end'], value))
        audit.append({'ordinal': row['ordinal'], 'before_lines': row['lines'], 'after_lines': lines, 'flat_sha256': digest(flat.encode()), 'changed': row['lines'] != lines})
    rebuilt, end = ([], 0)
    for start, stop, value in replacements:
        rebuilt.extend((text[end:start], value))
        end = stop
    rebuilt.append(text[end:])
    output = ''.join(rebuilt)
    assert masked(output) == masked(text), script
    after = slots(output)
    assert [(r['kind'], r['ordinal'], ''.join(r['lines'])) for r in after] == [(r['kind'], r['ordinal'], ''.join(r['lines'])) for r in records], script
    return (output, audit)

def main():
    plans = {(r['script'], r['ordinal']): r for r in load(WORK / 'layout_final.json')}
    assert len(plans) == 36676
    metrics = Metrics()
    env = UnityPy.load(str(BASE / 'Data/StreamingAssets/ab_switch/script'))
    before_objects = {o.path_id: digest(o.get_raw_data()) for o in env.objects}
    outputs, audits, counts = ({}, [], Counter())
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        before = asset.m_Script
        if asset.m_Name.startswith('test'):
            after, changes = (before, [])
        else:
            after, changes = rebuild(before, asset.m_Name, plans, metrics)
        outputs[obj.path_id] = after
        if before != after:
            asset.m_Script = after
            asset.save()
        counts['text_assets'] += 1
        counts['modified_text_assets'] += before != after
        counts['dialogue'] += len(changes)
        counts['changed_dialogue'] += sum((r['changed'] for r in changes))
        counts['choices'] += sum((r['kind'] == 'choice' for r in slots(before)))
        audits.append({'script': asset.m_Name, 'path_id': obj.path_id, 'source_sha256': digest(before.encode()), 'output_sha256': digest(after.encode()), 'outside_bodies_identical': True, 'records': changes})
    assert counts['dialogue'] == 36676 and counts['choices'] == 138
    payload = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(payload)
    for obj in check.objects:
        if obj.type.name == 'TextAsset':
            assert obj.read().m_Script == outputs[obj.path_id]
        else:
            assert digest(obj.get_raw_data()) == before_objects[obj.path_id]
    target = STAGE / 'Data/StreamingAssets/ab_switch/script'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    summary = {'counts': dict(counts), 'payload_sha256': digest(payload), 'scripts': audits, 'flattened_text_identical': True, 'outside_bodies_identical': True, 'choices_and_native_click_boundaries_identical': True, 'storage_rows_max': 3, 'width': MAXIMUM, 'name_limit_tested': 5, 'data_table_stage': 'Built and audited separately by build_data_stage.py', 'runtime_tested': False}
    save(WORK / 'scripts_audit.json', summary)
    save(REPORT / '脚本软换行写入与回读.json', summary)
    progress(f"脚本资源已写入并回读：{counts['dialogue']:,}条对白、138条选项；{counts['changed_dialogue']:,}条对白调整软换行，正文及正文外字节全部保持不变。")
if __name__ == '__main__':
    main()
