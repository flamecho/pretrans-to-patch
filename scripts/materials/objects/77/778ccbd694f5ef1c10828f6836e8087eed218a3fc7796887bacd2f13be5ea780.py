"""A separate, reproducible bold revision; preserves the previous preview."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import preview_arpl_20261206 as preview

def main():
    preview.OUT = preview.WORK / 'preview_v7_arpl_bold'
    preview.REVISION = 'v7_bold'
    preview.PARAMETERS = dict(preview.PARAMETERS, synthetic_bold=0.25, bold_method='FreeType same-color rounded stroke before 8x downsampling', effective_high_resolution_stroke_pixels=2)
    preview.main()
if __name__ == '__main__':
    main()
