# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Select the text-bearing Unity bundles needed by kenka_doublepack_extract.py.

Uses 7-Zip and does not copy audio/video/character images. Input is the
provided RAR containing decrypted romfs. The game archive is left untouched.
"""
import argparse
import json
import pathlib
import subprocess

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', required=True, type=pathlib.Path)
    p.add_argument('--out', required=True, type=pathlib.Path)
    p.add_argument('--sevenzip', default=__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z'))
    p.add_argument('--password')
    p.add_argument('--list-only', action='store_true', help='check and save selection without extraction')
    a = p.parse_args()
    pwd = ['-p' + a.password] if a.password else []
    r = subprocess.run([a.sevenzip, 'l', '-slt', '-sccUTF-8', *pwd, '--', str(a.archive.resolve())], capture_output=True, check=True)
    selected = []
    totals = 0
    for block in r.stdout.decode('utf-8').replace('\r\n', '\n').split('\n\n'):
        d = dict((line.split(' = ', 1) for line in block.splitlines() if ' = ' in line))
        if d.get('Folder') != '-':
            continue
        totals += 1
        name = d['Path'].replace('\\', '/').rsplit('/', 1)[-1]
        if name.startswith(('scenario_assets_', 'json_assets_')) or name in ('resources.assets', 'scenes_scenes_scene_nameinput.bundle'):
            path = pathlib.PureWindowsPath(d['Path'])
            assert not path.is_absolute() and '..' not in path.parts, str(path)
            selected.append(d)
    assert selected and any((d['Path'].endswith('resources.assets') for d in selected))
    a.out.mkdir(parents=True, exist_ok=True)
    selection = a.out / 'text-members.txt'
    selection.write_text('\n'.join((d['Path'] for d in selected)) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'archive_files': totals, 'selected_files': len(selected), 'selected_bytes': sum((int(d['Size']) for d in selected))}, ensure_ascii=False), flush=True)
    if a.list_only:
        return
    with (a.out / 'unpack.log').open('wb') as log:
        r = subprocess.run([a.sevenzip, 'x', '-y', '-spd', '-sccUTF-8', '-scsUTF-8', '-bsp0', *pwd, '-o' + str(a.out.resolve()), str(a.archive.resolve()), '@' + str(selection.resolve())], stdout=log, stderr=subprocess.STDOUT)
    if r.returncode:
        raise RuntimeError(f"7-Zip exit {r.returncode}; see {a.out / 'unpack.log'}")
    missing = [d['Path'] for d in selected if not a.out.joinpath(*pathlib.PureWindowsPath(d['Path']).parts).is_file()]
    assert not missing, missing[:5]
    print('Selected members extracted and checked.')
if __name__ == '__main__':
    main()
