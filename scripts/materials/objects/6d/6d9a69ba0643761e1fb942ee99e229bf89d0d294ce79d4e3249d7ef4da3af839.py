raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import json, re, zipfile
from collections import Counter
from pathlib import Path
import sys
sys.path.insert(0, _ptp_config.value('input_ba23929d54'))
import build_release as b
sys.path.insert(0, str(b.EXTRACTION / '_lib'))
from vinculum_csr import parse, clean_text
rx = re.compile('\\{\\{.*?\\}\\}|</?[^>]+>')
zip_path = b.OUTPUT / b.RELEASE_NAME
with zipfile.ZipFile(zip_path) as z:
    rows = []
    for src_path in b.japanese_csr_files():
        src, _ = parse(src_path.read_bytes())
        dst, _ = parse(z.read(b.CSR_PREFIX + src_path.name))
        for i, (s, t) in enumerate(zip(src, dst)):
            if 'text' not in s or '\x01' not in s['text']:
                continue
            lines = t['text'].split('\x01')
            for j, line in enumerate(lines):
                if j and line.startswith('\u3000'):
                    line = line[1:]
                v = rx.sub(lambda m: '名' if m.group(0).startswith('{{') else '', line)
                n = len(v)
                if n > 23:
                    rows.append((n, src_path.name, i, j + 1, s['text'], t['text']))
    rows.sort(reverse=True)
    summary = {'records_over_23_chars': len(set(((x[1], x[2]) for x in rows))), 'lines_over_23_chars': len(rows), 'max_chars': rows[0][0] if rows else 0, 'top_examples': [{'chars': x[0], 'file': x[1], 'ordinal': x[2], 'line': x[3]} for x in rows[:30]]}
    (b.DURABLE / '译文超出日文原文行数字数样本.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (b.DURABLE / '译文超出日文原文行数字数样本.txt').open('w', encoding='utf-8') as f:
        for n, name, i, j, s, t in rows:
            f.write(f"{name}:{i} line{j} chars={n}\n JP: {s.replace(chr(1), ' | ')}\n ZH: {t.replace(chr(1), ' | ')}\n")
print(json.dumps(summary, ensure_ascii=False, indent=2))
