"""Rebuild fonts from the complete frozen release, including late song titles."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
import build_release_fonts as build
from audit_consumers import schemas
from fontTools.ttLib import TTFont
from inspect_baseline import progress

def main():
    build.INPUT = WORK / 'release_payload_v2'
    build.OUT = WORK / 'release_payload_v3'
    assert not build.OUT.exists(), build.OUT
    required, characters, _ = build.repertoire(schemas())
    with TTFont(build.FONT) as font:
        missing = ''.join(sorted((c for c in characters if ord(c) not in font.getBestCmap())))
    previous_tables = json.loads((WORK / 'reports/final_sdf_tables.json').read_text(encoding='utf-8'))
    previous = {chr(r['m_Unicode']) for r in previous_tables['characters']}
    report = {'input_stage': 'release_payload_v2', 'actual_required': len(required), 'total': len(characters), 'font_missing': missing, 'additions': ''.join(sorted(characters - previous)), 'removals': ''.join(sorted(previous - characters))}
    assert not missing, missing
    assert previous <= characters, report
    backup = WORK / 'reports/font_repertoire_8035'
    backup.mkdir(exist_ok=True)
    for name in ('font_production.json', 'final_sdf_tables.json', 'final_sdf_atlas.png', 'final_font_repertoire_audit.json'):
        source = WORK / 'reports' / name
        target = backup / name
        assert not target.exists(), target
        target.write_bytes(source.read_bytes())
    (WORK / 'reports/final_font_repertoire_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f"最终封包字符预检补齐末轮曲名：新增{report['additions']}，共{len(characters)}种静态字；原字号/字重/图集尺寸/边距保持。")
    build.main()
    for relative in ('Data/StreamingAssets/scenario/scenario00', 'Data/StreamingAssets/scenario/scenario01', 'Data/Managed/Metadata/global-metadata.dat'):
        target = build.OUT / relative
        assert not target.exists(), target
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((build.INPUT / relative).read_bytes())
    progress('包含末轮曲名的完整七项资源已重建，开始重新封包并对实际ZIP独立回读。')
if __name__ == '__main__':
    main()
