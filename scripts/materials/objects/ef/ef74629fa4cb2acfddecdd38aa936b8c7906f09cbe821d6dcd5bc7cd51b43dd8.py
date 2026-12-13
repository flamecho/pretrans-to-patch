raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_11c317c3c7 as _ptp_config
from make_font_preview import WORK, REPORT
import sys
sys.path.insert(0, str(WORK / 'dependencies'))
import _lib
_lib.__path__.append(_ptp_config.value('input_e9352f5ef7'))
from verify_mouju_prompt_center import PromptCPU
from build_fonts import progress
import json, re
b = (WORK / 'final/main.patched.flat').read_bytes()
cpu = PromptCPU(b)
cpu.prepare((WORK / 'final/fonts/msgfont.ffu').read_bytes())
cpu.call(1130192, cpu.context)
rows = []
for r in json.loads((WORK / 'layout_unresolved.json').read_text('utf-8')):
    if 'position' not in r['reason']:
        continue
    text = ''.join(r['before'])
    expanded = re.sub('#Name\\[[12]\\]', '国' * 6, text)
    anchor, lines, count = cpu.paint(expanded, 0, 0, 0)
    assert lines and all((lo >= -0.01 and hi <= 790.8 for lo, hi in lines)), (r, lines)
    rows.append({'archive': r['archive'], 'member': r['member'], 'owner': r['slots'][0][0], 'text': text, 'expanded_name_characters': 6, 'native_glyph_bounds': lines, 'glyphs': count, 'preserved': True})
(REPORT / '55处原生放大定位文本核验.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), 'utf-8')
progress(f"{len(rows)}{_ptp_config.value('text_data_dcfad8f94c')}")
