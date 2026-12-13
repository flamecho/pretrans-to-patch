"""Same-index IL2CPP29 literal-pool append; no executable edits/tokens."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import struct
import sqlite3
from collections import defaultdict
from build_font_stage import NATIVE_SUPPLEMENTS, STAGE
from project import *
CONTEXT = _ptp_config.value('context_e5be36ab0b')

def parse(blob):
    sanity, version, offset, size, data_offset, data_size = struct.unpack_from('<6I', blob)
    assert sanity == 4205910959 and version == 29 and (size % 8 == 0)
    assert offset + size <= len(blob) and data_offset + data_size <= len(blob)
    records = []
    for index in range(size // 8):
        length, relative = struct.unpack_from('<II', blob, offset + index * 8)
        assert relative + length <= data_size
        raw = blob[data_offset + relative:data_offset + relative + length]
        records.append((length, relative, raw.decode('utf-8')))
    return ((offset, size, data_offset, data_size), records)

def main():
    source_path = WORK / 'original/Data/Managed/Metadata/global-metadata.dat'
    raw = source_path.read_bytes()
    header, rows = parse(raw)
    table_offset, table_size, pool_offset, pool_size = header
    new_pool = bytearray(raw[pool_offset:pool_offset + pool_size])
    target = bytearray(raw)
    entries = []
    db_path, = (WORK / 'database').glob('*.sqlite')
    donor = defaultdict(set)
    with sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True) as db:
        for text, mt, origin in db.execute('select source,machineTrans,origin from artificialtrans'):
            translation = __import__('json').loads(mt or '{}').get('rengong')
            if isinstance(translation, str):
                for key in (text, origin):
                    if key:
                        donor[key].add(translation)
    for index, (length, relative, text) in enumerate(rows):
        if text not in NATIVE_SUPPLEMENTS:
            continue
        translated = NATIVE_SUPPLEMENTS[text]
        candidates = sorted(donor.get(text, set()))
        encoded = translated.encode('utf-8')
        struct.pack_into('<II', target, table_offset + index * 8, len(encoded), len(new_pool))
        entries.append({'index': index, 'source': text, 'translation': translated, 'old_length': length, 'old_relative_offset': relative, 'new_relative_offset': len(new_pool), 'context': CONTEXT[text], 'donor_exact_candidates': candidates, 'origin': 'direct model supplement, no external translation API'})
        new_pool.extend(encoded)
    assert len(entries) == len(NATIVE_SUPPLEMENTS)
    while len(target) % 16:
        target.append(0)
    new_offset = len(target)
    target.extend(new_pool)
    struct.pack_into('<II', target, 16, new_offset, len(new_pool))
    target = bytes(target)
    new_header, new_rows = parse(target)
    selected = {r['index']: r for r in entries}
    for index, (before, after) in enumerate(zip(rows, new_rows)):
        assert after[2] == (selected[index]['translation'] if index in selected else before[2])
    inverse = bytearray(target[:len(raw)])
    inverse[16:24] = raw[16:24]
    for entry in entries:
        pos = table_offset + entry['index'] * 8
        inverse[pos:pos + 8] = raw[pos:pos + 8]
    assert bytes(inverse) == raw
    output = STAGE / 'Data/Managed/Metadata/global-metadata.dat'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(target)
    report = {'metadata_version': 29, 'source_sha256': digest(raw), 'output_sha256': digest(target), 'literal_count': len(rows), 'changed_count': len(entries), 'translations': entries, 'same_indices': True, 'new_literal_tokens': False, 'only_target_records_header_and_append_changed': True, 'original_pool_header': list(header), 'new_pool_header': list(new_header), 'exe_fs_modified': False, 'runtime_tested': False}
    save(WORK / 'native_text_audit.json', report)
    save(REPORT / '原生显示文字补译与校验.json', report)
    exclusions = []
    for row in load(WORK / 'native_east_asian_literals.json'):
        text = row['value']
        if text in NATIVE_SUPPLEMENTS:
            status = 'translated visible native text'
        elif text in ('主人公ON/OFF', '使用する', '押されてます！', '残メモリ: {0:D5}MB'):
            status = 'debug/control/log; not a shipped user-visible translated surface'
        elif len(text) > 500 or 'ꀀ' in text:
            status = 'framework Unicode/culture ranges, not game text'
        else:
            status = 'table key/flag/resource/log/framework data retained; not blindly translated'
        exclusions.append(dict(row, classification=status))
    save(REPORT / '原生字符串范围分类.json', exclusions)
    progress('补译6条原生界面文字完成；采用原索引追加字符串池，未改可执行文件或控制键；全部未选字符串及原始字节逆向恢复校验通过。')
if __name__ == '__main__':
    main()
