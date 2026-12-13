"""Write the task report from the final verified evidence; no game text regeneration."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import platform
import shutil
ROOT = Path(_ptp_config.value('input_e1ef9c287e'))
WORK = ROOT / _ptp_config.value('input_f0a7293347')
EVIDENCE = ROOT / '解析报告/证据/[JP]神様(仮) 路地裏繚乱編'
SKILL = Path(_ptp_config.value('input_63289485c6'))
TOOLS = ROOT / 'tools/kamisama_rojiura_20261211'
REPORT = ROOT / '解析报告/[JP]神様(仮) 路地裏繚乱編_提取报告.md'

def sha_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    s = json.loads((EVIDENCE / 'stats.json').read_text(encoding='utf8'))
    verification = json.loads((EVIDENCE / 'verification.json').read_text(encoding='utf8'))
    assert verification['passed'] and verification['reading_sha256'] == s['output_sha256']
    assert sha_file(Path(s['output'])) == s['output_sha256']
    identities = json.loads((EVIDENCE / 'source_identity.json').read_text(encoding='utf8'))
    manifest = json.loads((EVIDENCE / 'member_manifest.json').read_text(encoding='utf8'))
    table = []
    for f in s['files']:
        if f['messages']:
            table.append(f"| {f['member']} | {f['messages']:,} | {f['output_start']:,}–{f['output_end']:,} |")
    origin = []
    for item in identities:
        origin.append(f"| {Path(item['path']).name} | {item['bytes']:,} | `{item['sha256']}` |")
    carriers = []
    for item in manifest:
        carriers.append(f"| {item['selector']} | {len(item['members'])} | `{item['sha256']}` |")
    script_snapshot = EVIDENCE / 'parser_snapshot'
    script_snapshot.mkdir()
    snapshot = []
    for src in [TOOLS / 'dx4_read.py', TOOLS / 'extract.py', TOOLS / 'verify.py', TOOLS / 'independent_unpack.ps1', SKILL / 'scripts/extraction/_lib/taskforce_text.py', SKILL / 'scripts/extraction/test_taskforce_text.py', SKILL / 'references/extraction/engines/taskforce2.md']:
        dst = script_snapshot / src.name
        shutil.copyfile(src, dst)
        snapshot.append(dict(source=str(src), snapshot=str(dst), sha256=sha_file(dst)))
    (EVIDENCE / 'parser_identity.json').write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for f in ['GameRes.dll', 'ArcFormats.dll']:
        src = ROOT / 'tools/garbro/garbro_exe' / f
        snapshot.append(dict(source=str(src), sha256=sha_file(src)))
    tools = dict(python=platform.python_version(), innoextract='1.9 / Inno Setup 5.4.2 Unicode', seven_zip='26.05 x64 (source archive test retained)', garbro=snapshot[-2:], capstone='5.0.9, static disassembly only', pyyaml='6.0.4')
    (EVIDENCE / 'tool_versions.json').write_text(json.dumps(tools, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    content = f"""---\n作品: "[JP]神様(仮) 路地裏繚乱編"\n版本: "本体1.0＋同包1.1更新"\n模式: "原文阅读提取；不翻译、不制作补丁"\n行数: {s['rows']}{_ptp_config.value('input_d814abd877')}{s['rows']:,} 行**，其中姓名消息 **5,997** 条、旁白 **5,280** 条；正文和姓名合计 **{s['characters']:,} 字符**，不计行分隔符；文件 **{s['bytes']:,} 字节**。\n- 最终 SHA-256：`{s['output_sha256']}{_ptp_config.value('input_9474243ab0')}{chr(10).join(origin)}\n\n有效的 `taskforce.xml` 明确引用 `system\\settings2.xml`。从基础版 `System.bin`\n读取该成员，其 SHA-256 为 `{sha_file(EVIDENCE / 'active_settings.xml')}{_ptp_config.value('text_data_4728b73cb4')}{chr(10).join(carriers)}{_ptp_config.value('text_data_9d7a1541de')}{identities[-2]['sha256']}{_ptp_config.value('text_data_8448f4f087')}{chr(10).join(table)}{_ptp_config.value('input_04ed4cdcbc')}"""
    with REPORT.open('x', encoding='utf8', newline='\n') as f:
        f.write(content)
    print(REPORT)
if __name__ == '__main__':
    main()
