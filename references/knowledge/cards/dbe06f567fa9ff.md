# 贄の町

结构卡 `dbe06f567fa9ff` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： 1.0.0.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 版式 | 单版（一个 ADV 消息或文字选项一行 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 11 |
| NUL | 为文字 | NUL | 尚未独立确定 | 历史静态声明；当前输入未复验 | 41 |
| 0x45cebb–0x45cf26 | 六 word ADV 从 words[3] 查消息池，words[4:6] 转交数值参数 | 来源未说明 | 0x45cebb, 0x45cf26 | 历史静态声明；当前输入未复验 | 50 |
| 0x45c200–0x45c309、0x412f70–0x413054 | 选择只复制、解引用 N+flag 个文案编号，数值尾字段单独处理 | 来源未说明 | 0x45c200, 0x45c309, 0x412f70, 0x413054 | 历史静态声明；当前输入未复验 | 51 |
| project | 按 project 顺序，从公开入口按源顺序展开 55560009 本地调用，固定源字段各收一次 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 68 |
| sys.spt | TXT 行号: 无正文 | 来源未说明 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 80 |
| zombilica_backscript.spt | TXT 行号: 无正文 | 来源未说明 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 81 |

## 已记录的结构观察

资源标识：

- `archive_integrity.json` — input, verification; 来源行 25.
- `native_evidence.json` — structure, verification; 来源行 46.
- `retained_unreferenced_audit.json` — 来源提及，尚未分类; 来源行 76.
- `sys.spt` — failure; 来源行 80, 107.
- `zombilica_backscript.spt` — failure; 来源行 81, 107.
- `ZOMBILiCA_nie_01Common01.spt` — 来源提及，尚未分类; 来源行 82, 99.
- `ZOMBILiCA_nie_01Common02.spt` — 来源提及，尚未分类; 来源行 83, 100.
- `ZOMBILiCA_nie_02MIO.spt` — verification; 来源行 84, 101, 131.
- `ZOMBILiCA_nie_03ASUKU.spt` — 来源提及，尚未分类; 来源行 85, 102.
- `ZOMBILiCA_nie_04NARUOMI.spt` — 来源提及，尚未分类; 来源行 86, 103.
- `ZOMBILiCA_nie_05KOKO.spt` — 来源提及，尚未分类; 来源行 87, 104.
- `ZOMBILiCA_nie_06CommonEND.spt` — 来源提及，尚未分类; 来源行 88.
- `excluded_records.json` — 来源提及，尚未分类; 来源行 95.
- `image_container_inventory.json` — coverage, input; 来源行 113.
- `source_punctuation_audit.json` — verification; 来源行 131.
- `source_duplicate_audit.json` — 来源提及，尚未分类; 来源行 134.

报告中记载的工具文件名：

- `reader.py` — verification; 来源行 142.
- `extract.py` — verification; 来源行 142.
- `verify.py` — verification; 来源行 142.

格式与编码词元：

- `UTF-8` — coverage, names; 来源行 14.
- `CP932` — structure; 来源行 40, 126.
- `NUL` — structure, verification; 来源行 41, 52.
- `PE` — structure, verification; 来源行 46.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 14; 须与当前源资源及处理函数核对。
- text-encoding: `CP932`；来源行 40; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=9, display=3, failure=8, input=15, names=9, structure=33, verification=20.

历史能力标签： reading-export-reported, runtime-explicitly-unverified, static-or-synthetic-only, runtime-observation-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-80` / 80 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-81` / 81 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-82` / 82 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-83` / 83 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-84` / 84 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-85` / 85 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-86` / 86 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-87` / 87 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-88` / 88 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-99` / 99 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-100` / 100 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-101` / 101 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-102` / 102 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-103` / 103 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-104` / 104 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `0x45cf26` | 字段关系 | 六 word ADV 从 words[3] 查消息池 | 50 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-project-tools-3d6af27ae4b52ce9` | `证据/[JP]神様(仮) 学園騒乱編/parser_snapshot/verify.py` | 参数：--work, --evidence, --text |
| `source-project-tools-80d53a7fefaeda5b` | `private_adapter/verify.py` | 参数：--work, --evidence, --text |
| `source-project-tools-92bc0be643bee1c6` | `kamisama_gakuen_20261211/verify.py` | 参数：--work, --evidence, --text |
| `source-project-tools-03eb2b980573623e` | `证据/[JP]贄の町/parser_snapshot/verify.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-11f158665a10ac95` | `perwork/project-ct/verify.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-134cdbfe1b6693ac` | `_archive/omega/verify.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-1bad527770b3358b` | `baranoki_reprint_20261211/verify.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-45f0817ec004a2e9` | `private_adapter/verify.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-532426e8b81a4fff` | `private_adapter/reader.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-594d09bc47ea0e43` | `private_adapter/reader.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-597460731442ae4a` | `证据/[JP]薔薇ノ木ニ薔薇ノ花咲ク 復刻版/parser_snapshot/verify.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-76235ec4dfe227dc` | `private_adapter/verify.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

