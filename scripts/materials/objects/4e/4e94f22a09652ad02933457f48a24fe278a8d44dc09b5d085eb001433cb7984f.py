"""Independently re-read rebuilt CPK, glyph metrics, scope and protected terms."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
ROOT = Path(__file__).resolve().parent.parent
OLD = Path(_ptp_config.value('input_cd72bc2d90'))
sys.path.insert(0, str(ROOT / 'sources'))
sys.path.insert(0, str(OLD / 'sources'))
sys.path.insert(0, str(OLD / 'adapters'))
sys.path.insert(0, _ptp_config.value('input_49c0a89724'))
from intake_and_audit import text_object, sha
from layout_and_write import TOKEN, ENC, native_count
from jewelic_uf import read_font
from cpk import CPK
from verify_page_paths import audit
import text_inventory as inventory

def main():
    plans = {row['id']: row for row in map(json.loads, (ROOT / 'reports/reviewed_wrap_plan.jsonl').read_text('utf-8').splitlines())}
    baseline = list(map(json.loads, (ROOT / 'reports/baseline_groups.jsonl').read_text('utf-8').splitlines()))
    by_file = defaultdict(list)
    for row in baseline:
        by_file[row['member']].append(row)
    cpk = CPK(str(ROOT / 'build/INSTALL.rebuilt.cpk'))
    before = CPK(str(OLD / 'build/INSTALL.rebuilt.cpk'))
    entries = {entry['name']: entry for entry in cpk.entries}
    old_entries = {entry['name']: entry for entry in before.entries}
    font_data = cpk.raw(entries['system/380'])
    assert font_data == before.raw(old_entries['system/380'])
    font = read_font(font_data)
    names = {row['flat'] for row in baseline if row['role'] == 'speaker' and 2 <= len(row['flat']) <= 12 and re.fullmatch('[\\u3400-\\u9fff·]+', row['flat'])}
    names.update((row['target_frozen'] for row in json.loads((OLD / 'reports/table_layout.json').read_text('utf-8')) if row['role'] == 'glossary_heading' and len(row['target_frozen']) > 1))
    names.update('皇征一郎 征一郎 泉翠巧磨 彩濑七魅 彩瀬七魅 徒狩苍史 卡尔米娜 费莉切 西布斯特 希布斯特 亚历山大变石'.split())
    inventory.object_text = text_object
    checked = Counter()
    total_rows = changed = tokens = 0
    maximum = 0
    protected_failures = []
    scripts = []

    def width(text, custom):
        advance, scale = (0, 1)
        for atom in TOKEN.findall(text):
            if atom.startswith('#Name['):
                advance += (5 if custom else 2 if atom == '#Name[0]' else 1) * 18 * scale
            elif atom.startswith('#Scale['):
                scale = float(atom[7:-1])
            elif not atom.startswith('#'):
                code = int.from_bytes(ENC.get(atom, atom.encode('ascii') if ord(atom) < 128 else b''), 'big')
                advance += font.records[font.mapping[code]][0] * scale
        return advance
    for member, old_groups in by_file.items():
        raw = cpk.raw(entries[member])
        revised = ROOT / 'build/members' / member
        path = revised if revised.exists() else ROOT / 'baseline/scripts' / member.split('/')[1]
        assert path.read_bytes() == raw
        current, _ = inventory.inventory_file(path)
        for role in {row['role'] for row in old_groups}:
            old_rows = [row for row in old_groups if row['role'] == role]
            now = [row for row in current if row['role'] == role]
            assert len(old_rows) == len(now)
            for old, new in zip(old_rows, now):
                checked[role] += 1
                assert new['source'] == old['flat'], old['stable_id']
                if role not in ('body', 'body_variant'):
                    assert new['source_parts'] == old['baseline_rows']
                    continue
                plan = plans[old['stable_id']]
                assert new['source_parts'] == plan['rows']
                changed += plan['changed']
                tokens += len(re.findall('#[A-Za-z_]+(?:\\[[^]]*\\])?', new['source']))
                offsets, cursor = ([], 0)
                for row in new['source_parts']:
                    assert native_count(row) <= 46
                    measured = max(width(row, False), width(row, True))
                    assert measured <= 414, (old['stable_id'], row, measured)
                    maximum = max(maximum, measured)
                    total_rows += 1
                    cursor += len(row)
                    offsets.append(cursor)
                if plan['changed']:
                    for row in new['source_parts'][1:]:
                        visible = re.sub('#[A-Za-z_]+\\[[^]]*\\]', '', row)
                        assert visible[:1] not in '，。！？；：、,.!?;:）】」』》〉％%…—―', (old['stable_id'], row)
                    for term in names:
                        start = 0
                        while (at := new['source'].find(term, start)) >= 0:
                            if any((at < cut < at + len(term) for cut in offsets[:-1])):
                                protected_failures.append((old['stable_id'], term, new['source_parts']))
                            start = at + 1
        cfg = audit(raw)
        assert cfg['max_conservative_body_calls'] <= 3, (member, cfg)
        scripts.append(dict(member=member, sha256=hashlib.sha256(raw).hexdigest(), page_path=cfg))
    assert not protected_failures, protected_failures
    assert sum(checked.values()) == 44868 and checked['body'] + checked['body_variant'] == 24968
    assert changed == 649
    report = dict(all_passed=True, visible_groups=checked, body_groups=24968, changed_groups=changed, rendered_body_rows=total_rows, maximum_default_or_stress_name_width=maximum, native_row_encoded_bytes_max=46, all_flattened_text_exact=True, exact_control_sequence_and_relative_positions=True, control_tokens=tokens, unchanged_choice_speaker_default_name_chapter_fields=True, font_sha256=hashlib.sha256(font_data).hexdigest(), font_bytes_identical=True, protected_terms=len(names), new_protected_term_splits=0, native_page_max=3, cpk_sha256=sha(ROOT / 'build/INSTALL.rebuilt.cpk'), runtime_tested=False, scripts=scripts)
    (ROOT / 'reports/final_resource_readback.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'scripts'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
