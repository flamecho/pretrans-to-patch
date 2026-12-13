"""Append changed CPK members, preserving every unchanged packed offset/byte.

For these verified unsigned Mode3 archives, TOC owns file offsets and GTOC has
only group/file links. Existing content remains byte-identical; revised entries
point to appended aligned members before the relocated unchanged ETOC.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a7e7690570 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, _ptp_config.value('input_0e6f73381a'))
sys.path.insert(0, _ptp_config.value('input_2a9f733ddc'))
import cpk_stream_repack as streaming
from cpk_stream_repack import check_layout, patch_utf, copy_region, verify

class CPK(streaming.CPK):

    def _build(self):
        super()._build()
        assert self.hdr.get('TocOffset') and (not self.hdr.get('ItocOffset'))
        base = min(self.hdr['TocOffset'], self.hdr['ContentOffset'])
        for entry, row in zip(self.entries, self.toc.rows):
            entry['offset'] = base + row['FileOffset']
        self.span = (self.content_off, max((e['offset'] + e['FileSize'] for e in self.entries)))
streaming.CPK = CPK

def rebuild(source, target, replacements):
    assert not target.exists(), target
    a = CPK(str(source))
    try:
        check_layout(a)
        header = a.hdr
        assert header['TocOffset'] < header['ContentOffset']
        assert header['EtocOffset'] == header['ContentOffset'] + header['ContentSize']
        assert set(replacements) <= {entry['name'] for entry in a.entries}
        prefix = bytearray(a._read(0, header['ContentOffset']))
        cursor = header['EtocOffset']
        updates, selected = ({}, [])
        total_plain = sum((e['ExtractSize'] for e in a.entries))
        total_packed = sum((e['FileSize'] for e in a.entries))
        for index, entry in enumerate(a.entries):
            path = replacements.get(entry['name'])
            if path is None:
                continue
            size = path.stat().st_size
            updates[index] = {'FileOffset': cursor - header['TocOffset'], 'FileSize': size, 'ExtractSize': size}
            selected.append((cursor, path))
            cursor += (size + header['Align'] - 1) // header['Align'] * header['Align']
            total_plain += size - entry['ExtractSize']
            total_packed += size - entry['FileSize']
        hdr_len = struct.unpack_from('<Q', prefix, 8)[0]
        toc, toc_len = (header['TocOffset'], struct.unpack_from('<Q', prefix, header['TocOffset'] + 8)[0])
        fields = {'ContentSize': cursor - header['ContentOffset'], 'EtocOffset': cursor, 'EnabledPackedSize': 2 * total_plain, 'EnabledDataSize': total_plain + total_packed}
        prefix[16:16 + hdr_len] = patch_utf(bytes(prefix[16:16 + hdr_len]), {0: fields})
        prefix[toc + 16:toc + 16 + toc_len] = patch_utf(bytes(prefix[toc + 16:toc + 16 + toc_len]), updates)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as out:
            out.write(prefix)
            copy_region(a.f, out, header['ContentOffset'], header['ContentSize'])
            for at, path in selected:
                assert out.tell() == at
                with path.open('rb') as incoming:
                    copy_region(incoming, out, 0, path.stat().st_size)
                out.write(b'\x00' * (-out.tell() % header['Align']))
            assert out.tell() == cursor
            copy_region(a.f, out, header['EtocOffset'], source.stat().st_size - header['EtocOffset'])
    finally:
        a.f.close()
    result = verify(source, target, replacements)
    result['strategy'] = 'append_replacements_preserve_original_content_and_all_unchanged_member_offsets'
    result['source_sha256'] = hashlib.file_digest(source.open('rb'), 'sha256').hexdigest()
    return result

def main():
    rebuilt = WORK / 'rebuilt_cpk_v3'
    evidence = {}
    for archive in ['system.cpk', 'system_resident.cpk']:
        changes = {p.name: p for p in (WORK / 'translated_native' / archive).iterdir() if p.is_file()}
        evidence[archive] = rebuild(WORK / 'native_extract' / archive, rebuilt / archive, changes)
        print(archive, evidence[archive], flush=True)
    changes = {p.relative_to(WORK / 'translated_native').as_posix(): p for folder in ['scenario', 'font'] for p in (WORK / 'translated_native' / folder).glob('*') if p.is_file()}
    changes.update({name: rebuilt / name for name in ['system.cpk', 'system_resident.cpk']})
    evidence['data.cpk'] = rebuild(WORK / 'iso_extract/PSP_GAME/USRDIR/data.cpk', WORK / 'replacement_iso_files_v0_1_1/PSP_GAME/USRDIR/data.cpk', changes)
    (WORK / 'text_audit/cpk_rebuild.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print(evidence['data.cpk'], flush=True)
if __name__ == '__main__':
    main()
