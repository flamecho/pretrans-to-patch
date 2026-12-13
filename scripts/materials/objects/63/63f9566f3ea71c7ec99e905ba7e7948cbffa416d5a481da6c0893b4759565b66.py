"""Build a native System-NNN PC resource patch for 蒼天の彼方."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import collections
import hashlib
import json
import re
import shutil
import sqlite3
import struct
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts'
if not (SCRIPTS / '_lib' / 'system_nnn.py').is_file():
    SCRIPTS = ROOT / '_tmp_kure_pretrans_fix_20261126' / 'pretrans-extractor' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from _lib.system_nnn import XOR, read_script
import souten_extract
ORDER = [f'chart{index:03d}' for index in range(12)] + ['_sub01', '_sub02']
MESSAGE_OPS = {572653569, 572653570, 572653571}
PUA_START = 57344
PUA_CAPACITY = 1880
DEFAULT_NAME_ZH = '爱丽'
DIALOGUE_LAYOUT_WIDTH_PX = 560
OPENING_PUNCTUATION = set('（〔［｛〈《「『【〖〘〚‘“')
CLOSING_PUNCTUATION = set('，。！？、；：…）〕］｝〉》」』】〗〙〛’”％‰℃')
FONT_FAMILY = 'Souten JP'
FONT_FILE = 'SoutenJP.ttf'
FONT_INSTALLER_FILE = 'install_souten_direct_font_patch.ps1'
PATCH_VERSION = '0.2.3'
GDI_SHIFT_JIS_CODEPAGE_BIT = 1 << 17
PREVIOUS_PATCHED_EXE_SHA256 = '72bd9107eba64ed6f9398786f681b7b29efa9d1594eb17c9cea8d35d027ef2de'
EXPECTED_GAME_EXE_SHA256 = 'cdb137ca46ae234f6c9c5db2fe2a49be395da90b63faf64da2528049b782a1c4'
EXPECTED_FONT_SOURCE_SHA256 = '2d73eea94ad808999d90c0000c239a84a33b09d4bc6ab6c5b8bbf1eda8a7fc8b'
FONT_SOURCE_REPOSITORY = 'https://github.com/lxgw/LxgwWenKai'
FONT_SOURCE_RELEASE = 'v1.530'
FONT_SOURCE_URL = 'https://github.com/lxgw/LxgwWenKai/releases/download/v1.530/LXGWWenKai-Regular.ttf'
FONT_NAME_PATCH_SLOTS = [(1392808, 16, 'ＭＳ ゴシック'), (1392824, 12, 'ＭＳ 明朝'), (1392836, 12, 'Consolas'), (1392848, 12, 'Courier New'), (1399412, 16, 'ＭＳ ゴシック'), (1399428, 16, 'ＭＳ ゴシック'), (1402552, 16, 'ＭＳ ゴシック'), (1402568, 12, 'ＭＳ 明朝'), (1544992, 16, 'ＭＳ ゴシック'), (1549296, 16, 'ＭＳ ゴシック')]
DYNAMIC_TEXT_CORRECTIONS = _ptp_config.value('dynamic_text_corrections_2934f7758d')

@dataclass(frozen=True)
class Translation:
    text: str
    row_id: int
    method: str

@dataclass(frozen=True)
class Message:
    script: str
    index: int
    raw: str
    speaker: str
    source_body: str
    key: str
    translation: Translation

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def normalize_source(text: str) -> str:
    return ''.join((char for char in text if not char.isspace()))

def read_translation_database(path: Path):
    with zipfile.ZipFile(path) as archive:
        database_member = next((name for name in archive.namelist() if name.lower().endswith('.sqlite')), None)
        if database_member is None:
            raise ValueError('Translation ZIP has no SQLite database')
        database_bytes = archive.read(database_member)
        notes = {name: archive.read(name) for name in archive.namelist() if Path(name).name in {'LICENSE', '说明.txt'}}
    connection = sqlite3.connect(':memory:')
    connection.deserialize(database_bytes)
    rows = connection.execute('SELECT id, source, machineTrans FROM artificialtrans ORDER BY id').fetchall()
    connection.close()
    exact = {}
    normalized = collections.defaultdict(dict)
    for row_id, source, payload in rows:
        try:
            target = json.loads(payload or '{}').get('rengong')
        except (TypeError, json.JSONDecodeError):
            target = None
        if not source or not target:
            raise ValueError(f'Missing rengong translation at database row {row_id}')
        previous = exact.get(source)
        if previous and previous.text != target:
            raise ValueError(f'Conflicting exact translations at database row {row_id}')
        exact[source] = Translation(target, row_id, 'exact')
        normalized[normalize_source(source)][source] = Translation(target, row_id, 'whitespace-normalized')
    return (database_member, len(rows), exact, normalized, notes)

def resolve_translation(text: str, exact, normalized) -> Translation | None:
    match = exact.get(text)
    if match:
        return match
    candidates = normalized.get(normalize_source(text), {})
    targets = {candidate.text for candidate in candidates.values()}
    if len(targets) != 1:
        return None
    return sorted(candidates.items())[0][1]

def read_xor_cp932(path: Path) -> str:
    return path.read_bytes().translate(XOR).decode('cp932', 'strict')

def write_xor_cp932(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode('cp932', 'strict').translate(XOR))

def clean_source(text: str, default_name: str) -> str:
    result = souten_extract.RUBY.sub('', text).replace('#名', default_name).replace('\r\n', '')
    if '#' in result:
        raise ValueError(f'Unreviewed inline control in source text: {text!r}')
    return result

def read_engine_settings(root: Path) -> dict:
    game_config = read_xor_cp932(root / 'init2' / 'game.fxf')
    default_match = re.search('^meiInitData\\s+(\\S+)', game_config, re.M)
    if not default_match:
        raise ValueError('Cannot locate the game default name')
    message_config = read_xor_cp932(root / 'init2' / 'printmessage.fxf')
    message_window = read_xor_cp932(root / 'init2' / 'messageWindow.fxf')
    name_input_config = read_xor_cp932(root / 'init2' / 'nameinput.fxf')
    chart_config = read_xor_cp932(root / 'init2' / 'selectchart.fxf')

    def integer(config: str, key: str) -> int:
        match = re.search('^' + re.escape(key) + '\\s+(-?\\d+)', config, re.M)
        if not match:
            raise ValueError(f'Cannot locate {key} in game configuration')
        return int(match.group(1))
    message_window_width = integer(message_window, 'sizeX')
    message_print_x = integer(message_config, 'printX')
    message_font_size = integer(message_config, 'fontSize')
    name_input_seika_font_size = integer(name_input_config, 'seiFontSize')
    name_input_meika_font_size = integer(name_input_config, 'meiFontSize')
    message_rows = integer(message_config, 'windowMessageNumber')
    chart_block_width = integer(chart_config, 'chartBlockSize')
    chart_window_x = integer(chart_config, 'upperDescWindowPrintX')
    chart_print_x = integer(chart_config, 'descPrintX')
    chart_font_size = integer(chart_config, 'descFontSize')
    chart_rows = integer(chart_config, 'chartDescMax')
    name_length = integer(message_config, 'nameLengthMax')
    if message_window_width <= message_print_x or chart_block_width <= chart_window_x + chart_print_x:
        raise ValueError('Invalid native text-window geometry')
    return {'default_name': default_match.group(1), 'message_window_width': message_window_width, 'message_print_x': message_print_x, 'message_font_size': message_font_size, 'name_input_seika_font_size': name_input_seika_font_size, 'name_input_meika_font_size': name_input_meika_font_size, 'message_rows': message_rows, 'message_width': message_window_width - message_print_x, 'chart_block_width': chart_block_width, 'chart_window_x': chart_window_x, 'chart_print_x': chart_print_x, 'chart_font_size': chart_font_size, 'chart_rows': chart_rows, 'chart_width': chart_block_width - chart_window_x - chart_print_x, 'name_length': name_length}

def collect_messages(root: Path, settings: dict, exact, normalized):
    plate_names = souten_extract.names(root)
    all_scripts = {path.stem: read_script(path) for path in sorted((root / 'spt').glob('*.spt'))}
    if set(all_scripts) - set(ORDER) != {'sys', 'sot_backscript', 'open', '_sub03'}:
        raise ValueError('Unexpected SPT inventory; review before native rewriting')
    messages = []
    command_counts = collections.Counter()
    script_stats = []
    for script_name in ORDER:
        script = all_scripts[script_name]
        commands = [command for command in script.commands if len(command.words) > 2 and command.words[1] == 1717960710 and (command.words[2] in MESSAGE_OPS)]
        references = [command.words[3] for command in commands]
        if references != list(range(len(script.messages))):
            raise ValueError(f'{script_name}: display command/message indices do not close')
        for command in commands:
            if len(command.words) != 6 or command.words[5] != 0:
                raise ValueError(f'{script_name}: unexpected display message parameters')
            record = script.messages[command.words[3]]
            raw = record.text
            head, separator, body = raw.partition('\r\n')
            speaker = head if separator and head in plate_names else ''
            if speaker:
                key = clean_source(speaker, settings['default_name']) + clean_source(body, settings['default_name'])
                source_body = body
            else:
                key = clean_source(raw, settings['default_name'])
                source_body = raw
            translation = resolve_translation(key, exact, normalized)
            if translation is None:
                raise ValueError(f'No unique translation for {script_name} message {record.index}: {key!r}')
            messages.append(Message(script_name, record.index, raw, speaker, source_body, key, translation))
            command_counts[command.words[2]] += 1
        script_stats.append({'script': script_name, 'messages': len(commands), 'source_sha256': sha256((root / 'spt' / f'{script_name}.spt').read_bytes())})
    if len(messages) != 24219:
        raise ValueError(f'Unexpected storyline message count: {len(messages)}')
    return (all_scripts, messages, command_counts, script_stats)

def collect_descriptions(root: Path, settings: dict, exact, normalized):
    pages, node_count, variant_count = souten_extract.description_pages(root, settings['chart_rows'])
    translated = []
    for page in pages:
        translation = resolve_translation(page['text'], exact, normalized)
        if translation is None:
            raise ValueError(f"No unique translation for chart description: {page['source']}")
        translated.append((page, translation))
    if len(translated) != 1005:
        raise ValueError(f'Unexpected chart-description variant count: {len(translated)}')
    return (translated, node_count, variant_count)

def speaker_candidates(messages: list[Message]):
    candidates = collections.defaultdict(collections.Counter)
    unanchored = collections.Counter()
    for message in messages:
        if not message.speaker:
            continue
        body = clean_source(message.source_body, '愛麗')
        first = body[0] if body else ''
        if first not in '「『“"':
            unanchored[message.speaker] += 1
            continue
        position = message.translation.text.find(first)
        if position <= 0:
            unanchored[message.speaker] += 1
            continue
        prefix = message.translation.text[:position]
        if any((char.isspace() for char in prefix)):
            unanchored[message.speaker] += 1
            continue
        candidates[message.speaker][prefix] += 1
    names = {}
    conflicts = {}
    for speaker, choices in candidates.items():
        prefix, count = choices.most_common(1)[0]
        names[speaker] = prefix
        total = sum(choices.values())
        if count != total:
            conflicts[speaker] = dict(choices)
    names['#名'] = '#名'
    variants = {speaker: dict(choices) for speaker, choices in candidates.items()}
    return (names, conflicts, dict(unanchored), variants)

def split_speaker_translation(message: Message, variants: dict[str, dict[str, int]]) -> tuple[str, str]:
    text = message.translation.text
    source_body = clean_source(message.source_body, '愛麗')
    first = source_body[0] if source_body else ''
    if first in '「『“"':
        position = text.find(first)
        if position > 0:
            return (text[:position], text[position:])
    for marker in '「『“"':
        position = text.find(marker)
        if 0 < position <= 24:
            return (text[:position], text[position:])
    matches = [prefix for prefix in variants.get(message.speaker, {}) if prefix and text.startswith(prefix)]
    if matches:
        prefix = max(matches, key=len)
        return (prefix, text[len(prefix):])
    raise ValueError(f'Cannot separate translated speaker label at {message.script}:{message.index}: {text!r}')

def apply_dynamic_name_to_body(source_body: str, target_body: str, default_name: str) -> tuple[str, int]:
    source_clean = souten_extract.RUBY.sub('', source_body)
    source_name_tokens = list(re.finditer('#名|' + re.escape(default_name), source_clean))
    dynamic_ordinals = [index for index, match in enumerate(source_name_tokens) if match.group(0) == '#名']
    dynamic_count = len(dynamic_ordinals)
    if not dynamic_count:
        return (target_body, 0)
    existing_macros = target_body.count('#名')
    remaining = max(0, dynamic_count - existing_macros)
    target_name_tokens = list(re.finditer('爱丽|愛麗', target_body))
    restored = min(remaining, len(target_name_tokens))
    for match in reversed(target_name_tokens[:restored]):
        start, end = match.span()
        target_body = target_body[:start] + '#名' + target_body[end:]
    return (target_body, remaining - restored)

class FontMetrics:

    def __init__(self, font_path: Path):
        try:
            from fontTools.ttLib import TTFont
        except ImportError as error:
            raise RuntimeError('fontTools is required to build the private CJK font') from error
        self.font = TTFont(font_path, lazy=False)
        self.family_name = self.font['name'].getDebugName(1)
        self.units_per_em = self.font['head'].unitsPerEm
        self.cmap = self.font.getBestCmap()
        self.metrics = self.font['hmtx'].metrics

    def glyph(self, char: str) -> str:
        glyph = self.cmap.get(ord(char))
        if glyph is None:
            raise ValueError(f'CJK font does not contain U+{ord(char):04X}')
        return glyph

    def advance(self, char: str) -> int:
        return self.metrics[self.glyph(char)][0]

def wrap_text(text: str, max_advance: int, metrics: FontMetrics, name_width: int=0) -> list[str]:
    if not text:
        raise ValueError('Cannot wrap an empty translated string')
    paragraphs = re.split('\\r\\n|\\n|\\r', text)
    output = []
    for paragraph in paragraphs:
        if paragraph == '':
            output.append('')
            continue
        if paragraph.isspace():
            output.append(paragraph)
            continue
        tokens = re.findall('#名|.', paragraph, flags=re.S)
        current = []
        current_width = 0
        index = 0
        while index < len(tokens):
            token = tokens[index]
            token_width = name_width if token == '#名' else metrics.advance(token)
            if current and current_width + token_width > max_advance:
                if token and token[0] in CLOSING_PUNCTUATION:
                    current.append(token)
                    current_width += token_width
                    index += 1
                    continue
                if len(current) == 1 and current[-1] in OPENING_PUNCTUATION:
                    current.append(token)
                    current_width += token_width
                    index += 1
                    continue
                break_at = len(current)
                while break_at > 1:
                    previous_text = current[break_at - 1]
                    previous = previous_text[-1] if previous_text else ''
                    if previous in OPENING_PUNCTUATION:
                        break_at -= 1
                    else:
                        break
                if break_at == len(current) and current[-1] in OPENING_PUNCTUATION:
                    break_at -= 1
                if break_at <= 0:
                    break_at = len(current)
                line_tokens = current[:break_at]
                while line_tokens and line_tokens[-1].isspace():
                    line_tokens.pop()
                output.append(''.join(line_tokens))
                current = current[break_at:]
                while current and current[0].isspace():
                    current.pop(0)
                current_width = sum((name_width if part == '#名' else metrics.advance(part) for part in current))
                continue
            if token_width > max_advance:
                raise ValueError(f'A single glyph exceeds the text window: {token!r}')
            current.append(token)
            current_width += token_width
            index += 1
        if current:
            while current and current[-1].isspace():
                current.pop()
            output.append(''.join(current))
        if not output or output[-1] == '':
            raise ValueError('A translated line wrapped to an empty row')
    return output

def collect_pua_map(texts) -> dict[str, str]:
    unsupported = set()
    for text in texts:
        for char in text:
            try:
                encoded = char.encode('cp932', 'strict')
                if encoded.decode('cp932', 'strict') != char:
                    unsupported.add(char)
            except UnicodeError:
                unsupported.add(char)
    if len(unsupported) > PUA_CAPACITY:
        raise ValueError(f'CP932 user-defined area is too small: {len(unsupported)} > {PUA_CAPACITY}')
    return {char: chr(PUA_START + index) for index, char in enumerate(sorted(unsupported, key=ord))}

def to_engine_text(text: str, pua_map: dict[str, str]) -> str:
    return ''.join((pua_map.get(char, char) for char in text))

def encode_engine_text(text: str, pua_map: dict[str, str]) -> bytes:
    encoded_text = to_engine_text(text, pua_map)
    data = encoded_text.encode('cp932', 'strict')
    if data.decode('cp932', 'strict') != encoded_text:
        raise ValueError(f'CP932 text does not round-trip: {text!r}')
    return data

def replace_macro_names(text: str, pua_map: dict[str, str]) -> str:
    return to_engine_text(text, pua_map)

def append_message_pool(source_script, script_name: str, translated: dict[int, str], pua_map: dict[str, str]) -> bytes:
    data = bytearray(source_script.data)
    header = list(struct.unpack_from('<12I', data))
    count = header[4]
    if count != len(translated):
        raise ValueError(f'{script_name}: message count changed before SPT rewrite')
    while len(data) % 4:
        data.append(0)
    table_offset = len(data)
    header[5] = table_offset // 4
    table_bytes = count * 4
    data.extend(b'\x00' * table_bytes)
    addresses = []
    for index in range(count):
        text = translated[index]
        if '\x00' in text:
            raise ValueError(f'{script_name}:{index}: translated message contains NUL')
        payload = encode_engine_text(text, pua_map)
        for row in text.split('\r\n'):
            if len(encode_engine_text(row, pua_map)) > 254:
                raise ValueError(f'{script_name}:{index}: a translated display row exceeds 254 bytes')
        address = len(data)
        if address % 4:
            raise ValueError('New SPT string pool is not word-aligned')
        addresses.append(address // 4)
        data.extend(payload)
        data.append(0)
        while len(data) % 4:
            data.append(0)
    struct.pack_into('<' + str(count) + 'I', data, table_offset, *addresses)
    struct.pack_into('<I', data, 20, header[5])
    encrypted = bytes(data).translate(XOR)
    parsed = read_script_from_bytes(encrypted)
    if parsed.header[5] != header[5] or [record.text for record in parsed.messages] != [to_engine_text(translated[index], pua_map) for index in range(count)] or parsed.commands != source_script.commands or (parsed.strings != source_script.strings):
        raise ValueError(f'{script_name}: native SPT table failed round-trip verification')
    return encrypted

def read_script_from_bytes(encrypted: bytes):
    import tempfile
    with tempfile.TemporaryDirectory(prefix='souten-spt-check-') as directory:
        path = Path(directory) / 'script.spt'
        path.write_bytes(encrypted)
        parsed = read_script(path)
    return parsed

def translate_chart_file(path: Path, exact, normalized, settings: dict, metrics: FontMetrics, pua_map: dict[str, str]) -> tuple[bytes, dict]:
    source_bytes = path.read_bytes()
    source_text = source_bytes.decode('cp932', 'strict')
    lines = source_text.splitlines(keepends=True)
    width = int(settings['chart_width'] * metrics.units_per_em / settings['chart_font_size'])
    stats = {'records': 0, 'translated_variants': 0, 'max_rows': 0}
    output_lines = []
    for line_number, line in enumerate(lines, 1):
        ending = ''
        content = line
        if content.endswith('\r\n'):
            content, ending = (content[:-2], '\r\n')
        elif content.endswith(('\r', '\n')):
            content, ending = (content[:-1], content[-1])
        if not content.startswith('@'):
            output_lines.append(line)
            continue
        tokens = re.split('[ \\t]+', content.strip(' \t'))
        first = next((index for index, token in enumerate(tokens) if token.startswith('【')), None)
        if first is None:
            raise ValueError(f'{path}:{line_number}: chart description text is missing')
        normal = [token for token in tokens[first:] if not token.startswith('!')]
        alternate = [token[1:] for token in tokens[first:] if token.startswith('!')]
        replacement_rows = []
        for variant, parts in (('normal', normal), ('alternate', alternate)):
            if not parts:
                continue
            source = ''.join(parts)
            translation = resolve_translation(source, exact, normalized)
            if translation is None:
                raise ValueError(f'{path}:{line_number}: chart description translation is missing')
            rows = wrap_text(translation.text, width, metrics)
            if len(rows) > settings['chart_rows']:
                raise ValueError(f"{path}:{line_number}: {variant} chart description needs {len(rows)} rows, limit is {settings['chart_rows']}")
            stats['translated_variants'] += 1
            stats['max_rows'] = max(stats['max_rows'], len(rows))
            replacement_rows.extend(rows if variant == 'normal' else ['!' + row for row in rows])
        stats['records'] += 1
        rewritten = ' '.join(tokens[:first] + [to_engine_text(row, pua_map) for row in replacement_rows])
        output_lines.append(rewritten + ending)
    output = ''.join(output_lines).encode('cp932', 'strict')
    redecoded = output.decode('cp932', 'strict')
    if '�' in redecoded or len(output_lines) != len(lines):
        raise ValueError(f'{path}: chart XTX round-trip failed')
    return (output, stats)

def rewrite_name_tables(root: Path, speaker_map: dict[str, str], pua_map: dict[str, str], staging: Path):
    charaname_path = root / 'spt' / 'charaname.xtx'
    charaname_lines = charaname_path.read_text('cp932').splitlines(keepends=True)
    rewritten_charaname = []
    changed = collections.Counter()
    for line in charaname_lines:
        ending = '\r\n' if line.endswith('\r\n') else '\n' if line.endswith('\n') else ''
        content = line[:-len(ending)] if ending else line
        if ',' in content:
            code, name = content.split(',', 1)
            target = speaker_map.get(name, name)
            if target != name:
                changed['charaname'] += 1
            content = code + ',' + to_engine_text(target, pua_map)
        rewritten_charaname.append(content + ending)
    namecol_path = root / 'spt' / 'namecol.xtx'
    namecol_lines = namecol_path.read_text('cp932').splitlines(keepends=True)
    rewritten_namecol = []
    for line in namecol_lines:
        ending = '\r\n' if line.endswith('\r\n') else '\n' if line.endswith('\n') else ''
        content = line[:-len(ending)] if ending else line
        match = re.match('^(\\S+)(\\s+.*)?$', content)
        if match:
            name = match.group(1)
            target = speaker_map.get(name, name)
            if target != name:
                changed['namecol'] += 1
            content = to_engine_text(target, pua_map) + (match.group(2) or '')
        rewritten_namecol.append(content + ending)
    charaname_bytes = ''.join(rewritten_charaname).encode('cp932', 'strict')
    namecol_bytes = ''.join(rewritten_namecol).encode('cp932', 'strict')
    (staging / 'spt' / 'charaname.xtx').parent.mkdir(parents=True, exist_ok=True)
    (staging / 'spt' / 'charaname.xtx').write_bytes(charaname_bytes)
    (staging / 'spt' / 'namecol.xtx').write_bytes(namecol_bytes)
    return dict(changed)

def rewrite_default_name(root: Path, settings: dict, pua_map: dict[str, str], staging: Path):
    path = root / 'init2' / 'game.fxf'
    text = read_xor_cp932(path)
    updated, count = re.subn('(?m)^(meiInitData\\s+)\\S+', lambda match: match.group(1) + to_engine_text(DEFAULT_NAME_ZH, pua_map), text)
    if count != 1:
        raise ValueError(f'Expected one meiInitData default-name setting, found {count}')
    write_xor_cp932(staging / 'init2' / 'game.fxf', updated)
    return {'source': settings['default_name'], 'translated': DEFAULT_NAME_ZH}

def build_private_font(font_source: Path, font_output: Path, pua_map: dict[str, str]):
    try:
        from fontTools.ttLib import TTFont
    except ImportError as error:
        raise RuntimeError('fontTools is required to build the private CJK font') from error
    font = TTFont(font_source, lazy=False)
    best_cmap = font.getBestCmap()
    for original, pua in pua_map.items():
        glyph_name = best_cmap.get(ord(original))
        if glyph_name is None:
            raise ValueError(f'Font source does not contain translated glyph U+{ord(original):04X}')
        for table in font['cmap'].tables:
            if table.isUnicode():
                table.cmap[ord(pua)] = glyph_name
    if 'OS/2' not in font:
        raise ValueError('Font source is missing the OS/2 table required for GDI charset selection')
    font['OS/2'].ulCodePageRange1 |= GDI_SHIFT_JIS_CODEPAGE_BIT
    name_table = font['name']
    replacements = {1: FONT_FAMILY, 4: FONT_FAMILY, 6: 'SoutenNativeCJK', 16: FONT_FAMILY}
    for name_id, value in replacements.items():
        name_table.setName(value, name_id, 3, 1, 1033)
        name_table.setName(value, name_id, 1, 0, 0)
    if 17 in {record.nameID for record in name_table.names}:
        name_table.setName('Regular', 17, 3, 1, 1033)
        name_table.setName('Regular', 17, 1, 0, 0)
    font.flavor = None
    font.recalcTimestamp = False
    font_output.parent.mkdir(parents=True, exist_ok=True)
    font.save(font_output)
    check = TTFont(font_output, lazy=False)
    check_cmap = check.getBestCmap()
    if not check['OS/2'].ulCodePageRange1 & GDI_SHIFT_JIS_CODEPAGE_BIT:
        raise ValueError('Private font does not advertise Japanese Shift-JIS codepage support')
    for original, pua in pua_map.items():
        if check_cmap.get(ord(pua)) != best_cmap.get(ord(original)):
            raise ValueError(f'Private font PUA mapping failed for U+{ord(original):04X}')
    return font_output.stat().st_size

def build_direct_font_name_patch(game_exe: Path):
    original = game_exe.read_bytes()
    if sha256(original) != EXPECTED_GAME_EXE_SHA256:
        raise ValueError('Direct font patch only supports the verified souten.exe build')
    patched = bytearray(original)
    target_name = FONT_FAMILY.encode('ascii') + b'\x00'
    ips_records = []
    original_names = set()
    for offset, capacity, original_family in FONT_NAME_PATCH_SLOTS:
        original_name = original_family.encode('cp932', 'strict') + b'\x00'
        slot = original[offset:offset + capacity]
        if len(slot) != capacity or not slot.startswith(original_name):
            raise ValueError(f'Unexpected font-name slot at 0x{offset:X}')
        if any(slot[len(original_name):]):
            raise ValueError(f'Non-padding data follows font name at 0x{offset:X}')
        if len(target_name) > capacity:
            raise ValueError(f'Target font family does not fit slot at 0x{offset:X}')
        replacement = target_name.ljust(capacity, b'\x00')
        patched[offset:offset + capacity] = replacement
        ips_records.append((offset, replacement))
        original_names.add(original_name)
    patched_executable = bytes(patched)
    if len(patched_executable) != len(original):
        raise ValueError('Direct font patch changed the executable size')
    for original_name in original_names:
        if original_name in patched_executable:
            raise ValueError(f'Unpatched executable font family remains: {original_name!r}')
    ips = bytearray(b'PATCH')
    for offset, replacement in ips_records:
        if offset > 16777215 or len(replacement) > 65535:
            raise ValueError('Executable font-name patch exceeds IPS limits')
        ips.extend(offset.to_bytes(3, 'big'))
        ips.extend(len(replacement).to_bytes(2, 'big'))
        ips.extend(replacement)
    ips.extend(b'EOF')
    check = bytearray(original)
    for offset, replacement in ips_records:
        check[offset:offset + len(replacement)] = replacement
    if bytes(check) != patched_executable:
        raise ValueError('Generated IPS patch does not reproduce intended executable')
    return (bytes(ips), sha256(patched_executable), len(ips_records))

def write_package_docs(staging: Path, manifest: dict, source_notes: dict, font_license: Path):
    licenses = staging / 'licenses'
    licenses.mkdir(parents=True, exist_ok=True)
    font_license_name = font_license.name
    shutil.copyfile(font_license, licenses / font_license_name)
    for name, payload in source_notes.items():
        filename = Path(name).name
        (licenses / f'translation-{filename}').write_bytes(payload)
    readme = f"[PC-JP] 蒼天の彼方 原生 PC 简体中文补丁 v{PATCH_VERSION}{_ptp_config.value('text_data_2b1f44c4dd')}{FONT_INSTALLER_FILE}`。脚本会在用户字体目录注册 `{FONT_FAMILY}{_ptp_config.value('text_data_c489e0ee81')}{manifest['message_count']:,} 条脚本消息与 {manifest['description_count']:,} 条流程图叙事说明。主菜单、设置菜单和图片内文字未纳入本版。\n\n游戏本体未内置字体资源，原版通过 GDI 请求 Windows 字体。补丁将 EXE 中查明的 {manifest['font_name_patch_slots']} 个原始字体名槽位（ＭＳ ゴシック、ＭＳ 明朝、Consolas、Courier New）直接替换为 `{FONT_FAMILY}`；原有 CreateFont 参数与字号不变（对白 {manifest['layout']['dialogue_font_size']} 号、姓名输入 {manifest['layout']['name_input_font_sizes']['seika']}/{manifest['layout']['name_input_font_sizes']['meika']} 号、流程图说明 {manifest['layout']['chart_description_font_size']} 号）。\n\n`fonts/{FONT_FILE}` 基于 GitHub {FONT_SOURCE_REPOSITORY} {FONT_SOURCE_RELEASE} {manifest['font_source_family']} Regular，原始源 SHA-256 为 `{manifest['font_source_sha256']}`。字形来自该字库，并仅添加 {manifest['pua_character_count']:,} 个游戏 CP932 用户区别名；私有家族名 `{FONT_FAMILY}` 用于遵守随包 OFL 中的保留字体名称条款。许可见 `licenses/{font_license_name}{_ptp_config.value('text_data_8ef57b61bd')}{manifest['game_exe_sha256']}`；字体名替换后 SHA-256 `{manifest['patched_executable_sha256']}{_ptp_config.value('text_data_5d49881efe')}"
    readme += '\n字体声明支持 Shift-JIS / GDI SHIFTJIS_CHARSET (128)，避免 Windows 回退为 MS Gothic。\n'
    (staging / 'README_简体中文.txt').write_text(readme, encoding='utf-8-sig', newline='\r\n')
    font_sha256 = manifest['patched_file_hashes'][f'fonts/{FONT_FILE}']
    installer = f"$ErrorActionPreference = 'Stop'\n$gameDir = $PSScriptRoot\n$exePath = Join-Path $gameDir 'souten.exe'\n$ipsPath = Join-Path $gameDir 'souten_font_names.ips'\n$fontSource = Join-Path $gameDir 'fonts\\{FONT_FILE}'\n$fontFamily = '{FONT_FAMILY}'\n$expectedSourceHash = '{manifest['game_exe_sha256']}'\n$expectedPreviousPatchedHash = '{PREVIOUS_PATCHED_EXE_SHA256}'\n$expectedPatchedHash = '{manifest['patched_executable_sha256']}'\n$expectedFontHash = '{font_sha256}'\n$expectedSlots = {manifest['font_name_patch_slots']}{_ptp_config.value('text_data_a8c1c239e8')}"
    (staging / FONT_INSTALLER_FILE).write_text(installer, encoding='utf-8-sig', newline='\r\n')
    (staging / 'patch_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def build(args):
    root = args.source.resolve()
    staging = args.staging.resolve()
    game_exe = root / 'souten.exe'
    if not game_exe.is_file():
        raise FileNotFoundError(f'Missing game executable: {game_exe}')
    game_exe_sha256 = sha256(game_exe.read_bytes())
    if game_exe_sha256 != EXPECTED_GAME_EXE_SHA256:
        raise ValueError(f'Unsupported souten.exe build: expected {EXPECTED_GAME_EXE_SHA256}, got {game_exe_sha256}')
    font_source = args.font_source.resolve()
    font_source_sha256 = sha256(font_source.read_bytes())
    if font_source_sha256 != EXPECTED_FONT_SOURCE_SHA256:
        raise ValueError(f'Unexpected font source: expected GitHub {FONT_SOURCE_RELEASE} asset SHA-256 {EXPECTED_FONT_SOURCE_SHA256}, got {font_source_sha256}')
    package_path = args.output_zip.resolve()
    if package_path.exists():
        raise FileExistsError(f'Refusing to overwrite existing patch package: {package_path}')
    if staging.exists() and any(staging.iterdir()):
        raise FileExistsError(f'Staging directory must be empty: {staging}')
    staging.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(args.fonttools_path.resolve()))
    font_name_patch, patched_executable_sha256, font_name_patch_slots = build_direct_font_name_patch(game_exe)
    (staging / 'souten_font_names.ips').write_bytes(font_name_patch)
    settings = read_engine_settings(root)
    database_member, database_rows, exact, normalized, source_notes = read_translation_database(args.translation_zip)
    scripts, messages, op_counts, script_stats = collect_messages(root, settings, exact, normalized)
    descriptions, chart_nodes, description_count = collect_descriptions(root, settings, exact, normalized)
    speaker_map, speaker_conflicts, unanchored_speakers, speaker_variants = speaker_candidates(messages)
    active_speakers = {message.speaker for message in messages if message.speaker}
    missing_speakers = sorted(active_speakers - set(speaker_map))
    if missing_speakers:
        raise ValueError(f'Unable to translate active speaker labels: {missing_speakers}')
    metrics = FontMetrics(font_source)
    dialogue_layout_width = min(settings['message_width'], DIALOGUE_LAYOUT_WIDTH_PX)
    width_message = int(dialogue_layout_width * metrics.units_per_em / settings['message_font_size'])
    width_chart = int(settings['chart_width'] * metrics.units_per_em / settings['chart_font_size'])
    fullwidth_advance = max((metrics.advance(char) for char in '爱丽国书你我中'))
    dynamic_name_width = fullwidth_advance * settings['name_length']
    wrapped_messages = collections.defaultdict(dict)
    pua_source_texts = [DEFAULT_NAME_ZH]
    layout_stats = {'max_message_rows': 0, 'max_chart_rows': 0, 'messages_with_macro': 0}
    macro_unresolved = []
    for message in messages:
        translation = message.translation.text
        if message.speaker:
            speaker_name = speaker_map[message.speaker]
            actual_prefix, translated_body = split_speaker_translation(message, speaker_variants)
            output_speaker = '#名' if message.speaker == '#名' else speaker_name
        else:
            translated_body = translation
            output_speaker = ''
        translated_body = DYNAMIC_TEXT_CORRECTIONS.get((message.script, message.index), translated_body)
        translated_body, unresolved_macros = apply_dynamic_name_to_body(message.source_body, translated_body, settings['default_name'])
        if unresolved_macros:
            macro_unresolved.append({'script': message.script, 'message_index': message.index, 'occurrences': unresolved_macros, 'source_sha256': sha256(message.raw.encode('utf-8'))})
        translated_body = translated_body.replace('\u200b', '')
        body_rows = wrap_text(translated_body, width_message, metrics, dynamic_name_width)
        row_count = len(body_rows)
        if row_count > settings['message_rows']:
            raise ValueError(f"{message.script}:{message.index}: translated message needs {row_count} rows, limit is {settings['message_rows']}")
        output_text = (output_speaker + '\r\n' if output_speaker else '') + '\r\n'.join(body_rows)
        if '#' in output_text.replace('#名', ''):
            raise ValueError(f'{message.script}:{message.index}: unknown translated inline control')
        wrapped_messages[message.script][message.index] = output_text
        pua_source_texts.append(output_text)
        layout_stats['max_message_rows'] = max(layout_stats['max_message_rows'], row_count)
        if '#名' in message.source_body:
            layout_stats['messages_with_macro'] += 1
    for page, translation in descriptions:
        rows = wrap_text(translation.text.replace('\u200b', ''), width_chart, metrics)
        if len(rows) > settings['chart_rows']:
            raise ValueError(f"{page['source']}: description needs {len(rows)} rows")
        pua_source_texts.extend(rows)
        layout_stats['max_chart_rows'] = max(layout_stats['max_chart_rows'], len(rows))
    for name in speaker_map.values():
        pua_source_texts.append(name)
    pua_map = collect_pua_map(pua_source_texts)
    if not pua_map or len(pua_map) > PUA_CAPACITY:
        raise ValueError(f'Invalid target PUA map size: {len(pua_map)}')
    patched_files = {}
    source_hashes = {}
    for script_name in ORDER:
        source_path = root / 'spt' / f'{script_name}.spt'
        source_hashes[source_path.relative_to(root).as_posix()] = sha256(source_path.read_bytes())
        output_path = staging / 'spt' / source_path.name
        output_path.parent.mkdir(parents=True, exist_ok=True)
        encrypted = append_message_pool(scripts[script_name], script_name, wrapped_messages[script_name], pua_map)
        output_path.write_bytes(encrypted)
        patched_files[output_path.relative_to(staging).as_posix()] = sha256(encrypted)
    chart_stats = {}
    for source_path in sorted((root / 'chart').glob('chart*.xtx'), key=lambda path: int(re.search('\\d+', path.stem)[0])):
        source_hashes[source_path.relative_to(root).as_posix()] = sha256(source_path.read_bytes())
        output, stats = translate_chart_file(source_path, exact, normalized, settings, metrics, pua_map)
        output_path = staging / 'chart' / source_path.name
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(output)
        patched_files[output_path.relative_to(staging).as_posix()] = sha256(output)
        chart_stats[source_path.name] = stats
    source_name_hashes = {}
    for relative in ('spt/charaname.xtx', 'spt/namecol.xtx'):
        source_path = root / relative
        source_name_hashes[relative] = sha256(source_path.read_bytes())
    name_stats = rewrite_name_tables(root, speaker_map, pua_map, staging)
    for relative in ('spt/charaname.xtx', 'spt/namecol.xtx'):
        patched_files[relative] = sha256((staging / relative).read_bytes())
        source_hashes[relative] = source_name_hashes[relative]
    game_config_path = root / 'init2' / 'game.fxf'
    source_hashes['init2/game.fxf'] = sha256(game_config_path.read_bytes())
    default_name = rewrite_default_name(root, settings, pua_map, staging)
    patched_files['init2/game.fxf'] = sha256((staging / 'init2' / 'game.fxf').read_bytes())
    name_input_path = root / 'init2' / 'nameinput.fxf'
    source_hashes['init2/nameinput.fxf'] = sha256(name_input_path.read_bytes())
    shutil.copyfile(name_input_path, staging / 'init2' / 'nameinput.fxf')
    patched_files['init2/nameinput.fxf'] = sha256((staging / 'init2' / 'nameinput.fxf').read_bytes())
    font_size = build_private_font(font_source, staging / 'fonts' / FONT_FILE, pua_map)
    patched_files[f'fonts/{FONT_FILE}'] = sha256((staging / 'fonts' / FONT_FILE).read_bytes())
    patched_files['souten_font_names.ips'] = sha256((staging / 'souten_font_names.ips').read_bytes())
    for name, payload in source_notes.items():
        notes_name = Path(name).name
        target = staging / 'licenses' / f'translation-{notes_name}'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        patched_files[target.relative_to(staging).as_posix()] = sha256(payload)
    font_license_path = args.font_license.resolve()
    font_license_relative = Path('licenses') / font_license_path.name
    shutil.copyfile(font_license_path, staging / font_license_relative)
    patched_files[font_license_relative.as_posix()] = sha256((staging / font_license_relative).read_bytes())
    manifest = {'title': '[PC-JP] 蒼天の彼方', 'platform': 'native PC', 'engine': 'System-NNN / NNNLib x86', 'patch_format': 'native resource replacement + direct executable font-name IPS patch', 'source_translation_archive': args.translation_zip.name, 'source_database_member': database_member, 'source_database_rows': database_rows, 'translation_field': 'artificialtrans.machineTrans.rengong', 'translation_license': 'CC BY-NC-ND 4.0; local private use only', 'executable_build_identity': {'sha256': game_exe_sha256}, 'font_source_file': font_source.name, 'font_source_family': metrics.family_name, 'font_source_repository': FONT_SOURCE_REPOSITORY, 'font_source_release': FONT_SOURCE_RELEASE, 'font_source_url': FONT_SOURCE_URL, 'font_source_sha256': font_source_sha256, 'font_license': 'SIL Open Font License 1.1', 'font_license_file': font_license_relative.as_posix(), 'patch_font_role': 'installed GDI face derived from LXGW WenKai Regular with game PUA aliases', 'original_font_families_in_executable': ['ＭＳ ゴシック', 'ＭＳ 明朝', 'Consolas', 'Courier New'], 'direct_font_name_patch_policy': f'replace {font_name_patch_slots} fixed souten.exe font-family slots with {FONT_FAMILY}; no runtime hook', 'font_family_in_game': FONT_FAMILY, 'gdi_charset_support': {'charset': 'SHIFTJIS_CHARSET', 'charset_value': 128, 'os2_code_page_range1_bit': 17}, 'font_size_policy': 'preserve source LOGFONT metrics; retain original per-surface FXF font sizes', 'message_count': len(messages), 'description_count': len(descriptions), 'description_nodes': chart_nodes, 'description_variants': description_count, 'message_opcodes': {hex(key): value for key, value in op_counts.items()}, 'default_name': default_name, 'active_speaker_count': len(active_speakers), 'speaker_prefix_unanchored_records': sum(unanchored_speakers.values()), 'speaker_translation_variants': speaker_conflicts, 'manual_dynamic_text_corrections': [f'{script}:{index}' for script, index in DYNAMIC_TEXT_CORRECTIONS], 'unrestored_dynamic_name_occurrences': sum((item['occurrences'] for item in macro_unresolved)), 'dynamic_name_unresolved_records': macro_unresolved, 'name_resources_updated': name_stats, 'cp932_unmappable_characters': len(pua_map), 'pua_character_count': len(pua_map), 'pua_range': [f'U+{PUA_START:04X}', f'U+{PUA_START + len(pua_map) - 1:04X}'], 'layout': {'dialogue_width_px': dialogue_layout_width, 'source_dialogue_width_px': settings['message_width'], 'dialogue_font_size': settings['message_font_size'], 'name_input_font_sizes': {'seika': settings['name_input_seika_font_size'], 'meika': settings['name_input_meika_font_size']}, 'dialogue_row_limit': settings['message_rows'], 'chart_description_width_px': settings['chart_width'], 'chart_description_font_size': settings['chart_font_size'], 'chart_description_row_limit': settings['chart_rows'], **layout_stats}, 'scripts': script_stats, 'chart_files': chart_stats, 'original_resource_hashes': source_hashes, 'patched_file_hashes': patched_files, 'game_exe_sha256': game_exe_sha256, 'patched_executable_sha256': patched_executable_sha256, 'font_name_patch_slots': font_name_patch_slots, 'runtime_tested': False, 'font_bytes': font_size}
    write_package_docs(staging, manifest, {}, args.font_license)
    patched_files['README_简体中文.txt'] = sha256((staging / 'README_简体中文.txt').read_bytes())
    patched_files[FONT_INSTALLER_FILE] = sha256((staging / FONT_INSTALLER_FILE).read_bytes())
    manifest['patched_file_hashes'] = patched_files
    (staging / 'patch_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    package_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(package_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        for path in sorted(staging.rglob('*')):
            if path.is_file():
                package.write(path, path.relative_to(staging).as_posix())
    report = {'package': str(package_path), 'package_sha256': sha256(package_path.read_bytes()), 'package_bytes': package_path.stat().st_size, 'runtime_tested': False, **manifest}
    args.report_json.parent.mkdir(parents=True, exist_ok=True)
    args.report_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    args.report_md.parent.mkdir(parents=True, exist_ok=True)
    args.report_md.write_text(f"# [PC-JP] 蒼天の彼方 原生 PC 补丁构建报告\n\n- 补丁包：`{package_path}`\n- SHA-256：`{report['package_sha256']}`\n- 补丁格式：NNN 原生 SPT/XTX/FXF 资源替换，加 souten.exe 字体名 IPS 直接修改；无启动器、无 DLL 钩子\n- 覆盖：{len(messages):,} 条脚本正文、{len(descriptions):,} 条流程图叙事说明；主菜单及图片文字未覆盖\n- 排版：普通对白 {dialogue_layout_width} px / {settings['message_font_size']} 号 / 最多 {settings['message_rows']} 行；姓名输入 {settings['name_input_seika_font_size']}/{settings['name_input_meika_font_size']} 号；流程图说明 {settings['chart_width']} px / {settings['chart_font_size']} 号 / 最多 {settings['chart_rows']} 行\n- 字体：GDI 家族名 `{FONT_FAMILY}`；字形基于 GitHub {FONT_SOURCE_REPOSITORY} {FONT_SOURCE_RELEASE} {metrics.family_name} Regular；源 SHA-256 `{font_source_sha256}`；{len(pua_map):,} 个 CP932 不可往返字符添加 PUA 别名\n- EXE 字体名：{font_name_patch_slots} 处原字体名直接替换；源 SHA-256 `{game_exe_sha256}`；替换后 SHA-256 `{patched_executable_sha256}`\n- 字号按原 LOGFONT 与各页面原 FXF 值保留；图中对白每行按 {font_source.name}{_ptp_config.value('text_data_895556d0ba')}", encoding='utf-8-sig', newline='\n')
    print(json.dumps(report, ensure_ascii=True, indent=2))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=Path(_ptp_config.value('input_31aa92b880')))
    parser.add_argument('--translation-zip', type=Path, default=Path(_ptp_config.value('input_7a2f33d656')))
    parser.add_argument('--font-source', required=True, type=Path)
    parser.add_argument('--font-license', required=True, type=Path)
    parser.add_argument('--fonttools-path', type=Path, default=Path(_ptp_config.value('input_8d8526ad15')))
    parser.add_argument('--staging', type=Path, default=Path(_ptp_config.value('input_f7c7014f27')))
    parser.add_argument('--output-zip', type=Path, default=Path(_ptp_config.value('input_7bc47d80ad')))
    parser.add_argument('--report-json', type=Path, default=ROOT / '解析报告' / '[PC-JP]蒼天の彼方_原生PC补丁验收_v0.2.3.json')
    parser.add_argument('--report-md', type=Path, default=ROOT / '解析报告' / '[PC-JP]蒼天の彼方_原生PC补丁验收_v0.2.3.md')
    build(parser.parse_args())
if __name__ == '__main__':
    main()
