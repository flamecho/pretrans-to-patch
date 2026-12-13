"""Isolated native CPU checks, with durable per-member parser checkpoints."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import struct
import time
from hyakki_intake import REPORT, WORK, progress, save_json, sha256
from hyakki_native_analysis import CODE
from hyakki_native_cpu import NativeCPU
import hyakki_encoding as encoding

def parse_member(job):
    metadata, directory = job
    source = Path(metadata['path'])
    data = source.read_bytes()
    target = Path(directory) / f"{metadata['id']:05d}.json"
    if target.exists():
        result = json.loads(target.read_text(encoding='utf-8'))
        if result.get('parsed_sha256') == sha256(data) and isinstance(result['commands'][0], dict):
            return (metadata['id'], result['counters'], len(result['labels']))
    result = NativeCPU().parse(data)
    save_json(target, result)
    return (metadata['id'], result['counters'], len(result['labels']))

def verify_source():
    members = json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8'))
    members = [row for row in members if row['name'].endswith('.ks')]
    directory = REPORT / 'native_source_trees'
    directory.mkdir(exist_ok=True)
    results = {}
    last_progress = time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as executor:
        jobs = [executor.submit(parse_member, (metadata, str(directory))) for metadata in members]
        for future in as_completed(jobs):
            member_id, counters, labels = future.result()
            results[member_id] = {'counters': counters, 'labels': labels}
            print('Native source', len(results), '/', len(members), member_id, counters, flush=True)
            if time.monotonic() - last_progress > 150:
                progress(f'原生CPU脚本解析已完成{len(results)}/{len(members)}份，逐成员保存树与计数；未运行游戏。')
                last_progress = time.monotonic()
    akb = json.loads((REPORT / 'akb_index_by_record.json').read_text(encoding='utf-8'))
    by_name = {}
    for row in members:
        by_name.setdefault(row['name'].lower(), []).append(row)
    ledger = []
    for record in akb['records']:
        matching = by_name[record['name'].lower()]
        meta = matching.pop(0)
        parsed = results[meta['id']]
        assert parsed['counters'] == record['values'][5:10], (record, parsed)
        assert parsed['labels'] == record['values'][4], (record, parsed)
        ledger.append({'akb_record': record['index'], 'member_id': meta['id'], **parsed})
    save_json(REPORT / 'native_source_all_scripts_proof.json', {'members': ledger, 'all_akb_counters_exact': True, 'all_label_counts_exact': True, 'runtime_tested': False})
    progress('126份原脚本均由原生KS解析器CPU执行完成，全部五项AKB计数及标签数逐项精确一致。')

def verify_encoding():
    elf = (WORK / 'build/encoding_stage.elf').read_bytes()
    image = elf[192:]
    cpu = NativeCPU(image)
    mapping = encoding.load_map()
    for cp, code in mapping.items():
        assert cpu.call(76376, code) == cp, (hex(cp), hex(code), 'native forward')
        assert cpu.call(76664, cp) == code, (hex(cp), hex(code), 'native reverse')
    encoded = encoding.encode(''.join((chr(cp) for cp in sorted(mapping))), mapping)
    source = cpu.alloc(len(encoded) + 1)
    cpu.uc.mem_write(source, encoded + b'\x00')
    target = cpu.alloc((len(mapping) + 1) * 2)
    cpu.call(77284, target, source, len(mapping) + 1)
    decoded = bytes(cpu.uc.mem_read(target, len(mapping) * 2)).decode('utf-16le')
    assert decoded == ''.join((chr(cp) for cp in sorted(mapping))), 'native string conversion'
    preserved = 0
    original_points = set(__import__('hyakki_font_preview').read_fnt(__import__('hyakki_font_preview').native_font_path('font14a.fnt').read_bytes())['glyphs'])
    for lead in list(range(129, 160)) + list(range(224, 253)):
        for trail in list(range(64, 127)) + list(range(128, 253)):
            code = lead << 8 | trail
            cp = struct.unpack_from('<H', CODE, encoding.table_offset(code))[0]
            if cp and cp in original_points:
                assert cpu.call(76376, code) == cp, ('original glyph displaced', hex(code))
                preserved += 1
    save_json(REPORT / 'native_encoding_cpu_proof.json', {'characters': len(mapping), 'forward_reverse_and_whole_string_cpu_verified': True, 'preserved_original_font_codes_cpu_verified': preserved, 'target_elf_sha256': sha256(elf), 'runtime_tested': False})
    progress(f'原生CPU编码核验通过：{len(mapping)}个最终字符逐字双向转换及整串UTF16转换一致，{preserved}个原字库编码保持。')
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['source', 'encoding'])
    args = parser.parse_args()
    (verify_source if args.mode == 'source' else verify_encoding)()
