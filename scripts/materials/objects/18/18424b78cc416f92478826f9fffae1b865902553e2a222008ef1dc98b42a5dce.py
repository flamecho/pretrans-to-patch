"""Reviewed wording revisions precede, and are separate from, soft wrapping."""
import _ptp_source_config_5893769074 as _ptp_config
import hashlib
import json
import re
from script_native import W
ROOT = W / 'translation'
TAG = re.compile('#[A-Za-z]+(?:\\[[^\\]]*\\])?')
WORDING = _ptp_config.value('wording_35474e8a03')
ANCHORS = _ptp_config.value('anchors_fc0aaf8ff4')

def dump(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def main():
    original = (ROOT / 'corpus_frozen.json').read_bytes()
    rows = json.loads(original)
    revisions, restored, ruby_spans = ([], [], [])
    for g in rows:
        before = g['target']
        if g['source'] == '後輩' and before == '学弟':
            g['target'] = '后辈'
        for old, new in WORDING.get(g['id'], []):
            assert g['target'].count(old) == 1, (g['id'], old)
            g['target'] = g['target'].replace(old, new)
        if g['target'] != before:
            revisions.append(dict(id=g['id'], source=g['source'], before=before, after=g['target'], reason='reviewed neutral nameplate or original ruby order/extent'))
        native = ''.join((r['source'] for r in g['records']))
        expected = TAG.findall(native)
        body = g['target']
        name_count = native.count('#Name[1]')
        if name_count and body.count('#Name[1]') != name_count:
            assert name_count == 1 and body.count('美红') == 1
            body = body.replace('美红', '#Name[1]')
        inserts = []
        cursor = 0
        for match in re.finditer('#Kana\\[(\\d+),[^\\]]*\\]', native):
            count = int(match[1])
            source_anchor = native[match.end():match.end() + count]
            candidates = ANCHORS[source_anchor]
            if isinstance(candidates, str):
                candidates = [candidates]
            hits = [(body.find(anchor, cursor), anchor) for anchor in candidates]
            hits = [(pos, anchor) for pos, anchor in hits if pos >= 0]
            assert len(hits) == 1, (g['id'], source_anchor, body, hits)
            pos, anchor = hits[0]
            span = body[pos:pos + count]
            assert len(span) == count and '#' not in span, (g['id'], span)
            assert span.count('」') <= source_anchor.count('」') and span.count('』') <= source_anchor.count('』'), (g['id'], span)
            ruby_spans.append(dict(id=g['id'], tag=match[0], source_anchor=source_anchor, target_anchor=anchor, native_count=count, target_covered_span=span))
            inserts.append((pos, match[0]))
            cursor = pos + len(anchor)
        for pos, tag in reversed(inserts):
            body = body[:pos] + tag + body[pos:]
        assert TAG.findall(body) == expected, (g['id'], expected, TAG.findall(body))
        if body != g['target']:
            restored.append(dict(id=g['id'], tags=expected))
        g['target'] = body
    dump('wording_review_v2.json', revisions)
    dump('control_restore_audit.json', dict(restored_groups=len(restored), ruby_spans=ruby_spans, restored_tags=restored, exact_tag_sequence=True))
    dump('corpus_reviewed_v2.json', rows)
    dump('reviewed_freeze_v2.json', dict(groups=len(rows), wording_revisions=len(revisions), previous_sha256=hashlib.sha256(original).hexdigest(), reviewed_sha256=hashlib.sha256((ROOT / 'corpus_reviewed_v2.json').read_bytes()).hexdigest(), controls_preserved=True, ruby_spans=len(ruby_spans), runtime_tested=False))
    print(dict(groups=len(rows), wording_revisions=len(revisions), ruby_spans=len(ruby_spans), restored=len(restored)))
if __name__ == '__main__':
    main()
