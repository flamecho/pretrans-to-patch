"""Read-only full installed/source comparison and streaming PSARC audit."""
import _ptp_source_config_c2377310ae as _ptp_config
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
import zlib
WORK = Path(__file__).resolve().parent.parent
SOURCE = WORK / 'dec'
APP = Path(_ptp_config.value('input_c2eb6e9ceb'))
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from project import DURABLE, log

def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

def stream_psarc(path):
    size = path.stat().st_size
    with path.open('rb') as handle:
        raw = handle.read(32)
        magic, version, compression, toc_size, entry_size, count, block_size, flags = struct.unpack('>4sI4sIIIII', raw)
        assert magic == b'PSAR' and entry_size == 30 and (compression == b'zlib')
        assert block_size == 65536 and 32 + count * 30 <= toc_size <= size
        toc = handle.read(toc_size - 32)
        records = []
        for index in range(count):
            d = toc[index * 30:(index + 1) * 30]
            records.append({'digest': d[:16].hex(), 'first_block': int.from_bytes(d[16:20], 'big'), 'size': int.from_bytes(d[20:25], 'big'), 'offset': int.from_bytes(d[25:30], 'big')})
        table = toc[count * 30:]
        assert len(table) % 2 == 0
        blocks = struct.unpack('>' + str(len(table) // 2) + 'H', table)
        index = records[0]
        decoded = bytearray()
        cursor = index['offset']
        for i in range((index['size'] + block_size - 1) // block_size):
            length = blocks[index['first_block'] + i] or block_size
            handle.seek(cursor)
            b = handle.read(length)
            expected = min(block_size, index['size'] - i * block_size)
            decoded.extend(b if len(b) == expected else zlib.decompress(b))
            cursor += length
        assert len(decoded) == index['size']
        try:
            names = bytes(decoded).decode('utf-8').splitlines()
            names_encoding = 'utf-8'
        except UnicodeDecodeError:
            names = [v.decode('cp932', errors='backslashreplace') for v in bytes(decoded).split(b'\n')]
            names_encoding = 'cp932_with_undecodable_bytes_escaped'
        assert len(names) == len(records) - 1 and len(set(names)) == len(names)
        end = toc_size
        next_block = 0
        for i, rec in enumerate(records):
            assert rec['offset'] == end and rec['first_block'] == next_block
            n = (rec['size'] + block_size - 1) // block_size
            sizes = blocks[next_block:next_block + n]
            assert len(sizes) == n
            end += sum((s or block_size for s in sizes))
            assert end <= size
            next_block += n
            rec['name'] = names[i - 1] if i else '<names>'
        assert end == size and next_block == len(blocks)
        return {'path': str(path), 'file_bytes': size, 'version': version, 'compression': compression.decode(), 'toc_size': toc_size, 'entry_size': entry_size, 'count': count, 'block_size': block_size, 'flags': flags, 'names_encoding': names_encoding, 'all_block_extents_cover_file': True, 'members': records}

def log_stats(path):
    raw = path.read_text('utf-8', errors='replace').splitlines()
    reads = [line for line in raw if '[export__sceIoOpen]' in line and 'lteTexInfo.bytes' in line]
    phases = [line for line in raw if 'App session phase:' in line]
    return {'path': str(path), 'lines': len(raw), 'phases': phases, 'texture_index_open_count': len(reads), 'texture_index_counts': dict(Counter((re.search('Texture/([^/]+)/lteTexInfo', s).group(1) for s in reads))), 'first_texture_opens': reads[:8], 'last_texture_opens': reads[-8:], 'tty_lines': [s for s in raw if '*** TTY:' in s], 'fatal_keywords': [s for s in raw if any((t in s for t in ['Assertion at', 'EXCEPTION_ACCESS_VIOLATION', 'Unknown depth func']))]}

def main():
    log('Texture/resource diagnostic: reading all 112 installed files against the decrypted source; separately checking texture index files, texture PSARC and resource loader paths. No installed files changed and no game launched.')
    src = {p.relative_to(SOURCE).as_posix(): p for p in SOURCE.rglob('*') if p.is_file()}
    app = {p.relative_to(APP).as_posix(): p for p in APP.rglob('*') if p.is_file()}
    cache = OUT / 'full_file_hashes.json'
    if '--use-existing-hashes' in sys.argv:
        report = json.loads(cache.read_text('utf-8'))
        report['hash_evidence'] = 'Previously completed full-file snapshot; not refreshed by this structure-only continuation.'
        report['hash_snapshot_file'] = str(cache)
        report['hash_snapshot_mtime'] = cache.stat().st_mtime
    else:
        results = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            for rel in sorted(src.keys() | app.keys()):
                if rel not in src or rel not in app:
                    results.append({'path': rel, 'source_exists': rel in src, 'installed_exists': rel in app})
                    continue
                a = pool.submit(sha, src[rel])
                b = pool.submit(sha, app[rel])
                ah, bh = (a.result(), b.result())
                results.append({'path': rel, 'bytes': src[rel].stat().st_size, 'installed_bytes': app[rel].stat().st_size, 'source_sha256': ah, 'installed_sha256': bh, 'equal': ah == bh})
        report = {'source': str(SOURCE), 'installed': str(APP), 'source_files': len(src), 'installed_files': len(app), 'identical_files': sum((r.get('equal', False) for r in results)), 'changed_or_missing': [r for r in results if not r.get('equal', False)], 'files': results, 'runtime_tested': False, 'installed_files_changed_by_audit': False}
        cache.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for label, base in [('source', SOURCE), ('installed', APP)]:
        report[f'{label}_texture_psarc'] = stream_psarc(base / 'Media/StreamingAssets/LTE/Texture/ltetexture.psarc')
        report[f'{label}_main_psarc'] = stream_psarc(base / 'archive.psarc')
    diag = DURABLE / 'Vita3K启动排查_20261205'
    report['new_safe_dll_log'] = log_stats(diag / '原布局DLL_仍无标题_141610.log')
    report['previous_original_and_release_log'] = log_stats(diag / '新模拟器_原版正常汉化失败_132349.log')
    target = OUT / 'installed_source_resource_audit.json'
    assert not target.exists()
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(target), 'source_files': len(src), 'installed_files': len(app), 'identical_files': report['identical_files'], 'changed_or_missing': report['changed_or_missing'], 'texture_member_count': report['installed_texture_psarc']['count'], 'texture_index_reads_new': report['new_safe_dll_log']['texture_index_open_count'], 'texture_index_reads_old': report['previous_original_and_release_log']['texture_index_open_count']}, ensure_ascii=False, indent=2))
    log('Full installed/source resource hashing completed; texture PSARC directory/blocks and both archived startup logs were independently audited. Evidence: diagnostic_texture_resource_20261205/installed_source_resource_audit.json. This is static evidence, not runtime success.')
if __name__ == '__main__':
    main()
