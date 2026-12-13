"""Inventory full-contour storage failures without producing a font candidate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from rerasterize_font_preview import *

def main():
    failures = []
    checked = []
    for name, settings in SETTINGS.items():
        original = read_font((TASK / 'uniform_font_candidate' / name).read_bytes())
        for char in REVIEW_CHARACTERS:
            try:
                _, detail = rasterize(char, name, original, settings)
                checked.append({'font': name, 'char': char, 'dimensions': [detail['width'], detail['height']]})
            except AssertionError as error:
                failures.append({'font': name, 'char': char, 'failure': error.args})
    result = {'status': 'preflight-only-no-candidate-produced', 'checked': checked, 'failures': failures}
    dump('fresh_raster_cell_preflight_r4.json', result, TASK)
    dump('源字体8倍栅格化字格预检_r4.json', result, REPORT_DIR)
    print(json.dumps({'checked': len(checked), 'failures': failures}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
