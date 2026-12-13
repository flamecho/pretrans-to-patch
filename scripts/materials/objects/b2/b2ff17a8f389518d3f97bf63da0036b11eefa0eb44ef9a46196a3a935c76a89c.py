"""Run preserved Riddle Garden stages in a separate work directory."""
import argparse
import json
from pathlib import Path
SAVED = Path(__file__).resolve().parent
STAGES = {'decrypt': 'decrypt_scripts.py', 'semantics': 'final_semantics_audit.py', 'extract': 'extract_text.py', 'validate': 'validate_source.py', 'report': 'build_report.py', 'finalize': 'finalize_validation.py'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=STAGES)
    parser.add_argument('--work', required=True, help='Dedicated work directory under the desired workspace')
    parser.add_argument('--game', help='Original game directory containing scr.dat and RiddleGarden.exe')
    args = parser.parse_args()
    work = Path(args.work).resolve()
    if work == SAVED:
        parser.error('--work must be separate from the preserved tools')
    work.mkdir(parents=True, exist_ok=True)
    if args.stage == 'decrypt':
        records = json.loads((SAVED / 'runtime_archive_indices.json').read_text(encoding='utf8'))
        if args.game:
            records[0]['path'] = str(Path(args.game).resolve() / 'scr')
        (work / 'runtime_archive_indices.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf8')
    name = STAGES[args.stage]
    code = (SAVED / name).read_text(encoding='utf8')
    scope = {'__name__': '__main__', '__file__': str(work / name)}
    exec(compile(code, str(SAVED / name), 'exec'), scope)
if __name__ == '__main__':
    main()
