"""Read the actual Volonte ZIP and compare changed objects with the verified update."""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import re
import zipfile
import copy
import UnityPy

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def objects(env, standalone=False):
    return {('' if standalone else obj.assets_file.name, obj.path_id): obj for obj in env.objects}

def tag_signature(text):
    return Counter(re.findall('<tip=([^>]+)>', text))

def clean(text):
    return re.sub('<[^>]*>', '', text)

def script_check(old, new):
    stats = Counter()
    chars = set()
    assert set(old) == set(new)
    for k, before in old.items():
        after = new[k]
        if before.type.name != 'MonoBehaviour':
            assert before.get_raw_data() == after.get_raw_data()
            continue
        a, b = (before.read_typetree(), after.read_typetree())
        original = a['textMap']['idToText']
        patched = b['textMap']['idToText']
        assert original['keys'] == patched['keys']
        assert len(original['keys']) == len(set(original['keys'])) == len(patched['values'])
        structural = copy.deepcopy(a)
        from volonte_ui import localize_default_condition
        changed_conditions = localize_default_condition(structural)
        reference = {k: v for k, v in b.items() if k != 'textMap'}
        original_reference = {k: v for k, v in a.items() if k != 'textMap'}
        if original_reference != reference:
            assert {k: v for k, v in structural.items() if k != 'textMap'} == reference
            stats['localized_default_voice_conditions'] += changed_conditions
        assert {k: v for k, v in a['textMap'].items() if k != 'idToText'} == {k: v for k, v in b['textMap'].items() if k != 'idToText'}
        assert tag_signature(''.join(original['values'])) == tag_signature(''.join(patched['values']))
        assert sum((t.count('</tip>') for t in original['values'])) == sum((t.count('</tip>') for t in patched['values']))
        for source, target in zip(original['values'], patched['values']):
            if source != target:
                stats['changed_text_values'] += 1
                assert not any((c in target for c in '\x00\r\n'))
            chars.update((c for c in clean(target) if ord(c) >= 32 and c != '\ufeff'))
        stats['script_objects'] += 1
        stats['text_map_values'] += len(original['keys'])
        stats['managed_references'] += len(a['references']['RefIds'])
        stats['glossary_links'] += sum(tag_signature(''.join(patched['values'])).values())
    return (stats, chars)

def split_managed(text):
    return {line.split(':', 1)[0]: line.split(':', 1)[1].strip() for line in text.splitlines() if ':' in line and (not line.startswith(';'))}

def managed_check(old, new):
    stats = Counter()
    chars = set()
    assert set(old) == set(new)
    for k, before in old.items():
        after = new[k]
        if before.get_raw_data() == after.get_raw_data():
            continue
        assert before.type.name == 'TextAsset'
        a, b = (before.read_typetree(), after.read_typetree())
        assert a['m_Name'] in ('Tips', 'Script')
        source, target = (a.pop('m_Script'), b.pop('m_Script'))
        assert a == b
        if isinstance(source, bytes):
            source = source.decode('utf-8')
        if isinstance(target, bytes):
            target = target.decode('utf-8')
        assert not source.startswith(';') and (not target.startswith(';'))
        assert re.findall('\\r?\\n', source) == re.findall('\\r?\\n', target)
        orig, mod = (split_managed(source), split_managed(target))
        assert list(orig) == list(mod)
        changed = {key for key in orig if orig[key] != mod[key]}
        if a['m_Name'] == 'Tips':
            assert len(changed) == 47
            assert all((len(mod[key].split(' | ')) == 3 for key in mod))
            stats['translated_glossary_entries'] += len(changed)
        else:
            assert len(changed) == 57
            stats['translated_titles'] += len(changed)
        chars.update((c for v in mod.values() for c in clean(v) if ord(c) >= 32 and c != '\ufeff'))
    assert stats == {'translated_titles': 57, 'translated_glossary_entries': 47}
    return (stats, chars)

def font_check(old, new, required, atlas_size, ui_ids=None):
    assert set(old) == set(new)
    edited = {k for k in old if old[k].get_raw_data() != new[k].get_raw_data()}
    for key in ui_ids or ():
        assert key in edited
        a, b = (old[key].read_typetree(), new[key].read_typetree())
        assert 'm_text' in a and 'm_text' in b
        allowed = ui_ids[key] if isinstance(ui_ids, dict) else ('m_text',)
        for field in allowed:
            a.pop(field)
            b.pop(field)
        assert a == b
        edited.remove(key)
    fonts = []
    for key in edited:
        obj = new[key]
        if obj.type.name != 'MonoBehaviour':
            continue
        f = obj.read_typetree()
        if f.get('m_Name') == 'Volonte WenKai SDF':
            fonts.append((key, obj, f))
    (font_key, font, tree), = fonts
    previous = old[font_key].read_typetree()
    assert tree['m_AtlasTextures'] == previous['m_AtlasTextures']
    assert tree['m_FallbackFontAssetTable'] == previous['m_FallbackFontAssetTable']
    ref = tree['m_AtlasTextures'][0]
    assert ref['m_FileID'] == 0
    texture_key = (font.assets_file.name, ref['m_PathID'])
    assert texture_key in edited
    texture = new[texture_key].read_typetree()
    assert texture['m_TextureFormat'] == 1 and texture['m_MipCount'] == 1
    assert texture['m_StreamData']['size'] == 0
    assert (texture['m_Width'], texture['m_Height']) == atlas_size
    assert all((new[key].type.name == 'Material' for key in edited - {font_key, texture_key}))
    glyphs = {g['m_Index']: g for g in tree['m_GlyphTable']}
    indexed = {c['m_Unicode']: c['m_GlyphIndex'] for c in tree['m_CharacterTable']}
    assert len(glyphs) == len(indexed) == len(tree['m_CharacterTable'])
    assert set(indexed.values()) == set(glyphs)
    assert set(map(ord, required)) - set(indexed) <= {160, 8203}
    image = new[texture_key].read().image.getchannel('A')
    w, h = image.size
    assert (w, h) == atlas_size
    blanks = 0
    for code, index in indexed.items():
        g = glyphs[index]
        rect = g['m_GlyphRect']
        x = rect['m_X']
        y = h - rect['m_Y'] - rect['m_Height']
        xr = x + rect['m_Width']
        yr = y + rect['m_Height']
        assert 0 <= x <= xr <= w and 0 <= y <= yr <= h and (g['m_AtlasIndex'] == 0)
        extrema = image.crop((x, y, xr, yr)).getextrema() if xr > x and yr > y else None
        if not extrema or extrema[1] <= 128:
            assert chr(code).isspace() or code in (8203, 65279, 173), hex(code)
            blanks += 1
    return {'glyphs': len(indexed), 'blank_spacing_glyphs': blanks, 'pixel_sha256': sha(image.tobytes()), 'changed_materials': len(edited) - 2}

def verify(work, patch):
    source = json.loads((work / 'source_manifest.json').read_text('utf-8'))
    assert source['official_update'] and source['effective_version'] == 196608
    resources = work / 'resources'
    catalog = (resources / 'Data/StreamingAssets/aa/catalog.json').read_text('utf-8')
    originals = {row['name']: row['sha256'] for row in source['resources']}
    prefix = 'atmosphere/contents/' + source['application_id'] + '/romfs/'
    fonts = {}
    payload_hashes = {}
    with zipfile.ZipFile(patch) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names))
        report = json.loads(archive.read('校验报告.json'))
        assert report['patch_version'] == '0.4.0' and report['unmatched'] == [] and (report['runtime_tested'] is False)
        assert report['source_manifest'] == json.loads(archive.read('来源校验.json')) == source
        additions = json.loads(archive.read('新增补译.json'))
        assert additions == report['supplemental_translations'] and len(additions) == 1
        assert additions[0]['source'] == '名前' and additions[0]['translation'] == '姓名'
        manifest = {p: d for d, p in (row.split('  ', 1) for row in archive.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert set(manifest) == {n for n in names if n.startswith(prefix)} and len(manifest) == 5
        for member in manifest:
            rel = member.removeprefix(prefix)
            filename = Path(rel).name
            assert rel in originals and (filename == 'resources.assets' or filename in catalog), filename
            assert sha((resources / rel).read_bytes()) == originals[rel]
            payload_hashes[rel] = sha(archive.read(member))
            assert payload_hashes[rel] == manifest[member]
        script, = [m for m in manifest if '/naninovel-scripts_' in m]
        managed = prefix + 'Data/resources.assets'

        def compare(member, check, *args):
            old = UnityPy.load(str(resources / member.removeprefix(prefix)))
            new = UnityPy.load(archive.read(member))
            return check(objects(old, member == managed), objects(new, member == managed), *args)
        script_stats, script_chars = compare(script, script_check)
        managed_stats, managed_chars = compare(managed, managed_check)
        print('ZIP scripts and managed TextAssets PASS', dict(script_stats), dict(managed_stats), flush=True)
        for member in sorted(set(manifest) - {script, managed}):
            fonts[member.removeprefix(prefix)] = compare(member, font_check, script_chars | managed_chars, tuple(report['atlas']))
            print('ZIP font atlas PASS', Path(member).name, fonts[member.removeprefix(prefix)], flush=True)
        assert len(fonts) == 3 and all((f['glyphs'] == report['sdf_glyphs'] for f in fonts.values()))
        assert len({f['pixel_sha256'] for f in fonts.values()}) == 1
    with patch.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    return {'archive_sha256': digest, 'archive_bytes': patch.stat().st_size, 'script': dict(script_stats), 'managed': dict(managed_stats), 'font': fonts, 'payload_sha256': payload_hashes, 'runtime_tested': False}
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('patch', type=Path)
    a = p.parse_args()
    result = verify(a.work, a.patch)
    (a.work / 'zip_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('ZIP independent verification PASS', result['archive_sha256'], flush=True)
