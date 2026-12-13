"""Inventory display strings and current donor candidates before font approval."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from pathlib import Path
import json
import re
import sqlite3
import struct
import sys
from intake import REPORT, ROOT, SCRIPTS, progress, save
from _lib import bezel_voltage as B
KANA = re.compile('[ぁ-ヿ]')

def appended_pool_scb(raw):
    """Validate this old patch's append-only pool through its actual u32 index.

    The old Japanese strings remain as unindexed bytes. A diagnostic-only
    compact copy lets the original strict reader validate commands and labels;
    no native resource is rewritten by this inspection.
    """
    assert raw[:4] == b'scb_'
    code, clen, aux, alen, index, ilen, pool, plen = struct.unpack_from('<8I', raw, 8)
    assert code == 40 and code + clen == aux and (aux + alen == index)
    assert index + ilen == pool and pool + plen == len(raw)
    count = struct.unpack_from('<I', raw, index)[0]
    assert ilen == 4 + 4 * count
    offsets = struct.unpack_from('<%dI' % count, raw, index + 4)
    physical = set()
    pos = pool
    while pos < len(raw):
        physical.add(pos)
        end = raw.index(b'\x00', pos)
        raw[pos:end].decode('utf-8')
        pos = end + 1
    assert {pool + offset for offset in offsets} <= physical
    rebuilt = bytearray(raw[:pool])
    compact_pool = bytearray()
    for i, offset in enumerate(offsets):
        start = pool + offset
        end = raw.index(b'\x00', start)
        struct.pack_into('<I', rebuilt, index + 4 + 4 * i, len(compact_pool))
        compact_pool.extend(raw[start:end + 1])
    struct.pack_into('<I', rebuilt, 36, len(compact_pool))
    rebuilt.extend(compact_pool)
    parsed = B.scb(bytes(rebuilt))
    return (parsed, len(physical - {pool + offset for offset in offsets}))

def main():
    selected = {row['id'] for row in json.loads((ROOT / 'source_audit/scripts.json').read_text('utf-8'))}
    original_root = ROOT / 'original_romfs/Archive'
    baseline_root = ROOT / 'baseline_patch/atmosphere/contents/01005EB00EA10000/romfs/Archive'
    original = (original_root / 'script.nxonnx32.bea').read_bytes()
    baseline = (baseline_root / 'script.nxonnx32.bea').read_bytes()
    old_members = {m[0]: m for m in B.members(original)}
    new_members = {m[0]: m for m in B.members(baseline)}
    assert old_members.keys() == new_members.keys()
    characters = set()
    residual = []
    displays = []
    counts = Counter()
    for sid in sorted(selected):
        member = 'script/ja/' + sid + '.scb'
        old_strings, old_commands, old_labels = B.scb(B.unpack(original, old_members[member]))
        (new_strings, new_commands, new_labels), unindexed = appended_pool_scb(B.unpack(baseline, new_members[member]))
        counts['historical_unindexed_strings_not_visible'] += unindexed
        assert old_commands == new_commands and old_labels == new_labels
        for offset, opcode, args in old_commands:
            if opcode in (11, 12):
                indices = args[:1]
                kind = 'name' if opcode == 11 else 'body'
            elif opcode == 19:
                indices = args[::3]
                kind = 'choice'
            else:
                continue
            for index in indices:
                before, after = (old_strings[index], new_strings[index])
                if not before:
                    assert not after
                    continue
                row = {'script': sid, 'offset': offset, 'pool_index': index, 'kind': kind, 'original': before, 'current': after}
                displays.append(row)
                counts[kind] += 1
                counts['unchanged_' + kind] += before == after
                counts['existing_soft_lf_' + kind] += after.count('\n')
                characters.update(after)
                if KANA.search(after):
                    residual.append(row)
    with (ROOT / 'current_display_records.jsonl').open('w', encoding='utf-8') as stream:
        for row in displays:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    save(ROOT / 'kana_review_candidates.json', residual)
    table_review = []
    for source in sorted(original_root.glob('static~*.bea')):
        data = source.read_bytes()
        member, = B.members(data)
        raw = B.unpack(data, member)
        old_strings = B.bin_strings(raw)
        patched = baseline_root / source.name
        if patched.exists():
            new_data = patched.read_bytes()
            new_member, = B.members(new_data)
            new_strings = B.bin_strings(B.unpack(new_data, new_member))
            assert len(old_strings) == len(new_strings)
        else:
            new_strings = old_strings
        for index, (before, after) in enumerate(zip(old_strings, new_strings)):
            if KANA.search(before) or before != after:
                table_review.append({'file': source.name, 'index': index, 'original': before, 'current': after, 'changed': before != after})
                characters.update(after)
    save(ROOT / 'static_table_review.json', table_review)
    characters = {c for c in characters if ord(c) >= 32}
    (ROOT / 'font_required_current_upper_bound.txt').write_text(''.join(sorted(characters)), 'utf-8')
    database, = (ROOT / 'donor').glob('*.sqlite')
    con = sqlite3.connect('file:' + str(database) + '?mode=ro', uri=True)
    donor_count = con.execute('SELECT COUNT(*) FROM artificialtrans').fetchone()[0]
    con.close()
    summary = {'selected_scripts': len(selected), 'display_counts': dict(counts), 'kana_candidate_records': len(residual), 'kana_candidate_unique_strings': len({r['current'] for r in residual}), 'kana_review_is_not_confirmed_untranslated_count': True, 'static_table_candidate_fields': len(table_review), 'required_current_upper_bound_characters': len(characters), 'donor_rows': donor_count, 'donor_provenance': 'User-supplied archive states DeepSeek-V4.1-Flash machine translation, unproofread; rengong is only a column label.', 'patch_modified': False, 'font_approval_pending': True, 'runtime_tested': False}
    save(REPORT / '现有文本初查.json', summary)
    progress(f"现有补丁显示字段已按原生指令核对：正文{counts['body']}、选项{counts['choice']}；假名候选{len(residual)}条仅列入语境复核，不当作已确认漏译。静态表及菜单结构继续单独盘点，字体预览前未制作补丁。")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('KANA SAMPLES', json.dumps(residual[:8], ensure_ascii=False))
if __name__ == '__main__':
    main()
