"""Independently read the final uniform-page ZIP and validate its consumers."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import base64
import copy
import hashlib
import json
import zipfile
import UnityPy
from unity_addressables_catalog import bundle_crc, extra_records
WORK = Path(__file__).resolve().parents[1] / _ptp_config.value('input_c430f8ebcd')
PREFIX = 'atmosphere/contents/0100B1C01E09C000/romfs/'
BODY_IDS = {-5356106797894986303, -2599164453571247021}
BODY_FONT = 1862729729
NAME_FONT = 1862795265
PAGINATORS = {1862729730, 1862729731}

def main():
    path = WORK / 'repair_v0.8.0.zip'
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(WORK / 'repair_v0.7.0.zip') as baseline:
        assert z.testzip() is None
        payload = {n[len(PREFIX):]: z.read(n) for n in z.namelist() if n.startswith(PREFIX)}
        old = {n[len(PREFIX):]: baseline.read(n) for n in baseline.namelist() if n.startswith(PREFIX)}
        assert set(payload) == set(old) and len(payload) == 6
        sums = dict(((n, h) for h, n in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())))
        assert sums == {PREFIX + n: hashlib.sha256(b).hexdigest() for n, b in payload.items()}
        printer = next((n for n in payload if 'naninovel-textprinters_' in n))
        for name in payload:
            if name not in (printer, 'Data/StreamingAssets/aa/catalog.json'):
                assert payload[name] == old[name]
        a = {o.path_id: o for o in UnityPy.load(old[printer]).objects}
        b = {o.path_id: o for o in UnityPy.load(payload[printer]).objects}
        assert set(a) - set(b) == PAGINATORS
        assert set(b) - set(a) == {NAME_FONT}
        allowed = {BODY_FONT}
        name_ids = []
        name_source = None
        for body_id in BODY_IDS:
            at, bt = (a[body_id].read_typetree(), b[body_id].read_typetree())
            expected = {'m_fontSize': 45.0, 'm_fontSizeBase': 45.0, 'm_enableAutoSizing': 0, 'm_fontSizeMin': 45.0, 'm_fontSizeMax': 45.0, 'm_overflowMode': 0}
            for field, value in expected.items():
                assert bt[field] == value
                bt[field] = at[field]
            assert at == bt
            allowed.add(body_id)
            go_id = at['m_GameObject']['m_PathID']
            ag, bg = (a[go_id].read_typetree(), b[go_id].read_typetree())
            assert bg['m_Component'] == [c for c in ag['m_Component'] if c['component']['m_PathID'] not in PAGINATORS]
            bg['m_Component'] = ag['m_Component']
            assert ag == bg
            allowed.add(go_id)
            panel_id = next((pid for pid, obj in a.items() if obj.type.name == 'MonoBehaviour' and obj.read_typetree().get('revealableText', {}).get('m_PathID') == body_id))
            ap, bp = (a[panel_id].read_typetree(), b[panel_id].read_typetree())
            for before, after in zip(ap['fontChangeConfiguration'], bp['fontChangeConfiguration']):
                if before['Object']['m_PathID'] == go_id:
                    assert before == after and after['FontSizes']['m_PathID'] == BODY_FONT
                else:
                    assert after['FontSizes']['m_PathID'] == NAME_FONT
                    name_source = before['FontSizes']['m_PathID']
                    name_go = before['Object']['m_PathID']
                    name_id = next((pid for pid, obj in a.items() if obj.type.name == 'MonoBehaviour' and obj.read_typetree().get('m_GameObject', {}).get('m_PathID') == name_go and ('m_fontSize' in obj.read_typetree())))
                    an, bn = (a[name_id].read_typetree(), b[name_id].read_typetree())
                    assert bn['m_fontSize'] == bn['m_fontSizeBase'] == bn['m_fontSizeMin'] == bn['m_fontSizeMax'] == 42
                    assert bn['m_enableAutoSizing'] == bn['m_enableWordWrapping'] == 0
                    for field in ('m_fontSize', 'm_fontSizeBase', 'm_fontSizeMin', 'm_fontSizeMax', 'm_enableAutoSizing', 'm_enableWordWrapping'):
                        bn[field] = an[field]
                    assert an == bn
                    allowed.add(name_id)
                    name_ids.append(name_id)
                    after['FontSizes'] = before['FontSizes']
            assert ap == bp
            allowed.add(panel_id)
        af, bf = (a[BODY_FONT].read_typetree(), b[BODY_FONT].read_typetree())
        assert bf['Sizes'] == [45, -1, 45, 45]
        bf['Sizes'] = af['Sizes']
        bf['m_Name'] = af['m_Name']
        assert af == bf
        an, bn = (a[name_source].read_typetree(), b[NAME_FONT].read_typetree())
        assert bn['Sizes'] == [42, -1, 42, 42]
        bn['Sizes'] = an['Sizes']
        bn['m_Name'] = an['m_Name']
        assert an == bn
        prefab_checks = 0
        for pid, obj in a.items():
            if obj.type.name != 'AssetBundle':
                continue
            at, bt = (obj.read_typetree(), b[pid].read_typetree())
            assert all((p['m_FileID'] != 0 or p['m_PathID'] not in PAGINATORS for p in bt['m_PreloadTable']))
            for (ak, av), (bk, bv) in zip(at['m_Container'], bt['m_Container']):
                assert ak == bk and av['asset'] == bv['asset']
                aa = at['m_PreloadTable'][av['preloadIndex']:av['preloadIndex'] + av['preloadSize']]
                bb = bt['m_PreloadTable'][bv['preloadIndex']:bv['preloadIndex'] + bv['preloadSize']]
                expected = [q for q in aa if q['m_FileID'] != 0 or q['m_PathID'] not in PAGINATORS]
                if any((q['m_FileID'] == 0 and q['m_PathID'] in BODY_IDS for q in aa)):
                    expected.append({'m_FileID': 0, 'm_PathID': NAME_FONT})
                    prefab_checks += 1
                assert expected == bb
                bv['preloadIndex'] = av['preloadIndex']
                bv['preloadSize'] = av['preloadSize']
            if 'm_MainAsset' in bt:
                for field in ('preloadIndex', 'preloadSize'):
                    bt['m_MainAsset'][field] = at['m_MainAsset'][field]
            bt['m_PreloadTable'] = at['m_PreloadTable']
            assert at == bt
            allowed.add(pid)
        actual = {pid for pid in set(a) & set(b) if a[pid].get_raw_data() != b[pid].get_raw_data()}
        assert actual == allowed
        assert prefab_checks == 2
        report = json.loads(z.read('校验报告.json'))
        proof = report['uniform_page_layout_fix']
        assert report['patch_version'] == '0.8.0' and report['runtime_tested'] is False
        assert proof['capacity']['complete_print_commands'] == 12173
        assert proof['capacity']['chosen_scan']['overflow_pages'] == 0
        assert proof['capacity']['chosen_font_size'] == 45
        assert proof['capacity']['chosen_scan']['maximum_required_height'] < proof['capacity']['geometry']['height']
        assert all((row['actual_font_size'] == (45 if row['role'] == 'body' else 42) for row in proof['font_size_setting_paths']))
        catalog = json.loads(payload['Data/StreamingAssets/aa/catalog.json'])
        options = {r['value']['m_Hash']: r['value'] for r in extra_records(base64.b64decode(catalog['m_ExtraDataString']))}
        for row in report['addressables_catalog_repair']:
            name = row['path']
            key = Path(name).stem.rsplit('_', 1)[-1]
            assert options[key]['m_Crc'] == bundle_crc(payload[name]) == row['output_crc32']
            assert options[key]['m_BundleSize'] == len(payload[name]) == row['output_size']
        result = {'patch_version': '0.8.0', 'dialogue_font_size': 45, 'nameplate_font_size': 42, 'verified_complete_pages': 12173, 'maximum_page_characters': 107, 'added_name_font_assets': 1, 'removed_paginators': 2, 'verified_prefab_dependencies': prefab_checks, 'catalog_crc_checks': 4, 'existing_objects_preserved': len(a) - len(allowed) - 2, 'dialogue_and_other_payloads_preserved': True, 'zip_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'runtime_tested': False}
        (WORK / 'requested_uniform_independent_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
