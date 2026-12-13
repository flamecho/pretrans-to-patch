"""Read an EXE-generated ISO independently and verify exact edit ownership."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_6ea5c80753 as _ptp_config
from pathlib import Path
import hashlib
import io
import json
import marshal
import re
import struct
import subprocess
import sys
import types
import zipfile
import zlib
from intake import WORK, REPORT, SOURCE, record
sys.path.insert(0, str(WORK / 'pydeps'))
import pycdlib
from PyInstaller.archive.readers import CArchiveReader
from yox_codec import read_script, opcode_arities
from native_font import inspect_lfd, lookup_index, read_gim
import patcher
OUT = WORK / 'build/install_test_v1/STARDUST_LOVERS_简体中文_v0.1.0.iso'
READBACK = WORK / 'build/final_readback_v2'
EXE = WORK / 'build/patcher_dist/STARDUST_LOVERS_简体中文补丁.exe'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def crc(data):
    return zlib.crc32(data if len(data) < 128 else data[:64] + data[-64:])

def at(stream, offset, size):
    stream.seek(offset)
    data = stream.read(size)
    assert len(data) == size
    return data

def pack_directory(directory, total_size):
    assert directory[:4] == b'PACK'
    count, check = struct.unpack_from('<II', directory, 4)
    assert len(directory) == 12 + count * 144
    assert crc(directory[12:]) == check
    rows = []
    for i in range(count):
        raw = directory[12 + i * 144:12 + (i + 1) * 144]
        h1, h2, offset, size = struct.unpack_from('<4I', raw)
        name = raw[16:].split(b'\x00', 1)[0].decode('cp932')
        assert h2 == zlib.crc32(name.upper().encode('cp932'))
        assert offset >= len(directory) and offset + size <= total_size
        rows.append({'name': name, 'h1': h1, 'h2': h2, 'offset': offset, 'size': size, 'row': raw})
    assert len({r['name'] for r in rows}) == count
    ordered = sorted(rows, key=lambda r: r['offset'])
    assert all((a['offset'] + a['size'] <= b['offset'] for a, b in zip(ordered, ordered[1:])))
    return rows

def decode_lzss(blob):
    if blob[:4] != b'LZSS':
        return blob
    wanted = int.from_bytes(blob[4:8], 'little')
    history, write_pos, pos, decoded = (bytearray(4096), 4080, 8, bytearray())
    while len(decoded) < wanted:
        flags, pos = (blob[pos], pos + 1)
        for bit in range(8):
            if len(decoded) == wanted:
                break
            if flags >> bit & 1:
                values = [blob[pos]]
                pos += 1
                for value in values:
                    decoded.append(value)
                    history[write_pos] = value
                    write_pos = (write_pos + 1) % 4096
            else:
                a, b = blob[pos:pos + 2]
                pos += 2
                back = a + ((b & 240) << 4)
                length = (b & 15) + 3
                assert len(decoded) + length <= wanted
                for j in range(length):
                    value = history[(back + j) % 4096]
                    decoded.append(value)
                    history[write_pos] = value
                    write_pos = (write_pos + 1) % 4096
    assert pos == len(blob)
    return bytes(decoded)

def signature(code):
    return (code.co_code, code.co_names, code.co_varnames, code.co_freevars, code.co_cellvars, code.co_argcount, code.co_kwonlyargcount, code.co_posonlyargcount, code.co_flags, code.co_exceptiontable, tuple((signature(c) if isinstance(c, types.CodeType) else c for c in code.co_consts)))

def main():
    assert OUT.is_file()
    READBACK.mkdir(exist_ok=False)
    report = {'status': 'IN_PROGRESS', 'runtime_tested': False}
    manifest = json.loads((WORK / 'build/release_inputs/manifest.json').read_text('utf-8'))
    reader = CArchiveReader(str(EXE))
    embedded = reader.extract('payload.zip')
    assert sha(embedded) == sha((WORK / 'build/release_inputs/payload.zip').read_bytes())
    assert signature(marshal.loads(reader.extract('patcher'))) == signature(compile((WORK / 'patcher.py').read_text('utf-8'), 'patcher.py', 'exec'))
    report['exe_code_matches_tested_source'] = True
    with zipfile.ZipFile(io.BytesIO(embedded)) as archive:
        assert json.loads(archive.read('manifest.json')) == manifest
        assert not archive.testzip()
        with SOURCE.open('rb') as original, OUT.open('rb') as translated:
            for seg in manifest['segments']:
                a = at(original, seg['offset'], seg['size'])
                b = at(translated, seg['offset'], seg['size'])
                delta = zlib.decompress(archive.read(seg['payload']))
                assert len(delta) == len(a) == len(b)
                assert sha(a) == seg['source_sha256'] and sha(b) == seg['target_sha256']
                assert bytes((x ^ y for x, y in zip(a, delta))) == b
    source_hash, target_hash = (hashlib.sha256(), hashlib.sha256())
    outside_bytes = 0
    with SOURCE.open('rb') as a, OUT.open('rb') as b:
        cursor = 0
        while True:
            source, target = (a.read(8 << 20), b.read(8 << 20))
            assert len(source) == len(target)
            if not source:
                break
            source_hash.update(source)
            target_hash.update(target)
            left = 0
            for seg in manifest['segments']:
                start, end = (max(cursor, seg['offset']), min(cursor + len(source), seg['offset'] + seg['size']))
                if start < end:
                    end_left = start - cursor
                    assert source[left:end_left] == target[left:end_left], cursor + left
                    outside_bytes += end_left - left
                    left = end - cursor
            assert source[left:] == target[left:], cursor + left
            outside_bytes += len(source) - left
            cursor += len(source)
    assert cursor == manifest['source_size']
    assert source_hash.hexdigest() == manifest['source_sha256']
    assert target_hash.hexdigest() == manifest['target_sha256']
    assert outside_bytes == cursor - sum((s['size'] for s in manifest['segments']))
    report['raw_bytes'] = {'size': cursor, 'source_sha256': source_hash.hexdigest(), 'target_sha256': target_hash.hexdigest(), 'authorized_ranges': [{k: s[k] for k in ('offset', 'size', 'kind')} for s in manifest['segments']], 'outside_ranges_unchanged_bytes': outside_bytes, 'source_unchanged': True}
    print('RAW_BYTE_OWNERSHIP_PASS', flush=True)
    original_iso, output_iso = (pycdlib.PyCdlib(), pycdlib.PyCdlib())
    original_iso.open(str(SOURCE))
    output_iso.open(str(OUT))
    records = {}
    for iso in (original_iso, output_iso):
        inventory = {}
        for base, dirs, files in iso.walk(iso_path='/'):
            for name in dirs + files:
                path = base.rstrip('/') + '/' + name
                r = iso.get_record(iso_path=path)
                assert r.file_unit_size == r.interleave_gap_size == 0 and r.data_continuation is None
                inventory[path] = {'lba': r.extent_location(), 'size': r.data_length, 'flags': r.file_flags, 'xattr_len': r.xattr_len, 'identifier_hex': r.file_identifier().hex()}
        records[str(iso is output_iso)] = inventory
    assert records['False'] == records['True']
    report['iso_directory_records'] = records['True']
    original_iso.close()
    output_iso.close()
    image_rec = records['True']['/PSP_GAME/USRDIR/image.bin']
    base = image_rec['lba'] * 2048
    size = image_rec['size']
    resources = json.loads((REPORT / '资源重建核验_v1.json').read_text('utf-8'))
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    layout = json.loads((WORK / 'translation_layout.json').read_text('utf-8'))
    assert sha((WORK / 'translation_ledger.json').read_bytes()) == layout['report']['frozen_ledger_sha256']
    targets = {(r['file'], r['pool_offset']): r for r in layout['records']}
    encode = lambda s: b''.join((bytes([ord(c)]) if ord(c) < 128 else bytes.fromhex(mapping[c]['bytes']) for c in s))
    arities = opcode_arities()
    script_proofs, font, ordinary, slots, instructions, branches, refs = ([], None, 0, 0, 0, 0, 0)
    with SOURCE.open('rb') as original, OUT.open('rb') as translated:
        count = struct.unpack_from('<I', at(translated, base, 12), 4)[0]
        source_rows = pack_directory(at(original, base, 12 + count * 144), size)
        final_rows = pack_directory(at(translated, base, 12 + count * 144), size)
        assert count == 345
        for old, new in zip(source_rows, final_rows):
            name = old['name']
            assert name == new['name'] and old['row'][4:8] == new['row'][4:8] and (old['row'][16:] == new['row'][16:])
            a = at(original, base + old['offset'], old['size'])
            b = at(translated, base + new['offset'], new['size'])
            assert crc(a) == old['h1'] and crc(b) == new['h1']
            if name not in resources['assignments']:
                assert old == new and a == b, name
                continue
            expected = resources['assignments'][name]
            assert new['offset'] == expected['offset'] and new['size'] == expected['size'] and (sha(b) == expected['sha256'])
            if name == 'PACK/FONT.BIN':
                assert b == (WORK / 'build/resources_v1/FONT.BIN').read_bytes()
                font = b
                continue
            assert name.startswith('SCRIPT/') and new['offset'] % 2048 == 0
            if struct.unpack_from('<I', a, 4)[0] != 268435456:
                assert a == b
                script_proofs.append({'name': name, 'special_table_unchanged': True, 'sha256': sha(b)})
                continue
            assert b == (WORK / 'build/resources_v1' / name).read_bytes()
            before, after = (read_script(a, arities), read_script(b, arities))
            ordinary += 1
            assert len(before['instructions']) == len(after['instructions'])
            original_pool = a[32 + before['code_size']:]
            output_pool = b[32 + after['code_size']:]
            starts = {i['offset'] for i in after['instructions']} | {after['code_size']}
            for x, y in zip(before['instructions'], after['instructions']):
                assert (x['offset'], x['length'], x['opcode']) == (y['offset'], y['length'], y['opcode'])
                assert len(x['args']) == len(y['args'])
                for p, q in zip(x['args'], y['args']):
                    assert p['kind'] == q['kind']
                    if p['kind'] not in (4, 64):
                        assert p['value'] == q['value']
                    if q['kind'] == 16:
                        assert q['value'] in starts
                        branches += 1
                instructions += 1
            old_slots, new_slots = (original_pool.split(b'\x00'), output_pool.split(b'\x00'))
            assert len(old_slots) == len(new_slots)
            position = 0
            for old_slot, new_slot in zip(old_slots, new_slots):
                row = targets.get(('source/image/' + name, position))
                if row:
                    assert new_slot == encode(row['target_wrapped'])
                    assert row['target_wrapped'].replace('@L', '') == row['target_frozen'].replace('@L', '')
                    assert re.findall('@(?:Vs\\d{2}|Y\\d{4}|[IPSK])', row['target_wrapped']) == re.findall('@(?:Vs\\d{2}|Y\\d{4}|[IPSK])', row['source_raw'])
                    slots += 1
                else:
                    assert old_slot == new_slot, (name, position)
                position += len(old_slot) + 1
            assert len(before['string_refs']) == len(after['string_refs'])
            for p, q in zip(before['string_refs'], after['string_refs']):
                assert (p['opcode'], p['command_offset'], p['value_code_offset']) == (q['opcode'], q['command_offset'], q['value_code_offset'])
                row = targets.get(('source/image/' + name, p['value']))
                old_text = original_pool[p['value']:].split(b'\x00', 1)[0]
                new_text = output_pool[q['value']:].split(b'\x00', 1)[0]
                assert new_text == (encode(row['target_wrapped']) if row else old_text)
                refs += 1
            script_proofs.append({'name': name, 'sha256': sha(b), 'instructions': len(after['instructions']), 'references': len(after['string_refs']), 'all_slots_and_nontext_operands_verified': True})
        assert ordinary == 154 and slots == 10904 and (instructions == 116482) and (branches == 2882) and (refs == 41100)
        eboot_rec = records['True']['/PSP_GAME/SYSDIR/EBOOT.BIN']
        encrypted = at(translated, eboot_rec['lba'] * 2048, eboot_rec['size'])
        assert encrypted == (WORK / 'build/native_v1/EBOOT.BIN').read_bytes()
        extracted = READBACK / 'EBOOT.BIN'
        extracted.write_bytes(encrypted)
        decoded = READBACK / 'EBOOT.decrypted.ELF'
        decrypt = subprocess.run([str(WORK.parent / 'tools/pspdecrypt/pspdecrypt.exe'), '-o', str(decoded), str(extracted)], capture_output=True, timeout=30)
        assert decrypt.returncode == 0, decrypt.stderr
        assert decoded.read_bytes() == (WORK / 'build/native_v1/EBOOT.edited.ELF').read_bytes()
        report['encrypted_eboot'] = {'sha256': sha(encrypted), 'decrypt_readback_sha256': sha(decoded.read_bytes()), 'edited_elf_identity': True}
        boot = records['True']['/PSP_GAME/SYSDIR/BOOT.BIN']
        boot_data = at(translated, boot['lba'] * 2048, boot['size'])
        assert boot_data == bytes(boot['size'])
        report['boot_zero_placeholder_unchanged'] = {'size': len(boot_data), 'sha256': sha(boot_data)}
    assert font is not None
    font_count = struct.unpack_from('<I', font, 4)[0]
    font_rows = pack_directory(font[:12 + font_count * 144], len(font))
    assert font_count == 94
    native_pack = json.loads((REPORT / '原生PACK与LZSS核验_v1.json').read_text('utf-8'))
    assert native_pack['status'] == 'PASS' and native_pack['font_pack_sha256'] == sha(font)
    decoded_members = {}
    for member, proof in zip(font_rows, native_pack['proofs']):
        assert member['name'] == proof['name']
        raw = font[member['offset']:member['offset'] + member['size']]
        assert crc(raw) == member['h1'] and member['offset'] % 16 == 0
        decoded_members[member['name']] = decode_lzss(raw)
        assert sha(decoded_members[member['name']]) == proof['decoded_sha256']
    descriptor = decoded_members['MIDDLE.HFD']
    face = inspect_lfd(descriptor)
    assert (face['nominal'], face['count'], face['pages'], face['width'], face['height']) == (16, 4505, 91, 128, 128)
    for page in range(91):
        image, meta = read_gim(decoded_members[f'MIDDLE_{page:02d}.GIM'])
        assert image.size == (128, 128)
    for char, m in mapping.items():
        lookup = lookup_index(int.from_bytes(bytes.fromhex(m['bytes']), 'big'))
        glyph = struct.unpack_from('<H', descriptor, 12 + lookup * 2)[0]
        assert glyph == m['glyph_id'] and glyph < 4505
    for page, left, mid, right, x0, y0, x1, y1 in face['records']:
        assert 0 <= page < 91 and 0 <= x0 <= x1 <= 128 and (0 <= y0 <= y1 <= 128)
    report['font'] = {'sha256': sha(font), 'members': 94, 'glyphs': 4505, 'atlas_pages': 91, 'all_mapping_and_rectangles_valid': True, 'native_cpu_proof_identity': True}
    report['scripts'] = {'ordinary': ordinary, 'special': 9, 'translated_slots': slots, 'instructions': instructions, 'branches': branches, 'references': refs, 'proofs': script_proofs, 'all_untranslated_pool_slots_unchanged': True, 'soft_wrap_text_and_control_identity': True}
    reject_dir = READBACK / 'refusal_tests'
    reject_dir.mkdir()
    wrong_size = reject_dir / 'wrong_size.iso'
    wrong_size.write_bytes(b'not a supported ISO')
    wrong_hash = reject_dir / 'wrong_hash.iso'
    with wrong_hash.open('xb') as stream:
        stream.truncate(manifest['source_size'])
    sentinel = reject_dir / 'existing_output.iso'
    sentinel.write_bytes(b'must stay unchanged')
    cases = []
    for label, src, dst, expected_error in [('same_path', SOURCE, SOURCE, ValueError), ('existing_output', SOURCE, sentinel, FileExistsError), ('wrong_size', wrong_size, reject_dir / 'rejected_size.iso', ValueError), ('wrong_sha256', wrong_hash, reject_dir / 'rejected_hash.iso', ValueError)]:
        try:
            patcher.transform(src, dst)
        except expected_error as error:
            cases.append({'case': label, 'rejected': True, 'message': str(error)})
        else:
            raise AssertionError(label)
    assert sentinel.read_bytes() == b'must stay unchanged' and wrong_size.read_bytes() == b'not a supported ISO'
    assert not (reject_dir / 'rejected_size.iso').exists() and (not (reject_dir / 'rejected_hash.iso').exists())
    report['refusal_tests'] = {'method': 'source code identical to verified final EXE bytecode', 'cases': cases, 'no_existing_file_overwritten': True}
    report['status'] = 'PASS_STATIC_ISO_AND_PATCHER'
    (REPORT / '最终ISO独立回读_v1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    record(_ptp_config.value('text_data_55216a0494'))
    print(json.dumps({k: v for k, v in report.items() if k not in ('iso_directory_records', 'scripts')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
