from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import json, re, csv, io, hashlib, struct, zipfile, shutil, sys
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
import UnityPy
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
TITLE = '01007FF023A0E000'
SRC = WORK / 'update/Data/StreamingAssets'
DRAFT = WORK / 'translation_draft.jsonl'
UI = WORK / 'ui_translation_supplement.jsonl'
META = WORK / 'metadata_ui_supplement.jsonl'
OUT = Path(_ptp_config.value('input_4d8c209aa8')) / f'{GAME}_简体中文补丁_v0.1.0_20261211.zip'
STAGE = WORK / 'candidate_patch'
SOFT = re.compile('\\\\\u3000?')
RUBY = re.compile('#([^#]*?)#\\[[^\\]]*\\]')
DOLLAR = re.compile('\\$([^$]*)\\$')

def load_rows():
    rows = {}
    for line in DRAFT.open(encoding='utf-8'):
        r = json.loads(line)
        s = r['record_selector']
        rows[s.get('script'), s.get('source_line'), r['kind']] = r
    return rows

def source_records():
    mp = json.loads(Path(_ptp_config.value('input_49653a8cce').format(GAME)).read_text(encoding='utf-8'))
    return {(r.get('script'), r.get('source_line'), r.get('kind')): r for r in mp['records']}

def native_line_text(r):
    text = r.get('source_text') or ''
    return SOFT.sub('', text)

def target_for(r):
    if r['kind'] in {'dialogue', 'novel_segment'}:
        return r.get('projected_body') or ''
    if r['kind'] == 'choice':
        return r.get('projected_text') or ''
    if r['kind'] == 'choice_prompt':
        return r.get('projected_prompt') or ''
    return r.get('projected_glossary_headword', '')

def replace_object_text(raw: bytes, replacements: list[tuple[bytes, bytes]]) -> tuple[bytes, int]:
    out = bytearray(raw)
    cursor = 0
    n = 0
    for old, new in replacements:
        if not old or old == new:
            continue
        pos = out.find(old, cursor)
        if pos < 0:
            continue
        if pos < 4:
            continue
        oldlen = struct.unpack_from('<I', out, pos - 4)[0]
        if oldlen != len(old):
            pos = out.find(old, pos + 1)
            if pos < 4:
                continue
            oldlen = struct.unpack_from('<I', out, pos - 4)[0]
            if oldlen != len(old):
                continue
        out[pos - 4:pos] = struct.pack('<I', len(new))
        out[pos:pos + len(old)] = new
        if len(new) != len(old):
            out[pos + len(new):pos + len(old)] = b''
            raise RuntimeError('variable-length raw replacement requires object rebuild')
        cursor = pos + len(new)
        n += 1
    return (bytes(out), n)

def patch_scenario(src: Path, dest: Path, rows, records):
    env = UnityPy.load(str(src))
    total = 0
    objs = 0
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        name = tree.get('m_Name')
        if not name or 'dataList' not in tree:
            continue
        reps = []
        cursor = 0
        for item in tree['dataList']:
            line = int(item.get('lineNumber', -1))
            key = (name, line, 'dialogue')
            rec = None
            tr = None
            for k in ((name, line, 'dialogue'), (name, line, 'novel_segment')):
                if k in records and k in rows:
                    rec = records[k]
                    tr = rows[k]
                    break
            if not rec or not tr:
                continue
            old = native_line_text(rec).encode('utf-8')
            new = target_for(tr).encode('utf-8')
            if old == new:
                continue
            reps.append((old, new))
        if not reps:
            continue
        raw = obj.get_raw_data()
        buf = bytearray(raw)
        cursor = 0
        changed = 0
        for old, new in reps:
            pos = buf.find(old, cursor)
            if pos < 4:
                continue
            while pos >= 4 and struct.unpack_from('<I', buf, pos - 4)[0] != len(old):
                pos = buf.find(old, pos + 1)
            if pos < 4:
                continue
            start = pos - 4
            end = pos + len(old)
            replacement = struct.pack('<I', len(new)) + new
            buf[start:end] = replacement
            cursor = start + len(replacement)
            changed += 1
        if changed:
            obj.set_raw_data(bytes(buf))
            total += changed
            objs += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(env.file.save(packer='original'))
    return {'objects': objs, 'records': total}

def patch_prefab(src: Path, dest: Path, ui_rows):
    env = UnityPy.load(str(src))
    by = {int(r['selector']['path_id']): r for r in ui_rows if r['member'].endswith(src.name)}
    n = 0
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour' or obj.path_id not in by:
            continue
        t = obj.read_typetree()
        r = by[obj.path_id]
        field = r['selector']['field']
        if field in t and t[field] == r['source_text']:
            t[field] = r['translation']
            obj.save_typetree(t)
            n += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(env.file.save(packer='original'))
    return n

def patch_csv(name, mapping, dest):
    src = SRC / 'Setting' / name
    text = src.read_text(encoding='utf-8-sig')
    rows = list(csv.reader(io.StringIO(text, newline='')))
    changed = 0
    for row in rows:
        for i, v in enumerate(row):
            if v in mapping:
                row[i] = mapping[v]
                changed += 1
    out = io.StringIO(newline='')
    w = csv.writer(out, lineterminator='\n')
    w.writerows(rows)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(('\ufeff' + out.getvalue()).encode('utf-8'))
    return changed

def patch_metadata(src: Path, dest: Path):
    raw = bytearray(src.read_bytes())
    magic, ver = struct.unpack_from('<II', raw, 0)
    table, tsize, pool, psize = struct.unpack_from('<IIII', raw, 8)
    rows = [json.loads(x) for x in META.open(encoding='utf-8')]
    lits = []
    ends = struct.unpack_from('<%dI' % (tsize // 4), raw, table)
    blob = bytes(raw[pool:pool + psize])
    start = 0
    for end in ends:
        lits.append(blob[start:end].decode('utf-8'))
        start = end
    append = bytearray(blob)
    edits = []
    for r in rows:
        idx = r['selector']['string_literal_index']
        old = r['source_text']
        new = r['translation']
        if lits[idx] != old:
            continue
        pos = pool + len(raw[pool:pool + psize])
        append.extend(new.encode('utf-8'))
        edits.append((idx, new))
    out = bytearray(raw[:pool])
    newpool = len(out) + 3 & ~3
    out.extend(b'\x00' * (newpool - len(out)))
    out.extend(append)
    newends = list(ends)
    base = 0
    for idx, new in edits:
        newends[idx] = len(blob) + len(new.encode('utf-8'))
    raise RuntimeError('metadata literal rewrite needs title-specific literal table adapter')

def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    if STAGE.exists():
        shutil.rmtree(STAGE)
    rows = load_rows()
    recs = source_records()
    STAGE.mkdir()
    reports = {}
    scen = SRC / 'aa/Switch/scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle'
    dst = STAGE / 'romfs/Data/StreamingAssets/aa/Switch' / scen.name
    reports['scenario'] = patch_scenario(scen, dst, rows, recs)
    ui = [json.loads(x) for x in UI.open(encoding='utf-8')]
    pref = SRC / 'aa/Switch/prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle'
    pd = STAGE / 'romfs/Data/StreamingAssets/aa/Switch' / pref.name
    reports['prefab_ui'] = patch_prefab(pref, pd, ui)
    evmap = {}
    bgmap = {}
    for r in ui:
        if r['category'] == 'chapter_event_title':
            evmap[r['source_text']] = r['translation']
        if r['category'] == 'music_room_title':
            bgmap[r['source_text']] = r['translation']
    reports['EV_TITLE'] = patch_csv('EV_TITLE.csv', evmap, STAGE / 'romfs/Data/StreamingAssets/Setting/EV_TITLE.csv')
    reports['BGM'] = patch_csv('BGM.csv', bgmap, STAGE / 'romfs/Data/StreamingAssets/Setting/BGM.csv')
    for f in [SRC / 'aa/catalog.bin', SRC / 'aa/AddressablesLink/link.xml']:
        q = STAGE / 'romfs' / f.relative_to(SRC)
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(f.read_bytes())
    manifest = {'schema_version': 1, 'game': GAME, 'platform': 'Nintendo Switch', 'title_id': TITLE, 'version': '0.1.0', 'runtime_tested': False, 'reports': reports, 'known_limitations': ['global-metadata literals not yet written', 'TMP font atlas not yet written', 'choice/dictionary CSV and catalog readback pending']}
    (STAGE / 'patch-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (STAGE / '使用说明.txt').write_text('本候选补丁尚未完成最终字体、原生界面常量和完整回读，不作为最终交付。\n', encoding='utf-8')
    print(json.dumps({'stage': str(STAGE), 'reports': reports}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
