raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json, re, hashlib, collections, bisect
sys.stdout.reconfigure(encoding='utf-8')
work = Path(_ptp_config.value('input_9af3e299e2'))
sys.path.insert(0, str(work / 'pythonpkgs'))
import UnityPy
bundle = UnityPy.load(str(work / 'windows_packages' / 'package6' / 'scriptdatas'))
obj = next((x for x in bundle.objects if x.type.name == 'TextAsset'))
script = obj.read().m_Script
raw = script.encode('utf-8')
points = UnityPy.load(str(work / 'windows_packages' / 'package6' / 'scriptpoints'))
obj = next((x for x in points.objects if x.type.name == 'TextAsset'))
point_text = obj.read().m_Script
pairs = []
duplicates = []

def hook(pairs_in):
    keys = [k for k, v in pairs_in]
    duplicates.extend((k for k, n in collections.Counter(keys).items() if n > 1))
    return dict(pairs_in)
idx = json.loads(point_text, object_pairs_hook=hook)
interval = []
bad = []
for sid, (start, end) in idx.items():
    if not 0 <= start < end <= len(raw):
        bad.append((sid, start, end, 'range'))
        continue
    if raw[start:start + 2] == b'__':
        if start > 0 and raw[start - 2:start] not in (b'\n\n', b'\n'):
            pass
    interval.append((start, end, sid))
ordered = sorted(interval)
over = []
cursor = -1
gaps = []
for a, b, k in ordered:
    if a < cursor:
        over.append((a, b, k, cursor))
    if a > cursor and cursor >= 0:
        gaps.append((cursor, a, raw[cursor:a][:80].decode('utf8', 'replace')))
    cursor = max(cursor, b)
print('script_name', obj.read().m_Name, 'source_chars', len(script), 'source_utf8_bytes', len(raw), 'source_sha256', hashlib.sha256(raw).hexdigest())
print('points', len(idx), 'duplicate_keys', len(duplicates), 'invalid_ranges', len(bad), 'overlaps', len(over), 'first_extents', ordered[:3], 'last_extent', ordered[-1] if ordered else None, 'tail_gap', len(raw) - cursor)
print('range_errors', bad[:5], 'overlaps_sample', over[:3], 'gap_count', len(gaps), 'gap_samples', gaps[:6])
counts = collections.Counter()
badjson = []
targets = collections.Counter()
append = collections.Counter()
label = collections.Counter()
message_wo_text = []
inline = 0
inline_len = 0
raw_split = raw.split(b'\n')
starts = []
pos = 0
for line in raw_split:
    starts.append(pos)
    pos += len(line) + 1
line_to_sid = {}
for a, b, sid in ordered:
    i = bisect.bisect_right(starts, a) - 1
    while i < len(raw_split) and starts[i] < b:
        line_to_sid.setdefault(i, sid)
        i += 1
sel_groups = []
cur = None
stray = []
comments = collections.Counter()
rows = []
for i, rb in enumerate(raw_split):
    try:
        l = rb.decode('utf8')
    except Exception as e:
        bad.append(('line', i, repr(e)))
        continue
    if l.startswith('@@'):
        brace = l.find('{')
        cmd = (l[2:brace] if brace >= 0 else l[2:]).strip()
        arg = {}
        if brace >= 0:
            payload = l[brace:]
            try:
                arg = json.loads(payload)
            except Exception as e:
                badjson.append((i, cmd, payload[:120], repr(e)))
        counts[cmd] += 1
        if cmd == 'message':
            m = arg if isinstance(arg, dict) else {}
            targets[m.get('target')] += 1
            append[m.get('append', False)] += 1
            label[m.get('label')] += 1
            j = i + 1
            lines = []
            while j < len(raw_split):
                x = raw_split[j].decode('utf8')
                if x.startswith('\t'):
                    lines.append(x[1:])
                    j += 1
                    continue
                break
            inline_text = str(m.get('message') or '')
            if not lines and (not inline_text):
                message_wo_text.append((i, line_to_sid.get(i), arg))
        if cmd == 'select':
            if cur is not None:
                bad.append(('nested-select', i, line_to_sid.get(i)))
            cur = {'line': i, 'sid': line_to_sid.get(i), 'labels': [], 'end': None}
            sel_groups.append(cur)
        elif cmd == 'selectlabel':
            entry = {'line': i, 'sid': line_to_sid.get(i), 'args': arg}
            if cur is None:
                stray.append(entry)
            else:
                cur['labels'].append(entry)
        elif cmd == 'endselect' and cur is not None:
            cur['end'] = i
            cur = None
        if cmd in ('if', 'else', 'endif') and cur is not None:
            cur.setdefault('branch_cmds', []).append((i, cmd, arg))
    elif l.startswith('\t'):
        j = i + 1
        while j < len(raw_split) and raw_split[j].startswith(b'\t'):
            j += 1
        row = ''.join((x.decode('utf8')[1:] for x in raw_split[i:j]))
        rows.append((i, j, line_to_sid.get(i), row))
    elif l.startswith('//'):
        continue
    elif l.startswith('__') or not l:
        continue
    elif l.startswith('    '):
        pass
    elif not l.startswith('////'):
        print('unclassifiedline', i, repr(l[:160]))
print('commands', counts.most_common())
print('target_values', targets, 'append', append, 'labels', label.most_common(25))
print('message_without_payload_or_text', len(message_wo_text), 'examples', message_wo_text[:8])
print('plain_tab_runs', len(rows), 'total_chars', sum((len(x[3]) for x in rows)), 'maxlen', max((len(x[3]) for x in rows), default=0))
print('select_groups', len(sel_groups), 'unclosed', sum((g['end'] is None for g in sel_groups)), 'options', sum((len(g['labels']) for g in sel_groups)), 'group_label_counts', collections.Counter((len(g['labels']) for g in sel_groups)).most_common(), 'stray_options', len(stray), 'examples', stray[:4])
print('bad_json', len(badjson), 'examples', badjson[:10])
print('unclosed_groups', [(g['sid'], g['line'], len(g['labels'])) for g in sel_groups if g['end'] is None][:10])
print('unlabelled_nonempty_messages', sum((not arg.get('label') for arg in [json.loads(raw_split[i].decode('utf8').split('{', 1)[1].join(['{', ''])) for i in []])))
