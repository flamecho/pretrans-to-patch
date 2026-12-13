"""Supplement the Chinese-name fixtures with the widest available glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from project import *
import layout_text
from layout_text import Planner
from verify_beasts_wrap import BeastsRenderer
from verify_native_full import native_rows
p = Planner()
required = load(WORK / 'text/required_characters.json')['characters']
rows = load(WORK / 'layout/applied_pages.json')
image = (WORK / 'native_v101/main.patched.flat').read_bytes()
blobs = {n: (WORK / 'fonts_full' / n).read_bytes() for n in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')}
renderer = BeastsRenderer(image, [blobs[n] for n in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')])
wide = {}
for name, font in p.fonts.items():
    choices = [(font.glyphs[font.mapping[layout_text.utf8key(c)]][0], c) for c in required if c.isalnum()]
    width, char = max(choices)
    wide[name] = {'char': char, 'stored_width': width, 'full': char * 5, 'nick': char * 4}
failures, cases = ([], [])
for row in rows:
    if row['kind'] != 'B' or '#Name[' not in row['text']:
        continue
    fontname = row['font']
    variant = wide[fontname]
    layout_text.NAMES = {1: variant['full'], 2: variant['nick']}
    scale = 1
    for part in row['wrapped'].split('#n'):
        width = p.width(part, fontname, scale_start=scale)
        if width > 616.03:
            failures.append({'archive': row['archive'], 'file': row['file'], 'fields': row['fields'], 'wrapped': row['wrapped'], 'width': width, 'stress_names': variant})
        marks = re.findall('#Scale\\[([^]]+)\\]', part)
        if marks:
            scale = float(marks[-1])
    raw = '#n'.join(row['field_texts']) if 'field_texts' in row else row['wrapped']
    text = raw.replace('#Name[1]', variant['full']).replace('#Name[2]', variant['nick'])
    result = renderer.render(text, font_index=1 if fontname == 'advfont.ffu' else 2, font_size=32, spacing=-3, line_spacing=-4, padding=156, call_site=272132)
    lines = native_rows(result, p.fonts[fontname])
    if any((line['right'] > 616.03 for line in lines)):
        if not failures or failures[-1].get('fields') != row['fields']:
            failures.append({'archive': row['archive'], 'file': row['file'], 'fields': row['fields'], 'wrapped': row['wrapped'], 'native_lines': lines, 'stress_names': variant})
    cases.append({'archive': row['archive'], 'file': row['file'], 'fields': row['fields'], 'max_width': max((line['right'] for line in lines), default=0)})
save(WORK / 'surface_checks/widest_name_stress.json', {'widest_required_alphanumeric': wide, 'cases': cases, 'failures': failures, 'scope': 'Synthetic stress envelope; does not assert keyboard permits every required glyph', 'runtime_tested': False})
print('Widest glyphs', wide)
print('Cases', len(cases), 'failures', len(failures))
assert not failures
