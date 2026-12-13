"""Reopen final CPK, and recover every frozen page from actual final objects."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1d579e2342 as _ptp_config
from collections import Counter
import hashlib
import json
import re
import sys
from script_native import W, parse
from full_font import FullFont
sys.path.insert(0, _ptp_config.value('input_9728548e27'))
from cpk import CPK

def main():
    cpk = CPK(str(W / 'build/DATA0.disc.CPK'))
    mapping = json.loads((W / 'build/character_keys.json').read_text('utf8'))
    font = FullFont((W / 'build/N2_full_required.uf').read_bytes(), mapping)
    positions = json.loads((W / 'build/rewritten_field_positions.json').read_text('utf8'))
    groups = json.loads((W / 'translation/corpus_reviewed_v2.json').read_text('utf8'))
    rows = json.loads((W / 'translation/layout_v1.json').read_text('utf8'))
    layout = {r['id']: r for r in rows}
    extra = json.loads((W / 'translation/soft_D2_insertions.json').read_text('utf8'))
    targets = json.loads((W / 'translation/field_targets.json').read_text('utf8'))
    cache = {}
    stable = dict(branches=0, calls=0, exports=0, commands=0, pages=0, voice_and_resource_objects=0)
    for member in cpk.entries:
        id_ = f"{member['id']:04d}"
        data = cpk.raw(member)
        assert data == (W / 'build/scripts' / (id_ + '.stcm2')).read_bytes()
        commands, exports = parse(data)
        fields = {f['offset']: f for c in commands for f in c['fields']}
        by_field = {f['offset']: i for i, c in enumerate(commands) for f in c['fields']}
        cache[id_] = (data, commands, fields, by_field)
        stable['branches'] += sum((a[0] == 4294967105 for c in commands for a in c['args']))
        stable['calls'] += sum((c['call'] for c in commands))
        stable['exports'] += len(exports)
        stable['commands'] += len(commands)
        stable['pages'] += sum((not c['call'] and c['op'] == 211 for c in commands))
        stable['voice_and_resource_objects'] += sum((len(c['fields']) for c in commands if c['call'] or c['op'] not in (210, 212, 216, 231, 471)))
    controls = Counter()
    verified = 0
    maximum_native_page_bytes = 0
    for g in groups:
        if g['kind'] == 'legacy_internal_resource_false_positive':
            continue
        fid = f"{g['script']:04d}"
        data, commands, fields, by_field = cache[fid]
        recovered = []
        for record in g['records']:
            at = positions[fid][str(record['field'])]
            raw = fields[at]['raw'].split(b'\x00')[0]
            text = font.decode(raw)
            assert text == targets[f"{fid}:{record['field']:08x}"]
            recovered.append(text)
        original_last = g['records'][-1]
        key = f"{fid}:{original_last['command']:08x}"
        if key in extra:
            start = by_field[positions[fid][str(original_last['field'])]] + 1
            for i, line in enumerate(extra[key]):
                c = commands[start + i]
                assert c['op'] == 210 and c['call'] == 0 and (c['param_count'] == 1) and (len(c['fields']) == 1)
                text = font.decode(c['fields'][0]['raw'].split(b'\x00')[0])
                assert text == line
                recovered.append(text)
        assert ''.join(recovered) == g['target'], g['id']
        native = ''.join((r['source'] for r in g['records']))
        tag_pattern = '#[A-Za-z]+(?:\\[[^\\]]*\\])?'
        assert re.findall(tag_pattern, ''.join(recovered)) == re.findall(tag_pattern, native)
        for tag in re.findall(tag_pattern, g['target']):
            controls[tag.split('[')[0]] += 1
        assert hashlib.sha256(g['target'].encode('utf8')).hexdigest() == layout[g['id']]['frozen_sha256']
        if g['kind'] in ('body', 'body_or_memo_extra'):
            maximum_native_page_bytes = max(maximum_native_page_bytes, len(font.encode(g['target'].replace('#Name[1]', '爱' * 8))) + 2 * max(len(recovered), len(g['records'])))
            assert len(layout[g['id']]['lines']) <= 3
            assert max(layout[g['id']]['stress_widths']) <= 416
            assert max(layout[g['id']]['native_visual_units']) <= 52
        verified += 1
    assert controls['#Name'] == 8515 and controls['#Kana'] == 57
    assert stable['branches'] == 121521
    assert maximum_native_page_bytes < 448
    report = dict(scripts=521, translated_groups_verified=verified, translated_objects_verified=len(targets), controls=dict(controls), maximum_native_message_buffer_bytes_stress=maximum_native_page_bytes, native_message_buffer_capacity_lower_bound=448, identities=stable, final_CPK_plaintext_sha256=hashlib.sha256((W / 'build/DATA0.disc.CPK').read_bytes()).hexdigest(), exact_frozen_wording_after_soft_break_removal=True, all_final_field_positions_checked=True, actual_font_encoding_roundtrip=True, all_dynamic_and_ruby_controls_exact=True, no_external_translation_API=True, runtime_tested=False)
    (W / 'build/final_script_readback.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report, indent=2))
if __name__ == '__main__':
    main()
