"""Independently compare the final ordinary-dialogue repair against v0.6.1."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import base64
import copy
import hashlib
import json
import struct
import zipfile
import UnityPy
from unity_addressables_catalog import bundle_crc, extra_records
WORK = Path(__file__).resolve().parents[1] / _ptp_config.value('input_0e798c427c')
PREFIX = 'atmosphere/contents/0100B1C01E09C000/romfs/'

def main():
    path = WORK / 'repair_v0.7.0.zip'
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(WORK / 'repair_v0.6.1.zip') as baseline:
        assert z.testzip() is None
        payload = {n[len(PREFIX):]: z.read(n) for n in z.namelist() if n.startswith(PREFIX)}
        old = {n[len(PREFIX):]: baseline.read(n) for n in baseline.namelist() if n.startswith(PREFIX)}
        assert set(payload) == set(old) and len(payload) == 6
        sums = {n: h for h, n in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert sums == {PREFIX + n: hashlib.sha256(b).hexdigest() for n, b in payload.items()}
        printer, = [n for n in payload if '/naninovel-textprinters_' in n]
        for name in payload:
            if name not in (printer, 'Data/StreamingAssets/aa/catalog.json'):
                assert payload[name] == old[name], name
        a = {o.path_id: o for o in UnityPy.load(old[printer]).objects}
        b = {o.path_id: o for o in UnityPy.load(payload[printer]).objects}
        font_id = 1862729729
        paginators = (1862729730, 1862729731)
        assert set(b) - set(a) == {font_id, *paginators} and (not set(a) - set(b))
        scripts = {o.path_id: o.read_typetree()['m_ClassName'] for o in b.values() if o.type.name == 'MonoScript'}
        allowed = set()
        text_ids = (-5356106797894986303, -2599164453571247021)
        source_sizes = set()
        for tid, paginator in zip(text_ids, paginators):
            at = a[tid].read_typetree()
            bt = b[tid].read_typetree()
            expected = {'m_fontSize': 60.0, 'm_fontSizeBase': 60.0, 'm_enableAutoSizing': 0, 'm_fontSizeMin': 30.0, 'm_fontSizeMax': 60.0, 'm_overflowMode': 5}
            assert bt['m_enableWordWrapping'] == 1
            for field, value in expected.items():
                assert bt[field] == value
                bt[field] = at[field]
            assert at == bt
            allowed.add(tid)
            go_id = at['m_GameObject']['m_PathID']
            old_go = a[go_id].read_typetree()
            new_go = b[go_id].read_typetree()
            assert new_go['m_Component'][-1] == {'component': {'m_FileID': 0, 'm_PathID': paginator}}
            new_go['m_Component'].pop()
            assert old_go == new_go
            allowed.add(go_id)
            pg = b[paginator].read_typetree()
            assert pg['m_GameObject']['m_PathID'] == go_id and pg['text']['m_PathID'] == tid
            assert pg['m_Enabled'] == 1 and scripts[pg['m_Script']['m_PathID']] == 'RevealPaginator'
            panel_id, = [pid for pid, obj in a.items() if obj.type.name == 'MonoBehaviour' and obj.read_typetree().get('revealableText', {}).get('m_PathID') == tid]
            pa = a[panel_id].read_typetree()
            pb = b[panel_id].read_typetree()
            selected = [c for c in pb['fontChangeConfiguration'] if c['Object']['m_PathID'] == go_id]
            assert len(selected) == 1 and selected[0]['FontSizes']['m_PathID'] == font_id
            old_selected = next((c for c in pa['fontChangeConfiguration'] if c['Object']['m_PathID'] == go_id))
            source_sizes.add(old_selected['FontSizes']['m_PathID'])
            selected[0]['FontSizes'] = copy.deepcopy(old_selected['FontSizes'])
            assert pa == pb
            allowed.add(panel_id)
        source_font, = source_sizes
        af = a[source_font].read_typetree()
        bf = b[font_id].read_typetree()
        assert bf['Sizes'] == [38, -1, 60, 68]
        bf['Sizes'] = af['Sizes']
        bf['m_Name'] = af['m_Name']
        assert af == bf
        for tid in (-6498413229978309178, -6133769363328790633):
            at = a[tid].read_typetree()
            bt = b[tid].read_typetree()
            assert bt['m_fontSize'] == bt['m_fontSizeBase'] == 40
            bt['m_fontSize'] = at['m_fontSize']
            bt['m_fontSizeBase'] = at['m_fontSizeBase']
            assert at == bt
            allowed.add(tid)
        preload_count = 0
        for pid, obj in a.items():
            if obj.type.name != 'AssetBundle':
                continue
            at = obj.read_typetree()
            bt = b[pid].read_typetree()
            old_table = at['m_PreloadTable']
            new_table = bt['m_PreloadTable']
            assert new_table[:len(old_table)] == old_table
            for (ak, av), (bk, bv) in zip(at['m_Container'], bt['m_Container']):
                assert ak == bk
                if av == bv:
                    continue
                aa = old_table[av['preloadIndex']:av['preloadIndex'] + av['preloadSize']]
                bb = new_table[bv['preloadIndex']:bv['preloadIndex'] + bv['preloadSize']]
                assert bb[:len(aa)] == aa and len(bb) == len(aa) + 2
                extras = {q['m_PathID'] for q in bb[len(aa):]}
                assert font_id in extras and len(extras.intersection(paginators)) == 1
                bv['preloadIndex'] = av['preloadIndex']
                bv['preloadSize'] = av['preloadSize']
                preload_count += 1
            bt['m_PreloadTable'] = old_table
            assert at == bt
            allowed.add(pid)
        assert preload_count == 2
        actual_changed = {pid for pid in a if a[pid].get_raw_data() != b[pid].get_raw_data()}
        assert actual_changed == allowed
        report = json.loads(z.read('校验报告.json'))
        assert report['patch_version'] == '0.7.0' and report['runtime_tested'] is False
        catalog = json.loads(payload['Data/StreamingAssets/aa/catalog.json'])
        options = {r['value']['m_Hash']: r['value'] for r in extra_records(base64.b64decode(catalog['m_ExtraDataString']))}
        for row in report['addressables_catalog_repair']:
            name = row['path']
            key = Path(name).stem.rsplit('_', 1)[-1]
            assert options[key]['m_Crc'] == bundle_crc(payload[name]) == row['output_crc32']
            assert options[key]['m_BundleSize'] == len(payload[name]) == row['output_size']
        assert len(report['addressables_catalog_repair']) == 4
        result = {'ordinary_dialogue_components': 2, 'actual_default_font_size': 60, 'auto_shrinking_disabled': True, 'nameplate_configuration_preserved': True, 'native_paginator_dependencies': preload_count, 'added_objects': 3, 'unchanged_existing_objects': len(a) - len(allowed), 'catalog_crc_checks': 4, 'zip_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'runtime_tested': False}
        (WORK / 'repair_v070_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
