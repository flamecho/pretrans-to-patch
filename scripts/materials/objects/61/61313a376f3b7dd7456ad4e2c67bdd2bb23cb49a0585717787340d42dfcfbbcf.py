"""Read original/accepted resources; write only isolated audit materials."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
from collections import Counter
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import zipfile
import UnityPy
from fontTools.ttLib import TTFont
ROOT = Path(_ptp_config.value('input_d3f40a459a'))
WORK = Path(__file__).resolve().parents[1]
SKILLS = Path(_ptp_config.value('input_95937fc866'))
sys.path.insert(0, str(SKILLS / 'vn-custom-bytecode-text' / 'scripts'))
import nsp_nca_romfs
NSP = Path(_ptp_config.value('input_a482574199'))
OUTPUT = Path(_ptp_config.value('input_22a663b09b'))
DBZIP = Path(_ptp_config.value('input_913f6a34a4'))
PROGRESS = Path(_ptp_config.value('input_ef2bcd81d2'))

def progress(text):
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    message = f'\n- {stamp} 神々の悪戯 Unite Edition：{text}\n'
    for path in (WORK / '进度.md', PROGRESS):
        with path.open('a', encoding='utf-8') as output:
            output.write(message)
    print(text, flush=True)

def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()

def json_write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

def safe_write(root, relative, payload):
    relative = Path(relative.replace('\\', '/').lstrip('/'))
    target = (root / relative).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError('Unsafe member')
    if target.exists():
        if target.read_bytes() != payload:
            raise FileExistsError(target)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    return target

def font_names(payload):
    with TTFont(io.BytesIO(payload)) as font:
        return {'names': sorted({record.toUnicode() for record in font['name'].names if record.nameID in (1, 2, 6)}), 'cmap_count': len(font.getBestCmap() or {}), 'units_per_em': font['head'].unitsPerEm, 'weight': font['OS/2'].usWeightClass}

def inspect_bundle(path, label):
    environment = UnityPy.load(str(path))
    rows, widgets, failures = ([], [], Counter())
    for obj in environment.objects:
        if obj.type.name not in ('Font', 'MonoBehaviour', 'Material'):
            continue
        try:
            tree = obj.read_typetree()
        except Exception as error:
            failures[f'{obj.type.name}:{type(error).__name__}'] += 1
            continue
        identity = {'bundle': label, 'serialized_file': obj.assets_file.name, 'path_id': obj.path_id, 'name': tree.get('m_Name', '')}
        if obj.type.name == 'Font':
            payload = bytes(tree.get('m_FontData') or b'')
            font_path = safe_write(WORK / 'preview' / 'fonts', f"{label.replace('/', '_')}_{obj.path_id}.ttf", payload)
            rows.append({**identity, 'type': 'dynamic', 'font_path': str(font_path), 'sha256': hashlib.sha256(payload).hexdigest(), 'font_names': tree.get('m_FontNames'), 'font_info': font_names(payload), 'settings': {key: value for key, value in tree.items() if key not in ('m_FontData', 'm_CharacterRects', 'm_KerningValues')}})
        elif 'm_CharacterTable' in tree:
            rows.append({**identity, 'type': 'TMP', 'face_info': tree.get('m_FaceInfo'), 'character_count': len(tree['m_CharacterTable']), 'glyph_count': len(tree.get('m_GlyphTable', [])), 'atlas': {key: tree.get(key) for key in ('m_AtlasWidth', 'm_AtlasHeight', 'm_AtlasPadding', 'm_AtlasTextures', 'm_AtlasRenderMode', 'm_SourceFontFile', 'material')}})
        if 'm_text' in tree or ('m_Text' in tree and 'm_FontData' in tree):
            widgets.append({**identity, 'tree': tree})
    return {'fonts': rows, 'widgets': widgets, 'parse_failures': dict(failures), 'objects': dict(Counter((obj.type.name for obj in environment.objects)))}

def main():
    candidates = [path for path in OUTPUT.iterdir() if '神々の悪戯 Unite Edition_v1.0.0_' in path.name and path.suffix == '.zip']
    if len(candidates) != 1:
        raise ValueError(f'Expected one baseline: {len(candidates)}')
    patch = candidates[0]
    source_info = {}
    for label, path in (('original_nsp', NSP), ('baseline_patch', patch), ('translation_archive', DBZIP)):
        source_info[label] = {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest(path)}
        progress(f'已记录 {label} 大小及 SHA256；未修改原件。')
    manifest = []
    with zipfile.ZipFile(patch) as archive:
        if archive.testzip():
            raise ValueError('Baseline CRC error')
        for member in archive.infolist():
            if member.is_dir():
                continue
            payload = archive.read(member)
            manifest.append({'member': member.filename, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
            if '/romfs/' in member.filename:
                relative = member.filename.split('/romfs/', 1)[1]
                safe_write(WORK / 'baseline', relative, payload)
    json_write(WORK / 'reports' / 'source_identity.json', source_info)
    json_write(WORK / 'reports' / 'baseline_manifest.json', manifest)
    with zipfile.ZipFile(DBZIP) as archive:
        rows = []
        for member in archive.infolist():
            if member.is_dir():
                continue
            rows.append({'member': member.filename, 'bytes': member.file_size})
            safe_write(WORK / 'database', member.filename, archive.read(member, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None))
        json_write(WORK / 'reports' / 'database_archive.json', rows)
    nsp, program, header, romfs = nsp_nca_romfs.open_romfs(str(NSP), nsp_nca_romfs.load_keys(str(ROOT / 'tools' / _ptp_config.value('credentials_2a5cbb024f'))))
    try:
        title_id = f"{struct.unpack_from('<Q', header, 528)[0]:016X}"
        if title_id != '01006530151F0000':
            raise ValueError(f'Unexpected title id: {title_id}')
        entries = [row for row in romfs.entries() if row[0] == 'file']
        json_write(WORK / 'reports' / 'romfs_inventory.json', [{'path': path, 'bytes': size} for _, path, _, size in entries])
        json_write(WORK / 'reports' / 'program_identity.json', {'title_id': title_id, 'program_nca': program[0], 'nca_bytes': program[2], 'key_generation': romfs.keygen, 'nsp_members': [{'name': name, 'bytes': size} for name, _, size in nsp.entries]})
        required = {row['member'].split('/romfs/', 1)[1] for row in manifest if '/romfs/' in row['member']}
        for _, path, offset, size in entries:
            relative = path.lstrip('/')
            if relative in required:
                safe_write(WORK / 'original', relative, romfs.file_bytes(offset, size))
                progress(f'原生资源已只读提取到隔离目录：{relative}')
    finally:
        nsp.f.close()
    inspections = {}
    for origin in ('original', 'baseline'):
        for relative in ('Data/data.unity3d', 'Data/StreamingAssets/scene/scene', 'Data/StreamingAssets/scene/scene_fd', 'Data/StreamingAssets/ui/uiobj00'):
            label = f'{origin}/{relative}'
            inspections[label] = inspect_bundle(WORK / origin / relative, label)
            print(label, 'fonts', len(inspections[label]['fonts']), 'widgets', len(inspections[label]['widgets']), flush=True)
            json_write(WORK / 'reports' / 'font_widget_inventory.json', inspections)
    progress('原版与旧补丁已完成首次字体/可解析文字组件盘点；下一步为缺失类型结构补足与字体预览。尚未制作新补丁。')
if __name__ == '__main__':
    main()
