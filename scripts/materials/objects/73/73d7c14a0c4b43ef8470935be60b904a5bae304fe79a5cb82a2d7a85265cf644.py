"""Build only reviewed soft-line changes against the frozen shipped Chinese."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
from collections import Counter, defaultdict
from plan_layout import WORK, REPORT, measure_ink
from inventory_text import fields, layout, u
from stcm_typed_rewrite import rewrite_soft, verify_soft

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def main():
    plans = json.loads((WORK / 'layout_plan.json').read_text('utf-8'))
    unresolved = json.loads((WORK / 'layout_unresolved.json').read_text('utf-8'))
    assert len(unresolved) == 55
    assert all(('position' in row['reason'] for row in unresolved))
    by_member = defaultdict(list)
    for row in plans:
        by_member[row['archive'], row['member']].append(row)
    summary = Counter()
    manifests = []
    for (archive, member), groups in sorted(by_member.items()):
        original = (WORK / 'baseline/members' / archive / member).read_bytes()
        targets, additions, virtual = ({}, [], 0)
        for row in groups:
            before, after = (row['before'], row['after'])
            assert ''.join(before) == ''.join(after)
            assert len(after) <= row['row_limit'] or len(after) == len(before)
            assert all((measure_ink(text) <= row['width'] + 0.001 for text in after))
            for slot, old, target in zip(row['slots'], before, after):
                owner, index, field, text = slot
                assert text == old
                assert dict(((i, (p, s)) for i, p, s in fields(original, owner, u(original, owner + 4))))[index] == (field, old)
                if target != old:
                    assert field not in targets or targets[field] == target
                    targets[field] = target
            for text in after[len(before):]:
                assert row['kind'] == 'body_run' and row['row_limit'] == 3
                virtual -= 1
                targets[virtual] = text
                additions.append({'owner': row['slots'][-1][0], 'field': virtual})
        rebuilt, proof = rewrite_soft(original, targets, additions)
        actual, independent = verify_soft(original, rebuilt, targets, additions)
        assert actual == targets
        path = WORK / 'final/members' / archive / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(rebuilt)
        manifests.append({'archive': archive, 'member': member, 'source_sha256': hashlib.sha256(original).hexdigest(), 'target_sha256': hashlib.sha256(rebuilt).hexdigest(), 'targets': targets, 'additions': additions, 'verified': independent, 'groups': len(groups)})
        summary.update(scripts=1, changed_fields=len(targets), groups=len(groups), native_references=independent['references'], inserted_soft_lines=len(additions))
    save(WORK / 'final/script_rewrite_manifest.json', manifests)
    save(REPORT / '正文排版回写核验.json', {'counts': dict(summary), 'flattened_raw_text_exact': True, 'all_non_target_bytes_inverse_exact': True, 'dynamic_names_controls_voice_branches_and_waits_preserved': True, 'runtime_tested': False})
    print(dict(summary), flush=True)
if __name__ == '__main__':
    main()
