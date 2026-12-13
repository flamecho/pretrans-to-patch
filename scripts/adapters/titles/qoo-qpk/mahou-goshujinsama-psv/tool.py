"""PCSG00580: inspect/extract/repack QPI/QPK and conservatively update AKB capacities."""
import argparse
import hashlib
import json
from pathlib import Path
import qpk_codec
import mahou_akb

def script_map(folder):
    files = list(folder.glob('*.bin'))
    if any(not p.stem.isdecimal() for p in files):
        raise ValueError('KS members must use numeric .bin basenames')
    result = {}
    for p in files:
        number = int(p.stem)
        if number == 1:
            continue
        if number in result:
            raise ValueError('Duplicate numeric KS member identity')
        result[number] = p.read_bytes()
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='mode', required=True)
    for mode in ('qpk-list', 'qpk-extract', 'qpk-repack'):
        sub = subs.add_parser(mode)
        sub.add_argument('index', type=Path)
        sub.add_argument('data', type=Path)
        sub.add_argument('--output-dir', type=Path, required=True)
        if mode == 'qpk-repack':
            sub.add_argument('--replacements', type=Path, required=True, help='Numeric .bin names in a separate directory')
    sub = subs.add_parser('akb-rebuild')
    sub.add_argument('source_akb', type=Path)
    sub.add_argument('--original-script-dir', type=Path, required=True)
    sub.add_argument('--patched-script-dir', type=Path, required=True)
    sub.add_argument('--named-index', type=Path, required=True, help='Reviewed resource-name/QPI-member map JSON')
    sub.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        parser.error('output-dir must not exist')
    if args.mode == 'akb-rebuild':
        original = script_map(args.original_script_dir)
        patched = script_map(args.patched_script_dir)
        names = json.loads(args.named_index.read_text(encoding='utf-8-sig'))
        raw = args.source_akb.read_bytes()
        output, report = mahou_akb.rebuild_akb(raw, patched, original, names)
        report['independent_check'] = mahou_akb.verify_akb(raw, output, patched, original, names)
        args.output_dir.mkdir(parents=True)
        (args.output_dir / 'changed.akb').write_bytes(output)
    else:
        index, data = args.index.read_bytes(), args.data.read_bytes()
        entries = qpk_codec.parse(index, data)
        report = {'index_sha256': hashlib.sha256(index).hexdigest(), 'data_sha256': hashlib.sha256(data).hexdigest(),
                  'entries': [{k: v for k, v in e.items() if k not in ('raw', 'stored')} for e in entries]}
        replacements = {}
        if args.mode == 'qpk-repack':
            for p in args.replacements.glob('*.bin'):
                if not p.stem.isdecimal() or int(p.stem) in replacements:
                    raise ValueError('Replacement members require unique numeric identities')
                replacements[int(p.stem)] = p.read_bytes()
            rebuilt_index, rebuilt_data, report['changes'] = qpk_codec.build(index, data, replacements)
        args.output_dir.mkdir(parents=True)
        if args.mode == 'qpk-extract':
            for e in entries:
                if e['live']:
                    (args.output_dir / f"{e['index']:04d}.bin").write_bytes(e['raw'])
        elif args.mode == 'qpk-repack':
            (args.output_dir / 'changed.QPI').write_bytes(rebuilt_index)
            (args.output_dir / 'changed.QPK').write_bytes(rebuilt_data)
        report['runtime_tested'] = False
    (args.output_dir / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

if __name__ == '__main__':
    main()
