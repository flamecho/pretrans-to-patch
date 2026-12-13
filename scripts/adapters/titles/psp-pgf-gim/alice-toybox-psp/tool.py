"""Alice Toybox PSP: native PGF glyph preview and indexed GIM read/replace."""
import argparse
import hashlib
import json
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--kind', choices=('pgf', 'gim'), required=True)
    parser.add_argument('--output-dir', type=Path, required=True, help='New directory')
    parser.add_argument('--chars', help='PGF sample characters')
    parser.add_argument('--indices', type=Path, help='GIM only: replacement index matrix JSON; palette/header stay unchanged')
    args = parser.parse_args()
    if args.output_dir.exists():
        parser.error('output-dir must not exist')
    digest = hashlib.sha256(args.source.read_bytes()).hexdigest()
    if args.kind == 'pgf':
        if not args.chars or args.indices:
            parser.error('PGF requires --chars and does not accept --indices')
        from pgf_native import PGF
        pgf = PGF(args.source)
        samples = []
        for char in args.chars:
            image, metrics = pgf.raster(char)
            samples.append((char, image, metrics))
        args.output_dir.mkdir(parents=True)
        rows = []
        for ordinal, (char, image, metrics) in enumerate(samples):
            filename = f'glyph-{ordinal:03d}.png' if image is not None else None
            if image is not None:
                image.save(args.output_dir / filename)
            rows.append({'character': char, 'metrics': metrics, 'bitmap': filename})
        result = {'revision': pgf.revision, 'version': pgf.version, 'font_name': pgf.font_name,
                  'glyph_count': pgf.ptr_len, 'samples': rows, 'mode': 'read-only'}
    else:
        if args.chars:
            parser.error('--chars is for PGF')
        from gim_native import GIM
        import numpy as np
        gim = GIM(args.source)
        changed = None
        if args.indices:
            values = json.loads(args.indices.read_text(encoding='utf-8-sig'))
            matrix = np.asarray(values)
            if matrix.shape != gim.indices.shape or not np.issubdtype(matrix.dtype, np.integer):
                parser.error('index matrix shape/type differs')
            if int(matrix.min()) < 0 or int(matrix.max()) >= gim.palette_count:
                parser.error('palette index outside native palette')
            changed = gim.encode_indices(matrix.astype(np.uint8))
        args.output_dir.mkdir(parents=True)
        gim.image.save(args.output_dir / 'original.png')
        (args.output_dir / 'indices.json').write_text(json.dumps(gim.indices.tolist())+'\n', encoding='utf-8')
        result = {'width': gim.width, 'height': gim.height, 'bpp': gim.bpp, 'swizzled': bool(gim.order),
                  'stride': gim.stride, 'palette_count': gim.palette_count, 'mode': 'read-only' if changed is None else 'index-only-copy'}
        if changed is not None:
            target = args.output_dir / 'changed.gim'
            target.write_bytes(changed)
            reopened = GIM(target)
            if not np.array_equal(reopened.indices, matrix):
                raise ValueError('Reopened indices differ')
            result['changed_sha256'] = hashlib.sha256(changed).hexdigest()
    result.update(source_sha256=digest, runtime_tested=False)
    (args.output_dir / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

if __name__ == '__main__':
    main()
