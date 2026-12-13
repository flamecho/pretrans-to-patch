"""Repack native Switch DATA/SYSTEM CPKs while retaining untouched packed members."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import re
import struct
import sys
import zipfile
SCRIPTS = Path(_ptp_config.value('input_f1540f0dc9'))
sys.path.insert(0, str(SCRIPTS))
from cpk import CPK, UTF, TYPE_SIZE, utf_decrypt
from bws_ffu_font import read_uf, utf8key

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def patch_utf(encoded, updates):
    encrypted = not encoded.startswith(b'@UTF')
    raw = bytearray(utf_decrypt(encoded) if encrypted else encoded)
    table = UTF(raw)
    cols = {}
    row = 0
    col = 32
    for column in table.columns:
        storage, typ, name = (column['storage'], column['type'], column['name'])
        size = TYPE_SIZE[typ]
        col += 5
        if storage == 48:
            cols[name] = (typ, col, None)
            col += size
        elif storage == 80:
            cols[name] = (typ, table.rows_off + row, table.row_len)
            row += size
    assert row == table.row_len
    for index, fields in updates.items():
        for name, value in fields.items():
            typ, start, stride = cols[name]
            if stride is None:
                assert len(updates) == 1 or all((r.get(name) == value for r in updates.values()))
            raw[start + (stride or 0) * index:start + (stride or 0) * index + TYPE_SIZE[typ]] = value.to_bytes(TYPE_SIZE[typ], 'big')
    result = bytes(raw)
    check = UTF(result)
    for index, fields in updates.items():
        assert all((check.rows[index][k] == v for k, v in fields.items()))
    return utf_decrypt(result) if encrypted else result

def check_simple_gtoc(archive):
    h = archive.hdr
    start = h['GtocOffset']
    size = h['GtocSize']
    count = len(archive.entries)
    assert start and size and (start + size <= h['ContentOffset'])
    segment = archive._read(start, size)
    assert segment[:4] == b'GTOC' and struct.unpack_from('<Q', segment, 8)[0] + 16 == size
    table = UTF(segment)
    info, = table.rows
    assert table.table_name == 'CpkGtocInfo'
    assert (info['Glink'], info['Flink'], info['Attr']) == (2, count + 1, 1)
    groups = UTF(info['Gdata'])
    files = UTF(info['Fdata'])
    attrs = UTF(info['AttrData'])
    assert groups.table_name == 'CpkGtocGlink' and groups.rows == [{'Gname': '', 'Next': 0, 'Child': -1}, {'Gname': '(none)', 'Next': 0, 'Child': 0}]
    assert files.table_name == 'CpkGtocFlink' and len(files.rows) == count + 1
    assert sorted((row['SortFlink'] for row in files.rows)) == [*range(1, count + 1), count]
    assert all((row['Aindex'] == 0 and -1 <= row['Next'] <= count and (-1 <= row['Child'] <= count) for row in files.rows))
    assert attrs.table_name == 'CpkGtocAttr' and len(attrs.rows) == 1
    expected = {'Aname': '', 'Align': h['Align'], 'Files': 0, 'FileSize': 0}
    row = attrs.rows[0]
    assert all((row.get(k) == v for k, v in expected.items()))
    assert set(row) - set(expected) <= {'AlignHighBit'} and row.get('AlignHighBit', 0) == 0
    return segment

def repack(source, target, replacements):
    original = source.read_bytes()
    archive = CPK(str(source))
    h = archive.hdr
    try:
        mode = h['CpkMode']
        assert mode in (1, 3) and h['Align'] == 2048 and (not any((h[k] for k in ('ItocOffset', 'HtocOffset', 'HgtocOffset'))))
        gtoc = check_simple_gtoc(archive) if mode == 3 else None
        assert (gtoc is not None) == bool(h['GtocOffset'])
        crc_fields = 'CRC' in archive.toc.rows[0]
        if mode == 3:
            assert not crc_fields and (not (h['EnableTocCrc'] or h['EnableFileCrc']))
            source_packed = sum((r['FileSize'] for r in archive.entries))
            source_raw = sum((r['ExtractSize'] for r in archive.entries))
            assert h['EnabledPackedSize'] == 2 * source_raw and h['EnabledDataSize'] == source_raw + source_packed
        toc = h['TocOffset']
        content = h['ContentOffset']
        etoc = h['EtocOffset']
        toc_len = struct.unpack_from('<Q', original, toc + 8)[0]
        hdr_len = struct.unpack_from('<Q', original, 8)[0]
        assert h['TocSize'] == toc_len + 16 and toc + 16 + toc_len <= content <= etoc
        assert etoc == content + h['ContentSize']
        assert len(archive.entries) == len(archive.toc.rows) == h['Files']
        assert all((e['offset'] == toc + r['FileOffset'] for e, r in zip(archive.entries, archive.toc.rows)))
        expected = {e['name']: e for e in archive.entries}
        assert set(replacements) <= set(expected)
        offset = content
        updates = {}
        parts = [bytearray(original[:content])]
        total_plain = total_packed = 0
        for idx in sorted(range(len(archive.entries)), key=lambda j: archive.entries[j]['offset']):
            e = archive.entries[idx]
            n = e['name']
            if n in replacements:
                payload = replacements[n]
                unpacked = len(payload)
                crc = 0
            else:
                payload = original[e['offset']:e['offset'] + e['FileSize']]
                unpacked = e['ExtractSize']
                crc = archive.toc.rows[idx].get('CRC')
            fields = {'FileOffset': offset - toc, 'FileSize': len(payload), 'ExtractSize': unpacked}
            if crc_fields:
                fields['CRC'] = crc
            updates[idx] = fields
            total_packed += len(payload)
            total_plain += unpacked
            padding = -len(payload) % h['Align']
            parts.extend((payload, b'\x00' * padding))
            offset += len(payload) + padding
        parts.append(original[etoc:])
        header_updates = {'ContentSize': offset - content, 'EtocOffset': offset, 'EnabledPackedSize': total_plain * (2 if gtoc else 1), 'EnabledDataSize': total_packed + (total_plain if gtoc else 0)}
        if not gtoc:
            header_updates.update(TocCrc=0, EnableTocCrc=0, EnableFileCrc=0)
        prefix = parts[0]
        prefix[16:16 + hdr_len] = patch_utf(original[16:16 + hdr_len], {0: header_updates})
        prefix[toc + 16:toc + 16 + toc_len] = patch_utf(original[toc + 16:toc + 16 + toc_len], updates)
        with target.open('wb') as stream:
            for part in parts:
                stream.write(part)
        verify = CPK(str(target))
        try:
            assert list(expected) == [e['name'] for e in verify.entries]
            assert all((verify.hdr[k] == v for k, v in header_updates.items()))
            assert not any((verify.hdr[key] for key in ('TocCrc', 'EnableTocCrc', 'EnableFileCrc')))
            assert verify._read(offset, len(original) - etoc) == original[etoc:]
            if gtoc:
                assert check_simple_gtoc(verify) == gtoc
            for e in verify.entries:
                n = e['name']
                old = expected[n]
                assert e['offset'] % h['Align'] == 0 and e['offset'] + e['FileSize'] <= offset
                packed = verify._read(e['offset'], e['FileSize'])
                if n in replacements:
                    assert packed == verify.raw(e) == replacements[n]
                else:
                    assert old['FileSize'] == len(packed) and old['ExtractSize'] == e['ExtractSize']
                    assert packed == archive._read(old['offset'], old['FileSize'])
        finally:
            verify.f.close()
        return {'members': len(expected), 'updated': len(replacements), 'source_sha256': sha(original), 'output_sha256': sha(target.read_bytes()), 'output_bytes': target.stat().st_size, 'cpk_crc_flags': 0}
    finally:
        archive.f.close()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('ofl', type=Path)
    a = parser.parse_args()
    w = a.work
    if a.output.exists():
        raise FileExistsError(a.output)
    base = w / 'resources/CONTENTS'
    rebuilt = w / 'cpk_rebuilt'
    rebuilt.mkdir(exist_ok=True)
    edits = {p.relative_to(w / 'patched_scripts').as_posix(): p.read_bytes() for p in (w / 'patched_scripts').rglob('*.DAT')}
    results = {}
    font_bytes = (w / 'fonts/msgfont_zh.ffu').read_bytes()
    font = read_uf(font_bytes)
    required = set()
    for line in (w / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        required.update((c for c in re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', row['translation']) if ord(c) >= 32))
    assert all((utf8key(c) in font.mapping for c in required))
    for name, changes in [('DATA.cpk', edits), ('SYSTEM.cpk', {'window/font/msgfont.ffu': font_bytes})]:
        results[name] = repack(base / name, rebuilt / name, changes)
        print('CPK read-back PASS', name, results[name], flush=True)
    assert results['DATA.cpk']['updated'] == 194
    tid = (w / 'title.txt').read_text('ascii').strip().upper()
    assert tid == '010049A022BA0000'
    summary = {'patch_version': '0.1.0', 'title_id': tid, 'runtime_tested': False, 'cpk': results, 'translation': json.loads((w / 'translation_probe.json').read_text('utf-8')), 'scripts': json.loads((w / 'script_rebuild.json').read_text('utf-8')), 'font': {'glyphs': len(font.glyphs), 'required': len(required), 'sha256': sha(font_bytes)}, 'notes': ['本篇和 FD 均使用 NS 人工译库；名札、菜单、画面和系统字体不在本版范围。', '重建 CPK 使用无内部 CRC 的格式，ZIP 中另附文件 SHA-256。']}
    prefix = f'atmosphere/contents/{tid}/romfs/CONTENTS/'
    with zipfile.ZipFile(a.output, 'x', zipfile.ZIP_DEFLATED) as z:
        for name in results:
            z.write(rebuilt / name, prefix + name)
        z.writestr('校验报告.json', json.dumps(summary, ensure_ascii=False, indent=2))
        z.writestr('安装说明.txt', f"BLACK WOLVES SAGA -Weiβ und Schwarz- 简体中文剧情测试补丁 v0.1.0\n适用标题 ID {tid}{_ptp_config.value('text_data_649a483e68')}")
        z.write(a.ofl, '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((info['output_sha256'] + '  ' + prefix + name + '\n' for name, info in results.items())))
    with zipfile.ZipFile(a.output) as z:
        assert z.testzip() is None
        for name, item in results.items():
            assert sha(z.read(prefix + name)) == item['output_sha256']
        assert json.loads(z.read('校验报告.json')) == summary
    digest = sha(a.output.read_bytes())
    summary['archive_sha256'] = digest
    summary['archive_bytes'] = a.output.stat().st_size
    (w / 'patch_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('ZIP PASS', digest, flush=True)
if __name__ == '__main__':
    main()
