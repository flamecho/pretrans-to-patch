"""Read-only native layouts and conservative donor preflight before font approval."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import collections
import hashlib
import json
import re
import sqlite3
import struct
import sys
from pathlib import Path
SKILL = Path(_ptp_config.value('input_baaf3ebde9'))
sys.path.insert(0, str(SKILL))
from _lib.bezel_voltage import members, unpack, bin_strings
from _lib.lua52 import parse, walk, dis
WORK = Path(__file__).resolve().parents[1]

def sarc(data):
    assert data[:4] == b'SARC' and data[6:8] == b'\xff\xfe'
    header, size, payload = struct.unpack_from('<H2xII', data, 4)
    assert size == len(data)
    assert data[header:header + 4] == b'SFAT'
    sfat_size, count = struct.unpack_from('<HH', data, header + 4)
    table = header + sfat_size
    names = table + count * 16
    assert data[names:names + 4] == b'SFNT'
    names += struct.unpack_from('<H', data, names + 4)[0]
    for i in range(count):
        h, attr, start, end = struct.unpack_from('<4I', data, table + i * 16)
        assert attr >> 24 == 1 and start <= end and (payload + end <= len(data))
        name_start = names + (attr & 16777215) * 4
        name = data[name_start:data.index(b'\x00', name_start)].decode('utf-8')
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        yield (name, data[payload + start:payload + end])

def layout(data):
    assert data[:4] == b'FLYT' and data[4:6] == b'\xff\xfe'
    head = struct.unpack_from('<H', data, 6)[0]
    version, size, count = struct.unpack_from('<IIH', data, 8)
    assert size == len(data)
    pos, stack, previous, fonts, rows = (head, [], None, [], [])
    for _ in range(count):
        tag = data[pos:pos + 4]
        length = struct.unpack_from('<I', data, pos + 4)[0]
        assert length >= 8 and pos + length <= len(data)
        block = data[pos:pos + length]
        if tag == b'fnl1':
            n = struct.unpack_from('<H', block, 8)[0]
            for i in range(n):
                off = 12 + struct.unpack_from('<I', block, 12 + i * 4)[0]
                fonts.append(block[off:block.index(b'\x00', off)].decode('utf-8'))
        if tag == b'pas1':
            assert previous is not None
            stack.append(previous)
        elif tag == b'pae1':
            stack.pop()
        elif tag in (b'pan1', b'pic1', b'txt1', b'wnd1', b'bnd1', b'prt1'):
            name = block[12:36].split(b'\x00')[0].decode('utf-8')
            translate = struct.unpack_from('<3f', block, 44)
            scale = struct.unpack_from('<2f', block, 68)
            dimensions = struct.unpack_from('<2f', block, 76)
            pane = {'name': name, 'scale': scale, 'translation': translate, 'size': dimensions}
            if tag == b'txt1':
                buffer_len, text_len, mat, font = struct.unpack_from('<4H', block, 84)
                text_off = struct.unpack_from('<I', block, 100)[0]
                end = text_off
                if text_off:
                    while block[end:end + 2] != b'\x00\x00':
                        assert end + 2 <= len(block)
                        end += 2
                text = block[text_off:end].decode('utf-16-le') if text_off else ''
                row = {**pane, 'section_offset': pos, 'parent_path': [p['name'] for p in stack], 'ancestors': list(stack), 'text': text, 'buffer_bytes': buffer_len, 'font_index': font, 'font_size': struct.unpack_from('<2f', block, 112), 'char_spacing': struct.unpack_from('<f', block, 120)[0], 'line_spacing': struct.unpack_from('<f', block, 124)[0], 'flags': block[94], 'rgba_top': list(block[104:108]), 'rgba_bottom': list(block[108:112]), 'shadow_offset': struct.unpack_from('<2f', block, 132), 'shadow_scale': struct.unpack_from('<2f', block, 140), 'shadow_fore': list(block[148:152]), 'shadow_back': list(block[152:156])}
                rows.append(row)
            previous = pane
        pos += length
    assert pos == len(data) and (not stack)
    for row in rows:
        row['font'] = fonts[row['font_index']] if row['font_index'] != 65535 else None
    return {'version': hex(version), 'fonts': fonts, 'text_panes': rows}

def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    out = WORK / 'analysis' / 'display_inventory'
    out.mkdir(parents=True, exist_ok=True)
    layouts, tables, lua, containers = ([], [], [], [])
    for archive in sorted((WORK / 'original/effective/romfs/Archive').glob('*.bea')):
        if archive.name.startswith('script'):
            continue
        data = archive.read_bytes()
        for member in members(data):
            name = member[0]
            raw = unpack(data, member)
            context = {'archive': archive.name, 'member': name}
            if raw[:4] == b'SARC':
                nested = list(sarc(raw))
                containers.append({**context, 'members': [[n, len(b), b[:4].hex()] for n, b in nested]})
                for n, b in nested:
                    if b[:4] == b'FLYT':
                        p = out / 'layouts' / archive.name / name / n
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(b)
                        layouts.append({**context, 'nested': n, 'sha256': hashlib.sha256(b).hexdigest(), **layout(b)})
            elif raw[:4] == b'BIN_':
                try:
                    strings = bin_strings(raw)
                except UnicodeDecodeError as exc:
                    tables.append({**context, 'encoding_unresolved': str(exc)})
                else:
                    tables.append({**context, 'strings': strings})
            elif raw[:4] == b'BZLA':
                p = parse(raw[20:])
                lua.append({**context, 'protos': [{'path': path, 'consts': q['consts'], 'dis': list(dis(q))} for path, q in walk(p)]})
    for name, data in [('layouts.json', layouts), ('tables.json', tables), ('lua.json', lua), ('containers.json', containers)]:
        save_json(out / name, data)
    rows = (WORK / 'analysis/extracted/narrative_ja.txt').read_text(encoding='utf-8-sig').splitlines()
    database, = (WORK / 'original/donor').glob('*.sqlite')
    db = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)
    exact, normalized = (collections.defaultdict(list), collections.defaultdict(list))

    def norm(s):
        return re.sub('[\\u3000 \\r\\n\\t]', '', s)
    donor_count = 0
    for i, source, value in db.execute('select id,source,machineTrans from artificialtrans'):
        obj = json.loads(value)
        target = obj.get('rengong', '')
        donor_count += 1
        if isinstance(target, str) and target:
            candidate = {'donor_id': i, 'source': source, 'target': target}
            exact[source].append(candidate)
            normalized[norm(source)].append(candidate)
    db.close()
    counts, matched, missing, ambiguous = (collections.Counter(), [], [], [])
    required = set()
    for index, source in enumerate(rows, 1):
        candidates, method = (exact.get(source), 'exact')
        if not candidates:
            candidates, method = (normalized.get(norm(source)), 'whitespace_normalized')
        if not candidates:
            counts['missing'] += 1
            missing.append({'line': index, 'source': source})
            continue
        targets = {c['target'] for c in candidates}
        if len(targets) > 1:
            counts['ambiguous'] += 1
            ambiguous.append({'line': index, 'source': source, 'candidates': candidates})
            continue
        target = next(iter(targets))
        counts[method] += 1
        matched.append({'line': index, 'source': source, 'method': method, **candidates[0]})
        required.update(target)
    summary = {'donor_rows': donor_count, 'source_rows': len(rows), 'counts': dict(counts), 'required_current_candidate_chars': len(required), 'candidate_only': True, 'context_review_completed': False, 'provenance': 'DeepSeek-V4.1-Flash机翻，原说明未校对'}
    save_json(out / 'donor_preflight_summary.json', summary)
    save_json(out / 'donor_missing.json', missing)
    save_json(out / 'donor_ambiguous.json', ambiguous)
    with (out / 'donor_candidate_matches.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
        for row in matched:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    (out / 'candidate_required_chars.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    print(json.dumps({'layouts': len(layouts), 'panes': sum((len(x['text_panes']) for x in layouts)), 'tables': len(tables), 'lua': len(lua), 'donor_preflight': summary}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
