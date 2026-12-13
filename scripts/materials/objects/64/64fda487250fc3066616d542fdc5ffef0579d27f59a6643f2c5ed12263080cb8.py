"""Incremental word-safe reflow against actual v1.1.0 package literals."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from job import *
import plan_layout as old_layout
import jieba
from functools import lru_cache
wrap = load_file('shinobi_wrap_fixed_planner', Path(_ptp_config.value('input_d816b90d0b')))
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
TOKEN = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|.', re.S)
EXTRA_TERMS = _ptp_config.value('text_data_83ae650040').split()
EXTRA_TERMS += '学习会 雾姬 所不知道 有声音的方向 没问题 并不 有用处 这条路上 一个学生'.split()
TERMS = set(old_layout.TERMS) | set(EXTRA_TERMS)
for mapping in (L.NAME_TERMS, L.CHARACTER_NAMES, L.SHORT_NAMES, L.GLOSSARY_TERMS):
    TERMS.update((value for value in mapping.values() if len(value) >= 2))
for surname in ('猿飞', '雾隐', '由利', '穴山', '服部', '宇喜多', '真田', '丰臣', '藤原', '片桐'):
    for suffix in ('同学', '前辈', '老师', '先生', '大人', '君', '家', '公'):
        TERMS.add(surname + suffix)
for name in set(L.SHORT_NAMES.values()) | {'我来也', '片桐', '小枫'}:
    for suffix in ('同学', '前辈', '老师', '先生', '大人', '君', '小姐'):
        TERMS.add(name + suffix)
for term in TERMS:
    jieba.add_word(term, 10000000)
TERM_RE = re.compile('|'.join((re.escape(term) for term in sorted(TERMS, key=lambda x: (-len(x), x)) if len(term) >= 2)))
DEPENDENT_END = set('把被和与及将其第的地得在为而或且但才又只就也都仍很更还便让给从向对跟替能要会想愿不比最这那哪每')
DEPENDENT_START = set('的地得了着过们性化者些')

def lexical(raw):
    return MACRO.sub('', raw).replace('\t', '')

def coordinates(text):
    tokens = TOKEN.findall(text)
    positions = [0]
    for token in tokens:
        positions.append(positions[-1] + len(lexical(token)))
    return (tokens, positions, lexical(text))

def banned_spans(clean):
    spans = [m.span() for m in TERM_RE.finditer(clean)]
    position = 0
    for word in jieba.cut(clean, HMM=False):
        if len(word) >= 2 and (not any((c in '，。！？；：、…—「」（）“”' for c in word))):
            spans.append((position, position + len(word)))
        position += len(word)
    return spans

def risks(lines):
    text = ''.join(lines)
    clean = lexical(text)
    spans = banned_spans(clean)
    result = []
    offset = 0
    for left, right in zip(lines, lines[1:]):
        offset += len(lexical(left))
        a, b = (lexical(left), lexical(right))
        reasons = []
        for lo, hi in spans:
            if lo < offset < hi:
                reasons.append('word:' + clean[lo:hi])
        punctuation_cut = a and a[-1] in old_layout.PRIMARY | old_layout.SECONDARY
        if a and b and (not punctuation_cut) and (a[-1] in DEPENDENT_END):
            reasons.append('dependent-left:' + a[-1])
        if a and b and (not punctuation_cut) and (b[0] in DEPENDENT_START):
            reasons.append('dependent-right:' + b[0])
        if reasons:
            result.append({'offset': offset, 'left': a[-12:], 'right': b[:12], 'reasons': sorted(set(reasons))})
    return result

@lru_cache(maxsize=20000)
def improve(text, old_lines):
    if text == '「对两个人来说重要……想记住的事情……。……完全想不出来」':
        reviewed = ['「对两个人来说重要……', '想记住的事情……。……完全想不出来」']
        return (reviewed, [max(old_layout.extent(old_layout.ATOMS.findall(s)), old_layout.extent(old_layout.ATOMS.findall(s), True)) for s in reviewed])
    tokens, positions, clean = coordinates(text)
    spans = banned_spans(clean)
    words, pos = (set(), 0)
    for word in jieba.cut(clean, HMM=False):
        pos += len(word)
        words.add(pos)
    raw_to_clean = {0: 0}
    raw_pos = 0
    for token, position in zip(tokens, positions[1:]):
        raw_pos += len(token)
        raw_to_clean[raw_pos] = position

    def boundary(left, right):
        at = raw_to_clean[len(left)]
        a, b = (lexical(left), lexical(right))
        if not a or not b:
            return None
        ca, cb = (a[-1], b[0])
        if cb in old_layout.FORBID_START or ca in old_layout.FORBID_END:
            return None
        if any((lo < at < hi for lo, hi in spans)):
            return None
        if ca == cb and ca in '…‥—―ー～〜':
            return None
        if ca.isascii() and ca.isalnum() and cb.isascii() and cb.isalnum():
            return None
        if ca in old_layout.PRIMARY:
            return (0, 0, 0)
        if ca in old_layout.SECONDARY:
            return (0, 1, 0)
        if ca in '」』）”’》】' and len(a) > 1 and (a[-2] in old_layout.PRIMARY):
            return (0, 0, 0)
        if ca in '…‥—―':
            old_ends, p = (set(), 0)
            for row in old_lines[:-1]:
                p += len(row)
                old_ends.add(p)
            return (0, 2, 0) if len(left) in old_ends else None
        if at not in words or ca in DEPENDENT_END | set('没所于条个有去') or cb in DEPENDENT_START | set('呢吗吧啊呀哟呐哇哦嘛啦'):
            return None
        return (1, 0, 0)

    def measure(value):
        atoms = old_layout.ATOMS.findall(value)
        return max(old_layout.extent(atoms), old_layout.extent(atoms, True))

    def span_valid(value, row):
        visible = lexical(value).strip('「」『』（）“”‘’ \t\u3000')
        total = len(clean.strip('「」『』（）“”‘’ \t\u3000'))
        return len(visible) >= max(6, math.ceil(total * (0.23 if len(old_lines) == 2 else 0.13)))
    for count in range(len(old_lines), 4):
        baseline = list(old_lines) if count == len(old_lines) else list(old_lines[:-1]) + [old_lines[-1][:-1], old_lines[-1][-1:]]
        if len(baseline) != count:
            continue
        planned = wrap.plan_wrap(baseline, baseline, tokens, measure, boundary, old_layout.WIDTH, span_valid=span_valid, tie_break='preserve')
        if planned:
            return (list(planned.lines), list(planned.widths))
    return None

def main():
    manifest, blobs = load_baseline()
    record('基线v1.1.0 SHA-256及四个运行时载荷已核对；开始从实际包内DAT回读文本并迁移稳定字段定位。新建隔离工作目录，字体与IPS保持原补丁字节。')
    baseline_targets = json.loads((BASE / 'build/script_targets.json').read_text('utf-8'))
    field_maps, script_sources, residue = ({}, {}, [])
    source_dir = TASK / 'baseline_cpks'
    source_dir.mkdir(exist_ok=True)
    counts = Counter()
    for carrier, blob in blobs.items():
        path = source_dir / carrier
        if path.exists():
            assert path.read_bytes() == blob
        else:
            path.write_bytes(blob)
        archive = MemoryCpk(blob)
        for entry in archive.entries:
            if not entry['name'].endswith('.DAT'):
                continue
            relative = Path(carrier).stem + '/' + entry['name']
            original = (BASE / 'source' / relative).read_bytes()
            actual = archive.raw(entry)
            targets = {int(k): v for k, v in baseline_targets[relative].items()}
            typed.verify(original, actual, targets)
            shift = shift_for(original, targets)
            field_maps[relative] = {str(field): shift(field) for field in targets}
            script_sources[relative] = actual
            for field, value in targets.items():
                assert text_at(actual, shift(field)) == value
                if re.search('[ぁ-ゖァ-ヺｦ-ﾟ]', MACRO.sub('', value)):
                    residue.append({'file': relative, 'source_field': field, 'text': value})
            counts['dat'] += 1
            if counts['dat'] % 65 == 0:
                record(f"原补丁实际回读已核对{counts['dat']}/442个DAT，旧记录与包内字段逐项对应；已选显示文本假名残留{len(residue)}项。")
    save('field_maps.json', field_maps)
    save('selected_display_kana_residue.json', residue)
    assert not residue
    output, reviews, pending = ([], [], [])
    targets_out = defaultdict(dict)
    frozen = (BASE / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    layout = (BASE / 'layout/pages.jsonl').open(encoding='utf-8')
    for index, (frozen_line, layout_line) in enumerate(zip(frozen, layout, strict=True)):
        f, p = (json.loads(frozen_line), json.loads(layout_line))
        assert (f['file'], f['group_index']) == (p['file'], p['group_index'])
        for vi, (source_var, var) in enumerate(zip(f['variants'], p['variants'], strict=True)):
            actual_fields = [text_at(script_sources[p['file']], field_maps[p['file']][str(row['field'])]) for row in source_var['source_fields']]
            assert actual_fields == var['field_values']
            assert ''.join((value.replace('#n', '') for value in actual_fields)) == var['text']
            original_lines = list(var['lines'])
            changes = []
            for segment in var['display_segments']:
                current_lines = list(segment['lines'])
                found = risks(current_lines)
                if not found or p['kind'] != 'scenario':
                    continue
                result = improve(segment['text'], tuple(current_lines))
                selector = f"{p['file']}:{p['group_index']}:{vi}"
                if result is None:
                    pending.append({'selector': selector, 'text': segment['text'], 'lines': current_lines, 'risks': found})
                    continue
                new_lines, widths = result
                assert not risks(new_lines), (selector, new_lines, risks(new_lines))
                count = segment['source_field_count']
                values = [''] * (count - len(new_lines)) + new_lines if len(new_lines) <= count else new_lines[:count - 1] + ['#n'.join(new_lines[count - 1:])]
                assert ''.join(new_lines) == ''.join(current_lines) == segment['text']
                segment.update(lines=new_lines, field_values=values)
                changes.append({'before': current_lines, 'after': new_lines, 'risks': found, 'widths': widths})
            if changes:
                var['lines'] = [line for part in var['display_segments'] for line in part['lines']]
                var['field_values'] = [value for part in var['display_segments'] for value in part['field_values']]
                var['widths'] = [max(old_layout.extent(old_layout.ATOMS.findall(line)), old_layout.extent(old_layout.ATOMS.findall(line), True)) for line in var['lines']]
                assert ''.join(var['lines']) == var['text']
                assert MACRO.findall(''.join(var['lines'])) == MACRO.findall(''.join(original_lines))
                reviews.append({'selector': f"{p['file']}:{p['group_index']}:{vi}", 'text': var['text'], 'changes': changes})
                for row, old_value, new_value in zip(source_var['source_fields'], actual_fields, var['field_values'], strict=True):
                    if old_value != new_value:
                        field = field_maps[p['file']][str(row['field'])]
                        prior = targets_out[p['file']].setdefault(str(field), new_value)
                        assert prior == new_value
            counts['variants'] += 1
        output.append(p)
        if index and index % 15000 == 0:
            record(f'软换行增量复查{index}组：已修复{len(reviews)}个分支的拆词或紧密关联断点，待逐句处理{len(pending)}项；正文去换行后保持原补丁内容。')
    with (TASK / 'planned_pages.jsonl').open('w', encoding='utf-8') as handle:
        for page in output:
            handle.write(json.dumps(page, ensure_ascii=False) + '\n')
    save('script_targets.json', dict(targets_out))
    save('layout_changes.json', reviews)
    save('pending_layout.json', pending)
    save('planner_summary.json', {'baseline': str(BASELINE), 'baseline_sha256': BASELINE_SHA, 'dat': counts['dat'], 'variants': counts['variants'], 'changed_variants': len(reviews), 'changed_fields': sum(map(len, targets_out.values())), 'changed_files': len(targets_out), 'pending': len(pending), 'kana_residue_in_selected_scripts': residue, 'existing_direct_supplement_occurrences': 5014, 'new_supplement_candidates': 0, 'font_changes': 0, 'ips_changes': 0, 'wording_changes': 0, 'layout_width_candidate_retained': 872, 'retail_clip_proven': False, 'runtime_tested': False})
    record(f'增量方案已保存：{len(reviews)}个分支、{sum(map(len, targets_out.values()))}个字段调整，待处理{len(pending)}项。下一步逐句复核例外，再构建新版本；原补丁字体及已有补译保留。')
    print(json.dumps({'changed': len(reviews), 'pending': len(pending), 'first_pending': pending[:12]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
