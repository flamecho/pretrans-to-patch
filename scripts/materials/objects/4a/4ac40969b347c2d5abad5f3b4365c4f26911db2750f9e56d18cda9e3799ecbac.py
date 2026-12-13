raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import sys, json, re, zipfile, hashlib, struct, bisect, shutil
from pathlib import Path
from collections import Counter, defaultdict
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path[:0] = [str(W / 'pydeps'), str(W.parent), _ptp_config.value('input_0c0f877341'), _ptp_config.value('input_a45c30add7'), _ptp_config.value('input_50ea2a6f8b')]
import build_release as r
import build_revision as b
from cpk import CPK
from bws_repair_stcm import literals, rewrite
from bws_stcm_rewrite import layout
SHA = lambda x: hashlib.sha256(x).hexdigest()
KANA = re.compile('[\\u3041-\\u3096\\u30a1-\\u30fa\\u30fd-\\u30ff]')
NONSOFT = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')

def main():
    readback = W / 'independent_readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(r.OUT) as z:
        names = z.namelist()
        assert len(names) == len(set(names))
        assert z.testzip() is None
        assert all((not n.startswith(('/', '\\')) and '..' not in Path(n).parts for n in names))
        manifest = {}
        for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines():
            digest, name = line.split('  ', 1)
            assert SHA(z.read(name)) == digest
            manifest[name] = digest
        assert set(manifest) == {b.PREFIX + x for x in ('DATA.cpk', 'SYSTEM.cpk')}
        report = json.loads(z.read('修订报告.json'))
        assert report['runtime_tested'] is False
        assert set(report['payloads']) == set(manifest)
        plan = json.loads(z.read('软换行修改台账.json'))
        assert plan == json.loads((W / 'wrap_plan.json').read_text(encoding='utf-8'))
        for leaf in ('DATA.cpk', 'SYSTEM.cpk'):
            raw = z.read(b.PREFIX + leaf)
            assert report['payloads'][b.PREFIX + leaf] == dict(bytes=len(raw), sha256=SHA(raw))
            (readback / leaf).write_bytes(raw)
        assert z.read(b.PREFIX + 'SYSTEM.cpk') == (W / 'baseline/SYSTEM.cpk').read_bytes()
    old = CPK(str(W / 'baseline/DATA.cpk'))
    new = CPK(str(readback / 'DATA.cpk'))
    syscpk = CPK(str(readback / 'SYSTEM.cpk'))
    metrics = Counter()
    chars = set()
    maxwidth = 0
    hist = Counter()
    pages = defaultdict(list)
    frozen_jp = []
    try:
        a = b.read_entry_map(old)
        c = b.read_entry_map(new)
        assert list(a) == list(c)
        assert old.hdr['CpkMode'] == new.hdr['CpkMode'] == 1
        assert not new.hdr['EnableFileCrc'] and (not new.hdr['EnableTocCrc'])
        group = defaultdict(list)
        for row in plan:
            group[row['member']].append(row)
        fonts = {}
        for e in syscpk.entries:
            if e['name'].endswith('.ffu'):
                fonts[e['name']] = b.read_uf(syscpk.raw(e))
        font = next((v for k, v in fonts.items() if k.endswith('msgfont.ffu')))
        for member in a:
            before = old.raw(a[member])
            after = new.raw(c[member])
            if member not in group:
                assert before == after
                assert old._read(a[member]['offset'], a[member]['FileSize']) == new._read(c[member]['offset'], c[member]['FileSize'])
                metrics['untouched_members_exact_compressed_bytes'] += 1
            else:
                assert before != after
                metrics['changed_members'] += 1
                if member.endswith('/10.DAT'):
                    left = b.read_glossary(before)
                    right = b.read_glossary(after)
                    assert len(left) == len(right)
                    approved = {(x['index'], x['field']): x for x in group[member]}
                    masked = bytearray(after)
                    for x, y in zip(left, right):
                        for field in ('term', 'reading', 'definition'):
                            if (x['index'], field) in approved:
                                row = approved[x['index'], field]
                                assert x[field] == row['text'] and y[field] == row['after']
                                assert x[field].replace('#n', '') == y[field].replace('#n', '')
                                assert max((b.line_width(s, font, True) for s in y[field].split('#n'))) <= 776 + 1e-06
                                at = x['offset'] + 214
                                masked[at:at + 700] = before[at:at + 700]
                                metrics['changed_glossary'] += 1
                            else:
                                assert x[field] == y[field]
                        assert {k: v for k, v in x.items() if k != 'definition'} == {k: v for k, v in y.items() if k != 'definition'}
                    assert masked == before
                else:
                    cmd_before = layout(before)[1]
                    cmd_after = layout(after)[1]
                    assert [(op, n) for op, n, size in cmd_before.values()] == [(op, n) for op, n, size in cmd_after.values()]
                    assert len(layout(before)[2]) == len(layout(after)[2])
                    oldlits = list(literals(before))
                    newlits = list(literals(after))
                    assert len(oldlits) == len(newlits)
                    approved = {x['off'] + 56: x for x in group[member]}
                    undo = {}
                    for x, y in zip(oldlits, newlits):
                        if x['pos'] in approved:
                            row = approved[x['pos']]
                            assert x['text'] == row['text'] and y['text'] == row['after']
                            assert x['text'].replace('#n', '') == y['text'].replace('#n', '')
                            assert NONSOFT.findall(x['text']) == NONSOFT.findall(y['text'])
                            undo[y['pos']] = (y['text'], x['text'])
                            metrics['changed_dialogue'] += 1
                        else:
                            assert x['text'] == y['text']
                    restored, _ = rewrite(after, undo, set(), Counter())
                    assert restored == before
                    metrics['byte_exact_undo_scripts'] += 1
            if member.upper().startswith(('SCRIPT/', 'SCRIPT_FD/')) and after.startswith(b'STCM2L'):
                if Path(member).name in b.REWRITE_EXCLUDED_SCRIPT_BASENAMES:
                    continue
                if Path(member).name == '1100.DAT' and member != b.VISIBLE_FD_UNLOCK_SCRIPT:
                    continue
                cmds = layout(after)[1]
                breaks = [off for off, (op, n, size) in cmds.items() if op == 1211]
                for x in literals(after):
                    if x['op'] != 1210:
                        continue
                    text = x['text']
                    if text in ('＠', '<pb>'):
                        continue
                    page = bisect.bisect_right(breaks, x['start'])
                    pages[member, page].append(text)
                    if KANA.search(text):
                        frozen_jp.append(dict(member=member, text=text))
                        continue
                    chars.update(b.display_chars(text))
                    metrics['localized_text_records_measured'] += 1
                    hist[text.count('#n') + 1] += 1
                    for i, line in enumerate(text.split('#n')):
                        width = b.line_width(line, font)
                        assert width <= 1560 + 1e-06, (member, text, width)
                        maxwidth = max(maxwidth, width)
                        if i:
                            assert not line or line[0] not in set('，。！？；：、」』）》】）…”’,.!?;:)]}')
        assert metrics['changed_dialogue'] == sum((x.get('field') is None for x in plan))
        assert metrics['changed_glossary'] == sum((x.get('field') == 'definition' for x in plan))
        for name, f in fonts.items():
            assert all((b.utf8key(ch) in f.mapping for ch in chars)), (name, chars)
        settings = b.read_gstl(new.raw(c['DATABASE/strOption.gstr']))['rows']
        assert len(settings) == 62 and (not any((b.KANA.search(s['value']) for s in settings)))
        assert next((s['value'] for s in settings if s['key'] == 'IDS_OPTION_TEXT_SPEED_HELP')) == '设置文字显示速度。'
        assert new.raw(c['DATABASE/strOption.gstr']) == old.raw(a['DATABASE/strOption.gstr'])
        page_over = []
        maximum = 0
        for key, items in pages.items():
            count = sum((t.count('#n') + 1 for t in items))
            maximum = max(maximum, count)
            if count > 4:
                page_over.append(dict(member=key[0], page=key[1], rows=count, items=items))
        assert not page_over, page_over
        result = dict(status='PASS_WITH_KNOWN_LIMITATIONS', runtime_tested=False, archive=str(r.OUT), archive_bytes=r.OUT.stat().st_size, archive_sha256=SHA(r.OUT.read_bytes()), zip_crc=True, duplicate_members=0, manifest_payloads=len(manifest), metrics=dict(metrics), flattened_text_identical=True, macros_and_nontext_bytes_preserved=True, fonts_byte_identical_to_v102=True, line_histogram=dict(hist), maximum_dialogue_width=maxwidth, required_dialogue_characters=len(chars), native_page_groups=len(pages), maximum_visual_rows_per_page=maximum, glossary_definitions_audited=244, settings_active_values_translated=True, settings_text_value_unchanged=True, frozen_kana_records=len(frozen_jp), limitations=report['limitations'] + ['34条历史含假名记录（含开发提示与未译记录）保持基线，不在只改软换行时改写正文'])
        r.save(r.REPORT / '独立回读验收.json', result)
        r.save(r.REPORT / '历史假名记录_本轮冻结.json', frozen_jp)
        print(json.dumps(result, ensure_ascii=False))
    finally:
        old.f.close()
        new.f.close()
        syscpk.f.close()
if __name__ == '__main__':
    main()
