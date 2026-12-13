raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from continue_native_v011 import *

def main():
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen.jsonl').read_text(encoding='utf-8').splitlines()]
    names = collections.defaultdict(collections.Counter)
    for r in rows:
        if r.get('source_speaker') and r.get('projected_speaker'):
            names[r['source_speaker']][r['projected_speaker']] += 1
    save_json(BUILD11 / 'speaker_translations.json', {k: dict(v) for k, v in names.items()})
    rs = json.loads((BUILD11 / 'reword_analysis.json').read_text(encoding='utf-8'))
    start = int(sys.argv[1])
    end = int(sys.argv[2])
    for i, r in enumerate(rs[start:end], start):
        print(i, r['script'] + ':' + str(r['line']), r['reading'], ' || ', (r.get('preceding') or {}).get('projected_body'))
if __name__ == '__main__':
    main()
