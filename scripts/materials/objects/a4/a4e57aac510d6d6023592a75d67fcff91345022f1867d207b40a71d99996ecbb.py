"""Freeze wording separately from native soft-line layout and resource encoding."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from stcm_layout import layout
from senjou_names import NAME_TRANSLATIONS, DEFAULT_NAME_FIELDS
from inventory_additional_surfaces import typed_text
DEBUG = _ptp_config.value('debug_73eb0b0dd9')
NATIVE = _ptp_config.value('native_9ca478b60b')

def dump(name, value):
    (HERE / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def debug_translate(text):
    if text in NAME_TRANSLATIONS:
        return NAME_TRANSLATIONS[text]
    value = text
    for source, target in sorted({**NAME_TRANSLATIONS, **DEBUG}.items(), key=lambda x: -len(x[0])):
        value = value.replace(source, target)
    assert not re.search('[ぁ-ヿ]', value), (text, value)
    return value

def main():
    groups = []
    occupied = set()
    controls = []
    for filename in ('aligned_rows.jsonl', 'name_rows.jsonl'):
        for line in (HERE / filename).open(encoding='utf-8'):
            row = json.loads(line)
            source = ''.join((r[4] for r in row['records']))
            target = row['translation']
            if '#Name[1]' in source:
                assert target.count('兰') == source.count('#Name[1]')
                target = target.replace('兰', '#Name[1]')
            if '\t' in source:
                assert row['file'] == 'script/875' and row['records'][0][0] == 267544
                assert target.startswith('「终于明白了吧，')
                target = target.replace(_ptp_config.value('original_text_01078fb98e'), _ptp_config.value('replacement_text_e39e85229c'), 1)
                controls.append({'file': row['file'], 'command': 267544, 'tab': 'between 终于 and 明白; semantic anchor, not proportional offset'})
            fields = []
            for off, op, nargs, end, text in row['records']:
                fields.append({'command': off, 'header': off + 12 + 12 * nargs, 'source': text, 'argument': 0})
                occupied.add((row['file'], fields[-1]['header']))
            groups.append({'file': row['file'], 'role': {'B': 'body', 'O': 'choice', 'N': 'name', 'C': 'chapter'}[row['kind']], 'source': source, 'translation': target, 'records': fields, 'category': row.get('category', 'name'), 'translation_source': row.get('match', 'sqlite.rengong_or_contextual_static_map')})
    wrappers = json.loads((HERE / 'reports/wrapper_translations_authored.json').read_text('utf-8'))
    for row in wrappers:
        records = [dict(record, command=row['command']) for record in row['records']]
        if any(('\t' in r['source'] for r in records)):
            text = row['translation']
            if records[0]['source'].endswith('」\t'):
                text += '\t'
            else:
                anchors = _ptp_config.value('anchors_99559d744f')
                anchor = anchors[row['file'], row['command']]
                assert text.count(anchor) == 1
                text = text.replace(anchor, anchor + '\t', 1)
            row = dict(row, translation=text, source=''.join((r['source'].strip('\u3000 ') for r in records)))
            controls.append({'file': row['file'], 'command': row['command'], 'branch': row['branch'], 'tab': 'Recovered at reviewed semantic boundary and retained physical argument owner'})
        groups.append(dict(row, records=records))
        occupied.update(((row['file'], r['header']) for r in records))
    for row in DEFAULT_NAME_FIELDS:
        groups.append({'file': row['file'], 'role': 'default_name', 'source': row['source'], 'translation': row['translation'], 'translation_source': 'model.contextual_default_name', 'records': [{'command': row['command_offset'], 'header': row['data_offset'] - 16, 'source': row['source'], 'argument': 1}]})
        occupied.add((row['file'], row['data_offset'] - 16))
    extras = []
    classifications = Counter()
    for path in sorted((HERE / 'original_members/GAME/script').iterdir()):
        blob = path.read_bytes()
        if not blob.startswith(b'STCM2L'):
            continue
        commands, _ = layout(blob, 1)
        name = 'script/' + path.name
        for off, (op, nargs, size) in commands.items():
            if op not in (1210, 1231, 1430, 1471):
                continue
            argument = {1210: 0, 1231: 0, 1430: 1, 1471: 1}[op]
            header, = struct.unpack_from('<I', blob, off + 12 + argument * 12)
            text = typed_text(blob, header, off + size)
            if text is None or (name, header) in occupied or (not text):
                continue
            if op == 1471:
                assert name == 'script/0' and text == 'あいえふ'
                target, role = ('艾芙', 'fallback_default_name')
            else:
                target = debug_translate(text)
                role = {1210: 'debug_body', 1231: 'debug_choice', 1430: 'voice_display_label'}[op]
            r = {'file': name, 'role': role, 'source': text, 'translation': target, 'translation_source': 'model.direct.contextual', 'records': [{'command': off, 'header': header, 'source': text, 'argument': argument}]}
            groups.append(r)
            extras.append(r)
            occupied.add((name, header))
    table_rows = json.loads((HERE / 'reports/table_translations_authored.json').read_text('utf-8'))
    native = []
    for row in json.loads((HERE / 'reports/native_utf8_strings.json').read_text('utf-8')):
        if row['text'] in NATIVE:
            target = NATIVE[row['text']]
            assert len(target.encode('utf-8')) <= row['bytes']
            assert target.count('\n') == row['text'].count('\n')
            assert re.findall('%[sd]', target) == re.findall('%[sd]', row['text'])
            native.append(dict(row, source=row['text'], translation=target, translation_source='model.direct.contextual'))
        else:
            assert '%d' in row['text']
    assert len(native) == 14
    for row in groups:
        source_tokens = re.findall('#[A-Za-z]+\\[[^\\]]*\\]', row['source'])
        target_tokens = re.findall('#[A-Za-z]+\\[[^\\]]*\\]', row['translation'])
        assert source_tokens == target_tokens, row
        assert row['source'].count('\t') == row['translation'].count('\t'), row
    out = HERE / 'reports/wording_frozen.jsonl'
    with out.open('w', encoding='utf-8') as stream:
        for i, row in enumerate(groups):
            row['id'] = i
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    dump('extra_display_fields_authored.json', extras)
    dump('native_translations_frozen.json', native)
    dump('wording_freeze_manifest.json', {'groups': len(groups), 'roles': dict(Counter((r['role'] for r in groups))), 'tables': len(table_rows), 'native_prompts': len(native), 'control_recovery': controls, 'wording_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'excluded_diagnostics': 3, 'runtime_tested': False})
    print({'groups': len(groups), 'extras': len(extras), 'tables': len(table_rows), 'native': len(native)})
if __name__ == '__main__':
    main()
