"""Persist preview-stage findings and preserve accepted/baseline outputs."""
from __future__ import annotations
import _ptp_source_config_b7539fcd08 as _ptp_config
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
from pathlib import Path
WORK = Path(_ptp_config.value('input_28cdde75a0'))
REPORT = Path(_ptp_config.value('input_d1f19a1225'))
SHARED = Path(_ptp_config.value('input_4f5d7e7cda'))

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf-8'))
    verified = json.loads((REPORT / 'source-verification.json').read_text('utf-8'))
    preview_manifest_path = REPORT / 'font-preview-manifest-r2-bold700.json'
    previews = json.loads(preview_manifest_path.read_text('utf-8'))
    source = json.loads(gzip.decompress((WORK / 'source_messages.json.gz').read_bytes()))
    baseline = json.loads(gzip.decompress((WORK / 'baseline_messages.json.gz').read_bytes()))
    issues = []
    emphasis_rows = []
    for a, b in zip(source, baseline, strict=True):
        if a['opcode'] != 16:
            continue
        if '�' in b['text']:
            issues.append({'type': 'baseline_translation_corruption', 'file': a['file'], 'ordinal': a['ordinal'], 'japanese': a['text'], 'baseline': b['text'], 'status': 'pending_source_based_translation_correction_before_wrap_freeze'})
        if '#' in a['text'] and '#' not in b['text']:
            emphasis_rows.append({'file': a['file'], 'ordinal': a['ordinal'], 'japanese': a['text'], 'baseline': b['text'], 'status': 'pending_native_emphasis_consumer_and_translation_span_review'})
    save(REPORT / 'translation-and-control-issues.json', {'translation_corruption': issues, 'source_emphasis_delimiters': 92, 'baseline_emphasis_delimiters': 0, 'emphasis_rows': emphasis_rows, 'note': 'These repairs precede the layout-only wording freeze. No text was changed at preview stage.'})
    patch = Path(intake['baseline']['path'])
    with patch.open('rb') as stream:
        current_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    assert current_hash == intake['baseline']['sha256'] and patch.stat().st_size == intake['baseline']['bytes']
    timestamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    state = {'status': 'WAITING_FOR_USER_FONT_PREVIEW_APPROVAL', 'recorded_at': timestamp, 'workspace': str(WORK), 'report': str(REPORT), 'existing_patch_retained': intake['baseline'], 'new_patch_created': False, 'full_font_bake_performed': False, 'preview_resource_count': 4, 'sample_characters': previews['sample'], 'active_preview_manifest': str(preview_manifest_path), 'font_preview_approved': False, 'latest_user_request': '正文加粗', 'dialogue_weight': 700, 'dialogue_geometry_preserved': True, 'source_scripts': intake['scripts'], 'visible_message_count': intake['message_statistics']['opcode_10'], 'translation_corruption_count': len(issues), 'emphasis_pages_pending_review': len(emphasis_rows), 'font_provenance': str(SHARED / 'font-provenance.json'), 'source_and_patch_modified': False, 'runtime_tested': False, 'next': ['Obtain approval for actual ten-character DDS previews', 'Trace all native UI/font consumers and full width/row capacity', 'Review donor matches and source-based text/control repairs', 'Freeze wording; change soft wraps only, preserving dynamic controls and page boundaries', 'Bake full fonts with approved sample identity; rebuild versioned patch and read back ZIP']}
    save(REPORT / 'task-state.json', state)
    metadata = json.loads((SHARED / 'font-provenance.json').read_text('utf-8'))
    (REPORT / 'font-provenance.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lines = ['# 数乱digit for Nintendo Switch：补译、字体与排版阶段报告', '', '当前状态：**已完成原版与旧补丁核验、四套原生字库十字对比；按用户最新要求将正文改为Bold700并完成r2预览，等待用户确认。未制作新补丁。**', '', '## 当前输入与旧资料的差异', '', f"- 当前原始输入：`{intake['source']['path']}`，{intake['source']['bytes']:,} 字节，SHA-256 `{intake['source']['sha256']}`。用户给定无扩展名目录不存在，实际同名输入为这个 XCI。", f"- Title ID `{verified['title_id']}`，版本内部号 `{verified['version']}`；Build ID `{verified['main_nso']['build_id'].upper()}`。", f"- 当前 Program NCA 全体与 CNMT SHA-256 匹配：`{verified['program']['sha256']}`。所用 358 个 RomFS 资源及上层 IVFC 哈希链通过，核验 {verified['verified_ivfc_data_blocks']:,} 个数据块。", f"- 已枚举当前 RomFS {verified['romfs_files']:,} 文件；355 个 SCD/LZS 脚本的实际命令边界闭合。35,372 条显示消息、445 条语音登记消息，与旧报告的历史副本计数分开记录。", f'- 当前补丁：`{patch}`，{patch.stat().st_size:,} 字节，368 个 ZIP 成员，CRC 和重复路径检查通过；SHA-256 `{current_hash}`。旧报告中的 v0.1.8 ZIP 并非本轮输入，不作为当前身份。', _ptp_config.value('text_data_72b948861e'), '', '## 原版字体与拟用字体', '', '原版字库没有可核实的商业字体家族元数据；以下只根据当前原图描述风格，不宣称找到了原厂字体名。', '', '| 资源 | 原版实际风格 | 候选 | 保留/校准 |', '|---|---|---|---|', _ptp_config.value('text_data_c863812273'), '| KERNING_ENTRY.BIN / FONT_ENTRY.DDS | 楷书笔意，白字红边 | 霞鹜文楷 Regular 400 | 88×88 存储格、44×44 映射字格；候选 em71，共同基线69.5，红色外描边半径3存储像素 |', '| KERNING_NAME.BIN / FONT_NAME.DDS | 较粗宋/明体白色遮罩 | 思源宋体 Heavy 900 | 88×88存储格、44×44映射字格；候选em67，共同基线67.5；不加外描边 |', '| KERNING_NAME_W.BIN / FONT_NAME_W.DDS | 同类宋/明体的扩张白色遮罩 | 思源宋体 Heavy 900 | 与普通名札共用em/基线，白色扩张半径4存储像素 |', '', '- 这些是字库存储与候选栅格参数；实际屏幕请求字号、缩放、字距、W图层用途及字体消费者还需继续追踪，不能将映射字格直接称为实机字号。', '- 初查曾将ENTRY同归为宋体候选；回读原始图形后确认其楷书笔意明显，最终预览改用楷体。未制作那一版全字库或补丁。', _ptp_config.value('text_data_f056c0ec97'), _ptp_config.value('text_data_4aece57923'), '- 已用独立BC3解码器交叉核对候选字块，并逐字保存映射记录、UV、像素和压缩字块摘要。预览是CPU合成，未启动游戏/模拟器。', _ptp_config.value('text_data_66a2ea6520'), _ptp_config.value('text_data_bbd0c6b799'), '', '## 字体来源与授权', '', f'- 字体保存在 `{SHARED}`；已联网查询官方仓库/发行元数据，复用此前下载的官方缓存，本轮未伪称重新下载。', '- 思源宋体：Adobe Fonts source-han-serif，固定版本2.003R；四个缓存字重的字节数和Git blob SHA-1均与该官方tag一致。', '- 霞鹜文楷：lxgw/LxgwWenKai，固定版本v1.530；Regular/Medium缓存文件与官方发行资产SHA-256及字节数一致。', '- 两者均保留SIL OFL 1.1许可、原始来源信息和文件哈希；详见 `font-provenance.json` 及共享字体目录。', '', '## 译库与待修问题', '', _ptp_config.value('text_data_aa1f439e07'), '- 规范化匹配35,369条唯一候选、3条没有候选；候选匹配不等于语义通过。本轮没有把译库整批重套入补丁。', '- 已发现两条旧译文含U+FFFD，逐项保留源文与旧译文，待结合语境修正并记录补译来源。', '- 源显示消息含92个#强调分隔符，而旧补丁该分隔符为0。已登记相关消息，下一阶段按原生消费者和中文语义范围核对恢复，不把它当作可随意删改的排版标记。', '- 姓名初始化、系统/菜单/提示的主程序字符串及所有实际字库消费者仍待继续核查；图片文字按用户要求排除。', '', '## 换行约束与下一阶段', '', _ptp_config.value('text_data_9519bf93ed'), _ptp_config.value('text_data_d0b2f6f114'), '旧版866/1058宽度及统一减三个全角字来自历史截图估算，本轮不直接宣称它们是精确原生最大宽度。', '', _ptp_config.value('text_data_8249687ec6'), '', '证据：source-baseline-intake.json、source-verification.json、font-preview-manifest-r2-bold700.json（当前候选）、font-preview-manifest.json（上一版）、translation-and-control-issues.json、font-provenance.json、task-state.json，以及previews/中的四套1:1/逻辑字格对比和正文r2三行对比及2×放大图。', '']
    (REPORT / '阶段报告_字体预览待确认.md').write_text('\n'.join(lines), encoding='utf-8')
    progress = f"\n- {timestamp}{_ptp_config.value('text_data_e0c31587c7')}{len(emphasis_rows)}页强调标记问题。未制作新补丁、未改写原版或旧成品。报告：{REPORT / '阶段报告_字体预览待确认.md'}。"
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_77645629b3'))):
        with path.open('a', encoding='utf-8') as out:
            out.write(progress + '\n')
    print(json.dumps({'status': state['status'], 'baseline_sha256_unchanged': current_hash, 'source_verified_resources': verified['verified_resource_count'], 'emphasis_pages': len(emphasis_rows), 'report': str(REPORT / '阶段报告_字体预览待确认.md')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
