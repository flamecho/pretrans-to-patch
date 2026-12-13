from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import gc
import hashlib
import sys
import zipfile
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK))
import build_release as b
from audit_punctuation_first import BASE, EXPECTED_SHA
FONT_DIR = WORK / 'build_v4/candidate-fonts'
CACHE = Path(__file__).resolve().parent / 'fonts'
FONT_BLOBS = {weight: (FONT_DIR / f'VinculumSansMN-{weight}-punctuation-v4.ttf').read_bytes() for weight in ('L', 'M', 'B', 'EB')}

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def object_key(obj):
    return (obj.assets_file.name, obj.path_id)

def verify_font_bundle(before, after, filename):
    source = b.UnityPy.load(before)
    result = b.UnityPy.load(after)
    old = {object_key(obj): obj for obj in source.objects}
    new = {object_key(obj): obj for obj in result.objects}
    assert set(old) == set(new), f'object identity changed: {filename}'
    fonts = []
    nonfont = 0
    for key, obj in old.items():
        target = new[key]
        assert obj.type.name == target.type.name
        if obj.type.name != 'Font':
            assert obj.get_raw_data() == target.get_raw_data(), (filename, key)
            nonfont += 1
            continue
        original_tree = obj.read_typetree()
        final_tree = target.read_typetree()
        weight = original_tree['m_Name'].rsplit('-', 1)[-1]
        assert weight in FONT_BLOBS, (filename, weight)
        old_blob = bytes(original_tree.pop('m_FontData'))
        new_blob = bytes(final_tree.pop('m_FontData'))
        assert original_tree == final_tree, f'non-glyph font fields changed: {filename}:{key}'
        assert new_blob == FONT_BLOBS[weight], f'runtime font differs from approved font: {filename}:{weight}'
        fonts.append({'asset_file': key[0], 'path_id': key[1], 'name': final_tree['m_Name'], 'weight': weight, 'old_font_sha256': digest(old_blob), 'font_sha256': digest(new_blob), 'font_bytes': len(new_blob), 'other_font_fields_unchanged': True})
    assert len(fonts) == 4, (filename, len(fonts))
    assert {row['weight'] for row in fonts} == set(FONT_BLOBS)
    return {'bundle': filename, 'object_count': len(old), 'font_objects': fonts, 'unchanged_nonfont_objects': nonfont, 'baseline_sha256': digest(before), 'release_sha256': digest(after)}

def patch_font_bundle(payload, filename):
    env = b.UnityPy.load(payload)
    fonts = 0
    for obj in env.objects:
        if obj.type.name != 'Font':
            continue
        tree = obj.read_typetree()
        weight = tree['m_Name'].rsplit('-', 1)[-1]
        assert weight in FONT_BLOBS, (filename, tree['m_Name'])
        tree['m_FontData'] = list(FONT_BLOBS[weight])
        obj.save_typetree(tree)
        fonts += 1
        del tree
    assert fonts == 4, (filename, fonts)
    assert len(env.files) == 1
    result = next(iter(env.files.values())).save(packer='original')
    del env
    gc.collect()
    report = verify_font_bundle(payload, result, filename)
    gc.collect()
    return (result, report)

def main():
    assert b.sha(BASE) == EXPECTED_SHA
    CACHE.mkdir(parents=True, exist_ok=True)
    reports = []
    with zipfile.ZipFile(BASE) as archive:
        for weight, blob in FONT_BLOBS.items():
            assert archive.read(f'fonts/VinculumSansMN-{weight}.ttf') == blob
        members = [name for name in archive.namelist() if name.startswith(b.PREFAB_PREFIX) and name.endswith('.jp')]
        assert len(members) == 10
        for name in members:
            print('Embedding approved fonts:', name.rsplit('/', 1)[-1], flush=True)
            path = CACHE / name.rsplit('/', 1)[-1]
            data = archive.read(name)
            if path.exists():
                report = verify_font_bundle(data, path.read_bytes(), name)
            else:
                result, report = patch_font_bundle(data, name)
                path.write_bytes(result)
                del result
            reports.append(report)
            gc.collect()
    b.save(CACHE / 'font_bundle_audit.json', {'baseline': str(BASE), 'baseline_sha256': EXPECTED_SHA, 'bundles': reports, 'embedded_font_objects': sum((len(r['font_objects']) for r in reports)), 'runtime_tested': False})
    b.log(_ptp_config.value('text_data_a0c505d5fe'))
if __name__ == '__main__':
    main()
