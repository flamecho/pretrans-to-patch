"""Insert STCM2L soft line breaks into fixed-size translated records."""
import argparse
import json
import re
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stcm2
TAG_RE = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
PUNCT = set('，。！？；：、,.!?;:')
CLOSE = set('」』”’）》】〉〕］')
OPEN = set('「『“‘（《【〈〔［')
ELLIPSIS = set('…⋯.')

def units(text):
    out = []
    i = 0
    while i < len(text):
        m = TAG_RE.match(text, i)
        if m:
            raw = m.group(0)
            if raw.startswith('#Name['):
                width = 2
            elif raw.startswith('#Ruby['):
                width = max(1, len(raw[6:-1].split(',', 1)[0]))
            else:
                width = 0
            out.append((m.start(), m.end(), raw, width, None))
            i = m.end()
        else:
            ch = text[i]
            end = i + 1
            if ch in ELLIPSIS:
                while end < len(text) and text[end] == ch:
                    end += 1
            raw = text[i:end]
            out.append((i, end, raw, 0 if ch.isspace() else end - i, raw))
            i = end
    return out

def choose_break(text, max_line=20, min_part=7):
    us = units(text)
    total = sum((u[3] for u in us))
    if total <= max_line:
        return None
    before = []
    visible = 0
    for u in us:
        before.append(visible)
        visible += u[3]
    candidates = []
    for idx, u in enumerate(us):
        ch = u[4]
        if ch not in PUNCT and ch not in ('…⋯', '...', '....'):
            continue
        end = idx + 1
        while end < len(us) and us[end][4] in CLOSE:
            end += 1
        left = before[end] if end < len(before) else total
        right = total - left
        if left >= min_part and right >= min_part:
            sentence = ch[-1:] in set('。！？；：!?:;')
            candidates.append((abs(left - max_line) - (0.25 if sentence else 0), left, us[end - 1][1]))
    if candidates:
        candidates.sort(key=lambda x: (x[0], -x[1]))
        return candidates[0][2]
    choices = []
    for idx, u in enumerate(us):
        if u[4] is None:
            continue
        left = before[idx] + u[3]
        right = total - left
        if left < min_part or right < min_part:
            continue
        nxt = us[idx + 1][4] if idx + 1 < len(us) else None
        if nxt in PUNCT or u[4] in OPEN:
            continue
        choices.append((abs(left - max_line), left, u[1]))
    if not choices:
        return None
    choices.sort(key=lambda x: (x[0], -x[1]))
    return choices[0][2]

def wrap_text(text, max_line=20):
    if '#n' in text:
        return text
    pos = choose_break(text, max_line=max_line)
    return text if pos is None else text[:pos] + '#n' + text[pos:]

def is_target(cls, kind, node, text):
    if not any(('一' <= c <= '鿿' for c in text)):
        return False
    if any(('\u3040' <= c <= 'ヿ' for c in text)):
        return False
    if cls == 'head':
        return kind == stcm2.K_TEXT
    if cls == 'node':
        return node is None or not 1000 <= node <= 1099
    return cls == 'cont'

def patch_file(path, max_line):
    data = bytearray(path.read_bytes())
    changed = []
    skipped = []
    for off, length, text, cls, kind, seq, node in stcm2.scan(str(path)):
        if not is_target(cls, kind, node, text):
            continue
        wrapped = wrap_text(text, max_line=max_line)
        if wrapped == text:
            continue
        encoded = wrapped.encode('utf-8')
        if len(encoded) + 1 > length:
            skipped.append({'offset': off, 'length': length, 'text': text, 'proposed': wrapped})
            continue
        payload = encoded + b'\x00'
        payload += b'\x00' * (length - len(payload))
        data[off + 4:off + 4 + length] = payload
        changed.append({'offset': off, 'length': length, 'class': cls, 'kind': kind, 'node': node, 'text': text, 'patched': wrapped})
    if changed:
        path.write_bytes(data)
    return (changed, skipped)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('story_dir', type=Path)
    ap.add_argument('--report', type=Path, required=True)
    ap.add_argument('--max-line', type=int, default=20)
    args = ap.parse_args()
    files = sorted(args.story_dir.rglob('*.DAT'))
    all_changed = []
    all_skipped = []
    for path in files:
        changed, skipped = patch_file(path, args.max_line)
        rel = path.relative_to(args.story_dir).as_posix()
        for row in changed:
            row['file'] = rel
        for row in skipped:
            row['file'] = rel
        all_changed.extend(changed)
        all_skipped.extend(skipped)
    report = {'algorithm': 'punctuation-first, max visible line width %d, fixed-size records only' % args.max_line, 'files_checked': len(files), 'changed_records': len(all_changed), 'skipped_records': len(all_skipped), 'changed': all_changed, 'skipped': all_skipped}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('files_checked', 'changed_records', 'skipped_records')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
