"""Check final advance formula against original CPU text consumer samples."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from context import *
from native_core import NativeCore

def main():
    font = read_font((TASK / 'fonts_final/advfont.ffu').read_bytes())
    pool = []
    macro_rows, latin_rows = ([], [])
    for line in (TASK / 'planned_pages.jsonl').open(encoding='utf-8'):
        page = json.loads(line)
        for vi, variant in enumerate(page['variants']):
            for value in variant['lines']:
                item = dict(selector=f"{page['file']}:{page['group_index']}:{vi}", value=value, width=max(measure(value, font), measure(value, font, True)))
                pool.append(item)
                if '#Name[' in value:
                    macro_rows.append(item)
                if re.search('[0-9A-Za-z]', MACRO.sub('', value)):
                    latin_rows.append(item)
    selected = sorted(pool, key=lambda r: -r['width'])[:32] + macro_rows[::max(1, len(macro_rows) // 16)][:16] + latin_rows[:16]
    core = NativeCore({name: (TASK / 'fonts_final' / (name + '.ffu')).read_bytes() for name in ('advfont', 'font_Normal', 'sysfont')})
    results = []
    for item in selected:
        for stress in (False, True):
            shown = MACRO.sub('', expanded(item['value'], stress)).replace('\t', '')
            native = core.render(shown, index=1, size=35, spacing=-10, line_spacing=0)
            right = max((row['right'] for row in native['glyphs']), default=0)
            formula = measure(item['value'], font, stress)
            assert abs(right - formula) < 0.001, (item, stress, right, formula)
            assert right <= 872.001
            results.append(dict(selector=item['selector'], source=item['value'], stress=stress, native_right=right, formula=formula, glyphs=native['glyph_count']))
    proof = dict(status='PASS', native_cases=len(results), font_sha256=sha(font['raw']), max_abs_error=max((abs(r['native_right'] - r['formula']) for r in results)), samples=results, runtime_tested=False, cpu_function_only=True)
    save('native_layout_verification.json', proof)
    dump('最终字宽原生CPU抽查.json', proof, REPORT_DIR)
    record(f"最终字宽模型已与原程序CPU排字核对{len(results)}例，包含最长行、动态姓名、数字字母；最大误差{proof['max_abs_error']}。")
if __name__ == '__main__':
    main()
