"""Extract verified Japanese Temptation's Kiss narrative and choices."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import re
from pathlib import Path
from _lib.advrun_csv import extract
TITLE_ID = '0100E68022BA8000'
TITLE = '[NS-JP]魔界王子と魅惑のナイトメア ～誘惑の口づけ～'
DEFAULTS = {'/last_name/': '関口', '/first_name/': 'マユ', '/pet_name/': 'ロビン'}
ROUTES = {'01': 'ガイ', '02': 'フェン', '03': 'リント', '04': 'トア', '05': 'ロイ'}
SCRIPT_NAME = re.compile('(?:0000001|111000[12]|1110[1-5](?:0[1-9]|[12][0-9]|30)|11[23]0[1-5]31|1150[1-5](?:08|18|26))_\\d{5}\\.csv')
EXPECTED_COUNTS = {'scripts': 891, 'commands': 36409, 'nonempty_text': 32516, 'title_fade_replay': 153, 'blank': 0, 'selection_ui_prompt': 150, 'choices': 450, 'choice_groups': 150, 'goto': 15}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path)
    args = parser.parse_args()
    extract(args.romfs, args.manifest, args.out, args.audit_dir, title_id=TITLE_ID, title=TITLE, defaults=DEFAULTS, routes=ROUTES, script_name=SCRIPT_NAME, expected_counts=EXPECTED_COUNTS)
if __name__ == '__main__':
    main()
