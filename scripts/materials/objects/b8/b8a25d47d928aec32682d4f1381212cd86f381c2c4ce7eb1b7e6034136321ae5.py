"""Extract all shipped translated text maps and their native print commands."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
from pathlib import Path
import json
import re
import zipfile
import UnityPy
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_0d860cfce4')
PREFIX = 'atmosphere/contents/0100B1C01E09C000/romfs/'

def main():
    with zipfile.ZipFile(WORK / 'repair_v0.7.0.zip') as z:
        name = next((n for n in z.namelist() if 'naninovel-scripts_' in n))
        blob = z.read(name)
    pages = []
    command_types = Counter()
    examples = {}
    actual_pages = []
    multipart_examples = []
    for obj in UnityPy.load(blob).objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        t = obj.read_typetree()
        texts = t['textMap']['idToText']
        mapping = dict(zip(texts['keys'], texts['values']))
        for key, text in mapping.items():
            pages.append({'script': t['m_Name'], 'key': key, 'text': text, 'visible_characters': len(re.sub('<[^>]*>', '', text))})
        for ref in t['references']['RefIds']:
            cls = ref['type']['class']
            command_types[cls] += 1
            if cls == 'PrintText':
                data = ref['data']
                parts = data['Text']['value']['parts']
                expressions = []
                if parts:
                    text = ''.join((mapping[p['id']] if p.get('id') else p.get('text', '') for p in parts))
                else:
                    fragments = []
                    for part in data['Text']['raw']['parts']:
                        if part.get('expression'):
                            expressions.append(part['expression'])
                            fragments.append('{' + part['expression'] + '}')
                        else:
                            fragments.append(mapping[part['id']] if part.get('id') else part.get('text', ''))
                    text = ''.join(fragments)
                actual_pages.append({'script': t['m_Name'], 'rid': ref['rid'], 'text': text, 'expressions': expressions, 'command': data})
                if len(parts) > 1 and len(multipart_examples) < 3:
                    multipart_examples.append(data['Text'])
            if ('Print' in cls or 'Text' in cls or 'Printer' in cls) and cls not in examples:
                examples[cls] = ref
    result = {'pages': pages, 'actual_pages': actual_pages, 'command_types': dict(command_types), 'examples': examples}
    (WORK / 'requested_text_pages.json').write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
    print('TEXT MAP ENTRIES', len(pages), 'TYPES', dict(command_types))
    print('LONGEST', json.dumps(sorted(pages, key=lambda p: p['visible_characters'], reverse=True)[:8], ensure_ascii=False, indent=2))
    print('PRINT EXAMPLES', json.dumps(examples, ensure_ascii=False, indent=2))
    print('LONGEST COMPLETE PRINTS', json.dumps(sorted(actual_pages, key=lambda p: len(re.sub('<[^>]*>', '', p['text'])), reverse=True)[:3], ensure_ascii=False, indent=2))
    print('MULTIPART', json.dumps(multipart_examples, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
