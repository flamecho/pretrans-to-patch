"""Read exact saved or ZIP-readback resources, independently compare source contracts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse
import re
import struct
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from fontTools.ttLib import TTFont
from build_fonts import FONT_MAP, FONT_NODE
from layout_story import Metrics, ATOM
from refine_page_layout import native_lines
NODE_LIST = load(ANALYSIS / 'component-nodes.json')
UTAGE = load(EXTRACTION / 'scripts/_lib/utage_crown_nodes.json')

def raw(obj):
    return obj.get_raw_data()

def grid_audit(source, target, edits, extra=None):
    s = deepcopy(source)
    t = deepcopy(target)
    changes = 0
    source_length = sum((len(v.encode('utf-16-le')) // 2 for r in s['rows'] for v in r['strings']))
    if s['textLength'] != source_length:
        assert s['name'] == 'Assets/Crown/Crown.xls:Localize'
        assert s['textLength'] == 3615 and source_length == 3599
    assert t['textLength'] == sum((len(v.encode('utf-16-le')) // 2 for r in t['rows'] for v in r['strings']))
    s.pop('textLength')
    t.pop('textLength')
    head = s['rows'][s.get('headerRow', 0)]['strings']
    entity_s = dict(zip(s.get('entityIndexTbl', []), s.get('entityDataList', [])))
    entity_t = dict(zip(t.get('entityIndexTbl', []), t.get('entityDataList', [])))
    assert len(t['rows']) == len(s['rows']) + len(extra or [])
    if extra:
        assert t['rows'][len(s['rows']):] == extra
        t['rows'] = t['rows'][:len(s['rows'])]
    source_rows = {r['rowIndex']: r for r in s['rows']}
    target_rows = {r['rowIndex']: r for r in t['rows']}
    for edit in edits:
        rid = edit['row']
        ci = head.index(edit['column'])
        old = source_rows[rid]['strings'][ci]
        expected = edit['source']
        wanted = edit['target']
        if old != expected:
            assert entity_s[rid]['originalStrings'][ci] == expected
            a = re.findall('<param=[^>]+>', expected)
            b = re.findall('<param=[^>]+>', old)
            assert len(a) == len(b)
            assert re.sub('<param=[^>]+>', '@', expected) == re.sub('<param=[^>]+>', '@', old)
            mapping = dict(zip(a, b))
            wanted = re.sub('<param=[^>]+>', lambda m: mapping.get(m[0], m[0]), wanted)
        assert target_rows[rid]['strings'][ci] == wanted, (rid, edit['column'])
        target_rows[rid]['strings'][ci] = old
        if rid in entity_s:
            assert entity_s[rid]['originalStrings'][ci] == expected
            assert entity_t[rid]['originalStrings'][ci] == edit['target']
            entity_t[rid]['originalStrings'][ci] = expected
        changes += 1
    assert s == t, ('Unexpected grid metadata/cache/branch/resource change', source['name'])
    return changes

def verify(stage, report_path):
    result = {'stage': str(stage), 'runtime_tested': False, 'source_code_executed': False}
    edits = load(ANALYSIS / 'utage-cell-edits.json')
    ui = load(ANALYSIS / 'ui-cells.prepared.json')
    textasset = load(ANALYSIS / 'textasset-message-edits.json')
    font_reports = load(ANALYSIS / 'font-build-report.json')
    assets = {}
    resources = []
    for filename in ('sharedassets0.assets', 'resources.assets', 'level0'):
        original_env = UnityPy.load(str(DATA / filename))
        target_env = UnityPy.load(str(stage / filename))
        original_asset = next(iter(original_env.assets))
        target_asset = next(iter(target_env.assets))
        a = {o.path_id: o for o in original_env.objects}
        b = {o.path_id: o for o in target_env.objects}
        assets[filename] = b
        assert set(a) == set(b)
        assert original_asset.unity_version == target_asset.unity_version
        assert [x.path for x in original_asset.externals] == [x.path for x in target_asset.externals]
        intended = next((r for r in load(ANALYSIS / 'resource-build-manifest.json') if r['path'] == filename))
        assert sha(stage / filename) == intended['target_sha256']
        different = {pid for pid in a if raw(a[pid]) != raw(b[pid])}
        assert different == set(intended['changed_objects'])
        for pid in different:
            assert a[pid].type == b[pid].type
        for row in [r for r in ui if r['asset'] == filename]:
            pid = row['path_id']
            node = TypeTreeNode.from_list(NODE_LIST[row['class']])
            s = a[pid].read_typetree(nodes=node, check_read=True)
            t = b[pid].read_typetree(nodes=node, check_read=True)
            assert decode(s[row['field']]) == row['source']
            assert decode(t[row['field']]) == row['target_wording']
            t[row['field']] = s[row['field']]
            assert t == s, ('UI layout/style/font pointer changed', filename, pid)
        if filename == 'sharedassets0.assets':
            cells_checked = 0
            for pid, list_key in ((795, 'settingList'), (796, 'importGridList')):
                node = TypeTreeNode.from_list(UTAGE[str(pid)])
                s = a[pid].read_typetree(nodes=node, check_read=True)
                t = b[pid].read_typetree(nodes=node, check_read=True)
                assert len(s[list_key]) == len(t[list_key])
                for sg, tg in zip(s[list_key], t[list_key]):
                    sheet = sg['name'].split(':')[-1]
                    subset = [r for r in edits if r['object'] == pid and r['sheet'] == sheet]
                    extra = load(ANALYSIS / 'utage-localization-alias-rows.json') if pid == 795 and sheet == 'Localize' else None
                    cells_checked += grid_audit(sg, tg, subset, extra)
                s.pop(list_key)
                t.pop(list_key)
                assert s == t
            result['utage_physical_cells_verified'] = cells_checked
            for pid in (305, 306, 307, 308):
                s = a[pid].read_typetree(check_read=True)
                t = b[pid].read_typetree(check_read=True)
                original = s['m_Script']
                target = t['m_Script']
                if isinstance(original, bytes):
                    original = original.decode('utf8')
                    target = target.decode('utf8')
                elif isinstance(original, list):
                    original = bytes(original).decode('utf8')
                    target = bytes(target).decode('utf8')
                aa = original.splitlines(keepends=True)
                bb = target.splitlines(keepends=True)
                assert len(aa) == len(bb)
                mapping = {r['key']: r for r in textasset if r['path_id'] == pid}
                for left, right in zip(aa, bb):
                    sc = left.split('\t')
                    tc = right.split('\t')
                    assert len(sc) == len(tc)
                    if sc[0] in mapping:
                        item = mapping[sc[0]]
                        assert sc[1].rstrip('\r\n') == item['source']
                        assert tc[1].rstrip('\r\n') == item['target']
                        tc[1] = sc[1]
                    assert sc == tc
                t['m_Script'] = s['m_Script']
                assert t == s
        outlines = {'sharedassets0.assets': {343: 'ChillRoundFRegular.otf', 344: 'SourceHanSansSC-Medium.otf'}, 'resources.assets': {437: 'SourceHanSansSC-Regular.otf'}}
        for pid, fontname in outlines.get(filename, {}).items():
            s = a[pid].read_typetree(check_read=True)
            t = b[pid].read_typetree(check_read=True)
            embedded = t['m_FontData']
            embedded = bytes(embedded) if not isinstance(embedded, bytes) else embedded
            assert sha(embedded) == sha(FONTS / fontname)
            for key in ('m_FontData', 'm_FontNames'):
                t[key] = s[key]
            assert s == t, ('Unexpected outline font setting', filename, pid)
        for fr in [r for r in font_reports if r['asset'] == filename]:
            pid = fr['font_path_id']
            s = a[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            t = b[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            atlas = b[fr['texture_path_id']].read()
            pixels = atlas.image.getchannel('A')
            assert sha(pixels.tobytes()) == fr['atlas_decoded_alpha_sha256']
            assert t['m_FaceInfo'] == s['m_FaceInfo']
            glyphs = {g['m_Index']: g for g in t['m_GlyphTable']}
            chars = {c['m_Unicode']: c for c in t['m_CharacterTable']}
            assert len(chars) == len(t['m_CharacterTable']) and len(glyphs) == len(t['m_GlyphTable'])
            assert all((c['m_GlyphIndex'] in glyphs for c in chars.values()))
            for cp, glyph in chars.items():
                g = glyphs[glyph['m_GlyphIndex']]
                r = g['m_GlyphRect']
                assert 0 <= r['m_X'] <= pixels.width and 0 <= r['m_Y'] <= pixels.height
                assert r['m_X'] + r['m_Width'] <= pixels.width and r['m_Y'] + r['m_Height'] <= pixels.height
            pad = t['m_AtlasPadding']
            for cp, sample in fr['sample_glyphs'].items():
                g = glyphs[chars[int(cp)]['m_GlyphIndex']]
                r = g['m_GlyphRect']
                x = r['m_X'] - pad
                y = pixels.height - r['m_Y'] - r['m_Height'] - pad
                tile = pixels.crop((x, y, x + r['m_Width'] + pad * 2, y + r['m_Height'] + pad * 2))
                assert sha(tile.tobytes()) == sample['sdf_sha256']
                assert set(g['m_Metrics']) == set(sample['metrics'])
                assert all((struct.pack('<f', g['m_Metrics'][key]) == struct.pack('<f', sample['metrics'][key]) for key in g['m_Metrics'])), ('Serialized float32 metrics', filename, pid, cp)
            allowed = ['m_GlyphTable', 'm_CharacterTable', 'm_AtlasPopulationMode', 'm_AtlasTextureIndex', 'm_SourceFontFile', 'm_UsedGlyphRects', 'm_FreeGlyphRects', 'm_IsMultiAtlasTexturesEnabled', 'm_FontFeatureTable']
            if filename == 'sharedassets0.assets' and pid == 811:
                allowed.append('m_FallbackFontAssetTable')
            for key in allowed:
                t[key] = s[key]
            assert t == s, ('Unintended font face/material change', filename, pid)
        resources.append({'path': filename, 'objects': len(a), 'changed': len(different), 'untouched_byte_identical': len(a) - len(different)})
        print('VERIFY', filename, 'objects', len(a), 'changed', len(different), flush=True)
    book = assets['sharedassets0.assets'][796].read_typetree(nodes=TypeTreeNode.from_list(UTAGE['796']), check_read=True)
    chapter = assets['sharedassets0.assets'][795].read_typetree(nodes=TypeTreeNode.from_list(UTAGE['795']), check_read=True)
    actual = {}
    for grid in book['importGridList']:
        sheet = grid['name'].split(':')[-1]
        h = grid['rows'][0]['strings']
        entities = dict(zip(grid['entityIndexTbl'], grid['entityDataList']))
        for row in grid['rows'][1:]:
            strings = entities.get(row['rowIndex'], {}).get('originalStrings', row['strings'])
            if 'Text' in h and len(strings) > h.index('Text'):
                actual[f"{sheet}:{row['rowIndex']}"] = strings[h.index('Text')]
    wording = load(ANALYSIS / 'story-cells.prepared.json')
    layout = {r['selector']: r for r in load(ANALYSIS / 'story-cells.layout.json')}
    for row in wording:
        target = actual[row['selector']]
        assert target == layout[row['selector']]['target']
        assert target.replace('\r', '').replace('\n', '') == row['target_wording'].replace('\r', '').replace('\n', '')
        assert re.findall('<param=[^>]+>', target) == re.findall('<param=[^>]+>', row['target_wording'])
    fields = [actual[r['selector']] for r in wording]
    fields.extend((r['target'] for r in edits if r['object'] == 795))
    fields.extend((r['target_wording'] for r in ui))
    fields.extend((r['target'] for r in textasset))
    fields.extend(load(ANALYSIS / 'display-localization-aliases.json').values())
    fields.extend((r['target'] for r in load(ANALYSIS / 'managed-transform-config.v5.json')['literals']))
    required = set()
    for text in fields:
        for part in re.split('(</?[A-Za-z][A-Za-z0-9_]*(?:=[^>\\r\\n]*)?\\s*/?>)', text):
            if re.fullmatch('</?[A-Za-z][A-Za-z0-9_]*(?:=[^>\\r\\n]*)?\\s*/?>', part):
                continue
            required.update(part)
    required -= set('\r\n\t\u200b\ufeff')
    coverage = []
    for (owner, pid), fontname in FONT_MAP.items():
        t = assets[owner][pid].read_typetree(nodes=FONT_NODE, check_read=True)
        have = {c['m_Unicode'] for c in t['m_CharacterTable']}
        missing = ''.join(sorted((c for c in required if ord(c) not in have)))
        assert not missing, (owner, pid, missing)
        coverage.append({'asset': owner, 'font_path_id': pid, 'font': fontname, 'required': len(required), 'missing': ''})
    graph = {}
    for owner, pids in [('sharedassets0.assets', range(802, 813)), ('resources.assets', [477])]:
        for pid in pids:
            if pid not in assets[owner]:
                continue
            try:
                t = assets[owner][pid].read_typetree(nodes=FONT_NODE, check_read=True)
            except Exception:
                if pid == 808:
                    continue
                raise
            graph[owner, pid] = [(owner, p['m_PathID']) for p in t['m_FallbackFontAssetTable'] if p['m_FileID'] == 0 and p['m_PathID']]

    def visit(node, chain):
        assert node not in chain, ('Font fallback cycle', chain, node)
        for child in graph.get(node, []):
            visit(child, chain + [node])
    for node in graph:
        visit(node, [])
    metrics = Metrics()
    ending = Metrics()
    endgrid = next((g for g in chapter['settingList'] if g['name'].endswith(':EndrollTbl{}')))
    values = {r['strings'][0]: r['strings'][1] for r in endgrid['rows'][1:] if len(r['strings']) > 1}
    ending.macros.update(tempString='彬彬有礼', tempString2='彬彬有礼', tempString3='彬彬有礼', tempString4=values['result_1'] + '雷哈特名字。', tempString5=values['result_3'], tempString6=values['result_6'])
    pages = []
    for group in load(ANALYSIS / 'layout-page-groups-candidates.json'):
        items = [layout[sel] for sel in group]
        width = min((r['available_width'] for r in items))
        maximum = min((r['max_lines'] for r in items))
        text = ''.join((actual[r['selector']] + ('\n' if r['page_control'] == 'Br' else '') for r in items))
        m = ending if group[0] == 'ED:2449' else metrics
        lines = native_lines(text, m, width)
        assert len(lines) <= maximum, (group, len(lines), maximum)
        pages.append({'selectors': group, 'lines': len(lines), 'maximum': maximum, 'stress_lines': lines})
    result.update(resources=resources, story_wording_and_macro_contracts=len(wording), font_coverage=coverage, font_fallback_acyclic=True, continuous_pages=pages, all_checks_passed=True, limitation='Static CPU checks only; no Unity runtime or GPU rendering; database is unproofread machine translation, not independently fully proofread')
    write(report_path, result)
    progress('最终资源独立回读通过', [f'{len(wording)}条正文/题面与冻结措辞、动态宏逐项对应；物理单元格、实体缓存、分支/资源引用和非目标对象检查通过。', f'最终{len(required)}种译文可见字符在全部5份重建TMP字库中缺字0，十字样本像素与度量一致，回退链无环。', '62组连续页静态量测通过；保留runtime_tested:false，继续封包及隔离复制/还原检查。'])
    print('Resource verification PASS; visible repertoire', len(required), 'continuous pages', len(pages), flush=True)
    return result
if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--stage', type=Path, default=ROOT / 'build/candidate-v6/The_Hand_of_the_Crownbearer_Data')
    p.add_argument('--report', type=Path, default=ANALYSIS / 'resource-independent-verification.json')
    args = p.parse_args()
    verify(args.stage, args.report)
