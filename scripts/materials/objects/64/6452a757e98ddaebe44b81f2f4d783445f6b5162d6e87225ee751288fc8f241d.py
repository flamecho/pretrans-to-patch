"""Find name-dependent dialogue/choice calls and reuse donor choice wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from stcm_layout import layout
from translation_donor import translation_table, norm
from senjou_names import NAME_TRANSLATIONS
from senjou_static import CHAPTER_TRANSLATIONS
from inventory_additional_surfaces import typed_text

def main():
    database = Path(_ptp_config.value('input_dfabde78e6'))
    exact, normalized = translation_table(database)

    def match(source):
        original = source.replace('#n', '')
        value = re.sub('#Name\\[1\\]', 'ラン', original)
        candidates = exact.get(value, set()) or normalized.get(norm(value), set())
        return (next(iter(candidates)), 'sqlite.rengong.context_candidate') if len(candidates) == 1 else (None, None)
    wrappers = []
    definitions = {}
    counts = Counter()
    for path in sorted((HERE / 'original_members/GAME/script').iterdir(), key=lambda p: int(p.name)):
        blob = path.read_bytes()
        if not blob.startswith(b'STCM2L'):
            continue
        commands, _ = layout(blob, 1)
        role_by_target = {}
        for target in {op for op, n, size in commands.values() if 4096 <= op < 1073741824}:
            function = []
            for at in commands:
                if at < target + 4:
                    continue
                if commands[at] == (0, 0, 16):
                    break
                function.append((at, *commands[at]))
            bodies = [(at, n) for at, op, n, size in function if op == 1210]
            options = [(at, n) for at, op, n, size in function if op == 1231]
            if len(bodies) == 6 and all((n == 1 for at, n in bodies)):
                args = [struct.unpack_from('<I', blob, at + 12)[0] for at, _ in bodies]
                if args == [4294967041, 4294967042, 4294967043, 4294967045, 4294967046, 4294967047]:
                    role_by_target[target] = 'name_variant_body'
                    definitions[f'{path.name}:{target:x}'] = {'function': target, 'body_param_indices': [1, 2, 3, 5, 6, 7], 'function_bytes_sha256': __import__('hashlib').sha256(blob[target + 4:function[-1][0] + function[-1][3]]).hexdigest()}
            elif len(options) == 1 and (not bodies):
                at, n = options[0]
                if n == 3 and struct.unpack_from('<3I', blob, at + 12)[0] == 4294967040:
                    role_by_target[target] = 'choice_wrapper'
        for at, (op, n, size) in commands.items():
            kind = role_by_target.get(op)
            if not kind:
                continue
            if kind == 'name_variant_body':
                assert n == 8
                sets = [('default', (1, 2, 3)), ('custom', (5, 6, 7))]
            else:
                assert n == 3
                sets = [('option', (0,))]
            for branch, fields in sets:
                records = []
                for field in fields:
                    header, = struct.unpack_from('<I', blob, at + 12 + field * 12)
                    text = typed_text(blob, header, at + size)
                    assert text is not None
                    length, = struct.unpack_from('<I', blob, header + 12)
                    records.append({'header': header, 'source': text, 'length': length, 'argument': field})
                source = ''.join((row['source'].strip() for row in records))
                if not source:
                    continue
                translation, origin = match(source)
                row = {'file': 'script/' + path.name, 'command': at, 'opcode': op, 'nparams': n, 'role': kind, 'branch': branch, 'source': source, 'records': records, 'translation': translation, 'translation_source': origin}
                wrappers.append(row)
                counts[kind + '/' + branch] += 1
                counts[kind + '/matched'] += translation is not None
    (HERE / 'reports/wrapper_translation_candidates.json').write_text(json.dumps(wrappers, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (HERE / 'reports/wrapper_dispatch_evidence.json').write_text(json.dumps(definitions, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tables = json.loads((HERE / 'reports/table_translation_candidates.json').read_text('utf-8'))
    for row in tables:
        source = row['source']
        if source.startswith('選択肢'):
            if row['column'] == 'title':
                row['translation'] = source.replace('選択肢', '选项', 1)
                row['candidate_match'] = 'model.repeated_choice_heading'
            elif '：' in source:
                prefix, choice = source.split('：', 1)
                target, origin = match(choice)
                if target is not None:
                    row['translation'] = prefix.replace('選択肢', '选项', 1) + '：' + target
                    row['candidate_match'] = 'sqlite.rengong.choice_by_exact_context'
        if source in NAME_TRANSLATIONS and row['translation'] is None:
            row['translation'] = NAME_TRANSLATIONS[source]
            row['candidate_match'] = 'model.contextual_cast_name'
    (HERE / 'reports/extended_table_candidates.json').write_text(json.dumps(tables, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    unique = {}
    for row in tables:
        source = row['source']
        if row['translation'] is None:
            unique.setdefault(source, {'source': source, 'selectors': []})['selectors'].append({key: row[key] for key in ('file', 'row', 'column')})
    pending = [{'id': i, **row} for i, row in enumerate(unique.values())]
    (HERE / 'reports/table_manual_queue.json').write_text(json.dumps(pending, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (HERE / 'reports/extended_matching_summary.json').write_text(json.dumps({'wrapper_counts': dict(counts), 'manual_unique_tables': len(pending)}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'wrapper_counts': dict(counts), 'manual_unique_tables': len(pending), 'manual_wrapper_groups': sum((r['translation'] is None for r in wrappers))}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
