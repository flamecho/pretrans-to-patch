from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
import UnityPy
from plan_story_field_translations import TRANSLATION_ARCHIVE, lookup_translation, read_translations
WORK_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = WORK_ROOT / 'source_unpack' / 'source_assets' / 'Data'
STAGE_ROOT = WORK_ROOT / 'stage_visible_ui_2026-12-01_v5'
MANIFEST_PATH = STAGE_ROOT / 'ui_stage_manifest.json'
SPEED_SAMPLE = '\n'.join(['テキストの表示速度のサンプルです。' + '＞' * 13] * 2)
TRANSLATIONS = _ptp_config.value('text_mapping_b20a9903a2')

@dataclass(frozen=True)
class Field:
    path_id: int
    class_name: str
    offset: int
    source: str
    lookup_source: str | None = None

def text_fields(entries):
    return [Field(path_id, 'TextMeshProUGUI', 88, source) for path_id, source in entries]
SCENE_FIELDS = _ptp_config.value('text_mapping_7d2afc1377')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def field_bytes(value: str) -> bytes:
    encoded = value.encode('utf-8')
    return struct.pack('<I', len(encoded)) + encoded + bytes(-len(encoded) % 4)

def load_scene(path: Path, data: bytes):
    environment = UnityPy.load(str(SOURCE_ROOT / 'globalgamemanagers.assets'))
    return environment.load_file(data, name=path.name)

def script_type(obj) -> tuple[str, str]:
    if obj.type.name != 'MonoBehaviour':
        raise ValueError(f'Path ID {obj.path_id} is not a MonoBehaviour')
    head = obj.parse_monobehaviour_head()
    script = head.m_Script.deref_parse_as_object()
    game_object = head.m_GameObject.deref_parse_as_object()
    return (script.m_ClassName, game_object.m_Name)

def record_object_data(obj, fields: list[Field], lookup_tables) -> tuple[bytes, list[dict]]:
    raw = obj.get_raw_data()
    class_name, game_object = script_type(obj)
    rebuilt = bytearray()
    records = []
    cursor = 0
    for field in sorted(fields, key=lambda entry: entry.offset):
        if class_name != field.class_name or field.offset % 4 or field.offset < cursor:
            raise ValueError(f'Unexpected serialized class or field offset: {field!r}')
        source_bytes = field_bytes(field.source)
        end = field.offset + len(source_bytes)
        if raw[field.offset:end] != source_bytes:
            raise ValueError(f'Serialized source bytes did not match {field!r}')
        lookup_source = field.lookup_source or field.source
        target, provenance = lookup_translation(lookup_source, *lookup_tables)
        if not target:
            target, provenance = (TRANSLATIONS[lookup_source], 'direct_translation')
        target_bytes = field_bytes(target)
        rebuilt.extend(raw[cursor:field.offset])
        records.append({'path_id': field.path_id, 'class_name': class_name, 'game_object': game_object, 'source_offset': field.offset, 'target_offset': len(rebuilt), 'target_utf8_size': len(target.encode('utf-8')), 'source': field.source, 'lookup_source': lookup_source, 'target': target, 'provenance': provenance})
        rebuilt.extend(target_bytes)
        cursor = end
    rebuilt.extend(raw[cursor:])
    return (bytes(rebuilt), records)

def patch_file(source: Path, destination: Path, fields: list[Field], lookup_tables) -> dict:
    data = source.read_bytes()
    scene = load_scene(source, data)
    fields_by_object = defaultdict(list)
    for field in fields:
        fields_by_object[field.path_id].append(field)
    records = []
    for path_id, object_fields in fields_by_object.items():
        obj = scene.objects[path_id]
        edited, object_records = record_object_data(obj, object_fields, lookup_tables)
        obj.set_raw_data(edited)
        records.extend(object_records)
    rebuilt = scene.save(packer='original')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(rebuilt)
    return {'source': str(source), 'source_sha256': sha256(data), 'destination': str(destination), 'destination_sha256': sha256(rebuilt), 'changed_objects': sum((any((entry['target'] != entry['source'] for entry in records if entry['path_id'] == path_id)) for path_id in fields_by_object)), 'translation_count': len({entry['lookup_source'] for entry in records}), 'slot_count': len(records), 'translations': records}

def verify_file(path: Path, report: dict) -> None:
    source_path = Path(report['source'])
    source_data = source_path.read_bytes()
    target_data = path.read_bytes()
    if sha256(source_data) != report['source_sha256'] or sha256(target_data) != report['destination_sha256']:
        raise ValueError(f'Scene hash verification failed: {path.name}')
    source = load_scene(source_path, source_data)
    target = load_scene(path, target_data)
    if set(source.objects) != set(target.objects) or source.externals != target.externals:
        raise ValueError(f'Serialized scene structure changed: {path.name}')
    records = defaultdict(list)
    for entry in report['translations']:
        records[entry['path_id']].append(entry)
    for path_id, target_obj in target.objects.items():
        source_obj = source.objects[path_id]
        if target_obj.type != source_obj.type:
            raise ValueError(f'Serialized object type changed: {path.name}:{path_id}')
        target_raw = target_obj.get_raw_data()
        restored = target_raw
        if path_id in records:
            if script_type(target_obj) != script_type(source_obj):
                raise ValueError(f'Component reference changed: {path.name}:{path_id}')
            for entry in sorted(records[path_id], key=lambda item: item['target_offset'], reverse=True):
                offset = entry['target_offset']
                expected = field_bytes(entry['target'])
                if offset % 4 or target_raw[offset:offset + len(expected)] != expected:
                    raise ValueError(f'Field/padding readback failed: {path.name}:{path_id}:{offset}')
                restored = restored[:offset] + field_bytes(entry['source']) + restored[offset + len(expected):]
        if restored != source_obj.get_raw_data():
            raise ValueError(f'Untargeted object bytes changed: {path.name}:{path_id}')

def main() -> None:
    if STAGE_ROOT.exists():
        raise FileExistsError(f'Refusing to overwrite {STAGE_ROOT}')
    *lookup_tables, _ = read_translations(TRANSLATION_ARCHIVE)
    manifest: dict = {'schema_version': 2, 'runtime_tested': False, 'source_root': str(SOURCE_ROOT), 'database': str(TRANSLATION_ARCHIVE), 'database_sha256': sha256(TRANSLATION_ARCHIVE.read_bytes()), 'files': []}
    for relative, fields in SCENE_FIELDS.items():
        source = SOURCE_ROOT / relative
        destination = STAGE_ROOT / 'romfs' / 'Data' / relative
        record = patch_file(source, destination, fields, lookup_tables)
        verify_file(destination, record)
        manifest['files'].append(record)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'manifest': str(MANIFEST_PATH), 'files': len(manifest['files']), 'slots': sum((record['slot_count'] for record in manifest['files']))}, ensure_ascii=False))
if __name__ == '__main__':
    main()
