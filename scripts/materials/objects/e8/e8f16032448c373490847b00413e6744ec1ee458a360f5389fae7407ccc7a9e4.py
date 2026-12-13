"""Summarize missing visible surfaces and source-to-donor review risks."""
from pathlib import Path
from collections import Counter, defaultdict
import json
import re
import sys
import struct
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress

def main():
    messages = [json.loads(x) for x in (WORK / 'native-message-records.jsonl').read_text('utf8').splitlines()]
    names = Counter((row['speaker_raw'] for row in messages if row['speaker_raw']))
    candidates = [json.loads(x) for x in (REPORT / 'story-donor-candidates.jsonl').read_text('utf8').splitlines()]
    by_name = defaultdict(Counter)
    name_examples = defaultdict(list)
    risks = []
    for row in candidates:
        selector = row['native_selector']
        target = row['candidates'][0]['translation']
        source = row['source']
        speaker = selector.get('speaker_source')
        if speaker:
            prefix = re.split('[「『（(]', target, 1)[0]
            by_name[speaker][prefix] += 1
            if len(name_examples[speaker]) < 3:
                name_examples[speaker].append({'source': source, 'target': target})
        if '�' in target or re.search('[ぁ-ヿ]', target) or (not target.strip()):
            risks.append({'line': row['line'], 'selector': selector, 'source': source, 'target': target})
    visible_vm = []
    for row in json.loads((REPORT / 'full-script-vm-string-references.json').read_text('utf8')):
        text = row['text']
        if re.search('[ぁ-ヿ一-龯]', text) and (not text.lstrip().startswith('<')):
            visible_vm.append(row)
    save(REPORT / 'remaining-vm-visible-candidates.json', visible_vm)
    save(REPORT / 'speaker-donor-prefix-audit.json', [{'source': name, 'count': count, 'target_prefixes': by_name[name].most_common(), 'examples': name_examples[name]} for name, count in names.most_common()])
    save(REPORT / 'story-translation-risk-candidates.json', risks)
    save(REPORT / 'remaining-native-notices.json', [row for row in messages if row['category'] != 'story'])
    raw = (WORK / 'static-image-progress.bin').read_bytes()
    native = []
    for match in re.finditer(b'(?:[^\\x00][\\x00]|[\\x00-\\xff][\\x01-\\xff]){2,}\\x00\\x00', raw[1507328:1703936]):
        offset = 1507328 + match.start()
        if offset % 2:
            continue
        text = match.group()[:-2].decode('utf-16-le', errors='replace')
        if not re.search('[ぁ-ヿ一-龯]', text) or '�' in text:
            continue
        if sum((c.isprintable() or c in '\n\r\t' for c in text)) < len(text) * 0.95:
            continue
        refs = []
        pos = 0
        needle = struct.pack('<I', 4194304 + offset)
        while (pos := raw.find(needle, pos, 1441792)) >= 0:
            refs.append(hex(4194304 + pos))
            pos += 1
        native.append({'address': hex(4194304 + offset), 'text': text, 'references': refs})
    save(REPORT / 'native-japanese-string-candidates.json', native)
    print('COUNTS', json.dumps({'names': len(names), 'visible_vm': len(visible_vm), 'risks': len(risks), 'native_jp': len(native)}, ensure_ascii=False))
    print('SPEAKERS', json.dumps([(n, c, by_name[n].most_common(4)) for n, c in names.most_common()], ensure_ascii=False))
    print('VM', json.dumps(visible_vm[:100], ensure_ascii=False))
    print('NATIVE', json.dumps(native[:120], ensure_ascii=False))
    progress('已固定提白预览授权，正在分类正文/名札/系统VM字符串及原生可见提示，并审查译库姓名前缀和残留日文等风险项；正式资源尚未写入原游戏。')
if __name__ == '__main__':
    main()
