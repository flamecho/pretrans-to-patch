from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
WORK = Path(__file__).resolve().parent
TOOLS = Path(_ptp_config.value('input_934e54ce5d'))
VN_SCRIPTS = Path(_ptp_config.value('input_df555bd5d2'))
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(VN_SCRIPTS))
sys.path.insert(0, str(WORK / 'pydeps'))
from fontTools.ttLib import TTFont
from bws_ffu_font import read_uf, utf8key
from bws_gbnl import read as read_gbnl
from bws_glossary import read as read_glossary
from bwolves_extract import EXCLUDE_FILES, scan
from cpk import CPK
from gstl_native import read as read_gstl
PATCH = Path(_ptp_config.value('input_b9e899858f'))
PATCH_SHA256 = 'c29ba97f4ed1abb873e8aa1a6ea3849737f78e1fde096c47f982923e1883b912'
FONT_DIR = Path(_ptp_config.value('input_94e70de8b5'))
FONTS = {'msgfont': FONT_DIR / '文鼎PL简报宋' / 'gbsn00lp.ttf', 'sysfont': FONT_DIR / '寒蝉锦书宋' / 'ChillJinshuSongCCBold.otf'}
OUT = WORK / 'font_coverage_audit.json'
ASCII_OUT = WORK / 'font_coverage_console.txt'
TARGET_PREFIX = 'atmosphere/contents/010049A022BA0000/romfs/CONTENTS/'
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|#[A-Za-z]+')
KANA = re.compile('[\\u3040-\\u309f\\u30a0-\\u30fa\\u30fd-\\u30ff]')
DISPLAY_TABLES = {'DATABASE/strSystem.gstr', 'DATABASE/strOption.gstr', 'DATABASE/strGame.gstr', 'DATABASE/strNameEntry.gstr'}
GLOSSARY = {'SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'}

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def visible_characters(text: str) -> set[str]:
    text = MACRO.sub('', text)
    return {char for char in text if ord(char) >= 32 and ord(char) != 127}

def cmap_of(path: Path) -> set[int]:
    with TTFont(path, lazy=True) as font:
        cmap = font.getBestCmap()
        assert cmap is not None
        return set(cmap)

def ffu_nonblank(font, char: str) -> bool:
    if char.isspace():
        return True
    key = utf8key(char)
    if key not in font.mapping:
        return False
    width, height, packed = font.glyphs[font.mapping[key]]
    stride = (width + 7) // 8 * 8
    if font.prefix:
        alpha = [font.prefix[8 + 4 * i + 3] for i in range(16)]
    else:
        alpha = [i * 17 for i in range(16)]
    row_bytes = stride // 2
    for row in range(height):
        for byte in packed[row * row_bytes:(row + 1) * row_bytes]:
            if alpha[byte >> 4] or alpha[byte & 15]:
                return True
    return False

def main() -> None:
    assert PATCH.is_file() and sha(PATCH.read_bytes()) == PATCH_SHA256
    for path in FONTS.values():
        assert path.is_file(), path
    surfaces: dict[str, set[str]] = defaultdict(set)
    localized_surfaces: dict[str, set[str]] = defaultdict(set)
    localized_strings: dict[str, list[dict]] = defaultdict(list)
    kana_candidates: dict[str, list[dict]] = defaultdict(list)
    counts = Counter()
    non_target_db = []
    cpk_paths = {}
    with zipfile.ZipFile(PATCH) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        for name in ('DATA.cpk', 'SYSTEM.cpk'):
            members = [n for n in archive.namelist() if n == TARGET_PREFIX + name]
            assert len(members) == 1, members
            payload = archive.read(members[0])
            path = WORK / 'current_patch' / name
            assert path.is_file() and path.read_bytes() == payload
            cpk_paths[name] = {'bytes': len(payload), 'sha256': sha(payload)}
    data_cpk = CPK(str(WORK / 'current_patch' / 'DATA.cpk'))
    try:
        with tempfile.TemporaryDirectory(prefix='bws_cov_', dir=WORK) as temp_name:
            temp = Path(temp_name)
            for entry in data_cpk.entries:
                member = entry['name'].replace('\\', '/')
                if not member.upper().endswith('.DAT'):
                    continue
                root = member.split('/', 1)[0].upper()
                if root not in {'SCRIPT', 'SCRIPT_FD'} or Path(member).name in EXCLUDE_FILES:
                    continue
                raw = data_cpk.raw(entry)
                assert len(raw) == entry['ExtractSize']
                if member in GLOSSARY:
                    rows = read_glossary(raw)
                    for row in rows:
                        for field in ('term', 'definition'):
                            chars = visible_characters(row[field])
                            surfaces['glossary'].update(chars)
                            localized_surfaces['glossary'].update(chars)
                            counts['glossary_' + field] += 1
                    continue
                if not raw.startswith(b'STCM2L'):
                    counts['non_stcm_script_members'] += 1
                    continue
                safe = re.sub('[^A-Za-z0-9_.-]', '_', member)
                script = temp / safe
                script.write_bytes(raw)
                for offset, role, ident, text, boundary in scan(script):
                    kind = {'TEXT': 'scenario_text', 'NAME': 'nameplates', 'TITLE': 'titles', 'OPTION': 'choices'}.get(role)
                    if kind:
                        chars = visible_characters(text)
                        surfaces[kind].update(chars)
                        if KANA.search(text):
                            if len(kana_candidates[kind]) < 30:
                                kana_candidates[kind].append({'member': member, 'id': ident, 'text': text})
                        else:
                            localized_surfaces[kind].update(chars)
                            localized_strings[kind].append({'member': member, 'id': ident, 'text': text})
                        counts[kind + '_records'] += 1
                counts['parsed_stcm_scripts'] += 1
        for entry in data_cpk.entries:
            member = entry['name'].replace('\\', '/')
            if member not in DISPLAY_TABLES and (not member.lower().endswith('.gbin')):
                continue
            raw = data_cpk.raw(entry)
            assert len(raw) == entry['ExtractSize']
            if member in DISPLAY_TABLES:
                table = read_gstl(raw)
                for row in table['rows']:
                    if 'IDS_NAME_NG_WORD' in row['key']:
                        continue
                    chars = visible_characters(row['value'])
                    surfaces['system_tables'].update(chars)
                    if KANA.search(row['value']):
                        if len(kana_candidates['system_tables']) < 30:
                            kana_candidates['system_tables'].append({'member': member, 'key': row['key'], 'text': row['value']})
                    else:
                        localized_surfaces['system_tables'].update(chars)
                        localized_strings['system_tables'].append({'member': member, 'key': row['key'], 'text': row['value']})
                    counts['system_table_values'] += 1
            elif member == 'DATABASE/dbSwitchTxt.gbin':
                table = read_gbnl(raw)
                for row in table['values']:
                    chars = visible_characters(row['text'])
                    surfaces['system_text_tokens'].update(chars)
                    if KANA.search(row['text']):
                        if len(kana_candidates['system_text_tokens']) < 30:
                            kana_candidates['system_text_tokens'].append({'member': member, 'row': row['row'], 'column': row['column'], 'text': row['text']})
                    else:
                        localized_surfaces['system_text_tokens'].update(chars)
                        localized_strings['system_text_tokens'].append({'member': member, 'row': row['row'], 'column': row['column'], 'text': row['text']})
                    counts['system_text_token_values'] += 1
            else:
                try:
                    table = read_gbnl(raw)
                except Exception as error:
                    counts['unparsed_gbin'] += 1
                    continue
                candidates = [row['text'] for row in table['values'] if re.search('[\\u3040-\\u30ff]', row['text'])]
                if candidates:
                    non_target_db.append({'member': member, 'kana_candidate_values': len(candidates), 'examples': candidates[:4]})
    finally:
        data_cpk.f.close()
    surfaces['dynamic_default_names'].update(visible_characters('菲奥娜'))
    localized_surfaces['dynamic_default_names'].update(visible_characters('菲奥娜'))
    localized_strings['dynamic_default_names'].append({'text': '菲奥娜'})
    required = set().union(*localized_surfaces.values())
    system_cpk = CPK(str(WORK / 'current_patch' / 'SYSTEM.cpk'))
    try:
        patched_ffus = {}
        for entry in system_cpk.entries:
            member = entry['name'].replace('\\', '/')
            if member in {'window/font/msgfont.ffu', 'window/font/sysfont.ffu'}:
                payload = system_cpk.raw(entry)
                assert len(payload) == entry['ExtractSize']
                patched_ffus[Path(member).stem] = read_uf(payload)
                counts[Path(member).stem + '_font_glyphs'] = len(patched_ffus[Path(member).stem].glyphs)
                counts[Path(member).stem + '_font_mappings'] = len(patched_ffus[Path(member).stem].mapping)
    finally:
        system_cpk.f.close()
    faces = {}
    for label, path in FONTS.items():
        cmap = cmap_of(path)
        missing = sorted((char for char in required if ord(char) not in cmap), key=ord)
        faces[label] = {'path': str(path), 'sha256': sha(path.read_bytes()), 'cmap_codepoints': len(cmap), 'required_characters': len(required), 'missing_characters': missing, 'missing_count': len(missing), 'missing_contexts': {char: next((item for strings in localized_strings.values() for item in strings if char in item['text']), None) for char in missing}}
    current_ffu = {}
    for label, font in patched_ffus.items():
        missing_mapping = sorted((char for char in required if utf8key(char) not in font.mapping), key=ord)
        blank = sorted((char for char in required if not ffu_nonblank(font, char)), key=ord)
        current_ffu[label] = {'required_characters': len(required), 'missing_utf8_mappings': missing_mapping, 'missing_mapping_count': len(missing_mapping), 'blank_required_glyphs': blank, 'blank_required_count': len(blank)}
    report = {'baseline_patch': str(PATCH), 'baseline_patch_sha256': PATCH_SHA256, 'cpk': cpk_paths, 'surfaces': {key: {'unique_characters': len(value), 'characters': ''.join(sorted(value, key=ord))} for key, value in sorted(surfaces.items())}, 'localized_surfaces': {key: {'unique_characters': len(value), 'characters': ''.join(sorted(value, key=ord))} for key, value in sorted(localized_surfaces.items())}, 'japanese_kana_candidate_examples': dict(kana_candidates), 'required_union': {'unique_characters': len(required), 'characters': ''.join(sorted(required, key=ord))}, 'counts': dict(counts), 'font_faces': faces, 'current_packaged_ffu': current_ffu, 'other_gbin_kana_candidates': non_target_db, 'coverage_complete': all((not row['missing_count'] for row in faces.values()))}
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    console = json.dumps({'coverage_complete': report['coverage_complete'], 'required_unique_characters': len(required), 'required_codepoints': ' '.join((f'U+{ord(c):04X}' for c in sorted(required, key=ord))), 'surfaces': {k: len(v) for k, v in surfaces.items()}, 'localized_surfaces': {k: len(v) for k, v in localized_surfaces.items()}, 'font_face_missing': {k: v['missing_count'] for k, v in faces.items()}, 'current_ffu_missing': {k: {'mapping': v['missing_mapping_count'], 'blank': v['blank_required_count']} for k, v in current_ffu.items()}, 'japanese_kana_candidate_examples': dict(kana_candidates), 'japanese_kana_candidate_sample_counts': {k: len(v) for k, v in kana_candidates.items()}, 'other_gbin_kana_candidate_counts': {v['member']: v['kana_candidate_values'] for v in non_target_db}, 'report': str(OUT)}, ensure_ascii=True, indent=2)
    ASCII_OUT.write_text(console + '\n', encoding='ascii')
    print(console)
if __name__ == '__main__':
    main()
