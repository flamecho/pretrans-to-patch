"""Retain provenance, validate installer member identities, and write the report."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import platform
import re
import shutil
ROOT = Path(_ptp_config.value('input_e82367dd41'))
WORK = ROOT / _ptp_config.value('input_f6cced18e2')
TITLE = '[JP]神様(仮) 学園騒乱編'
EV = ROOT / '解析报告/证据' / TITLE
TOOLS = ROOT / 'tools/kamisama_gakuen_20261211'
SKILL = Path(_ptp_config.value('input_18cb953245'))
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
    s, v = (load('stats.json'), load('verification.json'))
    assert v['passed'] and s['output_sha256'] == v['reading_sha256'] == digest(Path(s['output']))
    assert 'OK' in (EV / 'taskforce_tests.log').read_text(encoding='utf8')
    assert 'Skill is valid!' in (EV / 'skill_validate.log').read_text(encoding='utf8')
    integrity = []
    for version, listing in [('install_base', 'base_install_listing.txt'), ('install_update11', 'update_install_listing.txt')]:
        text = (WORK / listing).read_text(encoding='utf-8-sig')
        rows = re.findall('^\\s*- "(app\\\\[^"\\r\\n]+)".*SHA-1 ([0-9a-f]{40})', text, re.M)
        assert rows
        for relative, expected in rows:
            path = WORK / version / Path(*relative.split('\\'))
            actual = digest(path, 'sha1')
            assert actual == expected, path
            integrity.append(dict(selector=f'{version}/{relative}', bytes=path.stat().st_size, expected_sha1=expected, actual_sha1=actual, matched=True))
    save('installer_integrity.json', integrity)
    source_rows = '\n'.join((f"| {Path(x['path']).name} | {x['bytes']:,} | `{x['sha256']}` |" for x in load('source_identity.json')))
    table = '\n'.join((f"| {f['member']} | {f['included_messages']:,} | {f['output_start']:,}–{f['output_end']:,} |" for f in s['files'] if f['included_messages']))
    inventory = load('carrier_inventory.json')
    carriers = '\n'.join((f"| {r['carrier']} | {r['members']:,} | " + ', '.join((f"{k or '无扩展'}×{n}" for k, n in r['extensions'].items())) + ' |' for r in inventory))
    quoted = load('quoted_command_fields.json')
    field_audit = collections.Counter()
    for row in quoted:
        for field in row['fields']:
            if not field:
                role = 'empty_argument'
            elif re.search('[\\\\/]|\\.(png|ogg|wav|mpg|ogv)$', field, re.I):
                role = 'media_path'
            elif re.match('(?i)(scene(title)?|addscenedata|addgallerydata)\\b', row['statement']):
                role = 'scene_or_gallery_metadata'
            elif re.match('(?i)calendar\\b', row['statement']):
                role = 'calendar_interface_label'
            else:
                raise ValueError(('Unclassified quoted argument', row))
            field_audit[role] += 1
    save('command_field_audit.json', dict(statements=len(quoted), fields=dict(field_audit), unclassified=0, scope='reading extraction; metadata and interface labels excluded'))
    outer_audit = []
    outer = WORK / 'outer' / TITLE
    for path in outer.rglob('*'):
        if not path.is_file() or path.suffix.lower() not in {'.txt'}:
            continue
        data = path.read_bytes()
        outer_audit.append(dict(member=str(path.relative_to(outer)), bytes=len(data), sha256=digest(path), role='update_readme' if '补丁' in str(path.parent) else 'installation_or_strategy_guide'))
    save('outer_text_audit.json', outer_audit)
    retained = EV / 'retained_work_evidence'
    retained.mkdir()
    for path in WORK.iterdir():
        if path.is_file():
            shutil.copyfile(path, retained / path.name)
    shutil.copyfile(WORK / 'independent_garbro/independent_manifest.json', retained / 'independent_manifest.json')
    snapshot = EV / 'parser_snapshot'
    snapshot.mkdir()
    snapshots = []
    files = list(TOOLS.glob('*.py')) + [TOOLS / 'independent_unpack.ps1', SKILL / 'scripts/extraction/_lib/taskforce_text.py', SKILL / 'scripts/extraction/test_taskforce_text.py', SKILL / 'references/extraction/engines/taskforce2.md', SKILL / 'references/extraction/archives.md', SKILL / 'references/verification.md']
    for path in files:
        target = snapshot / path.name
        shutil.copyfile(path, target)
        snapshots.append(dict(source=str(path), snapshot=str(target), sha256=digest(target)))
    save('parser_identity.json', snapshots)
    garbro = ROOT / 'tools/garbro/garbro_exe'
    save('tool_versions.json', dict(python=platform.python_version(), innoextract='1.9 / Inno Setup 5.4.2 Unicode', garbro=[dict(file=n, sha256=digest(garbro / n)) for n in ['GameRes.dll', 'ArcFormats.dll']], capstone='5.0.9 static disassembly', runtime_tested=False))
    choices = load('image_choices.json')
    assert {Path(f).suffix.lower() for row in choices for f in row['strings']} == {'.png'}
    metadata = sum((r.get('role') == 'scene_or_gallery_metadata' for r in load('excluded_metadata.json')))
    char_count = len(load('character_audit.json'))
    report = f'''---\n作品: "{TITLE}"\n版本: "本体1.0＋同包1.1更新"\n模式: "日文原文阅读提取；不翻译、不制作补丁"\n日期: "2026-12-11"\n行数: {s['rows']}{_ptp_config.value('input_ac4bd568c6')}{TITLE}.txt>)。\n- 文件名沿用原游戏包名，单个平铺 TXT；UTF-8 BOM，纯 LF。\n- 共 **{s['rows']:,} 行**：名札消息 **{s['kind_counts']['speaker_message']:,}** 条，旁白 **{s['kind_counts']['narration']:,}** 条。\n- 正文及显示姓名 **{s['characters']:,} 字符**，不计换行；文件 **{s['bytes']:,} 字节**。\n- SHA-256：`{s['output_sha256']}{_ptp_config.value('input_2a2e4cd760')}{TITLE}{_ptp_config.value('text_data_19a7504586')}{len(integrity)} 个本体／更新安装成员的实际 SHA-1 与各自安装清单全部一致，详见 `installer_integrity.json`。\n\n| 来源 | 字节 | SHA-256 |\n|---|---:|---|\n{source_rows}\n\n有效 `taskforce.xml` 指向 `system\\settings.xml`。从基础版 `System.bin` 读取\n`Settings.xml`，SHA-256 为 `{digest(EV / 'active_settings.xml')}{_ptp_config.value('text_data_c96be4d019')}{load('native_evidence.json')['exe_sha256']}{_ptp_config.value('text_data_be92d58cf9')}{s['speaker_keys']}{_ptp_config.value('text_data_f2802e92e2')}{s['physical_body_lines']:,} 条正文物理行按原生消息边界合并。移除 {s['removed_at_marks']:,} 个\n已证显示控制 `＠`，其中 {s['multiple_at_messages']}{_ptp_config.value('text_data_6322bdd233')}{table}\n\n22 个载入成员的 **{s['physical_lines']:,}{_ptp_config.value('text_data_c69135cf03')}{metadata}{_ptp_config.value('text_data_50cbbba8e7')}{carriers}{_ptp_config.value('text_data_057fbdfe1e')}{s['image_choice_statements']} 条图形选择相关语句，\n含 387 次 PNG 路径引用，按路径忽略大小写有 {s['choice_image_paths']}{_ptp_config.value('text_data_54eeb0a9c8')}{char_count}{_ptp_config.value('text_data_71ab4c4cf4')}{TITLE}{_ptp_config.value('input_cb7624211a')}'''
    with REPORT.open('x', encoding='utf8', newline='\n') as f:
        f.write(report)
    print(json.dumps(dict(report=str(REPORT), installer_hashes_verified=len(integrity), quoted_parameter_audit=dict(field_audit)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
