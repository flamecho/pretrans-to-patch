"""Garnet Cradle PSP UF: inspect or rerasterize explicitly selected native cells."""
import argparse
import hashlib
import json
from pathlib import Path
from uf_font import Font, palette_from_pair, bake

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_uf', type=Path)
    parser.add_argument('--chars', required=True)
    parser.add_argument('--output-dir', required=True, type=Path, help='New directory')
    parser.add_argument('--palette-pair', help='8 native bytes as hex, independently read from the active palette constructor')
    parser.add_argument('--replacement-font', type=Path)
    parser.add_argument('--size', type=float, default=16)
    parser.add_argument('--baseline', type=float, default=22)
    parser.add_argument('--outline', type=float, default=1.25)
    args = parser.parse_args()
    if args.output_dir.exists():
        parser.error('output-dir must not exist')
    if args.replacement_font and not args.palette_pair:
        parser.error('replacement requires the independently verified palette pair')
    if not 0 < args.size <= 64 or not 0 <= args.outline <= 8 or not -32 <= args.baseline <= 64:
        parser.error('unreasonable raster geometry')
    palette = palette_from_pair(bytes.fromhex(args.palette_pair)) if args.palette_pair else None
    raw = args.source_uf.read_bytes()
    font = Font(raw)
    samples = []
    replacements = {}
    for char in dict.fromkeys(args.chars):
        samples.append({'character': char, **font.fingerprint(char)})
        if args.replacement_font:
            index = font.index(char)
            width, height, _, _ = font.record(index)
            replacements[char] = bake(char, args.replacement_font, width, height, palette,
                                      size=args.size, baseline=args.baseline, outline=args.outline)
    changed = font.replace_sample(replacements) if replacements else None
    if changed is not None:
        reopened = Font(changed)
        if reopened.mapping != font.mapping or len(changed) != len(raw):
            raise ValueError('UF structure changed')
    args.output_dir.mkdir(parents=True)
    if palette:
        for ordinal, char in enumerate(dict.fromkeys(args.chars)):
            font.image(char, palette).save(args.output_dir / f'original-{ordinal:03d}.png')
            if changed is not None:
                reopened.image(char, palette).save(args.output_dir / f'replacement-{ordinal:03d}.png')
    if changed is not None:
        (args.output_dir / 'changed.uf').write_bytes(changed)
    report = {'source_sha256': hashlib.sha256(raw).hexdigest(), 'font_count': font.count,
              'changed_sha256': hashlib.sha256(changed).hexdigest() if changed is not None else None,
              'samples': samples, 'runtime_tested': False,
              'palette_status': 'caller supplied; independent native verification required' if palette else 'not supplied'}
    (args.output_dir / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

if __name__ == '__main__':
    main()
