raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
import struct
from native_evidence import Metadata
EXTRA = _ptp_config.value('extra_5f5d50ab53')

def main():
    member = 'Data/Managed/Metadata/global-metadata.dat'
    path = SOURCE / member
    source = path.read_bytes()
    md = Metadata(path)
    table, size, count = struct.unpack_from('<III', source, 8)
    blob, blobsize, third = struct.unpack_from('<III', source, 20)
    ends = struct.unpack_from(f'<{count}I', source, table)
    assert ends[0] == 0 and ends[-1] == blobsize and (len(md.literals) == count - 1)
    assert b''.join((t.encode('utf-8') for t in md.literals)) == source[blob:blob + blobsize]
    replacements = {}
    from prepare_metadata_ui_supplements import TEXT_ZH
    for line in (WORK / 'metadata_ui_supplement.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        i = row['selector']['string_literal_index']
        assert md.literals[i] == row['source_text'] and row['source_sha256'] == sha(source)
        replacements[i] = row['translation']
    for i, text in enumerate(md.literals):
        if text in TEXT_ZH:
            replacements[i] = TEXT_ZH[text]
        if text in EXTRA:
            replacements[i] = EXTRA[text]
    translated = [replacements.get(i, t) for i, t in enumerate(md.literals)]
    chunks = [t.encode('utf-8') for t in translated]
    newends = [0]
    for data in chunks:
        newends.append(newends[-1] + len(data))
    pool = b''.join(chunks)
    final = bytearray(source)
    final[table:table + size] = struct.pack(f'<{count}I', *newends)
    newoffset = (len(final) + 15) // 16 * 16
    final.extend(b'\x00' * (newoffset - len(final)))
    final.extend(pool)
    struct.pack_into('<III', final, 20, newoffset, len(pool), third)
    out = BUILD11 / 'metadata_delta' / member
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(final)
    parsed = Metadata(out)
    assert parsed.literals == translated and parsed.types == md.types and (parsed.methods == md.methods)
    restored = bytearray(final[:len(source)])
    restored[20:32] = source[20:32]
    restored[table:table + size] = source[table:table + size]
    assert restored == source
    save_json(BUILD11 / 'metadata_verification.json', {'source_sha256': sha(source), 'output_sha256': sha(final), 'version': 39, 'literal_count': count - 1, 'changed_literal_ids': sorted(replacements), 'changed_count': len(replacements), 'original_unchanged_except_header_and_literal_index': True, 'independent_reader_passed': True, 'runtime_tested': False})
    remain = [{'index': i, 'text': t} for i, t in enumerate(md.literals) if i not in replacements and re.search('[ぁ-ヿ一-龯]', t)]
    save_json(BUILD11 / 'remaining_metadata_literals.json', remain)
    print('Metadata readback:', len(replacements), 'translations; remaining candidates', len(remain))
    for row in remain:
        text = row['text']
        if len(text) > 3 and (not re.search(_ptp_config.value('text_data_d7ad920389'), text)):
            print(row['index'], repr(text))
if __name__ == '__main__':
    main()
