"""Inspect source prefixes and the corresponding live native glyph allocation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys
import json
import re
import struct
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_sully_layout_review'))
from inspect_eden_memory import Reader
audit = json.loads((ROOT / _ptp_config.value('input_db13efd7cc')).read_text('utf-8'))
reader = Reader(audit['pid'])
rows = []
try:
    for hit in audit['hits']:
        if hit['kind'] == 'main':
            continue
        address = hit['address']
        before = reader.read(address - 160, 160)
        prefix = before[before.rfind(b'\x00') + 1:]
        source = prefix + reader.read(address, 2048).split(b'\x00', 1)[0]
        text = source.decode('utf-8', errors='replace')
        clean = re.sub('#[A-Za-z_0-9]+\\[[^\\]]*\\]', '', text)
        count = len(clean)
        array = address - len(prefix) - count * 80
        glyphs = []
        for index in range(count):
            raw = reader.read(array + index * 80, 80)
            if len(raw) != 80:
                break
            code, length = struct.unpack_from('<II', raw, 68)
            if length not in (1, 2, 3, 4):
                break
            try:
                char = code.to_bytes(length, 'big').decode('utf-8')
            except (ValueError, OverflowError):
                break
            x, y = struct.unpack_from('<2f', raw, 40)
            half, scale = (struct.unpack_from('<f', raw, 24)[0], struct.unpack_from('<f', raw, 32)[0])
            glyphs.append(dict(char=char, x=x, y=y, right=x + half * scale, left=x - half * scale))
        row = dict(address=hex(address), source_start=hex(address - len(prefix)), prefix=prefix.decode('utf-8', errors='replace'), source=text, count=count, array=hex(array), glyphs=glyphs)
        possible_widget = address - len(prefix) - 64
        row['possible_widget'] = hex(possible_widget)
        row['widget_head_hex'] = reader.read(possible_widget, 64).hex()
        row['widget_bounds'] = struct.unpack('<2f', reader.read(possible_widget + 2120, 8))
        preceding = reader.read(address - 24576, 24576)
        candidates = []
        pos = preceding.find(struct.pack('<II', ord('~'), 1))
        while pos >= 0:
            at = address - 24576 + pos - 68
            raw = reader.read(at, count * 80)
            found = []
            for i in range(count):
                code, n = struct.unpack_from('<II', raw, i * 80 + 68)
                if n not in (1, 2, 3, 4):
                    break
                try:
                    char = code.to_bytes(n, 'big').decode('utf-8')
                except (ValueError, OverflowError):
                    break
                x, y = struct.unpack_from('<2f', raw, i * 80 + 40)
                half = struct.unpack_from('<f', raw, i * 80 + 24)[0]
                scale = struct.unpack_from('<f', raw, i * 80 + 32)[0]
                found.append(dict(char=char, x=x, y=y, right=x + half * scale))
            if len(found) >= 4:
                candidates.append(dict(array=hex(at), glyphs=found))
            pos = preceding.find(struct.pack('<II', ord('~'), 1), pos + 1)
        row['nearby_glyph_allocations'] = candidates
        if len(glyphs) == count and ''.join((g['char'] for g in glyphs)) == clean:
            row['matched_native_allocation'] = True
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    (ROOT / _ptp_config.value('input_d34492d542')).write_text(json.dumps(rows, ensure_ascii=False, indent=2), 'utf-8')
finally:
    reader.close()
