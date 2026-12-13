from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter
import gc
import json
from pathlib import Path
import re
import reflow_soft_wrap_v0_3_6 as wrap
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'stage_font_geometry_2026-12-04_v0.3.7_from_v0.3.6_116_retry3/payload'
REPORT = ROOT / 'reports/soft_wrap_final_plan_2026-12-05_v0.3.8.json'

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def audited_profiles(payload: Path):
    metrics, face = wrap.read_font_metrics(payload / 'romfs/Data/StreamingAssets/aa/Switch' / wrap.FONT_BUNDLE_NAME)
    profiles, components = wrap.inspect_profiles(payload, face)
    ratio = 45.0 / profiles['NORMAL']['font_size']
    for name in ('NORMAL', 'AUTOMODE'):
        profiles[name]['font_size'] *= ratio
        profiles[name]['max_rows'] = 3
    return (metrics, face, profiles, components)

def text_scale(text: str) -> float:
    styles = re.findall('<style\\s*=\\s*[\\"\\\']?([^\\s>\\"\\\']+)', text, re.I)
    if not styles:
        return 1.0
    if styles == ['font_small'] and text.rstrip().endswith('</style>'):
        return 0.75
    if styles == ['font_large'] and text.rstrip().endswith('</style>'):
        return 1.5
    raise ValueError(f'Unreviewed mixed styles: {text!r}')

def line_widths(text: str, profiles: dict, metrics: dict, names: list[str]):
    scale = text_scale(text)
    fitting = [{**profiles[n], 'font_size': profiles[n]['font_size'] * scale} for n in ('NORMAL', 'AUTOMODE')]
    result = []
    for line in text.split('\n'):
        atoms = wrap.tokenize(line, names)
        missing = set()
        widths = {p['source_prefab']: wrap.profile_width(atoms, 0, len(atoms), p, metrics, missing) for p in fitting}
        if missing:
            raise ValueError(f'Missing characters: {sorted(missing)} in {text!r}')
        result.append(widths)
    return (result, fitting)

def fits(text: str, profiles: dict, metrics: dict, names: list[str]) -> bool:
    widths, fitting = line_widths(text, profiles, metrics, names)
    return all((v[p['source_prefab']] <= p['box_width'] + 1e-05 for v in widths for p in fitting))

def main() -> None:
    metrics, face, profiles, components = audited_profiles(BASE)
    names = wrap.build_protected_names()
    unpack = read_json(wrap.UNPACK_SUMMARY)
    wrap.PROTECTED_HAN_BIGRAMS, mining = wrap.build_protected_han_bigrams(BASE, unpack['script_bundles'])
    source = {(r['script'], int(r['line'])): r for r in read_json(wrap.EXTRACTION_ROWS) if r.get('kind') == 'CMsg'}
    old_plan = read_json(ROOT / 'reports/soft_wrap_candidate_v0.3.8_from_v0.3.7.json')
    manual = read_json(ROOT / 'reports/manual_wrap_review_2026-12-05_v0.3.8.json')
    proposed = {(r['script'], int(r['line'])): r for r in old_plan['changed_records']}
    proposed.update({(r['script'], int(r['line'])): r for r in manual['changed_records'] if r['manual_proposal']})
    extra_manual = _ptp_config.value('extra_manual_838ba765a7')
    changed, issues, script_files = ([], [], [])
    preserved_exceptions = []
    counts = Counter()
    for entry in unpack['script_bundles']:
        relative = 'romfs/' + entry['romfs_path']
        if not (BASE / relative).is_file():
            counts['unchanged_source_bundles_not_in_overlay'] += 1
            continue
        container = wrap.script_container(BASE / relative)
        script = container['tree']['m_Name']
        file_rows = []
        for line, rows in sorted(container['lines'].items()):
            commands = [r for r in rows if r['type']['class'] == 'CommandScriptLine']
            if len(commands) != 1:
                continue
            command = container['references'][commands[0]['data']['command']['rid']]
            if command['type']['class'] != 'CMsg':
                continue
            counts['all_CMsg_read'] += 1
            selector = (script, int(line))
            original = source[selector]
            if str(original.get('mode') or 'NORMAL').upper() != 'NORMAL':
                counts['other_modes_unchanged'] += 1
                continue
            counts['normal_CMsg_reviewed'] += 1
            parts = wrap.extract_body_parts(command['data']['Text']['value'])
            body = parts[1]
            if text_scale(body) != 1:
                counts['styled_normal_CMsg_reviewed'] += 1
            if fits(body, profiles, metrics, names):
                counts['baseline_fits_kept'] += 1
                continue
            counts['overwide_baseline_records'] += 1
            flat = body.replace('\n', '')
            if selector == ('EV27_01', 5320):
                if flat != original['text'] or not re.fullmatch('「…+」', flat):
                    raise ValueError('Original extended ellipsis exception no longer matches')
                preserved_exceptions.append({'script': script, 'line': line, 'source_key': original.get('key'), 'text': body, 'reason': 'Source-identical extended ellipsis pause exceeds ordinary three-row width budget. Left byte-for-byte unchanged; shortening the pause, changing size or adding click/page controls is outside this layout-only revision.', 'runtime_tested': False})
                continue
            row = proposed.get(selector)
            if selector in extra_manual:
                target = '\n'.join(extra_manual[selector])
                row = {'manual_review': True}
            elif row:
                if row['baseline_break_text'] != body:
                    raise ValueError(f'Stale plan: {selector}')
                target = row['break_text']
            else:
                _, fitting = line_widths(body, profiles, metrics, names)
                planned, _ = wrap.width_required_plan(flat, 3, fitting, fitting[0], metrics, names, set())
                target = '\n'.join(planned[0]) if planned else None
            if target is None or not fits(target, profiles, metrics, names):
                issues.append({'script': script, 'line': line, 'source_key': original.get('key'), 'baseline_break_text': body, 'proposed': target})
                continue
            if target.replace('\n', '') != flat or len(target.split('\n')) > 3:
                raise ValueError(f'Invalid soft-wrap plan: {selector}')
            for index, subline in enumerate(target.split('\n')):
                atoms = wrap.tokenize(subline, names)
                first = wrap.first_visible(atoms, 0, profiles['NORMAL'], metrics, set())
                if index and first in wrap.CLOSING_PUNCTUATION | wrap.DASH_PUNCTUATION:
                    raise ValueError(f'Punctuation-leading continuation: {selector}')
            widths, _ = line_widths(target, profiles, metrics, names)
            record = {'script': script, 'line': line, 'source_key': original.get('key'), 'mode': 'NORMAL', 'baseline_break_text': body, 'break_text': target, 'flattened_text_sha256': wrap.sha256_bytes(flat.encode('utf-8')), 'final_rows': len(target.split('\n')), 'line_widths_ui': widths, 'manual_review': bool(row and row.get('manual_review'))}
            changed.append(record)
            file_rows.append(record)
        if file_rows:
            script_files.append({'script': script, 'path': relative, 'changed_records': len(file_rows)})
        print(script, 'changed', len(file_rows), 'issues', len(issues), flush=True)
        del container
        gc.collect()
    result = {'runtime_tested': False, 'baseline_release': 'v0.3.7', 'baseline_package_sha256': old_plan['baseline_package_sha256'], 'font_size_for_audit': 45, 'profiles': profiles, 'original_component_properties': components, 'font_face': face, 'style_evidence': {'member': 'romfs/Data/resources.assets', 'path_id': 1638, 'font_small': '<size=75%>', 'font_large': '<size=150%>'}, 'phrase_mining': mining, 'counts': {**counts, 'changed_CMsg': len(changed), 'unresolved': len(issues), 'preserved_source_pause_exceptions': len(preserved_exceptions)}, 'changed_records': changed, 'changed_script_files': script_files, 'unresolved_or_skipped': issues, 'preserved_exceptions': preserved_exceptions}
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'counts': result['counts'], 'issues': issues}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
