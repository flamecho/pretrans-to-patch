"""Reflow new display paragraphs while retaining headings and blank separators."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import struct
from project import *
from layout_text import Planner
from verify_beasts_wrap import BeastsRenderer
from verify_native_full import native_rows
from bws_ffu_font import read_uf

def main():
    planner = Planner()
    edits = load(WORK / 'text/table_edits.json')
    source = {f"{r['file']}:{r['row']}:{r['column']}": r['text'] for r in load(WORK / 'surface_discovery/gbnl_values.json')}
    image = (WORK / 'native_v101/main.patched.flat').read_bytes()
    names = ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')
    blobs = [(WORK / 'fonts_full' / n).read_bytes() for n in names]
    renderer = BeastsRenderer(image, blobs)
    font = read_uf(blobs[1])
    original = BeastsRenderer((WORK / 'main.flat').read_bytes(), [(WORK / 'font_analysis' / n).read_bytes() for n in names])
    oldfont = read_uf((WORK / 'font_analysis/advfont.ffu').read_bytes())
    limits = {}
    proof = []
    for kind, size, tracking, line_spacing, site in (('chapter', 27, -6, 8, 467644), ('hint', 28, -6, 18, 669352)):
        candidates = [s for s, t in source.items() if s in edits and ('dbExChapter' in s and '#n#n' in t if kind == 'chapter' else 'dbExMmsHint' in s)]
        observations = []
        for selector in candidates:
            result = original.render(source[selector], font_index=1, font_size=size, spacing=tracking, line_spacing=line_spacing, call_site=site)
            lines = native_rows(result, oldfont)
            observations.append({'selector': selector, 'lines': lines})
        width = max((l['right'] for r in observations for l in r['lines']))
        rows = max((source[r['selector']].count('#n') + 1 for r in observations))
        bottom = max((l['bottom'] for r in observations for l in r['lines']))
        limits[kind] = {'font_index': 1, 'size': size, 'tracking': tracking, 'line_spacing': line_spacing, 'call_site': hex(site), 'safe_observed_width': round(width, 3), 'source_max_rows': rows, 'source_observed_bottom': round(bottom, 3), 'basis': 'Exact original native UF placement of existing source strings; conservative content envelope, not widget maximum', 'source_observations': observations}
        for selector in candidates:
            value = edits[selector]
            if kind == 'chapter':
                heading, body = value.split('#n#n')
                body, breaks = planner.plan(body, size=size, tracking=tracking, limit=width, max_rows=rows - 2, optional=False)
                target = heading + '#n#n' + body
            else:
                prefix = '【提示】#n' if value.startswith('【提示】') else '#n'
                suffix = '#n\u3000'
                body = value[len(prefix):-len(suffix)]
                body, breaks = planner.plan(body, size=size, tracking=tracking, limit=width, max_rows=rows - 2, optional=False)
                target = prefix + body + suffix
            assert flat(target) == flat(value)
            assert len(target.encode()) < 512 if kind == 'chapter' else len(target.encode()) < 2048
            result = renderer.render(target, font_index=1, font_size=size, spacing=tracking, line_spacing=line_spacing, call_site=site)
            lines = native_rows(result, font)
            assert max((l['right'] for l in lines)) <= width + 0.03, (selector, target, lines, width)
            assert max((l['bottom'] for l in lines)) <= bottom + 4, (selector, target, lines, bottom)
            edits[selector] = target
            proof.append({'selector': selector, 'before': value, 'target': target, 'lines': lines, 'breaks': breaks})
    save(WORK / 'text/table_edits_final.json', edits)
    save(WORK / 'layout/table_layout_proof.json', {'limits': limits, 'changes': proof, 'runtime_tested': False})
    progress(f'章节简介及抚摸提示共{len(proof)}项已按本作原字号、字距原生度量分行，标题与空行段界保留；其余短标签保持单行。')
if __name__ == '__main__':
    main()
