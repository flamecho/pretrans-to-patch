"""Inspect selected text geometry before the complete fresh raster bake."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from rerasterize_font_preview import *

def main():
    required = sorted(set(json.loads((TASK / 'required_characters.json').read_text('utf-8'))) | set(SAMPLE))
    result = []
    for name, settings in SETTINGS.items():
        font = read_font((TASK / 'uniform_font_candidate' / name).read_bytes())
        renderer = ImageFont.truetype(str(FONT_PATH), settings['raster_size'] * SCALE)
        dimensions = Counter()
        low, high = ([], [])
        for char in required:
            if char.isspace():
                continue
            row = font['glyphs'][font['mapping'][utf8key(char)]]
            dimensions[row['width'], row['height']] += 1
            bbox = [value / SCALE for value in renderer.getbbox(char, anchor='ls')]
            radius = settings['fill_radius'] + settings['outline_radius']
            top, bottom = (settings['baseline'] + bbox[1] - radius, settings['baseline'] + bbox[3] + radius)
            target_height = 76 if name == 'font_Normal.ffu' and row['height'] == 75 else row['height']
            if top < 0:
                low.append({'char': char, 'top': top, 'source_dimensions': [row['width'], row['height']]})
            if bottom > target_height:
                high.append({'char': char, 'bottom': bottom, 'target_height': target_height})
        result.append({'font': name, 'selected_nonblank': sum(dimensions.values()), 'dimensions': {str(key): value for key, value in dimensions.items()}, 'potential_top_overflow': low, 'potential_bottom_overflow': high})
    dump('full_raster_metrics_preflight.json', result, TASK)
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
