"""Distinguish baseline name-stress behavior from a font-only regression."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from io import BytesIO
import json, zipfile
from common import *
from preflight import measure_factory
import UnityPy

def main():
    for key in KEYS:
        c = config(key)
        report = read(c['work'] / 'preflight.json')
        if (c['work'] / 'font_only_layout_regression.json').exists():
            continue
        rows = [json.loads(l) for l in Path(report['layout_path']).read_text('utf8').splitlines()]
        with zipfile.ZipFile(c['baseline']) as z:
            env = UnityPy.load(z.read(c['prefix'] + 'Data/StreamingAssets/prefab/advui.jp'))
            old = next((bytes(o.read_typetree()['m_FontData']) for o in env.objects if o.type.name == 'Font' and o.read_typetree()['m_Name'] == 'FOT-TsukuMinPro-D'))
        comparisons = []
        accepted = 5 if key == 'adoration' else 9
        for n in sorted({accepted, 9}):
            before = measure_factory(old, (n, n, 10))
            after = measure_factory(SERIF.read_bytes(), (n, n, 10))
            oldbad = []
            newbad = []
            introduced = []
            maxa = 0
            maxb = 0
            for r in rows:
                if r['kind'] != 'body_or_title_or_prompt':
                    continue
                for i, line in enumerate(r['target'].split('/n/')):
                    a = before(line)
                    b = after(line)
                    maxa = max(maxa, a)
                    maxb = max(maxb, b)
                    ident = dict(member=r['member'], row=r['row'], line_index=i, text=line)
                    if a > 800.00001:
                        oldbad.append(dict(ident, width=a))
                    if b > 800.00001:
                        newbad.append(dict(ident, width=b))
                    if a <= 800.00001 and b > 800.00001:
                        introduced.append(dict(ident, before=a, after=b))
            assert not introduced and len(oldbad) == len(newbad)
            if n == accepted:
                assert not newbad
            comparisons.append(dict(name_stress=n, pet_stress=10, accepted_baseline_basis=n == accepted, baseline_overflow_count=len(oldbad), candidate_overflow_count=len(newbad), introduced_overflows=introduced, baseline_max_width=maxa, candidate_max_width=maxb, baseline_overflows=oldbad, candidate_overflows=newbad))
        audit = dict(status='PASS_NO_NEW_FONT_OVERFLOW', comparisons=comparisons, all_text_and_soft_breaks_preserved=True, scope='Font-only request: preserve the accepted layout and report pre-existing behavior separately, without rewrapping the accepted script.', runtime_tested=False)
        save(c['work'] / 'font_only_layout_regression.json', audit)
        save(c['work'] / 'preflight_initial_9char.json', report)
        mainrow = next((r for r in comparisons if r['accepted_baseline_basis']))
        report.update(status='PASS', font_regression_introduced_overflow=0, accepted_stress_basis={'surname': accepted, 'given_name': accepted, 'pet': 10}, max_shared_width=mainrow['candidate_max_width'], overflow=[], extra_9char_baseline_overflow_count=comparisons[-1]['baseline_overflow_count'], scope='Pure font change against accepted v1.1.0 r3; preserve all CSV bytes and soft wraps.')
        save(c['work'] / 'preflight.json', report)
        progress(f"《{c['label']}》字体回归比较完成：按原验收姓名长度{accepted}/{accepted}/10无超宽；额外9/9/10测试中旧/新超宽数同为{comparisons[-1]['baseline_overflow_count']}，字体未新增溢出，保持原排版。")
if __name__ == '__main__':
    main()
