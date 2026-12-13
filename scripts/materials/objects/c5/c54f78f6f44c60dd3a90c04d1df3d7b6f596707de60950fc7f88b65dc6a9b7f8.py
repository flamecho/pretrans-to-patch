"""Package the GHP spacing revision from the verified v0.2.0 resources."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from copy import deepcopy
import argparse
import json
from pathlib import Path
import shutil
import zipfile
from build_ghp_repair import CPK, MARKER, PREFIX, TID, WORK, checkpoint, message_marker, repack, rewrite_script, sha
BASE = WORK / 'repair_v0.2.0'
OUT = WORK / 'repair_v0.2.1'
VERSION = '0.2.1'
EXEFS_PREFIX = 'atmosphere/exefs_patches/GHP_zh_021/'

def rebuild_story_layout(base, output, summary, package):
    read = lambda name: json.loads((base / name).read_text('utf-8'))
    proofs = read('script_proof.json')
    messages = read('messages.json')
    supplements = read('supplements.json')
    by_script = {}
    revised_scripts = set()
    for row in messages:
        file, field = (row['file'], row['source_field'])
        by_script.setdefault(file, []).append(row)
        marker = message_marker(file, True)
        if marker != MARKER:
            targets = proofs[file]['targets']
            assert targets[str(field)] == MARKER + row['text']
            targets[str(field)] = marker + row['text']
            revised_scripts.add(file)
    for row in supplements:
        if row['role'] != 'omitted_text':
            continue
        file, field = (row['file'], row['field'])
        targets = proofs[file]['targets']
        assert targets[str(field)] == row['translation']
        targets[str(field)] = message_marker(file, True) + row['translation']
        revised_scripts.add(file)
    (output / 'cpk').mkdir(exist_ok=True)
    artifacts = {}
    for name in ('STORY_01', 'STORY_02'):
        archive = name + '.CPK'
        previous_path = base / 'independent' / archive
        assert previous_path.read_bytes() == package.read(PREFIX + archive)
        previous = CPK(str(previous_path))
        modified = {}
        try:
            for entry in previous.entries:
                filename = entry['name']
                file = name + '/' + filename
                if file not in proofs:
                    continue
                template = proofs[file]
                if file not in revised_scripts:
                    patched = previous.raw(entry)
                    assert sha(patched) == template['output_sha256']
                else:
                    targets = {int(field): text for field, text in template['targets'].items()}
                    original = (WORK / 'scripts' / file).read_bytes()
                    assert sha(original) == template['source_sha256']
                    patched, proof, position = rewrite_script(original, targets, template['noops'])
                    for row in by_script.get(file, ()):
                        row['output_field'] = position(row['source_field'])
                    proofs[file] = dict(proof, source_sha256=template['source_sha256'], output_sha256=sha(patched), targets=targets, noops=template['noops'])
                modified[filename] = patched
        finally:
            previous.f.close()
        destination = output / 'cpk' / archive
        rebuilt = repack(WORK / 'resources' / archive, destination, modified)
        assert rebuilt['updated'] == summary['cpk'][archive]['updated']
        summary['cpk'][archive] = rebuilt
        artifacts[archive] = destination
    for name, value in (('messages.json', messages), ('script_proof.json', proofs)):
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    summary['fd_layout'] = {'fd_story_messages': sum((row['file'].startswith('STORY_02/') for row in messages)), 'supplemented_body_main': sum((row['role'] == 'omitted_text' and row['file'].startswith('STORY_01/') for row in supplements)), 'supplemented_body_fd': sum((row['role'] == 'omitted_text' and row['file'].startswith('STORY_02/') for row in supplements)), 'revised_scripts': len(revised_scripts)}
    return artifacts

def main():
    global OUT, VERSION, EXEFS_PREFIX
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=('0.2.1', '0.2.2', '0.2.3', '0.2.4', '0.2.5'), default=VERSION)
    args = parser.parse_args()
    VERSION = args.version
    OUT = WORK / ('repair_v' + VERSION)
    EXEFS_PREFIX = 'atmosphere/exefs_patches/GHP_zh_' + VERSION.replace('.', '') + '/'
    fd_layout = VERSION == '0.2.5'
    vertical = fd_layout or VERSION == '0.2.4'
    revision = '补齐本篇与FD漏加字距的剧情补译，仅FD每行加宽两个标准汉字步长' if fd_layout else '加大正文和回看行距；全屏叙事按实际排字高度留出段间空行，恢复旧记录时重算不足的高度' if vertical else '回看前置颜色控制码后消费内部标记并按原定宽度换行；保留缩宽、字距与姓名实心字' if VERSION == '0.2.3' else '最大行宽减三个中文字宽；姓名输入文字改统一深色实心填充；保留加宽字距' if VERSION == '0.2.2' else '扩大正文及回看字距；原生排字同步采用新间距'
    checkpoint(f'GHP v{VERSION}构建中：{revision}。尚未交付、未启动游戏。')
    source_dir = WORK / 'repair_v0.2.4' if fd_layout else BASE
    base = json.loads((source_dir / 'build_summary.json').read_text('utf-8'))
    verified = json.loads((source_dir / 'independent_verification.json').read_text('utf-8'))
    archive = Path(base['archive'])
    assert sha(archive.read_bytes()) == verified['archive_sha256'] == base['archive_sha256']
    assert verified['status'] == 'independent_readback_pass'
    assert len(verified['payloads']) == 4
    native = json.loads((OUT / 'native/build.json').read_text('utf-8'))
    ips = OUT / 'native' / (native['build_id'] + '.ips')
    assert sha(ips.read_bytes()) == native['ips_sha256']
    assert native['source_sha256'] == base['native']['source_sha256']
    for filename in ('adaptations.json', 'font_proof.json', 'legacy_game_table_records.json', 'messages.json', 'required_characters.json', 'script_proof.json', 'supplements.json', 'table_proof.json'):
        shutil.copy2(source_dir / filename, OUT / filename)
    (OUT / 'fonts').mkdir(exist_ok=True)
    for label in ('advfont', 'sysfont'):
        shutil.copy2(source_dir / 'fonts' / (label + '.ffu'), OUT / 'fonts' / (label + '.ffu'))
    summary = deepcopy(base)
    summary.update(version=VERSION, native=native, runtime_tested=False, revision=revision, based_on_archive_sha256=base['archive_sha256'], resource_payloads_unchanged=not fd_layout)
    for key in ('archive', 'archive_sha256', 'archive_bytes'):
        summary.pop(key, None)
    destination = OUT / f'Glass Heart Princess for Nintendo Switch_简体中文修复测试补丁_v{VERSION}.zip'
    assert not destination.exists(), destination
    with zipfile.ZipFile(archive) as previous:
        replacements = rebuild_story_layout(source_dir, OUT, summary, previous) if fd_layout else {}
    manifest = {}
    with zipfile.ZipFile(archive) as previous, zipfile.ZipFile(destination, 'x', zipfile.ZIP_DEFLATED) as package:
        assert previous.testzip() is None
        for filename in sorted(base['cpk']):
            name = PREFIX + filename
            payload = previous.read(name)
            assert sha(payload) == verified['payloads'][name] == base['cpk'][filename]['output_sha256']
            if filename in replacements:
                package.write(replacements[filename], name)
                manifest[name] = summary['cpk'][filename]['output_sha256']
            else:
                package.writestr(name, payload)
                manifest[name] = sha(payload)
        name = EXEFS_PREFIX + ips.name
        package.write(ips, name)
        manifest[name] = native['ips_sha256']
        package.writestr('校验报告.json', json.dumps(summary, ensure_ascii=False, indent=2))
        package.writestr('补译清单.json', previous.read('补译清单.json'))
        package.writestr('安装说明.txt', f"Glass Heart Princess for Nintendo Switch 简体中文修复测试补丁 v{VERSION}\n标题ID：{TID}。将 atmosphere 目录合并至SD卡根目录。\n移走旧版 GHP_zh_* ExeFS 补丁目录后安装 GHP_zh_{VERSION.replace('.', '')}{_ptp_config.value('text_data_3393a4c7f6')}" + ('加大正文与回看行距，全屏叙事按实际排字高度分隔段落并保留显式空行。\n' if vertical else '保留原行距。\n') + ('正文和回看最大行宽再减121逻辑单位，约三个当前中文步长。\n姓名输入界面的姓、名、提示和辅助文字改不透明深色实心填充。\n' if VERSION in ('0.2.2', '0.2.3', '0.2.4', '0.2.5') else '') + ('回看在#Color等前置控制码后也会消费~GH~标记，按缩窄后的最大宽度换行。\n原颜色控制码与输入缓冲保留，仅在临时副本中移除内部标记。\n' if VERSION in ('0.2.3', '0.2.4', '0.2.5') else '') + ('本篇与FD的补译剧情文字补齐字距；FD最大行宽增加两个标准汉字步长，本篇不变。\n' if fd_layout else '') + '尚未启动游戏或实机复测，runtime_tested:false。\n')
        package.writestr('霞鹜文楷_OFL.txt', previous.read('霞鹜文楷_OFL.txt'))
        package.writestr('SHA256SUMS.txt', ''.join((digest + '  ' + name + '\n' for name, digest in manifest.items())))
    summary.update(archive=str(destination), archive_sha256=sha(destination.read_bytes()), archive_bytes=destination.stat().st_size)
    (OUT / 'build_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: summary[key] for key in ('version', 'archive', 'archive_sha256', 'archive_bytes')}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
