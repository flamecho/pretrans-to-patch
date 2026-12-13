raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from pathlib import Path
import json, sqlite3, sys, re, collections
W = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(W))
from extract_project import invocation, unquote, SCRIPT_CALL
sys.stdout.reconfigure(encoding='utf-8')
DB = Path(_ptp_config.value('input_981ecfa006'))
con = sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True)
database = {rid: {'source': src, 'machine': mt, 'translation': json.loads(mt)['rengong']} for rid, src, mt in con.execute('select id,source,machineTrans from artificialtrans')}
con.close()
fixes = _ptp_config.value('fixes_20eabfbae4')
rows = [json.loads(x) for x in (W / 'translation_draft.jsonl').read_text(encoding='utf-8').splitlines()]
bydb = collections.defaultdict(list)
for r in rows:
    bydb[r['database_id']].append(r)
base = W / 'build_v024_20261212/payload/romfs/Data/StreamingAssets/Script'
plans = []
for rid, (category, old, new, reason) in fixes.items():
    db = database[rid]
    assert db['translation'] == old, (rid, db['translation'], old)
    assert old != new
    native = []
    for r in bydb[rid]:
        assert r['kind'] in {'dialogue', 'novel_segment'} and (not r.get('source_speaker')), (rid, r['kind'], r.get('source_speaker'))
        s = r['record_selector']
        line = (base / (s['script'] + '.h')).read_text(encoding='utf-8-sig').splitlines()[s['source_line'] - 1]
        _, args = invocation(line, SCRIPT_CALL)
        body = unquote(args[-1])
        projection = re.sub('\\\\[\u3000 ]?', '', body).replace('$', '')
        assert projection == old, (rid, repr(projection), repr(old))
        if category == 'gender':
            newbody = body.replace('她', '他')
        elif rid == 15383:
            newbody = body.replace(_ptp_config.value('original_text_d6e99f9433'), _ptp_config.value('replacement_text_804f3e78a9'))
        elif rid == 18970:
            newbody = '我' + body
        elif rid == 25461:
            newbody = body.replace(_ptp_config.value('original_text_d3d44c6943'), _ptp_config.value('replacement_text_036a1337af'))
        elif category == 'address':
            newbody = body.replace('您几位', '他们几位') if rid == 712 else body.replace('您', '他')
        elif rid == 24275:
            newbody = body.replace('他第一次', '我第一次')
        else:
            newbody = body.replace('她', '我')
        assert re.sub('\\\\[\u3000 ]?', '', newbody).replace('$', '') == new, (rid, newbody, new)
        assert newbody.count('$') == body.count('$') and newbody.count('&') == body.count('&') and (newbody.count('\\') == body.count('\\'))
        native.append({'script': s['script'], 'line': s['source_line'], 'kind': r['kind'], 'source_text': r['source_text'], 'before_body': body, 'after_body': newbody})
    plans.append({'database_id': rid, 'category': category, 'database_source': db['source'], 'before_translation': old, 'after_translation': new, 'reason': reason, 'native_records': native})
review = Path(__file__).parent
out = review / 'approved_corrections.json'
out.write_text(json.dumps(plans, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('database corrections', len(plans), 'native records', sum((len(x['native_records']) for x in plans)), 'categories', dict(collections.Counter((x['category'] for x in plans))))
print(out)
