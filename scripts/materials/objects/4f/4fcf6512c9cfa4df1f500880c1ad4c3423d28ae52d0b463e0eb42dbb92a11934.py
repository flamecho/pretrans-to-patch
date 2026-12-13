from __future__ import annotations
import argparse
import json
from pathlib import Path
SURFACE_LABELS = {'dialogue': '对白/默认文本', 'dictionary_description': '辞典释义', 'button_help': '按钮/操作说明', 'map_target': '地图目标', 'system_settings': '系统设置'}

def export(source: Path, output: Path) -> None:
    audit = json.loads(source.read_text(encoding='utf-8'))
    rows = []
    for game in ('ORG', 'PK'):
        archive = audit['archives'][game]
        for item in archive['issues'].get('capacity', []):
            rows.append((game, item))
    lines = ['《遙かなる時空の中で6 DX》容量未解决译文审阅清单', '数据来源：只读脚本文本容量审计；不是补丁，也不代表实机画面内容。', f"失败消息数：{len(rows)}（ORG 本篇 {sum((game == 'ORG' for game, _ in rows))}；PK 幻燈ロンド {sum((game == 'PK' for game, _ in rows))}）", f"唯一源句数：{len({item['source'] for _, item in rows})}", '“预计超出字节”是将当前译文按现有原文本槽分配时的 CP932 容量差；非文本指令和原记录长度保持不变。', '“原文本槽”保留原脚本片段边界；其中的\\n表示片段原有换行。', '']
    for number, (game, item) in enumerate(rows, 1):
        game_label = '本篇 ORG' if game == 'ORG' else '幻燈ロンド PK'
        surface = SURFACE_LABELS.get(item['surface'], item['surface'])
        slots = ' || '.join((slot.replace('\r', '\\r').replace('\n', '\\n') for slot in item['slots']))
        lines.extend([f"[{number:04d}/{len(rows)}] {game_label} | 脚本条目 {item['entry']} | 偏移 0x{item['offset']:X}", f"类别：{surface} | 预计超出：{item['overrun']} 字节 | 彩字/词条锚点：{item['anchors']}", f"日文原文：{item['source']}", f"当前译文：{item['target']}", f'原文本槽：{slots}', ''])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8-sig', newline='\r\n') as stream:
        stream.write('\n'.join(lines))

def main() -> None:
    parser = argparse.ArgumentParser(description='Export all failed Haruka 6 DX translation-capacity rows for review.')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    export(args.source, args.output)
    print(f'EXPORTED {args.output}')
if __name__ == '__main__':
    main()
