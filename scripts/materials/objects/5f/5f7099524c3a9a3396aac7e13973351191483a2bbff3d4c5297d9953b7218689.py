"""Rebuild Flower & Snow Atmosphere files from an original game dump."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'vendor'))
from cpk import CPK, TYPE_SIZE, UTF, utf_decrypt
TITLE_ID = '01001B900C0E2000'
BLOCK_SIZE = 8 * 1024 * 1024
ARCHIVES = ('GAME_01.cpk', 'GAME_02.cpk', 'SYSTEM.cpk')
MOD_NAME = 'ChineseFix_v0.2.6'

def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(BLOCK_SIZE), b''):
            digest.update(block)
    return digest.hexdigest()

def patch_utf(encoded, updates):
    encrypted = not encoded.startswith(b'@UTF')
    raw = bytearray(utf_decrypt(encoded) if encrypted else encoded)
    table = UTF(raw)
    columns = {}
    row_offset = 0
    column_offset = 32
    for column in table.columns:
        storage = column['storage']
        value_type = column['type']
        name = column['name']
        size = TYPE_SIZE[value_type]
        column_offset += 5
        if storage == 48:
            columns[name] = (value_type, column_offset, None)
            column_offset += size
        elif storage == 80:
            columns[name] = (value_type, table.rows_off + row_offset, table.row_len)
            row_offset += size
    assert row_offset == table.row_len
    for index, fields in updates.items():
        for name, value in fields.items():
            value_type, start, stride = columns[name]
            if stride is None:
                assert len(updates) == 1 or all((row.get(name) == value for row in updates.values()))
            size = TYPE_SIZE[value_type]
            raw[start + (stride or 0) * index:start + (stride or 0) * index + size] = value.to_bytes(size, 'big')
    result = bytes(raw)
    check = UTF(result)
    for index, fields in updates.items():
        assert all((check.rows[index][name] == value for name, value in fields.items()))
    return utf_decrypt(result) if encrypted else result

def copy_region(source, destination, start, size):
    source.seek(start)
    while size:
        chunk = source.read(min(BLOCK_SIZE, size))
        assert chunk
        destination.write(chunk)
        size -= len(chunk)

def repack(source_path, target_path, replacements):
    source_path = Path(source_path)
    target_path = Path(target_path)
    assert not target_path.exists(), target_path
    archive = CPK(str(source_path))
    try:
        header = archive.hdr
        assert header['CpkMode'] in (1, 3) and header['Align'] == 2048
        assert len(archive.entries) == len(archive.toc.rows) == header['Files']
        entries_by_name = {entry['name']: entry for entry in archive.entries}
        assert set(replacements) <= set(entries_by_name)
        toc_offset = header['TocOffset']
        content_offset = header['ContentOffset']
        prefix = bytearray(archive._read(0, content_offset))
        header_length = struct.unpack_from('<Q', prefix, 8)[0]
        toc_length = struct.unpack_from('<Q', prefix, toc_offset + 8)[0]
        assert toc_length + 16 == header['TocSize']
        assert toc_offset + 16 + toc_length <= content_offset
        cursor = content_offset
        updates = {}
        total_plain = total_packed = 0
        ordered = sorted(enumerate(archive.entries), key=lambda item: item[1]['offset'])
        for index, entry in ordered:
            replacement = replacements.get(entry['name'])
            size = Path(replacement).stat().st_size if replacement is not None else entry['FileSize']
            plain_size = size if replacement is not None else entry['ExtractSize']
            updates[index] = {'FileOffset': cursor - toc_offset, 'FileSize': size, 'ExtractSize': plain_size}
            cursor += (size + header['Align'] - 1) // header['Align'] * header['Align']
            total_plain += plain_size
            total_packed += size
        original_plain = sum((entry['ExtractSize'] for entry in archive.entries))
        duplicated_counters = header['EnabledPackedSize'] == 2 * original_plain
        header_updates = {'ContentSize': cursor - content_offset, 'EtocOffset': cursor, 'EnabledPackedSize': total_plain * (2 if duplicated_counters else 1), 'EnabledDataSize': total_packed + (total_plain if duplicated_counters else 0)}
        prefix[16:16 + header_length] = patch_utf(bytes(prefix[16:16 + header_length]), {0: header_updates})
        prefix[toc_offset + 16:toc_offset + 16 + toc_length] = patch_utf(bytes(prefix[toc_offset + 16:toc_offset + 16 + toc_length]), updates)
        with target_path.open('xb') as output:
            output.write(prefix)
            for index, entry in ordered:
                update = updates[index]
                assert output.tell() == toc_offset + update['FileOffset']
                size = update['FileSize']
                replacement = replacements.get(entry['name'])
                if replacement is None:
                    copy_region(archive.f, output, entry['offset'], size)
                else:
                    with Path(replacement).open('rb') as source:
                        copy_region(source, output, 0, size)
                output.write(b'\x00' * (-size % header['Align']))
            assert output.tell() == cursor
            copy_region(archive.f, output, header['EtocOffset'], source_path.stat().st_size - header['EtocOffset'])
    finally:
        archive.f.close()

def verify_repack(source_path, target_path, replacements):
    original = CPK(str(source_path))
    rebuilt = CPK(str(target_path))
    try:
        old_header = original.hdr
        new_header = rebuilt.hdr
        assert old_header['CpkMode'] in (1, 3) and old_header['Align'] == 2048
        assert new_header['CpkMode'] == old_header['CpkMode'] and new_header['Align'] == old_header['Align']
        assert len(original.entries) == len(original.toc.rows) == old_header['Files']
        assert len(rebuilt.entries) == len(rebuilt.toc.rows) == new_header['Files']
        assert [entry['name'] for entry in original.entries] == [entry['name'] for entry in rebuilt.entries]
        assert new_header['EtocOffset'] == new_header['ContentOffset'] + new_header['ContentSize']
        for entry in rebuilt.entries:
            assert entry['offset'] % new_header['Align'] == 0
            assert entry['offset'] + entry['FileSize'] <= new_header['EtocOffset']
        for entry in original.entries:
            replacement = replacements.get(entry['name'])
            result = next((row for row in rebuilt.entries if row['name'] == entry['name']))
            if replacement is None:
                assert (entry['FileSize'], entry['ExtractSize']) == (result['FileSize'], result['ExtractSize'])
            else:
                assert result['FileSize'] == result['ExtractSize'] == Path(replacement).stat().st_size
                with Path(replacement).open('rb') as expected:
                    rebuilt.f.seek(result['offset'])
                    while True:
                        block = expected.read(BLOCK_SIZE)
                        if not block:
                            break
                        assert rebuilt.f.read(len(block)) == block
        return sha256_file(target_path)
    finally:
        original.f.close()
        rebuilt.f.close()

def load_manifest(root):
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    assert manifest['title_id'] == TITLE_ID
    assert set(manifest['source_sha256']) == set(ARCHIVES)
    assert set(manifest['output_sha256']) == set(ARCHIVES)
    return manifest

def apply_patch(contents, output, root, target):
    if target == 'eden':
        target = 'emulator'
    contents = Path(contents).resolve()
    output = Path(output).resolve()
    manifest = load_manifest(root)
    assert contents.is_dir(), f'找不到原版 CONTENTS 目录：{contents}'
    missing = [name for name in ARCHIVES if not (contents / name).is_file()]
    if missing:
        raise ValueError(f"{contents} 不是原版游戏 RomFS 提取目录，缺少：{', '.join(missing)}。请提供自有日文版 1.0.0 游戏 RomFS 中的原始 CPK；不要选 atmosphere\\contents\\{TITLE_ID}\\romfs\\CONTENTS 补丁覆盖目录。")
    assert not output.exists(), f'输出目录已存在，请先移走或改名：{output}'
    for name in ARCHIVES:
        source = contents / name
        actual = sha256_file(source)
        assert actual == manifest['source_sha256'][name], f'{name} 不是此补丁对应的日文版 1.0.0 原文件：{actual}'
    for relative, proof in manifest['delta_members'].items():
        path = root / 'delta' / relative
        assert path.is_file() and path.stat().st_size == proof['bytes'], f'增量文件缺失或大小错误：{relative}'
        assert sha256_file(path) == proof['sha256'], f'增量文件校验失败：{relative}'
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='mouju_zh_026_', dir=output.parent))
    try:
        atmosphere_contents = staging / 'atmosphere' / 'contents' / TITLE_ID / 'romfs' / 'CONTENTS'
        emulator_mod = staging / 'emulator' / MOD_NAME
        if target in ('atmosphere', 'both'):
            atmosphere_contents.mkdir(parents=True)
        if target in ('emulator', 'both'):
            emulator_mod_romfs = emulator_mod / 'romfs' / 'CONTENTS'
            emulator_mod_romfs.mkdir(parents=True)
        for name in ARCHIVES:
            replacements = {}
            prefix = name + '/'
            for relative in manifest['delta_members']:
                if relative.startswith(prefix):
                    member = relative[len(prefix):]
                    replacements[member] = root / 'delta' / relative
            if target in ('atmosphere', 'both'):
                rebuilt = atmosphere_contents / name
            else:
                rebuilt = emulator_mod_romfs / name
            repack(contents / name, rebuilt, replacements)
            actual = verify_repack(contents / name, rebuilt, replacements)
            assert actual == manifest['output_sha256'][name], f'{name} 重建结果哈希不符：{actual}'
            if target == 'both':
                shutil.copyfile(rebuilt, emulator_mod_romfs / name)
        ips_relative = manifest['ips_path']
        ips_source = root / 'atmosphere' / Path(ips_relative)
        assert sha256_file(ips_source) == manifest['ips_sha256']
        if target in ('atmosphere', 'both'):
            ips_target = staging / 'atmosphere' / Path(ips_relative)
            ips_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ips_source, ips_target)
        if target in ('emulator', 'both'):
            emulator_exefs = emulator_mod / 'exefs'
            emulator_exefs.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ips_source, emulator_exefs / Path(ips_relative).name)
        os.replace(staging, output)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    print(f'补丁文件已生成：{output}')
    if target in ('atmosphere', 'both'):
        print('将输出目录中的 atmosphere 文件夹复制到 SD 卡根目录。')
    if target in ('emulator', 'both'):
        print(f'将输出目录中的 emulator\\{MOD_NAME} 文件夹复制到模拟器 mods\\{TITLE_ID}\\ 下。')

def clean_path(value):
    return Path(os.path.expandvars(os.path.expanduser(value.strip().strip('"')))).resolve()

def emulator_destination():
    print('路径示例：Eden/Yuzu/Suyu 为 %APPDATA%\\<模拟器>\\load\\' + TITLE_ID)
    print('         Ryujinx 常见为 %APPDATA%\\Ryujinx\\mods\\contents\\' + TITLE_ID)
    destination = clean_path(input(f'请输入模拟器的本作 Mod 目录（标题 ID 目录；安装器会在其中创建 {MOD_NAME}）：\n> '))
    if destination.name.casefold() != TITLE_ID.casefold():
        raise ValueError(f'路径最后一级必须是标题 ID {TITLE_ID}，以免装错游戏。')
    if not destination.exists():
        if not destination.parent.is_dir():
            raise FileNotFoundError(f'目标的上级目录不存在：{destination.parent}')
        confirm = input(f'目录不存在，是否创建 {destination}？[y/N] ').strip().lower()
        if confirm not in ('y', 'yes'):
            raise RuntimeError('已取消安装。')
        destination.mkdir()
    if not destination.is_dir():
        raise NotADirectoryError(destination)
    return destination

def install_generated(output, destination, target):
    output = Path(output).resolve()
    destination = Path(destination).resolve()
    if target == 'emulator':
        source = output / 'emulator' / MOD_NAME
        target_path = destination / MOD_NAME
        assert source.is_dir(), source
        if target_path.exists():
            raise FileExistsError(f'目标 Mod 已存在，请先在模拟器中备份/移走旧版再安装：{target_path}')
        try:
            shutil.copytree(source, target_path)
        except BaseException:
            if target_path.exists() and target_path.parent == destination:
                shutil.rmtree(target_path)
            raise
        expected = {path.relative_to(source).as_posix(): sha256_file(path) for path in source.rglob('*') if path.is_file()}
        actual = {path.relative_to(target_path).as_posix(): sha256_file(path) for path in target_path.rglob('*') if path.is_file()}
        if actual != expected:
            shutil.rmtree(target_path)
            raise IOError('模拟器 Mod 文件复制后校验失败。')
        print(f'模拟器 Mod 已安装：{target_path}')
        return
    if target != 'atmosphere':
        raise ValueError(f'不支持直接安装的目标：{target}')
    source_root = output / 'atmosphere'
    assert source_root.is_dir(), source_root
    planned = [(path, destination / path.relative_to(source_root)) for path in source_root.rglob('*') if path.is_file()]
    conflicts = [str(target_path) for _, target_path in planned if target_path.exists()]
    if conflicts:
        raise FileExistsError('SD 卡已有同路径文件，请先备份/移走旧补丁：\n' + '\n'.join(conflicts))
    created = []
    try:
        for source, target_path in planned:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target_path)
            created.append(target_path)
            if sha256_file(source) != sha256_file(target_path):
                raise IOError(f'复制校验失败：{target_path}')
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    print(f'Atmosphere 补丁已安装到 SD 卡：{destination}')

def interactive_install(contents=None):
    if contents is None:
        contents = clean_path(input('请输入自有日文版 1.0.0 游戏 RomFS 提取出的原版 CONTENTS 文件夹路径。\n此目录必须含原始 GAME_01.cpk、GAME_02.cpk、SYSTEM.cpk；不是 SD 卡 atmosphere\\contents 下的补丁目录。\n> '))
    else:
        contents = clean_path(str(contents))
    if not contents.is_dir():
        raise NotADirectoryError(f'找不到 CONTENTS 文件夹：{contents}')
    print('安装目标：')
    print('  1. Switch 大气层 SD 卡')
    print('  2. 模拟器 Mod 目录')
    choice = input('请输入 1 或 2：').strip()
    if choice == '1':
        destination = clean_path(input(_ptp_config.value('input_7e7fae9d50')))
        if not destination.is_dir():
            raise NotADirectoryError(f'atmosphere 目录不存在：{destination}')
        target = 'atmosphere'
    elif choice == '2':
        destination = emulator_destination()
        target = 'emulator'
    else:
        raise ValueError('安装目标无效，请输入 1 或 2。')
    with tempfile.TemporaryDirectory(prefix='mouju_zh_install_') as temporary:
        generated = Path(temporary) / 'generated'
        apply_patch(contents, generated, ROOT, target)
        install_generated(generated, destination, target)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contents', help='自有日文版 1.0.0 游戏 RomFS 提取出的原始 CONTENTS 目录（含三个 CPK）')
    parser.add_argument('--output', help='只生成安装目录，不直接写入 SD 卡或模拟器')
    parser.add_argument('--target', choices=('atmosphere', 'emulator', 'eden', 'both'), default='both', help='配合 --output 生成 Atmosphere、通用模拟器 Mod 或两种目录结构')
    args = parser.parse_args()
    if args.output:
        if not args.contents:
            parser.error('--output 模式必须同时指定 --contents')
        apply_patch(args.contents, args.output, ROOT, args.target)
    else:
        interactive_install(args.contents)
if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'安装中止：{error}', file=sys.stderr)
        raise SystemExit(1) from None
