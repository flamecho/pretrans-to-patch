"""Patch ten Mincho-font data fields per accepted title, without touching text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import copy, json, zipfile
from pathlib import Path
from common import *
import UnityPy

def main():
    assert file_sha(SERIF) == SERIF_SHA
    serif = SERIF.read_bytes()
    provenance = read(ROOT / 'work/makai_temptation_ns_20261207/font_source_provenance.json')
    for key in KEYS:
        c = config(key)
        pre = read(c['work'] / 'preflight.json')
        assert pre['status'] == 'PASS'
        assert file_sha(c['baseline']) == c['baseline_sha256']
        assert not c['package'].exists()
        save(c['work'] / 'baseline_accepted_state.json', c['accepted_state'])
        spec = read(c['work'] / 'embedded_font_manifest.json')
        payload = {}
        changed = []
        count = 0
        with zipfile.ZipFile(c['baseline']) as z:
            baseline_manifest = json.loads(z.read('manifest.json'))
            for name in z.namelist():
                if name != 'manifest.json':
                    payload[name] = z.read(name)
        for bundle in spec['bundles']:
            source = payload[bundle['member']]
            assert sha(source) == bundle['baseline_sha256']
            selected = [r for r in bundle['fonts'] if r['name'] == 'FOT-TsukuMinPro-D']
            if not selected:
                bundle['candidate_sha256'] = sha(source)
                continue
            progress(f"《{c['label']}》写入宋体：{bundle['member'].rsplit('/', 1)[-1]}，只替换原筑紫明朝字体数据。")
            env = UnityPy.load(source)
            targets = {(r['serialized_file'], r['path_id']) for r in selected}
            found = set()
            for obj in env.objects:
                identity = (obj.assets_file.name, obj.path_id)
                if identity not in targets:
                    continue
                assert obj.type.name == 'Font'
                tree = obj.read_typetree()
                assert tree['m_Name'] == 'FOT-TsukuMinPro-D'
                tree['m_FontData'] = serif
                obj.save_typetree(tree)
                found.add(identity)
                count += 1
            assert found == targets
            value = env.file.save(packer='lz4')
            payload[bundle['member']] = value
            bundle['candidate_sha256'] = sha(value)
            changed.append(dict(member=bundle['member'], before_sha256=sha(source), after_sha256=sha(value), font_instances=len(found)))
        assert count == 10 and len(changed) == 10 and (sum((len(b['fonts']) for b in spec['bundles'])) == 54)
        oldreadme = payload.pop('使用说明.txt')
        payload['说明与许可/历史_v1.1.0_r3_使用说明.txt'] = oldreadme
        payload['说明与许可/思源宋体_LICENSE.txt'] = SOURCE_LICENSE.read_bytes()
        payload['说明与许可/本次宋体来源.json'] = (json.dumps(dict(source=provenance['serif'], subset_sha256=SERIF_SHA, approved_scheme='Temptation A, Source Han Serif SC SemiBold600; modified family Makai Serif SC', replaced_native_face='FOT-TsukuMinPro-D', other_fonts_unchanged=True), ensure_ascii=False, indent=2) + '\n').encode('utf8')
        limitation = _ptp_config.value('text_data_b9a139e202') if key == 'adoration' else '《魔性》姓/名各9字、宠物10字压力下，换字前后均无超宽。\n'
        note = f"《魔界王子と魅惑のナイトメア ～{c['label']}の口づけ～》简体中文补丁 v1.1.1 宋体A\n日期：2026-12-07；适用Nintendo Switch日文游戏1.0.0\nTitle ID：{c['title_id']}\nBuild ID：{c['build_id']}{_ptp_config.value('text_data_9b62174903')}{pre['required_count']}{_ptp_config.value('text_data_6b973039f5')}{limitation}{_ptp_config.value('text_data_f2305f4f0e')}"
        payload['使用说明.txt'] = note.encode('utf-8-sig')
        manifest = copy.deepcopy(baseline_manifest)
        previous = manifest.pop('font_approval', None)
        manifest.update(patch_version='1.1.1', packaging_revision=1, runtime_tested=False, baseline_package=dict(path=str(c['baseline']), sha256=c['baseline_sha256'], user_accepted=True), baseline_font_approval=previous, font_approval=dict(scheme='Same approved Temptation A primary serif600', authority='User explicitly requested both other titles use Source Han Serif', font_sha256=SERIF_SHA), revision_scope='Font-data-only; all CSV bytes and soft wraps unchanged', changed_font_instances=count)
        manifest['files'] = [dict(path=name, bytes=len(data), sha256=sha(data)) for name, data in sorted(payload.items())]
        manifest['payload_files'] = sum((n.startswith('atmosphere/') for n in payload))
        with zipfile.ZipFile(c['package'], 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, data in sorted(payload.items()):
                z.writestr(name, data)
            z.writestr('manifest.json', (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
        save(c['work'] / 'embedded_font_manifest.json', spec)
        pkg = dict(path=str(c['package']), sha256=file_sha(c['package']), bytes=c['package'].stat().st_size, baseline_sha256=c['baseline_sha256'], changed_font_instances=count, changed_bundles=changed, runtime_tested=False)
        save(c['work'] / 'candidate_package.json', pkg)
        progress(f"《{c['label']}》v1.1.1宋体候选封装完成；仅10份字体资源改变，全部脚本/软换行/IPS保留，开始独立封包核验。")
        print(json.dumps({k: v for k, v in pkg.items() if k != 'changed_bundles'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
