"""Read-only metrics/diff audit for the guarded indexed UTF-8-key UF subset.

Reports native cell dimensions and palette-decoded ink bounds, not perceived
font size or runtime correctness. No universal digit/Han ratio is enforced.
--allowed-changes is an explicit UTF-8 character file, not permission to edit.
"""
import argparse
import hashlib
import json
from pathlib import Path

from _lib.uf_font import read_font, write_font, utf8key
from _lib.indexed_uf import decode_glyph


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def glyph_metrics(blob, font, char, alpha_threshold):
    key = utf8key(char)
    if key not in font.mapping:
        return {'present': False}
    index = font.mapping[key]
    width, height, payload = font.glyphs[index]
    image = decode_glyph(blob, char)
    bbox = image.getchannel('A').point(lambda v: 255 if v >= alpha_threshold else 0).getbbox()
    return {'present': True, 'index': index, 'cell': [width, height],
            'payload_sha256': digest(payload), 'alpha_bbox': list(bbox) if bbox else None,
            'ink_width': bbox[2] - bbox[0] if bbox else 0,
            'ink_height': bbox[3] - bbox[1] if bbox else 0}


def audit(before_blob, after_blob, characters, *, alpha_threshold=128, allowed_changes=None):
    if not 1 <= alpha_threshold <= 255:
        raise ValueError('alpha threshold must be in 1..255')
    before, after = read_font(before_blob), read_font(after_blob)
    if write_font(before) != before_blob or write_font(after) != after_blob:
        raise ValueError('this UF writer does not roundtrip these exact fonts')
    old_keys, new_keys = set(before.mapping), set(after.mapping)
    added = sorted(new_keys - old_keys)
    removed = sorted(old_keys - new_keys)
    common = old_keys & new_keys
    changed = sorted(key for key in common
                     if before.glyphs[before.mapping[key]] != after.glyphs[after.mapping[key]])
    def character(key):
        return key.to_bytes(max(1, (key.bit_length() + 7) // 8), 'big').decode('utf-8')
    changed_chars = [character(key) for key in changed]
    unknown = sorted(set(changed_chars) - set(allowed_changes)) if allowed_changes is not None else []
    # Four derived u32 offsets at 16..31 are expected to change with pixels.
    stable = (before.header[:16] == after.header[:16] and before.prefix == after.prefix
              and before.footer == after.footer)
    scope_pass = None if allowed_changes is None else (
        not unknown and not added and not removed and before.mapping == after.mapping and stable)
    samples = []
    for char in dict.fromkeys(characters):
        if char in '\r\n':
            continue
        left = glyph_metrics(before_blob, before, char, alpha_threshold)
        right = glyph_metrics(after_blob, after, char, alpha_threshold)
        row = {'char': char, 'before': left, 'after': right}
        if left.get('ink_height') and right.get('ink_height'):
            row['ink_height_ratio'] = right['ink_height'] / left['ink_height']
        samples.append(row)
    return {'format': 'guarded little-endian contiguous4bpp UF',
            'before_sha256': digest(before_blob), 'after_sha256': digest(after_blob),
            'alpha_threshold': alpha_threshold, 'glyph_count_before': len(before.glyphs),
            'glyph_count_after': len(after.glyphs), 'mapping_identical': before.mapping == after.mapping,
            'nonderived_header_prefix_footer_identical': stable, 'changed_glyphs': changed_chars,
            'added_keys': added, 'removed_keys': removed, 'unexpected_changed_characters': unknown,
            'declared_scope_pass': scope_pass, 'samples': samples,
            'runtime_tested': False,
            'limitation': 'Cell and ink metrics are diagnostics; native placement and visual acceptance remain separate.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--characters', default='天地中口0123456789ABWagjpqy，。！？')
    parser.add_argument('--characters-file', type=Path)
    parser.add_argument('--allowed-changes', type=Path)
    parser.add_argument('--alpha-threshold', type=int, default=128)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    chars = args.characters_file.read_text('utf-8') if args.characters_file else args.characters
    allowed = args.allowed_changes.read_text('utf-8') if args.allowed_changes else None
    report = audit(args.before.read_bytes(), args.after.read_bytes(), chars,
                   alpha_threshold=args.alpha_threshold, allowed_changes=allowed)
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as stream:
            stream.write(text)
    else:
        print(text, end='')
    if report['declared_scope_pass'] is False:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
