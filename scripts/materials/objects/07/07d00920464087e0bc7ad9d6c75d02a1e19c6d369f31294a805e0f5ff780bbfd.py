from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter, defaultdict
from copy import deepcopy
from bisect import bisect_right
import gc
import hashlib
import json
import math
import re
import shutil
import sys
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath
import UnityPy
ROOT = Path(_ptp_config.value('input_ba686fbee6'))
REPORTS = ROOT / 'reports'
OUTPUT_DIR = Path(_ptp_config.value('input_72352aeb09'))
VERSION = '0.3.6'
DATE = '2026-12-04'
TITLE_ID = '010090802801A000'
BUILD_ID = 'AEF1FB44A4223FBA3CC364199CE3AA67'
BASE_STAGE = ROOT / 'stage_complete_eden_2026-12-04_v0.3.5_from_v0.3.0'
BASE_PAYLOAD = BASE_STAGE / 'payload'
BASE_DOCUMENTS = BASE_STAGE / 'documents'
BASE_RELEASE_REPORT = REPORTS / 'complete_release_2026-12-04_v0.3.5.json'
BASE_ZIP = OUTPUT_DIR / 'sins_of_KALEIDO_简体中文补丁_v0.3.5_20261204_完整Eden版.zip'
BASE_ZIP_SHA256 = '77cbbf31b61107f77332eb0d197575791122e698b1e0124bd035a44d8c44652a'
STAGE = ROOT / f'stage_complete_eden_{DATE}_v{VERSION}_from_v0.3.5_rebuild11'
PAYLOAD = STAGE / 'payload'
DOCUMENTS = STAGE / 'documents'
PACKAGE = OUTPUT_DIR / f'sins_of_KALEIDO_简体中文补丁_v{VERSION}_20261204_完整Eden版.zip'
REPORT = REPORTS / f'complete_release_{DATE}_v{VERSION}.json'
WRAP_REPORT = REPORTS / f'soft_wrap_audit_{DATE}_v{VERSION}.json'
WRAP_DOC_NAME = 'SOFT-WRAP-AUDIT.json'
SOURCE_SCRIPT_ROOT = ROOT / 'source_unpack' / 'verified_scripts'
UNPACK_SUMMARY = ROOT / 'source_unpack' / 'unpack_summary.json'
EXTRACTION_ROWS = REPORTS / 'extraction_reaudit' / 'extract_input' / 'extraction_rows.json'
FONT_BUNDLE_NAME = 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'
FONT_PATH_ID = 1819872639284577998
PREFAB_REPORT = REPORTS / 'font_spacing_prefabs_2026-12-02.json'
NAMEPLATE_REPORT = REPORTS / 'nameplate_zh.json'
MANUAL_WRAP_LEDGER = REPORTS / 'soft_wrap_manual_2026-12-04_v0.3.6.json'
PAUSE_REVIEW = REPORTS / 'soft_wrap_pause_review_2026-12-04_v0.3.6.json'
sys.path.insert(0, str(ROOT / 'scripts'))
from build_addressables_catalog_v2 import build_candidate
from term_hyphen_v0_3_6 import OLD_TERM, NEW_TERM, canonical_text, canonical_tree, apply_term_change, verify_packaged_term_change
try:
    import spookyhash
except ImportError as error:
    raise RuntimeError('The project environment must provide spookyhash.') from error
STYLE_TAG_RE = re.compile('</?style(?:\\s*=\\s*(?:\\"[^\\"]*\\"|\'[^\']*\'|[^\\s>]+))?\\s*>', re.IGNORECASE)
PUNCTUATION_RUN_RE = re.compile('(?:[，,。．.!！?？、；;：:]+|[…⋯]+|[—―⸺─]+)')
GENERIC_TAG_RE = re.compile('<[^>]*>')
BRACE_TOKEN_RE = re.compile('\\{[^{}]*\\}')
PRINTF_TOKEN_RE = re.compile('%(?:\\d+\\$)?[-+#0 ]*(?:\\d+|\\*)?(?:\\.(?:\\d+|\\*))?[diuoxXfFeEgGaAcsp]')
CONJUNCTIONS = ('即使', '虽然', '既然', '如果', '只要', '否则', '因此', '所以', '于是', '不过', '然而', '但是', '同时', '另外', '接着', '随后', '而且', '可是', '反而', '不过', '结果', '总之', '可惜', '也就是说')
OPENING_PUNCTUATION = set('「『（([【《〈〔〖〘〚“‘')
CLOSING_PUNCTUATION = set('」』）)]】》〉〕〗〙〛，。！？；：、,.!?;:%％…')
SENTENCE_PUNCTUATION = set('。！？!?')
COMMA_PUNCTUATION = set('，,、')
CLAUSE_PUNCTUATION = set('；;：:')
ELLIPSIS_PUNCTUATION = set('…⋯')
DASH_PUNCTUATION = set('—―⸺─')
DEPENDENT_PREFIXES = _ptp_config.value('dependent_prefixes_4726f9ca51')
DEPENDENT_SUFFIXES = set('的地得着过了并和与及或把将被让对向从为给所不没未无非别要会能')
OPTIONAL_WRAP_TRIGGER = 15
MIN_READABLE_LINE_CHARS = 1
ELLIPSIS_CONTINUATIONS = ('但是', '不过', '然而', '可是', '所以', '因此', '于是', '然后', '接着', '随后', '我', '你', '他', '她', '它', '那', '这')
OBJECT_ATTACHED_VERBS = set('找看想做说问给拿让听救吃喝用叫带选提开关写读拿放取等欢爱教帮')
PROTECTED_HAN_BIGRAMS: set[str] = set()
PROTECTED_NAMES_BY_FIRST: dict[str, tuple[str, ...]] = {}
PROTECTED_NAMES_SOURCE_ID: int | None = None

class ReflowError(RuntimeError):
    pass

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def read_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding='utf-8'))

def tree_ref_map(tree: dict) -> tuple[dict[int, dict], dict[int, list[dict]]]:
    refs = {row['rid']: row for row in tree['references']['RefIds']}
    lines: dict[int, list[dict]] = defaultdict(list)
    for row in refs.values():
        line_index = row.get('data', {}).get('lineIndex')
        if line_index is not None:
            lines[line_index].append(row)
    return (refs, dict(lines))

def script_container(path: Path):
    return script_container_from_bytes(path.read_bytes(), path)

def script_container_from_bytes(raw: bytes, label: Path):
    env = UnityPy.load(raw)
    monos = [obj for obj in env.objects if obj.type.name == 'MonoBehaviour']
    if len(monos) != 1:
        raise ReflowError(f'{label.name}: expected 1 MonoBehaviour, found {len(monos)}')
    obj = monos[0]
    tree = obj.read_typetree()
    refs, lines = tree_ref_map(tree)
    return {'path': label, 'environment': env, 'bundle_file': next(iter(env.files.values())), 'mono_object': obj, 'tree': tree, 'references': refs, 'lines': lines, 'payloads': {(o.path_id, o.type.name): o.get_raw_data() for o in env.objects}}

def command_at(container: dict, line_index: int, kind: str | None=None):
    candidates = [row for row in container['lines'].get(line_index, []) if row['type']['class'] == 'CommandScriptLine']
    if len(candidates) != 1:
        raise ReflowError(f"{container['tree'].get('m_Name')}:{line_index}: expected one script line")
    command = container['references'][candidates[0]['data']['command']['rid']]
    if kind and command['type']['class'] != kind:
        raise ReflowError(f"{container['tree'].get('m_Name')}:{line_index}: expected {kind}, got {command['type']['class']}")
    return command

def read_font_metrics(font_path: Path) -> tuple[dict[int, float], dict]:
    env = UnityPy.load(font_path.read_bytes())
    fonts = [obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and obj.path_id == FONT_PATH_ID]
    if len(fonts) != 1:
        raise ReflowError(f'Cannot uniquely read font asset {FONT_PATH_ID} from {font_path}')
    tree = fonts[0].read_typetree()
    face = tree['m_FaceInfo']
    glyphs = {row['m_Index']: row for row in tree['m_GlyphTable']}
    advance_by_cp: dict[int, float] = {}
    for char in tree['m_CharacterTable']:
        glyph = glyphs.get(char['m_GlyphIndex'])
        if glyph is None:
            raise ReflowError(f"Font character has no glyph: U+{char['m_Unicode']:04X}")
        advance_by_cp[char['m_Unicode']] = float(glyph['m_Metrics']['m_HorizontalAdvance'])
    return (advance_by_cp, {'asset_name': tree.get('m_Name'), 'family_name': face.get('m_FamilyName'), 'style_name': face.get('m_StyleName'), 'point_size': float(face['m_PointSize']), 'line_height': float(face['m_LineHeight']), 'glyph_count': len(glyphs), 'character_count': len(advance_by_cp), 'font_bundle': font_path.name, 'font_path_id': FONT_PATH_ID})

def inspect_profiles(payload: Path, font_face: dict) -> tuple[dict[str, dict], dict]:
    report = read_json(PREFAB_REPORT)
    switch_root = payload / 'romfs/Data/StreamingAssets/aa/Switch'
    profiles: dict[str, dict] = {}
    profile_components = {}
    for row in report:
        prefab_name = PurePosixPath(row['container'][0]).stem.upper()
        text = next((entry for entry in row['texts'] if entry['name'] in ('DialogueText', 'Text')), None)
        if text is None:
            continue
        bundle_path = switch_root / f"{row['bundle']}.bundle"
        env = UnityPy.load(bundle_path.read_bytes())
        by_id = {obj.path_id: obj for obj in env.objects}
        component = by_id.get(text['path_id'])
        if component is None:
            raise ReflowError(f"Cannot locate text component {text['path_id']} in {bundle_path.name}")
        tree = component.read_typetree()
        rect = text['rect']['m_SizeDelta']
        size = float(tree['m_fontSize'])
        spacing = float(tree['m_characterSpacing'])
        line_spacing = float(tree['m_lineSpacing'])
        point_size = float(font_face['point_size'])
        line_pitch = float(font_face['line_height']) * size / point_size + line_spacing
        max_rows = int(math.floor((float(rect['y']) + 1e-06) / line_pitch))
        fullwidth_cp = ord('漢')
        if fullwidth_cp not in tree.get('m_CharacterTable', []):
            pass
        profiles[prefab_name] = {'source_prefab': row['container'][0], 'bundle': row['bundle'], 'text_component_path_id': text['path_id'], 'text_component_name': text['name'], 'box_width': float(rect['x']), 'box_height': float(rect['y']), 'font_size': size, 'font_point_size': point_size, 'character_spacing': spacing, 'line_spacing': line_spacing, 'line_pitch': line_pitch, 'max_rows': max_rows, 'text_wrapping_mode': tree.get('m_TextWrappingMode'), 'overflow_mode': tree.get('m_overflowMode'), 'auto_sizing': bool(tree.get('m_enableAutoSizing', 0)), 'font_size_min': float(tree.get('m_fontSizeMin', size)), 'font_size_max': float(tree.get('m_fontSizeMax', size)), 'margin': tree.get('m_margin'), 'font_asset': tree.get('m_fontAsset')}
        profile_components[prefab_name] = {'font_asset': tree.get('m_fontAsset'), 'font_size': size, 'character_spacing': spacing, 'line_spacing': line_spacing, 'wrap_mode': tree.get('m_TextWrappingMode'), 'overflow_mode': tree.get('m_overflowMode'), 'margin': tree.get('m_margin')}
    required = {'NORMAL', 'AUTOMODE', 'CENTER', 'RIGHTBOTTOM', 'FULLSCREEN', 'RIGHTCENTER', 'LEFTCENTER'}
    if profiles.keys() < required:
        raise ReflowError(f'Missing message display profiles: {sorted(required - profiles.keys())}')
    profiles['NORMAL']['capacity_profile_names'] = ['NORMAL', 'AUTOMODE']
    profiles['NORMAL']['max_rows_all_supported_modes'] = min(profiles['NORMAL']['max_rows'], profiles['AUTOMODE']['max_rows'])
    profiles['NORMAL']['fullwidth_capacities'] = {}
    profiles['NORMAL']['fullwidth_equivalent_capacity'] = None
    return (profiles, profile_components)

def fallback_advance(codepoint: int, font_point_size: float) -> float:
    char = chr(codepoint)
    if unicodedata.combining(char):
        return 0.0
    east_asian = unicodedata.east_asian_width(char)
    if east_asian in ('F', 'W'):
        return font_point_size
    if east_asian == 'A':
        return font_point_size
    return font_point_size * 0.5

def char_width(char: str, profile: dict, advance_by_cp: dict[int, float], *, track_missing: set[int] | None=None) -> float:
    if char in ('\u200b', '\u200c', '\u200d', '\ufeff'):
        return 0.0
    codepoint = ord(char)
    advance = advance_by_cp.get(codepoint)
    if advance is None:
        if track_missing is not None and char.strip():
            track_missing.add(codepoint)
        advance = fallback_advance(codepoint, profile['font_point_size'])
    return advance * profile['font_size'] / profile['font_point_size']

def build_protected_names() -> list[str]:
    global PROTECTED_NAMES_BY_FIRST, PROTECTED_NAMES_SOURCE_ID
    data = read_json(NAMEPLATE_REPORT)
    translations = data.get('translations', {})
    names = {value for value in translations.values() if isinstance(value, str) and len(value) > 1}
    names.update({OLD_TERM, NEW_TERM})
    result = sorted(names, key=lambda value: (-len(value), value))
    by_first: dict[str, list[str]] = defaultdict(list)
    for name in result:
        by_first[name[0]].append(name)
    PROTECTED_NAMES_BY_FIRST = {first: tuple(values) for first, values in by_first.items()}
    PROTECTED_NAMES_SOURCE_ID = id(result)
    return result

def tokenize(raw: str, protected_names: list[str]) -> list[str]:
    global PROTECTED_NAMES_BY_FIRST, PROTECTED_NAMES_SOURCE_ID
    if protected_names and PROTECTED_NAMES_SOURCE_ID != id(protected_names):
        by_first: dict[str, list[str]] = defaultdict(list)
        for name in protected_names:
            if name:
                by_first[name[0]].append(name)
        PROTECTED_NAMES_BY_FIRST = {first: tuple(sorted(values, key=lambda value: (-len(value), value))) for first, values in by_first.items()}
        PROTECTED_NAMES_SOURCE_ID = id(protected_names)
    result: list[str] = []
    i = 0
    while i < len(raw):
        if raw[i] in '\r\n':
            result.append(raw[i])
            i += 1
            continue
        name = next((candidate for candidate in PROTECTED_NAMES_BY_FIRST.get(raw[i], ()) if raw.startswith(candidate, i)), None)
        if name:
            result.append(name)
            i += len(name)
            continue
        match = STYLE_TAG_RE.match(raw, i)
        if match:
            result.append(match.group(0))
            i = match.end()
            continue
        match = GENERIC_TAG_RE.match(raw, i)
        if match:
            result.append(match.group(0))
            i = match.end()
            continue
        match = BRACE_TOKEN_RE.match(raw, i)
        if match:
            result.append(match.group(0))
            i = match.end()
            continue
        match = PRINTF_TOKEN_RE.match(raw, i)
        if match:
            result.append(match.group(0))
            i = match.end()
            continue
        match = re.match('"[^"\\r\\n{}<>]{1,24}"', raw[i:])
        if match:
            result.append(match.group(0))
            i += len(match.group(0))
            continue
        match = PUNCTUATION_RUN_RE.match(raw, i)
        if match:
            result.append(match.group(0))
            i = match.end()
            continue
        match = re.match("[A-Za-z0-9]+(?:[._'’:/+-][A-Za-z0-9]+)*(?:\\s+[A-Za-z0-9]+(?:[._'’:/+-][A-Za-z0-9]+)*)*", raw[i:])
        if match:
            result.append(match.group(0))
            i += len(match.group(0))
            continue
        char = raw[i]
        if result and unicodedata.combining(char):
            result[-1] += char
        else:
            result.append(char)
        i += 1
    return result

def token_metrics(token: str, profile: dict, advance_by_cp: dict[int, float], missing: set[int]) -> tuple[float, int, str]:
    if not token or token in ('\n', '\r'):
        return (0.0, 0, '')
    if STYLE_TAG_RE.fullmatch(token) or GENERIC_TAG_RE.fullmatch(token):
        return (0.0, 0, '')
    if token == '{GivenName}':
        visible = '尤尔伍德'
        widths = [char_width(ch, profile, advance_by_cp, track_missing=missing) for ch in visible]
        return (sum(widths), len(visible), visible)
    if BRACE_TOKEN_RE.fullmatch(token):
        if re.fullmatch('\\{\\d+\\}', token):
            sample = '888'
            widths = [char_width(ch, profile, advance_by_cp, track_missing=missing) for ch in sample]
            return (sum(widths), len(sample), sample)
        return (0.0, 0, '')
    visible = token
    widths = [char_width(ch, profile, advance_by_cp, track_missing=missing) for ch in visible if ch not in ('\u200b', '\u200c', '\u200d', '\ufeff')]
    return (sum(widths), len(widths), visible)

def profile_width(atoms: list[str], start: int, end: int, profile: dict, advance_by_cp: dict[int, float], missing: set[int]) -> float:
    advance_sum = 0.0
    char_count = 0
    for atom in atoms[start:end]:
        w, count, _ = token_metrics(atom, profile, advance_by_cp, missing)
        advance_sum += w
        char_count += count
    if char_count > 1:
        advance_sum += (char_count - 1) * profile['character_spacing']
    return advance_sum

def build_width_prefix(atoms: list[str], profile: dict, advance_by_cp: dict[int, float], missing: set[int]) -> tuple[list[float], list[int], list[str]]:
    advance_prefix = [0.0]
    char_prefix = [0]
    visible_atoms = []
    for atom in atoms:
        width, count, visible = token_metrics(atom, profile, advance_by_cp, missing)
        advance_prefix.append(advance_prefix[-1] + width)
        char_prefix.append(char_prefix[-1] + count)
        visible_atoms.append(visible)
    return (advance_prefix, char_prefix, visible_atoms)

def build_visible_context(atoms: list[str], profile: dict, advance_by_cp: dict[int, float], missing: set[int]) -> tuple[list[str], list[int], list[str], list[str]]:
    visible_atoms = []
    visible_prefix = [0]
    for atom in atoms:
        _, count, visible = token_metrics(atom, profile, advance_by_cp, missing)
        visible_atoms.append(visible)
        visible_prefix.append(visible_prefix[-1] + count)
    left_at_cut = [''] * (len(atoms) + 1)
    last = ''
    for cut in range(len(atoms) + 1):
        if cut and visible_atoms[cut - 1]:
            last = visible_atoms[cut - 1]
        left_at_cut[cut] = last
    right_at_cut = [''] * (len(atoms) + 1)
    next_visible = ''
    for cut in range(len(atoms), -1, -1):
        if cut < len(atoms) and visible_atoms[cut]:
            next_visible = visible_atoms[cut]
        right_at_cut[cut] = next_visible
    return (visible_atoms, visible_prefix, left_at_cut, right_at_cut)

def width_from_prefix(prefix: tuple[list[float], list[int], list[str]], start: int, end: int, profile: dict) -> float:
    advance_prefix, char_prefix, _ = prefix
    count = char_prefix[end] - char_prefix[start]
    width = advance_prefix[end] - advance_prefix[start]
    if count > 1:
        width += (count - 1) * profile['character_spacing']
    return width

def shown_atoms(atoms: list[str], profile: dict, advance_by_cp: dict[int, float], missing: set[int]) -> list[str]:
    result = []
    for atom in atoms:
        if atom in ('\n', '\r'):
            continue
        _, _, visible = token_metrics(atom, profile, advance_by_cp, missing)
        if visible:
            result.append(visible)
    return result

def last_visible(atoms: list[str], end: int, profile: dict, advance_by_cp: dict[int, float], missing: set[int]) -> str:
    for atom in reversed(atoms[:end]):
        _, _, visible = token_metrics(atom, profile, advance_by_cp, missing)
        if visible:
            return visible[-1]
    return ''

def first_visible(atoms: list[str], start: int, profile: dict, advance_by_cp: dict[int, float], missing: set[int]) -> str:
    for atom in atoms[start:]:
        _, _, visible = token_metrics(atom, profile, advance_by_cp, missing)
        if visible:
            return visible[0]
    return ''

def boundary_cost(atoms: list[str], cut: int, profile: dict, advance_by_cp: dict[int, float], missing: set[int], *, visible_atoms: list[str] | None=None, visible_prefix: list[int] | None=None, left_visible_by_cut: list[str] | None=None, right_visible_by_cut: list[str] | None=None) -> tuple[int, int] | None:
    if visible_atoms is None or visible_prefix is None or left_visible_by_cut is None or (right_visible_by_cut is None):
        visible_atoms, visible_prefix, left_visible_by_cut, right_visible_by_cut = build_visible_context(atoms, profile, advance_by_cp, missing)
    left_atom = left_visible_by_cut[cut]
    right_atom = right_visible_by_cut[cut]
    left = left_atom[-1:] if left_atom else ''
    right = right_atom[:1] if right_atom else ''
    if not left or not right:
        return None
    if left in OPENING_PUNCTUATION or right in CLOSING_PUNCTUATION:
        return None
    if left in ELLIPSIS_PUNCTUATION and right in ELLIPSIS_PUNCTUATION:
        return None
    if left in DASH_PUNCTUATION and right in DASH_PUNCTUATION:
        return None
    if right in ELLIPSIS_PUNCTUATION or right in DASH_PUNCTUATION:
        return None
    if left.isdigit() and right.isdigit():
        return None
    if left.isascii() and left.isalnum() and right.isascii() and right.isalnum():
        return None
    left_count = visible_prefix[cut]
    right_count = visible_prefix[-1] - left_count
    right_preview = ''.join(visible_atoms[cut:min(len(visible_atoms), cut + 8)])
    if left in SENTENCE_PUNCTUATION or left in COMMA_PUNCTUATION:
        return (0, 0)
    if left in CLAUSE_PUNCTUATION:
        return (1, 0)
    if left in ELLIPSIS_PUNCTUATION:
        if left_count < 8 or right_count < 6:
            return None
        if any((right_preview.startswith(word) for word in ELLIPSIS_CONTINUATIONS)):
            return (1, 0)
        if left_count >= 10 and right_count >= 8:
            return (1, 0)
        return None
    if left in DASH_PUNCTUATION:
        if left_count >= 8 and right_count >= 6:
            return (1, 0)
        return None
    if any((right_preview.startswith(word) for word in DEPENDENT_PREFIXES)):
        return None
    if left in '」』）》〉】）':
        return (1, 0)
    if any((right_preview.startswith(word) for word in CONJUNCTIONS)):
        return (2, 0)
    if left in DEPENDENT_SUFFIXES:
        if left == '了' and (any((right_preview.startswith(word) for word in CONJUNCTIONS)) or right in '我你他她它咱这那'):
            return (3, 0)
        return None
    if '㐀' <= left <= '鿿' and '㐀' <= right <= '鿿' and (left + right in PROTECTED_HAN_BIGRAMS):
        return None
    if left in OBJECT_ATTACHED_VERBS and '㐀' <= right <= '鿿':
        return None
    if left in '呢吧啊吗呀嘛啦哟':
        return (3, 0)
    return None

def auto_wrap(text: str, profile: dict, profiles_for_fit: list[dict], advance_by_cp: dict[int, float], protected_names: list[str], missing: set[int]) -> tuple[list[str], list[int], list[float]]:
    atoms = tokenize(text, protected_names)
    if not atoms:
        return ([''], [], [0.0])
    output: list[str] = []
    cuts: list[int] = []
    widths: list[float] = []
    positions = [0]
    for atom in atoms:
        positions.append(positions[-1] + len(atom))
    prefixes = [build_width_prefix(atoms, active, advance_by_cp, missing) for active in profiles_for_fit]
    primary_prefix = None
    for active, prefix in zip(profiles_for_fit, prefixes):
        if active is profile:
            primary_prefix = prefix
            break
    if primary_prefix is None:
        primary_prefix = build_width_prefix(atoms, profile, advance_by_cp, missing)
    visible_atoms, visible_prefix, left_visible_by_cut, right_visible_by_cut = build_visible_context(atoms, profile, advance_by_cp, missing)

    def fits(a: int, b: int) -> bool:
        return all((width_from_prefix(prefix, a, b, active) <= active['box_width'] + 1e-05 for active, prefix in zip(profiles_for_fit, prefixes)))
    segment_start = 0
    while segment_start < len(atoms):
        newline_index = next((index for index in range(segment_start, len(atoms)) if atoms[index] in ('\n', '\r')), len(atoms))
        segment_end = newline_index
        line_start = segment_start
        if line_start == segment_end:
            output.append('')
            widths.append(0.0)
        while line_start < segment_end:
            furthest_fit = line_start
            for end in range(line_start + 1, segment_end + 1):
                if not fits(line_start, end):
                    break
                furthest_fit = end
            if furthest_fit == segment_end:
                output.append(''.join(atoms[line_start:segment_end]))
                widths.append(width_from_prefix(primary_prefix, line_start, segment_end, profile))
                line_start = segment_end
                break
            if furthest_fit == line_start:
                furthest_fit = min(line_start + 1, segment_end)
            candidates = [cut for cut in range(line_start + 1, furthest_fit + 1) if boundary_cost(atoms, cut, profile, advance_by_cp, missing, visible_atoms=visible_atoms, visible_prefix=visible_prefix, left_visible_by_cut=left_visible_by_cut, right_visible_by_cut=right_visible_by_cut) is not None and visible_prefix[cut] - visible_prefix[line_start] >= MIN_READABLE_LINE_CHARS]
            candidate = candidates[-1] if candidates else furthest_fit
            output.append(''.join(atoms[line_start:candidate]))
            widths.append(width_from_prefix(primary_prefix, line_start, candidate, profile))
            cuts.append(positions[candidate])
            line_start = candidate
        if newline_index < len(atoms):
            cuts.append(positions[newline_index])
            segment_start = newline_index + 1
        else:
            segment_start = len(atoms)
    return (output, cuts, widths)

def plan_fixed_lines(flat: str, line_count: int, profiles_for_fit: list[dict], primary_profile: dict, advance_by_cp: dict[int, float], protected_names: list[str], missing: set[int], *, max_boundary_tier: int=3) -> tuple[list[str], list[int], list[float]] | None:
    atoms = tokenize(flat, protected_names)
    if any((atom in ('\n', '\r') for atom in atoms)):
        return None
    n = len(atoms)
    if line_count <= 1:
        if all((profile_width(atoms, 0, n, profile, advance_by_cp, missing) <= profile['box_width'] + 1e-05 for profile in profiles_for_fit)):
            return ([flat], [], [profile_width(atoms, 0, n, primary_profile, advance_by_cp, missing)])
        return None
    if n < line_count:
        return None
    primary_prefix = build_width_prefix(atoms, primary_profile, advance_by_cp, missing)
    profile_prefixes = [primary_prefix if profile is primary_profile else build_width_prefix(atoms, profile, advance_by_cp, missing) for profile in profiles_for_fit]
    visible_atoms, visible_prefix, left_visible_by_cut, right_visible_by_cut = build_visible_context(atoms, primary_profile, advance_by_cp, missing)
    boundaries = {}
    for cut in range(1, n):
        boundaries[cut] = boundary_cost(atoms, cut, primary_profile, advance_by_cp, missing, visible_atoms=visible_atoms, visible_prefix=visible_prefix, left_visible_by_cut=left_visible_by_cut, right_visible_by_cut=right_visible_by_cut)
    legal_boundaries = [cut for cut, cost in boundaries.items() if cost is not None and cost[0] <= max_boundary_tier]
    states: dict[int, tuple[tuple, tuple[int, ...]]] = {0: (((), (), ()), ())}
    for row in range(line_count):
        remaining = line_count - row - 1
        next_states: dict[int, tuple[tuple, tuple[int, ...]]] = {}
        for start, (score, cuts) in states.items():
            max_end = n - remaining
            if remaining:
                first = bisect_right(legal_boundaries, start)
                stop = bisect_right(legal_boundaries, max_end)
                candidate_ends = legal_boundaries[first:stop]
            else:
                candidate_ends = [n]
            for end in candidate_ends:
                if visible_prefix[end] == visible_prefix[start]:
                    continue
                widths = [width_from_prefix(prefix, start, end, profile) for prefix, profile in zip(profile_prefixes, profiles_for_fit)]
                if any((width > profile['box_width'] + 1e-05 for width, profile in zip(widths, profiles_for_fit))):
                    continue
                if not any((char.isalnum() for char in ''.join(visible_atoms[start:end]))):
                    continue
                if row == line_count - 1:
                    boundary_class = None
                else:
                    raw_cost = boundaries[end]
                    assert raw_cost is not None
                    boundary_class = (int(raw_cost[0]), int(raw_cost[1]))
                classes, details, cut_preference = score
                if boundary_class is None:
                    candidate_classes = classes
                    candidate_details = details
                    candidate_cut_preference = cut_preference
                else:
                    candidate_classes = tuple(sorted(classes + (boundary_class[0],), reverse=True))
                    candidate_details = details + (boundary_class[1],)
                    candidate_cut_preference = cut_preference + (-end,)
                candidate_score = (candidate_classes, candidate_details, candidate_cut_preference)
                current = next_states.get(end)
                if current is None or candidate_score < current[0]:
                    next_states[end] = (candidate_score, cuts + ((end,) if remaining else ()))
        states = next_states
        if not states:
            return None
    final = states.get(n)
    if final is None:
        return None
    atom_cuts = final[1]
    positions = [0]
    for atom in atoms:
        positions.append(positions[-1] + len(atom))
    char_cuts = [positions[index] for index in atom_cuts]
    spans = list(zip([0] + char_cuts, char_cuts + [len(flat)]))
    lines = [flat[a:b] for a, b in spans]
    widths = [width_from_prefix(primary_prefix, a, b, primary_profile) for a, b in zip([0] + list(atom_cuts), list(atom_cuts) + [n])]
    return (lines, char_cuts, widths)

def width_required_plan(flat: str, max_rows: int, profiles_for_fit: list[dict], primary_profile: dict, advance_by_cp: dict[int, float], protected_names: list[str], missing: set[int]) -> tuple[tuple[list[str], list[int], list[float]] | None, list[dict]]:
    """Exhaust punctuation partitions before allowing a phrase boundary."""
    attempts = []
    for tier in (0, 1, 3):
        for rows in range(2, max_rows + 1):
            planned = plan_fixed_lines(flat, rows, profiles_for_fit, primary_profile, advance_by_cp, protected_names, missing, max_boundary_tier=tier)
            attempts.append({'rows': rows, 'max_boundary_tier': tier, 'fits': planned is not None})
            if planned is not None:
                return (planned, attempts)
    return (None, attempts)

def insert_newlines(flat: str, cuts: list[int]) -> str:
    result = flat
    for position in reversed(cuts):
        if position <= 0 or position >= len(result):
            raise ReflowError(f'Invalid soft-wrap position {position}/{len(result)}')
        result = result[:position] + '\n' + result[position:]
    return result

def visible_text_length(text: str, profile: dict, advance_by_cp: dict[int, float], protected_names: list[str], missing: set[int]) -> int:
    return sum((token_metrics(atom, profile, advance_by_cp, missing)[1] for atom in tokenize(text, protected_names)))

def optional_punctuation_plan(flat: str, profiles_for_fit: list[dict], primary_profile: dict, advance_by_cp: dict[int, float], protected_names: list[str], missing: set[int]) -> tuple[list[str], list[int], list[float]] | None:
    """Try one voluntary punctuation break for a >15-character page."""
    planned = plan_fixed_lines(flat, 2, profiles_for_fit, primary_profile, advance_by_cp, protected_names, missing, max_boundary_tier=1)
    if planned is None:
        return None
    lines, cuts, _ = planned
    if len(lines) != 2 or len(cuts) != 1:
        return None
    line_lengths = [visible_text_length(line, primary_profile, advance_by_cp, protected_names, missing) for line in lines]
    if min(line_lengths) < 3:
        return None
    atoms = tokenize(flat, protected_names)
    positions = [0]
    for atom in atoms:
        positions.append(positions[-1] + len(atom))
    try:
        atom_cut = positions.index(cuts[0])
    except ValueError:
        return None
    visible_atoms, visible_prefix, left_visible_by_cut, right_visible_by_cut = build_visible_context(atoms, primary_profile, advance_by_cp, missing)
    cost = boundary_cost(atoms, atom_cut, primary_profile, advance_by_cp, missing, visible_atoms=visible_atoms, visible_prefix=visible_prefix, left_visible_by_cut=left_visible_by_cut, right_visible_by_cut=right_visible_by_cut)
    if cost is None or cost[0] > 1:
        return None
    return planned

def extract_body_parts(value: str) -> list[str]:
    return value.split(',')

def build_protected_han_bigrams(payload: Path, script_bundles: list[dict]) -> tuple[set[str], dict]:
    """Mine likely in-word Han character pairs from the shipped translations."""
    unigram_counts: Counter[str] = Counter()
    bigram_counts: Counter[str] = Counter()
    character_total = 0
    scanned_records = 0
    han_run_re = re.compile('[\\u3400-\\u4dbf\\u4e00-\\u9fff]+')
    for item in script_bundles:
        script_path = payload / 'romfs' / PurePosixPath(item['romfs_path'])
        if not script_path.is_file():
            continue
        container = script_container(script_path)
        for line_index, entries in container['lines'].items():
            command_lines = [row for row in entries if row['type']['class'] == 'CommandScriptLine']
            if len(command_lines) != 1:
                continue
            command = container['references'][command_lines[0]['data']['command']['rid']]
            if command['type']['class'] != 'CMsg':
                continue
            parts = extract_body_parts(command['data']['Text']['value'])
            if len(parts) < 2:
                continue
            body = BRACE_TOKEN_RE.sub('', parts[1])
            body = GENERIC_TAG_RE.sub('', body.replace('\n', '').replace('\r', ''))
            scanned_records += 1
            for run in han_run_re.findall(body):
                character_total += len(run)
                unigram_counts.update(run)
                bigram_counts.update((run[index:index + 2] for index in range(len(run) - 1)))
    protected = set()
    if character_total:
        for pair, count in bigram_counts.items():
            if count < 3:
                continue
            left_count = unigram_counts[pair[0]]
            right_count = unigram_counts[pair[1]]
            pmi = math.log2(count * character_total / max(1, left_count * right_count))
            if pmi >= 2.0:
                protected.add(pair)
    return (protected, {'baseline_CMsg_records_scanned': scanned_records, 'han_character_count': character_total, 'candidate_bigrams': len(bigram_counts), 'protected_bigrams': len(protected), 'min_occurrences': 3, 'minimum_pmi_bits': 2.0, 'selected_examples': sorted((pair for pair in protected if pair in {'自然', '不是', '我们', '然后', '但是', '所以'}))})

def max_fullwidth_capacity(profile: dict, advance_by_cp: dict[int, float]) -> int:
    cp = ord('漢')
    natural = advance_by_cp.get(cp, profile['font_point_size'])
    per_char = natural * profile['font_size'] / profile['font_point_size']
    return int(math.floor((profile['box_width'] + profile['character_spacing'] + 1e-06) / (per_char + profile['character_spacing'])))

def apply_plan() -> dict:
    global PROTECTED_HAN_BIGRAMS
    if STAGE.exists() or PACKAGE.exists() or PACKAGE.with_suffix('.building').exists():
        raise FileExistsError('The v0.3.6 stage or package already exists')
    if not BASE_RELEASE_REPORT.is_file() or not BASE_ZIP.is_file():
        raise FileNotFoundError('The verified v0.3.5 package or report is missing')
    base_release = read_json(BASE_RELEASE_REPORT)
    if base_release.get('status') != 'PASS' or base_release.get('runtime_tested') is not False:
        raise ReflowError('v0.3.5 is not the expected static-verified, runtime-untested baseline')
    if sha256_file(BASE_ZIP) != BASE_ZIP_SHA256:
        raise ReflowError('The v0.3.5 package hash changed')
    if not BASE_PAYLOAD.is_dir() or not BASE_DOCUMENTS.is_dir():
        raise FileNotFoundError('The v0.3.5 payload stage is missing')
    manifest_path = BASE_DOCUMENTS / 'patch_manifest.json'
    base_manifest = read_json(manifest_path)
    verify_payload_tree(BASE_PAYLOAD, base_manifest['payloads'])
    STAGE.mkdir()
    shutil.copytree(BASE_PAYLOAD, PAYLOAD)
    shutil.copytree(BASE_DOCUMENTS, DOCUMENTS)
    print('Applying the user-approved term spelling to asset strings and metadata.', flush=True)
    term_audit = apply_term_change(PAYLOAD)
    write_json(STAGE / 'term_replacement_audit.json', term_audit)
    font_path = PAYLOAD / 'romfs/Data/StreamingAssets/aa/Switch' / FONT_BUNDLE_NAME
    advance_by_cp, font_face = read_font_metrics(font_path)
    profiles, profile_components = inspect_profiles(PAYLOAD, font_face)
    for name, profile in profiles.items():
        if name == 'NORMAL':
            profile['fullwidth_capacities'] = {'NORMAL': max_fullwidth_capacity(profile, advance_by_cp), 'AUTOMODE': max_fullwidth_capacity(profiles['AUTOMODE'], advance_by_cp)}
            profile['fullwidth_equivalent_capacity'] = min(profile['fullwidth_capacities'].values())
            profile['max_rows_all_supported_modes'] = min(profiles['NORMAL']['max_rows'], profiles['AUTOMODE']['max_rows'])
        else:
            profile['fullwidth_equivalent_capacity'] = max_fullwidth_capacity(profile, advance_by_cp)
    extracted_rows = read_json(EXTRACTION_ROWS)
    source_rows: dict[tuple[str, int], dict] = {}
    for row in extracted_rows:
        if row.get('kind') == 'CMsg':
            key = (row['script'], int(row['line']))
            if key in source_rows:
                raise ReflowError(f'Duplicate source CMsg row: {key}')
            source_rows[key] = row
    unpack = read_json(UNPACK_SUMMARY)
    PROTECTED_HAN_BIGRAMS, phrase_mining = build_protected_han_bigrams(BASE_PAYLOAD, unpack['script_bundles'])
    source_bundle_by_script = {}
    for item in unpack['script_bundles']:
        for script_path in item.get('scripts', []):
            script_name = PurePosixPath(script_path).stem
            if script_name in source_bundle_by_script:
                raise ReflowError(f'Duplicate source script mapping: {script_name}')
            source_bundle_by_script[script_name] = item
    protected_names = build_protected_names()
    manual_reviews = {}
    if MANUAL_WRAP_LEDGER.is_file():
        ledger = read_json(MANUAL_WRAP_LEDGER)
        if ledger['baseline_package_sha256'] != BASE_ZIP_SHA256:
            raise ReflowError('Manual wrap review belongs to another baseline')
        manual_reviews = {(row['script'], int(row['line'])): row for row in ledger['reviews']}
    missing_source_codepoints: set[int] = set()
    missing_target_codepoints: set[int] = set()
    output_files = []
    changed_selectors = []
    issues = []
    totals = Counter()
    mode_stats: dict[str, Counter] = defaultdict(Counter)
    ordered_scripts = sorted(source_bundle_by_script.items())
    for script_index, (source_script, bundle_info) in enumerate(ordered_scripts, start=1):
        if bundle_info is None:
            raise ReflowError(f'No RomFS mapping for source script {source_script}')
        target_path = PAYLOAD / 'romfs' / PurePosixPath(bundle_info['romfs_path'])
        if not target_path.is_file():
            totals['source_script_not_in_package'] += 1
            continue
        source_path = SOURCE_SCRIPT_ROOT / Path(bundle_info['path']).name
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        source_container = script_container(source_path)
        target_container = script_container(target_path)
        target_script = target_container['tree'].get('m_Name')
        if target_script != source_script:
            raise ReflowError(f'Bundle/script mapping mismatch: {target_path.name} -> {target_script}, expected {source_script}')
        original_tree = deepcopy(target_container['tree'])
        original_refs, original_lines = tree_ref_map(original_tree)
        expected_tree = deepcopy(original_tree)
        target_refs, target_lines = tree_ref_map(expected_tree)
        target_script_container = {**target_container, 'references': target_refs, 'lines': target_lines}
        file_changes = []
        for line_index, entries in sorted(target_lines.items()):
            command_lines = [row for row in entries if row['type']['class'] == 'CommandScriptLine']
            if len(command_lines) != 1:
                continue
            command = target_refs[command_lines[0]['data']['command']['rid']]
            if command['type']['class'] != 'CMsg':
                continue
            key = (source_script, int(line_index))
            source_row = source_rows.get(key)
            if source_row is None:
                totals['unmatched_target_CMsg'] += 1
                continue
            source_command = command_at(source_container, line_index, 'CMsg')
            source_parts = extract_body_parts(source_command['data']['Text']['value'])
            target_parts = extract_body_parts(command['data']['Text']['value'])
            if len(source_parts) != len(target_parts) or len(source_parts) < 2:
                issues.append({'script': source_script, 'line': line_index, 'kind': 'field-shape-mismatch', 'source_field_count': len(source_parts), 'target_field_count': len(target_parts)})
                totals['field_shape_mismatch'] += 1
                continue
            if source_parts[0] != target_parts[0] or source_parts[0] != str(source_row.get('actor', '')) or source_parts[1] != source_row.get('key') or (source_parts[2:] != target_parts[2:]):
                issues.append({'script': source_script, 'line': line_index, 'kind': 'identity-or-suffix-mismatch'})
                totals['identity_or_suffix_mismatch'] += 1
                continue
            mode = str(source_row.get('mode') or 'NORMAL').upper()
            if mode_map_name(mode) not in profiles:
                issues.append({'script': source_script, 'line': line_index, 'kind': 'unknown-display-mode', 'mode': mode})
                totals['unknown_mode'] += 1
                continue
            body = target_parts[1]
            flat_target = body.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '')
            if flat_target == source_parts[1] or flat_target == source_row['text']:
                totals['unchanged_or_untranslated'] += 1
                mode_stats[mode]['unchanged_or_untranslated'] += 1
                continue
            totals['translated_CMsg'] += 1
            mode_stats[mode]['translated_CMsg'] += 1
            if '\r' in body:
                issues.append({'script': source_script, 'line': line_index, 'kind': 'unexpected-carriage-return'})
                totals['unexpected_carriage_return'] += 1
                continue
            if body.count('\n'):
                totals['baseline_explicit_soft_breaks'] += body.count('\n')
                mode_stats[mode]['baseline_explicit_soft_breaks'] += body.count('\n')
            primary_name = mode_map_name(mode)
            primary_profile = profiles[primary_name]
            fit_profiles = [profiles['NORMAL'], profiles['AUTOMODE']] if mode == 'NORMAL' else [primary_profile]
            visible_translation_chars = visible_text_length(flat_target, primary_profile, advance_by_cp, protected_names, missing_target_codepoints)
            if visible_translation_chars <= OPTIONAL_WRAP_TRIGGER:
                totals['under_or_at_15_chars_left_unchanged'] += 1
                mode_stats[mode]['under_or_at_15_chars_left_unchanged'] += 1
                continue
            totals['over_15_chars_evaluated'] += 1
            mode_stats[mode]['over_15_chars_evaluated'] += 1
            source_text = str(source_row.get('text', ''))
            source_layout, source_cuts, source_widths = auto_wrap(source_text, primary_profile, [primary_profile], advance_by_cp, protected_names, missing_source_codepoints)
            target_layout, target_auto_cuts, target_widths = auto_wrap(flat_target, primary_profile, fit_profiles, advance_by_cp, protected_names, missing_target_codepoints)
            max_rows = min((profile['max_rows'] for profile in fit_profiles))
            desired_lines = len(target_layout)
            totals['source_rows_total'] += len(source_layout)
            totals['target_auto_rows_total'] += len(target_layout)
            totals['desired_rows_total'] += desired_lines
            mode_stats[mode]['source_rows_total'] += len(source_layout)
            mode_stats[mode]['target_auto_rows_total'] += len(target_layout)
            mode_stats[mode]['desired_rows_total'] += desired_lines
            if len(source_layout) > max_rows:
                totals['source_reference_over_max_rows'] += 1
                mode_stats[mode]['source_reference_over_max_rows'] += 1
            if len(target_layout) > max_rows:
                totals['target_auto_over_max_rows'] += 1
                mode_stats[mode]['target_auto_over_max_rows'] += 1
            planned = None
            attempted_rows = []
            manual_review = manual_reviews.get(key)
            if manual_review is not None:
                if sha256_bytes(flat_target.encode('utf-8')) != manual_review['flattened_text_sha256']:
                    raise ReflowError(f'Stale manual review at {source_script}:{line_index}')
                reviewed_cuts = manual_review['cuts']
                reviewed_text = insert_newlines(flat_target, reviewed_cuts)
                reviewed_lines = reviewed_text.split('\n')
                if len(reviewed_lines) > max_rows:
                    raise ReflowError(f'Manual review exceeds page height at {source_script}:{line_index}')
                planned = (reviewed_lines, reviewed_cuts, [profile_width(tokenize(value, protected_names), 0, len(tokenize(value, protected_names)), primary_profile, advance_by_cp, missing_target_codepoints) for value in reviewed_lines])
                totals['manual_reviewed_pages'] += 1
            elif desired_lines == 1:
                planned = optional_punctuation_plan(flat_target, fit_profiles, primary_profile, advance_by_cp, protected_names, missing_target_codepoints)
                if planned is None:
                    totals['evaluated_but_kept_single_line'] += 1
                    mode_stats[mode]['evaluated_but_kept_single_line'] += 1
                    planned = ([flat_target], [], target_widths)
                else:
                    attempted_rows.append({'rows': 2, 'max_boundary_tier': 1, 'fits': True})
            else:
                planned, attempted_rows = width_required_plan(flat_target, max_rows, fit_profiles, primary_profile, advance_by_cp, protected_names, missing_target_codepoints)
            if planned is None:
                issues.append({'script': source_script, 'line': line_index, 'mode': mode, 'source_rows': len(source_layout), 'target_auto_rows': len(target_layout), 'max_rows': max_rows, 'attempted_rows': attempted_rows, 'kind': 'no-readable-partition-within-width', 'translation': flat_target})
                totals['no_legal_partition'] += 1
                mode_stats[mode]['no_legal_partition'] += 1
                continue
            new_lines, cuts, primary_widths = planned
            reflowed = insert_newlines(flat_target, cuts)
            if reflowed == body:
                totals['already_natural_layout'] += 1
                mode_stats[mode]['already_natural_layout'] += 1
                continue
            if reflowed.replace('\n', '') != flat_target:
                raise ReflowError(f'Flattened translation changed at {source_script}:{line_index}')
            if reflowed.count('\n') != len(new_lines) - 1:
                raise ReflowError(f'Unexpected soft-break count at {source_script}:{line_index}')
            raw_lines = reflowed.split('\n')
            for visual_line_index, subline in enumerate(raw_lines):
                atoms = tokenize(subline, protected_names)
                visible_chars = visible_text_length(subline, primary_profile, advance_by_cp, protected_names, missing_target_codepoints)
                if visible_chars < MIN_READABLE_LINE_CHARS:
                    raise ReflowError(f'Unacceptably short visual line at {source_script}:{line_index}')
                first_char = first_visible(atoms, 0, primary_profile, advance_by_cp, missing_target_codepoints)
                if visual_line_index > 0 and (first_char in CLOSING_PUNCTUATION or first_char in DASH_PUNCTUATION):
                    raise ReflowError(f'Soft break creates a punctuation-leading line at {source_script}:{line_index}')
                for fit_profile in fit_profiles:
                    width = profile_width(atoms, 0, len(atoms), fit_profile, advance_by_cp, missing_target_codepoints)
                    if width > fit_profile['box_width'] + 1e-05:
                        raise ReflowError(f"Overwide planned line {source_script}:{line_index}: {width:.2f}>{fit_profile['box_width']:.2f}")
            command['data']['Text']['value'] = ','.join([target_parts[0], reflowed, *target_parts[2:]])
            file_changes.append({'script': source_script, 'line': line_index, 'source_key': source_row['key'], 'mode': mode, 'source_rows': len(source_layout), 'target_auto_rows': len(target_layout), 'final_rows': len(new_lines), 'max_rows': max_rows, 'source_line_lengths': [len(line) for line in source_layout], 'target_auto_line_lengths': [len(line) for line in target_layout], 'final_line_lengths': [len(line) for line in raw_lines], 'target_auto_cuts': target_auto_cuts, 'final_cuts': cuts, 'fullwidth_capacity': primary_profile['fullwidth_equivalent_capacity'], 'flattened_text_sha256': sha256_bytes(flat_target.encode('utf-8')), 'baseline_break_text': body, 'break_text': reflowed, 'partition_attempts': attempted_rows, 'break_tiers': [], 'manual_review': manual_review})
            changed_selectors.append(file_changes[-1])
            totals['changed_CMsg'] += 1
            totals['added_soft_breaks'] += len(cuts)
            totals['removed_baseline_soft_breaks'] += body.count('\n')
            mode_stats[mode]['changed_CMsg'] += 1
            mode_stats[mode]['added_soft_breaks'] += len(cuts)
            target_atoms = tokenize(flat_target, protected_names)
            target_positions = [0]
            for atom in target_atoms:
                target_positions.append(target_positions[-1] + len(atom))
            atom_position_map = {position: index for index, position in enumerate(target_positions)}
            target_visible_atoms, target_visible_prefix, target_left_visible, target_right_visible = build_visible_context(target_atoms, primary_profile, advance_by_cp, missing_target_codepoints)
            punctuation = Counter()
            for cut in cuts:
                atom_cut = atom_position_map.get(cut)
                if atom_cut is None:
                    raise ReflowError(f'Soft break falls inside an atomic token at {source_script}:{line_index}')
                cost = boundary_cost(target_atoms, atom_cut, primary_profile, advance_by_cp, missing_target_codepoints, visible_atoms=target_visible_atoms, visible_prefix=target_visible_prefix, left_visible_by_cut=target_left_visible, right_visible_by_cut=target_right_visible)
                if cost is None:
                    if manual_review is None:
                        raise ReflowError(f'Illegal semantic boundary at {source_script}:{line_index}')
                    cost = (3, 0)
                punctuation[str(cost[0])] += 1
                file_changes[-1]['break_tiers'].append(int(cost[0]))
            for key, value in punctuation.items():
                mode_stats[mode][f'break_tier_{key}'] += value
        if file_changes:
            actual_changes = []
            for li, old_rows in original_lines.items():
                old_cmds = [row for row in old_rows if row['type']['class'] == 'CommandScriptLine']
                new_rows = [row for row in target_lines.get(li, []) if row['type']['class'] == 'CommandScriptLine']
                if len(old_cmds) != 1 or len(new_rows) != 1:
                    continue
                old_cmd = original_refs[old_cmds[0]['data']['command']['rid']]
                new_cmd = target_refs[new_rows[0]['data']['command']['rid']]
                if old_cmd['type']['class'] != 'CMsg':
                    continue
                if old_cmd['data']['Text']['value'] != new_cmd['data']['Text']['value']:
                    actual_changes.append((li, old_cmd['type']['class']))
            expected_change_lines = {row['line'] for row in file_changes}
            if set((li for li, kind in actual_changes if kind == 'CMsg')) != expected_change_lines:
                raise ReflowError(f'Unexpected changed CMsg fields in {source_script}')
            if len(actual_changes) != len(expected_change_lines):
                raise ReflowError(f'Unexpected non-CMsg script changes in {source_script}')
            target_container['mono_object'].save_typetree(expected_tree)
            built = target_container['bundle_file'].save(packer='original')
            reopened = UnityPy.load(built)
            monos = [obj for obj in reopened.objects if obj.type.name == 'MonoBehaviour']
            if len(monos) != 1 or monos[0].read_typetree() != expected_tree:
                raise ReflowError(f'Unity bundle readback tree mismatch for {source_script}')
            after_payloads = {(obj.path_id, obj.type.name): obj.get_raw_data() for obj in reopened.objects}
            expected_payloads = target_container['payloads']
            if expected_payloads.keys() != after_payloads.keys():
                raise ReflowError(f'Object set changed for {source_script}')
            changed_objects = {key for key in expected_payloads if expected_payloads[key] != after_payloads[key]}
            mono_key = (target_container['mono_object'].path_id, 'MonoBehaviour')
            if changed_objects != {mono_key}:
                raise ReflowError(f'Unexpected serialized object changes in {source_script}: {changed_objects}')
            target_path.write_bytes(built)
            output_files.append({'script': source_script, 'path': target_path.relative_to(PAYLOAD).as_posix(), 'source_sha256': sha256_bytes(target_path.read_bytes()), 'baseline_sha256': sha256_file(BASE_PAYLOAD / target_path.relative_to(PAYLOAD)), 'changed_records': len(file_changes), 'changed_object_count': 1, 'typetree_readback': True, 'other_objects_unchanged': True})
        gc.collect()
        write_json(STAGE / 'scan_checkpoint.json', {'status': 'Scan in progress; not a release audit', 'last_script': source_script, 'scripts_scanned': script_index, 'script_count': len(ordered_scripts), 'counts': dict(totals), 'changed_script_files': output_files, 'changed_records': changed_selectors, 'unresolved_or_skipped': issues})
        print(f"Reflow scan {script_index}/{len(ordered_scripts)} scripts: {totals['over_15_chars_evaluated']} pages reviewed, {totals['changed_CMsg']} changed.", flush=True)
    if totals['field_shape_mismatch'] or totals['identity_or_suffix_mismatch'] or totals['unknown_mode']:
        raise ReflowError('Source/target identity audit failed; refusing to build')
    if missing_source_codepoints:
        totals['source_font_missing_codepoints'] = len(missing_source_codepoints)
    if missing_target_codepoints:
        totals['target_font_missing_codepoints'] = len(missing_target_codepoints)
    catalog_path = BASE_PAYLOAD / 'romfs/Data/StreamingAssets/aa/catalog.bin'
    base_bundle_root = BASE_PAYLOAD / 'romfs/Data/StreamingAssets/aa/Switch'
    staged_bundle_root = PAYLOAD / 'romfs/Data/StreamingAssets/aa'
    candidate_catalog, catalog_audit = build_candidate(catalog_path.read_bytes(), base_bundle_root, [staged_bundle_root])
    if catalog_audit['mapped_bundle_count'] != 71:
        raise ReflowError('Not every packaged bundle was mapped to its Catalog record')
    changed_bundle_paths = {path.relative_to(PAYLOAD).as_posix() for path in staged_bundle_root.rglob('*.bundle') if sha256_file(path) != sha256_file(BASE_PAYLOAD / path.relative_to(PAYLOAD))}
    if catalog_audit['updated_bundle_count'] != len(changed_bundle_paths):
        raise ReflowError('Catalog updates do not match the rewritten story bundles')
    catalog_candidate_path = PAYLOAD / 'romfs/Data/StreamingAssets/aa/catalog.bin'
    catalog_candidate_path.write_bytes(candidate_catalog)
    (catalog_candidate_path.parent / 'catalog.hash').write_text(spookyhash.hash128(candidate_catalog).to_bytes(16, 'little').hex(), encoding='ascii')
    totals['catalog_updated_bundles'] = catalog_audit['updated_bundle_count']
    totals['catalog_records_verified'] = sum((item['candidate_record_count'] for item in catalog_audit['mapped_bundles']))
    profile_summary = {}
    for name, profile in profiles.items():
        if name == 'NORMAL':
            active_profiles = [profile, profiles['AUTOMODE']]
            capacity = min((max_fullwidth_capacity(item, advance_by_cp) for item in active_profiles))
            max_rows = min((item['max_rows'] for item in active_profiles))
        else:
            active_profiles = [profile]
            capacity = max_fullwidth_capacity(profile, advance_by_cp)
            max_rows = profile['max_rows']
        profile_summary[name] = {**profile, 'fullwidth_equivalent_capacity': capacity, 'max_rows_for_default_settings': max_rows, 'line_height_source': font_face['line_height'], 'font_asset': font_face['asset_name'], 'measured_existing_codepoints': len(advance_by_cp)}
    audit = {'title': 'sins of KALEIDO v0.3.6 soft-wrap layout revision', 'date': DATE, 'baseline_release': 'v0.3.5_20261204', 'baseline_package': str(BASE_ZIP), 'baseline_package_sha256': BASE_ZIP_SHA256, 'runtime_tested': False, 'scope': {'surface': 'CMsg story text only', 'translation_wording_changed': True, 'sole_approved_wording_change': {'before': OLD_TERM, 'after': NEW_TERM}, 'line_break_marker': 'literal newline in CMsg.Text.value', 'review_trigger': f'Evaluate translated CMsg pages with more than {OPTIONAL_WRAP_TRIGGER} visible characters; this is a review threshold, not a fixed per-line character cap.', 'max_row_policy': "Use each original text mode's TMP box geometry, font advances, tracking, line height and line spacing to measure actual row capacity. Use the Japanese text as a reference, but let translated text use only the rows it needs; never exceed the displayed mode's row maximum.", 'break_priority': 'Sentence-ending punctuation and commas first; other punctuation next; then natural phrase boundaries only when width requires another break. A voluntary break on a page that fits one row must use sentence or clause punctuation. Repeated ellipsis and dash runs are indivisible and their before/after boundaries are judged contextually.', 'readability_policy': 'Avoid dependent-word splits, line-leading punctuation and short orphan rows. Do not add sentence-internal breaks to balance line lengths; use them only when the text requires more rows to fit.', 'phrase_boundary_method': 'Use sentence-internal phrase boundaries only when text width requires additional rows and no suitable punctuation partition fits. Reject frequent in-word Han bigrams mined from the v0.3.5 dialogue corpus, known character names, English runs and dependent particles. Use recognized clause connectors or completed spoken-clause particles; otherwise record the page for review instead of guessing a character boundary.', 'flattening_rule': 'Remove only inserted LF soft breaks; target translation must equal v0.3.5 with only the exact user-approved term replacement applied.', 'control_policy': 'CMsg actor/key mapping, comma suffixes, commands, page/click controls, branches, macros and record indices are preserved.', 'measurement_note': "Static TMP geometry and the packaged font's per-glyph advances are used. Runtime visual behavior remains unverified."}, 'font_face': font_face, 'phrase_boundary_training': phrase_mining, 'display_profiles': profile_summary, 'component_readback': profile_components, 'manual_review_ledger': str(MANUAL_WRAP_LEDGER), 'term_replacement': term_audit, 'counts': dict(totals), 'mode_counts': {mode: dict(values) for mode, values in sorted(mode_stats.items())}, 'changed_script_files': output_files, 'changed_records': changed_selectors, 'unresolved_or_skipped': issues, 'source_missing_codepoints': sorted(missing_source_codepoints), 'target_missing_codepoints': sorted(missing_target_codepoints), 'catalog_audit': {'status': catalog_audit['status'], 'staged_bundle_count': catalog_audit['staged_bundle_count'], 'mapped_bundle_count': catalog_audit['mapped_bundle_count'], 'updated_bundle_count': catalog_audit['updated_bundle_count'], 'catalog_candidate_re_read_verified': catalog_audit['catalog_candidate_re_read_verified'], 'only_crc_size_fields_changed': catalog_audit['only_crc_size_fields_changed']}, 'known_limitations': ['No game or emulator was launched; TMP line rasterization and the voice-settings screen were not runtime-tested.', "The fixed geometry uses the prefab's default font sizes. The game's font-size setting can change how many rows fit.", 'A dynamic GivenName macro is measured using the default Chinese expansion 尤尔伍德 and remains atomic; a longer custom name can wrap again at runtime.']}
    entries = runtime_entries(PAYLOAD)
    if len(entries) != len(base_manifest['payloads']):
        raise ReflowError('Runtime payload count changed unexpectedly')
    base_entries = {row['path']: row for row in base_manifest['payloads']}
    actual_changes = {row['path'] for row in entries if row['sha256'] != base_entries[row['path']]['sha256']}
    allowed_changes = {row['path'] for row in output_files} | {row['path'] for row in term_audit['asset_files']} | {'romfs/Data/Managed/Metadata/global-metadata.dat', 'romfs/Data/StreamingAssets/aa/catalog.bin', 'romfs/Data/StreamingAssets/aa/catalog.hash'}
    if not actual_changes <= allowed_changes:
        raise ReflowError(f'Unexpected runtime file changes: {sorted(actual_changes - allowed_changes)}')
    if any((path.startswith('exefs/') for path in actual_changes)):
        raise ReflowError('The approved text revision must leave IPS bytes unchanged')
    audit['runtime_payload_diff'] = {'payload_count': len(entries), 'changed_paths': sorted(actual_changes), 'unchanged_payload_count': len(entries) - len(actual_changes), 'only_approved_story_term_and_catalog_files_changed': True, 'ips_unchanged': True}
    write_json(WRAP_REPORT, audit)
    write_json(DOCUMENTS / WRAP_DOC_NAME, audit)
    write_json(DOCUMENTS / 'TERM-REPLACEMENT-AUDIT.json', term_audit)
    if MANUAL_WRAP_LEDGER.is_file():
        shutil.copy2(MANUAL_WRAP_LEDGER, DOCUMENTS / 'SOFT-WRAP-MANUAL-REVIEW.json')
    if PAUSE_REVIEW.is_file():
        shutil.copy2(PAUSE_REVIEW, DOCUMENTS / 'SOFT-WRAP-PAUSE-REVIEW.json')
    update_release_documents(entries, base_manifest, audit)
    write_json(REPORT, {'package': str(PACKAGE), 'payload_root': str(PAYLOAD), 'documents_root': str(DOCUMENTS), 'runtime_payload_count': len(entries), 'runtime_tested': False, 'base_release': 'v0.3.5_20261204', 'base_package_sha256': BASE_ZIP_SHA256, 'wrap_audit': str(WRAP_REPORT), 'wrap_counts': dict(totals), 'catalog_checks': audit['catalog_audit'], 'manifest': read_json(DOCUMENTS / 'patch_manifest.json'), 'status': 'Prepared; ZIP verification pending'})
    return audit

def mode_map_name(mode: str) -> str:
    return {'NORMAL': 'NORMAL', 'CENTER': 'CENTER', 'RIGHTBOTTOM': 'RIGHTBOTTOM', 'FULL': 'FULLSCREEN', 'RIGHTCENTER': 'RIGHTCENTER', 'LEFTCENTER': 'LEFTCENTER'}.get(mode, mode)

def runtime_entries(payload: Path) -> list[dict]:
    entries = []
    for folder in ('exefs', 'romfs'):
        for path in sorted((payload / folder).rglob('*')):
            if path.is_file():
                entries.append({'path': path.relative_to(payload).as_posix(), 'size': path.stat().st_size, 'sha256': sha256_file(path)})
    return entries

def verify_payload_tree(payload: Path, entries: list[dict]) -> None:
    expected = {entry['path'] for entry in entries}
    actual = {path.relative_to(payload).as_posix() for folder in ('exefs', 'romfs') for path in (payload / folder).rglob('*') if path.is_file()}
    if actual != expected:
        raise ReflowError(f'Payload file set differs: missing={sorted(expected - actual)[:8]}, extra={sorted(actual - expected)[:8]}')
    for entry in entries:
        path = payload / entry['path']
        if path.stat().st_size != entry['size'] or sha256_file(path) != entry['sha256']:
            raise ReflowError(f"Payload hash mismatch: {entry['path']}")

def verify_packaged_story_readback(archive_path: Path, audit: dict) -> dict:
    records_by_script: dict[str, list[dict]] = defaultdict(list)
    paths_by_script = {}
    hashes_by_script = {}
    for item in audit['changed_script_files']:
        paths_by_script[item['script']] = item['path']
        hashes_by_script[item['script']] = item['source_sha256']
    for row in audit['changed_records']:
        records_by_script[row['script']].append(row)
    font_path = BASE_PAYLOAD / 'romfs/Data/StreamingAssets/aa/Switch' / FONT_BUNDLE_NAME
    advance_by_cp, font_face = read_font_metrics(font_path)
    profiles, _ = inspect_profiles(BASE_PAYLOAD, font_face)
    protected_names = build_protected_names()
    readback_records = 0
    readback_scripts = 0
    with zipfile.ZipFile(archive_path, 'r') as archive:
        members = set(archive.namelist())
        for script_name, rows in sorted(records_by_script.items()):
            relative_path = paths_by_script.get(script_name)
            if relative_path is None or relative_path not in members:
                raise ReflowError(f'Changed script is absent from package: {script_name}')
            package_bytes = archive.read(relative_path)
            if sha256_bytes(package_bytes) != hashes_by_script[script_name]:
                raise ReflowError(f'Changed script hash differs from audit: {script_name}')
            base_path = BASE_PAYLOAD / PurePosixPath(relative_path)
            baseline = script_container(base_path)
            packaged = script_container_from_bytes(package_bytes, Path(relative_path))
            if packaged['tree'].get('m_Name') != script_name:
                raise ReflowError(f'Packaged script identity mismatch: {script_name}')
            expected_tree = canonical_tree(baseline['tree'])
            expected_refs, expected_lines = tree_ref_map(expected_tree)
            seen_lines = set()
            for row in rows:
                line_index = int(row['line'])
                if line_index in seen_lines:
                    raise ReflowError(f'Duplicate wrap selector: {script_name}:{line_index}')
                seen_lines.add(line_index)
                baseline_command = command_at(baseline, line_index, 'CMsg')
                expected_command = command_at({**baseline, 'tree': expected_tree, 'references': expected_refs, 'lines': expected_lines}, line_index, 'CMsg')
                old_parts = extract_body_parts(baseline_command['data']['Text']['value'])
                new_parts = extract_body_parts(command_at(packaged, line_index, 'CMsg')['data']['Text']['value'])
                if len(old_parts) != len(new_parts) or len(old_parts) < 2:
                    raise ReflowError(f'Packaged CMsg field shape changed: {script_name}:{line_index}')
                if old_parts[0] != new_parts[0] or old_parts[2:] != new_parts[2:]:
                    raise ReflowError(f'Packaged CMsg controls changed: {script_name}:{line_index}')
                flattened = new_parts[1].replace('\r', '').replace('\n', '')
                old_flattened = old_parts[1].replace('\r', '').replace('\n', '')
                if flattened != canonical_text(old_flattened) or new_parts[1] != row['break_text']:
                    raise ReflowError(f'Packaged translation text changed: {script_name}:{line_index}')
                if sha256_bytes(flattened.encode('utf-8')) != row['flattened_text_sha256']:
                    raise ReflowError(f'Flattened text hash mismatch: {script_name}:{line_index}')
                if new_parts[1].count('\n') + 1 != row['final_rows']:
                    raise ReflowError(f'Packaged line count mismatch: {script_name}:{line_index}')
                expected_command['data']['Text']['value'] = ','.join([old_parts[0], row['break_text'], *old_parts[2:]])
                mode = str(row['mode']).upper()
                primary_profile = profiles[mode_map_name(mode)]
                fit_profiles = [profiles['NORMAL'], profiles['AUTOMODE']] if mode == 'NORMAL' else [primary_profile]
                lines = row['break_text'].split('\n')
                if len(lines) > min((item['max_rows'] for item in fit_profiles)):
                    raise ReflowError(f'Packaged page exceeds row limit: {script_name}:{line_index}')
                for line in lines:
                    atoms = tokenize(line, protected_names)
                    for fit_profile in fit_profiles:
                        width = profile_width(atoms, 0, len(atoms), fit_profile, advance_by_cp, set())
                        if width > fit_profile['box_width'] + 1e-05:
                            raise ReflowError(f'Packaged line exceeds width: {script_name}:{line_index}')
                readback_records += 1
            if packaged['tree'] != expected_tree:
                raise ReflowError(f'Unexpected packaged script-tree changes: {script_name}')
            changed_objects = {key for key, raw in baseline['payloads'].items() if packaged['payloads'].get(key) != raw}
            if baseline['payloads'].keys() != packaged['payloads'].keys():
                raise ReflowError(f'Packaged Unity object set changed: {script_name}')
            mono_key = (baseline['mono_object'].path_id, 'MonoBehaviour')
            term_object_keys = {(obj['path_id'], obj['type']) for term_file in audit.get('term_replacement', {}).get('asset_files', []) if term_file['path'] == relative_path for obj in term_file['objects']}
            if changed_objects != {mono_key} | term_object_keys:
                raise ReflowError(f'Unexpected packaged objects changed: {script_name}')
            readback_scripts += 1
    if readback_records != len(audit['changed_records']):
        raise ReflowError('Not all changed CMsg records were read back from the package')
    with zipfile.ZipFile(archive_path, 'r') as archive:
        term_readback = verify_packaged_term_change(archive, BASE_PAYLOAD, audit['term_replacement'], set(paths_by_script.values()))
    return {'status': 'PASS', 'changed_scripts_reparsed': readback_scripts, 'changed_CMsg_records_reparsed': readback_records, 'flattened_translation_and_controls_verified': True, 'row_and_width_limits_rechecked': True, 'only_story_MonoBehaviour_objects_changed': True, 'approved_term_replacement_readback': term_readback}

def update_release_documents(entries: list[dict], old_manifest: dict, audit: dict) -> None:
    manifest = {**old_manifest, 'patch_version': VERSION, 'release_date': DATE, 'runtime_payload_count': len(entries), 'payloads': entries, 'built_from_release': 'v0.3.5_20261204', 'base_release': 'v0.3.5_20261204', 'base_package_sha256': BASE_ZIP_SHA256, 'translation_policy': {**old_manifest.get('translation_policy', {}), 'soft_wrap': 'Repositioned only CMsg visual line breaks. Pages with more than 15 visible characters were evaluated; 15 is not a fixed line-width limit. Removing inserted LF markers reproduces v0.3.5 with only the user-approved 异端者—格里姆纳尔— to 异端者-格里姆纳尔- replacement; no page/click commands changed.', 'approved_wording_change': {'before': OLD_TERM, 'after': NEW_TERM}}, 'soft_wrap_checks': {'audit_document': WRAP_DOC_NAME, 'review_trigger_visible_characters': OPTIONAL_WRAP_TRIGGER, 'over_15_chars_evaluated': audit['counts'].get('over_15_chars_evaluated', 0), 'evaluated_but_kept_single_line': audit['counts'].get('evaluated_but_kept_single_line', 0), 'changed_CMsg': audit['counts'].get('changed_CMsg', 0), 'added_soft_breaks': audit['counts'].get('added_soft_breaks', 0), 'runtime_tested': False}, 'runtime_tested': False}
    limitation = 'Soft wraps are statically measured against default prefab geometry; runtime layout has not been visually verified.'
    limitations = list(manifest.get('known_limitations', []))
    if limitation not in limitations:
        limitations.append(limitation)
    manifest['known_limitations'] = limitations
    write_json(DOCUMENTS / 'patch_manifest.json', manifest)
    (DOCUMENTS / 'SHA256SUMS.txt').write_text(''.join((f"{row['sha256']}  {row['path']}\n" for row in entries)), encoding='utf-8')
    runtime = {'runtime_tested': False, 'status': 'Static bundle, font-metric, and archive checks only; game rendering was not tested.', 'soft_wrap_records_changed': audit['counts'].get('changed_CMsg', 0), 'known_issue': 'The voice-settings screen and startup behavior remain unverified in-game.'}
    write_json(DOCUMENTS / 'RUNTIME-VALIDATION.json', runtime)
    readme = (DOCUMENTS / 'README.txt').read_text(encoding='utf-8')
    readme = readme.replace('v0.3.5', 'v0.3.6')
    readme = readme.replace(_ptp_config.value('original_text_c38bebbb32'), _ptp_config.value('replacement_text_1f09a79264'))
    note = _ptp_config.value('text_data_c861170aaf')
    if 'SOFT-WRAP-AUDIT.json' not in readme:
        readme += note
    (DOCUMENTS / 'README.txt').write_text(readme, encoding='utf-8')

def package_release() -> dict:
    if not REPORT.is_file() or not STAGE.is_dir():
        raise FileNotFoundError('Build the v0.3.6 stage first')
    if PACKAGE.exists() or PACKAGE.with_suffix('.building').exists():
        raise FileExistsError(f'Refusing to overwrite {PACKAGE}')
    report = read_json(REPORT)
    payload = Path(report['payload_root'])
    docs = Path(report['documents_root'])
    audit = read_json(Path(report['wrap_audit']))
    manifest = read_json(docs / 'patch_manifest.json')
    verify_payload_tree(payload, manifest['payloads'])
    partial = PACKAGE.with_suffix('.building')
    docs_by_name = {path.name: path.read_bytes() for path in sorted(docs.iterdir()) if path.is_file()}
    with zipfile.ZipFile(partial, 'x', zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
        for row in manifest['payloads']:
            archive.write(payload / row['path'], row['path'])
        for name, data in docs_by_name.items():
            archive.writestr(name, data)
    verifier_root = Path(_ptp_config.value('input_a1015438b2'))
    sys.path.insert(0, str(verifier_root))
    from verify_patch_zip import verify
    zip_result = verify(partial, 'patch_manifest.json', ['romfs/', 'exefs/'])
    with zipfile.ZipFile(partial, 'r') as archive:
        if archive.testzip() is not None:
            raise ReflowError('ZIP CRC check failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ReflowError('ZIP contains duplicate entries')
        if WRAP_DOC_NAME not in names:
            raise ReflowError('Wrap audit document is missing from the package')
        embedded_manifest = json.loads(archive.read('patch_manifest.json'))
        if embedded_manifest.get('runtime_tested') is not False:
            raise ReflowError('Runtime status must remain false')
        if len([name for name in names if name.startswith(('romfs/', 'exefs/'))]) != 90:
            raise ReflowError('Unexpected runtime payload count in ZIP')
    package_readback = verify_packaged_story_readback(partial, audit)
    PACKAGE.parent.mkdir(parents=True, exist_ok=True)
    partial.replace(PACKAGE)
    result = {'package': str(PACKAGE), 'size': PACKAGE.stat().st_size, 'sha256': sha256_file(PACKAGE), 'zip_member_count': len(names), 'runtime_payload_count': 90, 'zip_verifier': {**zip_result, 'archive': str(PACKAGE)}, 'independent_story_readback': package_readback, 'runtime_tested': False, 'status': 'PASS'}
    existing = read_json(REPORT)
    existing.update(result)
    write_json(REPORT, existing)
    return result

def verify_release() -> dict:
    if not PACKAGE.is_file():
        raise FileNotFoundError(PACKAGE)
    sys.path.insert(0, _ptp_config.value('input_a1015438b2'))
    from verify_patch_zip import verify
    result = verify(PACKAGE, 'patch_manifest.json', ['romfs/', 'exefs/'])
    with zipfile.ZipFile(PACKAGE, 'r') as archive:
        if archive.testzip() is not None:
            raise ReflowError('ZIP CRC check failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ReflowError('Duplicate ZIP members')
        manifest = json.loads(archive.read('patch_manifest.json'))
        if manifest['runtime_tested'] is not False:
            raise ReflowError('Runtime status is inaccurate')
        audit = json.loads(archive.read(WRAP_DOC_NAME))
        if audit['runtime_tested'] is not False:
            raise ReflowError('Wrap audit runtime status is inaccurate')
        if audit['counts'].get('changed_CMsg', 0) != manifest['soft_wrap_checks']['changed_CMsg']:
            raise ReflowError('Wrap audit count differs from manifest')
        for row in audit['changed_records']:
            body = row['break_text']
            if body.replace('\n', '') == '':
                raise ReflowError('Empty flattened translation in wrap audit')
    package_readback = verify_packaged_story_readback(PACKAGE, audit)
    return {'package': str(PACKAGE), 'size': PACKAGE.stat().st_size, 'sha256': sha256_file(PACKAGE), 'zip_verifier': result, 'independent_story_readback': package_readback, 'runtime_tested': False, 'status': 'PASS'}

def main() -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    action = sys.argv[1] if len(sys.argv) > 1 else 'build'
    if action == 'build':
        result = apply_plan()
    elif action == 'package':
        result = package_release()
    elif action == 'verify':
        result = verify_release()
    else:
        raise SystemExit('Usage: reflow_soft_wrap_v0_3_6.py [build|package|verify]')
    if action == 'build':
        result = {'audit': str(WRAP_REPORT), 'counts': result['counts'], 'issues': len(result['unresolved_or_skipped']), 'runtime_tested': False}
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
