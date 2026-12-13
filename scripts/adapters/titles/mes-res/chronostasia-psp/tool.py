"""Read Chronostasia PSP MES/RES containers and native MES command records."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from chronostasia_format import read_mes_archive, read_res_archive, read_cached_archive_index, parse_mes

def inspect(blob, kind):
    if kind == 'script':
        parsed = parse_mes(blob)
        commands = []
        for command in parsed.pop('commands'):
            row = asdict(command)
            row['raw'] = row['raw'].hex()
            row['text_status'] = 'operand candidate; display opcode/context still required'
            commands.append(row)
        return dict(parsed, commands=commands)
    if kind == 'mes-archive':
        return {'entries': [{'name': n, 'offset': o, 'size': s} for n, o, s in read_mes_archive(blob)]}
    if kind == 'res-archive':
        return {'entries': [{'name': n, 'offset': o, 'size': s, 'index_offset': i} for n, o, s, i in read_res_archive(blob)]}
    return {'entries': [{'name': n, 'offset': o, 'size': s} for n, o, s in read_cached_archive_index(blob)]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--kind', choices=('script', 'mes-archive', 'res-archive', 'cached-index'), required=True)
    parser.add_argument('--output', type=Path, required=True, help='New JSON file')
    parser.add_argument('--extract-dir', type=Path, help='New directory; only MES/RES archive modes')
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve() == args.source.resolve():
        parser.error('output must be a new file distinct from the source')
    if args.extract_dir and (args.kind not in ('mes-archive', 'res-archive') or args.extract_dir.exists()):
        parser.error('extract-dir must be a new directory for an archive')
    blob = args.source.read_bytes()
    result = inspect(blob, args.kind)
    result.update(source_sha256=hashlib.sha256(blob).hexdigest(), source_bytes=len(blob), runtime_tested=False)
    if args.extract_dir:
        args.extract_dir.mkdir(parents=True)
        for index, entry in enumerate(result['entries']):
            name = f'{index:05d}.bin'
            (args.extract_dir / name).write_bytes(blob[entry['offset']:entry['offset'] + entry['size']])
            entry['export'] = name
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

if __name__ == '__main__':
    main()
