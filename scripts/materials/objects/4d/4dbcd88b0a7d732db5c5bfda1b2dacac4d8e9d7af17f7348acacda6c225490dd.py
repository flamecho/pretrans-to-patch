from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import json
from pathlib import Path
WORK = Path(_ptp_config.value('input_07000c2cad'))
LAYOUT = WORK / 'layout_v107'
SOURCE_BUILDER = WORK / 'build_sullyland_fonts.py'
BUILDER_COPY = LAYOUT / '_font_builder_v107_runtime.py'

def main() -> None:
    source = SOURCE_BUILDER.read_text(encoding='utf-8')
    replacements = {'OUTPUT_FONT_DIR = WORK / "build" / "patched_system" / "WINDOW" / "FONT"': 'OUTPUT_FONT_DIR = LAYOUT / "build" / "patched_system" / "WINDOW" / "FONT"', 'MASKS_PATH = WORK / "font_build_masks.json"': 'MASKS_PATH = LAYOUT / "preview" / "font_build_masks.json"', 'PREVIEW_PATH = WORK / "Sullyland_10glyph_font_style_preview.json"': 'PREVIEW_PATH = LAYOUT / "preview" / "Sullyland_10glyph_font_style_preview.json"', 'report_path = WORK / "font_build_audit.json"': 'report_path = LAYOUT / "font_build_audit.json"'}
    for old, new in replacements.items():
        if old not in source:
            raise AssertionError(f'Expected font-builder setting was not found: {old}')
        source = source.replace(old, new, 1)
    if 'LAYOUT = WORK / "layout_v107"' in source:
        raise AssertionError('Refusing to inject duplicate layout configuration')
    source = source.replace(_ptp_config.value('input_7de3f887a6'), _ptp_config.value('input_c09ba3cfc8'), 1)
    BUILDER_COPY.write_text(source, encoding='utf-8')
    namespace = {'__name__': 'sullyland_v107_font_builder', '__file__': str(BUILDER_COPY)}
    exec(compile(source, str(BUILDER_COPY), 'exec'), namespace)
    namespace['main']()
    report_path = LAYOUT / 'font_build_audit.json'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    if set(report['fonts']) != {'advfont.ffu', 'advfont2.ffu', 'sysfont.ffu'}:
        raise AssertionError('The three expected FFUs were not built')
    for filename, item in report['fonts'].items():
        if item['required_han_masks'] != 3231:
            raise AssertionError(f'Unexpected Han mask count for {filename}: {item}')
        if item['preview_mask_hashes_verified'] != 20:
            raise AssertionError(f'Approved preview masks were not fully matched: {filename}')
    print(json.dumps(report, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
