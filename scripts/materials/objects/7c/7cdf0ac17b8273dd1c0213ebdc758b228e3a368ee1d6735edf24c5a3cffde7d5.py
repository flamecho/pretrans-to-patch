raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from production_common import *
from collections import Counter
import struct
import zipfile
import unicodedata
from _lib.cri_cpk_reader import CPK
from _lib.stcm2l4 import layout
from _lib.gstl32 import read as read_table
from bws_ffu_font import read_uf, utf8key
intake = json.loads((ROOT / 'intake.json').read_text(encoding='utf-8'))
assert file_digest(intake['input_patch']) == intake['input_patch_sha256']
with zipfile.ZipFile(intake['input_patch']) as archive:
    assert archive.testzip() is None
    story = archive.read('app/PCSG00853/data/STORY.cpk')
    target = ROOT / 'inputs/current_STORY.cpk'
    if target.exists():
        assert target.read_bytes() == story
    else:
        target.write_bytes(story)
    save_json(ROOT / 'input_zip_members.json', [dict(path=i.filename, size=i.file_size, sha256=digest(archive.read(i.filename))) for i in archive.infolist() if not i.is_dir()])
report = dict(containers=[], runtime_tested=False)
char_counts = Counter()
string_count = 0
for name in ('SYSTEM', 'STORY'):
    archive = CPK(str(ROOT / f'inputs/current_{name}.cpk'))
    rows = []
    for entry in archive.entries:
        data = archive.raw(entry)
        strings = []
        binary_fields = []
        kind = 'nontext'
        if data.startswith(b'STCM2L'):
            kind = 'STCM2L'
            commands, refs = layout(data)
            seen = set()
            for start, (ic, op, count, size) in commands.items():
                for pos in range(start + 16, start + 16 + count * 12, 12):
                    pointer, _, _ = struct.unpack_from('<3I', data, pos)
                    if not start + 16 + count * 12 <= pointer < start + size or pointer in seen:
                        continue
                    seen.add(pointer)
                    if pointer + 16 > len(data):
                        continue
                    flag, words, one, length = struct.unpack_from('<4I', data, pointer)
                    if flag != 0 or one != 1 or length != words * 4 or (not length):
                        continue
                    if pointer + 16 + length > start + size:
                        continue
                    raw = data[pointer + 16:pointer + 16 + length]
                    if b'\x00' not in raw:
                        continue
                    text, padding = raw.split(b'\x00', 1)
                    if any(padding):
                        continue
                    try:
                        decoded = text.decode('utf-8')
                        if length == 4 and (any((unicodedata.category(c).startswith('C') for c in decoded)) or any((127 <= ord(c) < 8192 for c in decoded))):
                            binary_fields.append(pointer)
                        else:
                            strings.append(decoded)
                    except UnicodeDecodeError:
                        binary_fields.append(pointer)
        elif data[:4] == b'GSTL' or data[-64:-60] == b'GBNL':
            kind = 'GSTL32'
            table = read_table(data)
            strings = [v['text'] for v in table['values']]
        for text in strings:
            char_counts.update((c for c in text if not c.isspace() and (not unicodedata.category(c).startswith('C'))))
        string_count += len(strings)
        rows.append(dict(member=entry['name'], bytes=len(data), sha256=digest(data), packed_sha256=digest(archive._read(entry['offset'], entry['FileSize'])), type=kind, referenced_strings=len(strings), nontext_binary_fields=binary_fields))
    report['containers'].append(dict(name=name, members=rows))
    archive.f.close()
font_chars = {}
for name in ('advfont.ffu', 'sysfont.ffu'):
    font = read_uf((ROOT / 'inputs/current_fonts' / name).read_bytes())
    missing = [c for c in sorted(char_counts, key=ord) if utf8key(c) not in font.mapping]
    font_chars[name] = missing
report.update(referenced_string_fields=string_count, required_characters=len(char_counts), missing_from_current_font=font_chars, coverage_scope='All referenced STCM2L literal fields and active GSTL/GBNL string fields in the two supplied CPKs; executable unchanged')
save_json(ROOT / 'patched_text_inventory.json', report)
save_json(ROOT / 'required_characters.json', [dict(char=c, codepoint=f'U+{ord(c):04X}', occurrences=char_counts[c]) for c in sorted(char_counts, key=ord)])
assert not any(font_chars.values()), font_chars
record(f'用户已确认十字预览，开始完整制作。已从当前补丁重新解析两CPK：{string_count}个引用字符串字段、{len(char_counts)}个所需可见字符，当前两字库映射均覆盖。仅修订字体，译文/换行/脚本/表与STORY均以当前包为准。')
