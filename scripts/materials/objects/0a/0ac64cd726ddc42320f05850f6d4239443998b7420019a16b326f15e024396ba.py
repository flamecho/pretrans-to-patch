"""Translate audited screen literals without recompiling Squirrel instructions."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import copy
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ROOT = WORK / 'production_script_literals_20261204_r2'
sys.path.insert(0, _ptp_config.value('input_1925014f13'))
import sqparse
TRANSLATIONS = _ptp_config.value('translations_5e468c8f6a')

class SpanObject(tuple):

    def __new__(cls, obj, start, end):
        value = super().__new__(cls, obj)
        value.start, value.end = (start, end)
        return value
original_read_obj = sqparse.read_obj

def traced_read_obj(reader):
    start = reader.p
    result = original_read_obj(reader)
    return SpanObject(result, start, reader.p)

def parse(data):
    if data[:10] != b'\xfa\xfaRIQS\x01\x00\x00\x00':
        raise ValueError("Not this title's native 1-byte Squirrel closure")
    previous = sqparse.read_obj
    try:
        sqparse.read_obj = traced_read_obj
        reader = sqparse.Reader(data, 10)
        root = sqparse.parse_func(reader)
        reader.tag(b'LIAT')
        if reader.p != len(data):
            raise ValueError('Unparsed Squirrel trailer')
    finally:
        sqparse.read_obj = previous
    return root

def functions(root):
    stack = [('main', root)]
    output = []
    while stack:
        path, f = stack.pop()
        output.append((path, f))
        stack.extend(((f'{path}/{i}:{child.name[1]}', child) for i, child in reversed(list(enumerate(f.funcs)))))
    return output

def main():
    if ROOT.exists():
        raise FileExistsError(ROOT)
    ROOT.mkdir()
    inventory = production.read_json(AUDIT / 'visible_surface_inventory.json')
    items = [x for x in inventory['items'] if x['surface'] == 'system_or_menu_script']
    if len(items) != 49:
        raise ValueError('Script inventory count drift')
    by_file = {}
    for item in items:
        match = re.fullmatch('script/([^:]+):([^:]+)\\.literal\\[(\\d+)\\]', item['location'])
        if not match:
            raise ValueError(item['location'])
        by_file.setdefault(match[1], []).append((item, match[2], int(match[3])))
    proposals, results = ([], [])
    for filename, rows in by_file.items():
        source_path = WORK / 'plain/script_psb' / filename
        source = source_path.read_bytes()
        original = parse(source)
        edits = []
        for item, fname, index in rows:
            matches = [(path, f) for path, f in functions(original) if f.name[1] == fname and index < len(f.literals) and (f.literals[index] == ('str', item['source']))]
            if len(matches) != 1:
                raise ValueError(f'Ambiguous function {filename}/{fname}')
            function_path, function = matches[0]
            obj = function.literals[index]
            if obj[0] != 'str' or obj[1] != item['source']:
                raise ValueError(f"Literal drift {item['location']}")
            target = TRANSLATIONS[obj[1]]
            controls = lambda t: re.findall('%[%A-Za-z]|\\$[A-Za-z]', t)
            if controls(target) != controls(obj[1]):
                raise ValueError(f"Control sequence drift {item['location']}")
            encoded = target.encode('utf-8')
            replacement = source[obj.start:obj.start + 4] + struct.pack('<I', len(encoded)) + encoded
            edits.append((obj.start, obj.end, replacement, function_path, index, target))
            proposals.append({**item, 'target': target, 'provenance': '当前模型逐条补译；未调用翻译API', 'dormant_platform_or_debug_literal': fname in ('checkDiskCapacity', 'checkOk') or 'Xbox' in obj[1] or 'HDD' in obj[1] or ('処理呼び出し' in obj[1])})
        edits.sort()
        if any((a[1] > b[0] for a, b in zip(edits, edits[1:]))):
            raise ValueError('Overlapping string edits')
        parts, p = ([], 0)
        for start, end, replacement, *_ in edits:
            parts += [source[p:start], replacement]
            p = end
        target_data = b''.join([*parts, source[p:]])
        parsed = parse(target_data)
        before_functions, after_functions = (functions(original), functions(parsed))
        if len(before_functions) != len(after_functions):
            raise ValueError('Function count changed')
        expected = {(fname, index): target for _, _, _, fname, index, target in edits}
        for (path, old), (after_path, new) in zip(before_functions, after_functions):
            if path != after_path:
                raise ValueError('Function identities changed')
            for key, value in vars(old).items():
                if key in ('funcs', 'literals', 'instr_pos', 'tail_start'):
                    continue
                if getattr(new, key) != value:
                    raise ValueError(f'Squirrel metadata/instructions changed: {filename}/{path}/{key}')
            if len(old.literals) != len(new.literals):
                raise ValueError('Literal count changed')
            for i, value in enumerate(old.literals):
                changed = expected.get((path, i))
                if new.literals[i] != (('str', changed) if changed is not None else value):
                    raise ValueError(f'Unexpected literal edit {filename}/{path}/{i}')
        output = ROOT / filename
        output.write_bytes(target_data)
        if output.read_bytes() != target_data:
            raise ValueError('Written script readback differs')
        results.append({'file': filename, 'source_sha256': production.sha(source_path), 'target_sha256': production.sha(output), 'translated_literals': len(rows), 'source_bytes': len(source), 'target_bytes': len(target_data), 'functions_reparsed': len(before_functions), 'changed_instruction_bytes': 0})
    corpus = set(production.read_json(production.CORPUS)['required_characters'])
    missing = sorted({c for x in proposals for c in x['target'] if ord(c) >= 32} - corpus, key=ord)
    output = {'status': 'PASS' if not missing else 'TEXT_PASS_FONT_EXTENSION_REQUIRED', 'records': len(proposals), 'unique_source_translations': len(TRANSLATIONS), 'required_characters_missing_from_current_corpus': missing, 'font_extension_required': bool(missing), 'script_function_or_instruction_changes': 0, 'runtime_tested': False, 'source_iso_modified': False, 'files': results, 'items': proposals}
    production.write_json(AUDIT / 'script_visible_translation_proposals_20261204.json', output)
    print(json.dumps({k: v for k, v in output.items() if k != 'items'}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
