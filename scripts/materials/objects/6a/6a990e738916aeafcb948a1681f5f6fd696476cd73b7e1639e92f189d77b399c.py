"""Recheck numeric nameplates, inherited table text and mixed glyph placement."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
from project import *
from verify_beasts_wrap import BeastsRenderer, nameplate_frames
from verify_native_full import native_rows
from layout_text import Planner
from audit_beasts import PROFILE
from beasts_variants import FULL, NICK
from build_bws_patch import CPK

def main():
    image = (WORK / 'native_v101/main.patched.flat').read_bytes()
    names = ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')
    blobs = {n: (WORK / 'fonts_full' / n).read_bytes() for n in names}
    renderer = BeastsRenderer(image, [blobs[n] for n in names])
    uf = font_helper('uf_font')
    fonts = {n: uf.read_font(b) for n, b in blobs.items()}
    labels = {r['target'] for r in load(WORK / 'baseline_audit/all_strings.json') if r['opcode'] in {p['name'] for p in PROFILE.values()} and r['parameter'] == 0 and r['target']}
    labels.update((FULL, NICK, '自定义五字名', '塔哨兵1', '塔哨兵2', '塔哨兵9', 'A·尤泽夫'))
    labels.update(('塔哨兵' + str(d) for d in range(10)))
    raw_labels = set(labels)
    labels = {s.replace('#Name[1]', FULL).replace('#Name[2]', NICK) for s in raw_labels}
    labels.update((s.replace('#Name[1]', '自定义五字名').replace('#Name[2]', '自定昵称') for s in raw_labels if '#Name[' in s))
    fixtures = []
    for label in sorted(labels):
        for idx in (1, 2):
            phases, width, expected, fits = nameplate_frames(renderer, label, idx, 28)
            assert all((abs(v['x'] - expected) < 0.002 for v in phases.values()))
            result = renderer.render(label, call_site=274924, font_index=idx, font_size=28, spacing=-4)
            rows = native_rows(result, fonts[names[idx]])
            assert len(rows) == 1 and rows[0]['text'] == label
            fixtures.append({'label': label, 'font': idx, 'phases': phases, 'width': width, 'expected_x': expected, 'fits': fits, 'native_rows': rows})
    save(WORK / 'surface_checks/nameplates.json', {'fixtures': fixtures, 'runtime_tested': False})
    progress(f'已复核{len(labels)}种实际及回归名札、两套正文字体的切换/常驻居中路径，包含塔哨兵1至9的数字样例。')
    oldwork = WORK.parent / _ptp_config.value('input_25b8fac5c1')
    previous = load(oldwork / 'layout/table_layout_proof.json')
    limits = previous['limits']
    measure = Planner()
    tables = []
    failures = []
    for row in previous['changes']:
        selector, text = (row['selector'], row['target'])
        kind = 'chapter' if 'dbExChapter' in selector else 'hint'
        limit = limits[kind]
        result = renderer.render(text, font_index=1, font_size=limit['size'], spacing=limit['tracking'], line_spacing=limit['line_spacing'], call_site=int(limit['call_site'], 16))
        lines = native_rows(result, fonts['advfont.ffu'])
        item = {'selector': selector, 'text': text, 'lines': lines, 'limit_kind': kind}
        if max((l['right'] for l in lines)) > limit['safe_observed_width'] + 0.03:
            failures.append(item)
        assert max((l['bottom'] for l in lines)) <= limit['source_observed_bottom'] + 4
        tables.append(item)
    save(WORK / 'surface_checks/table_width_failures.json', failures)
    save(WORK / 'surface_checks/tables.json', {'limits': limits, 'fixtures': tables, 'inherited_wording': True, 'runtime_tested': False})
    assert not failures, ('Inherited table needs wrap-only revision', len(failures))
    mixed = []
    for idx in range(3):
        for text in ('0123456789', '中文123ABCabcWgjpqy', '塔哨兵2', '10岁，20个人。'):
            z = renderer.render(text, font_index=idx, font_size=28, call_site=274924, spacing=-4)
            rows = native_rows(z, fonts[names[idx]])
            assert len(rows) == 1 and rows[0]['text'] == text
            mixed.append({'font': names[idx], 'text': text, 'result': z})
    save(WORK / 'surface_checks/mixed_glyphs.json', {'fixtures': mixed, 'runtime_tested': False})
    progress('数字、英文上下伸部、汉字混排及继承的章节简介/抚摸提示已通过原生度量；未为字体修复改动这些文案。')
if __name__ == '__main__':
    main()
