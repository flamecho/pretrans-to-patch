"""Final-resource readback: typed scripts, frozen strings, native code and font."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
from elftools.elf.elffile import ELFFile
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
sys.path.insert(0, _ptp_config.value('input_47b8d4dc7a'))
from stcm2l_jewelic import layout, u
from jewelic_uf import read_font, decode_record
from cpk import CPK
from layout_and_write import encode, decode, measure, native_count
from verify_page_paths import audit

def text_object(raw, p):
    kind, words, one, n = struct.unpack_from('<4I', raw, p)
    assert kind == 0 and one == 1 and (n == words * 4)
    payload = raw[p + 16:p + 16 + n]
    first = payload.index(0)
    assert not any(payload[first:])
    return decode(payload[:first])

def main():
    cpk = CPK(str(WORK / 'build/INSTALL.rebuilt.cpk'))
    proof = json.loads((WORK / 'reports/cpk_rebuild_proof.json').read_text('utf-8'))
    assert hashlib.sha256((WORK / 'build/INSTALL.rebuilt.cpk').read_bytes()).hexdigest() == proof['sha256']
    entries = {e['name']: e for e in cpk.entries}
    scripts = json.loads((WORK / 'reports/script_write_proofs.json').read_text('utf-8'))
    script_bytes = {r['member']: cpk.raw(entries[r['member']]) for r in scripts}
    for row in scripts:
        name = row['member']
        new = script_bytes[name]
        layout(new)
        assert hashlib.sha256(new).hexdigest() == row['sha256']
        assert all((row[k] for k in ['inverse_identical', 'untouched_intervals_identical', 'insertion_inverse_identical']))
    import text_inventory as inventory
    inventory.object_text = lambda data, p: text_object(data, p) if 80 <= p < len(data) - 16 and struct.unpack_from('<I', data, p)[0] == 0 and (u(data, p + 8) == 1) and (u(data, p + 12) == u(data, p + 4) * 4) and (0 < u(data, p + 12) <= 65536) else None
    seen = Counter()
    body_rows = 0
    maximum = 0
    tokens = 0
    frozen = defaultdict(list)
    for line in (WORK / 'reports/layout_ledger.jsonl').read_text('utf-8').splitlines():
        r = json.loads(line)
        frozen[r['member'], r['role']].append(r)
    for name, new in script_bytes.items():
        path = WORK / 'build/members' / name
        assert path.read_bytes() == new
        current, _ = inventory.inventory_file(path)
        by_role = defaultdict(list)
        for r in current:
            by_role[r['role']].append(r)
        roles = {role for member, role in frozen if member == name}
        for role in roles:
            expected = frozen[name, role]
            actual = by_role[role]
            assert len(expected) == len(actual), (name, role, len(expected), len(actual))
            for a, b in zip(expected, actual):
                assert b['source'] == a['target_frozen'], (a['id'], a['target_frozen'], b['source'])
                if role in ('body', 'body_variant'):
                    assert b['source_parts'] == a['soft_rows'], a['id']
                    for row in b['source_parts']:
                        assert measure(row) <= 414 and native_count(row) <= 46
                        if row:
                            assert row[0] not in '，。！？；：、,.!?;:）】」』》〉％%'
                        maximum = max(maximum, measure(row))
                        body_rows += 1
                macros = lambda s: re.findall('#Name\\[[^]]*\\]', s)
                assert macros(a['source']) == macros(b['source']), a['id']
                tokens += len(macros(b['source']))
                seen[role] += 1
        path_proof = audit(new)
        assert path_proof['max_conservative_body_calls'] <= 3, (name, path_proof)
    table_count = 0
    for row in json.loads((WORK / 'reports/table_layout.json').read_text('utf-8')):
        data = cpk.raw(entries[row['member']])
        raw = data[row['offset']:row['offset'] + row['capacity']].split(b'\x00')[0]
        expected = row.get('target_wrapped', row['target_frozen'])
        assert decode(raw) == expected
        assert decode(raw).replace('#n', '') == row['target_frozen']
        table_count += 1
    elf = (WORK / 'build/EBOOT.final.ELF').read_bytes()
    assert elf == (WORK / 'build/EBOOT.v100.readback.ELF').read_bytes()
    native = json.loads((WORK / 'reports/elf_write_proof.json').read_text('utf-8'))
    for row in native['native_fields']:
        at = row['va'] + 192
        raw = elf[at:at + row['changed_capacity']].split(b'\x00')[0]
        assert decode(raw) == row['target_frozen']
    for row in native['utf8_fields']:
        at = row['va'] + 192
        assert elf[at:at + row['capacity']].split(b'\x00')[0].decode('utf-8') == row['target']
    aliases = json.loads((WORK / 'reports/name_conversion_proof.json').read_text('utf-8'))
    restored = bytearray(elf)
    with (WORK / 'original/EBOOT.ELF').open('rb') as f:
        original_elf = ELFFile(f)
        relocation_sites = []
        for section in original_elf.iter_sections():
            if section['sh_type'] == 1879048352:
                data = section.data()
                for at in range(0, len(data), 8):
                    relocation_sites.append(struct.unpack_from('<I', data, at)[0])
    for edit in aliases['executable_edits']:
        at = int(edit['va'], 16)
        assert at not in relocation_sites
        assert u(elf, at + 192) == int(edit['patched'], 16)
        struct.pack_into('<I', restored, at + 192, int(edit['original'], 16))
    assert restored == (WORK / 'build/EBOOT.ELF').read_bytes()
    font_raw = cpk.raw(entries['system/380'])
    font = read_font(font_raw)
    codec = json.loads((WORK / 'reports/alias_codec.json').read_text('utf-8'))
    assert len(font.mapping) == 7949
    blanks = []
    for char, code in codec['unicode_to_code'].items():
        record = font.records[font.mapping[int(code, 16)]]
        if not any(decode_record(record)) and (not char.isspace()):
            blanks.append(char)
    assert not blanks, blanks
    report = dict(script_members=len(scripts), visible_groups=dict(seen), body_rows=body_rows, maximum_row_width=maximum, dynamic_name_tokens=tokens, table_fields=table_count, cp932_native_fields=len(native['native_fields']), utf8_native_fields=len(native['utf8_fields']), glyphs=len(font.mapping), required_characters=len(codec['unicode_to_code']), missing_glyphs=0, frozen_text_exact=True, macro_identity=True, branch_page_rows_max=3, code_edits_relocation_free=True, final_elf_sha256=hashlib.sha256(elf).hexdigest(), all_packaged_font_bytes=hashlib.sha256(font_raw).hexdigest(), runtime_tested=False)
    (WORK / 'reports/final_resource_readback.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
