"""Preserve current native-consumer evidence and report the reading extraction."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import platform
import shutil
import struct
ROOT = Path(_ptp_config.value('input_881a4f3b58'))
TITLE = '[JP]薔薇ノ木ニ薔薇ノ花咲ク ファンディスク'
WORK = ROOT / _ptp_config.value('input_8033f22875')
APP = WORK / 'outer' / TITLE
EV = ROOT / '解析报告/证据' / TITLE
TOOLS = ROOT / 'tools/baranoki_fandisc_20261211'
SKILL = Path(_ptp_config.value('input_8ccf3433e9'))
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

def native_identity(name, ranges):
    path = APP / name
    binary = path.read_bytes()
    assert binary == (EV / 'effective' / name).read_bytes()
    pe = struct.unpack_from('<I', binary, 60)[0]
    assert binary[pe:pe + 4] == b'PE\x00\x00'
    optlen = struct.unpack_from('<H', binary, pe + 20)[0]
    assert struct.unpack_from('<H', binary, pe + 24)[0] == 267
    base = struct.unpack_from('<I', binary, pe + 24 + 28)[0]
    count = struct.unpack_from('<H', binary, pe + 6)[0]
    sections = []
    for off in range(pe + 24 + optlen, pe + 24 + optlen + 40 * count, 40):
        size, rva, rawsize, raw = struct.unpack_from('<4I', binary, off + 8)
        sections.append(dict(name=binary[off:off + 8].rstrip(b'\x00').decode('ascii'), virtual_size=size, rva=rva, rawsize=rawsize, raw=raw))
    sites = []
    for start, end, purpose in ranges:
        section = next((s for s in sections if s['rva'] <= start - base and end - base <= s['rva'] + s['rawsize']))
        off = section['raw'] + start - base - section['rva']
        sample = binary[off:off + end - start]
        assert len(sample) == end - start
        sites.append(dict(start=hex(start), end_exclusive=hex(end), file_offset=off, bytes=len(sample), sha256=hashlib.sha256(sample).hexdigest(), purpose=purpose))
    return dict(member=name, bytes=len(binary), sha256=digest(path), imagebase=hex(base), sections=sections, ranges=sites, runtime_tested=False)

def main():
    s, v = (load('stats.json'), load('verification.json'))
    assert v['passed'] and digest(Path(s['output'])) == s['output_sha256']
    source = load('source_identity.json')[0]
    assert digest(Path(source['path'])) == source['sha256']
    engines = [native_identity('barazero.exe', [(4471636, 4471764, '55560007/09 return/local call via label address table'), (4472060, 4472209, '66660006 message opcode dispatch'), (4473349, 4473428, 'compact choice forwards N and words[4] address'), (4232581, 4232759, 'choice consumer reads numeric tail separately and exactly N text references'), (4473428, 4473562, 'ADV words[3] message lookup; words[4] numeric attribute'), (4232363, 4232437, 'ADV forwarding to native text object'), (4270567, 4270615, 'clear old ADV buffer'), (4270615, 4270981, 'CRLF physical-line parsing and native text/color display'), (4270812, 4270898, 'first physical line speaker/name-color lookup'), (4270981, 4271032, 'ADV cap of four source physical lines'), (4271072, 4271168, 'source name lookup against configured or compiled names'), (4234350, 4234400, '3333001a forwards scene-read metadata'), (4286768, 4286832, '3333001a seen-bitmap registration; not a label jump')]), native_identity('barafan.exe', [(4221007, 4221109, 'format barazero.exe launch path and call CreateProcessA')]), native_identity('Config.exe', [])]
    launcher = (APP / 'barafan.exe').read_bytes()
    assert launcher[223580:].split(b'\x00', 1)[0] == b'%s\\barazero.exe'
    save('native_evidence.json', dict(executables=engines, range_end_convention='exclusive', launcher_path=dict(file_offset=223580, text='%s\\barazero.exe'), game_executed=False))
    listing = ROOT / '解析报告/提取文本批次记录_20261210/archive_lists' / f'{TITLE}.json'
    directory = json.loads(listing.read_text(encoding='utf8'))
    files = [x for x in directory['entries'] if x.get('Folder') == '-']
    crc = load('archive_integrity.json')
    assert len(files) == len(crc) == 1452 and all((x['matched'] for x in crc))
    inventory = dict(files=len(files), folders=sum((x.get('Folder') == '+' for x in directory['entries'])), unpacked_bytes=sum((int(x['Size']) for x in files)), extensions=dict(sorted(collections.Counter((Path(x['Path']).suffix.lower() for x in files)).items())), source_listing=str(listing), listing_sha256=digest(listing), all_files_crc_size_verified=True, script_set_matches_project=True, source_version='2003 Cyc Rose fandisc; explicit patch version not established')
    save('source_inventory.json', inventory)
    records = [json.loads(x) for x in (EV / 'records.jsonl').read_text(encoding='utf8').splitlines()]
    messages = [x for x in records if x['pool'] == 'messages']
    physical_counts = collections.Counter((len(x['source_text'].splitlines()) for x in messages))
    assert max(physical_counts) <= 4
    contexts = []
    for i, r in enumerate(records):
        if r['kind'] == 'choice' and r['option'] == 1:
            assert records[i - 1]['kind'] == 'choice_question'
            assert records[i + 1]['option'] == 2
            contexts.append(dict(member=r['member'], question_line=records[i - 1]['output_line'], question_selector=records[i - 1]['id'], question=records[i - 1]['reading'], option_lines=[r['output_line'], records[i + 1]['output_line']], options=[r['reading'], records[i + 1]['reading']], next_story_line=records[i + 2]['output_line']))
    assert len(contexts) == 9
    save('choice_context_audit.json', contexts)
    regions = collections.Counter()
    for f in load('byte_coverage.json'):
        for region in f['regions']:
            regions[region['role']] += region['length']
    assert sum(regions.values()) == v['source_bytes'] == 819072
    save('coverage_summary.json', dict(source_bytes=sum(regions.values()), region_bytes=dict(regions), message_physical_line_counts=dict(physical_counts), source_cap=4, messages_exceeding_cap=0, source_messages=4169, included_messages=4169, included_choices=18, excluded_script_text_fields=0, unresolved_script_text_fields=0, visited_blocks=82, total_blocks=82))
    retained = EV / 'retained_work_evidence'
    retained.mkdir()
    retained_items = []
    for path in WORK.iterdir():
        if path.is_file():
            target = retained / path.name
            shutil.copyfile(path, target)
            assert digest(target) == digest(path)
            retained_items.append(dict(source=str(path), retained=str(target), sha256=digest(target)))
            if path.name.startswith('native') and (not (EV / path.name).exists()):
                shutil.copyfile(path, EV / path.name)
    save('work_evidence_retention.json', retained_items)
    save('tool_versions.json', dict(python=platform.python_version(), seven_zip='26.05 x64', native_analysis='static x86 disassembly; capstone 5.0.9', game_executed=False, sfx_executed=False, parser='private strict early 16-word System-NNN reader', independent_verifier='does not import reader.py or extract.py'))
    source_table = '\n'.join((f"| {x['member']} | {x['bytes']:,} | `{x['sha256']}` |" for x in engines))
    script_table = '\n'.join((f"| {f['member']} | {f['messages']:,} | {f['included_rows']:,} | " + (f"{f['output_start']:,}–{f['output_end']:,}" if f['included_rows'] else '无正文') + ' |' for f in s['files']))
    report = f'''---\n作品: "{TITLE}{_ptp_config.value('text_data_aef52b4aed')}{s['rows']}{_ptp_config.value('input_66ff7b3033')}{TITLE}.txt>)，单个平铺文件，沿用原包名。\n- UTF-8 BOM、LF、无空行；**{s['rows']:,} 行**：名札消息 1,678 条、旁白 2,482 条、视点提问 9 条、视点选项 18 条。\n- 不计换行 **{s['characters']:,} 字符**，文件 **{s['bytes']:,} 字节**。\n- SHA-256：`{s['output_sha256']}{_ptp_config.value('input_7af3d30839')}{TITLE}>)。\n- 本作工作目录和全部产物保留，等待验收。\n\n## 来源与完整性\n\n原包 `{Path(source['path']).name}` 为 RAR5 自解压归档，大小 {source['bytes']:,} 字节，\nSHA-256 为 `{source['sha256']}`。只静态解包，未执行自解压程序或游戏。\n解出 **{inventory['files']:,} 个文件、{inventory['folders']} 个目录、{inventory['unpacked_bytes']:,}{_ptp_config.value('text_data_4607c875ef')}{source_table}{_ptp_config.value('text_data_c530b11614')}{script_table}{_ptp_config.value('input_5b6ad8f224')}'''
    with REPORT.open('x', encoding='utf8', newline='\n') as f:
        f.write(report)
    print(json.dumps(dict(report=str(REPORT), rows=s['rows'], original_sha256=source['sha256'], native_executables=len(engines), retained_work_files=len(retained_items), source_inventory=inventory), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
