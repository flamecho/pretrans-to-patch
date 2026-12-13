raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from script_writer_v011 import *

def main():
    pending = json.loads((BUILD11 / 'layout_pending.json').read_text(encoding='utf-8'))
    directives = {int(line.split('\t')[0]): line.split('\t')[1].split('|') for line in (BUILD11 / 'layout_boundaries_v013.tsv').read_text(encoding='utf-8').splitlines() if line}
    assert set(directives) == set(range(len(pending)))
    result = []
    errors = []
    for i, r in enumerate(pending):
        text = flat(r['text'])
        pieces = directives[i]
        positions = []
        for phrase in pieces:
            assert text.count(phrase) == 1, (i, phrase, text)
            positions.append(text.index(phrase) + len(phrase))
        positions.sort()
        out = ''
        last = 0
        for p in positions + [len(text)]:
            out += text[last:p] + ('\\' if p != len(text) else '')
            last = p
        assert flat(out) == text
        widths = [round(width(t), 1) for t in out.split('\\')]
        entry = {'selector': r['selector'], 'flat_sha256': sha(text.encode('utf-8')), 'text': out, 'widths': widths, 'review': 'individual clause/phrase boundaries; punctuation and named terms retained'}
        result.append(entry)
        if max(widths) > MAXWIDTH or len(widths) > 3:
            errors.append((i, out, widths))
    save_json(BUILD11 / 'layout_overrides_v013.json', result)
    save_json(BUILD11 / 'layout_review_errors_v013.json', errors)
    print('Reviewed', len(result), 'remaining', len(errors))
    for e in errors:
        print(e)
if __name__ == '__main__':
    main()
