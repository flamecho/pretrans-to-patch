raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import re
import sqlite3
import struct
import sys
import unicodedata
import zipfile
import zlib
SCRIPTS = Path(_ptp_config.value('input_32c581bc64'))
sys.path.insert(0, str(SCRIPTS))
import bwolves_extract as bws
from cpk import CPK

def norm(text):
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', text))

def translation_table(path):
    exact, normalized = (defaultdict(set), defaultdict(set))
    with zipfile.ZipFile(path) as z, sqlite3.connect(':memory:') as db:
        member, = [entry for entry in z.infolist() if entry.filename.endswith('.sqlite')]
        try:
            payload = z.read(member)
        except zipfile.BadZipFile as error:
            if 'and header' not in str(error):
                raise
            with path.open('rb') as stream:
                stream.seek(member.header_offset)
                header = struct.unpack('<4s5H3I2H', stream.read(30))
                assert header[0] == b'PK\x03\x04' and (not header[2] & 1)
                assert header[3] == member.compress_type == zipfile.ZIP_DEFLATED
                stream.seek(header[-2] + header[-1], 1)
                payload = zlib.decompress(stream.read(member.compress_size), -15)
        assert len(payload) == member.file_size and zlib.crc32(payload) == member.CRC
        db.deserialize(payload)
        for source, origin, body in db.execute('select source, origin, machineTrans from artificialtrans'):
            translation = json.loads(body or '{}').get('rengong')
            if isinstance(translation, str) and translation.strip():
                for key in {source, origin} - {None, ''}:
                    exact[key].add(translation)
                    normalized[norm(key)].add(translation)
    return (exact, normalized)

def script_groups(path):
    batch = []

    def flush():
        text = bws.subst(''.join((row[3] for row in batch)))
        if text and (not bws.RE_DEBUGLINE.match(text)):
            return (text, list(batch))
    for row in bws.scan(path):
        offset, role, rid, source, boundary = row
        if role != 'TEXT' or boundary or source in bws.MARKER_TEXTS:
            if batch:
                item = flush()
                if item:
                    yield item
                batch.clear()
        if role == 'TEXT' and source not in bws.MARKER_TEXTS:
            batch.append(row)
        elif role in ('TITLE', 'OPTION') and (not bws.RE_DEBUGLINE.match(source)):
            yield (bws.subst(source), [row])
    if batch:
        item = flush()
        if item:
            yield item

def main():
    parser = argparse.ArgumentParser(description='Align the original BWS script pages with the supplied SQLite translations.')
    parser.add_argument('work', type=Path)
    ROOT = parser.parse_args().work
    source = ROOT / 'resources/CONTENTS/DATA.cpk'
    db_dir = Path(_ptp_config.value('input_2aed6a7cfa'))
    paths = {key: next((db_dir / key).glob('*BLACK WOLVES SAGA*.zip')) for key in ('NS', 'PSV')}
    databases = {key: translation_table(path) for key, path in paths.items()}
    for key, (a, b) in databases.items():
        print('DB', key, len(a), len(b), flush=True)
    archive = CPK(str(source))
    rows = []
    totals = defaultdict(Counter)
    samples = defaultdict(list)
    print('CPK', {k: v for k, v in archive.hdr.items() if k in ('Files', 'Align', 'ContentOffset', 'TocOffset', 'TocSize', 'ItocOffset', 'GtocOffset', 'EtocOffset')}, flush=True)
    for e in archive.entries:
        relative = Path(e['name'])
        if relative.suffix.upper() != '.DAT' or relative.parts[0] not in ('SCRIPT', 'SCRIPT_fd'):
            continue
        data = archive.raw(e)
        assert len(data) == e['ExtractSize'], (relative, len(data), e['ExtractSize'])
        if not data.startswith(b'STCM2L'):
            totals[relative.parts[0]]['non_STCM_members'] += 1
            continue
        script = ROOT / 'scripts' / relative
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_bytes(data)
        if relative.name in bws.EXCLUDE_FILES:
            continue
        for text, source_rows in script_groups(script):
            location = relative.parts[0]
            role = source_rows[0][1]
            count = totals[location]
            count[role] += 1
            winner = None
            for origin, (exact, normalized) in databases.items():
                exact_values = exact.get(text, set())
                alternate = normalized.get(norm(text), set())
                translations = exact_values or alternate
                if len(translations) == 1:
                    winner, = translations
                    count[origin + '_' + ('exact' if exact_values else 'norm')] += 1
                    break
            if winner is None:
                count['unmatched'] += 1
                if len(samples[location]) < 12:
                    samples[location].append((relative.name, source_rows[0][2], text))
            else:
                capacity = sum((struct.unpack_from('<I', data, off + 52)[0] - 1 for off, *_ in source_rows))
                if len(winner.encode('utf-8')) > capacity:
                    count['over_total_literal_capacity'] += 1
                if '#Name[' in ''.join((r[3] for r in source_rows)):
                    count['dynamic_name'] += 1
            rows.append({'file': relative.as_posix(), 'text': text, 'translation': winner, 'records': source_rows})
    archive.f.close()
    system = CPK(str(ROOT / 'resources/CONTENTS/SYSTEM.cpk'))
    try:
        font, = [e for e in system.entries if e['name'] == 'window/font/msgfont.ffu']
        payload = system.raw(font)
        assert len(payload) == font['ExtractSize'] and payload.startswith(b'UF')
        (ROOT / 'fonts').mkdir(exist_ok=True)
        (ROOT / 'fonts/msgfont.ffu').write_bytes(payload)
    finally:
        system.f.close()
    result = {'coverage': {k: dict(v) for k, v in totals.items()}, 'unmatched_examples': samples, 'cpk_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}
    (ROOT / 'translation_probe.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (ROOT / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps(result, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
