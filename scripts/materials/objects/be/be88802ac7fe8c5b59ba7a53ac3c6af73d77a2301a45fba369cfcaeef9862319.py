"""Build the extraction report and check source coverage without rewriting text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from codex_extract_text import WORK, TITLE, tokenize, read
text_path = WORK.parent / '提取结果' / (TITLE + '.txt')
raw = text_path.read_bytes()
lines = raw.decode('utf-8-sig').splitlines()
sha = hashlib.sha256(raw).hexdigest()
audit = json.loads((WORK / 'codex_extraction_audit.json').read_text(encoding='utf8'))
decryption = json.loads((WORK / 'codex_decryption_audit.json').read_text(encoding='utf8'))
mapping = json.loads((WORK / 'codex_source_map.json').read_text(encoding='utf8'))
layout = json.loads((WORK / 'codex_layout_map.json').read_text(encoding='utf8'))
assert len(lines) == len(mapping) == 10518
assert raw.startswith(b'\xef\xbb\xbf') and b'\r' not in raw
assert not audit['unknown']
assert all((line.strip() for line in lines))
assert not re.search('[\\x00-\\x1f\\x7f\\ue000-\\uf8ff\\ufffd]', ''.join(lines))
covered = {s for m in mapping for s in m['sources']}
missing, choice_sources, raw_name_count = ([], [], 0)
for item in audit['files']:
    for number, line in enumerate(read(item['name']).split('\n'), 1):
        line = line.lstrip('\t')
        if line.lstrip().startswith((';', '*', '@')):
            continue
        visible = ''.join((v for k, v in tokenize(line) if k == 'text')).replace('\t', '')
        if visible.startswith('【') and visible.endswith('】'):
            raw_name_count += 1
            continue
        source = f"{item['name']}:{number}"
        if visible and source not in covered:
            missing.append((source, visible))
        if '[seladd ' in line:
            choice_sources.append(source)
assert not missing, missing
assert raw_name_count == audit['counts']['name_settings'] == 8549
out_choices = [m['sources'][0] for m in mapping if m['kind'] == 'choice']
assert choice_sources == out_choices and len(out_choices) == 39
game = Path(_ptp_config.value('input_2fe52239d5'))
memory_path = Path(_ptp_config.value('input_7d96f2222e'))
memory = memory_path.read_bytes()
engine = pefile.PE(str(game / 'hotokenser.exe'))
native = []
for va, size in ((6060870, 21), (6060931, 50)):
    rva = va - 4194304
    code = memory[rva:rva + size]
    assert code == engine.get_data(rva, size), hex(va)
    native.extend((f'{i.address:08x} {i.mnemonic} {i.op_str}' for i in Cs(CS_ARCH_X86, CS_MODE_32).disasm(code, va)))
(WORK / 'codex_native_tabs.txt').write_text('\n'.join(native) + '\n', encoding='utf8', newline='\n')
exceptions = [{'output': i + 1, 'text': line, 'sources': mapping[i]['sources']} for i, line in enumerate(lines) if line.count('「') != line.count('」')]
assert len(exceptions) == 4
assert all((any((f'scenario/3_yellow/3_yellow_0{n}.ks:' in s for n in (3, 4))) for e in exceptions for s in e['sources']))
result = {'text': str(text_path), 'sha256': sha, 'rows': len(lines), 'bytes': len(raw), 'visible_source_lines_missing': missing, 'raw_name_records': raw_name_count, 'choice_records': len(choice_sources), 'layout_pages': len(layout['pages']), 'source_quote_splits': exceptions, 'ascii_letters': sum((bool(re.search('[A-Za-z]', line)) for line in lines)), 'adjacent_duplicates': sum((lines[i] == lines[i - 1] for i in range(1, len(lines)))), 'decrypted_files': len(decryption['files'])}
(WORK / 'codex_quality_audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8', newline='\n')
report_path = WORK.parent / '解析报告' / (TITLE + '_解析报告.md')
report_path.parent.mkdir(parents=True, exist_ok=True)
groups = Counter((Path(item['name']).parts[1] for item in audit['files']))
counts = audit['counts']
report = f"---\n作品: {TITLE}\n平台: PC\n引擎: KiriKiri 2.31.2011.615 / KAG EX 3.27-dev.20070519 / TWOFIVE world 扩展\n主角: 大鳥 紅翼\n行数: {len(lines)}\n日期: 2026-11-13\n---\n\n版式：双版对照（同页多次点击的段行后追加整页合并行；普通单段页只输出一次）\n\n## 产物\n\n- 文本：`提取结果/{TITLE}.txt`，UTF-8 BOM、LF，{len(raw):,} 字节。\n- SHA256：`{sha}`。\n- 点击段行 {counts['segment']:,}；整页合并行 {counts['merged']}；文字选项 {counts['choice']}；总行数 {len(lines):,}。\n- 有文本的逻辑页 {counts['pages']:,}{_ptp_config.value('input_1b89bf775c')}{TITLE}{_ptp_config.value('input_65dcaaaef4')}{TITLE}{_ptp_config.value('input_1bd10f6902')}{TITLE}.txt' --report '解析报告/{TITLE}{_ptp_config.value('text_data_a0d3c36c33')}"
report_path.write_text(report, encoding='utf8', newline='\n')
print(json.dumps({k: v for k, v in result.items() if k != 'source_quote_splits'}, ensure_ascii=False))
print('Report', report_path)
