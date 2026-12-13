"""Rebuild full final corpus using the approved font and reusable SDF cache."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
import build_release_fonts as build
from audit_consumers import schemas
from inspect_baseline import progress
from fontTools.ttLib import TTFont

def main():
    build.INPUT = WORK / 'final_text'
    build.OUT = WORK / 'final_fonts'
    required, characters, original = build.repertoire(schemas())
    with TTFont(build.FONT) as font:
        missing = ''.join(sorted((c for c in characters if ord(c) not in font.getBestCmap())))
    prior = json.loads((WORK / 'reports/final_sdf_tables.json').read_text(encoding='utf-8'))
    previous = {chr(r['m_Unicode']) for r in prior['characters']}
    report = {'actual_required': len(required), 'total': len(characters), 'font_missing': missing, 'additions': ''.join(sorted(characters - previous)), 'removals': ''.join(sorted(previous - characters))}
    (WORK / 'reports/final_font_repertoire_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    assert not missing
    for name in ('font_production.json', 'final_sdf_tables.json', 'final_sdf_atlas.png'):
        src = WORK / 'reports' / name
        dst = WORK / 'reports' / ('earlier_' + name)
        if not dst.exists():
            dst.write_bytes(src.read_bytes())
    progress(f'最终全文字库覆盖复核：{len(required)}种实际/JSON超集字符、{len(characters)}种静态字符，TTF缺字0；新增{len(characters - previous)}种，保持字号与边距重建。')
    build.main()
if __name__ == '__main__':
    main()
