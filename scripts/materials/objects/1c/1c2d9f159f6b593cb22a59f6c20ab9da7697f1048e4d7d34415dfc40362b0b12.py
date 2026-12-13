"""Cut processed 1K atlas PNGs back to the original named RGBA game images."""
from pathlib import Path
import argparse
import json
from PIL import Image

def split_atlases(manifest_path, input_directory, output_directory, allow_partial=False):
    manifest_path = Path(manifest_path)
    input_directory = Path(input_directory)
    output_directory = Path(output_directory)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    original_directory = Path(manifest['original_handoff']) / '待P图片'
    if output_directory.exists():
        raise FileExistsError(f'Preserve existing output directory: {output_directory}')
    expected = {sheet['filename'] for sheet in manifest['sheets']}
    available = {path.name for path in input_directory.glob('*.png')}
    missing = expected - available
    if missing and (not allow_partial):
        raise ValueError(f'Missing atlas PNGs: {sorted(missing)}')
    if not expected & available:
        raise ValueError('No matching atlas PNGs')
    cuts = []
    for sheet in manifest['sheets']:
        filename = sheet['filename']
        if filename not in available:
            continue
        with Image.open(input_directory / filename) as image:
            if image.format != 'PNG' or list(image.size) != manifest['canvas_size']:
                raise ValueError(f'Atlas must remain 1024x1024 PNG: {filename}')
            atlas = image.convert('RGBA')
        for item in manifest['images']:
            if item['atlas_filename'] != filename:
                continue
            if Path(item['filename']).name != item['filename']:
                raise ValueError('Invalid output filename in manifest')
            cut = atlas.crop(item['crop_box'])
            if list(cut.size) != item['image_size']:
                raise ValueError(f"Invalid crop size: {item['filename']}")
            with Image.open(original_directory / item['filename']) as original:
                alpha = original.convert('RGBA').getchannel('A')
            cut.putalpha(alpha)
            cuts.append((item['filename'], cut))
    if len(cuts) != len({name for name, _ in cuts}):
        raise ValueError('Duplicate output filenames')
    output_directory.mkdir(parents=True)
    for filename, cut in cuts:
        cut.save(output_directory / filename, format='PNG', compress_level=9)
    return len(cuts)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--allow-partial', action='store_true')
    args = parser.parse_args()
    count = split_atlases(args.manifest, args.input, args.output, args.allow_partial)
    print(f'Saved {count} original-sized RGBA PNGs to {args.output}')
if __name__ == '__main__':
    main()
