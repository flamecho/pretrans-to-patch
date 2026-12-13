"""Publish both statically verified font-only releases without overwriting r3."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime
import json, shutil, zipfile
from common import *

def main():
    configs = [config(key) for key in KEYS]
    for c in configs:
        check = read(c['work'] / 'release_verification.json')
        p = read(c['work'] / 'candidate_package.json')
        assert check['status'] == 'PASS' and file_sha(c['package']) == p['sha256']
        assert file_sha(c['baseline']) == c['baseline_sha256'] and (not c['formal'].exists())
    durable = Path(_ptp_config.value('input_f55ad089ac'))
    assert not durable.exists()
    durable.mkdir()
    for c in configs:
        check = read(c['work'] / 'release_verification.json')
        p = read(c['work'] / 'candidate_package.json')
        pre = read(c['work'] / 'preflight.json')
        pending = c['formal'].with_suffix('.zip.partial')
        assert not pending.exists()
        shutil.copyfile(c['package'], pending)
        assert file_sha(pending) == p['sha256']
        pending.rename(c['formal'])
        assert file_sha(c['formal']) == p['sha256']
        with zipfile.ZipFile(c['formal']) as z:
            instructions = z.read('使用说明.txt')
            manifest = z.read('manifest.json')
        stamp = datetime.now(TZ).isoformat(timespec='seconds')
        prior_risk = _ptp_config.value('text_data_d3886db40e') if c['key'] == 'adoration' else '《魔性》保留9/9/10字姓名压力基准，换字前后均无超宽。'
        text = f"# 《魔界王子 {c['label']}の口づけ》v1.1.1 宋体A修订报告\n\n交付时间：{stamp}。字体修改已完成静态核验；未启动游戏、Eden或实机，`runtime_tested:false`。实际运行表现待用户验收。\n\n## 成品\n\n- 正式补丁：`{c['formal']}`\n- 大小：{p['bytes']:,}字节；SHA256：`{p['sha256']}`。\n- 日文游戏1.0.0；Title ID `{c['title_id']}`。\n- Build ID `{c['build_id']}`。\n- 基准：用户已验收v1.1.0 r3；原ZIP SHA256 `{c['baseline_sha256']}{_ptp_config.value('text_data_afc380bd3b')}{SERIF_SHA}`。修改子集内部族名Makai Serif SC，保留8480字符映射，覆盖本作所需{pre['required_count']}{_ptp_config.value('text_data_3823749178')}{check['all_scripts_byte_identical']}{_ptp_config.value('text_data_be4ec984ed')}{prior_risk}\n\n按原验收基准，封包宋体最大行宽{check['max_width_at_accepted_name_stress']:.3f}/800，选项最大宽{check['max_choice_width']:.3f}/660。宋体保守三行高度{pre['serif_conservative_height']:.4f}{_ptp_config.value('text_data_6f1ae5bf29')}"
        report = c['output'] / '宋体修订完成报告_v1.1.1.md'
        report.write_text(text, 'utf8')
        note = c['output'] / '安装说明_v1.1.1_宋体A.txt'
        note.write_bytes(instructions)
        listing = c['output'] / '补丁清单_v1.1.1_宋体A.json'
        listing.write_bytes(manifest)
        for src, suffix in [(report, '_完成报告.md'), (note, '_安装说明.txt'), (listing, '_文件清单.json')]:
            target = FORMAL / (c['formal'].stem + suffix)
            assert not target.exists()
            shutil.copyfile(src, target)
        audit = durable / c['key']
        audit.mkdir()
        for f in c['work'].glob('*.json'):
            shutil.copyfile(f, audit / f.name)
        for f in [report, c['output'] / '字体核对_宋体A_v1.1.1.png', c['output'] / '成品宋体静态抽查_v1.1.1.png']:
            shutil.copyfile(f, audit / f.name)
        receipt = dict(status='DELIVERED_STATIC_VERIFIED', patch=str(c['formal']), sha256=p['sha256'], bytes=p['bytes'], baseline_patch=str(c['baseline']), baseline_sha256=c['baseline_sha256'], old_release_unchanged=True, report=str(report), durable_audit=str(audit), runtime_tested=False, delivered_at=stamp)
        save(c['output'] / '交付核验_v1.1.1_宋体A.json', receipt)
        save(audit / '交付核验_v1.1.1_宋体A.json', receipt)
        save(c['work'] / 'project_state.json', dict(phase='delivered_awaiting_eden_install', title_id=c['title_id'], patch=str(c['formal']), sha256=p['sha256'], runtime_tested=False))
        progress(f"《{c['label']}》v1.1.1已交付指定NS目录，复制后SHA256一致；旧v1.1.0 r3保留，准备备份旧Eden模组后安装。")
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
    scripts = durable / '制作脚本'
    scripts.mkdir()
    for f in W.glob('*.py'):
        shutil.copyfile(f, scripts / f.name)
    save(W / 'durable_audit.json', dict(path=str(durable)))
if __name__ == '__main__':
    main()
