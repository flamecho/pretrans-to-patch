"""Review and freeze Fire wording independently of later soft-line wrapping."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resume_intake import WORK, REPORT, save, progress
CONTROL = re.compile('@(?:#[0-9a-fA-F]{6}|\\d{2}|[A-Z]{2})|%[sd]')

def main():
    message_path = REPORT / 'agent_text/translation-reviewed-candidates.json'
    assert hashlib.sha256(message_path.read_bytes()).hexdigest() == '32bb7c619b3b0009db3272b974ab19549b4b9afc8462eaf36142893dd09b2ed4'
    messages = json.loads(message_path.read_text(encoding='utf-8'))
    compiled = json.loads((REPORT / 'compiled-ui-strings.json').read_text(encoding='utf-8'))
    old_by_source = defaultdict(set)
    references = []
    for label in ('Earth', 'Wind'):
        path = REPORT.parent / f'Solomon_{label}_PSP_汉化_20261206/translation-frozen.json'
        references.append({'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        for r in json.loads(path.read_text(encoding='utf-8')):
            if r['kind'] != 'message':
                old_by_source[r['source']].add(r['target_frozen'])
    direct = _ptp_config.value('direct_1eba0a3136')
    rows = []
    for r in messages:
        target = r['target_with_dynamic_tokens']
        assert '\n' not in target and '\r' not in target
        assert target.count('『莉莉』') == r['source'].count('『リリー』'), (r['index'], 'dynamic count')
        assert CONTROL.findall(r['source']) == CONTROL.findall(target), r['index']
        row = dict(r)
        row.update(target_frozen=target, provenance='Supplied machineTrans.rengong: archive declares unproofread DeepSeek machine translation. Exact/space/default-name normalization plus targeted assistant corrections; no external translation API. Not full human proofreading.')
        rows.append(row)
    overflow = []
    for i, r in enumerate(compiled):
        source = r['source']
        alternatives = old_by_source[source]
        if source in direct:
            target = direct[source]
            provenance = 'Direct title-specific supplement or reviewed terminology/slot-capacity adjustment by current assistant.'
        else:
            assert len(alternatives) == 1, (i, source, alternatives)
            target = next(iter(alternatives))
            provenance = 'Reused previously reviewed exact-source Earth/Wind public-text translation; title-specific context checked, never matched by row number.'
        assert CONTROL.findall(source) == CONTROL.findall(target), (i, 'control change')
        estimated_bytes = sum((1 if ord(c) < 128 else 2 for c in target)) + 1
        capacity = r['owned_until'] - r['address']
        if estimated_bytes > capacity:
            overflow.append((i, source, target, estimated_bytes, capacity))
        rows.append({**r, 'kind': 'compiled_ui', 'index': i, 'target_frozen': target, 'provenance': provenance, 'source_slot_bytes_including_padding': capacity, 'encoded_bytes_including_nul_estimate': estimated_bytes, 'capacity_not_yet_authorized_for_write': 'interior pointers and native consumer still need final independent verification'})
    assert not overflow, overflow
    frozen = REPORT / 'translation-frozen.json'
    serialized = json.dumps(rows, ensure_ascii=False, indent=2)
    if frozen.exists():
        assert frozen.read_text(encoding='utf-8') == serialized, 'Do not overwrite an earlier wording baseline without an explicit revision snapshot.'
    else:
        frozen.write_text(serialized, encoding='utf-8')
    required = set(''.join((r['target_frozen'] for r in rows)))
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    required.update(elf[514134:514647].decode('cp932'))
    required.update('春花月天地心夢愛物語，。…―「」ＢＧＭＱｇｙ０１ABCxyz0123,.;!?')
    required.difference_update('\r\n\t\x00')
    (REPORT / 'frozen-repertoire.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    audit = {'message_slots': len(messages), 'nonempty_messages': sum((bool(r['source']) for r in messages)), 'compiled_ui_candidates': len(compiled), 'dynamic_name_occurrences': sum((r['source'].count('『リリー』') for r in messages)), 'repertoire': len(required), 'main_glyphs': sum((ord(c) > 127 for c in required)), 'related_references': references, 'sha256': hashlib.sha256(frozen.read_bytes()).hexdigest(), 'full_human_proofread': False, 'runtime_tested': False, 'status': 'Wording-only baseline. Native UI consumer/interior-pointer/metadata coverage and layout validation remain; no patch production.', 'font_preview_approved': False}
    save('translation-freeze-audit.json', audit)
    progress(f"火之章措辞与换行分离保存：{audit['nonempty_messages']}条剧情及{len(compiled)}个编译界面候选；保留{audit['dynamic_name_occurrences']}处动态姓名。已按本章剧情统一角色名，补译人物介绍/章节标签/提示，槽长初检通过；最终字集{len(required)}字符，待原生消费者与排版验证。未制作正式补丁。")
    print(json.dumps(audit, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
