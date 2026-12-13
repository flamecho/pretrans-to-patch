raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import hashlib, json, platform, importlib.metadata
ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
a = json.loads((ROOT / 'extraction_audit.json').read_text(encoding='utf8'))
indices = json.loads((ROOT / 'runtime_archive_indices.json').read_text(encoding='utf8'))
scr = next((r for r in indices if r['path'].endswith('\\scr')))
extents = sorted(((e['fields'][2], e['fields'][2] + e['fields'][6]) for e in scr['entries']))
assert len(extents) == 64 and extents[0][0] == 2348 and (extents[-1][1] == 6388020)
assert all((left[1] == right[0] for left, right in zip(extents, extents[1:])))
game = Path(scr['path']).parent
hashes = {f: hashlib.sha256((game / f).read_bytes()).hexdigest() for f in ['RiddleGarden.exe', 'scr.dat']}
groups = {}
for row in a['script_files']:
    f = row['file']
    group = '正文' if f.startswith('scenario') else '通关信件' if f.startswith('lv_') else '回想' if f.startswith('replay_') else '启动' if f == 'startup.sc' else '结局副本'
    g = groups.setdefault(group, Counter())
    g['files'] += 1
    g['bytes'] += row['bytes']
    g['message'] += row['commands'].get('.message', 0)
    g['select'] += row['commands'].get('.select', 0)
version = {k: importlib.metadata.version(k) for k in ['pycryptodome', 'capstone', 'pefile', 'unicorn']}
table = '\n'.join((f"| {g} | {v['files']} | {v['message']} | {v['select']} |" for g, v in groups.items()))
script_counts = '\n'.join((f"| `{r['file']}` | {r['commands'].get('.message', 0)} | {r['commands'].get('.select', 0)} |" for r in a['script_files'] if r['file'].startswith('scenario')))
debug = '\n'.join((f"- `{r['file']}:{r['line']}`，ID `{r['id']}`：{r['body'].replace(chr(92) + 'n', ' / ')}" for r in a['debug_exclusions']))
selected = {}
source_map = json.loads((ROOT / 'source_map.json').read_text(encoding='utf8'))
for ch in ['…', '―', '“', '”', '｢', '♪', '-']:
    for r in source_map:
        body = r.get('speaker', '') + r['body']
        if ch in body:
            selected[ch] = dict(file=r['file'], line=r['line'], output_line=r['output_line'], body=body)
            break
print('special source samples', json.dumps(selected, ensure_ascii=False, indent=2))
(ROOT / 'archive_coverage.json').write_text(json.dumps(dict(extents=extents, groups=groups, hashes=hashes, versions=version), ensure_ascii=False, indent=2), encoding='utf8')
report = f"""---\n作品: "[PC-JP]Riddle Garden"\n平台: PC\n引擎: 原版 RiddleGarden.exe 自定义 Win32 脚本引擎\n主角: コレット\n行数: {a['rows']}\n日期: 2026-11-13\n---\n\n# [PC-JP]Riddle Garden 解析报告\n\n已完成原版日文脚本的完整提取，最终文本 **{a['rows']:,}{_ptp_config.value('input_a55edeedd6')}{hashes['RiddleGarden.exe']}`。\n- `scr.dat` SHA256：`{hashes['scr.dat']}{_ptp_config.value('text_data_52b8d0c611')}{table}\n\n| 正文脚本 | 原始消息 | 选项命令 |\n|---|---:|---:|\n{script_counts}{_ptp_config.value('text_data_61d5f07f4c')}{debug}{_ptp_config.value('text_data_f064a908c9')}{a['bytes']:,} 字节。\n- SHA256：`{a['sha256']}{_ptp_config.value('text_data_68cb5932cd')}{platform.python_version()}；PyCryptodome {version['pycryptodome']}；Capstone {version['capstone']}；pefile {version['pefile']}；Unicorn {version['unicorn']}{_ptp_config.value('input_20b934af31')}"""
target = WORKSPACE / '解析报告' / '[PC-JP]Riddle Garden_解析报告.md'
target.write_text(report, encoding='utf-8-sig', newline='\n')
print('report written', target)
