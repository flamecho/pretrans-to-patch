"""Retain native/source audits and write the self-contained extraction report."""
import _ptp_source_config_1f07573079 as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import platform
import re
import shutil
import struct
import sys
ROOT = Path(_ptp_config.value('input_5c8d58417a'))
TITLE = '[JP]贄の町'
WORK = ROOT / _ptp_config.value('input_3d80a327ab')
APP = WORK / 'outer' / TITLE
EV = ROOT / '解析报告/证据' / TITLE
TOOLS = ROOT / 'tools/nienomachi_20261212'
SKILL = Path(_ptp_config.value('input_f77a4cb314'))
REPORT = ROOT / '解析报告' / f'{TITLE}_提取报告.md'

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def load(name):
    return json.loads((EV / name).read_text(encoding='utf8'))

def save(name, value):
    with (EV / name).open('x', encoding='utf8', newline='\n') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write('\n')

def main():
    s, verification, source, inventory = (load(n) for n in ['stats.json', 'verification.json', 'source_identity.json', 'source_inventory.json'])
    assert verification['passed'] and digest(Path(s['output'])) == s['output_sha256']
    assert digest(Path(source['source'])) == source['sha256']
    binary = (APP / '贄の町.exe').read_bytes()
    assert binary == (EV / 'effective/贄の町.exe').read_bytes()
    pe = struct.unpack_from('<I', binary, 60)[0]
    assert binary[pe:pe + 4] == b'PE\x00\x00'
    optlen = struct.unpack_from('<H', binary, pe + 20)[0]
    base = struct.unpack_from('<I', binary, pe + 52)[0]
    count = struct.unpack_from('<H', binary, pe + 6)[0]
    sections = []
    for off in range(pe + 24 + optlen, pe + 24 + optlen + 40 * count, 40):
        size, rva, rawsize, raw = struct.unpack_from('<4I', binary, off + 8)
        sections.append(dict(name=binary[off:off + 8].rstrip(b'\x00').decode('ascii'), virtual_size=size, rva=rva, rawsize=rawsize, raw=raw))
    sites = [(4570977, 4571088, 'local return and words[3] label call; words[4] stored numeric parameter'), (4571495, 4571655, 'ADV and choice opcode dispatch'), (4574907, 4575015, 'words[3] message lookup; words[4:6] forwarded numeric attributes'), (4571648, 4571914, 'N+9 choice: N+flag text IDs only; variable numeric tail'), (4271984, 4272213, 'choice consumer resolves N+flag misc IDs separately from attributes'), (4270992, 4271109, 'ADV forwarding to native text object'), (4493870, 4493974, 'ADV clears text buffers before physical-line parsing'), (4494432, 4494593, 'CRLF and NUL physical-line boundaries'), (4477921, 4477995, 'nameFlag lookup and assignment'), (4483010, 4483098, 'load spt/namecol.xtx into current native name/color table'), (4496800, 4496851, 'first physical line exact name lookup; unknown does not become a name'), (4490629, 4491069, 'name drawing gated by first-line recognition'), (4494928, 4495044, 'physical-line current name/color lookup'), (4496203, 4496310, 'ADV line cap selected from windowMessageNumber')]
    ranges = []
    sys.path.insert(0, str(ROOT / 'resources/python_packages/kamisama_static_20261211'))
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    disassembly = []
    for start, end, purpose in sites:
        sec = next((v for v in sections if v['rva'] <= start - base and end - base <= v['rva'] + v['rawsize']))
        off = sec['raw'] + start - base - sec['rva']
        data = binary[off:off + end - start]
        ranges.append(dict(start=hex(start), end_exclusive=hex(end), file_offset=off, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), purpose=purpose))
        disassembly.append('\n' + purpose + '\n' + '\n'.join((f'{a:08x} {m:8} {o}' for a, _, m, o in md.disasm_lite(data, start))))
    with (EV / 'native_verified_ranges.txt').open('x', encoding='utf8', newline='\n') as f:
        f.write('\n'.join(disassembly) + '\n')
    save('native_evidence.json', dict(exe='贄の町.exe', exe_sha256=digest(APP / '贄の町.exe'), bytes=len(binary), imagebase=hex(base), sections=sections, ranges=ranges, range_end_convention='exclusive', runtime_tested=False))
    records = [json.loads(line) for line in (EV / 'records.jsonl').read_text(encoding='utf8').splitlines()]
    duplicates = [dict(lines=[a['output_line'], b['output_line']], source_ids=[a['id'], b['id']], text=a['reading'], raw_sha256=[a['raw_sha256'], b['raw_sha256']]) for a, b in zip(records, records[1:]) if a['reading'] == b['reading']]
    assert len(duplicates) == 4
    save('source_duplicate_audit.json', duplicates)
    notes = load('excluded_records.json')
    blocks = load('source_blocks.json')
    by_member = collections.Counter((r['member'] for r in notes))
    unreferenced = [r for r in records if r['source_role'] == 'unreferenced_source']
    assert len(unreferenced) == 145
    active_by_text = collections.defaultdict(list)
    for r in records:
        if r['pool'] == 'messages' and r['source_role'] == 'public_call_expansion':
            active_by_text[r['member'], r['source_text']].append(r['id'])
    orphan_audit = [dict(id=r['id'], label=r['label'], block_name=r['block_name'], output_line=r['output_line'], active_exact_text_matches=active_by_text[r['member'], r['source_text']], source_role=r['source_role'], raw_sha256=r['raw_sha256']) for r in unreferenced]
    save('retained_unreferenced_audit.json', orphan_audit)
    physical = collections.Counter((r['physical_body_lines'] for r in records if 'physical_body_lines' in r))
    assert max(physical) == 4
    save('display_audit.json', dict(body_line_distribution=dict(physical), window_message_number=5, max_source_physical_line_bytes=max((max((len(t.encode('cp932')) for t in r['source_text'].splitlines())) for r in records)), source_censored_square_count=308, native_source_names_preserved=True, whole_message_soft_breaks_joined=True, source_calls_are_not_runtime_condition_execution=True))
    retained = EV / 'retained_work_evidence'
    retained_files = []
    for p in WORK.iterdir():
        if p.is_file():
            target = retained / p.name
            if not target.exists():
                shutil.copyfile(p, target)
            assert digest(p) == digest(target), p
            retained_files.append(dict(source=str(p), retained=str(target), sha256=digest(target)))
    save('work_evidence_retention.json', retained_files)
    save('tool_versions.json', dict(python=platform.python_version(), seven_zip='26.05 x64', capstone=capstone.__version__, parser='private strict 32-word NNN table reader; typed u32 auxiliary blocks', independent_verifier='verify.py imports no extractor or reader', game_executed=False, sfx_executed=False))
    file_table = '\n'.join((f"| {f['member']} | {f['messages']:,} | {f['included_rows']:,} | " + (f"{f['output_start']:,}–{f['output_end']:,}" if f['included_rows'] else '无正文') + ' |' for f in s['files']))
    note_table = '\n'.join((f'| {name} | {count} |' for name, count in by_member.items()))
    images = load('image_container_inventory.json')
    image_counts = collections.Counter((m['kind'] for p in images for m in p['members']))
    region_bytes = collections.Counter()
    for item in load('byte_coverage.json'):
        for region in item['regions']:
            region_bytes[region['role']] += region['length']
    save('coverage_summary.json', dict(source_bytes=sum(region_bytes.values()), region_bytes=dict(region_bytes), included_messages=21100, excluded_messages=54, included_choices=174, unresolved_script_fields=0, public_call_blocks=sum((b['reached_by_public_calls'] for b in blocks)), source_blocks=len(blocks), image_counts=dict(image_counts), image_ocr_performed=False))
    report = f'''---\n作品: "{TITLE}{_ptp_config.value('text_data_645022bf2c')}{s['rows']}{_ptp_config.value('input_f2cdeb4a64')}{TITLE}.txt>)，原包同名、单个平铺文件。\n- UTF-8 BOM、LF、无空行，**{s['rows']:,} 行**：名札消息 10,381 条、旁白 10,719 条、剧情选项 174 条。\n- 不计换行 **{s['characters']:,} 字符**，文件 **{s['bytes']:,} 字节**。\n- SHA-256：`{s['output_sha256']}{_ptp_config.value('input_bb6b3f353b')}{TITLE}>)。\n- 本作全部工作及交付保留，等待用户验收。\n\n## 来源与版本\n\n原包 `{Path(source['source']).name}`，**{source['bytes']:,} 字节**，SHA-256：\n`{source['sha256']}`。RAR5 自解压归档只静态解包，未运行自解压程序或游戏。\n外层导出成功，全部 **834 个文件、13 个目录、{inventory['unpacked_bytes']:,}{_ptp_config.value('text_data_f015c396ab')}{len(binary):,} 字节，\nSHA-256 为 `{digest(APP / '贄の町.exe')}{_ptp_config.value('text_data_ca9af1e10b')}{file_table}{_ptp_config.value('text_data_c92cabf29b')}{note_table}{_ptp_config.value('input_8777de74a2')}'''
    with REPORT.open('x', encoding='utf8', newline='\n') as f:
        f.write(report)
    print(json.dumps(dict(report=str(REPORT), rows=s['rows'], native_sha256=digest(APP / '贄の町.exe'), saved_native_sites=len(ranges), retained_work_files=len(retained_files)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
