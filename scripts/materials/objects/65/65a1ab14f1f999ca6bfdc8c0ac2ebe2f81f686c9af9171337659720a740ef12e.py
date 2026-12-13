"""Record release acceptance without changing or replacing the frozen ZIP."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import sys, json, hashlib, zipfile, struct
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone, timedelta
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(W))
import build_release as r
import build_revision as b
from cpk import CPK
from bws_repair_stcm import literals

def main():
    proof = json.loads((r.REPORT / '独立回读验收.json').read_text(encoding='utf-8'))
    generic = json.loads((r.REPORT / 'Switch_ZIP校验.txt').read_text(encoding='utf-8-sig'))
    native = json.loads((r.REPORT / '设置表原生CPU取值验证.json').read_text(encoding='utf-8'))
    assert proof['status'] == 'PASS_WITH_KNOWN_LIMITATIONS'
    assert generic['status'] == native['status'] == 'PASS'
    digest = hashlib.sha256(r.OUT.read_bytes()).hexdigest()
    assert digest == proof['archive_sha256'] == 'e5e505d0d56317a348dab1fc5d94f1d7fbfb1e4479c62a9d84ed9886bb8a7420'
    inventory = json.loads((W / 'dialogue_inventory.json').read_text(encoding='utf-8'))
    selectors = {(x['member'], x['off']) for x in inventory}
    extras = []
    old = CPK(str(W / 'baseline/DATA.cpk'))
    system = CPK(str(W / 'baseline/SYSTEM.cpk'))
    try:
        for e in old.entries:
            member = e['name']
            if not member.upper().startswith(('SCRIPT/', 'SCRIPT_FD/')):
                continue
            if Path(member).name in b.REWRITE_EXCLUDED_SCRIPT_BASENAMES:
                continue
            if Path(member).name == '1100.DAT' and member != b.VISIBLE_FD_UNLOCK_SCRIPT:
                continue
            raw = old.raw(e)
            if not raw.startswith(b'STCM2L'):
                continue
            for x in literals(raw):
                if x['op'] != 1210 or x['text'] in ('＠', '<pb>'):
                    continue
                if (member, x['start']) not in selectors:
                    extras.append(dict(member=member, offset=x['start'], text=x['text'], id=struct.unpack_from('<I', raw, x['start'] + 32)[0], retained_baseline=True))
        font = b.read_uf(system.raw(next((e for e in system.entries if e['name'].endswith('msgfont.ffu')))))
        plan = json.loads((W / 'wrap_plan.json').read_text(encoding='utf-8'))
        r.preview(font, plan)
    finally:
        old.f.close()
        system.f.close()
    assert len(extras) == proof['metrics']['localized_text_records_measured'] - 49366, extras
    r.save(r.REPORT / '规划与回读计数差异.json', dict(planning_chinese_records=49366, independently_measured_records=proof['metrics']['localized_text_records_measured'], additional_unchanged_text_literals=extras, explanation='规划清单使用原提取器TEXT筛选；成品回读按0x4BA命令遍历全部可解码literal，额外覆盖5项基线短字串。它们均未改写。'))
    artifact = dict(path=str(r.OUT), bytes=r.OUT.stat().st_size, sha256=digest, runtime_tested=False, verification=proof['status'], switch_zip_verification='PASS', native_settings_cpu_verification='PASS', actual_changed_dialogue=proof['metrics']['changed_dialogue'], actual_changed_glossary=proof['metrics']['changed_glossary'], report_directory=str(r.REPORT), known_limitations=proof['limitations'])
    r.save(r.REPORT / '交付文件.json', artifact)
    notes = f"BLACK WOLVES SAGA -Weiβ und Schwarz- v1.0.3 软换行修订验收说明\n\n补丁：{r.OUT.name}\n大小：{r.OUT.stat().st_size:,} 字节\nSHA-256：{digest}\n标题ID：{b.TARGET_ID}{_ptp_config.value('text_data_4deb2fb161')}{b.TARGET_ID}{_ptp_config.value('text_data_f8b1c35a98')}{r.REPORT}\n"
    sidecar = r.OUT.with_name(r.OUT.stem + '_验收说明.txt')
    sidecar.write_text(notes, encoding='utf-8-sig')
    r.OUT.with_suffix('.zip.sha256').write_text(digest + '  ' + r.OUT.name + '\n', encoding='utf-8')
    (r.REPORT / '最终验收说明.txt').write_text(notes, encoding='utf-8-sig')
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
    log = f"\n- {stamp} BWS v1.0.3软换行修订已交付：{r.OUT}。{r.OUT.stat().st_size:,}字节，SHA256 {digest}{_ptp_config.value('text_data_f8ac7ccd15')}{r.REPORT}；旧版与输入/工具/证据保留。\n"
    for target in (W.parent / '进度.md', Path(_ptp_config.value('input_b0330b3210'))):
        with target.open('a', encoding='utf-8') as f:
            f.write(log)
    print(json.dumps(dict(**artifact, acceptance_notes=str(sidecar), extra_literals=extras), ensure_ascii=False))
if __name__ == '__main__':
    main()
