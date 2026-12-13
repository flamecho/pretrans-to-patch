"""Translate native choice headings while relocating only the CSR label table."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
from build_vinculum_zh import parse, verify_flow
HEADINGS = _ptp_config.value('headings_25fa922bed')

def patch(data, name):
    rows, labels = parse(data)
    hs = struct.unpack_from('<I', data, 8)[0]
    header = bytearray(data[:hs])
    body = bytearray()
    positions = {}
    audit = []
    for i, row in enumerate(rows):
        positions[row['relative']] = len(body)
        raw = data[row['offset']:row['end']]
        if row['op'] == [4, 16]:
            assert row['text'] in HEADINGS, row['text']
            target = HEADINGS[row['text']]
            raw = b'\x04\x10' + target.encode('utf-8') + b'\x00'
            audit.append({'file': name, 'ordinal': i, 'source': row['text'], 'translation': target, 'origin': '2026-11-21 用户授权补译：原生选择栏标题，保留全部选项和跳转'})
        body.extend(raw)
    for pos in range(12, hs, 8):
        key = struct.unpack_from('<I', header, pos)[0]
        struct.pack_into('<I', header, pos + 4, positions[labels[key]])
    out = bytes(header + body)
    new, new_labels = parse(out)
    verify_flow(new)
    assert new_labels == {key: positions[value] for key, value in labels.items()} and len(rows) == len(new)
    for before, after in zip(rows, new):
        for k in ('op', 'payload', 'target', 'flag', 'name_id'):
            assert before.get(k) == after.get(k)
        assert after.get('text') == (HEADINGS[before['text']] if before['op'] == [4, 16] else before.get('text'))
    return (out, audit)
