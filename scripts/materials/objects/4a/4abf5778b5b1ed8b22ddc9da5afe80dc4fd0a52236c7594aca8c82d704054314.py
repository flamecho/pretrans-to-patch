"""Guarded literal rewrite and display-only name translation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
import re
from pathlib import Path
from build_ledger import source_text, TOKEN
from inventory_text import tokenize
from translation_definitions import NAMES
W = Path(__file__).resolve().parent
BEGIN = '-- SRXREV_ZH_NAME_MAP_BEGIN'
END = '-- SRXREV_ZH_NAME_MAP_END'

def quote(s):
    assert all((ord(c) >= 32 or c in '\n\r\t' for c in s))
    return json.dumps(s, ensure_ascii=False)

def undo_display_adapter(text, member):
    if member == 'script/function.lua':
        a = text.index(BEGIN)
        b = text.index(END, a) + len(END)
        text = text[:a] + text[b:]
        text = text.replace('\tname = ZhDisplayName(name);', '')
    if member == 'script/omake_function.lua':
        text = text.replace('\tlocal displayName = string.gsub(name , "主人公名前" , "@Vs01");', '')
        assert text.count('MsgName(displayName);') == 1
        text = text.replace('MsgName(displayName);', 'MsgName(name);')
    return text

def verify_member(original_text, final_text, member, records, layout):
    normalized = undo_display_adapter(final_text, member)
    old = list(tokenize(original_text))
    new = list(tokenize(normalized))
    assert len(old) == len(new), (member, len(old), len(new))
    by_start = {r['start']: r for r in records}
    checked = 0
    for a, b in zip(old, new):
        assert a['kind'] == b['kind'], (member, a, b)
        record = by_start.get(a['start'])
        expected = layout[record['key']]['text'] if record else a['value']
        assert b['value'] == expected, (member, a['start'], repr(expected), repr(b['value']))
        if record:
            assert a['kind'] == 'str' and TOKEN.findall(expected) == record['controls']
            assert expected.replace('\r', '').replace('\n', '') == record['frozen_translation'].replace('\r', '').replace('\n', '')
            checked += 1
    assert checked == len(records)
    return checked

def main():
    records = json.loads((W / 'translation_ledger_frozen.json').read_text('utf8'))
    needs = json.loads((W / 'layout_needs_review.json').read_text('utf8'))
    assert not needs, needs
    layout = {r['key']: r for r in json.loads((W / 'layout_records.json').read_text('utf8'))}
    assert len(layout) == len(records)
    groups = collections.defaultdict(list)
    for r in records:
        groups[r['member']].append(r)
    changed = []
    verified = 0
    for path in sorted((W / 'source/script').rglob('*.lua')):
        member = path.relative_to(W / 'source').as_posix()
        raw = path.read_bytes()
        text = source_text(path)
        original = text
        rs = groups[member]
        tokens = {t['start']: t for t in tokenize(text) if t['kind'] == 'str'}
        for r in sorted(rs, key=lambda r: r['start'], reverse=True):
            t = tokens[r['start']]
            assert t['end'] == r['end'] and t['value'] == r['source']
            text = text[:r['start']] + quote(layout[r['key']]['text']) + text[r['end']:]
        nl = '\r\n' if '\r\n' in text else '\n'
        if member == 'script/function.lua':
            block = [BEGIN, 'local ZhNameLabels = {']
            block.extend(('    [' + quote(k) + '] = ' + quote(v) + ',' for k, v in sorted(NAMES.items())))
            block += ['}', 'function ZhDisplayName(name)', '    return ZhNameLabels[name] or name', 'end', END]
            needle = 'function MsgName(name)'
            assert text.count(needle) == 1
            text = text.replace(needle, nl.join(block) + nl + needle, 1)
            needle = '\tname = ReplaceCharName(name);'
            assert text.count(needle) == 1
            text = text.replace(needle, '\tname = ZhDisplayName(name);' + nl + needle, 1)
        if member == 'script/omake_function.lua':
            needle = 'function stMsg(id , name , str)'
            assert text.count(needle) == 1
            text = text.replace(needle, needle + nl + '\tlocal displayName = string.gsub(name , "主人公名前" , "@Vs01");', 1)
            assert text.count('MsgName(name);') == 1
            text = text.replace('MsgName(name);', 'MsgName(displayName);', 1)
        if text == original:
            continue
        assert path.name != 'easing.lua'
        output = (b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf8')
        dest = W / 'translated' / member
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(output)
        verified += verify_member(original, output.decode('utf-8-sig'), member, rs, layout)
        changed.append(dict(member=member, original_sha256=hashlib.sha256(raw).hexdigest(), output_sha256=hashlib.sha256(output).hexdigest(), original_bytes=len(raw), output_bytes=len(output), translated_records=len(rs)))
    assert verified == len(records), (verified, len(records))
    result = dict(changed_scripts=len(changed), readback_records=verified, changes=changed, non_target_lexical_tokens_unchanged=True, raw_omake_voice_name_keys_unchanged=True, custom_name_mapping_before_dynamic_substitution=True, legacy_cp932_easing_unchanged=True, runtime_tested=False)
    (W / 'script_report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf8')
    print('SCRIPT BUILD', len(changed), 'members;', verified, 'translated literal records verified')
if __name__ == '__main__':
    main()
