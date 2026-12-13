raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import json, pathlib
w = pathlib.Path(_ptp_config.value('input_7a25bdaeb7'))
rows = [json.loads(x) for x in (w / 'translation_draft.jsonl').open(encoding='utf-8')]
out = []
for r in rows:
    s = r['record_selector']
    if s['script'] == 'EV207-004' and s['source_line'] in [12, 13, 14, 20, 30, 467]:
        out.append(json.dumps(r, ensure_ascii=False))
out.append('sample amp rows')
for r in rows:
    if '&' in r.get('source_text', '') or '&' in r.get('projected_body', ''):
        out.append(json.dumps(r, ensure_ascii=False))
        if len(out) > 20:
            break
(w / 'inspect_rows_out.txt').write_text('\n'.join(out), encoding='utf-8')
