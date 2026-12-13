"""Rebake approved faces after the independent late-symbol coverage finding."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from build_fonts import apply_fonts, required_chinese_characters
import shutil
import UnityPy

def main():
    previous = ROOT / 'build/candidate-v5/The_Hand_of_the_Crownbearer_Data'
    stage = ROOT / 'build/candidate-v6/The_Hand_of_the_Crownbearer_Data'
    assert not stage.exists()
    stage.mkdir(parents=True)
    shutil.copytree(previous / 'Managed', stage / 'Managed')
    old_reports = load(ANALYSIS / 'font-build-report.json')
    write(ANALYSIS / 'font-build-report.before-symbol-coverage.json', old_reports)
    manifest = load(ANALYSIS / 'resource-build-manifest.json')
    write(ANALYSIS / 'resource-build-manifest.v5.json', manifest)
    reports = []
    for filename in ('sharedassets0.assets', 'resources.assets', 'level0'):
        target = stage / filename
        if filename == 'level0':
            shutil.copy2(previous / filename, target)
        else:
            env = UnityPy.load(str(previous / filename))
            asset = next(iter(env.assets))
            objects = {o.path_id: o for o in env.objects}
            before = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
            allowed, font_report = apply_fonts(filename, objects)
            reports.extend(({'asset': filename, **r} for r in font_report))
            target.write_bytes(asset.save())
            actual = {o.path_id: o for o in UnityPy.load(str(target)).objects}
            different = {pid for pid in actual if sha(actual[pid].get_raw_data()) != before[pid]}
            assert different <= allowed
        entry = next((r for r in manifest if r['path'] == filename))
        entry.update(target_sha256=sha(target), target_bytes=target.stat().st_size)
        print('Final glyph-complete file', filename, flush=True)
    write(ANALYSIS / 'font-build-report.json', reports)
    write(ANALYSIS / 'resource-build-manifest.json', manifest)
    write(ANALYSIS / 'font-late-symbol-correction.json', {'finding': 'A tag-removal regex applied after concatenating fields consumed symbols across unrelated strings', 'symbols_found_by_independent_readback': '÷≤－＜', 'correction': 'Remove only syntactically valid rich tags, separately in each field; include final TSV and managed targets; rebuild all five approved faces', 'final_required': len(required_chinese_characters()), 'runtime_tested': False, 'previous_baked_coverage_claim_invalid_for_these_symbols': True})
    progress('最终缺字检查发现的符号已补齐', ['独立回读发现回想/选项条件中的÷、≤、－、＜此前漏入图集，早先字集预检不能作为终版结论。', '已按单字段有效富文本标签重新取字集，并纳入系统TSV与程序提示；全部5份批准字体重新烘焙，十字预览像素/度量校验继续保留。', '继续最终资源和实际ZIP回读，不启动游戏。'])
if __name__ == '__main__':
    main()
