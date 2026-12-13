"""Supplement native UI/Lua strings and reflow the frozen current Chinese text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import struct
import jieba
import zstandard
from intake import ROOT, REPORT, progress, save
from _lib import bezel_voltage as B
from _lib import lua52
from audit_current_text import appended_pool_scb
from inventory_remaining_surfaces import sarc_members, flyt_text, lua_data
BASE = ROOT / 'baseline_patch/atmosphere/contents/01008AF00EA12000/romfs/Archive'
UI_TRANSLATIONS = _ptp_config.value('ui_translations_837ad46520')
LUA_TRANSLATIONS = _ptp_config.value('lua_translations_1013487fa0')
MACRO = re.compile('#NAME\\[([12])\\]')
TOKENS = re.compile('#NAME\\[[12]\\]|…+|—+|[A-Za-z0-9]+|.', re.S)
CLOSING = set('，。！？；：、）》」』】〕〉］｝,.!?;:)]}…—')
OPENING = set('（《「『【〔〈［｛([{“‘')

def repack_scene(source, replacements):
    members = B.members(source)
    assert set(replacements) <= {m[0] for m in members}
    if not replacements:
        return source
    table = struct.unpack_from('<Q', source, 40)[0]
    count = struct.unpack_from('<H', source, 32)[0]
    nodes = {}
    for off in struct.unpack_from('<%dQ' % count, source, table):
        if source[off:off + 5] == b'ASST0':
            nameoff = struct.unpack_from('<Q', source, off + 40)[0]
            length = struct.unpack_from('<H', source, nameoff)[0]
            nodes[source[nameoff + 2:nameoff + 2 + length].decode()] = off
    out = bytearray(source[:min((m[3] for m in members))])
    for member in members:
        name, csize, usize, off, compression = member
        out.extend(bytes(-len(out) % 16))
        new_off = len(out)
        if name in replacements:
            raw = replacements[name]
            compressed = zstandard.ZstdCompressor(level=15).compress(raw) if compression == 2 else raw
            struct.pack_into('<II', out, nodes[name] + 20, len(compressed), len(raw))
        else:
            compressed = source[off:off + csize]
        struct.pack_into('<Q', out, nodes[name] + 32, new_off)
        out.extend(compressed)
    last = members[-1]
    out.extend(source[last[3] + last[1]:])
    new = bytes(out)
    after = {m[0]: m for m in B.members(new)}
    for member in members:
        if member[0] in replacements:
            assert B.unpack(new, after[member[0]]) == replacements[member[0]]
        else:
            other = after[member[0]]
            assert new[other[3]:other[3] + other[1]] == source[member[3]:member[3] + member[1]]
    return new

def patch_lua(raw):
    prefix = raw[:20]
    assert prefix[:4] == b'BZLA'
    changes = []

    class Reader(lua52.Reader):

        def string(self):
            start = self.pos
            value = super().string()
            if value in LUA_TRANSLATIONS:
                changes.append((start, self.pos, value, LUA_TRANSLATIONS[value]))
            return value
    original = lua52.parse(raw[20:])
    reader = Reader(raw[20:])
    reader.take(18)
    assert reader.proto() == original and reader.pos == len(raw) - 20
    chunk = raw[20:]
    for start, end, before, after in reversed(changes):
        encoded = after.encode('utf-8') + b'\x00'
        chunk = chunk[:start] + struct.pack('<Q', len(encoded)) + encoded + chunk[end:]
    rebuilt = lua52.parse(chunk)
    for (_, old), (_, new) in zip(lua52.walk(original), lua52.walk(rebuilt)):
        assert old['code'] == new['code']
        assert [LUA_TRANSLATIONS.get(v, v) if isinstance(v, str) else v for v in old['consts']] == new['consts']
    return (prefix + chunk, changes)

def rebuild_ui(data):
    changes = []
    replacements = {}
    for member in B.members(data):
        if not member[0].endswith('.lyt'):
            continue
        sarc = bytearray(B.unpack(data, member))
        for name, offset, file in sarc_members(bytes(sarc)):
            if not name.endswith('.bflyt'):
                continue
            for row in flyt_text(file):
                source = row['original'].rstrip()
                if source not in UI_TRANSLATIONS:
                    continue
                target = UI_TRANSLATIONS[source]
                encoded = target.encode('utf-16le') + b'\x00\x00'
                assert len(encoded) <= row['text_bytes']
                start = offset + row['section_offset'] + row['text_offset']
                sarc[start:start + row['text_bytes']] = encoded + bytes(row['text_bytes'] - len(encoded))
                struct.pack_into('<H', sarc, offset + row['section_offset'] + 86, len(encoded))
                changes.append({'member': member[0], 'bflyt': name, 'pane': row['pane'], 'source': source, 'target': target})
        assert len(sarc) == member[2]
        replacements[member[0]] = bytes(sarc)
    return (repack_scene(data, replacements) if changes else data, changes)

def main():
    output = ROOT / 'text_revision_v1'
    assert not output.exists()
    metrics = json.loads((ROOT / 'font_full_v3/metrics.json').read_text('utf-8'))
    records = [json.loads(line) for line in (ROOT / 'current_display_records.jsonl').read_text('utf-8').splitlines()]
    protected = {r['current'] for r in records if r['kind'] == 'name' and 2 <= len(r['current']) <= 12 and ('#' not in r['current'])}
    for word in protected:
        jieba.add_word(word, 1000000)
    default_names = {'1': '立花', '2': '夏美'}
    stress_names = {'1': '刘慕容司徒', '2': '刘慕容司徒'}

    def extent(text, stress=True):
        text = MACRO.sub(lambda m: (stress_names if stress else default_names)[m[1]], text)
        pen, right = (0, 0)
        for char in text:
            m = metrics[char]
            if m['bbox']:
                right = max(right, pen + m['left'] + m['bbox'][2])
            pen += m['advance']
        return max(right, pen)
    fallback = []

    def wrap(text, width, selector):
        assert '\n' not in text
        if extent(text) <= width:
            return text
        atoms = list(TOKENS.finditer(text))
        boundaries = [m.end() for m in atoms]
        protected_spans = []
        for word in protected:
            pos = text.find(word)
            while pos >= 0:
                protected_spans.append((pos, pos + len(word)))
                pos = text.find(word, pos + 1)
        segments = {end for _, _, end in jieba.tokenize(text)}
        lines = []
        start = 0
        while extent(text[start:]) > width:
            valid = [i for i in boundaries if i > start and i < len(text) and (text[i] not in CLOSING) and (text[i - 1] not in OPENING) and (not any((a < i < b for a, b in protected_spans))) and (extent(text[start:i]) <= width)]
            assert valid, selector
            punct = [i for i in valid if text[i - 1] in '，。！？；：,!?;:' or (text[i - 1] in '」』）)' and i > 1 and (text[i - 2] in '。！？!?'))]
            if punct:
                end = max(punct)
                tier = 'punctuation'
            else:
                pauses = [i for i in valid if text[i - 1] in '…—' and i - start >= 8 and (len(text) - i >= 8)]
                phrases = [i for i in valid if i in segments and text[i] not in '的地得了着过' and (text[i - 1] not in '的地得把被将和与及在向对从让给为')]
                end = max(pauses or phrases or valid)
                tier = 'pause' if pauses else 'phrase' if phrases else 'requires_manual_review'
                fallback.append({**selector, 'text': text, 'cut': end, 'tier': tier})
            lines.append(text[start:end])
            start = end
        lines.append(text[start:])
        result = '\n'.join(lines)
        assert result.replace('\n', '') == text and all((extent(line) <= width for line in lines))
        assert len(lines) <= 4
        return result
    supplement_plan = {(r['script'], r['pool_index']): r for r in json.loads((ROOT / 'translation_supplement_plan.json').read_text('utf-8'))}
    output.mkdir()
    ledger, wrap_ledger, planned = ([], [], defaultdict(dict))
    for r in records:
        text = r['current']
        selected_supplement = supplement_plan.get((r['script'], r['pool_index']))
        target = selected_supplement['target'] if selected_supplement else text
        if selected_supplement:
            assert text == selected_supplement['previous']
            assert MACRO.findall(target) == MACRO.findall(r['original'])
            ledger.append({'surface': r['kind'], **selected_supplement})
        frozen = target
        if r['kind'] == 'body':
            target = wrap(frozen, 1270, {'script': r['script'], 'pool_index': r['pool_index']})
        elif r['kind'] == 'choice':
            assert extent(target) * (48 / 56) <= 858, r
        if target != frozen:
            wrap_ledger.append({'script': r['script'], 'pool_index': r['pool_index'], 'frozen': frozen, 'wrapped': target, 'line_widths_stress': [extent(line) for line in target.split('\n')]})
        if target != text:
            if r['pool_index'] in planned[r['script']]:
                assert planned[r['script']][r['pool_index']] == target
            planned[r['script']][r['pool_index']] = target
    data = (BASE / 'script.nxonnx32.bea').read_bytes()
    replaced = {}
    for member in B.members(data):
        script = Path(member[0]).stem
        if not member[0].startswith('script/ja/') or script not in planned:
            continue
        raw = B.unpack(data, member)
        (before, code, labels), _ = appended_pool_scb(raw)
        new = bytearray(raw)
        index, pool = (struct.unpack_from('<I', raw, 24)[0], struct.unpack_from('<I', raw, 32)[0])
        for si, text in sorted(planned[script].items()):
            struct.pack_into('<I', new, index + 4 + si * 4, len(new) - pool)
            new.extend(text.encode('utf-8') + b'\x00')
        struct.pack_into('<I', new, 36, len(new) - pool)
        (after, new_code, new_labels), _ = appended_pool_scb(bytes(new))
        assert code == new_code and labels == new_labels
        assert all((a == planned[script].get(i, b) for i, (b, a) in enumerate(zip(before, after))))
        replaced[member[0]] = bytes(new)
    (output / 'script.nxonnx32.bea').write_bytes(repack_scene(data, replaced))
    lua = (BASE / 'lua.nxonnx32.bea').read_bytes()
    lua_replacements = {}
    for member in B.members(lua):
        raw = B.unpack(lua, member)
        patched, changes = patch_lua(raw)
        if changes:
            lua_replacements[member[0]] = patched
            for _, _, source, target in changes:
                ledger.append({'surface': 'Lua', 'member': member[0], 'source': source, 'target': target, 'provenance': 'reused_user_accepted_model_supplement_same_original_resources_no_donor_match'})
    (output / 'lua.nxonnx32.bea').write_bytes(repack_scene(lua, lua_replacements))
    for source in sorted((ROOT / 'original_ui_romfs/Archive').glob('*.bea')):
        if source.name.startswith('debug.'):
            continue
        patched, changes = rebuild_ui(source.read_bytes())
        if changes:
            (output / source.name).write_bytes(patched)
            for item in changes:
                ledger.append({'surface': 'UI', 'archive': source.name, **item, 'provenance': 'reused_user_accepted_model_supplement_same_original_resources_no_donor_match'})
    save(output / 'translation_supplements.json', ledger)
    save(output / 'soft_wrap_ledger.json', wrap_ledger)
    save(output / 'wrap_fallback_review.json', fallback)
    save(REPORT / '补译与排版初版.json', {'supplemented_fields': len(ledger), 'supplemented_by_surface': dict(Counter((r['surface'] for r in ledger))), 'wrapped_bodies': len(wrap_ledger), 'new_soft_lf': sum((r['wrapped'].count('\n') for r in wrap_ledger)), 'fallback_boundaries': len(fallback), 'font': str(ROOT / 'font_full_v3/main.bffnt'), 'width': 1270, 'width_units': 'native 1920-layout logical units, 56x60 font and 47 CJK advance', 'stress_name_characters_per_slot': 5, 'runtime_tested': False})
    progress(f"补译与语义排版初版已生成：补充{len(ledger)}个字段，正文新增软换行{sum((r['wrapped'].count(chr(10)) for r in wrap_ledger))}处；去换行正文与定稿逐字相同，指令/跳转/姓名宏保留。正在复核短行和短语断点。")
    print(json.dumps({'supplements': len(ledger), 'wrapped_bodies': len(wrap_ledger), 'fallback': len(fallback), 'output': str(output)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
