# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""星の王子两分册：RAR RomFS 导出或 XCI＋官方更新，导出文本依赖。"""
import argparse
import collections
import json
import subprocess
from pathlib import Path

def listing(archive, sevenzip):
    result = subprocess.run([sevenzip, 'l', '-slt', '-sccUTF-8', str(archive)], capture_output=True, check=True)
    records, current = ([], None)
    for line in result.stdout.decode('utf-8').splitlines():
        if line.startswith('Path = '):
            if current is not None:
                records.append(current)
            current = {'Path': line[7:]}
        elif current is not None and ' = ' in line:
            key, value = line.split(' = ', 1)
            current[key] = value
    if current is not None:
        records.append(current)
    files = [r for r in records if r.get('Folder') == '-']
    if not files:
        raise ValueError('archive contains no listed files')
    return files

def unpack_list(archive, files, out, work, sevenzip):
    list_path = work / 'extract_list.txt'
    list_path.write_text('\n'.join((r['Path'] for r in files)) + '\n', encoding='utf-8', newline='\n')
    subprocess.run([sevenzip, 'x', '-sccUTF-8', '-scsUTF-8', '-y', '-bsp0', '-bb0', '-o' + str(out), str(archive), '@' + str(list_path)], check=True)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path, help='RomFS RAR, XCI, or directory of base/update RAR files')
    ap.add_argument('work', type=Path)
    ap.add_argument('--update', type=Path, help='matching update NSP for direct XCI input')
    ap.add_argument('--keyset', type=Path, default=Path.home() / '.switch/prod.keys')
    ap.add_argument('--sevenzip', default=__import__('os').environ.get('PRETRANS_PATH_0282BA9E3AC3', '7z'))
    args = ap.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    if args.archive.is_dir() or args.archive.suffix.lower() == '.xci':
        from _lib.hoshioji_romfs import dependencies
        packages = []
        manifests = []
        if args.archive.is_dir():
            packages.extend((p for p in args.archive.iterdir() if p.suffix.lower() in ('.xci', '.nsp')))
            for archive in sorted(args.archive.glob('*.rar')):
                files = listing(archive, args.sevenzip)
                selected = [r for r in files if Path(r['Path']).suffix.lower() in ('.xci', '.nsp')]
                manifests.append({'archive': archive.name, 'files': files})
                if selected:
                    unpack_list(archive, selected, args.work / 'packages', args.work, args.sevenzip)
                    packages.extend((args.work / 'packages' / r['Path'] for r in selected))
        else:
            packages.append(args.archive)
        if args.update:
            packages.append(args.update)
        xcis = [p for p in packages if p.suffix.lower() == '.xci']
        nsps = [p for p in packages if p.suffix.lower() == '.nsp']
        if len(xcis) != 1 or len(nsps) > 1:
            raise ValueError('expected one base XCI and at most one update NSP')
        (args.work / 'packages_manifest.json').write_text(json.dumps(manifests, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        result = dependencies(xcis[0], nsps[0] if nsps else None, args.work, args.keyset)
        print(json.dumps({k: v for k, v in result.items() if k != 'dependencies'}, ensure_ascii=False, indent=2))
        return
    files = listing(args.archive, args.sevenzip)
    selected = [r for r in files if Path(r['Path']).name.startswith(('static~', 'script.', 'script~', 'lua.')) or Path(r['Path']).name == 'boot.lua']
    (args.work / 'manifest.json').write_text(json.dumps(files, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'files': len(files), 'extensions': dict(collections.Counter((Path(r['Path']).suffix for r in files))), 'selected': [(r['Path'], int(r['Size'])) for r in selected]}, ensure_ascii=False, indent=1), flush=True)
    unpack_list(args.archive, selected, args.work / 'source', args.work, args.sevenzip)
if __name__ == '__main__':
    main()
