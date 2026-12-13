"""Use the Eden memo viewport and shipped glyph advances to reflow descriptions."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from dataclasses import dataclass
from functools import lru_cache
from bws_ffu_font import read_uf, utf8key
from mouju_dialogue_reflow import CANVAS
from mouju_memo import TABLES, records, value
FLOWER_CAPTURE = '.screenshots/Mouju_20261123_202828_passive.png'
EDEN_LEFT, EDEN_RIGHT_SAFE = (537, 1410)
EDEN_WIDTH = CANVAS[2]
FLOWER_WIDTH = (EDEN_RIGHT_SAFE - EDEN_LEFT) * 960 / EDEN_WIDTH
FONT_STEP = 26.5
NATIVE_BOXES = {'GAME_01.cpk': (390, 150, 470, 320), 'GAME_02.cpk': (385, 150, 430, 320)}

@dataclass(frozen=True)
class MemoLayout:
    width: float
    rows: int
    advance: object

def layouts(folder):
    fonts = tuple((read_uf((folder / name).read_bytes()) for name in ('advfont1.ffu', 'msgfont.ffu')))

    @lru_cache(maxsize=8192)
    def advance(text):
        target = text.replace('**', '中' * 6)
        return FONT_STEP * max((sum((font.glyphs[font.mapping[utf8key(char)]][0] for char in target)) / normal for font, normal in zip(fonts, (58, 84), strict=True)))
    return {'GAME_01.cpk': MemoLayout(FLOWER_WIDTH, 8, advance), 'GAME_02.cpk': MemoLayout(FLOWER_WIDTH - 60, 8, lambda text: advance(text) * 0.82)}

def audit(archive, details, geometry):
    _, _, _, stride, _ = TABLES[archive]
    entries = {}
    for offset in records(details, stride, 487 if archive == 'GAME_01.cpk' else 145):
        term = int.from_bytes(details[offset:offset + 2], 'little')
        entries.setdefault(term, []).append(value(details, offset + 6, 72))
    max_row, max_width = (0, 0)
    for lines in entries.values():
        for row, line in enumerate(lines, 1):
            width = geometry.advance(line)
            if line:
                assert row <= geometry.rows and width <= geometry.width
                max_row, max_width = (max(row, max_row), max(width, max_width))
    return dict(native_box=NATIVE_BOXES[archive], text_width_limit=geometry.width, max_width=max_width, max_visible_row=max_row, line_step=34, total_entries=len(entries), width_evidence='Eden screenshot' if archive == 'GAME_01.cpk' else 'Conservative native window projection', first_entry=entries[601])
