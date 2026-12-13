from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import io, json, math, hashlib, sys, gc
from pathlib import Path
from collections import Counter
from PIL import Image, ImageFont
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'deps'), str(WORK / 'pydeps')]
import UnityPy
FONT = Path(_ptp_config.value('input_af7a035902'))
BUNDLE = WORK / 'update/Data/StreamingAssets/aa/Switch/prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle'
OUT = WORK / 'font_candidate_bundle.bundle'
REQ = set()
for f in [WORK / 'translation_draft.jsonl', WORK / 'ui_translation_supplement.jsonl', WORK / 'metadata_ui_supplement.jsonl']:
    for line in f.open(encoding='utf-8'):
        try:
            r = json.loads(line)
        except:
            continue
        for k in ['projected_body', 'projected_text', 'projected_prompt', 'projected_glossary_headword', 'projected_glossary_body', 'translation']:
            REQ.update((ch for ch in r.get(k) or '' if ord(ch) >= 32 and (not ch.isspace())))

def d1(vals):
    finite = [i for i, v in enumerate(vals) if v < 1e+19]
    if not finite:
        return [1e+20] * len(vals)
    v = [0] * len(finite)
    z = [0] * (len(finite) + 1)
    v[0] = finite[0]
    z[0] = -math.inf
    z[1] = math.inf
    k = 0
    for q in finite[1:]:
        s = (vals[q] + q * q - vals[v[k]] - v[k] * v[k]) / (2 * (q - v[k]))
        while s <= z[k]:
            k -= 1
            s = (vals[q] + q * q - vals[v[k]] - v[k] * v[k]) / (2 * (q - v[k]))
        k += 1
        v[k] = q
        z[k] = s
        z[k + 1] = math.inf
    out = [0.0] * len(vals)
    k = 0
    for q in range(len(vals)):
        while z[k + 1] < q:
            k += 1
        d = q - v[k]
        out[q] = d * d + vals[v[k]]
    return out

def sdf(mask, pad, ss):
    a = np.asarray(mask, dtype=np.uint8) >= 128
    h, w = a.shape
    inf = 1e+20

    def field(feature):
        f = [[0.0 if feature[y, x] else inf for x in range(w)] for y in range(h)]
        for x in range(w):
            col = d1([f[y][x] for y in range(h)])
            for y, d in enumerate(col):
                f[y][x] = d
        for y in range(h):
            f[y] = d1(f[y])
        return f
    inside = field(a)
    outside = field(~a)
    im = Image.new('L', (w, h))
    im.putdata((max(0, min(255, round(128 + (math.sqrt(inside[y][x]) - math.sqrt(outside[y][x])) * 127 / pad))) for y in range(h) for x in range(w)))
    return im

def make_glyph(face, ch, pad, ss):
    m, b = face.getmask2(ch, mode='L', anchor='ls')
    w, h = m.size
    sm = ImageFont.truetype(str(FONT), int(face.size * ss))
    smask, sb = sm.getmask2(ch, mode='L', anchor='ls')
    sw, sh = smask.size
    hi = Image.new('L', (sw + pad * 2 * ss, sh + pad * 2 * ss), 0)
    hi.paste(Image.frombytes('L', (sw, sh), bytes(smask)), (pad * ss, pad * ss))
    hi = hi.resize((w + pad * 2, h + pad * 2), Image.Resampling.LANCZOS)
    return (sdf(hi, pad, 1), (w, h), b, face.getlength(ch))

def main():
    env = UnityPy.load(str(BUNDLE))
    fonts = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        t = o.read_typetree()
        if 'm_CharacterTable' in t and str(t.get('m_Name', '')).endswith(' SDF'):
            fonts.append((o, t))
    print('fonts', [(o.path_id, t['m_Name']) for o, t in fonts], 'required', len(REQ))
    stats = []
    for fo, t in fonts:
        width, height = (int(t['m_AtlasWidth']), int(t['m_AtlasHeight']))
        pad = int(t['m_AtlasPadding'])
        target_h = 8192
        chars = {r['m_Unicode']: r for r in t['m_CharacterTable']}
        glyphs = {r['m_Index']: r for r in t['m_GlyphTable']}
        missing = sorted((ord(c) for c in REQ if ord(c) not in chars))
        face_size = int(round(t['m_FaceInfo']['m_PointSize']))
        face = ImageFont.truetype(str(FONT), face_size)
        placements = []
        x = 0
        y = height
        rh = 0
        gi = max(glyphs) + 1 if glyphs else 0
        for cp in missing:
            ch = chr(cp)
            mask, (mw, mh), bearing, adv = make_glyph(face, ch, pad, 2)
            cw, chh = mask.size
            if x + cw > width:
                x = 0
                y += rh
                rh = 0
            if y + chh > target_h:
                raise RuntimeError(f"overflow {t['m_Name']} U+{cp:04X}")
            placements.append((ch, mask, mw, mh, bearing, adv, x, y, gi))
            x += cw
            rh = max(rh, chh)
            gi += 1
        ref = t['m_AtlasTextures'][int(t['m_AtlasTextureIndex'])]
        tex = next((z for z in env.objects if z.type.name == 'Texture2D' and z.assets_file.name == fo.assets_file.name and (z.path_id == ref['m_PathID'])))
        tr = tex.read()
        base = tr.image.convert('RGBA')
        alpha = Image.new('L', (width, target_h), 0)
        alpha.paste(base.getchannel('A'), (0, target_h - height))
        used = []
        for ch, mask, mw, mh, bearing, adv, gx, gy, newgi in placements:
            alpha.paste(mask, (gx, target_h - gy - mask.height))
            t['m_GlyphTable'].append({'m_Index': newgi, 'm_Metrics': {'m_Width': float(mw), 'm_Height': float(mh), 'm_HorizontalBearingX': float(bearing[0]), 'm_HorizontalBearingY': float(-bearing[1]), 'm_HorizontalAdvance': float(adv)}, 'm_GlyphRect': {'m_X': gx + pad, 'm_Y': gy + pad, 'm_Width': mw, 'm_Height': mh}, 'm_Scale': 1.0, 'm_AtlasIndex': 0})
            t['m_CharacterTable'].append({'m_ElementType': 1, 'm_Unicode': ord(ch), 'm_GlyphIndex': newgi, 'm_Scale': 1.0})
            used.append({'m_X': gx, 'm_Y': gy, 'm_Width': mask.width, 'm_Height': mask.height})
        t['m_AtlasHeight'] = target_h
        t['m_UsedGlyphRects'].extend(used)
        t['m_FreeGlyphRects'].append({'m_X': 0, 'm_Y': y + rh, 'm_Width': width, 'm_Height': target_h - (y + rh)})
        fo.save_typetree(t, nodes=fo.serialized_type.nodes)
        rgba = Image.merge('RGBA', (Image.new('L', alpha.size, 0), Image.new('L', alpha.size, 0), Image.new('L', alpha.size, 0), alpha))
        tr.set_image(rgba, target_format=tr.m_TextureFormat, mipmap_count=1)
        tex.save_typetree(tr)
        matref = t['material']
        mat = next((z for z in env.objects if z.type.name == 'Material' and z.assets_file.name == fo.assets_file.name and (z.path_id == matref['m_PathID'])))
        mt = mat.read_typetree()
        floats = mt['m_SavedProperties']['m_Floats']
        for i, (n, v) in enumerate(floats):
            if n == '_TextureHeight':
                floats[i] = (n, float(target_h))
                break
        mat.save_typetree(mt)
        stats.append({'name': t['m_Name'], 'missing_added': len(missing), 'old_chars': len(chars), 'new_chars': len(t['m_CharacterTable']), 'atlas': [width, target_h]})
    data = env.file.save(packer='original')
    OUT.write_bytes(data)
    print(json.dumps({'out': str(OUT), 'bytes': len(data), 'stats': stats, 'sha256': hashlib.sha256(data).hexdigest()}, ensure_ascii=False, indent=2))
    check = UnityPy.load(str(OUT))
    for o, t in fonts:
        pass
    print('readback_objects', len(check.objects))
if __name__ == '__main__':
    main()
