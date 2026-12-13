"""Preserve source identities and describe the verified reading extraction."""
import _ptp_source_config_965a25d33d as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import platform
import re
import shutil
import struct
ROOT = Path(_ptp_config.value('input_b55b68b5f1'))
WORK = ROOT / _ptp_config.value('input_9a2ad73e6f')
TITLE = '[JP]薔薇ノ木ニ薔薇ノ花咲ク 復刻版'
EV = ROOT / '解析报告/证据' / TITLE
TOOLS = ROOT / 'tools/baranoki_reprint_20261211'
SKILL = Path(_ptp_config.value('input_e266e264de'))
REPORT = ROOT / '解析报告' / f'{TITLE}_提取报告.md'

def digest(path, algorithm='sha256'):
    with path.open('rb') as f:
        return hashlib.file_digest(f, algorithm).hexdigest()

def load(name):
    return json.loads((EV / name).read_text(encoding='utf8'))

def save(name, obj):
    with (EV / name).open('x', encoding='utf8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')

def main():
    s, verification = (load('stats.json'), load('verification.json'))
    assert verification['passed'] and digest(Path(s['output'])) == s['output_sha256']
    app = WORK / 'install/app'
    listing = (WORK / 'installer_listing.txt').read_text(encoding='utf8')
    installer_members = re.findall('^ - "([^"]+)".*SHA-1 ([0-9a-f]{40})', listing, re.M)
    assert len(installer_members) == 1582
    expected = {name.lower(): value for name, value in installer_members}
    integrity = []
    for path in app.rglob('*'):
        if path.is_file():
            key = 'app\\' + str(path.relative_to(app))
            actual = digest(path, 'sha1')
            assert actual == expected[key.lower()], path
            integrity.append(dict(member=key, bytes=path.stat().st_size, sha1=actual, matched_installer=True))
    save('installer_integrity.json', integrity)
    ext = collections.Counter((Path(n).suffix.lower() for n, _ in installer_members))
    save('installer_inventory.json', dict(files=len(installer_members), extensions=dict(ext), members=[dict(member=n, sha1=h) for n, h in installer_members]))
    sources = [Path(_ptp_config.value('input_387c87eab9')), WORK / 'outer' / TITLE / 'setup.exe', WORK / 'outer' / TITLE / 'setup-1.bin', WORK / 'outer' / TITLE / 'setup-2.bin', app / 'Bara_re.exe']
    identity = [dict(path=str(p), bytes=p.stat().st_size, sha256=digest(p)) for p in sources]
    save('source_identity.json', identity)
    binary = (app / 'Bara_re.exe').read_bytes()
    pe = struct.unpack_from('<I', binary, 60)[0]
    assert binary[pe:pe + 4] == b'PE\x00\x00'
    optlen = struct.unpack_from('<H', binary, pe + 20)[0]
    base = struct.unpack_from('<I', binary, pe + 24 + 28)[0]
    count = struct.unpack_from('<H', binary, pe + 6)[0]
    sections = []
    for off in range(pe + 24 + optlen, pe + 24 + optlen + 40 * count, 40):
        size, rva, rawsize, raw = struct.unpack_from('<4I', binary, off + 8)
        sections.append(dict(name=binary[off:off + 8].rstrip(b'\x00').decode('ascii'), size=size, rva=rva, rawsize=rawsize, raw=raw))
    ranges = []
    for start, end, role in [(4648222, 4648335, 'local return and label-address call'), (4648696, 4648888, 'message opcode dispatch'), (4651921, 4652235, 'N+flag choice-reference copy and numeric attributes'), (4652339, 4652444, 'ADV message pool lookup and numeric operands'), (4397303, 4397477, 'ADV forwarding to native text object'), (4775777, 4775882, 'clear old ADV/new-page buffer'), (4776311, 4776757, 'physical CRLF line parsing')]:
        sec = next((x for x in sections if x['rva'] <= start - base < x['rva'] + x['rawsize']))
        off = sec['raw'] + start - base - sec['rva']
        ranges.append(dict(start=hex(start), end=hex(end), file_offset=off, sha256=hashlib.sha256(binary[off:off + end - start]).hexdigest(), purpose=role))
    save('native_evidence.json', dict(exe_sha256=digest(app / 'Bara_re.exe'), imagebase=hex(base), sections=sections, ranges=ranges, runtime_tested=False))
    records = [json.loads(x) for x in (EV / 'records.jsonl').read_text(encoding='utf8').splitlines()]
    punctuation = []
    for r in records:
        for left, right in [('「', '」'), ('『', '』')]:
            a, b = (r['source_text'].count(left), r['source_text'].count(right))
            if a != b:
                punctuation.append(dict(id=r['id'], output_line=r['output_line'], pair=left + right, source_counts=[a, b], source_text=r['source_text'], reading=r['reading'], source_bytes_sha256=r['raw_sha256']))
    save('source_punctuation_audit.json', punctuation)
    contexts = []
    for i, r in enumerate(records):
        if r['kind'] == 'choice' and r['option'] == 1:
            contexts.append(dict(member=r['member'], command_offset=r['command_offset'], output_line=r['output_line'], previous_id=records[i - 1]['id'], previous_reading=records[i - 1]['reading'], following_id=records[i + 2]['id'], following_reading=records[i + 2]['reading']))
    assert len(contexts) == 5
    save('choice_context_audit.json', contexts)
    aux = dict(role='configuration, resource lists, voice flags, scene metadata and test term', files=[dict(path=str(p.relative_to(EV / 'auxiliary')), bytes=p.stat().st_size, sha256=digest(p)) for p in (EV / 'auxiliary').rglob('*') if p.is_file()], term_table=(app / 'spt/termlist.xtx').read_bytes().decode('cp932'), term_test_has_payload=any(('term1.' in n.lower() for n, _ in installer_members)))
    assert not aux['term_test_has_payload']
    save('auxiliary_audit.json', aux)
    retained = EV / 'retained_work_evidence'
    retained.mkdir()
    for path in WORK.iterdir():
        if path.is_file():
            shutil.copyfile(path, retained / path.name)
    snapshot = EV / 'parser_snapshot'
    snapshot.mkdir()
    snapshots = []
    for path in list(TOOLS.glob('*.py')) + [SKILL / 'scripts/extraction/_lib/system_nnn.py', SKILL / 'references/extraction/engines/system-nnn.md']:
        target = snapshot / path.name
        shutil.copyfile(path, target)
        snapshots.append(dict(source=str(path), snapshot=str(target), sha256=digest(target)))
    save('parser_identity.json', snapshots)
    save('tool_versions.json', dict(python=platform.python_version(), innoextract='1.9; detected Inno 6.1.0 Unicode', bundled_pdf_runtime='26.1209.12334 / pypdf', capstone='5.0.9 static disassembly', game_executed=False, installers_executed=False))
    source_table = '\n'.join((f"| {Path(x['path']).name} | {x['bytes']:,} | `{x['sha256']}` |" for x in identity))
    file_table = '\n'.join((f"| {f['member']} | {f['included_rows']:,} | {f['output_start']:,}–{f['output_end']:,} |" for f in s['files'] if f['included_rows']))
    unvisited = sum((not b['visited'] for b in load('source_blocks.json')))
    region_counts = collections.Counter()
    for f in load('byte_coverage.json'):
        for r in f['regions']:
            region_counts[r['role']] += r['length']
    save('coverage_summary.json', dict(total_bytes=sum(region_counts.values()), region_bytes=dict(region_counts), unvisited_blocks_without_message=unvisited))
    report = f'''---\n作品: "{TITLE}"\n来源版本: "復刻版安装包 1.01"\n模式: "日文原文阅读提取；不翻译、不制作补丁"\n日期: "2026-12-11"\n行数: {s['rows']}{_ptp_config.value('input_4e728658dc')}{TITLE}.txt>)，单个平铺文件，名称沿用原包名。\n- UTF-8 BOM，纯 LF，无空行。**{s['rows']:,} 行**，其中名札消息 **21,500** 条、旁白 **21,246** 条、剧情文字选项 **10** 条。\n- 共 **{s['characters']:,} 字符**，不计换行；文件 **{s['bytes']:,} 字节**。\n- SHA-256：`{s['output_sha256']}{_ptp_config.value('input_047cb9f16c')}{TITLE}{_ptp_config.value('text_data_39b415a1f2')}{source_table}{_ptp_config.value('text_data_0a6b2b7d62')}{len(integrity)}{_ptp_config.value('text_data_38691b29b6')}{s['native_messages']:,}{_ptp_config.value('text_data_dfb4121147')}{s['blocks']:,} 个片段、\n{s['local_calls']:,} 个调用；标签地址与声明逐一对账。声明中的杂项池名字编号与\n调用的标签表编号分别保留。公开入口覆盖所有正文和文字选择；{unvisited}{_ptp_config.value('text_data_0d6953b6c3')}{file_table}{_ptp_config.value('input_591f8d48a1')}'''
    with REPORT.open('x', encoding='utf8', newline='\n') as f:
        f.write(report)
    print(json.dumps(dict(report=str(REPORT), installer_verified_members=len(integrity), punctuation_fields=len(punctuation), source_bytes=sum(region_counts.values())), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
