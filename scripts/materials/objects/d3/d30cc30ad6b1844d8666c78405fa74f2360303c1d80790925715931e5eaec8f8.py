"""Validate archived sources and synthetic SCD/LZSS invariants, without game writes."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct
import sys
CLOSEOUT = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_c7de412d16'))
CASE = SKILL / 'project-cases/digit-ns-20261206'

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    sources = list((CASE / 'sources').rglob('*.py'))
    for source in sources:
        compile(source.read_text('utf-8-sig'), str(source), 'exec')
    documents = [SKILL / 'SKILL.md', SKILL / 'references/reusable-assets.md', SKILL / 'references/soft-wrap-and-versioned-release.md', SKILL / 'references/native-lzs-scd-and-bc3-fonts.md', SKILL / 'references/cases/digit-ns-20261206.md']
    checked_links = 0
    for document in documents:
        for target in re.findall('\\]\\(([^)]+)\\)', document.read_text('utf8')):
            if '://' in target or target.startswith('#'):
                continue
            path = (document.parent / target.split('#', 1)[0]).resolve()
            assert path.exists(), (str(document), target)
            checked_links += 1
    parser_path = CASE / 'sources/workspace-tools/digit_scd.py'
    spec = importlib.util.spec_from_file_location('digit_scd_archive_probe', parser_path)
    parser = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parser)
    fixture = bytes(range(256)) * 17 + b'\x00' * 100 + '汉化字库'.encode('utf8')
    assert parser.decompress_lzs(parser.compress_lzs_literals(fixture)) == fixture
    assert parser.decompress_lzs(parser.compress_lzs(fixture)) == fixture
    malformed_refused = 0
    for raw in (b'', b'\x01\x00\x00\x00', struct.pack('<I', 3) + b'\xffab', parser.compress_lzs_literals(b'abc') + b'junk'):
        try:
            parser.decompress_lzs(raw)
        except ValueError:
            malformed_refused += 1
        else:
            raise AssertionError('Malformed compression fixture accepted')
    code = struct.pack('<HHI', 112, 8, 123)
    tail = b'synthetic-lip-data'
    header = bytearray(128)
    struct.pack_into('<4I', header, 0, 2, 128, len(code), 0)
    header[16:16 + len(b'probe.LIP')] = b'probe.LIP'
    struct.pack_into('<4I', header, 16 + 48, 7, 256, len(tail), 0)
    container = bytes(header) + code + bytes(256 - 128 - len(code)) + tail
    parser.parse_container(container)
    assert parser.rebuild_scd(container, code) == container
    expanded = code + struct.pack('<HH', 113, 4) * 40
    rebuilt = parser.rebuild_scd(container, expanded)
    _, _, entries = parser.parse_entries(rebuilt)
    assert entries[0][3] == 512
    assert rebuilt[512:] == tail
    assert parser.rebuild_scd(rebuilt, code) == container
    copied = json.loads((CLOSEOUT / 'archive-copy-verification.json').read_text('utf8'))
    for entry in copied['source_snapshots'] + copied['compact_evidence']:
        path = Path(entry['destination'])
        assert path.stat().st_size == entry['bytes'] and digest(path) == entry['sha256']
    durable = json.loads((CLOSEOUT / 'archived-work-files.json').read_text('utf8'))
    for entry in durable['files']:
        assert digest(Path(entry['destination'])) == entry['sha256']
    result = {'status': 'PASS', 'archived_python_sources_compiled': len(sources), 'relative_links_checked': checked_links, 'copied_source_and_evidence_hashes_verified': True, 'durable_work_evidence_files': len(durable['files']), 'synthetic_codec_checks': ['literal stream roundtrip', 'backreference stream roundtrip', 'four malformed streams rejected', 'SCD no-op identity', 'aligned tail relocation and exact inverse'], 'game_or_emulator_launched': False}
    (CLOSEOUT / 'archive-validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
