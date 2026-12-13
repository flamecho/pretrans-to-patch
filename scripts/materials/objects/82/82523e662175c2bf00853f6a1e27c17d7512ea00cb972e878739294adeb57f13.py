"""Independent delivered ZIP/source comparison for Vinculum UI and metadata."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import copy
import hashlib
import io
import json
import re
import struct
import zipfile
import argparse
import UnityPy
from fontTools.ttLib import TTFont
from build_vinculum_zh import parse, verify_flow
ROOT = Path(__file__).resolve().parents[1]
W = ROOT / _ptp_config.value('input_ce820fe1a7')
PREFIX = 'atmosphere/contents/0100AD300B786000/romfs/'
META = 'Data/Managed/Metadata/global-metadata.dat'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def literals(raw):
    magic, version, table, n, pool, size = struct.unpack_from('<6I', raw)
    assert (magic, version) == (4205910959, 24)
    entries = []
    for length, offset in struct.iter_unpack('<II', raw[table:table + n]):
        assert offset + length <= size
        entries.append((length, offset, raw[pool + offset:pool + offset + length]))
    return entries

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--version', default='0.2.1')
    args = ap.parse_args()
    path = W / ('repair_v' + args.version + '.zip')
    source = W / 'unpacked/romfs'
    stats = {}
    required = set()
    font_cmaps = {}
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(W / 'final.zip') as previous:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        report = json.loads(z.read('校验报告.json'))
        assert report['patch_version'] == args.version and (not report['runtime_tested'])
        payload = {n[len(PREFIX):]: z.read(n) for n in z.namelist() if n.startswith(PREFIX)}
        sums = {n: s for s, n in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert sums == {n: sha(z.read(n)) for n in z.namelist() if n.startswith('atmosphere/')}
        if args.version == '0.3.0':
            from repair_vinculum_runtime_wrap import PC, DEST, OLD, NEW, execute_fit_block
            from kaleido_native_tables import memory_image
            native_nso = (W / 'unpacked/exefs/main').read_bytes()
            native = memory_image(native_nso)
            bid = native_nso[64:96].hex().upper()
            ips_name = f'atmosphere/exefs_patches/Vinculum_zh_140/{bid}.ips'
            ips = z.read(ips_name)
            assert len(ips) == 17 and ips[:5] == b'PATCH' and (ips[-3:] == b'EOF')
            offset = int.from_bytes(ips[5:8], 'big') - 256
            assert (offset, int.from_bytes(ips[8:10], 'big')) == (PC, 4)
            assert native[offset:offset + 4] == OLD and ips[10:14] == NEW
            native[offset:offset + 4] = ips[10:14]
            assert execute_fit_block(native, 3400) == []
            stats['native_shrink_branch_patched'] = 1
            stats['original_build_id_matched'] = True
        scripts = [n for n in payload if n.endswith('.CSR')]
        assert len(scripts) == 26
        text_count = 0
        heading_audit = {(r['file'], r['ordinal']): r for r in report.get('choice_heading_translations', [])}
        headings = 0
        for name in scripts:
            oldrows, _ = parse(previous.read(PREFIX + name))
            rows, _ = parse(payload[name])
            assert len(oldrows) == len(rows)
            for i, (before, after) in enumerate(zip(oldrows, rows)):
                for k in ('op', 'payload', 'target', 'flag', 'name_id'):
                    assert before.get(k) == after.get(k)
                if (name, i) in heading_audit:
                    r = heading_audit[name, i]
                    assert before['op'] == [4, 16] and before['text'] == r['source'] and (after['text'] == r['translation'])
                    headings += 1
                else:
                    assert before.get('text') == after.get('text')
            rows, _ = parse(payload[name])
            verify_flow(rows)
            for row in rows:
                if 'text' not in row:
                    continue
                required.update((ord(c) for c in row['text'] if ord(c) >= 32))
                text_count += 1
        if args.version in ('0.2.1', '0.3.0'):
            assert headings == len(heading_audit) == 48
        stats['native_script_texts'] = text_count
        stats['scripts_preserved'] = 26
        stats['localized_choice_headings'] = headings
        raw = (source / META).read_bytes()
        new = payload[META]
        assert len(new) == len(raw)
        assert sha(raw) == report['metadata_input_sha256']
        a, b = (literals(raw), literals(new))
        assert len(a) == len(b)
        audit = {r['index']: r for r in report['metadata_literals']}
        assert len(audit) == len(report['metadata_literals'])
        assert raw[:272] == new[:272]
        for index, (before, after) in enumerate(zip(a, b)):
            if index not in audit:
                assert before == after
                continue
            row = audit[index]
            assert before[2].decode('utf-8') == row['source'] and after[2].decode('utf-8') == row['translation']
            assert before[1] == row['old_offset'] and after[1] == row['new_offset']
            assert re.findall('\\{\\d+:[^}]+\\}', row['source']) == re.findall('\\{\\d+:[^}]+\\}', row['translation'])
            required.update(map(ord, row['translation']))
        assert 66 in audit and audit[66]['source'] == 'アリア'
        stats['native_literal_indices_preserved'] = len(a)
        stats['localized_native_literals'] = len(audit)
        changed_ids = {(r['file'], r['object']): r for r in report['ui_changes']}
        assert len(changed_ids) == len(report['ui_changes'])
        fonts = 0
        wraps = 0
        ui = 0
        for name, blob in payload.items():
            if not name.endswith('.jp'):
                continue
            oldenv = UnityPy.load(str(source / name))
            newenv = UnityPy.load(blob)
            old = {o.path_id: o for o in oldenv.objects}
            actual = {o.path_id: o for o in newenv.objects}
            assert set(old) == set(actual)
            for pid, oldobj in old.items():
                obj = actual[pid]
                assert oldobj.type == obj.type
                if oldobj.get_raw_data() == obj.get_raw_data():
                    continue
                if oldobj.type.name == 'Font':
                    at, bt = (oldobj.read_typetree(), obj.read_typetree())
                    oldfont = at.pop('m_FontData')
                    newfont = bytes(bt.pop('m_FontData'))
                    oldnames = at.pop('m_FontNames')
                    newnames = bt.pop('m_FontNames')
                    assert newnames == ['LXGW WenKai'] and at == bt
                    digest = sha(newfont)
                    if digest not in font_cmaps:
                        with TTFont(io.BytesIO(newfont)) as f:
                            font_cmaps[digest] = set(f.getBestCmap())
                    fonts += 1
                    continue
                assert oldobj.type.name == 'MonoBehaviour'
                at, bt = (oldobj.read_typetree(), obj.read_typetree())
                change = changed_ids[Path(name).name, pid]
                for field, values in change['changes'].items():
                    if field == 'm_Text':
                        assert at[field] == values['source'] and bt[field] == values['target']
                        required.update((ord(c) for c in bt[field] if ord(c) >= 32))
                        bt[field] = at[field]
                    else:
                        assert field == 'm_FontData.m_HorizontalOverflow' and Path(name).name == 'advui.jp'
                        assert pid == -8759402946995661488 and at['m_FontData']['m_HorizontalOverflow'] == 1
                        assert bt['m_FontData']['m_HorizontalOverflow'] == 0 and bt['m_FontData']['m_FontSize'] == 32
                        bt['m_FontData']['m_HorizontalOverflow'] = 1
                        wraps += 1
                assert at == bt
                ui += 1
            if Path(name).name == 'advui.jp':
                go = next((o for o in actual.values() if o.type.name == 'GameObject' and o.read_typetree()['m_Name'] == 'MainText'))
                rects = [actual[c['component']['m_PathID']].read_typetree() for c in go.read_typetree()['m_Component'] if actual[c['component']['m_PathID']].type.name == 'RectTransform']
                assert len(rects) == 1 and rects[0]['m_SizeDelta'] == {'x': 850.0, 'y': 150.0}
        assert fonts == 12 and wraps == 1 and (ui == len(changed_ids))
        for digest, cmap in font_cmaps.items():
            assert required - cmap <= {160, 8203, 65279}, ''.join(map(chr, required - cmap))
        stats.update(font_objects=fonts, unique_font_faces=len(font_cmaps), required_glyphs=len(required), changed_ui_objects=ui, native_wrap_consumers=wraps, native_dialogue_width=850, native_dialogue_font_size=32)
    result = {'checks': stats, 'zip_bytes': path.stat().st_size, 'zip_sha256': sha(path.read_bytes()), 'runtime_tested': False}
    (W / ('repair_v' + args.version.replace('.', '') + '_verification.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
