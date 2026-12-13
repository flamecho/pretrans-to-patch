from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK)]
import UnityPy
import lz4.block
from native_evidence import Metadata
SOURCE = WORK / 'update/Data/Managed/Metadata/global-metadata.dat'
OUT = WORK / 'metadata_ui_supplement.jsonl'
TEXT_ZH = _ptp_config.value('text_zh_6d44854046')

def main() -> None:
    raw = SOURCE.read_bytes()
    metadata = Metadata(SOURCE)
    text_to_indexes: dict[str, list[int]] = {}
    for index, text in enumerate(metadata.literals):
        text_to_indexes.setdefault(text, []).append(index)
    missing = sorted(set(TEXT_ZH) - set(text_to_indexes))
    if missing:
        raise ValueError(f'Source strings missing from this build: {missing}')
    rows = []
    for source, translation in TEXT_ZH.items():
        for literal_index in text_to_indexes[source]:
            rows.append({'category': 'il2cpp_visible_ui_literal', 'member': 'Data/Managed/Metadata/global-metadata.dat', 'source_sha256': hashlib.sha256(raw).hexdigest(), 'selector': {'string_literal_index': literal_index}, 'source_text': source, 'translation': translation, 'provenance': 'direct translation from the in-game UI literal inventory'})
    with OUT.open('w', encoding='utf-8', newline='\n') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    report = {'schema': 'pretrans-ui-literal-supplement-v1', 'source_sha256': hashlib.sha256(raw).hexdigest(), 'translated_source_strings': len(TEXT_ZH), 'native_literal_rows': len(rows), 'output': str(OUT), 'unmapped_short_japanese_literals': len([text for text in metadata.literals if len(text) < 200 and any(('\u3040' <= c <= '鿿' for c in text)) and (text not in TEXT_ZH)])}
    (WORK / 'metadata_ui_supplement_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
