"""Translate Volonte's real Naninovel text maps and rebuild Japanese TMP SDF assets."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
import argparse
import copy
import hashlib
import json
import math
import re
import sqlite3
import unicodedata
import zipfile
import UnityPy
import numpy as np
from scipy.ndimage import distance_transform_edt
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from UnityPy.export.Texture2DConverter import image_to_texture2d
from unity_addressables_catalog import patch_catalog
from volonte_ui import patch_resources, localize_static_ui, localize_default_condition, NAMES, UI, DEFAULT_TARGET

def clean(s):
    return re.sub('<[^>]*>', '', s).replace('\r', '').replace('\n', '')

def canonical(s):
    s = clean(s).replace('{g_name}', 'フィエナ').replace('{name}', 'フィエナ')
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', s))
SOURCE_SPELLINGS = _ptp_config.value('source_spellings_fd3773abc0')
SUPPLEMENTAL_TRANSLATIONS = _ptp_config.value('supplemental_translations_0d77653002')
REVIEWED_GLOSSARY_TERMS = _ptp_config.value('reviewed_glossary_terms_e84fa3ab9d')

def aligned_glossary(source, translation):
    original_translation = translation
    for argument in re.findall('<tip=("[^"]+"|[^ >]+)>', source):
        key = argument.strip('"')
        term = REVIEWED_GLOSSARY_TERMS.get(key)
        if not term or term not in translation:
            return None
        translation = translation.replace(term, f'<tip={argument}>' + term + '</tip>', 1)
    assert clean(translation) == clean(original_translation)
    assert re.findall('<tip=("[^"]+"|[^ >]+)>', translation) == re.findall('<tip=("[^"]+"|[^ >]+)>', source)
    return translation

def lookup(source, tables, counts, supplemented=None):
    vals = tables[0].get(source) or tables[0].get(clean(source)) or tables[1].get(canonical(source))
    if vals:
        return vals
    candidates = set()
    for before, after in SOURCE_SPELLINGS:
        if before not in source:
            continue
        found = tables[1].get(canonical(source.replace(before, after)), set())
        candidates.update(found)
    if len(candidates) == 1:
        counts['reviewed_spelling_matches'] += 1
        return candidates
    if source in SUPPLEMENTAL_TRANSLATIONS:
        counts['supplemental_text_map_values'] += 1
        if supplemented is not None:
            supplemented.add(source)
        return {SUPPLEMENTAL_TRANSLATIONS[source]}
    return None

def translations(path):
    exact, norm = (defaultdict(set), defaultdict(set))
    with zipfile.ZipFile(path) as z:
        name, = [n for n in z.namelist() if n.endswith('.sqlite')]
        db = sqlite3.connect(':memory:')
        db.deserialize(z.read(name))
        for source, mt, origin in db.execute('select source,machineTrans,origin from artificialtrans'):
            tr = json.loads(mt or '{}').get('rengong')
            if not isinstance(tr, str) or not tr.strip():
                continue
            for key in {source, origin} - {None, ''}:
                exact[key].add(tr)
                norm[canonical(key)].add(tr)
        db.close()
    return (exact, norm)

def patch_scripts(path, tables, title_keys=None, supplemented=None):
    env = UnityPy.load(str(path))
    counts = Counter()
    missing = []
    chars = set()
    expected = {}
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        d = obj.read_typetree()
        tm = d['textMap']['idToText']
        changed = False
        original = dict(zip(tm['keys'], tm['values']))
        positions = {key: i for i, key in enumerate(tm['keys'])}
        protected = set()
        for ref in d['references']['RefIds']:
            if ref['type']['class'] != 'PrintText':
                continue
            parts = ref['data']['Text']['raw']['parts']
            dynamic = [p for p in parts if p['expression']]
            if not dynamic:
                continue
            ids = [p['id'] for p in parts if p['id']]
            if not ids:
                counts['indirect_title_messages'] += 1
                if title_keys is not None:
                    title_keys.update((p['expression'] for p in dynamic))
                continue
            protected.update(ids)
            counts['dynamic_messages'] += 1
            if any((p['expression'] != 'g_name' for p in dynamic)):
                missing.append({'script': d['m_Name'], 'ids': ids, 'reason': 'unsupported dynamic expression'})
                continue
            source = ''.join(('フィエナ' if p['expression'] else original.get(p['id'], p['text']) for p in parts))
            vals = lookup(source, tables, counts, supplemented)
            if not vals or len(vals) != 1:
                missing.append({'script': d['m_Name'], 'ids': ids, 'source': source, 'reason': 'dynamic message translation not unique'})
                counts['unmatched_dynamic_messages'] += 1
                continue
            tr, = vals
            if '<tip=' in source:
                aligned = aligned_glossary(source, tr)
                if aligned is None:
                    missing.append({'script': d['m_Name'], 'ids': ids, 'source': source, 'reason': 'dynamic glossary alignment needs review'})
                    counts['unmatched_dynamic_messages'] += 1
                    continue
                tr = aligned
                counts['dynamic_glossary_links_preserved'] += 1
            segments = tr.split('菲耶娜')
            if len(segments) != len(dynamic) + 1 or any((c in tr for c in '\r\n\x00')):
                missing.append({'script': d['m_Name'], 'ids': ids, 'source': source, 'reason': 'dynamic name alignment needs review'})
                counts['unmatched_dynamic_messages'] += 1
                continue
            runs = [[]]
            for p in parts:
                if p['expression']:
                    runs.append([])
                elif p['id']:
                    runs[-1].append(p['id'])
                elif p['text']:
                    raise ValueError('Unexpected inline literal in dynamic message')
            if any((segment and (not run) for segment, run in zip(segments, runs))):
                missing.append({'script': d['m_Name'], 'ids': ids, 'source': source, 'reason': 'translated run has no text map slot'})
                counts['unmatched_dynamic_messages'] += 1
                continue
            for segment, run in zip(segments, runs):
                for j, key in enumerate(run):
                    tm['values'][positions[key]] = segment if j == 0 else ''
            assert '菲耶娜'.join((''.join((tm['values'][positions[key]] for key in run)) for run in runs)) == tr
            counts['matched_dynamic_messages'] += 1
            counts['dynamic_text_map_values'] += sum((bool(re.search('[\u3040-ヿ一-鿿]', original[key])) for key in ids))
            changed = True
        for i, s in enumerate(tm['values']):
            if tm['keys'][i] in protected:
                chars.update(map(ord, clean(s)))
                continue
            if not clean(s).strip():
                continue
            if not re.search('[\u3040-ヿ一-鿿]', s):
                chars.update(map(ord, clean(s)))
                continue
            counts['eligible_text_map_values'] += 1
            vals = lookup(s, tables, counts, supplemented)
            if vals and len(vals) == 1:
                tr, = vals
                if any((ch in tr for ch in '\r\n\x00')):
                    vals = None
            if vals and len(vals) == 1:
                leading = re.match('^(?:<space=[^>]+>)+', s)
                if leading:
                    tr = leading[0] + tr
                tips = re.findall('<tip=("[^"]+"|[^ >]+)>', s)
                if tips:
                    if len(set(tips)) == 1:
                        tr = f'<tip={tips[0]}>' + tr + '</tip>'
                        counts['glossary_links_preserved'] += 1
                    else:
                        aligned = aligned_glossary(s, tr)
                        if aligned is None:
                            counts['multi_tip_preserved_original'] += 1
                            missing.append({'script': d['m_Name'], 'id': tm['keys'][i], 'source': s, 'reason': 'multiple glossary spans need alignment'})
                            chars.update(map(ord, clean(s)))
                            continue
                        tr = aligned
                        counts['multi_tip_links_preserved'] += 1
                tm['values'][i] = tr
                changed = True
                counts['matched_text_map_values'] += 1
            else:
                missing.append({'script': d['m_Name'], 'id': tm['keys'][i], 'source': s})
                counts['unmatched_text_map_values'] += 1
            chars.update(map(ord, clean(tm['values'][i])))
        n = localize_default_condition(d)
        counts['default_name_voice_conditions'] += n
        if changed or n:
            obj.save_typetree(d)
        expected[obj.path_id] = d
    out = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(out)
    for o in check.objects:
        if o.type.name == 'MonoBehaviour':
            assert o.read_typetree() == expected[o.path_id]
    return (out, counts, missing, chars)

def patch_managed(path, tables, title_keys, counts):
    """Translate referenced narrative titles and the 47 structured glossary entries."""
    env = UnityPy.load(str(path))
    chars = set()
    seen = set()
    expected = {}
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        data = obj.read_typetree()
        name = data.get('m_Name')
        if name not in ('Script', 'Tips'):
            continue
        text = data['m_Script']
        if isinstance(text, bytes):
            text = text.decode('utf-8')
        if text.lstrip().startswith('; Japanese <ja> to English <en>'):
            continue
        changed = False
        lines = []
        for line in text.splitlines(keepends=True):
            match = re.fullmatch('([^:\\r\\n]+:[ \\t]*)([^\\r\\n]*)(\\r?\\n)?', line)
            if not match:
                lines.append(line)
                continue
            prefix, value, ending = match.groups()
            key = prefix.split(':', 1)[0]
            if name == 'Script' and key in title_keys:
                vals = lookup(value, tables, Counter())
                if not vals or len(vals) != 1:
                    raise ValueError('Unmatched narrative title: ' + key)
                translated, = vals
                seen.add(key)
                counts['managed_titles_translated'] += 1
            elif name == 'Tips':
                term, category, description = [s.strip() for s in value.split('|')]
                term = re.sub('\\([\\u3040-\\u30ff]+\\)', '', term)
                vals = lookup(f'【{term}】{description}', tables, Counter())
                if not vals or len(vals) != 1:
                    raise ValueError('Unmatched glossary entry: ' + key)
                translated, = vals
                gloss = re.fullmatch('【([^】]+)】(.+)', translated)
                if not gloss:
                    raise ValueError('Invalid supplied glossary translation: ' + key)
                category = _ptp_config.value('text_mapping_8a330ce5f5')[category]
                translated = gloss[1] + ' | ' + category + ' | ' + gloss[2]
                counts['managed_glossary_translated'] += 1
            else:
                lines.append(line)
                chars.update(map(ord, clean(value)))
                continue
            if any((c in translated for c in '\r\n\x00')):
                raise ValueError('Invalid managed text control')
            lines.append(prefix + translated + (ending or ''))
            chars.update(map(ord, clean(translated)))
            changed = True
        if changed:
            data['m_Script'] = ''.join(lines)
            obj.save_typetree(data)
            expected[obj.path_id] = data
    assert seen == title_keys, (title_keys - seen, seen - title_keys)
    assert counts['managed_glossary_translated'] == 47
    out = next(iter(env.files.values())).save()
    check = UnityPy.load(out)
    for obj in check.objects:
        if obj.path_id in expected:
            assert obj.read_typetree() == expected[obj.path_id]
    return (out, chars)

def sdf_atlas(font_path, codes):
    font = ImageFont.truetype(str(font_path), 64)
    with TTFont(font_path) as ft:
        cmap = ft.getBestCmap()
        units = ft['head'].unitsPerEm
        asc = ft['hhea'].ascent
        desc = ft['hhea'].descent
        gap = ft['hhea'].lineGap
    missing = codes - set(cmap) - {8203, 65279, 160}
    if missing:
        raise ValueError('Missing font glyphs: ' + repr(''.join(map(chr, sorted(missing)))))
    codes = sorted(codes & set(cmap))
    width = 8192
    pad = 9
    cellw = 88
    cellh = 100
    cols = width // cellw
    height = 1 << math.ceil(math.log2(math.ceil(len(codes) / cols) * cellh))
    assert height <= 8192, (len(codes), height)
    atlas = Image.new('L', (width, height))
    glyphs = []
    characters = []
    for i, code in enumerate(codes):
        x = i % cols * cellw
        y = i // cols * cellh
        left, top, right, bottom = font.getbbox(chr(code), anchor='ls')
        gw, gh = (right - left, bottom - top)
        assert gw + 2 * pad <= cellw and gh + 2 * pad <= cellh, (hex(code), gw, gh)
        patch = Image.new('L', (max(1, gw + 2 * pad), max(1, gh + 2 * pad)))
        ImageDraw.Draw(patch).text((pad - left, pad - top), chr(code), font=font, fill=255, anchor='ls')
        mask = np.array(patch) >= 128
        if mask.any():
            sdf = distance_transform_edt(mask) - distance_transform_edt(~mask)
            data = np.clip(127.5 + sdf * (127.5 / pad), 0, 255).astype('uint8')
            patch = Image.fromarray(data)
            atlas.paste(patch, (x, y))
        gid = i + 1
        glyphs.append({'m_Index': gid, 'm_Metrics': {'m_Width': float(gw), 'm_Height': float(gh), 'm_HorizontalBearingX': float(left), 'm_HorizontalBearingY': float(-top), 'm_HorizontalAdvance': float(font.getlength(chr(code)))}, 'm_GlyphRect': {'m_X': x + pad, 'm_Y': height - y - pad - gh, 'm_Width': gw, 'm_Height': gh}, 'm_Scale': 1.0, 'm_AtlasIndex': 0, 'm_ClassDefinitionType': 0})
        characters.append({'m_ElementType': 1, 'm_Unicode': code, 'm_GlyphIndex': gid, 'm_Scale': 1.0})
    face = {'m_FaceIndex': 0, 'm_FamilyName': 'Volonte WenKai', 'm_StyleName': 'Regular', 'm_PointSize': 64, 'm_Scale': 1.0, 'm_UnitsPerEM': units, 'm_LineHeight': (asc - desc + gap) * 64 / units, 'm_AscentLine': asc * 64 / units, 'm_CapLine': float(-font.getbbox('H', anchor='ls')[1]), 'm_MeanLine': float(-font.getbbox('x', anchor='ls')[1]), 'm_Baseline': 0.0, 'm_DescentLine': desc * 64 / units, 'm_SuperscriptOffset': asc * 64 / units, 'm_SuperscriptSize': 0.5, 'm_SubscriptOffset': desc * 64 / units, 'm_SubscriptSize': 0.5, 'm_UnderlineOffset': -6.0, 'm_UnderlineThickness': 2.0, 'm_StrikethroughOffset': 20.0, 'm_StrikethroughThickness': 2.0, 'm_TabWidth': float(font.getlength(' '))}
    return (atlas, glyphs, characters, face)

def font_bundle(path, atlas, glyphs, characters, face, counts, tables=None, ui_events=None):
    env = UnityPy.load(str(path))
    changed = False
    found = []
    if tables is not None:
        localize_static_ui(env, tables, lookup, counts, ui_events)
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            d = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' not in d or 'NotoSerifCJK' not in d.get('m_Name', ''):
            continue
        txref = d['m_AtlasTextures'][0]
        assert txref['m_FileID'] == 0
        tx = obj.assets_file.objects[txref['m_PathID']]
        td = tx.read_typetree()
        rgba = Image.new('RGBA', atlas.size, (255, 255, 255, 255))
        rgba.putalpha(atlas)
        encoded, fmt = image_to_texture2d(rgba, 1, tx.platform, td.get('m_PlatformBlob'))
        td.update({'m_Width': atlas.width, 'm_Height': atlas.height, 'm_CompleteImageSize': len(encoded), 'm_TextureFormat': int(fmt), 'm_MipCount': 1, 'image data': encoded, 'm_StreamData': {'offset': 0, 'size': 0, 'path': ''}})
        tx.save_typetree(td)
        d.update({'m_Name': 'Volonte WenKai SDF', 'm_FaceInfo': copy.deepcopy(face), 'm_GlyphTable': glyphs, 'm_CharacterTable': characters, 'm_AtlasWidth': atlas.width, 'm_AtlasHeight': atlas.height, 'm_AtlasPadding': 9, 'm_AtlasPopulationMode': 0, 'm_UsedGlyphRects': [], 'm_FreeGlyphRects': [], 'm_FontFeatureTable': {'m_GlyphPairAdjustmentRecords': []}})
        obj.save_typetree(d)
        changed = True
        found.append((obj.path_id, tx.path_id))
        counts['font_assets_rebuilt'] += 1
        for o in env.objects:
            if o.type.name != 'Material':
                continue
            mat = o.read_typetree()
            saved = mat.get('m_SavedProperties', {})
            matches = False
            for key, val in saved.get('m_TexEnvs', []):
                if key == '_MainTex' and val['m_Texture']['m_PathID'] == tx.path_id:
                    matches = True
            if matches:
                for j, (key, val) in enumerate(saved.get('m_Floats', [])):
                    if key == '_TextureWidth':
                        saved['m_Floats'][j] = (key, float(atlas.width))
                    elif key == '_TextureHeight':
                        saved['m_Floats'][j] = (key, float(atlas.height))
                    elif key == '_GradientScale':
                        saved['m_Floats'][j] = (key, 10.0)
                o.save_typetree(mat)
    if not changed:
        return None
    packed = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(packed)
    objects = {o.path_id: o for o in check.objects}
    for fontid, txid in found:
        new = objects[fontid].read_typetree()
        assert new['m_CharacterTable'] == characters and new['m_GlyphTable'] == glyphs
        assert objects[txid].read().image.getchannel('A').tobytes() == atlas.tobytes()
    return packed

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'db', 'font', 'output'):
        ap.add_argument(name, type=Path)
    a = ap.parse_args()
    resources = a.root / 'resources'
    bundles = resources / 'Data/StreamingAssets/aa/Switch'
    if a.output.exists():
        raise FileExistsError('Refuse to overwrite existing patch: ' + str(a.output))
    source_manifest = json.loads((a.root / 'source_manifest.json').read_text('utf-8'))
    assert source_manifest['official_update'] and source_manifest['effective_version'] == 196608
    assert source_manifest['cnmt_program_hashes'] == source_manifest['ivfc_dependencies'] == 'PASS'
    assert source_manifest['application_id'] == '0100B1C01E09C000'
    for item in source_manifest['resources']:
        assert hashlib.sha256((resources / item['name']).read_bytes()).hexdigest() == item['sha256']
    a.output.parent.mkdir(parents=True, exist_ok=True)
    script, = bundles.glob('naninovel-scripts*')
    assert script.name.endswith('0448084b487c0c10f5d4c66d40bc5c42.bundle')
    tables = translations(a.db)
    title_keys = set()
    supplemented = set()
    payload = {}
    data, counts, missing, chars = patch_scripts(script, tables, title_keys, supplemented)
    payload[script.relative_to(resources).as_posix()] = data
    if missing:
        raise ValueError('Unmatched script translations: ' + json.dumps(missing, ensure_ascii=False))
    data, managed_chars = patch_managed(resources / 'Data/resources.assets', tables, title_keys, counts)
    data, ui_chars, ui_events, ui_counts = patch_resources(data, tables, lookup)
    counts.update(ui_counts)
    chars.update(ui_chars)
    payload['Data/resources.assets'] = data
    chars.update(managed_chars)
    chars.update(map(ord, ''.join(NAMES.values()) + ''.join(UI.values()) + DEFAULT_TARGET + '年龄：19岁身高：165cm喜欢：弟弟妹妹、观察自然讨厌：疾病闲暇：读书。'))
    fontfiles = [p for p in bundles.glob('*.bundle') if any((s in p.name for s in ('textprinters_', 'choicehandlers_', 'ui_')))]
    for p in fontfiles:
        env = UnityPy.load(str(p))
        for o in env.objects:
            if o.type.name == 'MonoBehaviour':
                try:
                    d = o.read_typetree()
                except Exception:
                    continue
                if 'm_CharacterTable' in d and 'NotoSerifCJK' in d.get('m_Name', ''):
                    chars.update((c['m_Unicode'] for c in d['m_CharacterTable']))
    chars = {c for c in chars if c >= 32 and c != 65279}
    atlas, glyphs, characters, face = sdf_atlas(a.font, chars)
    for p in fontfiles:
        print('Building font bundle', p.name, flush=True)
        data = font_bundle(p, atlas, glyphs, characters, face, counts, tables, ui_events)
        if data:
            payload[p.relative_to(resources).as_posix()] = data
    if counts['font_assets_rebuilt'] < 3:
        raise ValueError('Expected JP font copies in all 3 bundles')
    originals = {name: (resources / name).read_bytes() for name in payload if name.endswith('.bundle')}
    catalog, catalog_proof = patch_catalog((resources / 'Data/StreamingAssets/aa/catalog.json').read_bytes(), payload, originals)
    payload['Data/StreamingAssets/aa/catalog.json'] = catalog
    report = _ptp_config.value('text_mapping_f77ece1097')
    report['patch_version'] = '0.5.1'
    assert counts['default_name_voice_conditions'] == 116
    (a.root / 'patch_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    tid = (a.root / 'title.txt').read_text('ascii').strip()
    assert re.fullmatch('[0-9A-Fa-f]{16}', tid)
    prefix = f'atmosphere/contents/{tid.upper()}/romfs/'
    with zipfile.ZipFile(a.output, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, blob in payload.items():
            z.writestr(prefix + name, blob)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('新增补译.json', json.dumps(report['supplemental_translations'], ensure_ascii=False, indent=2))
        z.writestr('名札与系统补译.json', json.dumps(ui_events, ensure_ascii=False, indent=2))
        z.writestr('来源校验.json', json.dumps(source_manifest, ensure_ascii=False, indent=2))
        z.writestr('安装说明.txt', f"魔女と亡霊のヴォロンテ 简体中文修复候选 v0.5.1\n将 atmosphere 目录合并到 SD 卡根目录，游戏内选择日语。\n适用标题 ID {tid.upper()}{_ptp_config.value('text_data_4c32608c5b')}")
        z.write(a.font.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((hashlib.sha256(b).hexdigest() + '  ' + prefix + n + '\n' for n, b in payload.items())))
    with zipfile.ZipFile(a.output) as z:
        assert z.testzip() is None
    print(json.dumps({'counts': dict(counts), 'sdf_glyphs': len(characters), 'output': str(a.output)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
