"""Rename embedded BMP subset families while retaining generated SDF resources."""
from pathlib import Path
import gc, io, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from build_fonts import OUT, SOURCE_WEIGHTS, derive_internal_names, font_sources, savejson, sha, replace_font_source
from fontTools.ttLib import TTFont
import UnityPy

def update():
    before_report = json.loads((OUT / 'font_build_report.json').read_text('utf8'))
    fonts, source_reports = font_sources()
    path = OUT / 'candidate/resources.assets'
    env = UnityPy.load(str(path))
    obs = {o.path_id: o for o in env.objects}
    original_hashes = {pid: sha(o.get_raw_data()) for pid, o in obs.items()}
    changed = []
    for pid, weight in SOURCE_WEIGHTS.items():
        o = obs[pid]
        evidence = replace_font_source(o, fonts[weight])
        old_info = next((x for x in before_report['sources'][weight]['objects'] if x['id'] == pid))
        evidence['old_font_sha256'] = old_info['old_font_sha256']
        evidence['old_data_bytes'] = old_info['old_data_bytes']
        source_reports[weight].setdefault('objects', []).append(evidence)
        changed.append(pid)
        print('renamed', pid, weight, len(fonts[weight]), flush=True)
    report = before_report.copy()
    report['sources'] = source_reports
    report['derived_internal_name_policy'] = 'SideZ WenKai; Light/Regular/Medium; only SFNT name table changed, copyright/license records retained'
    temp = OUT / 'candidate/resources.assets.renamed'
    temp.write_bytes(env.file.save())
    after = UnityPy.load(str(temp))
    after_obs = {o.path_id: o for o in after.objects}
    assert after_obs.keys() == obs.keys()
    for pid in obs:
        if pid not in changed:
            assert sha(after_obs[pid].get_raw_data()) == original_hashes[pid], pid
    for weight, r in source_reports.items():
        raw = fonts[weight]
        tt = TTFont(io.BytesIO(raw), lazy=True)
        names = {n.nameID: n.toUnicode() for n in tt['name'].names}
        assert names[1] == names[16] == 'SideZ WenKai' and names[2] == names[17] == weight
        assert names[6] == f'SideZWenKai-{weight}'
        for info in r['objects']:
            data = after_obs[info['id']].get_raw_data()
            start = info['raw_font_data_offset']
            size = struct.unpack_from('<I', data, start - 4)[0]
            assert data[start:start + size] == raw and sha(raw) == info['new_font_sha256']
        tt.close()
    after = None
    after_obs = None
    env = None
    obs = None
    gc.collect()
    savejson(OUT / 'font_build_report.renamed.json', report)
    result = dict(status='PASS', changed_font_objects=changed, untouched_objects=len(original_hashes) - len(changed), atlas_stream_sha256=sha((OUT / 'candidate/resources.assets.resS').read_bytes()), sources=source_reports, candidate_resources_sha256=sha(temp.read_bytes()))
    savejson(OUT / 'derived_name_acceptance.renamed.json', result)
    print('Internal family rename accepted', result['candidate_resources_sha256'], flush=True)
if __name__ == '__main__':
    update()
