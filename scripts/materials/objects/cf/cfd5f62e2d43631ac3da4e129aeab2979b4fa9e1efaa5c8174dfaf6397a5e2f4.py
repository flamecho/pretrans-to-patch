"""Export untranslated dictionary, quiz, and mythology story paragraphs."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
import argparse
import json
from pathlib import Path
import re
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts'))
sys.path.insert(0, str(ROOT / 'tools'))
import nsp_nca_romfs
from build_kamigami_patch import DEFAULT_AUX_TARGET, DEFAULT_DB, DEFAULT_NSP, TranslationMap
DEFAULT_OUTPUT = ROOT / '提取结果' / '[NS-JP]神々の悪戯 Unite Edition_待补译文本.txt'

def is_japanese(text: str) -> bool:
    return any((12288 <= ord(char) <= 12351 or 12352 <= ord(char) <= 12543 or 12688 <= ord(char) <= 13311 or (13312 <= ord(char) <= 40959) or (63744 <= ord(char) <= 64255) or (131072 <= ord(char) <= 191471) for char in text))

def paragraphs(text: str):
    normalized = text.replace('\r\n', '\n').replace('\r', '\n')
    for paragraph in re.split('\\n\\s*\\n', normalized):
        paragraph = paragraph.replace('\n', '').strip()
        if paragraph and is_japanese(paragraph):
            yield paragraph

def json_text_fields(value):
    if isinstance(value, str):
        if value and is_japanese(value):
            yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from json_text_fields(child)
    elif isinstance(value, list):
        for child in value:
            yield from json_text_fields(child)

def fetch_data_bundle(nsp_path: Path) -> bytes:
    nsp, program, header, romfs = nsp_nca_romfs.open_romfs(str(nsp_path), nsp_nca_romfs.load_keys(str(ROOT / 'tools' / _ptp_config.value('credentials_5b079ec1c3'))))
    try:
        return next((romfs.file_bytes(offset, size) for kind, path, offset, size in romfs.entries() if kind == 'file' and path == '//Data/data.unity3d'))
    finally:
        nsp.f.close()

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--nsp', type=Path, default=DEFAULT_NSP)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--aux-target', type=Path, default=DEFAULT_AUX_TARGET)
    parser.add_argument('--out', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if not args.nsp.is_file() or not args.db.is_file() or (not args.aux_target.is_file()):
        raise FileNotFoundError('the source NSP, SQLite archive, and auxiliary translation file are required')
    import UnityPy
    translations = TranslationMap(args.db)
    bundle = fetch_data_bundle(args.nsp)
    all_paragraphs = []
    sqlite_covered = set()
    counts = {'dictionary': 0, 'quiz': 0, 'mythology_short': 0}
    seen = set()
    for obj in UnityPy.load(bundle).objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        raw = asset.m_Script.decode('utf-8') if isinstance(asset.m_Script, bytes) else asset.m_Script
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        if asset.m_Name == 'dictionary' and isinstance(data.get('data'), list):
            category = 'dictionary'
        elif asset.m_Name == 'MythologyMonologue' and isinstance(data.get('data'), list):
            category = 'mythology_short'
        elif 'pantheonclassData' in data or 'QuizItemClassdata' in data:
            category = 'quiz'
        else:
            continue
        for source in json_text_fields(data):
            target, match_kind, _ = translations.lookup(source)
            for paragraph in paragraphs(source):
                if paragraph not in seen:
                    seen.add(paragraph)
                    all_paragraphs.append((category, paragraph))
                if target is not None:
                    sqlite_covered.add(paragraph)
    auxiliary_targets = args.aux_target.read_text(encoding='utf-8-sig').splitlines()
    if len(auxiliary_targets) != len(all_paragraphs):
        raise ValueError(f'source/translation line count mismatch: {len(all_paragraphs)} source paragraphs, {len(auxiliary_targets)} auxiliary translations')
    output = []
    for (category, paragraph), target in zip(all_paragraphs, auxiliary_targets):
        if paragraph in sqlite_covered or target.strip():
            continue
        output.append(paragraph)
        counts[category] += 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text('\n'.join(output) + ('\n' if output else ''), encoding='utf-8-sig' if output else 'utf-8')
    print(f'Exported {len(output)} unique paragraphs to {args.out}')
    print(f'Category paragraph counts: {counts}')
if __name__ == '__main__':
    main()
