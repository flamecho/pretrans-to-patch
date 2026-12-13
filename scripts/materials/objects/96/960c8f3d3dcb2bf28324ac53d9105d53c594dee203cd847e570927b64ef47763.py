from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import json
from pathlib import Path
import UnityPy
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'stage_font_geometry_2026-12-04_v0.3.7_from_v0.3.6_116_retry3/payload'

def main() -> None:
    import reflow_soft_wrap_v0_3_6 as wrap
    env = UnityPy.load(str(BASE / 'romfs/Data/resources.assets'))
    for obj in env.objects:
        raw = obj.get_raw_data()
        if b'font_small' not in raw:
            continue
        try:
            tree = obj.read_typetree()
        except Exception as error:
            print('STYLE RAW', obj.path_id, obj.type.name, str(error))
            pos = raw.find(b'font_small')
            print(repr(raw[max(0, pos - 100):pos + 450]))
        else:
            print('STYLE', obj.path_id, obj.type.name, json.dumps(tree, ensure_ascii=False)[:12000])
    metrics, face = wrap.read_font_metrics(BASE / 'romfs/Data/StreamingAssets/aa/Switch' / wrap.FONT_BUNDLE_NAME)
    profiles, _ = wrap.inspect_profiles(BASE, face)
    ratio = 45 / profiles['NORMAL']['font_size']
    for name in ('NORMAL', 'AUTOMODE'):
        profiles[name]['font_size'] *= ratio
        profiles[name]['max_rows'] = 3
    names = wrap.build_protected_names()
    data = json.loads((ROOT / 'reports/soft_wrap_candidate_v0.3.8_from_v0.3.7.json').read_text(encoding='utf-8'))
    proposed = _ptp_config.value('text_mapping_202fbde22e')
    rows = []
    for old in data['unresolved_or_skipped']:
        selector = (old['script'], old['line'])
        lines = proposed.get(selector, old['baseline_break_text'].split('\n'))
        if ''.join(lines) != old['baseline_break_text'].replace('\n', ''):
            raise ValueError(f'Manual review changed text: {selector}')
        widths = []
        for line in lines:
            atoms = wrap.tokenize(line, names)
            widths.append({n: round(wrap.profile_width(atoms, 0, len(atoms), profiles[n], metrics, set()), 2) for n in ('NORMAL', 'AUTOMODE')})
        rows.append({**old, 'break_text': '\n'.join(lines), 'manual_review': True, 'line_widths_ui': widths, 'manual_proposal': selector in proposed})
        print(selector, [len(x) for x in lines], widths, lines)
    out = {'runtime_tested': False, 'profiles': profiles, 'changed_records': rows}
    (ROOT / 'reports/manual_wrap_review_2026-12-05_v0.3.8.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
