"""Reconcile original resources and current delivered GHP patch by stable fields."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile
WORK = Path(__file__).resolve().parent
sys.path[:0] = [_ptp_config.value('input_1bf0f45ef0'), _ptp_config.value('input_9365bf7d49')]
from cpk import CPK
from ghp_revision_format import layout, u, verify as typed_verify
from prepare_ghp_translation import ghp
from gstl_native import read as table_read
PREFIX = 'atmosphere/contents/01002AB02254C000/romfs/'
KANA = re.compile('[ぁ-ゖァ-ヺー]')
JP = re.compile('[ぁ-ゖァ-ヺー一-鿿]')
MACRO = re.compile('#[A-Za-z_0-9]+\\[[^\\]]*\\]')

def objects(blob, start, n, size):
    """Enumerate self-contained owned aligned string objects, including empty slots."""
    out = []
    p = start + 12 + n * 12
    end = start + size
    while p + 20 <= end:
        a, words, active, length = struct.unpack_from('<4I', blob, p)
        if a == 0 and active == 1 and (length >= 4) and (length % 4 == 0) and (words * 4 == length) and (p + 16 + length <= end):
            b = blob[p + 16:p + 16 + length]
            zero = b.find(0)
            if zero >= 0 and (not any(b[zero:])) and (zero + 4 & ~3 == length):
                try:
                    text = b[:zero].decode('utf-8')
                except UnicodeError:
                    pass
                else:
                    out.append((p, text))
                    p += 16 + length
                    continue
        p += 4
    return out

def main():
    baseline = WORK / 'baseline'
    baseline.mkdir(exist_ok=True)
    original_dir = WORK / 'scripts_all'
    original_dir.mkdir(exist_ok=True)
    delivered, = Path(_ptp_config.value('input_0fd2eb12df')).glob('*Glass Heart Princess*.zip')
    expected = '9186366a4c3bd36c95f3fa795b2e6ca1d9066e21042e241f8107cf7be63affe9'
    assert hashlib.sha256(delivered.read_bytes()).hexdigest() == expected
    with zipfile.ZipFile(delivered) as z:
        assert z.testzip() is None
        for name in ('STORY_01', 'STORY_02', 'SYSTEM'):
            p = baseline / (name + '.CPK')
            if not p.exists():
                p.write_bytes(z.read(PREFIX + p.name))
            else:
                assert p.read_bytes() == z.read(PREFIX + p.name)
        ipsname, = [n for n in z.namelist() if n.lower().endswith('.ips')]
        ips = z.read(ipsname)
        (baseline / 'baseline.ips').write_bytes(ips)
        image = bytearray((WORK / 'main.flat').read_bytes())
        pos = 5
        last = 0
        records = 0
        assert ips.startswith(b'PATCH') and ips.endswith(b'EOF')
        while pos < len(ips) - 3:
            at = int.from_bytes(ips[pos:pos + 3], 'big') - 256
            n = int.from_bytes(ips[pos + 3:pos + 5], 'big')
            pos += 5
            assert n and last <= at and (at + n <= len(image))
            image[at:at + n] = ips[pos:pos + n]
            pos += n
            last = at + n
            records += 1
        assert pos == len(ips) - 3
        (baseline / 'main.patched.flat').write_bytes(image)
    aligned = [json.loads(s) for s in (WORK / 'aligned_rows.jsonl').open(encoding='utf-8')]
    roles = {}
    groups = {}
    for i, r in enumerate(aligned):
        for j, (p, t, k, role) in enumerate(r['records']):
            roles[r['archive'] + '/' + r['file'], p] = (role, 'aligned', i, j)
        groups[i] = r
    pairs = []
    raw_scripts = {}
    check = Counter()
    tables = {}
    data_members = []
    proven = {}
    for archive in ('STORY_01', 'STORY_02', 'SYSTEM'):
        old = CPK(str(WORK / 'resources' / (archive + '.CPK')))
        new = CPK(str(baseline / (archive + '.CPK')))
        assert [r['name'] for r in old.entries] == [r['name'] for r in new.entries]
        try:
            for a, b in zip(old.entries, new.entries):
                key = archive + '/' + a['name']
                if a['name'].upper().endswith('.DAT'):
                    src = old.raw(a)
                    dst = new.raw(b)
                    if not src.startswith(b'STCM2L'):
                        continue
                    path = original_dir / key
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_bytes(src)
                    path = baseline / 'scripts' / key
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_bytes(dst)
                    gen = u(src, 40)
                    try:
                        sc, sr = layout(src, gen)
                        dc, dr = layout(dst, gen)
                    except Exception as e:
                        raise ValueError(key) from e
                    assert len(sc) == len(dc), (key, len(sc), len(dc))
                    raw_scripts[key] = (src, ghp.scan_nodes(src))
                    targets = {}
                    noops = []
                    field_map = {}
                    outrows = []
                    restore = bytearray(dst)
                    source_starts = list(sc)
                    command_map = dict(zip(sc, dc))
                    anchors = {**command_map, **{a + 12: b + 12 for a, b in command_map.items() if sc[a] == dc[b] == (0, 0, 16)}}
                    for ci, ((op, n, size), (dp, dn, dsize)) in enumerate(zip(sc.values(), dc.values())):
                        sp = source_starts[ci]
                        tp = command_map[sp]
                        sa = objects(src, sp, n, size)
                        da = objects(dst, tp, dn, dsize)
                        assert len(sa) == len(da), (key, ci, sa, da)
                        if op >= 4096 and op < 1073741824:
                            if dp == 60:
                                assert n == dn == 1 and u(src, sp - 4) == 1 and (u(dst, tp - 4) == 0)
                                struct.pack_into('<II', restore, tp - 4, 1, anchors[op])
                                noops.append(sp)
                            else:
                                assert dp == anchors[op], (key, ci, hex(op), hex(dp))
                        else:
                            assert op == dp, (key, ci, op, dp)
                        assert n == dn
                        for oi, ((sf, jp), (df, zh)) in enumerate(zip(sa, da)):
                            field_map[sf] = df
                            if jp != zh:
                                targets[sf] = zh
                            role = roles.get((key, sf), ('unclassified', None, None, None))
                            row = {'id': f'{key}@cmd{ci}/str{oi}', 'file': key, 'command_index': ci, 'literal_index': oi, 'source_field': sf, 'baseline_field': df, 'op': op, 'baseline_op': dp, 'source': jp, 'baseline': zh, 'role': role[0], 'alignment_group': role[2], 'alignment_part': role[3]}
                            outrows.append(row)
                    typed_verify(src, bytes(restore), targets)
                    check['scripts'] += 1
                    check['commands'] += len(sc)
                    check['source_fields'] += len(field_map)
                    check['baseline_changed_strings'] += len(targets)
                    check['legacy_noops'] += len(noops)
                    proven[key] = {'commands': len(sc), 'original_sha256': hashlib.sha256(src).hexdigest(), 'baseline_sha256': hashlib.sha256(dst).hexdigest(), 'noops': noops, 'typed_inverse': True}
                    pairs.extend(outrows)
                    if check['scripts'] % 25 == 0:
                        print('reconciled', check['scripts'], 'scripts', check['source_fields'], 'fields', flush=True)
                elif a['name'].startswith('DATABASE/'):
                    src = old.raw(a)
                    dst = new.raw(b)
                    path = WORK / 'tables_source' / a['name']
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_bytes(src)
                    path = baseline / 'tables' / a['name']
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_bytes(dst)
                    data_members.append({'file': key, 'magic': src[:4].decode('ascii', errors='replace'), 'bytes': len(src), 'changed': src != dst})
                    if a['name'].endswith('.gstr'):
                        source = table_read(src)['rows']
                        current = table_read(dst)['rows']
                        assert [(r['key'], r['id']) for r in source] == [(r['key'], r['id']) for r in current]
                        tables[key] = [dict(id=s['key'], source=s['value'], baseline=t['value']) for s, t in zip(source, current)]
        finally:
            old.f.close()
            new.f.close()
    kinds = ghp.classify_global([nodes for key, (blob, nodes) in raw_scripts.items() if '/init/' not in key])
    extra_roles = {}
    for key, (blob, nodes) in raw_scripts.items():
        if '/init/' in key:
            continue
        for start, span, k, ref, text in nodes:
            field = start + (36 if k == 3 else 32 + 12 * k) - 16
            extra_roles[key, field] = kinds[k, ref]
    for r in pairs:
        if r['role'] == 'unclassified':
            r['role'] = extra_roles.get((r['file'], r['source_field']), 'internal_or_extra')
    counts = Counter((r['role'] for r in pairs))
    residual = [r for r in pairs if KANA.search(MACRO.sub('', r['baseline'])) and (not r['baseline'].startswith('s_'))]
    displays = [r for r in residual if r['role'] in ('TEXT', 'NAME', 'CHOICE')]
    bad = [r for r in pairs if '�' in r['baseline']]
    summary = {'baseline_zip': str(delivered), 'baseline_sha256': expected, 'ips_records': records, 'counts': dict(check), 'roles': dict(counts), 'remaining_kana_display_fields': len(displays), 'remaining_kana_other_fields': len(residual) - len(displays), 'replacement_character_fields': len(bad), 'database_members': data_members, 'runtime_tested': False}
    with (WORK / 'baseline_fields.jsonl').open('w', encoding='utf-8') as stream:
        for r in pairs:
            stream.write(json.dumps(r, ensure_ascii=False) + '\n')
    for filename, value in (('baseline_audit_summary.json', summary), ('baseline_source_proofs.json', proven), ('baseline_tables.json', tables), ('remaining_display_fields.json', displays), ('remaining_other_fields.json', [r for r in residual if r not in displays]), ('baseline_corrupted_fields.json', bad)):
        (WORK / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('residual_display_examples', [(r['file'], r['source_field'], r['baseline']) for r in displays[:20]])
if __name__ == '__main__':
    main()
