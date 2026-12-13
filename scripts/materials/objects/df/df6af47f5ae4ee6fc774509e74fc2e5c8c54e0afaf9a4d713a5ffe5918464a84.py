"""Rewrite only reviewed soft BODY literals; preserve typed branches/pages."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from bisect import bisect_right
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
OLD = Path(_ptp_config.value('input_e1c8cc0e68'))
sys.path.insert(0, str(ROOT / 'sources'))
sys.path.insert(0, str(OLD / 'adapters'))
sys.path.insert(0, str(OLD / 'sources'))
from intake_and_audit import text_object, progress, sha
from stcm2l_jewelic import layout, rewrite, u
from layout_and_write import encode, decode, measure, native_count, insert_soft_commands
from verify_page_paths import audit
import text_inventory as inventory

def main():
    plan_path = ROOT / 'reports/reviewed_wrap_plan.jsonl'
    signoff = json.loads((ROOT / 'reports/review_signoff.json').read_text('utf-8'))
    assert sha(plan_path) == signoff['reviewed_plan_sha256']
    plans = {row['id']: row for row in map(json.loads, plan_path.read_text('utf-8').splitlines())}
    groups = list(map(json.loads, (ROOT / 'reports/baseline_groups.jsonl').read_text('utf-8').splitlines()))
    by_file = defaultdict(list)
    for group in groups:
        by_file[group['member']].append(group)
    destination = ROOT / 'build/members'
    assert not destination.exists()
    destination.mkdir(parents=True)
    inventory.object_text = text_object
    proofs = []
    for member, records in by_file.items():
        selected = [group for group in records if plans.get(group['stable_id'], {}).get('changed')]
        if not selected:
            continue
        original = (ROOT / 'baseline/scripts' / member.split('/')[1]).read_bytes()
        commands, refs = layout(original)
        starts = list(commands)
        targets, requests, pending = ({}, [], {})
        entry_points = {u(original, pointer) for pointer in refs if u(original, pointer) in commands}
        reused = 0
        for group in selected:
            plan = plans[group['stable_id']]
            assert plan['reviewed'] and group['flat'] == plan['flat']
            fields = group['fields'][:]
            if len(plan['rows']) > len(fields):
                if group['role'] == 'body_variant':
                    call = group['command']
                    args = [u(original, call + 16 + 12 * index) for index in range(commands[call][2])]
                    first = args.index(fields[0])
                    available = args[first:first + 3]
                    assert available[:len(fields)] == fields and len(available) == 3
                    for pointer in available[len(fields):]:
                        assert text_object(original, pointer) == ''
                    reused += len(available) - len(fields)
                    fields = available
                else:
                    owner = starts[bisect_right(starts, fields[-1]) - 1]
                    following = owner + commands[owner][3]
                    while len(fields) < len(plan['rows']) and following in commands and (following not in entry_points):
                        ic, op, count, size = commands[following]
                        if (ic, op, count) != (0, 210, 1):
                            break
                        pointer = u(original, following + 16)
                        if text_object(original, pointer) != '':
                            break
                        fields.append(pointer)
                        reused += 1
                        following += size
                    if len(fields) < len(plan['rows']):
                        owner = starts[bisect_right(starts, fields[-1]) - 1]
                        requests.append((group['stable_id'], owner, len(plan['rows']) - len(fields)))
                        pending[group['stable_id']] = plan['rows'][len(fields):]
            for pointer, text in zip(fields, plan['rows'] + [''] * len(fields)):
                assert pointer not in targets
                targets[pointer] = encode(text)
        inserted, shift, added_fields, insertion = insert_soft_commands(original, requests)
        updates = {shift(pointer): text for pointer, text in targets.items()}
        for ident, fields in added_fields.items():
            for pointer, text in zip(fields, pending[ident]):
                updates[pointer] = encode(text)
        rebuilt, writing, positions = rewrite(inserted, updates)
        path = destination / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(rebuilt)
        current, _ = inventory.inventory_file(path)
        for role in {group['role'] for group in records}:
            before = [group for group in records if group['role'] == role]
            after = [group for group in current if group['role'] == role]
            assert len(before) == len(after), (member, role)
            for old, new in zip(before, after):
                assert old['flat'] == new['source'], old['stable_id']
                wanted = plans[old['stable_id']]['rows'] if role in ('body', 'body_variant') else old['baseline_rows']
                assert new['source_parts'] == wanted, (old['stable_id'], new['source_parts'], wanted)
                if role in ('body', 'body_variant'):
                    for line in wanted:
                        assert measure(line) <= 414 and native_count(line) <= 46
        path_proof = audit(rebuilt)
        proof = dict(member=member, changed_groups=len(selected), old_sha256=hashlib.sha256(original).hexdigest(), sha256=hashlib.sha256(rebuilt).hexdigest(), bytes=len(rebuilt), reused_empty_soft_fields=reused, **writing, **insertion, page_path=path_proof)
        proofs.append(proof)
        if path_proof['max_conservative_body_calls'] > 3:
            (ROOT / 'reports/page_path_failure.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
            raise AssertionError((member, 'Native page budget exceeded', path_proof))
    report = dict(changed_script_members=len(proofs), changed_groups=sum((row['changed_groups'] for row in proofs)), inserted_soft_commands=sum((row['inserted_body_commands'] for row in proofs)), reused_empty_soft_fields=sum((row['reused_empty_soft_fields'] for row in proofs)), exact_baseline_inverse=True, flattened_text_exact=True, untouched_intervals_identical=True, unchanged_choices_speakers_names_chapters=True, native_page_calls_max=3, runtime_tested=False, scripts=proofs)
    (ROOT / 'reports/script_revision_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    code = (OLD / 'sources/build_cpk.py').read_text('utf-8')
    code = code.replace("sys.path.insert(0,str(WORK/'adapters'))", _ptp_config.value('input_d31f8ac057'))
    assert "sys.path.insert(0,str(WORK/'adapters'))" not in code
    (ROOT / 'sources/build_cpk.py').write_text(code, encoding='utf-8')
    (ROOT / 'original').mkdir(exist_ok=True)
    baseline_link = ROOT / 'original/INSTALL.DNS.decrypt'
    if baseline_link.exists():
        assert sha(baseline_link) == sha(OLD / 'build/INSTALL.rebuilt.cpk')
    else:
        os.link(OLD / 'build/INSTALL.rebuilt.cpk', baseline_link)
    progress(f"复核软行已回写{report['changed_groups']}组、{len(proofs)}{_ptp_config.value('text_data_bc616c1b1b')}")
    print(json.dumps({key: value for key, value in report.items() if key != 'scripts'}, indent=2))
if __name__ == '__main__':
    main()
