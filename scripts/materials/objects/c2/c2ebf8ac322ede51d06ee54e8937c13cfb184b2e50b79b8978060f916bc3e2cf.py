import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_44d03dbf84'))
from wrap_common import *
from digit_scd import decompress_lzs, parse_container, iter_commands, parse_message
import gzip
import zipfile
import collections
import re
CLOSERS = '」』）】》〉〕”’'

def cut_kind(left, right):
    l = left.rstrip(CLOSERS + '#$@~^')
    if not l:
        return 'internal'
    if l[-1] in '。！？!?':
        return 'sentence'
    if l[-1] in '，,':
        return 'comma'
    if l[-1] in '；：、;:':
        return 'other_punctuation'
    if l[-1] in '…—―' or right.lstrip('#$@~^')[0:1] in ('…', '—', '―'):
        return 'ellipsis_dash'
    return 'internal'

def main():
    assert sha(BASELINE.read_bytes()) == BASELINE_SHA
    known = json.loads(gzip.decompress((PRIOR_WORK / 'wrapped-reviewed-messages.json.gz').read_bytes()))
    known_map = {}
    counts = collections.Counter()
    records = []
    cuts = []
    special = []
    for r in known:
        known_map.setdefault(r['file'], []).append(r)
    with zipfile.ZipFile(BASELINE) as z:
        assert z.testzip() is None
        for name in sorted((n for n in z.namelist() if '/romfs/Data/SCD/' in n and n.endswith('.lzs'))):
            file = name.rsplit('/', 1)[1]
            data = decompress_lzs(z.read(name))
            _, off, size = parse_container(data)
            current = known_map[file]
            cursor = 0
            for a, b, op, payload in iter_commands(data[off:off + size]):
                if op != 16:
                    continue
                m = parse_message(payload)
                text = m['text'].decode('utf8').rstrip('\x00')
                speaker = m['name'].decode('utf8').rstrip('\x00')
                prior = current[cursor]
                cursor += 1
                assert prior['wrapped'] == text and prior['name_frozen'] == speaker
                flat = text.replace('\\', '')
                assert flat == prior['frozen']
                r = {'ordinal': prior['ordinal'], 'file': file, 'message_index': cursor - 1, 'offset': a, 'mode': prior['mode'], 'name': speaker, 'baseline': text, 'frozen': flat, 'source': prior['text']}
                records.append(r)
                counts['pages'] += 1
                counts['over15'] += len(flat.replace('#', '')) > 15
                position = 0
                lines = text.split('\\')
                for left, right in zip(lines, lines[1:]):
                    position += len(left)
                    kind = cut_kind(left, right)
                    counts['cut_' + kind] += 1
                    row = {**r, 'cut': position, 'kind': kind, 'left': left, 'right': right, 'lines': lines}
                    cuts.append(row)
                    if kind == 'ellipsis_dash':
                        special.append(row)
                counts['rows_' + str(len(lines))] += 1
    payload = gzip.compress(json.dumps(records, ensure_ascii=False, separators=(',', ':')).encode('utf8'), mtime=0)
    (WORK / 'baseline-pages.json.gz').write_bytes(payload)
    save(REPORT / 'baseline-wrap-census.json', {'baseline': str(BASELINE), 'sha256': BASELINE_SHA, 'counts': dict(counts), 'runtime_tested': False})
    save(REPORT / 'baseline-internal-breaks.json', [r for r in cuts if r['kind'] == 'internal'])
    save(REPORT / 'baseline-special-breaks.json', special)
    for group, selected in (('internal', [r for r in cuts if r['kind'] == 'internal']), ('special', special)):
        (WORK / (group + '-breaks-review.txt')).write_text('\n'.join((f"{r['ordinal']} {r['file']} [{r['cut']}] " + ' / '.join(r['lines']) for r in selected)), encoding='utf8')
    save(REPORT / 'task-state.json', {'status': 'WRAP_ONLY_REVIEW_IN_PROGRESS', 'recorded_at': now(), 'baseline': str(BASELINE), 'latest_user_rules': 'Over15 evaluate; sentence/comma then other punctuation; phrase only if width-forced, no balancing; contextual ellipsis/dash; flattened text and all control positions unchanged.', 'fonts_and_non_script_payload_frozen': True, 'runtime_tested': False})
    progress(f"以已安装v1.1.0正式ZIP为唯一文字基线，35,372页逐条核对通过；原有句中断点{counts['cut_internal']}处、省略号/破折号相关断点{counts['cut_ellipsis_dash']}处，开始按最新标点优先规则复核。")
    print(json.dumps(dict(counts), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
