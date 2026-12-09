#!/usr/bin/env python3
"""Read-only invariants for title-adapter choice exports; no engine assumptions."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

SCHEMA = {
    'schema': 1,
    'forbidden_display_markers': ['<INTERNAL>'],
    'scripts': [{
        'id': 'scenario-and-tested-condition',
        'label_resolution': 'first',
        'original_labels': [{'key': 'route_alpha', 'line': 100}],
        'candidate_labels': [{'key': 'route_alpha', 'line': 100}],
        'choices': [{
            'id': 'record_7', 'original_target': 'route_alpha',
            'candidate_target': 'route_alpha',
            'baseline_display': {'language_a': '前进', 'language_b': '前进'},
            'candidate_display': {'language_a': '前进', 'language_b': '前进'},
            'original_extra_args': ['background_key'],
            'candidate_extra_args': ['background_key'],
            'original_enabled': True, 'candidate_enabled': True,
            'disabled_evidence': ''
        }]
    }]
}


class ContractError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ContractError(message)


def display_values(value, where):
    if isinstance(value, str):
        return [value]
    require(isinstance(value, dict) and bool(value), f'{where}: expected string or language-to-string object')
    require(all(isinstance(k, str) and k and isinstance(v, str) for k, v in value.items()),
            f'{where}: invalid display language/value')
    return list(value.values())


def labels(value, where):
    require(isinstance(value, list), f'{where}: expected label array')
    result = defaultdict(list)
    for item in value:
        require(isinstance(item, dict), f'{where}: invalid label')
        key, line = item.get('key'), item.get('line')
        require(isinstance(key, str) and bool(key), f'{where}: empty/invalid key')
        require(type(line) is int and line >= 0, f'{where}: invalid line')
        result[key].append(line)
    return result


def verify(document):
    require(isinstance(document, dict) and type(document.get('schema')) is int
            and document['schema'] == 1, 'Expected choice contract schema 1')
    scripts = document.get('scripts')
    require(isinstance(scripts, list) and bool(scripts), 'Expected nonempty scripts array')
    markers = document.get('forbidden_display_markers', [])
    require(isinstance(markers, list) and all(isinstance(m, str) and m for m in markers), 'Invalid marker list')
    ids, count, duplicate_targets, disabled_missing = set(), 0, 0, []
    for script in scripts:
        require(isinstance(script, dict), 'Invalid script record')
        sid = script.get('id')
        require(isinstance(sid, str) and sid and sid not in ids, 'Invalid/duplicate script ID')
        ids.add(sid)
        resolution = script.get('label_resolution')
        require(resolution in ('first', 'unique'), f'{sid}: declare first or unique label resolution')
        original = labels(script.get('original_labels'), f'{sid}/original_labels')
        candidate = labels(script.get('candidate_labels'), f'{sid}/candidate_labels')
        require(script['original_labels'] == script['candidate_labels'], f'{sid}: label sequence/order changed')
        choices = script.get('choices')
        require(isinstance(choices, list), f'{sid}: expected choices array')
        cids = set()
        for choice in choices:
            require(isinstance(choice, dict), f'{sid}: invalid choice record')
            cid = choice.get('id')
            require(isinstance(cid, str) and cid and cid not in cids, f'{sid}: invalid/duplicate choice ID')
            cids.add(cid)
            where = f'{sid}/{cid}'
            target, actual = choice.get('original_target'), choice.get('candidate_target')
            require(isinstance(target, str) and target, f'{where}: invalid original target')
            require(target == actual, f'{where}: original target changed')
            for field in ('baseline_display', 'candidate_display'):
                require(field in choice, f'{where}: missing {field}')
                display_values(choice[field], where+'/'+field)
            require(choice['baseline_display'] == choice['candidate_display'], f'{where}: frozen display changed')
            require(not any(m in s for s in display_values(choice['candidate_display'], where) for m in markers),
                    f'{where}: internal marker leaked into display')
            require(isinstance(choice.get('original_extra_args'), list)
                    and isinstance(choice.get('candidate_extra_args'), list), f'{where}: missing extra-argument arrays')
            require(json.dumps(choice['original_extra_args'], ensure_ascii=False, sort_keys=True, allow_nan=False)
                    == json.dumps(choice['candidate_extra_args'], ensure_ascii=False, sort_keys=True, allow_nan=False),
                    f'{where}: extra arguments changed')
            enabled, new_enabled = choice.get('original_enabled'), choice.get('candidate_enabled')
            require(type(enabled) is bool and type(new_enabled) is bool, f'{where}: supply resolved Boolean enable flags')
            require(enabled == new_enabled, f'{where}: enabled state changed')
            if not original[target]:
                evidence = choice.get('disabled_evidence')
                require(not enabled and isinstance(evidence, str) and bool(evidence.strip()),
                        f'{where}: missing target requires original disabled-state evidence')
                disabled_missing.append({'script': sid, 'choice': cid, 'target': target, 'evidence': evidence})
            else:
                require(candidate[target], f'{where}: candidate target missing')
                if len(original[target]) > 1:
                    require(resolution == 'first', f'{where}: ambiguous target under unique resolution')
                    duplicate_targets += 1
                require(original[target][0] == candidate[target][0], f'{where}: destination changed')
            count += 1
    require(count > 0, 'No choices supplied')
    return {'status': 'PASS', 'scripts': len(ids), 'choices': count,
            'duplicate_first_match_choices': duplicate_targets,
            'documented_original_disabled_missing_targets': disabled_missing,
            'scope': 'supplied extracted contract only; no game parser or runtime test'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', nargs='?', type=Path)
    parser.add_argument('--schema', action='store_true', help='print a synthetic export example')
    args = parser.parse_args()
    if args.schema:
        print(json.dumps(SCHEMA, ensure_ascii=False, indent=2))
        return
    if args.input is None:
        parser.error('input is required unless --schema is used')
    try:
        document = json.loads(args.input.read_text(encoding='utf-8-sig'))
        print(json.dumps(verify(document), ensure_ascii=False, indent=2))
    except (ContractError, OSError, UnicodeError, json.JSONDecodeError) as error:
        parser.exit(1, f'Choice contract failed: {error}\n')


if __name__ == '__main__':
    main()
