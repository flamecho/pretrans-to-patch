raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from production_common import *
import cpk_stream_repack
source = ROOT / 'inputs/current_SYSTEM.cpk'
target = BUILD / 'SYSTEM.cpk'
replacements = {f'font/{n}': BUILD / 'font' / n for n in ('advfont.ffu', 'sysfont.ffu')}
if target.exists():
    report = cpk_stream_repack.verify(source, target, replacements)
else:
    report = cpk_stream_repack.repack(source, target, replacements)
assert report['members'] == 28 and report['updated'] == 2 and (report['unchanged_packed_members'] == 26)
save_json(BUILD / 'cpk_repack_report.json', report)
record('SYSTEM.cpk已重建并回读：28个成员中只替换两套字库，其他26个成员的压缩原始数据逐字节保持；STORY仍使用当前成品原文件。')
