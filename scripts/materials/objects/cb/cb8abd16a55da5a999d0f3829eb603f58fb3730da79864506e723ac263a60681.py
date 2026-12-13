"""Extract Japanese story text and choices from the PC XP3 archive."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import collections
import re
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DECODER_DIR = ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts'
sys.path.insert(0, str(DECODER_DIR))
import edema_extract as shared_decoder
SIGNATURE = b'XP3\r\n \n\x1a\x8bg\x01'
AUTHOR_TEXT_PREFIX = 'scenario/txt/'
INVALID_TEXT_RE = re.compile(shared_decoder.BAD_WIDE.pattern[:-1] + '\\uff61-\\uff9f\\x7f-\\x9f]')
INLINE_TAG_RE = re.compile('\\[[^\\]\\r\\n]*\\]')
SPEAKER_META_RE = re.compile('(【[^】]*】);[^\\r\\n]*')
ASCII_TOKEN_RE = re.compile('[A-Za-z]+')
ASCII_TOKENS = {'A', 'Auf', 'DB', 'ID', 'IF', 'KEEPOUT', 'OK', 'PC', 'PMC', 'PS', 'SF', 'SP', 'T', 'TV', 'Wiedersehen', 'par', 'unknown', 'x', 'y', 'z'}
TEXT_ATTR_RE = re.compile('\\btext\\s*=\\s*(?:\\"((?:\\\\.|[^\\"])*)\\"|\'((?:\\\\.|[^\'])*)\'|([^\\s\\]]+))')
SELADD_RE = re.compile('\\[\\s*seladd\\b([^\\]]*)\\]', re.IGNORECASE)

@dataclass
class Entry:
    name: str
    flags: int
    original_size: int
    segments: list[tuple[int, int, int, int]]
    adler: int | None

class XP3Archive:

    def __init__(self, path: Path):
        self.path = path
        self.entries: dict[str, Entry] = {}
        self.entry_order: list[str] = []
        self.index_blocks: list[tuple[int, int, int]] = []
        self._parse()

    def _parse(self) -> None:
        file_size = self.path.stat().st_size
        with self.path.open('rb') as stream:
            header = stream.read(40)
            if not header.startswith(SIGNATURE):
                raise ValueError('not a supported XP3 archive')
            index_offset = struct.unpack_from('<Q', header, 32)[0]
            seen_offsets: set[int] = set()
            while True:
                if index_offset in seen_offsets or not 0 < index_offset < file_size:
                    raise ValueError(f'invalid or cyclic XP3 index offset: {index_offset:#x}')
                seen_offsets.add(index_offset)
                stream.seek(index_offset)
                block_flags = stream.read(1)[0]
                size_fields = stream.read(16)
                if len(size_fields) != 16:
                    raise ValueError('truncated XP3 index header')
                stored_size, original_size = struct.unpack('<QQ', size_fields)
                stored = stream.read(stored_size)
                if len(stored) != stored_size:
                    raise ValueError('truncated XP3 index payload')
                mode = block_flags & 7
                if mode == 1:
                    raw_index = zlib.decompress(stored)
                    if len(raw_index) != original_size:
                        raise ValueError('XP3 index size mismatch')
                elif mode == 0:
                    raw_index = stored
                else:
                    raise ValueError(f'unsupported XP3 index mode: {mode}')
                self.index_blocks.append((index_offset, block_flags, len(raw_index)))
                self._parse_index(raw_index)
                if not block_flags & 128:
                    break
                next_pointer = stream.read(8)
                if len(next_pointer) != 8:
                    raise ValueError('truncated XP3 continuation pointer')
                index_offset = struct.unpack('<Q', next_pointer)[0]
            for entry in self.entries.values():
                if not entry.segments:
                    raise ValueError(f'missing XP3 segments: {entry.name}')
                if any((offset + stored > file_size for _, offset, _, stored in entry.segments)):
                    raise ValueError(f'XP3 segment outside archive: {entry.name}')

    def _parse_index(self, data: bytes) -> None:
        cursor = 0
        while cursor + 12 <= len(data):
            tag, size = struct.unpack_from('<4sQ', data, cursor)
            cursor += 12
            end = cursor + size
            if end > len(data) or tag != b'File':
                raise ValueError('invalid XP3 File record')
            payload = data[cursor:end]
            cursor = end
            section_cursor = 0
            name = None
            flags = 0
            original_size = 0
            segments: list[tuple[int, int, int, int]] = []
            adler = None
            while section_cursor + 12 <= len(payload):
                section_tag, section_size = struct.unpack_from('<4sQ', payload, section_cursor)
                section_cursor += 12
                section_end = section_cursor + section_size
                if section_end > len(payload):
                    raise ValueError('truncated XP3 entry section')
                section = payload[section_cursor:section_end]
                section_cursor = section_end
                if section_tag == b'info':
                    if len(section) < 22:
                        raise ValueError('short XP3 info section')
                    flags, original_size, _, name_length = struct.unpack_from('<IQQH', section)
                    name_end = 22 + name_length * 2
                    if name_end > len(section):
                        raise ValueError('invalid XP3 filename length')
                    name = section[22:name_end].decode('utf-16-le', 'replace')
                elif section_tag == b'segm':
                    if section_size % 28:
                        raise ValueError('invalid XP3 segment table')
                    segments = [struct.unpack_from('<IQQQ', section, offset) for offset in range(0, section_size, 28)]
                elif section_tag == b'adlr':
                    if len(section) != 4:
                        raise ValueError('invalid XP3 adler section')
                    adler = struct.unpack('<I', section)[0]
            if name is not None:
                if name in self.entries:
                    raise ValueError(f'duplicate XP3 entry: {name}')
                self.entries[name] = Entry(name, flags, original_size, segments, adler)
                self.entry_order.append(name)

    def read(self, entry: Entry) -> bytes:
        parts = []
        with self.path.open('rb') as stream:
            for flags, offset, original_size, stored_size in entry.segments:
                stream.seek(offset)
                stored = stream.read(stored_size)
                if len(stored) != stored_size:
                    raise ValueError(f'truncated XP3 member: {entry.name}')
                part = zlib.decompress(stored) if flags & 1 else stored
                if len(part) != original_size:
                    raise ValueError(f'XP3 member size mismatch: {entry.name}')
                parts.append(part)
        data = b''.join(parts)
        if len(data) != entry.original_size:
            raise ValueError(f'XP3 entry size mismatch: {entry.name}')
        return data

def checksum(data: bytes) -> int:
    return zlib.adler32(data) & 4294967295

def decode_member(ciphertext: bytes, expected_adler: int | None):
    mode, decoded, first_key, second_key, boundary = shared_decoder.decode_exact(ciphertext, expected_adler)
    exact = expected_adler is not None and checksum(decoded) == expected_adler
    corrections = []
    if exact:
        return (mode, decoded, first_key, second_key, boundary, True, corrections)
    anchors16 = shared_decoder.E.anchors16(ciphertext)
    anchors = anchors16 if anchors16 else shared_decoder.E.anchors8_all(ciphertext)
    if not anchors or expected_adler is None:
        return (mode, decoded, first_key, second_key, boundary, False, corrections)
    step = 2 if anchors16 else 1
    anchor_counts = collections.Counter((key for _, key in anchors))
    common_keys = anchor_counts.most_common(2)
    if len(common_keys) < 2:
        candidate_first = candidate_second = common_keys[0][0]
        lower = 0
        upper = min(len(ciphertext), 512)
    else:
        head_counts = collections.Counter((key for position, key in anchors[:12]))
        candidate_first = head_counts.most_common(1)[0][0] if head_counts else common_keys[0][0]
        candidate_second = common_keys[0][0] if common_keys[0][0] != candidate_first else common_keys[1][0]
        lower, upper = shared_decoder.bnd_range(ciphertext, candidate_first, candidate_second, anchors, step)
    candidates = shared_decoder.solve_bnd_points(ciphertext, expected_adler, candidate_first, candidate_second, lower, upper, step)
    best = shared_decoder.pick_best(candidates, lower, upper, mode)
    if best is None:
        return (mode, decoded, first_key, second_key, boundary, False, corrections)
    _, _, boundary, decoded = best
    corrections = next((points for candidate_boundary, points, candidate_data, _ in candidates if candidate_boundary == boundary and candidate_data == decoded), [])
    return (mode, decoded, candidate_first, candidate_second, boundary, checksum(decoded) == expected_adler, corrections)

def unresolved_text(text: str) -> str:
    text = INVALID_TEXT_RE.sub('〔未解析〕', text)
    text = re.sub('〔未解析〕[A-Za-z]{1,3}', '〔未解析〕', text)
    text = re.sub('[A-Za-z]{1,3}〔未解析〕', '〔未解析〕', text)
    return re.sub('(?:〔未解析〕){2,}', '〔未解析〕', text)

def suspicious_ascii(text: str) -> bool:
    if any((character in text for character in '[]{}@')):
        return True
    if '/' in text and (not re.search('\\d/\\d', text)):
        return True
    return any((token not in ASCII_TOKENS for token in ASCII_TOKEN_RE.findall(text)))

def story_paragraphs(text: str, is_runtime_script: bool, branch: str | None=None) -> list[str]:
    paragraphs = []
    current = []
    active_branch = branch is None
    current_unresolved = False

    def flush() -> None:
        nonlocal current, current_unresolved
        if current:
            if current_unresolved:
                paragraphs.append('〔未解析〕')
            else:
                paragraph = ''.join(current).strip()
                paragraph = INLINE_TAG_RE.sub('', paragraph)
                if paragraph:
                    paragraphs.append(paragraph)
        current = []
        current_unresolved = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if is_runtime_script and line.startswith('*'):
            label = line[1:].split('|', 1)[0].strip().lower()
            if branch is None:
                flush()
                continue
            if active_branch and label != branch.lower():
                break
            active_branch = label == branch.lower()
            flush()
            continue
        if not line:
            flush()
            continue
        if line.startswith((';', '//', ':', '★', '@', '#')):
            continue
        if is_runtime_script and line.startswith('[') and (']' in line):
            if not any((character not in '[] \t' for character in INLINE_TAG_RE.sub('', line))):
                continue
        line = SPEAKER_META_RE.sub('\\1', line)
        line = INLINE_TAG_RE.sub('', line)
        line = re.sub('【[^】]*】', '', line)
        line = line.strip()
        if line:
            if INVALID_TEXT_RE.search(line) or '\\' in line or suspicious_ascii(line):
                current_unresolved = True
                current.append('')
            else:
                current.append(line)
    flush()
    return paragraphs

def choices_from_script(text: str) -> list[list[str]]:
    groups = []
    pending = []
    for line in text.splitlines():
        for match in SELADD_RE.finditer(line):
            attributes = TEXT_ATTR_RE.search(match.group(1))
            if attributes:
                value = next((part for part in attributes.groups() if part is not None), '')
                value = value.replace('\\"', '"').replace("\\'", "'")
                pending.append(unresolved_text(value))
        if re.search('\\[\\s*select\\s*\\]', line, re.IGNORECASE) and pending:
            groups.append(pending)
            pending = []
    if pending:
        groups.append(pending)
    return groups

def extract(archive_path: Path, output_path: Path) -> dict[str, int]:
    archive = XP3Archive(archive_path)
    decoded_cache = {}
    status_by_name = {}

    def decoded(name: str):
        if name not in decoded_cache:
            entry = archive.entries[name]
            ciphertext = archive.read(entry)
            mode, plain, first_key, second_key, boundary, exact, corrections = decode_member(ciphertext, entry.adler)
            decoded_cache[name] = (plain, exact)
            status_by_name[name] = (len(ciphertext), mode, first_key, second_key, boundary, exact, len(corrections))
        return decoded_cache[name]
    body_sections = []
    source_exact = collections.Counter()
    for name in archive.entry_order:
        basename = name.rsplit('/', 1)[-1].lower()
        if not name.startswith('scenario/') or not name.endswith('.ks') or '/replay/' in name or (basename in {'macro.ks', 'parsermacro.ks', 'start.ks', 'gototitle.ks'}):
            continue
        plain, exact = decoded(name)
        source_name = name
        source_is_runtime = True
        if not exact:
            author_name = AUTHOR_TEXT_PREFIX + name.rsplit('/', 1)[-1][:-3] + '.txt'
            if author_name in archive.entries:
                author_plain, author_exact = decoded(author_name)
                if author_exact:
                    plain = author_plain
                    source_name = author_name
                    source_is_runtime = False
                    exact = True
        paragraphs = story_paragraphs(shared_decoder.E.to_text(plain, 'cp932'), source_is_runtime)
        if paragraphs:
            body_sections.append((source_name, paragraphs))
            source_exact['verified' if exact else 'unverified'] += 1
    choice_sections = []
    unverified_choice_sources = set()
    scenario_scripts = [name for name in archive.entry_order if name.startswith('scenario/') and name.endswith('.ks') and ('/replay/' not in name)]
    for name in scenario_scripts:
        plain, exact = decoded(name)
        groups = choices_from_script(shared_decoder.E.to_text(plain, 'cp932'))
        if groups and (not exact):
            if any((INVALID_TEXT_RE.search(option) for group in groups for option in group)):
                raise ValueError(f'choice text contains undecodable bytes: {name}')
            unverified_choice_sources.add(name)
        for group in groups:
            choice_sections.append((name, group))
    lines = []
    for source_name, paragraphs in body_sections:
        lines.extend(paragraphs)
    for _, group in choice_sections:
        lines.extend(group)
    data = '\ufeff' + '\n'.join(lines) + '\n'
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(data.encode('utf-8'))
    total_story = sum((len(paragraphs) for _, paragraphs in body_sections))
    total_choices = sum((len(group) for _, group in choice_sections))
    total_bad = data.count('〔未解析〕')
    checks = [status for status in status_by_name.values()]
    summary = {'entries': len(archive.entries), 'index_blocks': len(archive.index_blocks), 'story_sources': len(body_sections), 'unverified_story_sources': source_exact['unverified'], 'story_paragraphs': total_story, 'choice_groups': len(choice_sections), 'choice_items': total_choices, 'unverified_choice_sources': len(unverified_choice_sources), 'adler_verified_sources': sum((status[5] for status in checks)), 'decoded_sources': len(checks), 'unresolved_markers': total_bad, 'output_bytes': len(data.encode('utf-8'))}
    print('XP3 index blocks:', archive.index_blocks)
    print('summary:', summary)
    return summary

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='data.xp3 from the PC release')
    parser.add_argument('output', type=Path, help='destination UTF-8 text file')
    args = parser.parse_args()
    extract(args.archive, args.output)
if __name__ == '__main__':
    main()
